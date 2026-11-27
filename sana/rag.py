"""
Textbook search (RAG) for the PISA Math Trainer.

* Reads PDF (with a text layer), TXT and MD files.
* Splits them into page-sized chunks, so answers can cite "book, page N".
* Hybrid search: BM25 keywords (always works, no model needed)
  + embeddings from the LLM server (e.g. Ollama `bge-m3`, multilingual: kk/ru/en),
  merged with reciprocal-rank fusion.
* Index is a JSON file per library; only new or changed books are re-indexed.

Pure standard library, except `pypdf` for reading PDFs (pip install pypdf).
"""
import array
import base64
import subprocess
import sys
import hashlib
import json
import math
import operator
import os
import re
import threading
import time
from collections import Counter
from pathlib import Path

OCR_ENABLED = os.getenv("SANA_OCR", "1") != "0"
SUPPORTED = {".pdf", ".txt", ".md", ".epub"}
CHUNK_CHARS = 1000
OVERLAP = 150
EMBED_BATCH = 16
INDEX_VERSION = 2
WORKER = Path(__file__).with_name("extract_worker.py")
EXTRACT_TIMEOUT = 1800
try:
    import numpy as np
except ImportError:  # optional: pure-Python search is used instead
    np = None


# ---------- text helpers ----------
STOP = set("""a an the of to in on at for by with and or is are be as it this that what how why which from into
than then there their its was were can do does if not no yes you your we our they he she
и в во на с со по для это как что не ни из за от до под над к ко о об или а но же ли бы то так его её их при
мен және бен пен да де та те ал бұл осы сол не мен үшін деген дегеніміз қалай қандай неге ма ме ба бе па пе""".split())


def tokenize(text):
    """Lower-case word tokens without stop words. Long words are cut to 6 letters:
    a cheap 'stemmer' that works surprisingly well for Kazakh and Russian word endings."""
    return [w[:6] for w in re.findall(r"\w+", text.lower()) if (len(w) > 1 or w.isdigit()) and w not in STOP]


def clean(text):
    text = text.replace("­", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # join hyphenated line breaks
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_chunks(text):
    """~1000-char chunks with overlap, cut at paragraph/sentence ends when possible."""
    if len(text) <= CHUNK_CHARS:
        return [text]
    out, start = [], 0
    while start < len(text):
        end = min(len(text), start + CHUNK_CHARS)
        if end < len(text):
            window = text[start + CHUNK_CHARS // 2:end]
            cut = max(window.rfind("\n\n"), window.rfind(". "), window.rfind("\n"))
            if cut > 0:
                end = start + CHUNK_CHARS // 2 + cut + 1
        out.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - OVERLAP, start + 1)
    return [c for c in out if c]


def extract_pages(path, ocr=False, meta=None):
    """Yield (page_number, text). Runs the parser in a child process with a timeout."""
    base = [sys.executable, "--extract-worker"] if getattr(sys, "frozen", False) else [sys.executable, "-I", str(WORKER)]
    cmd = base + [str(path)] + (["--ocr", "kaz+rus+eng"] if ocr else [])
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    timer = threading.Timer(EXTRACT_TIMEOUT, proc.kill)
    timer.start()
    got_done = False
    try:
        for line in proc.stdout:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if o.get("done"):
                got_done = True
                if meta is not None:
                    meta.update(o)
            else:
                yield o["p"], o["t"]
        proc.wait()
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.kill()
    err = (proc.stderr.read() or "")[-300:]
    proc.stdout.close()
    proc.stderr.close()
    if not got_done:
        raise RuntimeError("Could not read this file" + (f": {err.strip().splitlines()[-1]}" if err.strip() else " (parser crashed or timed out)"))


def file_hash(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def pack(vec):
    return base64.b64encode(array.array("f", vec).tobytes()).decode()


def unpack(s):
    a = array.array("f")
    a.frombytes(base64.b64decode(s))
    return a


def normalize(vec):
    n = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / n for x in vec]


def title_from(path):
    return re.sub(r"[_\-]+", " ", path.stem).strip()


# ---------- library ----------
class Library:
    """A folder of textbooks plus its search index."""

    def __init__(self, name, folder, index_file):
        self.name = name
        self.folder = Path(folder)
        self.index_file = Path(index_file)
        self.lock = threading.RLock()
        self.books = {}   # file name -> info dict
        self.chunks = []  # dicts: b (file), p (page), t (text), v (array or None)
        self._stats = None
        self._mat = None   # (matrix, chunk indices)
        self.folder.mkdir(parents=True, exist_ok=True)
        self._load()

    # ----- persistence -----
    def _load(self):
        if not self.index_file.exists():
            return
        try:
            data = json.loads(self.index_file.read_text("utf-8"))
            if data.get("version") != INDEX_VERSION:
                return
            self.books = data["books"]
            self.chunks = [{**c, "v": unpack(c["v"]) if c.get("v") else None} for c in data["chunks"]]
            for b in self.books.values():  # an interrupted indexing run must be redone
                if b.get("status") == "indexing":
                    b["status"], b["sha"] = "queued", ""
        except Exception as e:
            print(f"  ! could not read {self.index_file.name}: {e} - it will be rebuilt")
            self.books, self.chunks = {}, []

    def _save(self):
        data = {"version": INDEX_VERSION, "books": self.books,
                "chunks": [{**c, "v": pack(c["v"]) if c.get("v") is not None else None} for c in self.chunks]}
        tmp = self.index_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        os.replace(tmp, self.index_file)

    # ----- info -----
    def files(self):
        return sorted(p for p in self.folder.iterdir()
                      if p.is_file() and p.suffix.lower() in SUPPORTED and not p.name.lower().startswith(("readme", "_", ".")))

    def summary(self):
        with self.lock:
            present = {p.name for p in self.files()}
            out = []
            for p in self.files():
                b = self.books.get(p.name)
                out.append(b and {k: v for k, v in b.items() if k != "sha"} or {"file": p.name, "title": title_from(p), "status": "queued"})
            return [x for x in out if x["file"] in present]

    def needs_sync(self, embed_ok):
        with self.lock:
            files = {p.name: p for p in self.files()}
            if set(files) != set(self.books):
                return True
            for name, b in self.books.items():
                if b.get("status") in ("queued", "indexing"):
                    return True
                if embed_ok and b.get("status") == "ready" and not b.get("vectors"):
                    return True
                try:
                    if b.get("mtime") != files[name].stat().st_mtime:
                        return True
                except OSError:
                    return True
            return False

    # ----- indexing -----
    def sync(self, embedder=None, embed_model=""):
        """Index new/changed books, drop deleted ones, add vectors where missing."""
        files = {p.name: p for p in self.files()}
        with self.lock:
            for gone in set(self.books) - set(files):
                del self.books[gone]
                self.chunks = [c for c in self.chunks if c["b"] != gone]
                self._stats = None; self._mat = None
            self._save()

        for name, path in files.items():
            info = self.books.get(name)
            try:
                mtime = path.stat().st_mtime
                if info and info.get("status") == "ready" and info.get("mtime") == mtime:
                    if embedder and not info.get("vectors"):
                        self._embed_book(name, embedder, embed_model)
                    continue
                sha = file_hash(path)
                if info and info.get("sha") == sha and info.get("status") == "ready":
                    info["mtime"] = mtime
                    if embedder and not info.get("vectors"):
                        self._embed_book(name, embedder, embed_model)
                    continue
                self._index_book(path, sha, mtime, embedder, embed_model)
            except Exception as e:
                with self.lock:
                    self.books[name] = {"file": name, "title": title_from(path), "status": "error", "error": str(e)[:300]}
                    self._save()

    def _set(self, name, **kw):
        with self.lock:
            self.books.setdefault(name, {"file": name}).update(kw)

    def _index_book(self, path, sha, mtime, embedder, embed_model):
        name = path.name
        self._set(name, title=title_from(path), status="indexing", progress="reading pages", error=None)
        new_chunks, pages, text_pages, meta = [], 0, 0, {}
        for page_no, raw in extract_pages(path, ocr=OCR_ENABLED, meta=meta):
            pages = page_no
            text = clean(raw)
            if len(text) < 40:
                continue
            text_pages += 1
            for piece in split_chunks(text):
                new_chunks.append({"b": name, "p": page_no, "t": piece, "v": None})
            if page_no % 20 == 0:
                self._set(name, progress=f"reading page {page_no}")
        scanned = pages > 0 and text_pages / pages < 0.2
        vectors = False
        if embedder and new_chunks:
            vectors = self._embed_list(name, new_chunks, embedder)
        with self.lock:
            self.chunks = [c for c in self.chunks if c["b"] != name] + new_chunks
            self._stats = None; self._mat = None
            status = "ready" if new_chunks else "error"
            err = None if new_chunks else ("No text found - this looks like a scanned PDF. Install PyMuPDF and Tesseract (with kaz/rus/eng data) for OCR, or use a PDF with selectable text."
                                           if path.suffix.lower() == ".pdf" else "The file is empty.")
            self.books[name] = {"file": name, "title": title_from(path), "sha": sha, "mtime": mtime, "pages": pages,
                                "chunks": len(new_chunks), "status": status, "error": err, "scanned": scanned,
                                "vectors": vectors, "embed_model": embed_model if vectors else "", "indexed": int(time.time()),
                                "ocr_pages": meta.get("ocr_pages", 0), "engine": meta.get("engine", "")}
            self._save()

    def _embed_book(self, name, embedder, embed_model):
        with self.lock:
            items = [c for c in self.chunks if c["b"] == name]
        ok = self._embed_list(name, items, embedder)
        with self.lock:
            self.books[name].update(vectors=ok, embed_model=embed_model if ok else "", status="ready", progress=None)
            self._mat = None
            self._save()

    def _embed_list(self, name, items, embedder):
        try:
            for i in range(0, len(items), EMBED_BATCH):
                batch = items[i:i + EMBED_BATCH]
                vecs = embedder([c["t"] for c in batch])
                for c, v in zip(batch, vecs):
                    c["v"] = array.array("f", normalize(v))
                self._set(name, status="indexing", progress=f"embedding {min(i + EMBED_BATCH, len(items))}/{len(items)}")
            return True
        except Exception as e:
            for c in items:
                c["v"] = None
            self._set(name, embed_error=str(e)[:200])
            return False

    # ----- search -----
    def _bm25_stats(self):
        if self._stats is None:
            toks = [Counter(tokenize(c["t"])) for c in self.chunks]
            df = Counter()
            for t in toks:
                df.update(t.keys())
            n = len(toks) or 1
            avg = sum(sum(t.values()) for t in toks) / n
            idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
            self._stats = (toks, idf, avg)
        return self._stats

    def search(self, query, k=4, qvec=None):
        """Return [(score, chunk)] best first, using reciprocal-rank fusion of BM25 and vectors."""
        with self.lock:
            if not self.chunks:
                return []
            toks, idf, avg = self._bm25_stats()
            q = set(tokenize(query))
            k1, b = 1.5, 0.75
            bm = []
            for i, t in enumerate(toks):
                if not q & t.keys():
                    continue
                dl = sum(t.values())
                s = sum(idf.get(w, 0) * t[w] * (k1 + 1) / (t[w] + k1 * (1 - b + b * dl / avg)) for w in q if w in t)
                bm.append((s, i))
            bm.sort(reverse=True)
            if bm:  # keep only reasonably strong keyword matches
                bm = [x for x in bm if x[0] >= 0.35 * bm[0][0]]
            ranks = {}
            for r, (_, i) in enumerate(bm[:50]):
                ranks[i] = ranks.get(i, 0) + 1 / (60 + r)
            if qvec is not None:
                qv = normalize(qvec)
                vs = self._vector_scores(qv)
                for r, (sim, i) in enumerate(vs[:50]):
                    if sim < 0.45:
                        break
                    ranks[i] = ranks.get(i, 0) + 1 / (60 + r)
            for r, (_, i) in enumerate(bm[:50]):
                ranks[i] += 1e-6 / (1 + r)  # ties: prefer the stronger keyword match
            best = sorted(ranks.items(), key=lambda x: -x[1])[:k]
            return [(score, {**self.chunks[i], "v": None, "title": self.books.get(self.chunks[i]["b"], {}).get("title", ""),
                             "library": self.name}) for i, score in best]

    def _vector_scores(self, qv):
        if np is not None:
            if self._mat is None:
                idx = [i for i, c in enumerate(self.chunks) if c["v"] is not None]
                dims = {len(self.chunks[i]["v"]) for i in idx}
                if len(dims) == 1:
                    self._mat = (np.array([self.chunks[i]["v"] for i in idx], dtype="float32"), idx)
                else:
                    self._mat = (None, [])
            mat, idx = self._mat
            if mat is None or mat.shape[1] != len(qv):
                return []
            sims = mat @ np.asarray(qv, dtype="float32")
            order = np.argsort(-sims)[:50]
            return [(float(sims[j]), idx[j]) for j in order]
        vs = [(sum(map(operator.mul, qv, c["v"])), i) for i, c in enumerate(self.chunks) if c["v"] is not None and len(c["v"]) == len(qv)]
        vs.sort(reverse=True)
        return vs

    def has_vectors(self):
        with self.lock:
            return any(c["v"] is not None for c in self.chunks)


# ---------- background indexer ----------
class Indexer:
    """One worker thread that syncs libraries one at a time."""

    def __init__(self, get_embedder):
        self.get_embedder = get_embedder  # () -> (embed_fn or None, model name)
        self.queue = []
        self.cv = threading.Condition()
        threading.Thread(target=self._run, daemon=True).start()

    def request(self, lib):
        with self.cv:
            if lib not in self.queue:
                self.queue.append(lib)
            self.cv.notify()

    def _run(self):
        while True:
            with self.cv:
                while not self.queue:
                    self.cv.wait()
                lib = self.queue.pop(0)
            try:
                embed, model = self.get_embedder()
                lib.sync(embed, model)
            except Exception as e:
                print(f"  ! indexing {lib.name} failed: {e}")

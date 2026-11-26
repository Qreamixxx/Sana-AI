#!/usr/bin/env python3
"""
PISA Math Trainer - local server.

* Serves the web app to PCs and phones on your network.
* Forwards tutor requests to an OpenAI-compatible LLM API, which can run on
  this PC or on ANOTHER device in your local network
  (Ollama, LM Studio, llama.cpp server, vLLM, Jan, KoboldCpp, ...).
* Stores each student's progress in ./data so it follows them between devices.
* Textbook search (RAG): a default library in ./textbooks plus optional
  per-teacher classes with their own uploaded PDFs (see rag.py).

Only the Python standard library is used - no pip install needed.

    python server.py                                        # LLM on this PC (Ollama)
    python server.py --llm-url http://192.168.1.50:11434    # Ollama on another PC
    python server.py --llm-url http://192.168.1.50:1234/v1  # LM Studio on another PC

The LLM address can also be changed in the app: Settings -> AI server
(from the PC that runs this server). It is saved in config.json.
"""
import argparse
import hashlib
import ipaddress
import json
import os
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import rag

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DATA = ROOT / "data"
CONFIG_FILE = ROOT / "config.json"
MAX_BODY = 1_000_000
NAME_RE = re.compile(r"^[\w \-]{1,32}$", re.UNICODE)
DEFAULTS = {"llm_url": "http://127.0.0.1:11434/v1", "model": "", "api_key": "", "embed_model": "bge-m3"}
MAX_UPLOAD = 300 * 1024 * 1024
CLASSES_FILE = DATA / "classes.json"
# Common ports of local LLM servers: Ollama, LM Studio, llama.cpp, KoboldCpp, Jan, vLLM/text-gen-webui
SCAN_PORTS = [11434, 1234, 8080, 5001, 1337, 5000, 8001]

CFG = argparse.Namespace()
_lock = threading.Lock()
_auto_model = {"name": None}
# LAN requests must NOT go through a system/corporate HTTP proxy.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


# ---------- config ----------
def normalize_url(url):
    """'192.168.1.5' -> 'http://192.168.1.5:11434/v1'; adds http:// and /v1 when missing."""
    url = (url or "").strip().rstrip("/")
    if not url:
        raise ValueError("LLM address is empty")
    if "://" not in url:
        url = "http://" + url
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("LLM address must look like http://192.168.1.50:11434")
    if u.port is None and u.scheme == "http" and u.path in ("", "/"):
        url = f"http://{u.hostname}:11434"  # bare IP -> assume Ollama
    if not urlparse(url).path.rstrip("/").endswith("/v1"):
        url = url.rstrip("/") + "/v1"
    return url


def load_config(args):
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.exists():
        try:
            cfg.update({k: v for k, v in json.loads(CONFIG_FILE.read_text("utf-8")).items() if k in DEFAULTS})
        except (OSError, json.JSONDecodeError):
            print("  ! config.json is unreadable - using defaults")
    for k in DEFAULTS:  # command-line / env values win and get saved
        v = getattr(args, k)
        if v is not None:
            cfg[k] = v
    cfg["llm_url"] = normalize_url(cfg["llm_url"])
    for k, v in cfg.items():
        setattr(CFG, k, v)
    save_config()


def save_config():
    with _lock:
        CONFIG_FILE.write_text(json.dumps({k: getattr(CFG, k) for k in DEFAULTS}, indent=2), "utf-8")


# ---------- network helpers ----------
def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no packet is sent; just picks the LAN interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def llm_request(path, payload=None, timeout=None, base=None, key=None):
    base = (base or CFG.llm_url).rstrip("/")
    key = CFG.api_key if key is None else key
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, headers=headers, method="POST" if data else "GET")
    return _opener.open(req, timeout=timeout or CFG.timeout)


def list_models(base=None, key=None, timeout=5):
    with llm_request("/models", timeout=timeout, base=base, key=key) as r:
        return [m["id"] for m in json.load(r).get("data", [])]


EMBED_NAME = re.compile(r"embed|bge|minilm|e5-|gte-|nomic|arctic|rerank", re.I)


def chat_models(**kw):
    """Models that can chat (embedding models can't, and must not be auto-picked)."""
    return [m for m in list_models(**kw) if not EMBED_NAME.search(m)]


def default_model():
    if CFG.model:
        return CFG.model
    if not _auto_model["name"]:
        models = chat_models()
        _auto_model["name"] = models[0] if models else None
    return _auto_model["name"]


def scan_network():
    """Find OpenAI-compatible LLM servers on this PC and the local /24 network."""
    ip = lan_ip()
    hosts = ["127.0.0.1"]
    if not ip.startswith("127."):
        net = ipaddress.ip_network(f"{ip}/24", strict=False)
        hosts += [str(h) for h in net.hosts()]

    def port_open(hp):
        try:
            with socket.create_connection(hp, timeout=0.4):
                return hp
        except OSError:
            return None

    with ThreadPoolExecutor(max_workers=256) as ex:
        open_ports = [hp for hp in ex.map(port_open, [(h, p) for h in hosts for p in SCAN_PORTS]) if hp]

    def probe(hp):
        url = f"http://{hp[0]}:{hp[1]}/v1"
        try:
            return {"url": url, "models": list_models(base=url, key="", timeout=3), "host": "this PC" if hp[0] == "127.0.0.1" else hp[0]}
        except urllib.error.HTTPError as e:
            if e.code == 401:  # running, but needs an API key
                return {"url": url, "models": [], "host": hp[0], "needs_key": True}
        except Exception:
            pass
        return None

    with ThreadPoolExecutor(max_workers=32) as ex:
        return [r for r in ex.map(probe, open_ports) if r]


# ---------- textbooks / RAG ----------
_embed_state = {"ok": None, "checked": 0.0, "error": ""}


def embed(texts):
    with llm_request("/embeddings", {"model": CFG.embed_model, "input": texts}, timeout=300) as r:
        data = json.load(r)["data"]
    return [d["embedding"] for d in sorted(data, key=lambda d: d.get("index", 0))]


def embed_available(force=False):
    """Is the embedding model usable? Re-checked at most once a minute."""
    if not CFG.embed_model:
        return False
    if force or _embed_state["ok"] is None or time.time() - _embed_state["checked"] > 60:
        try:
            embed(["test"])
            _embed_state.update(ok=True, error="")
        except Exception as e:
            msg = str(e)
            if isinstance(e, urllib.error.HTTPError):
                msg = f"HTTP {e.code}: " + e.read()[:200].decode("utf-8", "replace")
            _embed_state.update(ok=False, error=msg)
        _embed_state["checked"] = time.time()
    return _embed_state["ok"]


def get_embedder():
    return (embed, CFG.embed_model) if embed_available(force=True) else (None, "")


LIBS = {}          # "default" or class code -> rag.Library
CLASSES = {}       # class code -> {name, mode, salt, pin}
INDEXER = None


def load_libraries():
    global INDEXER
    INDEXER = rag.Indexer(get_embedder)
    LIBS["default"] = rag.Library("default", ROOT / "textbooks", DATA / "index-default.json")
    if CLASSES_FILE.exists():
        CLASSES.update(json.loads(CLASSES_FILE.read_text("utf-8")))
    for code in CLASSES:
        class_library(code)
    for lib in LIBS.values():
        INDEXER.request(lib)


def class_library(code):
    if code not in LIBS:
        base = DATA / "classes" / code
        LIBS[code] = rag.Library(f"class:{code}", base / "books", base / "index.json")
    return LIBS[code]


def save_classes():
    with _lock:
        DATA.mkdir(exist_ok=True)
        tmp = CLASSES_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(CLASSES, ensure_ascii=False, indent=1), "utf-8")
        os.replace(tmp, CLASSES_FILE)


def hash_pin(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", str(pin).encode(), bytes.fromhex(salt), 100_000).hex()


def libraries_for(code):
    c = CLASSES.get((code or "").upper())
    if not c:
        return [LIBS["default"]]
    own = class_library(code.upper())
    return [own] if c.get("mode") == "own" else [LIBS["default"], own]


def library_view(lib):
    books = lib.summary()
    return {"books": books, "indexing": any(b.get("status") in ("queued", "indexing") for b in books)}


# ---------- HTTP ----------
class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml"}

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def log_message(self, fmt, *args):
        if CFG.verbose:
            super().log_message(fmt, *args)

    def is_admin(self):
        """Server settings may be changed only from the PC running the server (or anyone with --allow-remote-admin)."""
        return CFG.allow_remote_admin or ipaddress.ip_address(self.client_address[0].split("%")[0]).is_loopback

    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(n) or b"{}")

    def profile_path(self):
        name = unquote(self.path[len("/api/progress/"):]).strip()
        if not NAME_RE.match(name):
            return None
        return DATA / f"{name.lower()}.json"

    def public_config(self):
        return {"model": CFG.model or _auto_model["name"], "model_fixed": bool(CFG.model), "llm_url": CFG.llm_url,
                "has_key": bool(CFG.api_key), "lan_url": f"http://{lan_ip()}:{CFG.port}", "can_admin": self.is_admin(),
                "embed_model": CFG.embed_model, "embed_ok": _embed_state["ok"], "embed_error": _embed_state["error"]}

    def end_headers(self):
        if not self.path.startswith("/api/") and not self.path.startswith("/llm/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    # ---------- GET ----------
    def do_GET(self):
        route, query = urlparse(self.path).path, parse_qs(urlparse(self.path).query)
        if route == "/api/library":
            code = (query.get("class", [""])[0] or "").upper()
            c = CLASSES.get(code)
            embed_available()
            return self.send_json({
                "default": {**library_view(LIBS["default"]), "can_manage": self.is_admin()},
                "class": c and {"code": code, "name": c["name"], "mode": c.get("mode", "add"), **library_view(class_library(code))},
                "embed": {"model": CFG.embed_model, "ok": _embed_state["ok"], "error": _embed_state["error"]},
            })
        if route.startswith("/api/class/"):
            code = route.split("/")[3].upper()
            c = CLASSES.get(code)
            if not c:
                return self.send_json({"error": "No class with this code."}, 404)
            return self.send_json({"code": code, "name": c["name"], "mode": c.get("mode", "add")})
        if route.startswith("/api/book/"):
            return self.serve_book(route)
        if self.path == "/api/config":
            return self.send_json(self.public_config())
        if self.path == "/api/models":
            try:
                return self.send_json({"models": chat_models()})
            except Exception as e:
                return self.send_json({"models": [], "error": str(e)}, 502)
        if self.path == "/api/health":
            try:
                return self.send_json({"ok": bool(default_model()), "model": default_model(), "llm_url": CFG.llm_url})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e), "llm_url": CFG.llm_url})
        if self.path == "/api/llm/scan":
            if not self.is_admin():
                return self.send_json({"error": "Open the app on the PC that runs the server to change AI settings."}, 403)
            return self.send_json({"found": scan_network(), "subnet": lan_ip().rsplit(".", 1)[0] + ".0/24"})
        if self.path.startswith("/api/progress/"):
            p = self.profile_path()
            if not p:
                return self.send_json({"error": "bad name"}, 400)
            if not p.exists():
                return self.send_json(None)  # new student: no progress yet
            with _lock:
                return self.send_json(json.loads(p.read_text("utf-8")))
        if self.path.startswith("/api/"):
            return self.send_json({"error": "not found"}, 404)
        return super().do_GET()

    # ---------- POST ----------
    def do_POST(self):
        try:
            if self.path.startswith("/api/progress/"):
                p = self.profile_path()
                if not p:
                    return self.send_json({"error": "bad name"}, 400)
                body = self.read_json()
                DATA.mkdir(exist_ok=True)
                with _lock:
                    tmp = p.with_suffix(".tmp")
                    tmp.write_text(json.dumps(body, ensure_ascii=False), "utf-8")
                    os.replace(tmp, p)
                return self.send_json({"ok": True})
            if self.path == "/llm/chat":
                return self.proxy_chat()
            route, query = urlparse(self.path).path, parse_qs(urlparse(self.path).query)
            if route == "/api/rag/search":
                return self.rag_search()
            if route == "/api/class":
                return self.create_class()
            if route.startswith("/api/lib/"):
                return self.manage_library(route, query)
            if route == "/api/library/reindex":
                if not self.is_admin():
                    return self.send_json({"error": "Only from the PC that runs the server."}, 403)
                embed_available(force=True)
                for lib in LIBS.values():
                    INDEXER.request(lib)
                return self.send_json({"ok": True})
            if self.path in ("/api/llm/test", "/api/config"):
                if not self.is_admin():
                    return self.send_json({"error": "Open the app on the PC that runs the server to change AI settings."}, 403)
                return self.test_llm() if self.path == "/api/llm/test" else self.set_config()
            return self.send_json({"error": "not found"}, 404)
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json({"error": str(e)}, 400)

    def _target(self, body):
        url = normalize_url(body.get("llm_url") or CFG.llm_url)
        key = body.get("api_key")
        if key is None or key == "__keep__":
            key = CFG.api_key
        return url, key

    def test_llm(self):
        url, key = self._target(self.read_json())
        try:
            models = list_models(base=url, key=key)
            return self.send_json({"ok": True, "llm_url": url, "models": models})
        except urllib.error.HTTPError as e:
            msg = "the server needs an API key" if e.code == 401 else f"HTTP {e.code}"
            return self.send_json({"ok": False, "llm_url": url, "error": msg})
        except Exception as e:
            return self.send_json({"ok": False, "llm_url": url, "error": f"cannot connect ({e.__class__.__name__}). "
                                   "Is the LLM server running and listening on the network (not only localhost)?"})

    def set_config(self):
        body = self.read_json()
        url, key = self._target(body)
        CFG.llm_url, CFG.api_key = url, key
        if "model" in body:
            CFG.model = str(body["model"] or "")
        if "embed_model" in body and str(body["embed_model"] or "") != CFG.embed_model:
            CFG.embed_model = str(body["embed_model"] or "").strip()
            for lib in LIBS.values():  # vectors from another model are not comparable
                lib.books = {k: {**v, "mtime": None, "sha": "", "vectors": False} for k, v in lib.books.items()}
        _embed_state["ok"] = None
        _auto_model["name"] = None
        save_config()
        if LIBS:
            embed_available(force=True)
            for lib in LIBS.values():
                INDEXER.request(lib)
        print(f"  AI server changed to {CFG.llm_url} (model: {CFG.model or 'auto'})")
        return self.send_json(self.public_config())

    # ---------- textbooks ----------
    def rag_search(self):
        body = self.read_json()
        q = str(body.get("query", ""))[:2000]
        k = max(1, min(int(body.get("k", 4)), 8))
        if not q.strip():
            return self.send_json({"results": []})
        qvec = None
        if embed_available():
            try:
                qvec = embed([q])[0]
            except Exception:
                _embed_state.update(ok=False, checked=time.time())
        hits = []
        for lib in libraries_for(body.get("class")):
            hits += lib.search(q, k, qvec)
        hits.sort(key=lambda x: -x[0])
        return self.send_json({"results": [
            {"library": "default" if c["library"] == "default" else c["library"].split(":", 1)[1],
             "file": c["b"], "title": c["title"], "page": c["p"], "text": c["t"][:1500]}
            for _, c in hits[:k]], "semantic": qvec is not None})

    def create_class(self):
        body = self.read_json()
        name = str(body.get("name", "")).strip()[:60]
        pin = str(body.get("pin", ""))
        if not name or len(pin) < 4:
            return self.send_json({"error": "Enter a class name and a PIN of at least 4 characters."}, 400)
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I confusion
        code = "".join(secrets.choice(alphabet) for _ in range(6))
        while code in CLASSES:
            code = "".join(secrets.choice(alphabet) for _ in range(6))
        salt = secrets.token_hex(16)
        CLASSES[code] = {"name": name, "mode": "add", "salt": salt, "pin": hash_pin(pin, salt), "created": int(time.time())}
        save_classes()
        class_library(code)
        return self.send_json({"code": code, "name": name, "mode": "add"})

    def can_manage(self, target):
        if target == "default":
            return self.is_admin()
        c = CLASSES.get(target)
        if not c:
            return False
        pin = self.headers.get("X-Pin", "")
        if secrets.compare_digest(hash_pin(pin, c["salt"]), c["pin"]):
            return True
        time.sleep(0.7)  # slow down PIN guessing
        return False

    def manage_library(self, route, query):
        parts = route.split("/")  # /api/lib/<target>/<action>
        if len(parts) != 5:
            return self.send_json({"error": "not found"}, 404)
        target = parts[3] if parts[3] == "default" else parts[3].upper()
        action = parts[4]
        if target != "default" and target not in CLASSES:
            return self.send_json({"error": "No class with this code."}, 404)
        if not self.can_manage(target):
            msg = ("The default library can be changed only on the PC that runs the server."
                   if target == "default" else "Wrong PIN.")
            return self.send_json({"error": msg}, 403)
        lib = LIBS["default"] if target == "default" else class_library(target)
        if action == "auth":
            return self.send_json({"ok": True})
        if action == "upload":
            return self.upload_book(lib, query)
        if action == "delete":
            name = Path(str(self.read_json().get("file", ""))).name
            path = lib.folder / name
            if not name or not path.is_file():
                return self.send_json({"error": "file not found"}, 404)
            path.unlink()
            INDEXER.request(lib)
            return self.send_json({"ok": True})
        if action == "mode" and target != "default":
            mode = self.read_json().get("mode")
            if mode not in ("add", "own"):
                return self.send_json({"error": "mode must be add or own"}, 400)
            CLASSES[target]["mode"] = mode
            save_classes()
            return self.send_json({"ok": True, "mode": mode})
        return self.send_json({"error": "not found"}, 404)

    def upload_book(self, lib, query):
        raw = unquote(query.get("name", [""])[0])
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(raw.replace("\\", "/")).name).strip(" .")
        if Path(name).suffix.lower() not in rag.SUPPORTED:
            return self.send_json({"error": "Only PDF, TXT and MD files are supported."}, 400)
        n = int(self.headers.get("Content-Length") or 0)
        if not n or n > MAX_UPLOAD:
            return self.send_json({"error": "File is empty or larger than 300 MB."}, 400)
        tmp = lib.folder / (name + ".part")
        with open(tmp, "wb") as f:
            left = n
            while left:
                block = self.rfile.read(min(left, 1 << 20))
                if not block:
                    break
                f.write(block)
                left -= len(block)
        if left:
            tmp.unlink(missing_ok=True)
            return self.send_json({"error": "Upload was interrupted."}, 400)
        os.replace(tmp, lib.folder / name)
        INDEXER.request(lib)
        return self.send_json({"ok": True, "file": name})

    def serve_book(self, route):
        parts = route.split("/")  # /api/book/<target>/<file>
        if len(parts) != 5:
            return self.send_json({"error": "not found"}, 404)
        target = parts[3] if parts[3] == "default" else parts[3].upper()
        lib = LIBS.get(target)
        name = unquote(parts[4])
        if not lib or name not in {p.name for p in lib.files()}:
            return self.send_json({"error": "not found"}, 404)
        path = lib.folder / name
        ctype = "application/pdf" if path.suffix.lower() == ".pdf" else "text/plain; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(path.stat().st_size))
        self.end_headers()
        with open(path, "rb") as f:
            while block := f.read(1 << 20):
                self.wfile.write(block)

    def proxy_chat(self):
        body = self.read_json()
        msgs = body.get("messages")
        if not isinstance(msgs, list) or not msgs:
            return self.send_json({"error": "messages required"}, 400)
        try:
            model = body.get("model") or default_model()
        except Exception:
            model = None
        if not model:
            return self.send_json({"error": f"No model available at {CFG.llm_url}. Is the LLM server running and reachable, and is a model downloaded?"}, 502)
        payload = {"model": model, "messages": msgs[-40:], "stream": True,
                   "temperature": CFG.temperature, "max_tokens": CFG.max_tokens}
        try:
            upstream = llm_request("/chat/completions", payload)
        except urllib.error.HTTPError as e:
            detail = e.read()[:400].decode("utf-8", "replace")
            return self.send_json({"error": f"LLM error {e.code}: {detail}"}, 502)
        except Exception as e:
            return self.send_json({"error": f"Cannot reach the AI server at {CFG.llm_url} ({e.__class__.__name__}). Check that the LLM device is on and its server listens on the network."}, 502)

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            with upstream:
                for line in upstream:  # SSE is line-based; forward as it arrives
                    self.wfile.write(line)
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # student navigated away / pressed another button


def main():
    ap = argparse.ArgumentParser(description="PISA Math Trainer server")
    ap.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"), help="0.0.0.0 = reachable from phones on your Wi-Fi; 127.0.0.1 = this PC only")
    ap.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    ap.add_argument("--llm-url", dest="llm_url", default=os.getenv("LLM_URL"),
                    help="OpenAI-compatible API of the LLM, on this PC or another device, e.g. http://192.168.1.50:11434 (Ollama) "
                         "or http://192.168.1.50:1234/v1 (LM Studio). Saved to config.json.")
    ap.add_argument("--model", default=os.getenv("LLM_MODEL"), help="model name; default = first model the LLM server lists")
    ap.add_argument("--api-key", dest="api_key", default=os.getenv("LLM_API_KEY"))
    ap.add_argument("--embed-model", dest="embed_model", default=os.getenv("EMBED_MODEL"),
                    help="embedding model for textbook search (default bge-m3: multilingual kk/ru/en). Empty = keyword search only")
    ap.add_argument("--allow-remote-admin", action="store_true", help="let any device on the network change AI settings")
    ap.add_argument("--temperature", type=float, default=0.3)
    ap.add_argument("--max-tokens", type=int, default=600)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    for k in ("host", "port", "allow_remote_admin", "temperature", "max_tokens", "timeout", "verbose"):
        setattr(CFG, k, getattr(args, k))
    load_config(args)
    DATA.mkdir(exist_ok=True)
    load_libraries()

    srv = ThreadingHTTPServer((CFG.host, CFG.port), Handler)
    print("\n  PISA Math Trainer is running")
    print(f"  On this PC:      http://localhost:{CFG.port}")
    if CFG.host == "0.0.0.0":
        print(f"  On your phone:   http://{lan_ip()}:{CFG.port}   (same Wi-Fi)")
    print(f"  AI server:       {CFG.llm_url}  model: {CFG.model or 'auto'}")
    try:
        print(f"  AI status:       OK, using '{default_model()}'")
    except Exception as e:
        print(f"  AI status:       not reachable yet ({e.__class__.__name__}) - set it in the app: Settings -> AI server")
    n_books = len(LIBS["default"].files())
    print(f"  Textbooks:       {n_books} in ./textbooks, {len(CLASSES)} teacher class(es); "
          f"search model: {CFG.embed_model or 'keywords only'}{'' if embed_available() else ' (not available - keyword search only)'}")
    print("  Press Ctrl+C to stop.\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

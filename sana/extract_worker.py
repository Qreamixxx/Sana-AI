"""Runs in a separate process (python -I extract_worker.py FILE [--ocr LANGS]).
Prints one JSON object per line: {"p": page, "t": text}, then {"done": true, "pages": N, "ocr_pages": M, "engine": "..."}.
A crash or hang in a PDF parser therefore can't take the web server down."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

MAX_PAGES = 3000
# The parent reads this pipe as UTF-8; on Windows the default would be the ANSI code page (cp1251 etc.)
sys.stdout.reconfigure(encoding="utf-8")


def emit(o):
    sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def ocr_image(png, langs):
    out = subprocess.run(["tesseract", png, "stdout", "-l", langs], capture_output=True, timeout=120)
    return out.stdout.decode("utf-8", "replace")


def epub(path, ocr=False, langs="kaz+rus+eng"):
    """EPUB = zip of XHTML chapters. Text is read in reading order, one 'page' per ~3000 characters."""
    import posixpath, re, zipfile
    from html.parser import HTMLParser
    from xml.etree import ElementTree as ET

    class Text(HTMLParser):
        BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section"}
        def __init__(self):
            super().__init__(); self.out = []; self.skip = 0
        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style"):
                self.skip += 1
            elif tag in self.BLOCK:
                self.out.append("\n")
        def handle_endtag(self, tag):
            if tag in ("script", "style"):
                self.skip = max(0, self.skip - 1)
            elif tag in self.BLOCK:
                self.out.append("\n")
        def handle_data(self, d):
            if not self.skip:
                self.out.append(d)

    z = zipfile.ZipFile(path)
    names = z.namelist()
    order = []
    try:   # reading order from the OPF file
        root = ET.fromstring(z.read("META-INF/container.xml"))
        opf = next(e.get("full-path") for e in root.iter() if e.tag.endswith("rootfile"))
        pack = ET.fromstring(z.read(opf))
        manifest = {e.get("id"): e.get("href") for e in pack.iter() if e.tag.endswith("}item") or e.tag == "item"}
        base = posixpath.dirname(opf)
        for e in pack.iter():
            if e.tag.endswith("itemref") and manifest.get(e.get("idref")):
                order.append(posixpath.normpath(posixpath.join(base, manifest[e.get("idref")]).replace("%20", " ")))
    except Exception:
        pass
    order = [n for n in order if n in names] or sorted(n for n in names if n.lower().endswith((".xhtml", ".html", ".htm")))
    buf, page, total, ocr_pages = "", 0, 0, 0
    can_ocr = bool(ocr and shutil.which("tesseract"))
    for n in order:
        raw = z.read(n).decode("utf-8", "replace")
        p = Text()
        p.feed(raw)
        text = re.sub(r"[ \t\u00a0]+", " ", "".join(p.out)).replace(" \n", "\n")
        if can_ocr and len(text.strip()) < 40:   # page book (each page is a picture): read the picture
            for src in re.findall(r"<img[^>]+src=[\"']([^\"']+)", raw):
                img = posixpath.normpath(posixpath.join(posixpath.dirname(n), src))
                if img in names:
                    tmp = tempfile.mkdtemp()
                    png = os.path.join(tmp, "p" + posixpath.splitext(img)[1])
                    with open(png, "wb") as f:
                        f.write(z.read(img))
                    try:
                        text += ocr_image(png, langs) + "\n"
                        ocr_pages += 1
                    except Exception:
                        pass
                    shutil.rmtree(tmp, ignore_errors=True)
        buf += text + "\n"
        buf = re.sub(r"\n{3,}", "\n\n", buf)
        while len(buf) >= 3000:
            page += 1
            emit({"p": page, "t": buf[:3000]})
            buf = buf[3000:]
        total += 1
        if page > MAX_PAGES:
            break
    if buf.strip():
        page += 1
        emit({"p": page, "t": buf})
    emit({"done": True, "pages": page, "ocr_pages": ocr_pages, "engine": "epub"})


def main():
    path = Path(sys.argv[1])
    ocr = "--ocr" in sys.argv
    langs = sys.argv[sys.argv.index("--ocr") + 1] if ocr and len(sys.argv) > sys.argv.index("--ocr") + 1 else "kaz+rus+eng"
    if path.suffix.lower() == ".epub":
        return epub(path, ocr, langs if ocr else "kaz+rus+eng")
    if path.suffix.lower() != ".pdf":
        text = path.read_text("utf-8", errors="replace")
        size = 3000
        n = 0
        for i in range(0, max(len(text), 1), size):
            n += 1
            emit({"p": i // size + 1, "t": text[i:i + size]})
        emit({"done": True, "pages": n, "ocr_pages": 0, "engine": "text"})
        return
    try:
        import fitz  # PyMuPDF: faster, better text, can render pages for OCR
        doc = fitz.open(str(path))
        can_ocr = ocr and shutil.which("tesseract")
        ocr_pages = 0
        tmp = tempfile.mkdtemp() if can_ocr else None
        for i, page in enumerate(doc, 1):
            if i > MAX_PAGES:
                break
            t = page.get_text() or ""
            if len(t.strip()) < 40 and can_ocr:
                png = os.path.join(tmp, "p.png")
                page.get_pixmap(dpi=200).save(png)
                try:
                    t = ocr_image(png, langs)
                    ocr_pages += 1
                except Exception:
                    pass
            emit({"p": i, "t": t})
        emit({"done": True, "pages": min(len(doc), MAX_PAGES), "ocr_pages": ocr_pages, "engine": "pymupdf"})
        return
    except ImportError:
        pass
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    n = 0
    for i, page in enumerate(reader.pages, 1):
        if i > MAX_PAGES:
            break
        n = i
        try:
            t = page.extract_text() or ""
        except Exception:
            t = ""
        emit({"p": i, "t": t})
    emit({"done": True, "pages": n, "ocr_pages": 0, "engine": "pypdf"})


if __name__ == "__main__":
    main()

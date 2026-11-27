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


def main():
    path = Path(sys.argv[1])
    ocr = "--ocr" in sys.argv
    langs = sys.argv[sys.argv.index("--ocr") + 1] if ocr and len(sys.argv) > sys.argv.index("--ocr") + 1 else "kaz+rus+eng"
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

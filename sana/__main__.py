import argparse, os, sys
from pathlib import Path

from . import __version__
from .llm import lan_ip
from .server import App, ROOT, serve, setup_logging


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    if args and args[0] == "--extract-worker":      # the packaged .exe runs itself as the PDF reader
        sys.argv = ["extract_worker"] + args[1:]
        from . import extract_worker
        return extract_worker.main()
    # A path such as "Órleu" can't be printed in a Windows code page (cp1251) when output is redirected:
    # never crash on console output, just replace the character.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="sana", description="Sana AI - local PISA-style maths trainer")
    e = os.getenv
    ap.add_argument("--host", default=e("HOST", "0.0.0.0"), help="0.0.0.0 = reachable from phones on your Wi-Fi; 127.0.0.1 = this PC only")
    ap.add_argument("--port", type=int, default=int(e("PORT", "8000")))
    ap.add_argument("--data", default=e("SANA_DATA", str(ROOT / "data")), help="database, indexes, logs, backups")
    ap.add_argument("--textbooks", default=e("SANA_TEXTBOOKS", str(ROOT / "textbooks")), help="default school library folder")
    ap.add_argument("--llm-url", default=e("LLM_URL"), help="e.g. http://192.168.1.50:11434 (Ollama) or http://192.168.1.50:1234/v1 (LM Studio)")
    ap.add_argument("--model", default=e("LLM_MODEL"))
    ap.add_argument("--api-key", default=e("LLM_API_KEY"))
    ap.add_argument("--embed-model", default=e("EMBED_MODEL"))
    ap.add_argument("--https-cert"); ap.add_argument("--https-key")
    ap.add_argument("--allow-host", action="append", default=[], help="extra hostname the app may be opened by (e.g. sana.school.local)")
    ap.add_argument("--max-students", type=int, default=int(e("SANA_MAX_STUDENTS", "500")))
    ap.add_argument("--access-code", default=e("SANA_ACCESS_CODE", ""), help="require this code before anyone can open the site (public demos)")
    ap.add_argument("--set-admin-password", action="store_true", help="prompt for the administrator password and exit")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args(argv)

    # Nothing in the default library yet: fall back to the small open-licence demo texts (Wikipedia, CC BY-SA)
    tb, demo = Path(a.textbooks), ROOT / "textbooks-demo"
    if demo.is_dir() and not any(p.suffix.lower() in (".pdf", ".epub", ".txt", ".md") and p.name.lower() != "readme.txt"
                                 for p in (tb.iterdir() if tb.is_dir() else [])):
        a.textbooks = str(demo)
    data = Path(a.data)
    setup_logging(data, a.verbose)
    https = bool(a.https_cert and a.https_key)
    cloud = bool(e("SPACE_HOST"))
    app = App(data, a.textbooks, a.host, a.port, https, a.max_students, a.allow_host, cloud=cloud, access_code=a.access_code)
    upd = {k: v for k, v in (("llm_url", a.llm_url), ("model", a.model), ("api_key", a.api_key), ("embed_model", a.embed_model)) if v is not None}
    if upd:
        app.llm.update(**upd)
    if a.set_admin_password:
        import getpass
        pw = getpass.getpass("New administrator password (8+ characters): ")
        if len(pw) < 8:
            sys.exit("Too short.")
        app.db.admin_set(pw)
        print("Administrator password saved.")
        return
    srv = serve(app, a.https_cert, a.https_key)
    proto = "https" if https else "http"
    print(f"\n  Sana AI {__version__} is running")
    print(f"  On this PC:      {proto}://localhost:{a.port}")
    if a.host == "0.0.0.0":
        print(f"  On your phone:   {proto}://{lan_ip()}:{a.port}   (same Wi-Fi)")
    print(f"  AI server:       {app.llm['llm_url']}  model: {app.llm['model'] or 'not set (LLM_MODEL)'}")
    st = app.llm.status()
    print(f"  AI status:       {'OK, using ' + repr(st['model']) if st['ok'] else 'not reachable yet - set it in the app: Admin > AI server'}")
    if a.access_code:
        print("  Access code:     ON (visitors must enter it first)" + ("  WARNING: use 8+ characters" if len(a.access_code) < 8 else ""))
    if cloud:
        print("  Admin:           disabled (cloud demo, SPACE_HOST is set); AI settings come from environment variables")
    elif not app.db.admin_exists():
        print("  Admin:           no password yet - open the app ON THIS PC and set one (Admin).")
    print(f"  Textbooks:       {len(app.libs['default'].files())} in {a.textbooks}")
    print(f"  Data & logs:     {data}")
    print("  Press Ctrl+C to stop.\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

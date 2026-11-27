"""HTTP server: static files + JSON API. Standard library only."""
import csv, hashlib, hmac, io, json, logging, logging.handlers, mimetypes, os, re, shutil, ssl, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__, pgen, practice as pr, problems as P, rag, security as sec, tutor as T
from .db import DB
from .llm import LLM, Busy, LLMError, lan_ip

FROZEN = bool(getattr(sys, "frozen", False))   # built with PyInstaller (SanaAI.exe)
# data/ and textbooks/ live next to the .exe; the bundled web files are unpacked to a temp folder
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
STATIC = (Path(getattr(sys, "_MEIPASS", ROOT)) / "static") if FROZEN else ROOT / "static"
LANGS = ("en", "ru", "kk")
MAX_BODY = 200_000
MAX_UPLOAD = 80 * 1024 * 1024
COOKIE = "sana"
log = logging.getLogger("sana")


class App:
    """Shared state for all requests."""

    def __init__(self, data_dir, textbooks_dir, host="0.0.0.0", port=8000, https=False, max_students=500,
                 allowed_hosts=(), llm_config=None, cloud=False, access_code=""):
        self.data = Path(data_dir)
        # Public cloud demo (Hugging Face sets SPACE_HOST): no administration over the API, model settings come
        # only from environment variables. Otherwise an admin could point llm_url elsewhere and receive the API key.
        self.cloud = bool(cloud)
        # Optional site-wide access code (for a public demo only certain people may open). Empty = open.
        self.access_code = (access_code or "").strip()
        self.gate_value = hmac.new(self.access_code.encode(), b"sana-gate-v1", hashlib.sha256).hexdigest() if self.access_code else ""
        self.data.mkdir(parents=True, exist_ok=True)
        self.host, self.port, self.https = host, port, https
        self.max_students = max_students
        self.allowed_hosts = {h.lower() for h in allowed_hosts}
        self.db = DB(str(self.data / "sana.db"))
        self.llm = LLM(llm_config or str(self.data / "config.json"))
        self.rate = sec.RateLimiter()
        self.libs = {}
        self.indexer = rag.Indexer(self._embedder)
        self.libs["default"] = rag.Library("default", textbooks_dir, self.data / "index-default.json")
        for c in self.db.classes():
            self.class_lib(c["code"])
        for lib in self.libs.values():
            self.indexer.request(lib)
        self.started = time.time()

    def _embedder(self):
        return (self.llm.embed, self.llm["embed_model"]) if self.llm.embed_available(force=True) else (None, "")

    def class_lib(self, code):
        if code not in self.libs:
            base = self.data / "classes" / code
            self.libs[code] = rag.Library(f"class:{code}", base / "books", base / "index.json")
        return self.libs[code]

    def libs_for(self, class_id):
        c = self.db.class_by_id(class_id) if class_id else None
        if not c:
            return [self.libs["default"]]
        own = self.class_lib(c["code"])
        return [own] if c["own_only"] else [self.libs["default"], own]

    def catalog(self, lang):
        """Problem types with their localised titles (cached: titles never change)."""
        cache = self.__dict__.setdefault("_catalog", {})
        if lang not in cache:
            cache[lang] = [{"tpl": k, "category": v["category"], "levels": list(v["levels"]),
                            "title": P.generate(k, v["levels"][0], lang, 1)["title"]} for k, v in P.TEMPLATES.items()]
        return cache[lang]

    def search_books(self, class_id, query, k=3):
        qvec = None
        if self.llm["embed_model"] and self.llm._embed.get("ok"):
            try:
                qvec = self.llm.embed([query])[0]
            except Exception:
                qvec = None
        hits = []
        for lib in self.libs_for(class_id):
            hits += lib.search(query, k, qvec)
        hits.sort(key=lambda h: -h[0])
        return [{"book": h["title"] or h["b"], "file": h["b"], "page": h["p"], "text": h["t"], "lib": h["library"]} for _, h in hits[:k]]

    def backup(self):
        d = self.data / "backups"
        d.mkdir(exist_ok=True)
        dest = d / time.strftime("sana-%Y%m%d-%H%M.db")
        self.db.backup(str(dest))
        for old in sorted(d.glob("sana-*.db"))[:-7]:
            old.unlink(missing_ok=True)
        self.db.set_meta("last_backup", str(time.time()))
        self.copy_external(dest)
        return dest.name

    def copy_external(self, src):
        """Second copy on a USB stick / other disk (admin sets the folder). Failure must not break the main backup."""
        ext = self.db.meta("backup_dir", "")
        if not ext:
            return False
        try:
            d = Path(ext)
            if not d.is_dir():
                raise OSError("folder not found")
            shutil.copy2(src, d / Path(src).name)
            for old in sorted(d.glob("sana-*.db"))[:-14]:
                old.unlink(missing_ok=True)
            self.db.set_meta("last_external", str(time.time()))
            self.db.set_meta("external_error", "")
            return True
        except OSError as e:
            self.db.set_meta("external_error", str(e)[:120])
            return False

    def status(self):
        du = shutil.disk_usage(self.data)
        ai = self.llm.backend_status()
        lb = float(self.db.meta("last_backup", 0) or 0)
        le = float(self.db.meta("last_external", 0) or 0)
        return {"version": __version__, "uptime": int(time.time() - self.started),
                "ai": {"ok": any(b["ok"] for b in ai), "servers": ai, "model": self.llm["model"], "queue": self.llm.queue_depth(),
                       "max_queue": int(self.llm["max_queue"])},
                "disk": {"free_gb": round(du.free / 1e9, 1), "total_gb": round(du.total / 1e9, 1)},
                "db_mb": round((self.data / "sana.db").stat().st_size / 1e6, 2),
                "students": self.db.student_count(), "max_students": self.max_students,
                "backup": {"last": lb or None, "external_dir": self.db.meta("backup_dir", ""), "external_last": le or None,
                           "external_error": self.db.meta("external_error", "")}}

    def maintenance_loop(self):
        last_backup = 0
        while True:
            time.sleep(600)
            try:
                self.db.purge()
                if time.time() - last_backup > 86400:
                    self.backup()
                    last_backup = time.time()
            except Exception:
                log.exception("maintenance failed")


class ApiError(Exception):
    def __init__(self, status, msg, **extra):
        self.status, self.msg, self.extra = status, msg, extra


def setup_logging(data_dir, verbose=False):
    d = Path(data_dir) / "logs"
    d.mkdir(parents=True, exist_ok=True)
    h = logging.handlers.RotatingFileHandler(d / "server.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(h)
    log.setLevel(logging.DEBUG if verbose else logging.INFO)


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "Sana"

        # ---------- plumbing
        def log_message(self, fmt, *args):
            log.debug("%s %s", self.address_string(), fmt % args)

        def ip(self):
            return self.client_address[0]

        def is_local(self):
            if self.headers.get("X-Forwarded-For") or self.headers.get("CF-Connecting-IP") or self.headers.get("Forwarded"):
                return False        # came through a tunnel/proxy running on this machine: not the person at the keyboard
            return self.ip() in ("127.0.0.1", "::1")

        def send_json(self, obj, status=200, headers=None):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def base_headers(self):
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-src 'self'; object-src 'self'")

        def end_headers(self):
            self.base_headers()
            super().end_headers()

        def body(self, limit=MAX_BODY):
            n = int(self.headers.get("Content-Length") or 0)
            if n > limit:
                raise ApiError(413, "Request too large")
            raw = self.rfile.read(n) if n else b""
            self._body_read = True
            return raw

        def drain_body(self):
            """Read an unread (small) request body before an error reply: closing a socket with unread data
            makes Windows send RST, and the client may lose the response."""
            if getattr(self, "_body_read", False):
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if 0 < n <= MAX_BODY:
                    self.rfile.read(n)
            except (OSError, ValueError):
                pass

        def json_body(self):
            raw = self.body()
            if not raw:
                return {}
            try:
                d = json.loads(raw)
            except ValueError:
                raise ApiError(400, "Bad JSON")
            if not isinstance(d, dict):
                raise ApiError(400, "Bad JSON")
            return d

        def token(self):
            c = self.headers.get("Cookie") or ""
            m = re.search(rf"(?:^|;\s*){COOKIE}=([\w\-]+)", c)
            return m.group(1) if m else None

        def sess(self):
            return app.db.session(self.token())

        # ---------- access code gate
        GATE_COOKIE = "sana_gate"
        GATE_OPEN = {"/gate.js", "/gate.css", "/icon.svg", "/styles.css"}

        def gate_ok(self):
            if not app.access_code:
                return True
            m = re.search(rf"(?:^|;\s*){self.GATE_COOKIE}=([0-9a-f]+)", self.headers.get("Cookie") or "")
            return bool(m) and hmac.compare_digest(m.group(1), app.gate_value)

        def h_access(self, q):
            """POST {code}: sets the gate cookie when the code is right."""
            d = self.json_body()
            fwd = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip() or self.ip()
            if not app.rate.allow(f"gate:{fwd}", 12, 60):
                raise ApiError(429, "Too many attempts, wait a minute")
            if not app.access_code or not hmac.compare_digest(str(d.get("code", "")).strip().encode(), app.access_code.encode()):
                time.sleep(0.4)   # slow guessing down
                raise ApiError(401, "Wrong access code", gate=True)
            v = f"{self.GATE_COOKIE}={app.gate_value}; Path=/; HttpOnly; SameSite=Lax; Max-Age=604800"
            if app.https or (self.headers.get("X-Forwarded-Proto") or "").lower() == "https":
                v += "; Secure"
            self.send_json({"ok": True}, headers={"Set-Cookie": v})

        def cookie_header(self, tok, clear=False):
            v = f"{COOKIE}={tok}; Path=/; HttpOnly; SameSite=Lax"
            v += "; Max-Age=0" if clear else "; Max-Age=1209600"
            if app.https:
                v += "; Secure"
            return {"Set-Cookie": v}

        def need(self, *roles):
            s = self.sess()
            if not s or s["role"] not in roles:
                raise ApiError(401, "Please sign in", need=roles[0])
            return s

        def student_ctx(self):
            s = self.need("student")
            st = app.db.student(s["uid"])
            if not st:
                raise ApiError(401, "Please sign in", need="student")
            return s, st

        def lang(self, d, st=None):
            l = d.get("lang") or (st or {}).get("lang") or "en"
            return l if l in LANGS else "en"

        def throttle(self, key, limit, window):
            if not app.rate.allow(f"{key}:{self.ip()}", limit, window):
                raise ApiError(429, "Too many attempts, wait a bit")

        def check_lock(self, key):
            left = app.db.locked_for(key)
            if left:
                raise ApiError(429, "locked", locked=left)

        # ---------- request entry
        def do_GET(self):
            self.dispatch("GET")

        def do_POST(self):
            self.dispatch("POST")

        def do_DELETE(self):
            self.dispatch("DELETE")

        def dispatch(self, method):
            self._body_read = False     # one handler serves several keep-alive requests
            try:
                if not sec.host_ok(self.headers.get("Host", ""), app.allowed_hosts, app.port):
                    raise ApiError(421, "Unexpected Host header (see --allow-host)")
                u = urlparse(self.path)
                route = u.path
                if app.access_code and not self.gate_ok():
                    if route == "/api/access" and method == "POST":
                        if self.headers.get("X-App") != "1":
                            raise ApiError(403, "Missing X-App header")
                        return self.h_access({})
                    if route == "/api/health":
                        return self.send_json({"ok": True})
                    if route.startswith("/api/") or method != "GET":
                        raise ApiError(401, "Access code required", gate=True)
                    return self.static(route if route in self.GATE_OPEN else "/gate.html", gate=True)
                if route.startswith("/api/"):
                    if method != "GET":
                        if self.headers.get("X-App") != "1":
                            raise ApiError(403, "Missing X-App header")
                        if not sec.origin_ok(self.headers.get("Origin"), self.headers.get("Host", "")):
                            raise ApiError(403, "Cross-origin request blocked")
                    self.api(method, route, parse_qs(u.query))
                elif method == "GET":
                    self.static(route)
                else:
                    raise ApiError(405, "Method not allowed")
            except ApiError as e:
                if method != "GET":
                    self.close_connection = True      # request body may be unread; don't reuse the socket
                    self.drain_body()
                self.send_json({"error": e.msg, **e.extra}, e.status, {"Connection": "close"} if method != "GET" else None)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            except Exception:
                log.exception("unhandled error on %s %s", method, self.path)
                try:
                    self.send_json({"error": "Server error"}, 500)
                except Exception:
                    pass

        # ---------- static
        def static(self, route, gate=False):
            if route == "/":
                route = "/index.html"
            f = (STATIC / unquote(route).lstrip("/")).resolve()
            if STATIC.resolve() not in f.parents and f != STATIC.resolve():
                raise ApiError(404, "not found")
            if not f.is_file():
                raise ApiError(404, "not found")
            data = f.read_bytes()
            ctype = {".js": "text/javascript", ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml"}.get(
                f.suffix, mimetypes.guess_type(f.name)[0] or "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") else ""))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store" if gate else "no-cache")
            if gate:
                self.send_header("X-Sana-Gate", "1")      # the service worker must not cache this page as the app
            self.end_headers()
            self.wfile.write(data)

        # ---------- API routing
        def api(self, method, route, q):
            name = route[5:].strip("/")
            if app.cloud and name.startswith("admin/"):
                raise ApiError(403, "Administration is disabled in the cloud demo")
            h = getattr(self, "h_" + name.replace("/", "_"), None)
            if not h or (method == "GET") != (name in GET_ROUTES):
                raise ApiError(404, "not found")
            h(q)

        # ================= state / auth
        def h_state(self, q):
            s = self.sess()
            out = {"version": __version__, "admin_set": app.db.admin_exists(), "local": self.is_local() and not app.cloud, "cloud": app.cloud,
                   "https": app.https, "session": None}
            if s:
                if s["role"] == "student":
                    st = app.db.student(s["uid"])
                    if st:
                        c = app.db.class_by_id(st["class_id"]) if st["class_id"] else None
                        out["session"] = {"role": "student", "name": st["name"], "lang": st["lang"], "has_pin": bool(st["pin_hash"]),
                                          "class": c and {"name": c["name"], "code": c["code"]}}
                elif s["role"] == "teacher":
                    c = app.db.class_by_id(s["class_id"])
                    out["session"] = c and {"role": "teacher", "class": {"id": c["id"], "name": c["name"], "code": c["code"], "own_only": bool(c["own_only"])}}
                elif s["role"] == "admin":
                    out["session"] = {"role": "admin"}
            self.send_json(out)

        def h_logout(self, q):
            t = self.token()
            if t:
                app.db.end_session(t)
            self.send_json({"ok": True}, headers=self.cookie_header("", clear=True))

        def h_student_login(self, q):
            d = self.json_body()
            self.throttle("login", 30, 60)
            name = re.sub(r"\s+", " ", str(d.get("name", ""))).strip()[:40]
            if len(name) < 2:
                raise ApiError(400, "Enter a name (at least 2 letters)")
            lang = self.lang(d)
            cls = None
            code = (d.get("class_code") or "").strip().upper()
            if code:
                cls = app.db.class_by_code(code)
                if not cls:
                    raise ApiError(404, "No class with this code")
            cid = cls["id"] if cls else None
            key = f"stu:{cid}:{name.lower()}"
            self.check_lock(key)
            st = app.db.find_student(name, cid)
            pin = str(d.get("pin") or "")
            if st:
                if st["pin_hash"]:
                    if not pin:
                        raise ApiError(401, "pin_required", pin_required=True)
                    if not sec.verify_secret(pin, st["pin_hash"]):
                        app.db.fail(key)
                        raise ApiError(401, "Wrong PIN", locked=app.db.locked_for(key))
                    app.db.succeed(key)
                elif not d.get("confirm_existing"):
                    # a profile without a PIN can be opened by anyone: make that visible instead of silent
                    raise ApiError(409, "exists", exists=True)
            else:
                if not d.get("create", True):
                    raise ApiError(404, "No such student")
                if app.db.student_count() >= app.max_students:
                    raise ApiError(403, "This server has reached its student limit")
                if pin and not re.fullmatch(r"\d{4,8}", pin):
                    raise ApiError(400, "PIN must be 4-8 digits")
                sid = app.db.create_student(name, pin or None, cid, lang)
                st = app.db.student(sid)
            app.db.touch(st["id"])
            tok = app.db.new_session("student", st["id"], cid)
            self.send_json({"ok": True}, headers=self.cookie_header(tok))

        def h_student_pin(self, q):
            s, st = self.student_ctx()
            d = self.json_body()
            pin = str(d.get("pin") or "")
            if st["pin_hash"] and not sec.verify_secret(str(d.get("old") or ""), st["pin_hash"]):
                raise ApiError(403, "Wrong current PIN")
            if pin and not re.fullmatch(r"\d{4,8}", pin):
                raise ApiError(400, "PIN must be 4-8 digits")
            app.db.set_student_pin(st["id"], pin or None)
            self.send_json({"ok": True, "has_pin": bool(pin)})

        def h_student_lang(self, q):
            s, st = self.student_ctx()
            l = self.lang(self.json_body())
            app.db.x("UPDATE students SET lang=? WHERE id=?", (l, st["id"]))
            self.send_json({"ok": True})

        # ================= practice
        def h_practice_next(self, q):
            s, st = self.student_ctx()
            d = self.json_body()
            tpl, level = d.get("tpl"), int(d["level"]) if d.get("level") else None
            if d.get("assignment_id"):       # the teacher's task for this class: fixes template and level
                a = app.db.assignment(int(d["assignment_id"]))
                if not a or a["class_id"] != st["class_id"]:
                    raise ApiError(404, "No such assignment")
                tpl, level = a["tpl"], a["level"]
            elif tpl and P.is_custom(tpl):
                raise ApiError(400, "Open teacher problems from the assignment list")
            try:
                r = pr.new_problem(app.db, st["id"], self.lang(d, st), tpl, level, d.get("category"), st["class_id"])
            except ValueError as e:
                raise ApiError(400, str(e))
            r["due_reviews"] = app.db.review_count(st["id"])
            self.send_json(r)

        def h_practice_item(self, q):
            s, st = self.student_ctx()
            d = self.json_body()
            try:
                self.send_json(pr.get_item(app.db, st["id"], d.get("token"), d.get("k", 0)))
            except KeyError:
                raise ApiError(404, "Unknown problem")

        def h_practice_submit(self, q):
            s, st = self.student_ctx()
            d = self.json_body()
            try:
                self.send_json(pr.submit(app.db, st["id"], str(d.get("token")), str(d.get("answer", ""))[:60], d.get("k", 0),
                                         min(int(d.get("ms") or 0), 3_600_000)))
            except KeyError:
                raise ApiError(404, "Unknown problem")

        def h_practice_giveup(self, q):
            s, st = self.student_ctx()
            d = self.json_body()
            try:
                self.send_json(pr.give_up(app.db, st["id"], str(d.get("token")), d.get("k", 0)))
            except KeyError:
                raise ApiError(404, "Unknown problem")

        def h_practice_hint(self, q):
            """Instant, template-written hint (no LLM)."""
            s, st = self.student_ctx()
            d = self.json_body()
            try:
                p, iss, _ = pr.problem_context(app.db, st["id"], str(d.get("token")), d.get("k", 0))
            except KeyError:
                raise ApiError(404, "Unknown problem")
            if iss["mode"] == "exam":
                raise ApiError(403, "No hints during an exam")
            app.db.issued_update(iss["token"], hints=iss["hints"] + 1)
            self.send_json({"hint": T.instant_hint(p)})

        def h_progress(self, q):
            s, st = self.student_ctx()
            sk = app.db.skill(st["id"])
            prog = app.db.progress(st["id"])
            prog["skill"] = {c: {"theta": round(v[0], 2), "n": v[1]} for c, v in sk.items()}
            prog["due_reviews"] = app.db.review_count(st["id"])
            lg = (q.get("lang") or [""])[0]
            prog["topics"] = app.catalog(lg if lg in P.LANGS else st["lang"])
            prog["assignments"] = app.db.assignments_for_student(st["id"], st["class_id"]) if st["class_id"] else []
            prog["misconceptions"] = [{**m, "text": P.misconception_text(m["wrong_id"], st["lang"])} for m in prog["misconceptions"]]
            prog["exams"] = app.db.q("SELECT id,finished,theta,score FROM exams WHERE student_id=? AND finished IS NOT NULL ORDER BY finished DESC LIMIT 10", (st["id"],))
            self.send_json(prog)

        # ================= exam
        def h_exam_start(self, q):
            s, st = self.student_ctx()
            self.send_json(pr.exam_start(app.db, st["id"], self.lang(self.json_body(), st)))

        def h_exam_finish(self, q):
            s, st = self.student_ctx()
            d = self.json_body()
            eid = d.get("exam_id") or app.db.open_exam(st["id"])
            try:
                self.send_json(pr.exam_finish(app.db, st["id"], int(eid)))
            except (KeyError, TypeError, ValueError):
                raise ApiError(404, "No exam")

        # ================= tutor (SSE)
        def sse_start(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True

        def sse(self, obj):
            self.wfile.write(b"data: " + json.dumps(obj, ensure_ascii=False).encode() + b"\n\n")
            self.wfile.flush()

        def h_tutor(self, q):
            s, st = self.student_ctx()
            d = self.json_body()
            self.throttle("tutor", 40, 60)
            lang = self.lang(d, st)
            try:
                p, iss, kst = pr.problem_context(app.db, st["id"], str(d.get("token")), d.get("k", 0))
            except KeyError:
                raise ApiError(404, "Unknown problem")
            if iss["mode"] == "exam":
                raise ApiError(403, "The tutor is off during an exam")
            question = T.sanitize(d.get("question"))
            mode = "hint" if d.get("mode") == "hint" else "ask"
            self.sse_start()
            if T.is_self_harm(question):
                self.sse({"t": T.SAFETY[lang]})
                self.sse({"done": True, "safety": True})
                log.warning("safety message shown to student %s", st["id"])
                return
            if mode == "ask" and T.is_answer_request(question):   # refused by template, the LLM is not asked
                self.sse({"t": T.refusal(p, lang)})
                self.sse({"done": True, "refused": True})
                return
            level = None
            if mode == "hint":
                level = min(3, iss["hints"] + 1)
                app.db.issued_update(iss["token"], hints=iss["hints"] + 1)
            snippets = []
            if d.get("books", True):
                try:
                    snippets = app.search_books(st["class_id"], (p["topic"] + " " + question).strip(), 2)
                except Exception:
                    log.exception("book search failed")
            msgs = T.build_messages(p, lang, d.get("history"), question, level, snippets)
            try:
                with app.llm.slot():
                    shown = False
                    for kind, text in T.guarded_stream(app.llm.stream(msgs), p, lang):
                        if kind == "text":
                            self.sse({"t": text})
                            shown = True
                        elif kind == "badmath":
                            self.sse({"replace": text})
                            log.info("arithmetic check replaced reply tpl=%s", iss["tpl"])
                            self.sse({"done": True, "checked": True})
                            return
                        elif kind == "leak":
                            self.sse({"replace": text})
                            log.info("leak guard fired tpl=%s", iss["tpl"])
                            self.sse({"done": True, "leak": True})
                            return
                    self.sse({"done": True, "sources": [{"book": x["book"], "page": x["page"], "file": x["file"], "lib": x["lib"]} for x in snippets]})
            except Busy:
                self.sse({"error": T.BUSY[lang], "busy": True})
            except LLMError as e:
                log.warning("tutor: LLM unavailable: %s", e)
                self.sse({"error": T.OFFLINE[lang], "offline": True})
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

        def h_tutor_rate(self, q):
            s, st = self.student_ctx()
            d = self.json_body()
            r = 1 if (d.get("rating") or 0) > 0 else -1
            iss = app.db.issued(str(d.get("token")), st["id"])
            app.db.rate(st["id"], r, iss["tpl"] if iss else "", T.sanitize(d.get("note"), 300))
            self.send_json({"ok": True})

        # ================= books (any signed-in role)
        def my_class_id(self):
            s = self.need("student", "teacher", "admin")
            if s["role"] == "student":
                st = app.db.student(s["uid"])
                return st and st["class_id"]
            return s["class_id"] if s["role"] == "teacher" else None

        def lib_view(self, lib):
            books = lib.summary()
            return {"books": books, "indexing": any(b.get("status") in ("queued", "indexing") for b in books)}

        def h_books(self, q):
            cid = self.my_class_id()
            s = self.sess()
            c = app.db.class_by_id(cid) if cid else None
            app.llm.embed_available()
            self.send_json({
                "default": {**self.lib_view(app.libs["default"]), "can_manage": s["role"] == "admin"},
                "class": c and {"name": c["name"], "own_only": bool(c["own_only"]), **self.lib_view(app.class_lib(c["code"])),
                                "can_manage": s["role"] == "teacher"},
                "embed": {"model": app.llm["embed_model"], "ok": app.llm._embed.get("ok"), "error": app.llm._embed.get("error", "")}})

        def h_books_file(self, q):
            cid = self.my_class_id()
            name = (q.get("name") or [""])[0]
            which = (q.get("lib") or ["default"])[0]
            c = app.db.class_by_id(cid) if cid else None
            lib = app.libs["default"] if which == "default" else (app.class_lib(c["code"]) if c and which == "class" else None)
            if not lib:
                raise ApiError(404, "not found")
            f = next((p for p in lib.files() if p.name == name), None)
            if not f:
                raise ApiError(404, "not found")
            ctype = {".pdf": "application/pdf", ".epub": "application/epub+zip"}.get(f.suffix.lower(), "text/plain; charset=utf-8")
            size = f.stat().st_size
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(size))
            self.send_header("Content-Disposition", "inline")
            self.send_header("Cache-Control", "private, max-age=300")
            self.end_headers()
            with open(f, "rb") as fh:
                shutil.copyfileobj(fh, self.wfile)

        def h_books_search(self, q):
            cid = self.my_class_id()
            d = self.json_body()
            query = T.sanitize(d.get("query"), 200)
            self.send_json({"results": app.search_books(cid, query, 5) if query else []})

        def manageable(self, which):
            s = self.need("teacher", "admin")
            if which == "default":
                if s["role"] != "admin":
                    raise ApiError(403, "Only the administrator can change the school library")
                return app.libs["default"]
            if s["role"] == "teacher":
                return app.class_lib(app.db.class_by_id(s["class_id"])["code"])
            c = app.db.class_by_id(int((which or "0").split(":")[-1] or 0)) if ":" in (which or "") else None
            if not c:
                raise ApiError(404, "No such class")
            return app.class_lib(c["code"])

        def h_books_upload(self, q):
            lib = self.manageable((q.get("lib") or ["class"])[0])
            name = Path((q.get("name") or [""])[0]).name
            if Path(name).suffix.lower() not in rag.SUPPORTED:
                raise ApiError(400, "Use a PDF, EPUB, TXT or MD file")
            raw = self.body(MAX_UPLOAD)
            if not raw:
                raise ApiError(400, "Empty file")
            if Path(name).suffix.lower() == ".pdf" and not raw.startswith(b"%PDF"):
                raise ApiError(400, "This does not look like a PDF")
            if Path(name).suffix.lower() == ".epub" and not raw.startswith(b"PK"):
                raise ApiError(400, "This does not look like an EPUB")
            safe = re.sub(r"[^\w .\-()]", "_", name)[:120]
            (lib.folder / (safe + ".part")).write_bytes(raw)
            os.replace(lib.folder / (safe + ".part"), lib.folder / safe)
            app.indexer.request(lib)
            self.send_json({"ok": True, "name": safe})

        def h_books_delete(self, q):
            d = self.json_body()
            lib = self.manageable(d.get("lib", "class"))
            f = next((p for p in lib.files() if p.name == d.get("name")), None)
            if not f:
                raise ApiError(404, "not found")
            f.unlink()
            app.indexer.request(lib)
            self.send_json({"ok": True})

        def h_books_mode(self, q):
            s = self.need("teacher")
            app.db.class_set_mode(s["class_id"], bool(self.json_body().get("own_only")))
            self.send_json({"ok": True})

        # ================= teacher
        def h_teacher_create(self, q):
            d = self.json_body()
            self.throttle("mkclass", 10, 3600)
            name, pin = str(d.get("name", "")).strip(), str(d.get("pin", ""))
            if len(name) < 2:
                raise ApiError(400, "Enter a class name")
            if not re.fullmatch(r"\d{4,8}", pin):
                raise ApiError(400, "Teacher PIN must be 4-8 digits")
            if len(app.db.classes()) >= 200:
                raise ApiError(403, "Class limit reached")
            c = app.db.create_class(name, pin)
            app.class_lib(c["code"])
            tok = app.db.new_session("teacher", None, c["id"])
            self.send_json({"ok": True, "code": c["code"], "name": c["name"]}, headers=self.cookie_header(tok))

        def h_teacher_login(self, q):
            d = self.json_body()
            self.throttle("tlogin", 30, 60)
            c = app.db.class_by_code(d.get("code"))
            key = f"teacher:{c['id'] if c else d.get('code')}"
            self.check_lock(key)
            if not c or not app.db.class_check_pin(c, str(d.get("pin", ""))):
                app.db.fail(key)
                raise ApiError(401, "Wrong code or PIN", locked=app.db.locked_for(key))
            app.db.succeed(key)
            tok = app.db.new_session("teacher", None, c["id"])
            self.send_json({"ok": True}, headers=self.cookie_header(tok))

        def h_teacher_overview(self, q):
            s = self.need("teacher")
            c = app.db.class_by_id(s["class_id"])
            rows = app.db.class_overview(c["id"])
            lg = (q.get("lang") or ["en"])[0]
            lg = lg if lg in LANGS else "en"
            for r in rows:
                r["skill"] = {k: round(v[0], 2) for k, v in r["skill"].items()}
                r["misconceptions"] = [{**m, "text": P.misconception_text(m["wrong_id"], lg)} for m in r["misconceptions"]]
            mistakes = [{**m, "text": P.misconception_text(m["wrong_id"], lg)} for m in app.db.class_mistakes(c["id"])]
            catalog = app.catalog(lg)
            self.send_json({"class": {"name": c["name"], "code": c["code"]}, "students": rows,
                            "ratings": app.db.rating_summary(), "mistakes": mistakes, "catalog": catalog,
                            "custom": app.db.custom_list(c["id"]), "assignments": app.db.assignments_overview(c["id"])})

        def h_teacher_custom_save(self, q):
            s = self.need("teacher")
            d = self.json_body()
            self.throttle("custom", 60, 3600)
            title, question = T.sanitize(d.get("title"), 120), T.sanitize(d.get("question"), 600)
            if len(title) < 2 or len(question) < 3:
                raise ApiError(400, "Write a title and a question")
            try:
                ans = P.parse_number(str(d.get("answer", "")))
            except Exception:
                ans = []
            if not ans:
                raise ApiError(400, "The answer must be a number")
            cat = d.get("category") if d.get("category") in P.CATEGORIES else "quantity"
            f = {"category": cat, "title": title, "context": T.sanitize(d.get("context"), 1500), "question": question,
                 "answer": ans[0], "unit": T.sanitize(d.get("unit"), 20), "solution": T.sanitize(d.get("solution"), 800),
                 "hint": T.sanitize(d.get("hint"), 300)}
            try:
                cid = app.db.custom_save(s["class_id"], f, int(d["id"]) if d.get("id") else None)
            except ValueError as e:
                raise ApiError(400, str(e))
            if not cid:
                raise ApiError(404, "No such problem")
            self.send_json({"ok": True, "id": cid})

        def h_teacher_generate(self, q):
            """AI drafts of new problems on a topic (SSE). Answers are re-computed by the server; the teacher reviews and saves."""
            s = self.need("teacher")
            d = self.json_body()
            self.throttle("pgen", 20, 3600)
            topic = T.sanitize(d.get("topic"), 120)
            if len(topic) < 3:
                raise ApiError(400, "Write a topic")
            lang = d.get("lang") if d.get("lang") in P.LANGS else "en"
            level = d.get("level") if d.get("level") in (1, 2, 3) else 2
            grade = d.get("grade") if d.get("grade") in (7, 8, 9) else 8
            n = min(5, max(1, int(d.get("count") or 3)))
            second = bool(d.get("second"))
            existing = [r["question"] for r in app.db.custom_list(s["class_id"])]
            try:
                snippets = app.search_books(s["class_id"], topic, 2)
            except Exception:
                snippets = []
            self.sse_start()
            found = []
            try:
                for rnd in range(2):                       # a second round asks only for what is still missing
                    want = n - len(found)
                    if want <= 0:
                        break
                    self.sse({"status": "writing", "round": rnd + 1})
                    msgs = pgen.build_messages(topic, lang, level, want, snippets, existing + [f["question"] for f in found], grade)
                    text, last = "", 0
                    with app.llm.slot():
                        for delta in app.llm.stream(msgs, max_tokens=2600):
                            text += delta
                            if len(text) - last > 60:      # keeps the connection (and any tunnel) alive and shows progress
                                last = len(text)
                                self.sse({"tick": last})
                    drafts = pgen.parse_reply(text, existing + [f["question"] for f in found], lang)
                    log.info("problem maker round %d: %d of %d drafts passed the check (%s)", rnd + 1, len(drafts), want, topic)
                    for dr in drafts[:want]:
                        dr["second"] = None
                        if second:
                            self.sse({"status": "checking"})
                            try:
                                with app.llm.slot():
                                    sol = "".join(app.llm.stream(pgen.solve_messages(dr["context"], dr["question"], lang), max_tokens=900))
                                got = pgen.parse_solve(sol)
                                dr["second"] = None if got is None else pgen.agrees(got, dr["answer"])
                            except (Busy, LLMError):
                                dr["second"] = None
                        found.append(dr)
                        self.sse({"draft": dr})
                self.sse({"done": True, "asked": n, "found": len(found), "sources": [{"book": x["book"], "page": x["page"]} for x in snippets]})
            except Busy:
                self.sse({"error": T.BUSY[lang], "busy": True})
            except LLMError as e:
                log.warning("problem maker: LLM unavailable: %s", e)
                self.sse({"error": T.OFFLINE[lang], "offline": True})
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

        def h_teacher_custom_delete(self, q):
            s = self.need("teacher")
            if not app.db.custom_delete(s["class_id"], int(self.json_body().get("id") or 0)):
                raise ApiError(404, "No such problem")
            self.send_json({"ok": True})

        def h_teacher_assign(self, q):
            s = self.need("teacher")
            d = self.json_body()
            tpl = str(d.get("tpl", ""))
            if P.is_custom(tpl):
                row = app.db.custom_get(P.custom_id(tpl))
                if not row or row["class_id"] != s["class_id"]:
                    raise ApiError(404, "No such problem")
                level, title = 2, row["title"]
            elif tpl in P.TEMPLATES:
                level = P.nearest_level(tpl, int(d.get("level") or 2))
                title = P.generate(tpl, level, "en", 1)["title"]
            else:
                raise ApiError(400, "Unknown template")
            title = T.sanitize(d.get("title"), 80) or title
            count = 1 if P.is_custom(tpl) else max(1, min(20, int(d.get("count") or 3)))
            due = None
            if d.get("due_days") not in (None, ""):
                due = time.time() + max(0, min(120, float(d["due_days"]))) * 86400
            aid = app.db.assignment_add(s["class_id"], title, tpl, level, count, due)
            self.send_json({"ok": True, "id": aid})

        def h_teacher_unassign(self, q):
            s = self.need("teacher")
            if not app.db.assignment_delete(s["class_id"], int(self.json_body().get("id") or 0)):
                raise ApiError(404, "No such assignment")
            self.send_json({"ok": True})

        def teacher_student(self, d):
            s = self.need("teacher", "admin")
            st = app.db.student(int(d.get("id") or 0))
            if not st or (s["role"] == "teacher" and st["class_id"] != s["class_id"]):
                raise ApiError(404, "No such student")
            return st

        def h_teacher_reset_pin(self, q):
            d = self.json_body()
            st = self.teacher_student(d)
            pin = str(d.get("pin") or "")
            if pin and not re.fullmatch(r"\d{4,8}", pin):
                raise ApiError(400, "PIN must be 4-8 digits")
            app.db.set_student_pin(st["id"], pin or None)
            self.send_json({"ok": True})

        def h_teacher_delete_student(self, q):
            st = self.teacher_student(self.json_body())
            app.db.delete_student(st["id"])
            self.send_json({"ok": True})

        def h_teacher_export(self, q):
            st = self.teacher_student({"id": (q.get("id") or ["0"])[0]})
            body = json.dumps(app.db.export_student(st["id"]), ensure_ascii=False, indent=1).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="student-{st["id"]}.json"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def h_teacher_set_pin(self, q):
            s = self.need("teacher")
            pin = str(self.json_body().get("pin", ""))
            if not re.fullmatch(r"\d{4,8}", pin):
                raise ApiError(400, "PIN must be 4-8 digits")
            app.db.class_set_pin(s["class_id"], pin)
            self.send_json({"ok": True})

        # ================= admin
        def h_admin_setup(self, q):
            d = self.json_body()
            if app.db.admin_exists():
                raise ApiError(403, "Administrator password is already set")
            if not self.is_local():
                raise ApiError(403, "Set the administrator password on the PC that runs the server")
            pw = str(d.get("password", ""))
            if len(pw) < 8:
                raise ApiError(400, "Use at least 8 characters")
            app.db.admin_set(pw)
            tok = app.db.new_session("admin", None, None, ttl=8 * 3600)
            self.send_json({"ok": True}, headers=self.cookie_header(tok))

        def h_admin_login(self, q):
            d = self.json_body()
            self.throttle("alogin", 20, 60)
            key = "admin"
            self.check_lock(key)
            if not app.db.admin_check(str(d.get("password", ""))):
                app.db.fail(key)
                raise ApiError(401, "Wrong password", locked=app.db.locked_for(key))
            app.db.succeed(key)
            tok = app.db.new_session("admin", None, None, ttl=8 * 3600)
            self.send_json({"ok": True}, headers=self.cookie_header(tok))

        def h_admin_config(self, q):
            self.need("admin")
            self.send_json({"config": app.llm.public(), "status": app.llm.status(), "lan": f"http://{lan_ip()}:{app.port}",
                            "students": app.db.student_count(), "max_students": app.max_students, "queue": app.llm.queue_depth()})

        def h_admin_config_set(self, q):
            self.need("admin")
            d = self.json_body()
            try:
                kw = {k: d[k] for k in ("llm_url", "model", "embed_model", "temperature", "max_tokens", "ctx_tokens", "max_concurrent", "timeout", "extra_urls") if k in d}
                if d.get("api_key") is not None and d.get("api_key") != "":
                    kw["api_key"] = d["api_key"]
                if d.get("clear_key"):
                    kw["api_key"] = ""
                app.llm.update(**kw)
            except (ValueError, TypeError) as e:
                raise ApiError(400, str(e))
            for lib in app.libs.values():
                app.indexer.request(lib)
            self.send_json({"ok": True, "status": app.llm.status()})

        def h_admin_scan(self, q):
            self.need("admin")
            self.throttle("scan", 3, 60)
            self.send_json({"found": app.llm.scan(), "subnet": lan_ip().rsplit(".", 1)[0] + ".0/24"})

        def h_admin_classes(self, q):
            self.need("admin")
            self.send_json({"classes": app.db.classes(), "students": app.db.students(), "ratings": app.db.rating_summary()})

        def h_admin_delete_class(self, q):
            self.need("admin")
            cid = int(self.json_body().get("id") or 0)
            c = app.db.class_by_id(cid)
            if not c:
                raise ApiError(404, "No such class")
            app.db.delete_class(cid)
            shutil.rmtree(app.data / "classes" / c["code"], ignore_errors=True)
            app.libs.pop(c["code"], None)
            self.send_json({"ok": True})

        def h_admin_set_class_pin(self, q):
            self.need("admin")
            d = self.json_body()
            if not re.fullmatch(r"\d{4,8}", str(d.get("pin", ""))):
                raise ApiError(400, "PIN must be 4-8 digits")
            app.db.class_set_pin(int(d.get("id") or 0), str(d["pin"]))
            self.send_json({"ok": True})

        def h_admin_backup(self, q):
            self.need("admin")
            self.send_json({"ok": True, "file": app.backup()})

        def h_admin_status(self, q):
            self.need("admin")
            self.send_json(app.status())

        def h_admin_backup_dir(self, q):
            self.need("admin")
            path = str(self.json_body().get("path", "")).strip()
            if path and not Path(path).is_dir():
                raise ApiError(400, "That folder does not exist on the server PC")
            app.db.set_meta("backup_dir", path)
            self.send_json({"ok": True, "copied": app.copy_external(app.data / "backups" / app.backup()) if path else False})

        def h_admin_usage(self, q):
            self.need("admin")
            days = max(1, min(365, int((q.get("days") or ["30"])[0] or 30)))
            rows = app.db.usage_rows(days)
            cols = ["class", "students", "active_students", "attempts", "correct_pct", "hints_used", "minutes"]
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(cols)
            for r in rows:
                w.writerow([r[c] for c in cols])
            body = ("\ufeff" + out.getvalue()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="sana-usage-{days}d.csv"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def h_admin_reports(self, q):
            self.need("admin")
            self.send_json({"reports": app.db.reports()})

        def h_admin_password(self, q):
            self.need("admin")
            pw = str(self.json_body().get("password", ""))
            if len(pw) < 8:
                raise ApiError(400, "Use at least 8 characters")
            app.db.admin_set(pw)
            self.send_json({"ok": True})

        def h_health(self, q):
            out = {"ok": True, "version": __version__, "uptime": int(time.time() - app.started)}
            if app.cloud:   # read-only AI status instead of the admin page
                st = app.llm.status()
                out["ai"] = {"ok": st["ok"], "model": st.get("model"), "error": st.get("error")}
            self.send_json(out)

    return Handler


GET_ROUTES = {"state", "progress", "books", "books/file", "teacher/overview", "teacher/export", "admin/config",
              "admin/scan", "admin/classes", "health", "admin/status", "admin/usage", "admin/reports"}
# routes that read but need a body are POST: keep their names out of GET_ROUTES
GET_ROUTES -= {"admin/scan"}      # scanning probes the network: POST only (CSRF-protected), never a link


def serve(app: App, cert=None, key=None):
    Handler = make_handler(app)
    srv = ThreadingHTTPServer((app.host, app.port), Handler)
    srv.daemon_threads = True
    if cert and key:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=app.maintenance_loop, daemon=True).start()
    return srv

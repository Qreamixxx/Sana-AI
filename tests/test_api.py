import http.client, json, shutil, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from sana import problems as P
from sana.server import App, serve


class FakeLLM(BaseHTTPRequestHandler):
    reply = ["Think about ", "the unit price first."]

    def log_message(self, *a): pass

    def do_GET(self):
        body = json.dumps({"data": [{"id": "fake-chat"}, {"id": "bge-m3"}]}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); self.rfile.read(n)
        if self.path.endswith("/embeddings"):
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for t in FakeLLM.reply:
            self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {"content": t}}]}).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")


class Client:
    def __init__(self, port):
        self.port, self.cookie = port, None

    def req(self, method, path, body=None, headers=None, raw=False):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        h = {"X-App": "1", "Content-Type": "application/json"}
        if self.cookie:
            h["Cookie"] = self.cookie
        h.update(headers or {})
        data = body if isinstance(body, (bytes, type(None))) else json.dumps(body)
        c.request(method, path, data, h)
        r = c.getresponse()
        payload = r.read()
        sc = r.getheader("Set-Cookie")
        if sc and "Max-Age=0" not in sc:
            self.cookie = sc.split(";")[0]
        elif sc:
            self.cookie = None
        c.close()
        if raw:
            return r.status, payload
        try:
            return r.status, json.loads(payload)
        except ValueError:
            return r.status, payload

    def post(self, path, body=None, **kw): return self.req("POST", path, body or {}, **kw)
    def get(self, path, **kw): return self.req("GET", path, **kw)


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.llm_srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeLLM)
        threading.Thread(target=cls.llm_srv.serve_forever, daemon=True).start()
        cls.app = App(cls.tmp / "data", cls.tmp / "books", "127.0.0.1", 0)
        cls.app.llm.update(llm_url=f"http://127.0.0.1:{cls.llm_srv.server_port}", model="fake-chat", embed_model="")
        cls.srv = serve(cls.app)
        cls.app.port = cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_port

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.llm_srv.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def student(self, name="Ayan", pin=None, code=None, lang="en"):
        c = Client(self.port)
        st, r = c.post("/api/student/login", {"name": name, "pin": pin, "class_code": code, "lang": lang})
        self.assertEqual(st, 200, r)
        return c

    # ---- protections
    def test_csrf_and_host(self):
        c = Client(self.port)
        self.assertEqual(c.req("POST", "/api/student/login", {"name": "Eve"}, headers={"X-App": ""})[0], 403)
        self.assertEqual(c.post("/api/student/login", {"name": "Eve"}, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(c.get("/api/state", headers={"Host": "evil.example.com"})[0], 421)
        self.assertEqual(c.get("/api/state")[0], 200)
        self.assertEqual(c.req("POST", "/api/admin/scan", {})[0], 401)

    def test_static_traversal(self):
        c = Client(self.port)
        self.assertEqual(c.get("/..%2f..%2fserver.py")[0], 404)
        self.assertEqual(c.get("/%2e%2e/server.py")[0], 404)

    def test_requires_session(self):
        c = Client(self.port)
        for path in ("/api/practice/next", "/api/exam/start", "/api/tutor"):
            self.assertEqual(c.post(path)[0], 401, path)
        self.assertEqual(c.get("/api/books")[0], 401)
        self.assertEqual(c.get("/api/progress")[0], 401)

    # ---- student flow
    def test_practice_flow_hides_answer(self):
        c = self.student("Flow")
        st, r = c.post("/api/practice/next", {"lang": "ru", "tpl": "percent", "level": 2})
        self.assertEqual(st, 200)
        blob = json.dumps(r, ensure_ascii=False)
        self.assertNotIn('"steps"', blob); self.assertNotIn('"answer":', blob)
        tok = r["token"]
        st, h = c.post("/api/practice/hint", {"token": tok})
        self.assertTrue(h["hint"])
        p, _, _ = __import__("sana.practice", fromlist=["x"]).problem_context(self.app.db, self.app.db.find_student("Flow")["id"], tok)
        raw = str(p["answer"]["correct"]) if p["answer"]["type"] == "choice" else P.answer_text(p)
        st, out = c.post("/api/practice/submit", {"token": tok, "answer": raw})
        self.assertTrue(out["correct"] and out["done"])
        st, prog = c.get("/api/progress")
        self.assertEqual(sum(x["n"] for x in prog["by_category"]), 1)

    def test_other_students_token_unusable(self):
        a, b = self.student("Ann"), self.student("Bob")
        tok = a.post("/api/practice/next", {})[1]["token"]
        self.assertEqual(b.post("/api/practice/submit", {"token": tok, "answer": "1"})[0], 404)

    def test_pin_and_lockout(self):
        self.student("Pinny", pin="4321")
        c = Client(self.port)
        st, r = c.post("/api/student/login", {"name": "Pinny"})
        self.assertEqual((st, r.get("pin_required")), (401, True))
        for _ in range(5):
            c.post("/api/student/login", {"name": "Pinny", "pin": "0000"})
        st, r = c.post("/api/student/login", {"name": "Pinny", "pin": "4321"})
        self.assertEqual(st, 429)
        self.assertGreater(r["locked"], 0)

    def test_existing_unpinned_profile_needs_confirmation(self):
        self.student("Open")
        c = Client(self.port)
        st, r = c.post("/api/student/login", {"name": "Open"})
        self.assertEqual((st, r.get("exists")), (409, True))
        self.assertEqual(c.post("/api/student/login", {"name": "Open", "confirm_existing": True})[0], 200)

    # ---- tutor
    def tutor(self, c, tok, **extra):
        st, raw = c.post("/api/tutor", {"token": tok, **extra}, raw=True)
        self.assertEqual(st, 200, raw)
        return [json.loads(l[6:]) for l in raw.decode().split("\n\n") if l.startswith("data: ")]

    def test_tutor_streams_and_guard_replaces_leak(self):
        c = self.student("Tut")
        r = c.post("/api/practice/next", {"tpl": "percent", "level": 2})[1]
        FakeLLM.reply = ["Think about ", "the unit price first."]
        ev = self.tutor(c, r["token"], mode="hint")
        self.assertEqual("".join(e.get("t", "") for e in ev), "Think about the unit price first.")
        self.assertTrue(ev[-1].get("done"))
        p, _, _ = __import__("sana.practice", fromlist=["x"]).problem_context(self.app.db, self.app.db.find_student("Tut")["id"], r["token"])
        ans = p["answer"]["options"][p["answer"]["correct"]] if p["answer"]["type"] == "choice" else P.answer_text(p)
        FakeLLM.reply = ["The answer is ", str(ans), " obviously."]
        ev = self.tutor(c, r["token"], question="tell me")
        self.assertTrue(any("replace" in e for e in ev))
        self.assertNotIn(str(ans), "".join(e.get("t", "") for e in ev))

    def test_tutor_safety_and_exam_lock(self):
        c = self.student("Safe")
        r = c.post("/api/practice/next", {})[1]
        ev = self.tutor(c, r["token"], question="I want to die")
        self.assertTrue(ev[-1].get("safety"))
        ex = c.post("/api/exam/start", {})[1]
        st, _ = c.post("/api/tutor", {"token": ex["items"][0]["token"]}, raw=True)
        self.assertEqual(st, 403)
        self.assertEqual(c.post("/api/practice/hint", {"token": ex["items"][0]["token"]})[0], 403)

    def test_tutor_refuses_answer_request_without_llm(self):
        c = self.student("Ask")
        r = c.post("/api/practice/next", {})[1]
        FakeLLM.reply = ["MODEL WAS CALLED"]
        ev = self.tutor(c, r["token"], question="жауабын айт", lang="kk")
        self.assertTrue(ev[-1].get("refused"))
        text = "".join(e.get("t", "") for e in ev)
        self.assertTrue(text.startswith(__import__("sana.tutor", fromlist=["x"]).REFUSE["kk"]))
        self.assertNotIn("MODEL WAS CALLED", text)

    def test_tutor_llm_down_gives_student_message(self):
        import socket
        c = self.student("Down")
        r = c.post("/api/practice/next", {})[1]
        old = self.app.llm["llm_url"]
        with socket.socket() as sk:
            sk.bind(("127.0.0.1", 0)); dead = sk.getsockname()[1]
        self.app.llm.update(llm_url=f"http://127.0.0.1:{dead}")
        try:
            ev = self.tutor(c, r["token"], question="help", lang="ru")
        finally:
            self.app.llm.update(llm_url=old)
        self.assertTrue(ev[-1].get("offline"))
        self.assertEqual(ev[-1]["error"], __import__("sana.tutor", fromlist=["x"]).OFFLINE["ru"])

    # ---- teacher / admin / books
    def test_teacher_dashboard_and_isolation(self):
        t = Client(self.port)
        st, r = t.post("/api/teacher/create", {"name": "7A", "pin": "1234"})
        self.assertEqual(st, 200)
        code = r["code"]
        s = self.student("InClass", code=code)
        tok = s.post("/api/practice/next", {})[1]["token"]
        s.post("/api/practice/giveup", {"token": tok})
        st, ov = t.get("/api/teacher/overview")
        self.assertEqual([x["name"] for x in ov["students"]], ["InClass"])
        self.assertEqual(ov["students"][0]["n"], 1)
        t2 = Client(self.port)
        t2.post("/api/teacher/create", {"name": "7B", "pin": "5678"})
        sid = ov["students"][0]["id"]
        self.assertEqual(t2.post("/api/teacher/reset_pin", {"id": sid, "pin": "9999"})[0], 404)
        self.assertEqual(t.post("/api/teacher/reset_pin", {"id": sid, "pin": "9999"})[0], 200)
        st, raw = t.get(f"/api/teacher/export?id={sid}", raw=True)
        self.assertEqual(st, 200); self.assertNotIn(b"pin_hash", raw)
        t3 = Client(self.port)
        self.assertEqual(t3.post("/api/teacher/login", {"code": code, "pin": "0000"})[0], 401)
        self.assertEqual(t3.post("/api/teacher/login", {"code": code, "pin": "1234"})[0], 200)
        # student cannot see teacher data
        self.assertEqual(s.get("/api/teacher/overview")[0], 401)

    def test_home_stats_and_topic_picker(self):
        s = self.student("Picker")
        st, prog = s.get("/api/progress?lang=ru")
        self.assertEqual(st, 200)
        self.assertEqual(prog["today"], {"n": 0, "ok": 0})
        self.assertGreaterEqual(len(prog["topics"]), 25)
        t = next(x for x in prog["topics"] if x["tpl"] == "percent")
        self.assertEqual(t["category"], "quantity")
        self.assertRegex(t["title"], "[А-Яа-я]")                        # titles follow ?lang=
        st, r = s.post("/api/practice/next", {"tpl": "percent", "level": 3})
        self.assertEqual(st, 200)
        self.assertEqual((r["problem"]["category"], r["problem"]["level"]), ("quantity", 3))
        self.assertEqual(s.post("/api/practice/next", {"tpl": "no_such"})[0], 400)

    def test_exam_trend_for_student_and_class(self):
        import time
        s = self.student("Trendy")
        st, prog = s.get("/api/progress?lang=en")
        self.assertEqual(len(prog["exam_trend"]), 13)
        self.assertTrue(all(w["avg"] is None for w in prog["exam_trend"]))
        db = self.app.db
        me = db.one("SELECT id FROM students WHERE name=?", ("Trendy",))["id"]
        now = time.time()
        for ago_days, score in ((2, 0.5), (3, 0.7), (40, 0.4), (200, 0.9)):    # the last one is older than 3 months
            eid = db.exam_new(me, [], 30)
            db.x("UPDATE exams SET finished=?, theta=0, score=? WHERE id=?", (now - ago_days * 86400, score, eid))
        tr = db.exam_trend(sid=me)
        vals = [w["avg"] for w in tr if w["avg"] is not None]
        self.assertEqual(sorted(vals), [0.4, 0.6])                              # this week averaged, 200-day-old exam ignored
        self.assertEqual(tr[-1]["n"], 2)
        self.assertEqual(len(db.practice_trend(1)), 13)

    def test_ai_problem_maker_checks_answers(self):
        good = {"title": "Sale", "context": "A bike costs 12500 tenge. A 20% discount, then 300 tenge delivery.", "question": "What is the final price?",
                "expr": "0.8*12500+300", "answer": 10300, "unit": "tenge", "hint": "Take the discount first.", "solution": "12500 x 0.8 = 10000; + 300", "category": "quantity"}
        wrong = {**good, "title": "Wrong", "question": "Another question here?", "answer": 9999}
        good2 = {**good, "title": "Pens", "context": "A pack has 24 pens and costs 1800 tenge.", "question": "What is the price of one pen?",
                 "expr": "1800/24", "answer": 75, "hint": "The answer is 75."}
        replies = [json.dumps({"problems": [good, wrong]}), json.dumps({"problems": [good2]})]
        calls = []

        def fake(msgs, max_tokens=None):
            calls.append(msgs)
            return iter([replies[min(len(calls), 2) - 1]])
        t = Client(self.port)
        t.post("/api/teacher/create", {"name": "Gen", "pin": "1234"})
        self.assertEqual(t.post("/api/teacher/generate", {"topic": "x"})[0], 400)
        orig = self.app.llm.stream
        self.app.llm.stream = fake
        try:
            st, raw = t.req("POST", "/api/teacher/generate", {"topic": "percentages", "lang": "en", "count": 2}, raw=True)
        finally:
            self.app.llm.stream = orig
        self.assertEqual(st, 200)
        evs = [json.loads(b[5:]) for b in raw.decode().split("\n\n") if b.startswith("data:")]
        drafts = [e["draft"] for e in evs if "draft" in e]
        self.assertEqual([d["title"] for d in drafts], ["Sale", "Pens"])      # wrong answer dropped, missing one re-requested
        self.assertEqual(len(calls), 2)
        self.assertEqual(drafts[1]["hint"], "")                                # a hint that gives the answer away is removed
        self.assertTrue(evs[-1]["done"] and evs[-1]["found"] == 2)
        self.assertEqual(t.post("/api/teacher/custom_save", drafts[0])[0], 200)
        self.assertEqual(Client(self.port).post("/api/teacher/generate", {"topic": "percentages"})[0], 401)

    def test_teacher_problems_and_assignments(self):
        t = Client(self.port)
        code = t.post("/api/teacher/create", {"name": "8A", "pin": "1234"})[1]["code"]
        t2 = Client(self.port)
        code2 = t2.post("/api/teacher/create", {"name": "8B", "pin": "5678"})[1]["code"]
        self.assertEqual(t.post("/api/teacher/custom_save", {"title": "x", "question": "q", "answer": "abc"})[0], 400)
        st, r = t.post("/api/teacher/custom_save", {"title": "Bazaar", "context": "Apples cost 250 tenge per kg.",
                       "question": "How much do 3 kg cost?", "answer": "750", "unit": "tenge", "solution": "3 x 250 = 750", "hint": "Multiply."})
        self.assertEqual(st, 200, r)
        cid = r["id"]
        st, r = t.post("/api/teacher/assign", {"tpl": f"custom:{cid}", "due_days": 3})
        self.assertEqual(st, 200, r)
        aid = r["id"]
        st, r = t.post("/api/teacher/assign", {"tpl": "percent", "level": 2, "count": 2, "title": "Percent drill"})
        aid2 = r["id"]
        # other class cannot assign or edit it
        self.assertEqual(t2.post("/api/teacher/assign", {"tpl": f"custom:{cid}"})[0], 404)
        self.assertEqual(t2.post("/api/teacher/custom_delete", {"id": cid})[0], 404)
        s = self.student("Pupil", code=code)
        other = self.student("Stranger", code=code2)
        self.assertEqual(other.post("/api/practice/next", {"assignment_id": aid})[0], 404)
        self.assertEqual(s.post("/api/practice/next", {"tpl": f"custom:{cid}"})[0], 400)   # only through the assignment
        st, prog = s.get("/api/progress")
        self.assertEqual({a["title"] for a in prog["assignments"]}, {"Bazaar", "Percent drill"})
        st, r = s.post("/api/practice/next", {"assignment_id": aid})
        self.assertEqual(st, 200, r)
        self.assertNotIn("750", json.dumps(r))
        self.assertEqual(r["problem"]["title"], "Bazaar")
        tok = r["token"]
        self.assertEqual(s.post("/api/practice/submit", {"token": tok, "answer": "700"})[1]["correct"], False)
        out = s.post("/api/practice/submit", {"token": tok, "answer": "750"})[1]
        self.assertTrue(out["correct"] and out["done"])
        done = {a["title"]: a["done"] for a in s.get("/api/progress")[1]["assignments"]}
        self.assertEqual(done["Bazaar"], 1)
        self.assertEqual(done["Percent drill"], 0)
        ov = t.get("/api/teacher/overview?lang=kk")[1]
        self.assertEqual(next(a for a in ov["assignments"] if a["id"] == aid)["finished"], 1)
        self.assertTrue(ov["catalog"] and ov["custom"][0]["title"] == "Bazaar")
        # editing keeps the id; deleting removes the assignment too
        self.assertEqual(t.post("/api/teacher/custom_save", {"id": cid, "title": "Bazaar 2", "question": "How much do 4 kg cost?", "answer": "1000"})[0], 200)
        self.assertEqual(t.post("/api/teacher/custom_delete", {"id": cid})[0], 200)
        ids = [a["id"] for a in t.get("/api/teacher/overview")[1]["assignments"]]
        self.assertNotIn(aid, ids)
        self.assertEqual(t.post("/api/teacher/unassign", {"id": aid2})[0], 200)

    def test_admin_setup_config_and_book_access(self):
        a = Client(self.port)
        st, r = a.post("/api/admin/setup", {"password": "short"})
        self.assertEqual(st, 400)
        self.assertEqual(a.post("/api/admin/setup", {"password": "correct horse"})[0], 200)
        self.assertEqual(Client(self.port).post("/api/admin/setup", {"password": "another one"})[0], 403)
        st, cfg = a.get("/api/admin/config")
        self.assertTrue(cfg["status"]["ok"])
        self.assertNotIn("sk-", json.dumps(cfg))
        self.assertEqual(self.student("Nosy").get("/api/admin/config")[0], 401)
        # upload a default book, then it is only visible to signed-in users
        txt = ("Пайыз дегеніміз санның жүзден бір бөлігі.\n" * 30).encode()
        st, r = a.req("POST", "/api/books/upload?lib=default&name=kk.txt", txt)
        self.assertEqual(st, 200, r)
        self.app.libs["default"].sync()
        self.assertEqual(Client(self.port).get("/api/books/file?lib=default&name=kk.txt")[0], 401)
        s = self.student("Reader")
        st, raw = s.get("/api/books/file?lib=default&name=kk.txt", raw=True)
        self.assertEqual(st, 200)
        self.assertEqual(s.get("/api/books/file?lib=default&name=../../x")[0], 404)
        self.assertEqual(s.req("POST", "/api/books/upload?lib=default&name=a.txt", b"x")[0], 401)
        # status page, usage CSV, external backup copy
        self.assertEqual(s.get("/api/admin/status")[0], 401)
        st, stat = a.get("/api/admin/status")
        self.assertEqual(st, 200)
        self.assertTrue(stat["ai"]["ok"] and stat["ai"]["servers"])
        self.assertIn("free_gb", stat["disk"])
        st, raw = a.get("/api/admin/usage?days=7", raw=True)
        self.assertEqual(st, 200)
        self.assertIn(b"class,students", raw)
        self.assertEqual(s.get("/api/admin/usage")[0], 401)
        usb = Path(tempfile.mkdtemp())
        self.assertEqual(a.post("/api/admin/backup_dir", {"path": str(usb / "nope")})[0], 400)
        st, r = a.post("/api/admin/backup_dir", {"path": str(usb)})
        self.assertEqual(st, 200, r)
        self.assertTrue(list(usb.glob("sana-*.db")))
        self.assertTrue(a.get("/api/admin/status")[1]["backup"]["external_last"])
        shutil.rmtree(usb, ignore_errors=True)
        st, res = s.post("/api/books/search", {"query": "санның пайызы"})
        self.assertTrue(res["results"])

    def test_exam_over_api(self):
        c = self.student("Examinee")
        ex = c.post("/api/exam/start", {})[1]
        self.assertGreaterEqual(len(ex["items"]), 12)
        it = ex["items"][0]
        st, out = c.post("/api/practice/submit", {"token": it["token"], "k": it["k"], "answer": "1"})
        self.assertTrue(out.get("saved") or out.get("valid") is False)
        st, res = c.post("/api/exam/finish", {"exam_id": ex["exam_id"]})
        self.assertEqual(st, 200)
        self.assertIn("band", res)



class CloudModeTests(unittest.TestCase):
    """SPACE_HOST set (Hugging Face): no administration over the API, students and teachers unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.llm_srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeLLM)
        threading.Thread(target=cls.llm_srv.serve_forever, daemon=True).start()
        cls.app = App(cls.tmp / "data", cls.tmp / "books", "127.0.0.1", 0, cloud=True)
        cls.app.llm.update(llm_url=f"http://127.0.0.1:{cls.llm_srv.server_port}", model="fake-chat", embed_model="", api_key="secret-key")
        cls.srv = serve(cls.app)
        cls.app.port = cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_port

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.llm_srv.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_admin_api_is_closed_even_from_localhost(self):
        c = Client(self.port)
        self.assertEqual(c.post("/api/admin/setup", {"password": "longpassword"})[0], 403)
        self.assertFalse(self.app.db.admin_exists())
        self.assertEqual(c.post("/api/admin/login", {"password": "longpassword"})[0], 403)
        self.assertEqual(c.post("/api/admin/config_set", {"llm_url": "http://evil.example", "model": "x"})[0], 403)
        self.assertEqual(c.get("/api/admin/config")[0], 403)
        self.assertEqual(self.app.llm["llm_url"], f"http://127.0.0.1:{self.llm_srv.server_port}/v1")
        self.assertEqual(self.app.llm["model"], "fake-chat")
        st, r = c.get("/api/state")
        self.assertTrue(r["cloud"]); self.assertFalse(r["local"])

    def test_read_only_ai_status(self):
        st, r = Client(self.port).get("/api/health")
        self.assertEqual(st, 200)
        self.assertEqual(r["ai"], {"ok": True, "model": "fake-chat", "error": None})
        self.assertNotIn("secret-key", json.dumps(r))

    def test_student_and_teacher_work(self):
        t = Client(self.port)
        st, r = t.post("/api/teacher/create", {"name": "7A", "pin": "1234"})
        self.assertEqual(st, 200, r)
        self.assertEqual(t.get("/api/teacher/overview")[0], 200)
        c = Client(self.port)
        self.assertEqual(c.post("/api/student/login", {"name": "Cloud", "class_code": r["code"]})[0], 200)
        p = c.post("/api/practice/next", {})[1]
        FakeLLM.reply = ["Look at ", "the data first."]
        st, raw = c.post("/api/tutor", {"token": p["token"], "question": "help"}, raw=True)
        self.assertEqual(st, 200)
        events = [json.loads(l[6:]) for l in raw.decode().split("\n\n") if l.startswith("data: ")]
        self.assertIn("the data first.", "".join(e.get("t", "") for e in events))


if __name__ == "__main__":
    unittest.main()


class AccessGateTests(unittest.TestCase):
    """SANA_ACCESS_CODE set: nothing but the gate page works until the code is entered."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.app = App(cls.tmp / "data", cls.tmp / "books", "127.0.0.1", 0, access_code="open-sesame-1")
        cls.srv = serve(cls.app)
        cls.app.port = cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_port

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_blocked_without_code(self):
        c = Client(self.port)
        st, body = c.get("/api/me", raw=True)
        self.assertEqual(st, 401)
        self.assertIn(b'"gate"', body)
        st, page = c.get("/", raw=True)
        self.assertEqual(st, 200)
        self.assertIn(b"gate.js", page)                      # the gate page, not the app
        st, page = c.get("/app.js", raw=True)
        self.assertIn(b"gate.js", page)                      # app code is not served either
        self.assertEqual(c.post("/api/student/join", {"name": "x"})[0], 401)
        self.assertEqual(c.get("/api/health")[1], {"ok": True})   # nothing about the LLM leaks

    def test_wrong_code_rejected_and_right_code_opens(self):
        c = Client(self.port)
        self.assertEqual(c.post("/api/access", {"code": "nope"})[0], 401)
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        conn.request("POST", "/api/access", json.dumps({"code": "open-sesame-1"}), {"X-App": "1", "Content-Type": "application/json"})
        r = conn.getresponse(); r.read()
        self.assertEqual(r.status, 200)
        sc = r.getheader("Set-Cookie")
        conn.close()
        self.assertIn("HttpOnly", sc)
        self.assertNotIn("open-sesame-1", sc)
        gate = sc.split(";")[0]
        st, page = Client(self.port).req("GET", "/", headers={"Cookie": gate}, raw=True)
        self.assertEqual(st, 200)
        self.assertNotIn(b"gate.js", page)                   # real app now
        self.assertEqual(Client(self.port).req("GET", "/api/health", headers={"Cookie": gate})[0], 200)
        self.assertEqual(Client(self.port).req("GET", "/api/me", headers={"Cookie": "sana_gate=" + "0" * 64})[0], 401)

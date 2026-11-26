import time, unittest
from sana.db import DB
from sana import practice as pr, problems as P, security as sec, skill as SK


def solve_raw(p):
    a = p["answer"]
    return str(a["correct"]) if a["type"] == "choice" else P.answer_text(p)


def wrong_raw(p):
    a = p["answer"]
    return str((a["correct"] + 1) % len(a["options"])) if a["type"] == "choice" else "-98765"


class Security(unittest.TestCase):
    def test_hash(self):
        h = sec.hash_secret("1234")
        self.assertTrue(sec.verify_secret("1234", h))
        self.assertFalse(sec.verify_secret("1235", h))
        self.assertFalse(sec.verify_secret("x", None))

    def test_host_origin(self):
        self.assertTrue(sec.host_ok("192.168.1.5:8080", set(), 8080))
        self.assertTrue(sec.host_ok("localhost:8080", set(), 8080))
        self.assertFalse(sec.host_ok("evil.example.com", set(), 8080))
        self.assertTrue(sec.origin_ok(None, "a:1"))
        self.assertTrue(sec.origin_ok("http://a:1", "a:1"))
        self.assertFalse(sec.origin_ok("http://evil.com", "a:1"))

    def test_lockout(self):
        d = DB(":memory:")
        for _ in range(sec.LOCK_AFTER):
            d.fail("k")
        self.assertGreater(d.locked_for("k"), 0)
        d.succeed("k")
        self.assertEqual(d.locked_for("k"), 0)

    def test_rate(self):
        r = sec.RateLimiter()
        self.assertTrue(all(r.allow("a", 3, 10) for _ in range(3)))
        self.assertFalse(r.allow("a", 3, 10))


class Skill(unittest.TestCase):
    def test_theta_moves(self):
        self.assertGreater(SK.update_theta(0, 0, 0, True), 0)
        self.assertLess(SK.update_theta(0, 0, 0, False), 0)

    def test_estimate_monotone(self):
        hi = SK.estimate_theta([(-1, True), (0, True), (1, True)])
        lo = SK.estimate_theta([(-1, False), (0, False), (1, False)])
        self.assertGreater(hi, lo)

    def test_review_steps(self):
        s, _ = SK.next_review(0, True)
        self.assertEqual(s, 1)
        self.assertIsNone(SK.next_review(2, True)[0])
        self.assertEqual(SK.next_review(2, False)[0], 0)


class Practice(unittest.TestCase):
    def setUp(self):
        self.d = DB(":memory:")
        self.sid = self.d.create_student("A")

    def test_answer_hidden_and_graded_on_server(self):
        for _ in range(30):
            r = pr.new_problem(self.d, self.sid, "en")
            self.assertNotIn("answer", r["problem"])
            self.assertNotIn("steps", r["problem"])
            p, iss, _ = pr.problem_context(self.d, self.sid, r["token"])
            out = pr.submit(self.d, self.sid, r["token"], solve_raw(p))
            self.assertTrue(out["correct"], iss["tpl"])
            self.assertTrue(out["done"])

    def test_wrong_then_choice_is_one_try(self):
        seen_choice = seen_num = False
        for _ in range(80):
            r = pr.new_problem(self.d, self.sid, "en")
            p, _, _ = pr.problem_context(self.d, self.sid, r["token"])
            out = pr.submit(self.d, self.sid, r["token"], wrong_raw(p))
            if p["answer"]["type"] == "choice":
                seen_choice = True
                self.assertTrue(out["done"] and "steps" in out)
            else:
                seen_num = True
                self.assertFalse(out.get("done"))
                self.assertNotIn("steps", out)
        self.assertTrue(seen_choice and seen_num)

    def test_skill_and_review(self):
        r = pr.new_problem(self.d, self.sid, "en", tpl="percent", level=2)
        p, _, _ = pr.problem_context(self.d, self.sid, r["token"])
        pr.submit(self.d, self.sid, r["token"], wrong_raw(p))
        pr.give_up(self.d, self.sid, r["token"])
        self.assertEqual(self.d.review_count(self.sid), 1)
        self.assertLess(self.d.skill(self.sid)["quantity"][0], 0)

    def test_foreign_token_rejected(self):
        other = self.d.create_student("B")
        r = pr.new_problem(self.d, self.sid, "en")
        with self.assertRaises(KeyError):
            pr.submit(self.d, other, r["token"], "1")

    def test_units(self):
        r = pr.new_problem(self.d, self.sid, "ru", tpl="trip_unit", level=2)
        self.assertGreater(r["n_items"], 1)
        for k in range(r["n_items"]):
            it = pr.get_item(self.d, self.sid, r["token"], k)
            p, _, _ = pr.problem_context(self.d, self.sid, r["token"], k)
            self.assertTrue(pr.submit(self.d, self.sid, r["token"], solve_raw(p), k)["correct"])

    def test_exam_flow(self):
        e = pr.exam_start(self.d, self.sid, "en")
        self.assertGreaterEqual(len(e["items"]), 12)
        for it in e["items"]:
            self.assertNotIn("answer", it["problem"])
        for it in e["items"]:
            p, _, _ = pr.problem_context(self.d, self.sid, it["token"], it["k"])
            out = pr.submit(self.d, self.sid, it["token"], solve_raw(p), it["k"])
            self.assertEqual(out.get("saved"), True)
            self.assertNotIn("correct", out)          # no feedback during exam
        self.assertEqual(pr.exam_start(self.d, self.sid, "en")["exam_id"], e["exam_id"])
        res = pr.exam_finish(self.d, self.sid, e["exam_id"])
        self.assertEqual(res["score"], 1.0)
        self.assertGreaterEqual(res["band"], 4)

    def test_exam_timeout_closes(self):
        e = pr.exam_start(self.d, self.sid, "en")
        self.d.x("UPDATE exams SET ends=? WHERE id=?", (time.time() - 1, e["exam_id"]))
        it = e["items"][0]
        self.assertTrue(pr.submit(self.d, self.sid, it["token"], "1", it["k"]).get("closed"))


class Db(unittest.TestCase):
    def test_delete_and_export(self):
        d = DB(":memory:")
        c = d.create_class("7A", "1234")
        sid = d.create_student("Ayan", "0000", c["id"])
        r = pr.new_problem(d, sid, "en")
        p, _, _ = pr.problem_context(d, sid, r["token"])
        pr.submit(d, sid, r["token"], solve_raw(p))
        ex = d.export_student(sid)
        self.assertEqual(len(ex["attempts"]), 1)
        self.assertNotIn("pin_hash", ex["student"])
        d.delete_class(c["id"])
        self.assertEqual(d.student_count(), 0)
        self.assertEqual(d.q("SELECT COUNT(*) n FROM attempts")[0]["n"], 0)

    def test_session_expiry(self):
        d = DB(":memory:")
        t = d.new_session("admin", ttl=-1)
        self.assertIsNone(d.session(t))


if __name__ == "__main__":
    unittest.main()

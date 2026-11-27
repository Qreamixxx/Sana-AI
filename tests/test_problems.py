import re
import unittest

from sana import problems as P
from sana.problems.core import MIS, parse_number, fmt, cnt


class ProblemFuzz(unittest.TestCase):
    N = int(__import__("os").environ.get("FUZZ_N", "120"))

    def test_every_template_level_language(self):
        bad = []
        for tpl, T in P.TEMPLATES.items():
            for level in T["levels"]:
                for L in P.LANGS:
                    for seed in range(self.N):
                        for k in range(3):
                            try:
                                p = P.generate(tpl, level, L, seed, k)
                            except Exception as e:  # noqa
                                bad.append((tpl, level, L, seed, "EXC " + repr(e)))
                                break
                            txt = " ".join(str(p[x]) for x in ("title", "context", "question", "hint")) + " ".join(p["steps"])
                            if re.search(r"[{}]|None|nan|inf\b", txt):
                                bad.append((tpl, level, L, seed, "placeholder/nan: " + txt[:120]))
                            if not p["steps"] or not p["question"] or not p["hint"]:
                                bad.append((tpl, level, L, seed, "empty field"))
                            a = p["answer"]
                            if a["type"] == "choice":
                                if len(set(a["options"])) != len(a["options"]):
                                    bad.append((tpl, level, L, seed, "duplicate options " + str(a["options"])))
                                r = P.check(p, a["correct"])
                            else:
                                r = P.check(p, P.answer_text(p))
                            if not r["correct"]:
                                bad.append((tpl, level, L, seed, f"own answer rejected: {P.answer_text(p)}"))
                            for w in p["wrong"]:
                                if w["id"] not in MIS:
                                    bad.append((tpl, level, L, seed, "unknown misconception " + w["id"]))
                                rr = P.check(p, w["choice"] if "choice" in w else w["value"])
                                if rr["correct"]:
                                    bad.append((tpl, level, L, seed, "misconception equals answer"))
                            if p["n_items"] == 1:
                                break
                if bad:
                    break
            if bad:
                break
        self.assertEqual(bad[:5], [])

    def test_deterministic_and_language_independent_numbers(self):
        for tpl, T in P.TEMPLATES.items():
            for level in T["levels"]:
                a, b = P.generate(tpl, level, "en", 77), P.generate(tpl, level, "en", 77)
                self.assertEqual(a, b)
                ru, kk = P.generate(tpl, level, "ru", 77), P.generate(tpl, level, "kk", 77)
                if a["answer"]["type"] != "choice":
                    for other in (ru, kk):
                        self.assertEqual(a["answer"]["value" if a["answer"]["type"] == "number" else "num"],
                                         other["answer"]["value" if a["answer"]["type"] == "number" else "num"], tpl)

    def test_variety(self):
        for tpl, T in P.TEMPLATES.items():
            qs = {str(P.generate(tpl, T["levels"][0], "en", s)["steps"]) for s in range(60)}
            self.assertGreater(len(qs), 5, tpl)

    def test_public_view_hides_answer(self):
        p = P.generate("percent", 1, "en", 1)
        pub = P.public(p)
        self.assertNotIn("steps", pub)
        self.assertNotIn("value", str(pub.get("answer", "")))
        self.assertNotIn("correct", pub)

    def test_choice_has_one_correct(self):
        for tpl in ("unit_price", "estimate", "choose_model", "true_statement", "interpret"):
            for level in P.TEMPLATES[tpl]["levels"]:
                for s in range(50):
                    a = P.generate(tpl, level, "en", s)["answer"]
                    self.assertEqual(a["type"], "choice")
                    self.assertTrue(0 <= a["correct"] < len(a["options"]))


class Parsing(unittest.TestCase):
    def test_decimal_and_thousands(self):
        self.assertEqual(parse_number("1,5"), [1.5])
        self.assertEqual(parse_number("12 500"), [12500.0])
        self.assertEqual(parse_number("3/8"), [0.375])
        self.assertEqual(parse_number("1,234.5"), [1234.5])
        self.assertEqual(parse_number("1.234,5"), [1234.5])
        self.assertEqual(parse_number("45 zeds"), [45.0])
        self.assertEqual(parse_number("54.8 km/h"), [54.8])
        self.assertEqual(parse_number("1,234,567"), [1234567.0])
        self.assertEqual(sorted(parse_number("12,500")), [12.5, 12500.0])  # ambiguous: both readings
        self.assertEqual(sorted(parse_number("1.583")), [1.583, 1583.0])
        self.assertEqual(parse_number(""), [])
        self.assertEqual(parse_number("abc"), [])
        self.assertEqual(parse_number("−3"), [-3.0])

    def test_thousands_accepted_as_answer(self):
        p = P.generate("tank", 3, "en", 5)
        v = round(p["answer"]["value"])
        self.assertTrue(P.check(p, f"{v:,}")["correct"])           # 1,583
        self.assertTrue(P.check(p, f"{v:,}".replace(",", " "))["correct"])
        self.assertTrue(P.check(p, f"{v:,}".replace(",", "."))["correct"])  # 1.583 (European style)

    def test_formatting(self):
        self.assertEqual(fmt(1583, "ru", 0), "1 583")
        self.assertEqual(fmt(2.5, "ru"), "2,5")
        self.assertEqual(fmt(2.5, "en"), "2.5")
        self.assertEqual(cnt(2, "tile", "ru"), "2 плитки")
        self.assertEqual(cnt(5, "tile", "ru"), "5 плиток")
        self.assertEqual(cnt(21, "tile", "ru"), "21 плитка")
        self.assertEqual(cnt(12, "tile", "ru"), "12 плиток")
        self.assertEqual(cnt(1.5, "tile", "ru"), "1,5 плитки")
        self.assertEqual(cnt(1, "tile", "en"), "1 tile")


class Misconceptions(unittest.TestCase):
    def test_detects_known_mistake(self):
        p = P.generate("speed", 3, "en", 3)
        w = next(x for x in p["wrong"] if x["id"] == "averaged_speeds")
        r = P.check(p, str(round(w["value"], 1)))
        self.assertFalse(r["correct"])
        self.assertEqual(r["wrong_id"], "averaged_speeds")

    def test_choice_misconception(self):
        for s in range(40):
            p = P.generate("unit_price", 1, "en", s)
            if p["wrong"]:
                w = p["wrong"][0]
                self.assertEqual(P.check(p, w["choice"])["wrong_id"], "cheapest_total")
                return
        self.fail("no unit_price problem with a misconception found")

    def test_messages_in_all_languages(self):
        for mid, tr in MIS.items():
            self.assertEqual(len(tr), 3)
            self.assertTrue(all(len(x) > 20 for x in tr), mid)


if __name__ == "__main__":
    unittest.main()

import unittest
from sana import pgen


class SafeEval(unittest.TestCase):
    def test_math(self):
        self.assertAlmostEqual(pgen.safe_eval("0.8*12500+300"), 10300)
        self.assertAlmostEqual(pgen.safe_eval("sqrt(3**2+4**2)"), 5)
        self.assertAlmostEqual(pgen.safe_eval("3,5 × 2"), 7)

    def test_rejects_code(self):
        for bad in ["__import__('os').system('x')", "(1).real", "open('f')", "9**9**9", "a+1", "[1]", "1 if 1 else 2", "x" * 300]:
            with self.assertRaises(Exception):
                pgen.safe_eval(bad)


class Check(unittest.TestCase):
    base = {"title": "Pens", "context": "A pack has 24 pens and costs 1800 tenge.", "question": "What is the price of one pen?", "expr": "1800/24", "answer": 75}

    def test_ok_and_mismatch(self):
        self.assertEqual(pgen.check_problem(self.base)["answer"], 75)
        self.assertIsNone(pgen.check_problem({**self.base, "answer": 70}))

    def test_invented_numbers_and_duplicates(self):
        self.assertIsNone(pgen.check_problem({**self.base, "expr": "1800/24+4321", "answer": 4396}))
        self.assertIsNone(pgen.check_problem(self.base, existing=["What is the price of one pen?"]))

    def test_messy_reply(self):
        txt = "Sure!\n```json\n{\"problems\": [" + __import__("json").dumps(self.base) + "]}\n```"
        self.assertEqual(len(pgen.parse_reply(txt)), 1)
        self.assertEqual(pgen.parse_reply("no json here"), [])


class Quality(unittest.TestCase):
    def test_wrong_language_rejected(self):
        for L in ("en", "ru", "kk"):
            self.assertIsNotNone(pgen.check_problem(pgen.EXAMPLE[L], lang=L), L)
        self.assertIsNone(pgen.check_problem(pgen.EXAMPLE["en"], lang="kk"))
        self.assertIsNone(pgen.check_problem(pgen.EXAMPLE["ru"], lang="en"))

    def test_ugly_decimals_and_choices_rejected(self):
        b = {**pgen.EXAMPLE["en"], "expr": "100/7+2500", "answer": 2514.2857, "context": "Aida pays 2500 tenge and then 100 tenge shared by 7 friends."}
        self.assertIsNone(pgen.check_problem(b, lang="en"))
        c = {**pgen.EXAMPLE["en"], "question": "How much did Aida pay?\nA) 3700\nB) 3800"}
        self.assertIsNone(pgen.check_problem(c, lang="en"))

    def test_second_solve_parsing(self):
        self.assertEqual(pgen.parse_solve("4 x 300 = 1200\nANSWER: 3700"), 3700)
        self.assertTrue(pgen.agrees(3700, 3700.5)); self.assertFalse(pgen.agrees(3700, 3800))

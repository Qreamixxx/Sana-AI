"""AI problem maker: the model writes word problems, the *computer* checks the answers.

The model must give, next to its own answer, an arithmetic expression that computes it from the numbers in the
text. We evaluate that expression with a tiny safe evaluator (no names, no calls except sqrt/round) and keep a
problem only when the computed value equals the model's stated answer and the numbers really occur in the text.
A teacher still reviews every draft before it is saved.
"""
import ast
import json
import math
import re

from .problems.core import CATEGORIES, parse_number

LANG_NAME = {"en": "English", "ru": "Russian", "kk": "Kazakh"}
_BIN = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
        ast.Div: lambda a, b: a / b, ast.Pow: lambda a, b: a ** b, ast.Mod: lambda a, b: a % b}


def safe_eval(expr):
    """Evaluate +, −, ×, ÷, ** , %, parentheses, sqrt(), pi. Anything else raises ValueError."""
    expr = str(expr).replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**").replace(",", ".")
    if len(expr) > 200:
        raise ValueError("too long")
    tree = ast.parse(expr.strip(), mode="eval")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 6 or abs(a) > 1e6):
                raise ValueError("power too big")
            return _BIN[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ev(n.operand)
        if isinstance(n, ast.Name) and n.id == "pi":
            return math.pi
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("sqrt", "round") and len(n.args) == 1 and not n.keywords:
            v = ev(n.args[0])
            return math.sqrt(v) if n.func.id == "sqrt" else float(round(v))
        raise ValueError("not allowed")

    v = ev(tree)
    if not math.isfinite(v):
        raise ValueError("not finite")
    return v


EXAMPLE = {
    "en": {"title": "Phone plan", "context": "Aida's phone plan costs 2500 tenge per month and includes 10 GB. Each extra GB costs 300 tenge. Last month she used 14 GB.",
           "question": "How much did Aida pay last month, in tenge?", "expr": "2500+(14-10)*300", "answer": 3700, "unit": "tenge",
           "hint": "First find how many GB were used above the included 10 GB.", "solution": "14 - 10 = 4 extra GB. 4 x 300 = 1200. 2500 + 1200 = 3700.", "category": "change"},
    "ru": {"title": "Тариф телефона", "context": "Тариф телефона Аиды стоит 2500 тенге в месяц и включает 10 ГБ. Каждый дополнительный ГБ стоит 300 тенге. В прошлом месяце она использовала 14 ГБ.",
           "question": "Сколько тенге заплатила Аида за прошлый месяц?", "expr": "2500+(14-10)*300", "answer": 3700, "unit": "тенге",
           "hint": "Сначала найдите, на сколько ГБ превышен включённый объём в 10 ГБ.", "solution": "14 - 10 = 4 ГБ сверх тарифа. 4 x 300 = 1200. 2500 + 1200 = 3700.", "category": "change"},
    "kk": {"title": "Телефон тарифі", "context": "Аидаға телефон тарифі айына 2500 теңге тұрады және 10 ГБ кіреді. Әр қосымша ГБ 300 теңге тұрады. Өткен айда ол 14 ГБ пайдаланды.",
           "question": "Аида өткен айда неше теңге төледі?", "expr": "2500+(14-10)*300", "answer": 3700, "unit": "теңге",
           "hint": "Алдымен кіретін 10 ГБ-тан қанша ГБ артық пайдаланылғанын табыңыз.", "solution": "14 - 10 = 4 ГБ артық. 4 x 300 = 1200. 2500 + 1200 = 3700.", "category": "change"},
}
LEVELS = {1: "easy: one or two simple steps, small whole numbers",
          2: "medium: two or three steps, one idea combined with another (e.g. percent and money)",
          3: "hard: three or more steps, PISA-style, the student must decide what to calculate; avoid trick questions"}


def build_messages(topic, lang, level, n, snippets=(), avoid=(), grade=8):
    name = LANG_NAME.get(lang, "English")
    sys = (f"You are an experienced maths teacher in Kazakhstan writing word problems for grade {grade} (age {grade + 6}-{grade + 7}) in the style of PISA: "
           f"a short realistic story with all the numbers, then ONE question with ONE numeric answer. Write every text field in {name}. "
           f"Difficulty: {LEVELS.get(level, LEVELS[2])}.\n"
           "Reply with ONLY one JSON object and nothing else, in exactly this shape (this example shows the format; write DIFFERENT stories):\n"
           + json.dumps({"problems": [EXAMPLE.get(lang, EXAMPLE["en"])]}, ensure_ascii=False) + "\n"
           "Rules:\n"
           "- 'answer' is one number (decimal point, no units or words). Prefer clean answers: whole numbers or at most 2 decimals.\n"
           "- 'expr' computes the answer from the numbers in the text using only digits, + - * / ** ( ), sqrt() and pi. Every number in expr must appear in context or question "
           "(a percent like 20% may appear as 0.2 or 0.8). answer must equal expr exactly.\n"
           "- Everything the student needs must be in the text. No pictures, no tables, no multiple choice, no answer options.\n"
           "- Realistic Kazakhstan setting: tenge, km, Almaty, Astana, school, markets, sport; use common Kazakh names. Each problem a different setting.\n"
           "- 'hint' gives a first nudge but never the answer or the final number. 'solution' is 2-4 short steps.\n"
           "- category: quantity (numbers, percent, ratio, money), change (rates, speed, formulas, patterns), space (geometry, area, volume), data (statistics, probability, counting).")
    ex = ""
    if snippets:
        ex = "\n\nTextbook excerpts on this topic (for the topic and level only, do not copy):\n" + "\n---\n".join(sn["text"][:700] for sn in snippets[:2])
    if avoid:
        ex += "\n\nAlready exist, write something different:\n" + "\n".join("- " + a[:120] for a in list(avoid)[-12:])
    user = f"Topic: {topic}\nWrite {n} different problems about this topic."
    return [{"role": "system", "content": sys}, {"role": "user", "content": user + ex}]


def solve_messages(context, question, lang):
    sys = (f"Solve this school maths problem carefully. Think briefly, then finish with one last line exactly like this: ANSWER: <number>. "
           "Use a decimal point and write no units on that line.")
    return [{"role": "system", "content": sys}, {"role": "user", "content": f"{context}\n{question}".strip()}]


def parse_solve(text):
    m = re.findall(r"ANSWER\s*[:=]\s*(-?[\d\s]*[\d][\d.,]*)", text or "", re.I)
    if not m:
        return None
    got = parse_number(m[-1].replace(" ", ""))
    return got[0] if got else None


def agrees(a, b):
    return abs(a - b) <= max(0.011, abs(a) * 0.01)


def _json_obj(text):
    text = re.sub(r"```(?:json)?", "", text or "")
    i = text.find("{")
    if i < 0:
        return None
    depth, j = 0, i
    in_str = esc = False
    for j in range(i, len(text)):
        c = text[j]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[i:j + 1])
                except ValueError:
                    return None
    return None


def _lang_ok(text, lang):
    """The text must really be in the requested language (small models drift to English or Chinese)."""
    if not lang:
        return True
    letters = re.findall(r"[^\W\d_]", text)
    if len(letters) < 10:
        return False
    cyr = sum(1 for c in letters if "\u0400" <= c <= "\u04ff") / len(letters)
    lat = sum(1 for c in letters if c.isascii()) / len(letters)
    cjk = sum(1 for c in letters if "\u4e00" <= c <= "\u9fff") / len(letters)
    if cjk > 0.02:
        return False
    return cyr >= 0.7 if lang in ("ru", "kk") else lat >= 0.8


def _nums(s):
    return {round(float(x.replace(",", ".")), 6) for x in re.findall(r"\d+(?:[.,]\d+)?", str(s))}


def check_problem(p, existing=(), lang=None):
    """Return a clean draft dict or None (and never raises)."""
    try:
        clean = lambda k, n: re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", str(p.get(k) or "")).strip()[:n]
        title, ctx, q = clean("title", 120), clean("context", 1500), clean("question", 600)
        if len(title) < 2 or len(q) < 5 or re.search(r"[{}]|\bNone\b|\bnan\b", title + ctx + q):
            return None
        val = safe_eval(p.get("expr"))
        stated = p.get("answer")
        stated = stated if isinstance(stated, (int, float)) and not isinstance(stated, bool) else (parse_number(str(stated)) or [None])[0]
        if stated is None or abs(val - stated) > max(0.011, abs(val) * 1e-4):
            return None
        if abs(val) > 1e9:
            return None
        text_nums = _nums(ctx + " " + q)
        need = {n for n in _nums(p.get("expr")) if n not in (0, 1, 2, 3, 4, 5, 10, 100, 1000, 60, 12, 24, 365)
                and n >= 1 and round(n * 100, 6) not in text_nums}      # 0.8 may come from "20%"
        if need and len(need & text_nums) < len(need) * 0.7:
            return None                     # the formula uses numbers that are not in the story
        if re.sub(r"\W+", "", q.lower()) in {re.sub(r"\W+", "", e.lower()) for e in existing}:
            return None
        if abs(val - round(val, 2)) > 1e-6:
            return None                     # students type the answer: no 7-decimal results
        if not _lang_ok(ctx + " " + q + " " + title, lang):
            return None
        if re.search(r"(?m)(^|\s)[A-D][).]\s", q + " " + ctx):
            return None                     # multiple choice is not supported
        hint = clean("hint", 300)
        shown = {format(round(val, 2), "g"), str(int(val)) if val == int(val) else ""} - {""}
        if any(re.search(rf"(?<![\d.,]){re.escape(x)}(?![\d])", hint) for x in shown if len(x) >= 2 and round(val, 6) not in text_nums):
            hint = ""                       # a hint that gives away the answer is worse than no hint
        cat = p.get("category") if p.get("category") in CATEGORIES else "quantity"
        if re.search(r"%|percent|процент|пайыз", ctx + " " + q, re.I):
            cat = "quantity"                # percentages belong to "quantity" in PISA; small models often file them under "change"
        return {"title": title, "context": ctx, "question": q, "answer": round(val, 4), "unit": clean("unit", 20)[:20],
                "hint": hint, "solution": clean("solution", 800), "category": cat, "checked": True}
    except Exception:
        return None


def parse_reply(text, existing=(), lang=None):
    obj = _json_obj(text)
    items = (obj or {}).get("problems") if isinstance(obj, dict) else None
    out = []
    for p in items or []:
        if isinstance(p, dict):
            d = check_problem(p, list(existing) + [o["question"] for o in out], lang)
            if d:
                out.append(d)
    return out

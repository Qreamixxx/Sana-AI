"""Shared helpers for the problem generators: formatting, plurals, grading, registry.

Problems are generated *deterministically* from (template, level, seed), so the server
only has to remember those three values to re-create (and grade) a problem later.
The same numbers are produced in every language; only the text changes.
"""
import hashlib
import math
import random
import re

LANGS = ("en", "ru", "kk")
CATEGORIES = ("quantity", "change", "space", "data")
TEMPLATES = {}


# ---------------------------------------------------------------- registry
def reg(key, category, levels=(1, 2, 3), hint=("", "", ""), topic=("", "", "")):
    """Register a generator. hint: instant, code-written first hint (en, ru, kk).
    topic: search words for the textbook library (en, ru, kk)."""
    def deco(fn):
        TEMPLATES[key] = {"key": key, "category": category, "levels": tuple(levels), "fn": fn,
                          "hint": dict(zip(LANGS, hint)), "topic": " | ".join(topic)}
        return fn
    return deco


def tx(L, en, ru, kk):
    return {"en": en, "ru": ru, "kk": kk}[L]


def lt(L, triple):
    return triple[LANGS.index(L)]


# ---------------------------------------------------------------- numbers
def rd(x, d=2):
    f = 10 ** d
    return math.floor(x * f + 0.5 + 1e-9) / f


def fmt(x, L, d=2):
    """Localised number: decimal comma for ru/kk, no-break space as thousands separator."""
    x = rd(x, d)
    s = f"{abs(x):.{d}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    ip, _, fp = s.partition(".")
    ip = f"{int(ip):,}".replace(",", " ")
    out = ip + (("." if L == "en" else ",") + fp if fp else "")
    return ("−" + out) if x < 0 else out


def gcd(a, b):
    return math.gcd(int(a), int(b))


# ---------------------------------------------------------------- nouns and units
NOUNS = {
    "tenge": (("tenge", "tenge"), ("тенге", "тенге", "тенге"), ("теңге",)),
    "tile": (("tile", "tiles"), ("плитка", "плитки", "плиток"), ("плитка",)),
}


def cnt(n, key, L, d=2):
    """'5 tiles' / '5 плиток' / '5 плитка' - plural rules per language."""
    forms = NOUNS[key][LANGS.index(L)]
    s = fmt(n, L, d)
    frac = abs(n - round(n)) > 1e-9
    if L == "en":
        w = forms[0] if (not frac and round(n) == 1) else forms[1]
    elif L == "ru":
        if frac:
            w = forms[1]
        else:
            k = abs(int(round(n)))
            w = forms[0] if k % 10 == 1 and k % 100 != 11 else forms[1] if 2 <= k % 10 <= 4 and not 12 <= k % 100 <= 14 else forms[2]
    else:
        w = forms[0]
    return f"{s} {w}"


UNITS = {
    "km": ("km", "км", "км"), "m": ("m", "м", "м"), "cm": ("cm", "см", "см"),
    "kmh": ("km/h", "км/ч", "км/сағ"), "L": ("L", "л", "л"), "ml": ("ml", "мл", "мл"),
    "kg": ("kg", "кг", "кг"), "g": ("g", "г", "г"), "m2": ("m²", "м²", "м²"),
    "min": ("minutes", "мин", "мин"), "pct": ("%", "%", "%"), "C": ("°C", "°C", "°C"),
    "tenge": ("tenge", "тенге", "теңге"), "usd": ("USD", "USD", "USD"),
    "tiles": ("tiles", "плиток", "плитка"), "boxes": ("boxes", "коробок", "қорап"), "": ("", "", ""),
}


def u(key, L):
    return UNITS[key][LANGS.index(L)]


NAMES = {
    "en": ["Aida", "Timur", "Dana", "Arman", "Aigerim", "Daniyar", "Zarina", "Alua", "Aru", "Nurlan"],
    "ru": ["Аида", "Тимур", "Дана", "Арман", "Айгерим", "Данияр", "Зарина", "Алуа", "Ару", "Нурлан"],
    "kk": ["Аида", "Тимур", "Дана", "Арман", "Әйгерім", "Данияр", "Зарина", "Алуа", "Ару", "Нұрлан"],
}


# ---------------------------------------------------------------- answers
def num(value, tol=0.01, unit=""):
    return {"type": "number", "value": value, "tol": tol, "unit": unit}


def frac(n, d):
    g = gcd(n, d)
    return {"type": "fraction", "num": int(n // g), "den": int(d // g)}


def choice(R, options, correct, wrong=None, shuffle=True):
    """Returns (answer, wrong_list). wrong: {original_index: misconception_id}."""
    idx = list(range(len(options)))
    if shuffle:
        R.shuffle(idx)
    ans = {"type": "choice", "options": [options[i] for i in idx], "correct": idx.index(correct)}
    w = [{"choice": idx.index(i), "id": mid} for i, mid in (wrong or {}).items() if i != correct]
    return ans, w


# ---------------------------------------------------------------- misconceptions (shown instantly, no LLM needed)
MIS = {
    "other_quantity": ("You calculated a different quantity than the one asked for (for example the discount, interest or a part). Re-read the question.",
                       "Вы нашли не ту величину, о которой спрашивают (например, размер скидки, процентов или часть). Перечитайте вопрос.",
                       "Сұралған шаманы емес, басқа шаманы (мысалы, жеңілдік мөлшерін, пайызды немесе бөлігін) таптыңыз. Сұрақты қайта оқыңыз."),
    "forgot_convert": ("Check the units: you probably forgot to convert (for example cm³ to litres, or m to km).",
                       "Проверьте единицы: похоже, вы забыли перевести их (например, см³ в литры или м в км).",
                       "Өлшем бірліктерін тексеріңіз: аудармай қалған болуы мүмкін (мысалы, см³-ты литрге немесе м-ді км-ге)."),
    "wrong_operation": ("It looks like you multiplied where you should divide (or the other way round).",
                        "Похоже, вы умножили там, где нужно делить (или наоборот).",
                        "Бөлу керек жерде көбейткен (немесе керісінше) сияқтысыз."),
    "off_by_one": ("Careful with the first term: Figure 1 does not add the step yet. Use first term + step × (n − 1).",
                   "Внимательно с первым членом: в фигуре 1 шаг ещё не добавлен. Используйте: первый член + шаг × (n − 1).",
                   "Бірінші мүшеге мұқият болыңыз: 1-фигурада қадам әлі қосылмаған. Бірінші мүше + қадам × (n − 1) қолданыңыз."),
    "added_percents": ("Percentages of different amounts cannot simply be added or subtracted. Apply them one after the other.",
                       "Проценты от разных величин нельзя просто складывать или вычитать. Применяйте их по очереди.",
                       "Әртүрлі шамалардан алынған пайыздарды жай қосуға не азайтуға болмайды. Оларды кезекпен қолданыңыз."),
    "percent_base": ("The percentage refers to a different amount than the one you used (the original price, the starting value, …).",
                     "Процент относится к другой величине, чем вы взяли (к первоначальной цене, к начальному значению и т. д.).",
                     "Пайыз сіз алған шамаға емес, басқа шамаға (бастапқы бағаға, бастапқы мәнге т.б.) қатысты."),
    "forgot_step": ("One part of the problem is missing in your calculation (a fee, tax, extra amount, the return trip, …).",
                    "В вашем расчёте не хватает одной части условия (платы, налога, запаса, обратной дороги и т. д.).",
                    "Есептеуіңізде шарттың бір бөлігі жетіспейді (төлем, салық, қосымша, қайту жолы т.б.)."),
    "averaged_speeds": ("Average speed is total distance ÷ total time. You cannot just average the two speeds, because more time is spent at the slower speed.",
                        "Средняя скорость — это весь путь ÷ всё время. Нельзя просто усреднять две скорости: на медленной скорости проводят больше времени.",
                        "Орташа жылдамдық = барлық жол ÷ барлық уақыт. Екі жылдамдықтың орташасын алуға болмайды: баяу жылдамдықпен көбірек уақыт өтеді."),
    "added_legs": ("Pythagoras: c² = a² + b². You added the sides instead of squaring them and taking the root.",
                   "Пифагор: c² = a² + b². Вы сложили стороны вместо того, чтобы возвести в квадрат и извлечь корень.",
                   "Пифагор: c² = a² + b². Қабырғаларды квадраттап, түбір шығарудың орнына қостыңыз."),
    "added_squares": ("When looking for a leg, subtract the squares: a² = c² − b². You added them.",
                      "Чтобы найти катет, нужно вычитать квадраты: a² = c² − b². Вы их сложили.",
                      "Катетті табу үшін квадраттарды азайту керек: a² = c² − b². Сіз оларды қостыңыз."),
    "round_up": ("You cannot buy part of a box: round UP to the next whole number.",
                 "Нельзя купить часть коробки: округляйте ВВЕРХ до целого числа.",
                 "Қораптың бір бөлігін сатып алуға болмайды: бүтін санға ЖОҒАРЫ қарай дөңгелектеңіз."),
    "forgot_divide": ("You forgot a division (for example by the number of values, or by the time).",
                      "Вы забыли разделить (например, на количество значений или на время).",
                      "Бөлуді ұмытып кеттіңіз (мысалы, мәндер санына немесе уақытқа)."),
    "ignored_cutout": ("The room is not a full rectangle: subtract the missing corner.",
                       "Комната — не полный прямоугольник: вычтите недостающий угол.",
                       "Бөлме толық тікбұрыш емес: жетіспейтін бұрышты алып тастаңыз."),
    "cheapest_total": ("You picked the pack with the lowest total price. Compare the price per 1 unit instead.",
                       "Вы выбрали упаковку с самой низкой общей ценой. Сравните цену за 1 единицу.",
                       "Жалпы бағасы ең төмен қаптаманы таңдадыңыз. Оның орнына 1 бірлік бағасын салыстырыңыз."),
    "with_replacement": ("The first marble is not put back, so the second draw has one fewer marble in the bag.",
                         "Первый шарик не возвращают, поэтому при втором вытягивании в мешке на один шарик меньше.",
                         "Бірінші шарик қайта салынбайды, сондықтан екінші рет алғанда қапта шарик бір дана аз."),
    "simple_for_compound": ("With compound interest, each year's interest is added to the account and earns interest too.",
                            "При сложных процентах проценты каждого года добавляются к счёту и сами приносят проценты.",
                            "Күрделі пайызда әр жылдың пайызы шотқа қосылып, өзі де пайыз әкеледі."),
    "counted_twice": ("Every pair was counted twice (A–B and B–A are the same match). Divide by 2.",
                      "Каждая пара посчитана дважды (A–B и B–A — один и тот же матч). Разделите на 2.",
                      "Әр жұп екі рет саналған (A–B және B–A — бір матч). 2-ге бөліңіз."),
    "order_of_magnitude": ("Your answer is 10 times too big or too small. Check where the decimal point goes.",
                           "Ваш ответ в 10 раз больше или меньше нужного. Проверьте положение запятой.",
                           "Жауабыңыз 10 есе артық немесе кем. Үтірдің орнын тексеріңіз."),
    "additive_ratio": ("A ratio is about multiplying, not adding. If the blue part is multiplied by k, so is the yellow part.",
                       "Отношение — это про умножение, а не сложение. Если синюю часть умножили на k, то и жёлтую тоже.",
                       "Қатынас — қосу емес, көбейту туралы. Көк бөлік k есе өссе, сары бөлік те k есе өседі."),
    "per_100": ("The consumption is given per 100 km. Divide the distance by 100 first.",
                "Расход указан на 100 км. Сначала разделите расстояние на 100.",
                "Шығын 100 км-ге берілген. Алдымен қашықтықты 100-ге бөліңіз."),
    "ignored_limit": ("You cannot use all of both paints: one colour runs out first and limits the total.",
                      "Нельзя использовать обе краски полностью: одна закончится первой и ограничит результат.",
                      "Екі бояуды да толық пайдалану мүмкін емес: біреуі бұрын таусылып, нәтижені шектейді."),
    "inverted_ratio": ("Check which quantity goes on top in the ratio: you may have inverted it.",
                       "Проверьте, какая величина стоит в числителе: возможно, вы перевернули отношение.",
                       "Қатынаста қай шама алымда тұрғанын тексеріңіз: оны төңкеріп алған болуыңыз мүмкін."),
    "not_sorted": ("The median needs the values in order. Sort them first.",
                   "Для медианы значения нужно сначала упорядочить.",
                   "Медиана үшін мәндерді алдымен ретке келтіру керек."),
    "used_diameter": ("The formula needs the radius. Check whether you used the diameter.",
                      "В формуле нужен радиус. Проверьте, не взяли ли вы диаметр.",
                      "Формулада радиус керек. Диаметрді алмадыңыз ба, тексеріңіз."),
    "same_distance": ("When the top slides down, the foot does not move the same distance. Recompute with Pythagoras.",
                      "Когда верх сползает, основание смещается не на столько же. Пересчитайте по Пифагору.",
                      "Ұшы төмен сырғығанда табаны сонша қашықтыққа жылжымайды. Пифагор бойынша қайта есептеңіз."),
    "misapplied_formula": ("The structure of the formula does not match the story: ask what is paid once and what is paid per unit.",
                           "Структура формулы не совпадает с историей: подумайте, что платят один раз, а что — за каждую единицу.",
                           "Формуланың құрылымы сюжетке сәйкес емес: нені бір рет, нені әр бірлік үшін төлейтінін ойланыңыз."),
}


def misconception_text(mid, L):
    return lt(L, MIS[mid]) if mid in MIS else ""


# ---------------------------------------------------------------- parsing and grading
_THOUSANDS = re.compile(r"^\d{1,3}$")


def parse_number(raw):
    """All plausible numeric readings of what the student typed (e.g. '12,500' -> [12.5, 12500])."""
    s = str(raw).strip().replace("−", "-")
    s = re.sub(r"[\s  ]", "", s)
    s = re.sub(r"[^\d.,\-/]", "", s)
    s = re.sub(r"(?<!\d)/|/(?!\d)", "", s)
    if not s or s in "-.,":
        return []
    if "/" in s:
        parts = s.split("/")
        if len(parts) != 2:
            return []
        a, b = parse_number(parts[0]), parse_number(parts[1])
        return [x / y for x in a for y in b if y] if a and b else []
    neg = s.startswith("-")
    s = s.lstrip("-")
    try:
        if "," in s and "." in s:
            dec = "," if s.rfind(",") > s.rfind(".") else "."
            thou = "." if dec == "," else ","
            vals = [float(s.replace(thou, "").replace(dec, "."))]
        else:
            sep = "," if "," in s else "." if "." in s else ""
            if not sep:
                vals = [float(s)]
            else:
                head, *rest = s.split(sep)
                if len(rest) > 1:  # 1,234,567
                    vals = [float("".join([head] + rest))] if all(len(r) == 3 for r in rest) else []
                else:
                    tail = rest[0]
                    vals = [float(head + "." + tail) if head or tail else 0.0]
                    if len(tail) == 3 and _THOUSANDS.match(head or "x"):  # 12,500 may be 12 500
                        vals.append(float(head + tail))
    except ValueError:
        return []
    return [-v if neg else v for v in vals]


def _close(x, target, tol):
    return abs(x - target) <= tol + 1e-9


def check(p, raw):
    """-> {'valid', 'correct', 'wrong_id'}"""
    a = p["answer"]
    if a["type"] == "choice":
        try:
            i = int(raw)
        except (TypeError, ValueError):
            return {"valid": False, "correct": False, "wrong_id": None}
        if not 0 <= i < len(a["options"]):
            return {"valid": False, "correct": False, "wrong_id": None}
        wid = next((w["id"] for w in p["wrong"] if w.get("choice") == i), None)
        return {"valid": True, "correct": i == a["correct"], "wrong_id": None if i == a["correct"] else wid}
    cands = parse_number(raw)
    if not cands:
        return {"valid": False, "correct": False, "wrong_id": None}
    if a["type"] == "fraction":
        target, tol = a["num"] / a["den"], 0.0015
    else:
        target, tol = a["value"], a["tol"]
    if any(_close(c, target, tol) for c in cands):
        return {"valid": True, "correct": True, "wrong_id": None}
    for w in p["wrong"]:
        if "value" in w:
            wt = w.get("tol", max(0.011, 0.002 * abs(w["value"])))
            if any(_close(c, w["value"], wt) for c in cands):
                return {"valid": True, "correct": False, "wrong_id": w["id"]}
    return {"valid": True, "correct": False, "wrong_id": None}


def answer_text(p):
    a, L = p["answer"], p["lang"]
    if a["type"] == "choice":
        return a["options"][a["correct"]]
    if a["type"] == "fraction":
        return f"{a['num']}/{a['den']}"
    return f"{fmt(a['value'], L, 3)}{' ' + a['unit'] if a['unit'] else ''}"


# ---------------------------------------------------------------- teacher-written problems
def is_custom(tpl):
    return str(tpl).startswith("custom:")


def custom_id(tpl):
    return int(str(tpl).split(":", 1)[1])


def category_of(tpl, db=None):
    if is_custom(tpl):
        row = db.custom_get(custom_id(tpl)) if db else None
        return row["category"] if row else "quantity"
    return TEMPLATES[tpl]["category"]


def custom_problem(row, lang):
    """A problem a teacher typed in: one fixed text for everybody, one numeric answer."""
    v = float(row["answer"])
    sol = (row["solution"] or "").strip()
    return {"tpl": f"custom:{row['id']}", "category": row["category"], "level": 2, "lang": lang, "seed": 0, "k": 0,
            "n_items": 1, "title": row["title"], "context": row["context"], "visual": None, "data_text": "",
            "question": row["question"], "answer": num(v, max(0.01, abs(v) * 0.0005), row["unit"] or ""),
            "steps": [sol] if sol else [], "wrong": [], "hint": row["hint"] or "", "topic": row["title"]}


# ---------------------------------------------------------------- generate
def _rng(tpl, level, seed):
    h = hashlib.sha256(f"{tpl}|{level}|{seed}".encode()).hexdigest()
    return random.Random(int(h[:16], 16))


def nearest_level(tpl, level):
    lv = TEMPLATES[tpl]["levels"]
    return min(lv, key=lambda x: (abs(x - level), x))


def generate(tpl, level, lang, seed, k=0):
    """Build one problem (item k of a unit). Everything in the result is plain data."""
    T = TEMPLATES[tpl]
    level = nearest_level(tpl, level)
    R = _rng(tpl, level, seed)
    raw = T["fn"](level, lang, R)
    items = raw.get("items") or [raw]
    k = min(max(k, 0), len(items) - 1)
    it = items[k]
    wrong = [w for w in (it.get("wrong") or []) if _differs(it["answer"], w)]
    return {
        "tpl": tpl, "category": T["category"], "level": level, "lang": lang, "seed": seed, "k": k,
        "n_items": len(items), "title": it.get("title") or raw.get("title", ""),
        "context": raw.get("context", ""), "visual": raw.get("visual"), "data_text": raw.get("data_text", ""),
        "question": it["question"], "answer": it["answer"], "steps": it["steps"], "wrong": wrong,
        "hint": T["hint"].get(lang, ""), "topic": T["topic"],
    }


def _differs(ans, w):
    if "value" in w and ans["type"] != "choice":
        t = ans["num"] / ans["den"] if ans["type"] == "fraction" else ans["value"]
        tol = 0.0015 if ans["type"] == "fraction" else ans["tol"]
        return not _close(w["value"], t, tol)
    return True


def public(p):
    """What the browser may see before the problem is solved: no answer, no steps."""
    a = p["answer"]
    return {"category": p["category"], "level": p["level"], "k": p["k"], "n_items": p["n_items"],
            "title": p["title"], "context": p["context"], "visual": p["visual"], "question": p["question"],
            "answer_type": a["type"], "options": a.get("options"), "unit": a.get("unit", "")}

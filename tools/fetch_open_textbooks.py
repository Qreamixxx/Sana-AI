"""Download a small OPEN-LICENSED maths library (Wikipedia articles, CC BY-SA 4.0) in English, Russian and Kazakh
into textbooks-demo/ so the book search and tutor citations can be demonstrated without copyrighted textbooks.

    python tools/fetch_open_textbooks.py

Each file starts with its source URL and licence (attribution is required by CC BY-SA). Needs internet once;
afterwards the files are plain text and the app works offline. Missing articles are skipped, not fatal."""
import json, os, re, sys, time, urllib.parse, urllib.request

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "textbooks-demo")
TOPICS = {
    "en": ["Percentage", "Fraction", "Quadratic equation", "Pythagorean theorem", "Arithmetic progression", "Linear equation",
           "Area", "Probability", "Arithmetic mean", "Ratio", "Proportionality (mathematics)", "Speed", "Perimeter", "Volume", "Exponentiation"],
    "ru": ["Процент", "Дробь (математика)", "Квадратное уравнение", "Теорема Пифагора", "Арифметическая прогрессия", "Линейное уравнение",
           "Площадь", "Вероятность", "Среднее арифметическое", "Пропорция (математика)", "Скорость", "Периметр", "Объём", "Степень (математика)"],
    "kk": ["Пайыз", "Бөлшек", "Квадрат теңдеу", "Пифагор теоремасы", "Арифметикалық прогрессия", "Сызықтық теңдеу",
           "Ауданы", "Ықтималдық", "Орта арифметикалық", "Пропорция", "Жылдамдық", "Периметр", "Көлем", "Дәреже"],
}
for _s in (sys.stdout, sys.stderr):   # Windows consoles (cp1251) cannot print Kazakh letters
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
UA = {"User-Agent": "SanaAI-demo/1.0 (school maths tutor; open-licence demo library)"}


def api(lang, **p):
    url = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode({**p, "format": "json", "formatversion": 2})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.load(r)


def fetch(lang, title):
    d = api(lang, action="query", prop="extracts|info", explaintext=1, exsectionformat="plain", redirects=1, titles=title, inprop="url")
    pg = d["query"]["pages"][0]
    if pg.get("missing") or not pg.get("extract"):
        return None
    return pg["title"], pg["fullurl"], pg["extract"]


def main():
    os.makedirs(OUT, exist_ok=True)
    sys.stdout.reconfigure(line_buffering=True)
    n = 0
    for lang, titles in TOPICS.items():
        for t in titles:
            try:
                got = fetch(lang, t)
            except Exception as e:
                print("skip", lang, t, e.__class__.__name__); continue
            if not got or len(got[2]) < 400:
                print("skip (missing/short)", lang, t); continue
            title, url, text = got
            text = re.sub(r"\n{3,}", "\n\n", text).strip()
            head = f"{title}\nSource: {url}\nLicence: CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/), Wikipedia contributors.\n\n"
            fn = f"{lang}-" + re.sub(r"[^\w]+", "_", title, flags=re.U).strip("_") + ".txt"
            with open(os.path.join(OUT, fn), "w", encoding="utf-8") as f:
                f.write(head + text + "\n")
            n += 1
            print("ok", lang, title, len(text))
            time.sleep(0.3)
    print("files:", n, "->", os.path.normpath(OUT))


if __name__ == "__main__":
    main()

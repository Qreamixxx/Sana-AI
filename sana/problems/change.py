"""Change and relationships: linear models, rates, patterns, growth, graphs."""
from .core import *


@reg("phone_plans", "change", (1, 2, 3),
     hint=("Total cost = monthly fee + (price per minute × minutes). Write this as a formula first.",
           "Общая стоимость = абонентская плата + (цена за минуту × минуты). Сначала запишите формулу.",
           "Жалпы құн = айлық төлем + (минут бағасы × минут саны). Алдымен формуланы жазыңыз."),
     topic=("linear function linear equation", "линейная функция линейное уравнение", "сызықтық функция сызықтық теңдеу"))
def phone_plans(level, L, R):
    name = R.choice(NAMES[L])
    a, b = R.randint(15, 40) * 100, R.choice([10, 12, 15, 20, 25])
    d = R.choice([x for x in (4, 5, 6, 8) if x < b])
    m = R.randint(4, 20) * 10
    c = rd(a + (b - d) * m)
    f = lambda x, dd=2: fmt(x, L, dd)
    z = lambda x: cnt(x, "tenge", L, 0)
    pa = tx(L, f"Plan A: {z(a)} per month plus {z(b)} per minute.", f"Тариф A: {z(a)} в месяц плюс {z(b)} за минуту.", f"A тарифі: айына {z(a)} плюс әр минут үшін {z(b)}.")
    pb = tx(L, f"Plan B: {z(c)} per month plus {z(d)} per minute.", f"Тариф B: {z(c)} в месяц плюс {z(d)} за минуту.", f"B тарифі: айына {z(c)} плюс әр минут үшін {z(d)}.")
    if level == 1:
        mins = R.randint(5, 30) * 10
        cost = a + b * mins
        return {"title": tx(L, "Phone bill", "Счёт за телефон", "Телефон шоты"),
                "context": tx(L, "A mobile operator offers this plan:\n", "Мобильный оператор предлагает такой тариф:\n", "Ұялы байланыс операторы мынадай тариф ұсынады:\n") + pa,
                "question": tx(L, f"{name} talks for {mins} minutes this month. How much is the bill?", f"{name} говорит {mins} минут в этом месяце. Каков счёт?", f"{name} осы айда {mins} минут сөйлеседі. Шот қанша?"),
                "answer": num(rd(cost), 0.01, u("tenge", L)),
                "steps": [f"{a} + {f(b)} × {mins}", f"= {a} + {f(b * mins)} = {f(cost)}"],
                "wrong": [{"value": b * mins, "id": "forgot_step"}, {"value": (a + b) * mins, "id": "wrong_operation"}]}
    ctx = tx(L, "A mobile operator offers two plans:\n", "Мобильный оператор предлагает два тарифа:\n", "Ұялы байланыс операторы екі тариф ұсынады:\n") + pa + "\n" + pb
    if level == 2:
        return {"title": tx(L, "When do plans cost the same?", "Когда тарифы стоят одинаково?", "Тарифтер қашан бірдей тұрады?"), "context": ctx,
                "question": tx(L, "For how many minutes per month do both plans cost the same?", "При скольких минутах в месяц оба тарифа стоят одинаково?", "Айына неше минутта екі тариф бірдей тұрады?"),
                "answer": num(m, 0.01, u("min", L)),
                "steps": [f"{a} + {f(b)}x = {f(c)} + {f(d)}x", f"{f(b)}x − {f(d)}x = {f(c)} − {a}", f"{f(b - d)}x = {f(c - a)}", f"x = {f(c - a)} ÷ {f(b - d)} = {m}"],
                "wrong": [{"value": (c - a) / b, "id": "forgot_step"}, {"value": (c - a) / (b + d), "id": "wrong_operation"}]}
    delta = R.randint(3, 10) * 10
    mins = m - delta if m - delta >= 20 and R.random() < 0.5 else m + delta   # never zero or negative minutes
    A, B = a + b * mins, c + d * mins
    return {"title": tx(L, "Choosing a plan", "Выбор тарифа", "Тариф таңдау"), "context": ctx,
            "question": tx(L, f"{name} expects to talk {mins} minutes per month. How many tenge per month does {name} save by choosing the cheaper plan instead of the other one?",
                           f"{name} ожидает говорить {mins} минут в месяц. Сколько тенге в месяц {name} экономит, выбирая более дешёвый тариф вместо другого?",
                           f"{name} айына {mins} минут сөйлесуді жоспарлайды. Арзан тарифті таңдау арқылы айына неше теңге үнемдейді?"),
            "answer": num(rd(abs(A - B)), 0.011, u("tenge", L)),
            "steps": [f"A: {a} + {f(b)} × {mins} = {f(A)}", f"B: {f(c)} + {f(d)} × {mins} = {f(B)}",
                      f"{'A' if A < B else 'B'}: {f(max(A, B))} − {f(min(A, B))} = {f(abs(A - B))}"],
            "wrong": [{"value": min(A, B), "id": "other_quantity"}, {"value": max(A, B), "id": "other_quantity"}]}


@reg("speed", "change", (1, 2, 3),
     hint=("Use speed = distance ÷ time (and its rearrangements). Watch the units: hours or minutes?",
           "Используйте скорость = путь ÷ время (и её преобразования). Следите за единицами: часы или минуты?",
           "Жылдамдық = жол ÷ уақыт (және оның түрлендірулері). Өлшем бірліктеріне мән беріңіз: сағат па, минут па?"),
     topic=("speed distance time motion", "скорость расстояние время движение", "жылдамдық қашықтық уақыт қозғалыс"))
def speed(level, L, R):
    name = R.choice(NAMES[L])
    f = lambda x, d=2: fmt(x, L, d)
    if level == 1:
        v, t = R.randint(8, 18) * 5, R.choice([0.5, 1.5, 2, 2.5, 3])
        return {"title": tx(L, "Distance", "Расстояние", "Қашықтық"),
                "context": tx(L, f"A bus travels at an average speed of {v} km/h.", f"Автобус едет со средней скоростью {v} км/ч.", f"Автобус орташа {v} км/сағ жылдамдықпен жүреді."),
                "question": tx(L, f"How far does it travel in {f(t)} hours?", f"Какое расстояние он проедет за {f(t)} ч?", f"{f(t)} сағатта қанша қашықтық жүреді?"),
                "answer": num(v * t, 0.01, u("km", L)),
                "steps": [tx(L, "distance = speed × time", "путь = скорость × время", "жол = жылдамдық × уақыт"), f"{v} × {f(t)} = {f(v * t)}"],
                "wrong": [{"value": v / t, "id": "wrong_operation"}]}
    if level == 2:
        while True:
            v, tm = R.choice([30, 40, 45, 48, 60, 72, 80, 90]), R.randint(2, 24) * 5
            if (v * tm) % 60 == 0:
                break
        dist = v * tm // 60
        return {"title": tx(L, "Travel time", "Время в пути", "Жол уақыты"),
                "context": tx(L, f"{name} cycles {dist} km on an electric bike at a steady {v} km/h.", f"{name} едет на электровелосипеде {dist} км с постоянной скоростью {v} км/ч.",
                              f"{name} электр велосипедімен {dist} км қашықтықты тұрақты {v} км/сағ жылдамдықпен жүреді."),
                "question": tx(L, "How many minutes does the trip take?", "Сколько минут занимает поездка?", "Сапар неше минутқа созылады?"),
                "answer": num(tm, 0.01, u("min", L)),
                "steps": [f"{dist} ÷ {v} = {f(dist / v, 4)} h", f"{f(dist / v, 4)} × 60 = {tm}"],
                "wrong": [{"value": dist / v, "id": "forgot_convert"}]}
    v1 = R.randint(8, 16) * 5
    while True:
        v2 = R.randint(8, 16) * 5
        if abs(v2 - v1) >= 15:
            break
    D = R.randint(6, 18) * 10
    t1, t2 = D / v1, D / v2
    avg = 2 * D / (t1 + t2)
    return {"title": tx(L, "Average speed of a round trip", "Средняя скорость поездки туда и обратно", "Барып-қайтудың орташа жылдамдығы"),
            "context": tx(L, f"A family drives {D} km to the mountains at an average speed of {v1} km/h and returns along the same road at {v2} km/h.",
                          f"Семья едет {D} км в горы со средней скоростью {v1} км/ч и возвращается по той же дороге со скоростью {v2} км/ч.",
                          f"Отбасы тауға дейін {D} км қашықтықты орташа {v1} км/сағ жылдамдықпен жүріп өтеді де, сол жолмен {v2} км/сағ жылдамдықпен қайтады."),
            "question": tx(L, "What is the average speed for the whole round trip, in km/h? (Round to 1 decimal place.)", "Какова средняя скорость на всём пути туда и обратно, в км/ч? (Округлите до 1 знака после запятой.)",
                           "Барып-қайтудың орташа жылдамдығы неше км/сағ? (1 ондық таңбаға дейін дөңгелектеңіз.)"),
            "answer": num(rd(avg, 1), 0.11, u("kmh", L)),
            "steps": [f"{D} ÷ {v1} = {f(t1, 3)} h", f"{D} ÷ {v2} = {f(t2, 3)} h", f"{2 * D} ÷ {f(t1 + t2, 3)} ≈ {f(avg, 1)}"],
            "wrong": [{"value": (v1 + v2) / 2, "id": "averaged_speeds"}]}


def pattern_svg(a, b, L):
    sq, gap, per = 12, 2, 5
    x0, out = 10, ""
    for k in range(1, 4):
        count = a + (k - 1) * b
        for i in range(count):
            x, y = x0 + (i % per) * (sq + gap), 20 + (i // per) * (sq + gap)
            out += f'<rect x="{x}" y="{y}" width="{sq}" height="{sq}" rx="2" class="tile"/>'
        out += f'<text x="{x0}" y="14" class="svg-label">{tx(L, "Figure", "Фигура", "Фигура")} {k}</text>'
        x0 += per * (sq + gap) + 30
    return f'<svg viewBox="0 0 {x0} 110" role="img">{out}</svg>'


@reg("pattern", "change", (1, 2, 3),
     hint=("Find how many tiles are added each time. Then write: first figure + step × (number − 1).",
           "Найдите, сколько плиток добавляется каждый раз. Затем: первая фигура + шаг × (номер − 1).",
           "Әр жолы қанша плитка қосылатынын табыңыз. Сосын: бірінші фигура + қадам × (нөмір − 1)."),
     topic=("arithmetic progression sequence nth term", "арифметическая прогрессия последовательность n-й член", "арифметикалық прогрессия тізбек n-ші мүше"))
def pattern(level, L, R):
    a, b = R.randint(3, 6), R.randint(2, 4)
    term = lambda n: a + (n - 1) * b
    t = lambda n: cnt(n, "tile", L, 0)
    ctx = tx(L, f"A designer makes figures from square tiles. Figure 1 has {t(a)}, Figure 2 has {t(term(2))}, Figure 3 has {t(term(3))}, and the pattern continues in the same way.",
             f"Дизайнер составляет фигуры из квадратных плиток. В фигуре 1 — {t(a)}, в фигуре 2 — {t(term(2))}, в фигуре 3 — {t(term(3))}, и закономерность продолжается.",
             f"Дизайнер шаршы плиткалардан фигуралар жасайды. 1-фигурада {t(a)}, 2-фигурада {t(term(2))}, 3-фигурада {t(term(3))}, заңдылық осылай жалғасады.")
    base = {"context": ctx, "visual": pattern_svg(a, b, L),
            "data_text": tx(L, f"Figure 1: {a} tiles, Figure 2: {term(2)}, Figure 3: {term(3)}.", f"Фигура 1: {t(a)}, фигура 2: {t(term(2))}, фигура 3: {t(term(3))}.", f"1-фигура: {a}, 2-фигура: {term(2)}, 3-фигура: {term(3)}.")}
    step1 = tx(L, f"Each figure adds {b} tiles.", f"Каждая фигура добавляет {b} плитки.", f"Әр фигура {b} плитка қосады.")
    if level == 1:
        n = R.randint(8, 25)
        return {**base, "title": tx(L, "Growing pattern", "Растущая закономерность", "Өсетін заңдылық"),
                "question": tx(L, f"How many tiles are in Figure {n}?", f"Сколько плиток в фигуре {n}?", f"{n}-фигурада неше плитка бар?"),
                "answer": num(term(n), 0.01, u("tiles", L)),
                "steps": [step1, f"n → {a} + {b} × (n − 1)", f"{n}: {a} + {b} × {n - 1} = {term(n)}"],
                "wrong": [{"value": a + b * n, "id": "off_by_one"}, {"value": b * n, "id": "forgot_step"}]}
    if level == 2:
        n = R.randint(12, 40)
        return {**base, "title": tx(L, "Which figure?", "Какая фигура?", "Қай фигура?"),
                "question": tx(L, f"A figure has {term(n)} tiles. What is its figure number?", f"Количество плиток: {term(n)}. Какой это номер фигуры?", f"Фигурада {term(n)} плитка бар. Бұл нешінші фигура?"),
                "answer": num(n, 0.01, ""),
                "steps": [f"{a} + {b} × (n − 1) = {term(n)}", f"{b} × (n − 1) = {term(n) - a}", f"n − 1 = {(term(n) - a) // b}  →  n = {n}"],
                "wrong": [{"value": n - 1, "id": "off_by_one"}, {"value": term(n) / b, "id": "forgot_step"}]}
    n = R.randint(5, 12)
    total = n * (2 * a + (n - 1) * b) // 2
    return {**base, "title": tx(L, "Tiles for a whole set", "Плитки на весь набор", "Бүкіл жиынтыққа плитка"),
            "question": tx(L, f"How many tiles are needed to build Figures 1 to {n} (all of them)?", f"Сколько всего плиток нужно, чтобы построить фигуры с 1-й по {n}-ю (все)?",
                           f"1-ден {n}-ге дейінгі барлық фигураларды жасау үшін барлығы неше плитка керек?"),
            "answer": num(total, 0.01, u("tiles", L)),
            "steps": [tx(L, f"Figure {n} has {t(term(n))}.", f"В фигуре {n} — {t(term(n))}.", f"{n}-фигурада {t(term(n))} бар."),
                      tx(L, "Sum = number of figures × (first + last) ÷ 2", "Сумма = число фигур × (первая + последняя) ÷ 2", "Қосынды = фигуралар саны × (бірінші + соңғы) ÷ 2"),
                      f"{n} × ({a} + {term(n)}) ÷ 2 = {total}"],
            "wrong": [{"value": n * term(n), "id": "wrong_operation"}, {"value": term(n), "id": "other_quantity"}]}


@reg("fuel", "change", (1, 2, 3),
     hint=("The consumption is per 100 km: divide the distance by 100, then multiply by the litres per 100 km.",
           "Расход указан на 100 км: разделите расстояние на 100, затем умножьте на литры на 100 км.",
           "Шығын 100 км-ге берілген: қашықтықты 100-ге бөліп, 100 км-ге кететін литрге көбейтіңіз."),
     topic=("rate proportion consumption", "норма расхода пропорция", "шығын мөлшері пропорция"))
def fuel(level, L, R):
    c = R.choice([6.5, 7, 7.5, 8, 9, 10])
    D = R.randint(12, 60) * 10
    p = R.choice([250, 280, 300, 320])
    f = lambda x, d=2: fmt(x, L, d)
    cons = tx(L, f"A car uses {f(c)} litres of petrol per 100 km.", f"Автомобиль расходует {f(c)} л бензина на 100 км.", f"Автомобиль 100 км-ге {f(c)} л бензин жұмсайды.")
    title = tx(L, "Fuel", "Топливо", "Жанармай")
    litres = c * D / 100
    if level == 1:
        return {"title": title, "context": cons, "question": tx(L, f"How many litres of petrol does it use on a {D} km trip?", f"Сколько литров бензина потребуется на поездку в {D} км?", f"{D} км сапарға неше литр бензин кетеді?"),
                "answer": num(rd(litres), 0.011, u("L", L)), "steps": [f"{D} ÷ 100 = {f(D / 100)}", f"{f(D / 100)} × {f(c)} = {f(litres)}"], "wrong": [{"value": c * D, "id": "per_100"}]}
    ctx = cons + " " + tx(L, f"Petrol costs {p} tenge per litre.", f"Бензин стоит {p} тенге за литр.", f"Бензин литрі {p} теңге.")
    if level == 2:
        return {"title": title, "context": ctx, "question": tx(L, f"How much does the petrol for a {D} km trip cost, in tenge?", f"Сколько стоит бензин на поездку в {D} км, в тенге?", f"{D} км сапарға кететін бензин неше теңге тұрады?"),
                "answer": num(rd(litres * p), 0.51, u("tenge", L)), "steps": [f"{D} ÷ 100 × {f(c)} = {f(litres)} L", f"{f(litres)} × {p} = {f(litres * p)}"],
                "wrong": [{"value": litres, "id": "other_quantity"}, {"value": c * D * p, "id": "per_100"}]}
    k = R.choice([2, 3, 4])
    tot = 2 * litres * p
    return {"title": title, "context": ctx, "question": tx(L, f"A trip there and back ({D} km each way) is shared equally by {k} people. How much does each person pay for petrol, in tenge? (Round to the nearest tenge.)",
                                                           f"Поездка туда и обратно ({D} км в одну сторону) оплачивается поровну {k} людьми. Сколько платит за бензин каждый, в тенге? (Округлите до целого тенге.)",
                                                           f"Барып-қайту сапарын ({D} км бір жаққа) {k} адам тең бөліп төлейді. Әрқайсысы бензинге неше теңге төлейді? (Бүтін теңгеге дейін дөңгелектеңіз.)"),
            "answer": num(rd(tot / k, 0), 1.01, u("tenge", L)),
            "steps": [f"2 × {D} = {2 * D} km", f"{2 * D} ÷ 100 × {f(c)} = {f(2 * litres)} L", f"{f(2 * litres)} × {p} = {f(tot)}", f"{f(tot)} ÷ {k} = {f(tot / k, 0)}"],
            "wrong": [{"value": litres * p / k, "id": "forgot_step", "tol": 1.01}, {"value": tot, "id": "forgot_step", "tol": 1.01}]}


@reg("interest", "change", (1, 2, 3),
     hint=("Each year the interest is r% of the CURRENT balance. Multiply the balance by (1 + r/100) once per year.",
           "Каждый год проценты — это r% от ТЕКУЩЕГО остатка. Умножайте остаток на (1 + r/100) раз в год.",
           "Әр жылы пайыз — АҒЫМДАҒЫ қалдықтың r%-ы. Қалдықты жылына бір рет (1 + r/100)-ға көбейтіңіз."),
     topic=("compound interest percentage growth", "сложные проценты рост", "күрделі пайыз өсім"))
def interest(level, L, R):
    name = R.choice(NAMES[L])
    P, r = R.randint(1, 5) * 100000, R.choice([4, 5, 8, 10])
    f = lambda x, d=2: fmt(x, L, d)
    ctx = tx(L, f"{name} puts {f(P, 0)} tenge into a savings account. The bank pays {r}% interest per year, added to the account at the end of each year.",
             f"{name} кладёт {f(P, 0)} тенге на сберегательный счёт. Банк выплачивает {r}% годовых, которые добавляются к счёту в конце каждого года.",
             f"{name} жинақ шотына {f(P, 0)} теңге салады. Банк жылына {r}% пайыз төлейді, ол әр жылдың соңында шотқа қосылады.")
    title = tx(L, "Savings", "Сбережения", "Жинақ")
    if level == 1:
        i = P * r / 100
        return {"title": title, "context": ctx, "question": tx(L, "How much interest does the account earn in the first year?", "Какую сумму процентов (в тенге) принесёт счёт за первый год?", "Шот бірінші жылы қанша пайыз (теңгемен) әкеледі?"),
                "answer": num(i, 0.51, u("tenge", L)), "steps": [f"{f(P, 0)} × {r}/100 = {f(i, 0)}"], "wrong": [{"value": P + i, "id": "other_quantity", "tol": 0.51}]}
    if level == 2:
        tot = P * (1 + r / 100) ** 2
        return {"title": title, "context": ctx, "question": tx(L, "How much is in the account after 2 years?", "Сколько будет на счёте через 2 года?", "2 жылдан кейін шотта қанша болады?"),
                "answer": num(rd(tot), 0.51, u("tenge", L)),
                "steps": [f"{f(P, 0)} × {f(1 + r / 100)} = {f(P * (1 + r / 100))}", f"{f(P * (1 + r / 100))} × {f(1 + r / 100)} = {f(tot)}"],
                "wrong": [{"value": P * (1 + 2 * r / 100), "id": "simple_for_compound", "tol": 0.51}]}
    tot, simple = P * (1 + r / 100) ** 3, P * (1 + 3 * r / 100)
    return {"title": title, "context": ctx, "question": tx(L, "After 3 years, how many tenge more is in the account than if the interest were NOT added to the account each year (simple interest)? (Round to the nearest tenge.)",
                                                           "Через 3 года на сколько тенге на счёте больше, чем если бы проценты НЕ добавлялись к счёту каждый год (простые проценты)? (Округлите до целого тенге.)",
                                                           "3 жылдан кейін шотта пайыз жыл сайын шотқа қосылмаған жағдайға (қарапайым пайыз) қарағанда неше теңге артық? (Бүтін теңгеге дейін дөңгелектеңіз.)"),
            "answer": num(rd(tot - simple, 0), 1.01, u("tenge", L)),
            "steps": [f"{f(P, 0)} × {f(1 + r / 100)}³ = {f(tot)}", f"{f(P, 0)} + 3 × {f(P * r / 100, 0)} = {f(simple, 0)}", f"{f(tot)} − {f(simple, 0)} = {f(tot - simple, 0)}"],
            "wrong": [{"value": tot, "id": "other_quantity", "tol": 1.01}, {"value": tot - P, "id": "other_quantity", "tol": 1.01}]}


def line_svg(hours, temps, L):
    W, H, P = 360, 210, 38
    tmin, tmax = min(temps) - 1, max(temps) + 1
    X = lambda h: P + (W - P - 12) * (h - hours[0]) / (hours[-1] - hours[0])
    Y = lambda t: H - P - (H - 2 * P) * (t - tmin) / (tmax - tmin)
    out = ""
    step = 2 if tmax - tmin > 10 else 1
    for t in range(int(math.ceil(tmin)), int(tmax) + 1, step):
        out += f'<line x1="{P}" x2="{W - 8}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" class="gridline"/><text x="{P - 5}" y="{Y(t) + 4:.1f}" text-anchor="end" class="svg-small">{t}</text>'
    for h in hours:
        out += f'<text x="{X(h):.1f}" y="{H - P + 16}" text-anchor="middle" class="svg-small">{h}:00</text>'
    out += '<polyline class="line" fill="none" points="' + " ".join(f"{X(h):.1f},{Y(t):.1f}" for h, t in zip(hours, temps)) + '"/>'
    out += "".join(f'<circle cx="{X(h):.1f}" cy="{Y(t):.1f}" r="3.5" class="pt"/>' for h, t in zip(hours, temps))
    out += f'<text x="{P - 5}" y="14" text-anchor="end" class="svg-label">°C</text>'
    return f'<svg viewBox="0 0 {W} {H}" role="img">{out}</svg>'


@reg("line_chart", "change", (1, 2, 3),
     hint=("Read the values from the graph first. A change is the later value minus the earlier value.",
           "Сначала считайте значения с графика. Изменение — это позднее значение минус раннее.",
           "Алдымен графиктен мәндерді оқыңыз. Өзгеріс — кейінгі мән минус ертерегі мән."),
     topic=("graph reading rate of change", "чтение графика скорость изменения", "график оқу өзгеру жылдамдығы"))
def line_chart(level, L, R):
    hours = [6, 8, 10, 12, 14, 16, 18]
    t = R.randint(5, 11)
    temps = []
    for h in hours:
        temps.append(t)
        t += R.randint(1, 4) if h < 14 else -R.randint(1, 4)
    base = {"context": tx(L, "The graph shows the air temperature during a day.", "На графике показана температура воздуха в течение дня.", "Графикте тәулік ішіндегі ауа температурасы көрсетілген."),
            "visual": line_svg(hours, temps, L), "data_text": ", ".join(f"{h}:00 → {x}°C" for h, x in zip(hours, temps)),
            "title": tx(L, "Temperature graph", "График температуры", "Температура графигі")}
    f = lambda x, d=2: fmt(x, L, d)
    if level == 1:
        i = R.randint(0, 6)
        return {**base, "question": tx(L, f"What was the temperature at {hours[i]}:00?", f"Какой была температура в {hours[i]}:00?", f"Сағат {hours[i]}:00-де температура қандай болды?"),
                "answer": num(temps[i], 0.01, u("C", L)), "steps": [tx(L, f"At {hours[i]}:00 the point is at {temps[i]}.", f"В {hours[i]}:00 точка находится на отметке {temps[i]}.", f"{hours[i]}:00-де нүкте {temps[i]} белгісінде тұр.")],
                "wrong": [{"value": temps[min(i + 1, 6)], "id": "other_quantity"}]}
    i = 0
    j = R.randint(2, 4)
    if level == 2:
        d = temps[j] - temps[i]
        return {**base, "question": tx(L, f"By how many degrees did the temperature change between {hours[i]}:00 and {hours[j]}:00?", f"На сколько градусов изменилась температура между {hours[i]}:00 и {hours[j]}:00?",
                                       f"Сағат {hours[i]}:00 мен {hours[j]}:00 аралығында температура неше градусқа өзгерді?"),
                "answer": num(d, 0.01, u("C", L)), "steps": [f"{temps[j]} − {temps[i]} = {d}"], "wrong": [{"value": temps[j], "id": "other_quantity"}]}
    d = temps[j] - temps[i]
    dh = hours[j] - hours[i]
    return {**base, "question": tx(L, f"What was the average rate of change of the temperature between {hours[i]}:00 and {hours[j]}:00, in °C per hour? (Round to 2 decimal places.)",
                                   f"Какова средняя скорость изменения температуры между {hours[i]}:00 и {hours[j]}:00, в °C в час? (Округлите до 2 знаков после запятой.)",
                                   f"Сағат {hours[i]}:00 мен {hours[j]}:00 аралығында температураның орташа өзгеру жылдамдығы қанша, °C/сағ? (2 ондық таңбаға дейін дөңгелектеңіз.)"),
            "answer": num(rd(d / dh), 0.011, "°C/h" if L == "en" else "°C/ч" if L == "ru" else "°C/сағ"),
            "steps": [f"{temps[j]} − {temps[i]} = {d}", f"{hours[j]} − {hours[i]} = {dh}", f"{d} ÷ {dh} = {f(d / dh)}"], "wrong": [{"value": d, "id": "forgot_divide"}]}


@reg("choose_model", "change", (1, 2, 3),
     hint=("Ask: what is paid or changes ONCE (the start), and what changes with EACH unit (km, hour, day)?",
           "Спросите себя: что платят или что меняется ОДИН раз (начало), а что — с КАЖДОЙ единицей (км, час, день)?",
           "Өзіңізден сұраңыз: нені БІР рет төлейді немесе нені бір рет өзгертеді (бастапқы), ал нені ӘР бірлікке (км, сағат, күн) қарай?"),
     topic=("formula linear exponential model", "формула линейная показательная модель", "формула сызықтық көрсеткіштік модель"))
def choose_model(level, L, R):
    f = lambda x: fmt(x, L, 0)
    if level == 1:
        b, k = R.choice([300, 400, 500, 600]), R.choice([80, 100, 120, 150])
        q = tx(L, f"A taxi charges a starting fee of {b} tenge plus {k} tenge for each kilometre. Which formula gives the cost C (in tenge) of a trip of d km?",
               f"Такси берёт плату за посадку {b} тенге плюс {k} тенге за каждый километр. Какая формула даёт стоимость поездки C (в тенге) на d км?",
               f"Такси отырғызу үшін {b} теңге және әр километр үшін {k} теңге алады. d км сапарының C құнын (теңгемен) қай формула береді?")
        opts = [f"C = {b} + {k}·d", f"C = ({b} + {k})·d", f"C = {b}·d + {k}", f"C = {b}·{k}·d"]
        steps = [tx(L, f"The starting fee {b} is paid once; {k} is paid for each of the d km.", f"{b} платят один раз; {k} платят за каждый из d км.", f"{b} бір рет төленеді; {k} d км-дің әрқайсысы үшін төленеді."), f"C = {b} + {k}·d"]
        wrong = {1: "misapplied_formula", 2: "misapplied_formula", 3: "misapplied_formula"}
    elif level == 2:
        h0, r = R.choice([20, 24, 30]), R.choice([2, 3, 4])
        q = tx(L, f"A candle is {h0} cm tall. It burns down {r} cm every hour. Which formula gives its height H (in cm) after t hours?",
               f"Свеча имеет высоту {h0} см. Каждый час она сгорает на {r} см. Какая формула даёт её высоту H (в см) через t часов?",
               f"Шамның биіктігі {h0} см. Ол әр сағат сайын {r} см-ге қысқарады. t сағаттан кейінгі H биіктігін (см) қай формула береді?")
        opts = [f"H = {h0} − {r}·t", f"H = {r}·t − {h0}", f"H = {h0} + {r}·t", f"H = ({h0} − {r})·t"]
        steps = [tx(L, "The height starts at the full height and goes DOWN by the same amount every hour.", "Высота начинается с полной и УМЕНЬШАЕТСЯ на одно и то же число каждый час.", "Биіктік толық биіктіктен басталып, әр сағат сайын бірдей шамаға КЕМИДІ."), f"H = {h0} − {r}·t"]
        wrong = {1: "misapplied_formula", 2: "misapplied_formula", 3: "misapplied_formula"}
    else:
        s = R.choice([3, 4, 5])
        q = tx(L, f"A plant is {s} cm tall at the start and its height doubles every day. Which formula gives its height H (in cm) after n days?",
               f"Растение вначале имеет высоту {s} см, и каждый день высота удваивается. Какая формула даёт высоту H (в см) через n дней?",
               f"Өсімдіктің бастапқы биіктігі {s} см, ол күн сайын екі есе өседі. n күннен кейінгі H биіктігін (см) қай формула береді?")
        opts = [f"H = {s}·2ⁿ", f"H = {s} + 2·n", f"H = {s}·n²", f"H = 2·{s}ⁿ"]
        steps = [tx(L, "Doubling means multiplying by 2 each day, so after n days we multiply by 2 exactly n times.", "Удвоение — это умножение на 2 каждый день, значит, за n дней умножаем на 2 ровно n раз.", "Екі есе өсу — күн сайын 2-ге көбейту, яғни n күнде дәл n рет 2-ге көбейтеміз."), f"H = {s}·2ⁿ"]
        wrong = {1: "misapplied_formula", 2: "misapplied_formula", 3: "misapplied_formula"}
    ans, w = choice(R, opts, 0, wrong)
    return {"title": tx(L, "Which formula?", "Какая формула?", "Қай формула?"), "context": tx(L, "Choose the formula that matches the situation.", "Выберите формулу, которая подходит к ситуации.", "Жағдайға сәйкес формуланы таңдаңыз."),
            "question": q, "answer": ans, "steps": steps, "wrong": w}

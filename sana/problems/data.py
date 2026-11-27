"""Uncertainty and data: averages, probability, charts, counting, interpretation."""
from .core import *

# full names: (nominative, prepositional "in ...", genitive "from ...") for ru; kk uses nominative + "ай"
MONTH_FULL = {"en": [("January",) * 3, ("February",) * 3, ("March",) * 3, ("April",) * 3, ("May",) * 3],
              "ru": [("январь", "январе", "января"), ("февраль", "феврале", "февраля"), ("март", "марте", "марта"), ("апрель", "апреле", "апреля"), ("май", "мае", "мая")],
              "kk": [("Қаңтар",) * 3, ("Ақпан",) * 3, ("Наурыз",) * 3, ("Сәуір",) * 3, ("Мамыр",) * 3]}
MONTHS = {"en": ["Jan", "Feb", "Mar", "Apr", "May"], "ru": ["янв", "фев", "мар", "апр", "май"], "kk": ["қаң", "ақп", "нау", "сәу", "мам"]}


@reg("mean_median", "data", (1, 2, 3),
     hint=("Mean = sum of all values ÷ how many values. Median = the middle value after sorting.",
           "Среднее = сумма всех значений ÷ их количество. Медиана = среднее значение после упорядочивания.",
           "Орташа = барлық мәндердің қосындысы ÷ мәндер саны. Медиана = ретке келтіргеннен кейінгі ортаңғы мән."),
     topic=("arithmetic mean median average", "среднее арифметическое медиана", "арифметикалық орта медиана"))
def mean_median(level, L, R):
    f = lambda x, d=2: fmt(x, L, d)
    if level == 1:
        xs = [R.randint(50, 100) for _ in range(R.randint(5, 7))]
        s = sum(xs)
        return {"title": tx(L, "Mean score", "Средний балл", "Орташа балл"),
                "context": tx(L, f"Test scores this term were: {', '.join(map(str, xs))}.", f"Баллы за контрольные работы в этом семестре: {', '.join(map(str, xs))}.", f"Осы тоқсандағы бақылау жұмыстарының баллдары: {', '.join(map(str, xs))}."),
                "question": tx(L, "What is the mean (average) score? (Round to 2 decimal places if needed.)", "Чему равен средний балл? (При необходимости округлите до 2 знаков после запятой.)", "Орташа балл қанша? (Қажет болса, 2 ондық таңбаға дейін дөңгелектеңіз.)"),
                "answer": num(rd(s / len(xs)), 0.011, ""), "steps": [f"{' + '.join(map(str, xs))} = {s}", f"{s} ÷ {len(xs)} = {f(s / len(xs))}"], "wrong": [{"value": float(s), "id": "forgot_divide"}]}
    if level == 2:
        xs = [R.randint(10, 60) for _ in range(6)]
        srt = sorted(xs)
        med = (srt[2] + srt[3]) / 2
        return {"title": tx(L, "Median", "Медиана", "Медиана"),
                "context": tx(L, f"The number of push-ups six students did in one minute: {', '.join(map(str, xs))}.", f"Число отжиманий, которые шесть учеников сделали за одну минуту: {', '.join(map(str, xs))}.", f"Алты оқушының бір минутта жасаған жерден итерілу саны: {', '.join(map(str, xs))}."),
                "question": tx(L, "What is the median?", "Чему равна медиана?", "Медиана неге тең?"), "answer": num(med, 0.01, ""),
                "steps": [tx(L, f"Sorted: {', '.join(map(str, srt))}", f"По порядку: {', '.join(map(str, srt))}", f"Ретімен: {', '.join(map(str, srt))}"),
                          tx(L, "With 6 values the median is the mean of the 3rd and 4th values.", "Для 6 значений медиана — среднее 3-го и 4-го значений.", "6 мән болғанда медиана — 3-ші және 4-ші мәндердің орташасы."), f"({srt[2]} + {srt[3]}) ÷ 2 = {f(med)}"],
                "wrong": [{"value": (xs[2] + xs[3]) / 2, "id": "not_sorted"}, {"value": sum(xs) / 6, "id": "other_quantity", "tol": 0.011}]}
    while True:
        n = R.randint(4, 5)
        xs = [R.randint(55, 95) for _ in range(n)]
        s, need = sum(xs), R.randint(60, 100)
        if (s + need) % (n + 1) == 0:
            break
    M = (s + need) // (n + 1)
    return {"title": tx(L, "Score needed", "Нужный балл", "Қажетті балл"),
            "context": tx(L, f"These are test scores: {', '.join(map(str, xs))}. There is one more test left.", f"Результаты работ: {', '.join(map(str, xs))}. Осталась ещё одна работа.", f"Бақылау жұмыстарының баллдары: {', '.join(map(str, xs))}. Тағы бір жұмыс қалды."),
            "question": tx(L, f"What score is needed on the last test to have a mean of exactly {M}?", f"Какой балл нужно получить за последнюю работу, чтобы средний балл стал ровно {M}?", f"Орташа балл дәл {M} болуы үшін соңғы жұмыстан қанша балл алу керек?"),
            "answer": num(need, 0.01, ""), "steps": [f"{M} × {n + 1} = {M * (n + 1)}", f"{s}", f"{M * (n + 1)} − {s} = {need}"],
            "wrong": [{"value": M * n - s, "id": "forgot_step"}, {"value": M, "id": "other_quantity"}]}


@reg("probability", "data", (1, 2, 3),
     hint=("Probability = favourable outcomes ÷ all possible outcomes. Count both carefully.",
           "Вероятность = благоприятные исходы ÷ все возможные исходы. Аккуратно посчитайте и те и другие.",
           "Ықтималдық = қолайлы нәтижелер ÷ барлық мүмкін нәтижелер. Екеуін де мұқият санаңыз."),
     topic=("probability of an event", "вероятность события", "оқиғаның ықтималдығы"))
def probability(level, L, R):
    r, b, g = R.randint(2, 7), R.randint(2, 7), R.randint(2, 5)
    n = r + b + g
    ctx = tx(L, f"A bag contains {r} red, {b} blue and {g} green marbles. They are identical except for colour.", f"В мешке лежат шарики: красных — {r}, синих — {b}, зелёных — {g}. Они отличаются только цветом.",
             f"Қапшықта {r} қызыл, {b} көк және {g} жасыл шарик бар. Олар тек түсімен ерекшеленеді.")
    fr = lambda a, d: f"{a // gcd(a, d)}/{d // gcd(a, d)}"
    hint_fr = tx(L, "(Give a fraction like 3/8.)", "(Ответ дайте обыкновенной дробью, например 3/8.)", "(Жауапты бөлшек түрінде беріңіз, мысалы 3/8.)")
    title = tx(L, "Probability", "Вероятность", "Ықтималдық")
    if level == 1:
        return {"title": title, "context": ctx + " " + tx(L, "One marble is taken at random.", "Из мешка наугад берут один шарик.", "Қапшықтан кездейсоқ бір шарик алынады."),
                "question": tx(L, "What is the probability that it is red? ", "Какова вероятность, что он красный? ", "Оның қызыл болу ықтималдығы қандай? ") + hint_fr,
                "answer": frac(r, n), "steps": [f"{r} + {b} + {g} = {n}", f"P = {r}/{n} = {fr(r, n)}"], "wrong": [{"value": r / (b + g), "id": "other_quantity", "tol": 0.0015}]}
    if level == 2:
        return {"title": title, "context": ctx + " " + tx(L, "One marble is taken at random.", "Из мешка наугад берут один шарик.", "Қапшықтан кездейсоқ бір шарик алынады."),
                "question": tx(L, "What is the probability that it is NOT green? ", "Какова вероятность, что он НЕ зелёный? ", "Оның жасыл ЕМЕС болу ықтималдығы қандай? ") + hint_fr,
                "answer": frac(n - g, n), "steps": [f"{r} + {b} = {n - g}", f"P = {n - g}/{n}  (= 1 − {g}/{n})"], "wrong": [{"value": g / n, "id": "other_quantity", "tol": 0.0015}]}
    nu, de = r * (r - 1), n * (n - 1)
    return {"title": tx(L, "Two draws", "Два вытягивания", "Екі рет алу"),
            "context": ctx + " " + tx(L, "Two marbles are taken at random, one after the other, without putting the first one back.", "Из мешка наугад берут два шарика подряд, первый обратно не возвращают.", "Қапшықтан кездейсоқ екі шарик бірінен соң бірі алынады, біріншісі қайта салынбайды."),
            "question": tx(L, "What is the probability that BOTH are red? ", "Какова вероятность, что ОБА красные? ", "Екеуі де қызыл болу ықтималдығы қандай? ") + hint_fr,
            "answer": frac(nu, de), "steps": [f"{r}/{n}", f"{r - 1}/{n - 1}", f"{r}/{n} × {r - 1}/{n - 1} = {fr(nu, de)}"], "wrong": [{"value": (r / n) ** 2, "id": "with_replacement", "tol": 0.0015}]}


def bar_svg(labels, vals, L):
    W, H, P = 340, 200, 34
    mx = math.ceil(max(vals) / 100) * 100
    bw = (W - P - 10) / len(labels)
    out = ""
    for g in range(0, mx + 1, 100):
        y = H - P - (H - 2 * P) * g / mx
        out += f'<line x1="{P}" x2="{W - 5}" y1="{y}" y2="{y}" class="gridline"/><text x="{P - 4}" y="{y + 4}" text-anchor="end" class="svg-small">{g}</text>'
    for i, v in enumerate(vals):
        h = (H - 2 * P) * v / mx
        x = P + i * bw + bw * 0.18
        out += f'<rect x="{x}" y="{H - P - h}" width="{bw * 0.64}" height="{h}" rx="3" class="chart-bar"/>'
        out += f'<text x="{x + bw * 0.32}" y="{H - P - h - 4}" text-anchor="middle" class="svg-small">{v}</text>'
        out += f'<text x="{x + bw * 0.32}" y="{H - P + 16}" text-anchor="middle" class="svg-label">{labels[i]}</text>'
    return f'<svg viewBox="0 0 {W} {H}" role="img">{out}</svg>'


PLACES = [("a museum", "музея", "мұражай"), ("a skating rink", "катка", "коньки тебу алаңы"), ("a science centre", "научного центра", "ғылым орталығы"), ("a city library", "городской библиотеки", "қалалық кітапхана")]


def bar_data(R, L):
    labels = MONTHS[L]
    while True:
        vals = [R.randint(12, 48) * 10 for _ in range(5)]
        if len(set(vals)) == 5 and any(vals[k] > vals[0] for k in range(1, 5)):
            break
    place = R.choice(PLACES)
    ctx = tx(L, f"The chart shows the number of visitors to {place[0]} in the first five months of the year.", f"На диаграмме показано число посетителей {place[1]} за первые пять месяцев года.",
             f"Диаграммада жылдың алғашқы бес айындағы {place[2]} келушілерінің саны көрсетілген.")
    return labels, vals, {"context": ctx, "visual": bar_svg(labels, vals, L), "data_text": ", ".join(f"{a} {b}" for a, b in zip(labels, vals))}


@reg("bar_chart", "data", (1, 2, 3),
     hint=("First read the values from the chart. Then decide which operation the question needs.",
           "Сначала считайте значения с диаграммы. Затем решите, какое действие нужно по вопросу.",
           "Алдымен диаграммадан мәндерді оқыңыз. Сосын сұраққа қандай амал керегін шешіңіз."),
     topic=("bar chart diagram percentage increase", "столбчатая диаграмма процентное изменение", "бағанды диаграмма пайыздық өзгеріс"))
def bar_chart(level, L, R):
    labels, vals, base = bar_data(R, L)
    f = lambda x, d=2: fmt(x, L, d)
    base["title"] = tx(L, "Reading a chart", "Чтение диаграммы", "Диаграмманы оқу")
    if level == 1:
        mx, mn = max(vals), min(vals)
        return {**base, "question": tx(L, "How many more visitors were there in the busiest month than in the quietest month?", "На сколько больше посетителей было в самый загруженный месяц, чем в самый спокойный?", "Ең көп келуші болған айда ең аз келуші болған айға қарағанда қанша келуші көп болды?"),
                "answer": num(mx - mn, 0.01, ""), "steps": [f"{labels[vals.index(mx)]}: {mx};  {labels[vals.index(mn)]}: {mn}", f"{mx} − {mn} = {mx - mn}"], "wrong": [{"value": mx, "id": "other_quantity"}]}
    if level == 2:
        s = sum(vals)
        return {**base, "question": tx(L, "What was the mean number of visitors per month?", "Каково среднее число посетителей в месяц?", "Айына орташа неше келуші болды?"),
                "answer": num(s / 5, 0.01, ""), "steps": [f"{' + '.join(map(str, vals))} = {s}", f"{s} ÷ 5 = {f(s / 5)}"], "wrong": [{"value": float(s), "id": "forgot_divide"}]}
    pairs = [(a, b) for a in range(4) for b in range(a + 1, 5) if vals[b] > vals[a]]
    i, j = R.choice(pairs)
    pct = (vals[j] - vals[i]) / vals[i] * 100
    MF = MONTH_FULL[L]
    return {**base, "question": tx(L, f"By what percentage did the number of visitors increase from {MF[i][0]} to {MF[j][0]}? (Round to 1 decimal place.)", f"На сколько процентов выросло число посетителей с {MF[i][2]} по {MF[j][0]}? (Округлите до 1 знака после запятой.)",
                                   f"{MF[i][0]} айынан {MF[j][0]} айына дейін келушілер саны неше пайызға өсті? (1 ондық таңбаға дейін дөңгелектеңіз.)"),
            "answer": num(rd(pct, 1), 0.11, "%"), "steps": [f"{vals[j]} − {vals[i]} = {vals[j] - vals[i]}", f"{vals[j] - vals[i]} ÷ {vals[i]} = {f(pct / 100, 4)}", f"× 100 ≈ {f(pct, 1)}"],
            "wrong": [{"value": (vals[j] - vals[i]) / vals[j] * 100, "id": "percent_base", "tol": 0.11}, {"value": float(vals[j] - vals[i]), "id": "other_quantity"}]}


@reg("outfits", "data", (1, 2, 3),
     hint=("Count with the multiplication principle: choices for the first item × choices for the next, and so on.",
           "Считайте по правилу умножения: число выборов первого × число выборов следующего и т. д.",
           "Көбейту ережесімен санаңыз: бірінші таңдау саны × келесі таңдау саны және т.б."),
     topic=("counting combinations multiplication principle", "комбинаторика правило умножения", "комбинаторика көбейту ережесі"))
def outfits(level, L, R):
    s, t, sh = R.randint(3, 6), R.randint(2, 5), R.randint(2, 4)
    title = tx(L, "Counting", "Подсчёт вариантов", "Нұсқаларды санау")
    if level == 1:
        return {"title": title, "context": tx(L, f"There are {s} different shirts and {t} different pairs of trousers in a wardrobe.", f"В гардеробе: рубашек — {s}, брюк — {t}.", f"Гардеробта {s} түрлі көйлек және {t} түрлі шалбар бар."),
                "question": tx(L, "How many different outfits (one shirt and one pair of trousers) can be made?", "Сколько различных комплектов (одна рубашка и одни брюки) можно составить?", "Бір көйлек пен бір шалбардан тұратын неше түрлі киім жиынтығын құрастыруға болады?"),
                "answer": num(s * t, 0.01, ""), "steps": [f"{s} × {t} = {s * t}"], "wrong": [{"value": s + t, "id": "wrong_operation"}]}
    if level == 2:
        return {"title": title, "context": tx(L, f"There are {s} different shirts, {t} different pairs of trousers and {sh} different pairs of shoes in a wardrobe.", f"В гардеробе: рубашек — {s}, брюк — {t}, пар обуви — {sh}.", f"Гардеробта {s} түрлі көйлек, {t} түрлі шалбар және {sh} түрлі аяқ киім жұбы бар."),
                "question": tx(L, "How many different outfits (one shirt, one pair of trousers and one pair of shoes) can be made?", "Сколько различных комплектов (рубашка, брюки и пара обуви) можно составить?", "Көйлек, шалбар және аяқ киім жұбынан тұратын неше түрлі жиынтық құрастыруға болады?"),
                "answer": num(s * t * sh, 0.01, ""), "steps": [f"{s} × {t} × {sh} = {s * t * sh}"], "wrong": [{"value": s * t, "id": "forgot_step"}, {"value": s + t + sh, "id": "wrong_operation"}]}
    n = R.randint(5, 10)
    return {"title": title, "context": tx(L, f"{n} teams play a tournament. Every team plays every other team exactly once.", f"В турнире участвуют {n} команд. Каждая команда играет с каждой другой ровно один раз.", f"Турнирге {n} команда қатысады. Әр команда қалған әр командамен дәл бір реттен ойнайды."),
            "question": tx(L, "How many matches are played in total?", "Сколько всего матчей будет сыграно?", "Барлығы неше матч ойналады?"),
            "answer": num(n * (n - 1) // 2, 0.01, ""), "steps": [tx(L, f"Each team plays {n - 1} matches: {n} × {n - 1} = {n * (n - 1)}", f"Каждая команда играет {n - 1} матчей: {n} × {n - 1} = {n * (n - 1)}", f"Әр команда {n - 1} матч ойнайды: {n} × {n - 1} = {n * (n - 1)}"),
                                                       tx(L, "Every match was counted twice, so divide by 2.", "Каждый матч посчитан дважды, поэтому делим на 2.", "Әр матч екі рет саналды, сондықтан 2-ге бөлеміз."), f"{n * (n - 1)} ÷ 2 = {n * (n - 1) // 2}"],
            "wrong": [{"value": n * (n - 1), "id": "counted_twice"}, {"value": n * n, "id": "counted_twice"}]}


@reg("true_statement", "data", (1, 2, 3),
     hint=("Check each statement against the chart, one by one. Only one of them is true.",
           "Проверьте каждое утверждение по диаграмме, по очереди. Верно только одно.",
           "Әр тұжырымды диаграммамен кезек-кезек тексеріңіз. Тек біреуі ғана дұрыс."),
     topic=("bar chart reading comparison statements", "столбчатая диаграмма сравнение утверждения", "бағанды диаграмма салыстыру тұжырымдар"))
def true_statement(level, L, R):
    mo = tx(L, "month", "месяц", "ай")

    def make(vals, labels):
        MF = MONTH_FULL[L]

        def render(kind, i, j, k):
            nom = lambda x: MF[x][0]
            pre = lambda x: MF[x][1]
            gen = lambda x: MF[x][2]
            if kind == "max":
                return tx(L, f"{nom(i)} was the busiest month.", f"{nom(i).capitalize()} — самый загруженный месяц.", f"{nom(i)} — ең көп келуші болған ай."), vals[i] == max(vals)
            if kind == "min":
                return tx(L, f"{nom(i)} was the quietest month.", f"{nom(i).capitalize()} — самый спокойный месяц.", f"{nom(i)} — ең аз келуші болған ай."), vals[i] == min(vals)
            if kind == "sum":
                return (tx(L, f"{nom(i)} had more visitors than {nom(j)} and {nom(k)} together.", f"В {pre(i)} посетителей было больше, чем в {pre(j)} и {pre(k)} вместе взятых.",
                           f"{nom(i)} айында келушілер {nom(j)} және {nom(k)} айларындағы келушілердің қосындысынан көп."), vals[i] > vals[j] + vals[k])
            if kind == "double":
                return (tx(L, f"{nom(i)} had more than twice as many visitors as {nom(j)}.", f"В {pre(i)} посетителей было более чем вдвое больше, чем в {pre(j)}.",
                           f"{nom(i)} айында келушілер {nom(j)} айындағыдан екі еседен артық."), vals[i] > 2 * vals[j])
            return (tx(L, f"From {nom(i)} to {nom(j)} the number of visitors grew by more than 20%.", f"С {gen(i)} по {nom(j)} число посетителей выросло более чем на 20%.",
                       f"{nom(i)} айынан {nom(j)} айына дейін келушілер саны 20%-дан астам өсті."), vals[j] > 1.2 * vals[i])
        return render

    kinds = {1: ["max", "min"], 2: ["sum", "double", "max"], 3: ["pct", "sum", "double"]}[level]
    picks = None
    for _ in range(60):
        labels, vals, base = bar_data(R, L)
        render = make(vals, labels)
        for _ in range(200):
            cand = []
            for _ in range(4):
                i, j, k = R.sample(range(5), 3)
                if level == 3:
                    i, j = sorted((i, j))
                cand.append(render(R.choice(kinds), i, j, k))
            if len({p[0] for p in cand}) == 4 and sum(p[1] for p in cand) == 1:
                picks = cand
                break
        if picks:
            break
    ctx = base["context"]
    base["title"] = tx(L, "Which statement is true?", "Какое утверждение верно?", "Қай тұжырым дұрыс?")
    opts = [p[0] for p in picks]
    ci = [p[1] for p in picks].index(True)
    ans, w = choice(R, opts, ci, {}, shuffle=False)
    return {**base, "context": ctx, "question": tx(L, "Which statement is true?", "Какое утверждение верно?", "Қай тұжырым дұрыс?"), "answer": ans,
            "steps": [f"{labels[x]}: {vals[x]}" for x in range(5)] + [tx(L, f"The true statement: {opts[ci]}", f"Верное утверждение: {opts[ci]}", f"Дұрыс тұжырым: {opts[ci]}")], "wrong": w}


@reg("interpret", "data", (1, 2),
     hint=("Translate the statement into numbers: what is compared with what, and by how much?",
           "Переведите утверждение на язык чисел: что с чем сравнивается и на сколько?",
           "Тұжырымды сандар тіліне аударыңыз: нені немен және қаншаға салыстырады?"),
     topic=("percentage change mean meaning interpretation", "проценты среднее смысл интерпретация", "пайыз орта мағына түсіндіру"))
def interpret(level, L, R):
    title = tx(L, "What does it mean?", "Что это значит?", "Бұл нені білдіреді?")
    if level == 1:
        old, p = R.choice([4000, 5000, 8000, 12000]), R.choice([10, 20, 25, 50])
        new = old * (100 + p) // 100
        fa = lambda x: fmt(x, L, 2)
        fm = lambda x: fmt(x, L, 0)
        ctx = tx(L, f"A shop raised the price of a bag from {fm(old)} to {fm(new)} tenge. This is a {p}% increase.", f"Магазин поднял цену сумки с {fm(old)} до {fm(new)} тенге. Это рост на {p}%.",
                 f"Дүкен сөмке бағасын {fm(old)} теңгеден {fm(new)} теңгеге көтерді. Бұл {p}%-ға өсу.")
        opts = [tx(L, f"The new price is {fa(1 + p / 100)} times the old price.", f"Новая цена в {fa(1 + p / 100)} раза больше старой.", f"Жаңа баға ескі бағадан {fa(1 + p / 100)} есе артық."),
                tx(L, f"The new price is {p}% of the old price.", f"Новая цена составляет {p}% от старой.", f"Жаңа баға ескі бағаның {p}%-ы."),
                tx(L, f"The price went up by {p} tenge.", f"Цена выросла на {p} тенге.", f"Баға {p} теңгеге өсті."),
                tx(L, f"The old price was {p}% lower than the new price.", f"Старая цена была на {p}% ниже новой.", f"Ескі баға жаңа бағадан {p}%-ға төмен болды.")]
        steps = [f"{fm(new)} − {fm(old)} = {fm(new - old)}", f"{fm(new - old)} ÷ {fm(old)} = {fa(p / 100)} = {p}%", f"{fm(new)} ÷ {fm(old)} = {fa(1 + p / 100)}"]
        wrong = {1: "percent_base", 2: "other_quantity", 3: "percent_base"}
    else:
        n, m = R.randint(20, 30), R.randint(60, 80)
        ctx = tx(L, f"The mean score of a class of {n} students on a test was {m}.", f"Средний балл класса из {n} учеников за контрольную был {m}.", f"{n} оқушысы бар сыныптың бақылау жұмысы бойынша орташа балы {m} болды.")
        opts = [tx(L, f"The sum of all the scores is {n} × {m}.", f"Сумма всех баллов равна {n} × {m}.", f"Барлық баллдардың қосындысы {n} × {m}-ге тең."),
                tx(L, f"Every student scored {m}.", f"Каждый ученик получил {m}.", f"Әр оқушы {m} балл алды."),
                tx(L, f"Half of the students scored below {m}.", f"Половина учеников получила меньше {m}.", f"Оқушылардың жартысы {m}-дан төмен алды."),
                tx(L, f"The most common score was {m}.", f"Самым частым баллом был {m}.", f"Ең жиі кездесетін балл {m} болды.")]
        steps = [tx(L, f"Mean = sum ÷ number of values, so sum = mean × number.", "Среднее = сумма ÷ количество, значит сумма = среднее × количество.", "Орташа = қосынды ÷ саны, яғни қосынды = орташа × саны."), f"{m} × {n}"]
        wrong = {1: "other_quantity", 2: "other_quantity", 3: "other_quantity"}
    ans, w = choice(R, opts, 0, wrong)
    return {"title": title, "context": ctx, "question": tx(L, "Which statement is correct?", "Какое утверждение верно?", "Қай тұжырым дұрыс?"), "answer": ans, "steps": steps, "wrong": w}

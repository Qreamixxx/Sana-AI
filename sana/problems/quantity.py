"""Quantity: prices, percentages, scale, exchange, ratios, estimation."""
from .core import *


@reg("unit_price", "quantity", (1, 2, 3),
     hint=("Compare prices for the same amount: divide each price by its quantity.",
           "Сравните цены за одинаковое количество: разделите цену на количество.",
           "Бірдей мөлшерге бағаны салыстырыңыз: бағаны мөлшерге бөліңіз."),
     topic=("unit price ratio comparison", "цена за единицу отношение сравнение", "бірлік бағасы қатынас салыстыру"))
def unit_price(level, L, R):
    item, big, small, base = R.choice([
        (("orange juice", "апельсиновый сок", "апельсин шырыны"), "L", "ml", 900),
        (("rice", "рис", "күріш"), "kg", "g", 600),
        (("shampoo", "шампунь", "шампунь"), "L", "ml", 2500),
        (("washing powder", "стиральный порошок", "кір жуғыш ұнтақ"), "kg", "g", 1200)])
    n = 3 if level == 3 else 2
    sizes = [0.5, 0.75, 1, 1.5, 2, 2.5, 3, 5]
    while True:
        qs = R.sample(sizes, n)
        ps = [int(round(q * base * (0.8 + R.random() * 0.4), -1)) for q in qs]
        ups = [p / q for p, q in zip(ps, qs)]
        s = sorted(ups)
        if (s[1] - s[0]) / s[0] < 0.04:
            continue
        best = ups.index(s[0])
        break
    labs = "ABC"[:n]
    B, S = u(big, L), u(small, L)

    def show(q, i):
        return f"{fmt(q * 1000, L, 0)} {S}" if level >= 2 and i % 2 == 1 else f"{fmt(q, L)} {B}"

    lines = [tx(L, f"Pack {labs[i]}: {show(q, i)} for {cnt(ps[i], 'tenge', L)}",
                f"Упаковка {labs[i]}: {show(q, i)} — {cnt(ps[i], 'tenge', L)}",
                f"{labs[i]} қаптамасы: {show(q, i)} — {cnt(ps[i], 'tenge', L)}") for i, q in enumerate(qs)]
    ctx = tx(L, f"A shop sells {item[0]} in different packs:\n", f"В магазине продаётся {item[1]} в разных упаковках:\n",
             f"Дүкенде {item[2]} әртүрлі қаптамада сатылады:\n") + "\n".join(lines)
    opts = [tx(L, f"Pack {c}", f"Упаковка {c}", f"{c} қаптамасы") for c in labs]
    wrong = {ps.index(min(ps)): "cheapest_total"} if ps.index(min(ps)) != best else {}
    ans, w = choice(R, opts, best, wrong, shuffle=False)
    steps = []
    if level >= 2:
        steps.append(tx(L, f"Convert everything to {B} first (1 {B} = 1000 {S}).",
                        f"Сначала переведите всё в {B} (1 {B} = 1000 {S}).", f"Алдымен бәрін {B}-ге айналдырыңыз (1 {B} = 1000 {S})."))
    for i, q in enumerate(qs):
        steps.append(tx(L, f"Pack {labs[i]}: {fmt(ps[i], L)} ÷ {fmt(q, L)} = {fmt(ups[i], L, 1)} tenge per {B}",
                        f"Упаковка {labs[i]}: {fmt(ps[i], L)} ÷ {fmt(q, L)} = {fmt(ups[i], L, 1)} тенге за {B}",
                        f"{labs[i]} қаптамасы: {fmt(ps[i], L)} ÷ {fmt(q, L)} = {fmt(ups[i], L, 1)} теңге / {B}"))
    steps.append(tx(L, f"The lowest price per {B} is Pack {labs[best]}.", f"Самая низкая цена за {B} — упаковка {labs[best]}.",
                    f"Ең төмен баға ({B}) — {labs[best]} қаптамасы."))
    return {"title": tx(L, "Best buy", "Выгодная покупка", "Тиімді сатып алу"), "context": ctx,
            "question": tx(L, f"Which pack gives the lowest price per {B}?", f"В какой упаковке цена за 1 {B} самая низкая?",
                           f"Қай қаптамада 1 {B} бағасы ең төмен?"),
            "answer": ans, "steps": steps, "wrong": w}


@reg("percent", "quantity", (1, 2, 3),
     hint=("A percentage is a part of 100: find it for the starting amount, then combine it with that amount.",
           "Процент — это часть от 100: найдите его от исходной суммы, затем соедините с этой суммой.",
           "Пайыз — 100-дің бір бөлігі: оны бастапқы шамадан тауып, сол шамамен біріктіріңіз."),
     topic=("percentage discount percent of a number", "проценты скидка процент от числа", "пайыз жеңілдік санның пайызы"))
def percent(level, L, R):
    name = R.choice(NAMES[L])
    z = lambda x: cnt(x, "tenge", L, 0)
    f = lambda x, d=2: fmt(x, L, d)
    if level == 1:
        item, lo, hi = R.choice([(("a bicycle", "велосипед", "велосипед"), 60, 150), (("a jacket", "куртка", "күртеше"), 15, 45),
                                 (("a tablet", "планшет", "планшет"), 80, 200), (("a pair of headphones", "наушники", "құлаққап"), 8, 30),
                                 (("a backpack", "рюкзак", "рюкзак"), 8, 20)])
        P, d = R.randint(lo, hi) * 1000, R.choice([10, 15, 20, 25, 30, 40])
        ans = P * (1 - d / 100)
        ctx = tx(L, f"{item[0].capitalize()} costs {z(P)}. During a sale every price is reduced by {d}%.",
                 f"{item[1].capitalize()} стоит {z(P)}. Во время распродажи все цены снижаются на {d}%.",
                 f"{item[2].capitalize()} бағасы {z(P)}. Сатылым кезінде барлық баға {d}%-ға төмендейді.")
        return {"title": tx(L, "Sale price", "Цена по распродаже", "Жеңілдік бағасы"), "context": ctx,
                "question": tx(L, "What is the sale price?", "Какова цена по распродаже?", "Жеңілдіктен кейінгі баға қандай?"),
                "answer": num(rd(ans), 0.01, u("tenge", L)),
                "steps": [tx(L, f"{d}% of {P} = {f(P * d / 100)}", f"{d}% от {P} = {f(P * d / 100)}", f"{P}-тің {d}%-ы = {f(P * d / 100)}"),
                          f"{P} − {f(P * d / 100)} = {f(ans)}"],
                "wrong": [{"value": P * d / 100, "id": "other_quantity"}, {"value": P * (1 + d / 100), "id": "wrong_operation"}]}
    if level == 2:
        P, d, t = R.randint(20, 150) * 1000, R.choice([10, 20, 25, 30]), R.choice([5, 8, 10, 12])
        after = P * (1 - d / 100)
        ans = after * (1 + t / 100)
        ctx = tx(L, f"{name} wants to buy a phone with a price tag of {z(P)}. The shop gives a {d}% discount. {name} buys it in instalments for 12 months, and for that the shop adds {t}% to the price after the discount.",
                 f"{name} хочет купить телефон (цена на ценнике — {z(P)}). Магазин даёт скидку {d}%. {name} берёт телефон в рассрочку на 12 месяцев, и за это магазин добавляет {t}% к цене после скидки.",
                 f"{name} бағасы {z(P)} болатын телефон сатып алғысы келеді. Дүкен {d}% жеңілдік береді. {name} телефонды 12 айға бөліп төлеуге алады, ол үшін дүкен жеңілдіктен кейінгі бағаға {t}% қосады.")
        return {"title": tx(L, "Discount and instalments", "Скидка и рассрочка", "Жеңілдік және бөліп төлеу"), "context": ctx,
                "question": tx(L, "How much does the phone cost in the end?", "Сколько в итоге стоит телефон?", "Телефонның соңғы бағасы қанша?"),
                "answer": num(rd(ans), 0.011, u("tenge", L)),
                "steps": [tx(L, f"After the discount: {P} × {f(1 - d / 100)} = {f(after)}", f"После скидки: {P} × {f(1 - d / 100)} = {f(after)}",
                             f"Жеңілдіктен кейін: {P} × {f(1 - d / 100)} = {f(after)}"),
                          tx(L, f"Adding the instalment mark-up: {f(after)} × {f(1 + t / 100)} = {f(ans)}", f"Добавляем наценку за рассрочку: {f(after)} × {f(1 + t / 100)} = {f(ans)}",
                             f"Бөліп төлеу үстемесін қосамыз: {f(after)} × {f(1 + t / 100)} = {f(ans)}"),
                          tx(L, "The two percentages cannot simply be added or subtracted.", "Два процента нельзя просто сложить или вычесть.",
                             "Екі пайызды жай қосуға не азайтуға болмайды.")],
                "wrong": [{"value": P * (1 - d / 100 + t / 100), "id": "added_percents"}, {"value": after, "id": "forgot_step"},
                          {"value": P * (1 + t / 100), "id": "forgot_step"}]}
    d, O = R.choice([20, 25, 40, 50]), R.randint(10, 150) * 1000
    S = O * (1 - d / 100)
    ctx = tx(L, f"An item is in a sale for {z(S)}. The sale price is {d}% lower than the original price.",
             f"Товар продаётся на распродаже за {z(S)}. Цена по распродаже на {d}% ниже первоначальной.",
             f"Тауар сатылымда {z(S)} тұрады. Сатылым бағасы бастапқы бағадан {d}% төмен.")
    return {"title": tx(L, "Original price", "Первоначальная цена", "Бастапқы баға"), "context": ctx,
            "question": tx(L, "What was the original price?", "Какой была первоначальная цена?", "Бастапқы баға қанша болды?"),
            "answer": num(O, 0.01, u("tenge", L)),
            "steps": [tx(L, f"The sale price is {100 - d}% of the original price.", f"Цена по распродаже составляет {100 - d}% от первоначальной.",
                         f"Сатылым бағасы бастапқы бағаның {100 - d}%-ы."),
                      tx(L, f"Original = {f(S)} ÷ {f((100 - d) / 100)} = {f(O)}", f"Первоначальная = {f(S)} ÷ {f((100 - d) / 100)} = {f(O)}",
                         f"Бастапқы = {f(S)} ÷ {f((100 - d) / 100)} = {f(O)}")],
            "wrong": [{"value": S * (1 + d / 100), "id": "percent_base"}, {"value": S + d, "id": "percent_base"}]}


@reg("scale_map", "quantity", (1, 2, 3),
     hint=("1 cm on the map stands for the scale number in cm in reality. Convert to km at the end.",
           "1 см на карте — это число масштаба в сантиметрах на местности. В конце переведите в км.",
           "Картадағы 1 см жергілікті жерде масштаб саны см-ге тең. Соңында км-ге айналдырыңыз."),
     topic=("map scale ratio", "масштаб карты отношение", "карта масштабы қатынас"))
def scale_map(level, L, R):
    S = R.choice([25000, 50000, 100000, 200000])
    place = R.choice([("the school and the lake", "школой и озером", "мектеп пен көл"), ("two villages", "двумя деревнями", "екі ауыл"),
                      ("the campsite and the waterfall", "кемпингом и водопадом", "кемпинг пен сарқырама"),
                      ("the station and the stadium", "вокзалом и стадионом", "вокзал мен стадион")])
    f = lambda x, d=2: fmt(x, L, d)
    if level <= 2:
        cm = R.randint(2, 15) if level == 1 else R.randint(21, 150) / 10
        km = cm * S / 100000
        return {"title": tx(L, "Map scale", "Масштаб карты", "Карта масштабы"),
                "context": tx(L, f"A map has the scale 1 : {f(S, 0)}. On the map, the distance between {place[0]} is {f(cm, 1)} cm.",
                              f"Масштаб карты 1 : {f(S, 0)}. На карте расстояние между {place[1]} равно {f(cm, 1)} см.",
                              f"Картаның масштабы 1 : {f(S, 0)}. Картада {place[2]} арасындағы қашықтық {f(cm, 1)} см."),
                "question": tx(L, "What is the real distance in kilometres?", "Каково реальное расстояние в километрах?", "Нақты қашықтық неше километр?"),
                "answer": num(rd(km, 3), 0.01, u("km", L)),
                "steps": [tx(L, f"1 cm on the map = {f(S, 0)} cm in reality = {f(S / 100000, 3)} km", f"1 см на карте = {f(S, 0)} см на местности = {f(S / 100000, 3)} км",
                             f"Картада 1 см = жерде {f(S, 0)} см = {f(S / 100000, 3)} км"),
                          f"{f(cm, 1)} × {f(S / 100000, 3)} = {f(km, 3)} km"],
                "wrong": [{"value": cm * S / 100, "id": "forgot_convert"}, {"value": cm * S / 1000, "id": "forgot_convert"}]}
    km = R.randint(3, 40)
    cm = km * 100000 / S
    return {"title": tx(L, "Drawing a map", "Рисуем карту", "Карта сызу"),
            "context": tx(L, f"Students are drawing a map with scale 1 : {f(S, 0)}. The real distance between {place[0]} is {km} km.",
                          f"Школьники рисуют карту в масштабе 1 : {f(S, 0)}. Реальное расстояние между {place[1]} — {km} км.",
                          f"Оқушылар масштабы 1 : {f(S, 0)} карта сызып жатыр. {place[2]} арасындағы нақты қашықтық — {km} км."),
            "question": tx(L, "How long should this distance be on the map, in cm?", "Какой длины должно быть это расстояние на карте, в см?",
                           "Бұл қашықтық картада неше см болуы керек?"),
            "answer": num(rd(cm, 2), 0.011, u("cm", L)),
            "steps": [f"{km} km = {f(km * 100000, 0)} cm", f"{f(km * 100000, 0)} ÷ {f(S, 0)} = {f(cm)} cm"],
            "wrong": [{"value": km * 100000 * S / 100000, "id": "wrong_operation"}, {"value": km * 1000 / S * 100, "id": "forgot_convert"}]}


@reg("exchange", "quantity", (1, 2, 3),
     hint=("Check the direction: 1 USD buys many tenge, so going from tenge to USD means dividing.",
           "Проверьте направление: за 1 USD дают много тенге, поэтому из тенге в USD — делим.",
           "Бағытты тексеріңіз: 1 USD-қа көп теңге беріледі, сондықтан теңгеден USD-ге өту — бөлу."),
     topic=("currency exchange rate ratio", "обмен валюты курс", "валюта айырбастау бағам"))
def exchange(level, L, R):
    name = R.choice(NAMES[L])
    rate = R.choice([450, 470, 480, 500, 520])
    f = lambda x, d=2: fmt(x, L, d)
    rule = tx(L, f"The bank exchange rate is 1 USD = {rate} tenge.", f"Курс в банке: 1 USD = {rate} тенге.", f"Банк бағамы: 1 USD = {rate} теңге.")
    if level == 1:
        usd = R.choice([20, 50, 75, 120, 150])
        return {"title": tx(L, "Exchange", "Обмен валюты", "Валюта айырбастау"),
                "context": rule + " " + tx(L, f"{name} exchanges {usd} USD.", f"{name} обменивает {usd} USD.", f"{name} {usd} USD айырбастайды."),
                "question": tx(L, f"How many tenge does {name} receive?", f"Сколько тенге получает {name}?", f"{name} неше теңге алады?"),
                "answer": num(usd * rate, 0.01, u("tenge", L)),
                "steps": [f"{usd} × {rate} = {f(usd * rate, 0)}"], "wrong": [{"value": usd / rate, "id": "wrong_operation"}]}
    amount = R.choice([30000, 45000, 60000, 100000])
    if level == 2:
        ans = amount / rate
        return {"title": tx(L, "Back to dollars", "Обратно в доллары", "Қайта долларға"),
                "context": rule + " " + tx(L, f"{name} has {f(amount, 0)} tenge and exchanges all of it into USD.", f"{name} обменивает на USD все свои {f(amount, 0)} тенге.",
                                           f"{name} қолындағы {f(amount, 0)} теңгенің бәрін USD-ге айырбастайды."),
                "question": tx(L, "How many USD does the bank pay out? (Round to 2 decimal places.)", "Сколько USD выдаст банк? (Округлите до 2 знаков после запятой.)",
                               "Банк неше USD береді? (2 ондық таңбаға дейін дөңгелектеңіз.)"),
                "answer": num(rd(ans), 0.011, u("usd", L)),
                "steps": [f"{f(amount, 0)} ÷ {rate} = {f(ans)}"], "wrong": [{"value": amount * rate, "id": "wrong_operation"}]}
    fee = R.choice([2, 3, 5])
    net = amount * (1 - fee / 100)
    ans = net / rate
    return {"title": tx(L, "Exchange with a fee", "Обмен с комиссией", "Комиссиямен айырбастау"),
            "context": rule + " " + tx(L, f"The bank takes a {fee}% fee from the amount in tenge before exchanging. {name} exchanges {f(amount, 0)} tenge.",
                                       f"Банк удерживает комиссию {fee}% от суммы в тенге до обмена. {name} обменивает {f(amount, 0)} тенге.",
                                       f"Банк айырбастаудан бұрын теңгедегі сомадан {fee}% комиссия ұстайды. {name} {f(amount, 0)} теңге айырбастайды."),
            "question": tx(L, "How many USD does the bank pay out? (Round to 2 decimal places.)", "Сколько USD выдаст банк? (Округлите до 2 знаков после запятой.)",
                           "Банк неше USD береді? (2 ондық таңбаға дейін дөңгелектеңіз.)"),
            "answer": num(rd(ans), 0.011, u("usd", L)),
            "steps": [f"{f(amount, 0)} × {f(1 - fee / 100)} = {f(net, 0)}", f"{f(net, 0)} ÷ {rate} = {f(ans)}"],
            "wrong": [{"value": amount / rate, "id": "forgot_step"}, {"value": amount * (1 + fee / 100) / rate, "id": "percent_base"}]}


@reg("mixing", "quantity", (1, 2, 3),
     hint=("Keep the ratio: whatever you multiply one part by, multiply the other part by the same number.",
           "Сохраняйте отношение: на сколько умножили одну часть, на столько же умножьте другую.",
           "Қатынасты сақтаңыз: бір бөлікті қанша есе көбейтсеңіз, екінші бөлікті де сонша есе көбейтіңіз."),
     topic=("ratio proportion mixture", "отношение пропорция смесь", "қатынас пропорция қоспа"))
def mixing(level, L, R):
    a, b = R.choice([(2, 3), (1, 4), (3, 5), (2, 5)])
    k = R.randint(2, 6)
    f = lambda x, d=2: fmt(x, L, d)
    rule = tx(L, f"To make green paint, blue and yellow paint are mixed in the ratio {a} : {b} (blue : yellow).",
              f"Чтобы получить зелёную краску, синюю и жёлтую краски смешивают в отношении {a} : {b} (синяя : жёлтая).",
              f"Жасыл бояу алу үшін көк және сары бояуды {a} : {b} қатынасында (көк : сары) араластырады.")
    title = tx(L, "Mixing paint", "Смешиваем краску", "Бояу араластыру")
    if level == 1:
        return {"title": title, "context": rule + " " + tx(L, f"{a * k} L of blue paint is used.", f"Используется {a * k} л синей краски.", f"{a * k} л көк бояу қолданылады."),
                "question": tx(L, "How many litres of yellow paint are needed?", "Сколько литров жёлтой краски нужно?", "Неше литр сары бояу қажет?"),
                "answer": num(b * k, 0.01, u("L", L)),
                "steps": [tx(L, f"{a * k} ÷ {a} = {k} (the ratio is repeated {k} times)", f"{a * k} ÷ {a} = {k} (отношение повторяется {k} раз)", f"{a * k} ÷ {a} = {k} (қатынас {k} рет қайталанады)"),
                          f"{k} × {b} = {b * k}"],
                "wrong": [{"value": a * k + (b - a), "id": "additive_ratio"}]}
    if level == 2:
        T = (a + b) * k
        return {"title": title, "context": rule + " " + tx(L, f"{T} L of green paint is needed in total.", f"Всего нужно {T} л зелёной краски.", f"Барлығы {T} л жасыл бояу қажет."),
                "question": tx(L, "How many litres of blue paint are needed?", "Сколько литров синей краски нужно?", "Неше литр көк бояу қажет?"),
                "answer": num(a * k, 0.01, u("L", L)),
                "steps": [f"{a} + {b} = {a + b}", f"{T} ÷ {a + b} = {k}", f"{k} × {a} = {a * k}"],
                "wrong": [{"value": T * a / b, "id": "inverted_ratio"}, {"value": T / a, "id": "forgot_step"}]}
    while True:
        B, Y = R.randint(6, 20), R.randint(6, 20)
        kk = min(B / a, Y / b)
        if abs(B / a - Y / b) > 0.3:
            break
    tot = kk * (a + b)
    return {"title": title, "context": rule + " " + tx(L, f"There are {B} L of blue paint and {Y} L of yellow paint.", f"Есть {B} л синей и {Y} л жёлтой краски.", f"{B} л көк және {Y} л сары бояу бар."),
            "question": tx(L, "What is the largest amount of green paint that can be made, in litres? (Round to 2 decimal places.)", "Какое наибольшее количество зелёной краски можно получить, в литрах? (Округлите до 2 знаков.)",
                           "Ең көбі неше литр жасыл бояу жасауға болады? (2 ондық таңбаға дейін дөңгелектеңіз.)"),
            "answer": num(rd(tot), 0.011, u("L", L)),
            "steps": [f"{B} ÷ {a} = {f(B / a)};  {Y} ÷ {b} = {f(Y / b)}", tx(L, f"The smaller number limits the mixture: {f(kk)} portions.", f"Меньшее число ограничивает смесь: {f(kk)} порции.", f"Кіші сан қоспаны шектейді: {f(kk)} үлес."),
                      f"{f(kk)} × ({a} + {b}) = {f(tot)}"],
            "wrong": [{"value": B + Y, "id": "ignored_limit"}]}


@reg("estimate", "quantity", (1, 2, 3),
     hint=("Round each number to something easy (like the nearest 10) and calculate in your head.",
           "Округлите каждое число до удобного (например, до десятков) и посчитайте в уме.",
           "Әр санды ыңғайлы санға (мысалы, ондыққа) дөңгелектеп, ауызша есептеңіз."),
     topic=("estimation rounding approximate", "оценка округление приближённое значение", "бағалау дөңгелектеу жуық мән"))
def estimate(level, L, R):
    f = lambda x, d=2: fmt(x, L, d)
    if level == 1:
        a, b = R.randint(21, 69), R.choice([11, 12, 13, 14, 16, 17, 18, 19, 21, 22, 23, 24])
        approx = round(a, -1) * round(b, -1)
        vals = [approx // 10, approx // 2, approx, approx * 10]
        q = tx(L, f"A farmer sowed {a} hectares of wheat. One hectare gives about {b} centners of grain. Which of these is the best estimate of the whole harvest, in centners?",
               f"Фермер засеял пшеницей {a} гектаров. С одного гектара собирают около {b} центнеров зерна. Какое из чисел лучше всего оценивает весь урожай в центнерах?",
               f"Фермер {a} гектар жерге бидай екті. Бір гектардан шамамен {b} центнер астық жиналады. Мына сандардың қайсысы бүкіл өнімді (центнермен) ең жақсы бағалайды?")
        steps = [f"{a} × {b}", f"{a} ≈ {round(a, -1)};  {b} ≈ {round(b, -1)}", f"{round(a, -1)} × {round(b, -1)} = {approx}  ({a} × {b} = {a * b})"]
        wrong = {0: "order_of_magnitude", 3: "order_of_magnitude"}
        ci = 2
    elif level == 2:
        ps = [R.choice([1990, 2990, 990, 490, 1450, 3990]) for _ in range(3)]
        tot = sum(ps)
        r100 = lambda p: int(p / 100 + 0.5) * 100
        approx = int(round(tot / 500) * 500)
        vals = sorted({approx, max(500, approx - 1000), approx + 1000, approx * 10})
        ci = vals.index(approx)
        q = tx(L, f"In a shop, three items cost {', '.join(f(p, 0) for p in ps)} tenge. About how much is this in total, in tenge?",
               f"В магазине три товара стоят {', '.join(f(p, 0) for p in ps)} тенге. Примерно сколько это всего, в тенге?",
               f"Дүкенде үш тауардың бағасы: {', '.join(f(p, 0) for p in ps)} теңге. Барлығы шамамен неше теңге?")
        steps = [f"{' + '.join(f(p, 0) for p in ps)} ≈ {' + '.join(f(r100(p), 0) for p in ps)} = {f(sum(r100(p) for p in ps), 0)}", f"{f(tot, 0)} ≈ {f(approx, 0)}"]
        wrong = {i: "order_of_magnitude" for i, v in enumerate(vals) if v == approx * 10}
    else:
        X = R.choice([405, 612, 298, 1190, 803])
        approx = int(round(0.2 * X / 10) * 10) if 0.2 * X >= 50 else int(round(0.2 * X))
        vals = sorted({approx, approx * 10, max(1, approx // 10), approx * 2})
        ci = vals.index(approx)
        q = tx(L, f"About how much is 19.8% of {X}?", f"Примерно сколько составляет 19,8% от {X}?", f"{X}-тің 19,8%-ы шамамен қанша?")
        steps = [f"{f(19.8, 1)}% ≈ 20% = 1/5", f"{X} ÷ 5 = {f(X / 5)} ≈ {approx}"]
        wrong = {i: "order_of_magnitude" for i, v in enumerate(vals) if v in (approx * 10, max(1, approx // 10))}
    opts = [f(v, 0) for v in vals]
    ans, w = choice(R, opts, ci, wrong, shuffle=False)
    return {"title": tx(L, "Estimate", "Оценка", "Бағалау"), "context": tx(L, "No calculator: estimate in your head.", "Без калькулятора: оцените в уме.", "Калькуляторсыз: ауызша бағалаңыз."),
            "question": q, "answer": ans, "steps": steps, "wrong": w}

"""Space and shape: area, volume, Pythagoras, similar triangles."""
from .core import *


def floor_svg(W, Ln, w, l, L):
    s, P = 26, 30
    m = u("m", L)
    pts = [(0, 0), (W - w, 0), (W - w, l), (W, l), (W, Ln), (0, Ln)]
    poly = " ".join(f"{P + x * s},{P + y * s}" for x, y in pts)
    t = lambda x, y, txt, anc="middle": f'<text x="{x}" y="{y}" text-anchor="{anc}" class="svg-label">{txt}</text>'
    return (f'<svg viewBox="0 0 {W * s + 2 * P + 30} {Ln * s + 2 * P}" role="img"><polygon points="{poly}" class="shape"/>'
            + t(P + (W - w) * s / 2, P - 8, f"{W - w} {m}") + t(P - 6, P + Ln * s / 2, f"{Ln} {m}", "end")
            + t(P + W * s / 2, P + Ln * s + 18, f"{W} {m}") + t(P + W * s + 6, P + (l + Ln) * s / 2, f"{Ln - l} {m}", "start") + "</svg>")


def floor_params(R):
    W, Ln = R.randint(6, 10), R.randint(5, 9)
    w, l = R.randint(2, W - 3), R.randint(2, Ln - 3)
    return W, Ln, w, l


def floor_base(W, Ln, w, l, L):
    return {"context": tx(L, "The plan shows the floor of a room (not to scale). All corners are right angles.", "На плане показан пол комнаты (без соблюдения масштаба). Все углы прямые.",
                          "Жоспарда бөлменің едені көрсетілген (масштабсыз). Барлық бұрыштар тік."),
            "visual": floor_svg(W, Ln, w, l, L),
            "data_text": tx(L, f"L-shaped floor: bottom side {W} m, left side {Ln} m, top side {W - w} m, right side {Ln - l} m. A {w} m × {l} m rectangle is missing from the top-right corner.",
                            f"Пол в форме буквы Г: нижняя сторона {W} м, левая {Ln} м, верхняя {W - w} м, правая {Ln - l} м. В правом верхнем углу вырезан прямоугольник {w} м × {l} м.",
                            f"Г тәрізді еден: төменгі қабырға {W} м, сол жақ {Ln} м, жоғарғы {W - w} м, оң жақ {Ln - l} м. Оң жақ жоғарғы бұрыштан {w} м × {l} м тікбұрыш қиылған.")}


def area_steps(W, Ln, w, l, L):
    return [tx(L, f"Missing corner: {w} m wide, {l} m high", f"Вырезанный угол: {w} м в ширину, {l} м в высоту", f"Қиылған бұрыш: ені {w} м, биіктігі {l} м"),
            f"{W} × {Ln} − {w} × {l} = {W * Ln} − {w * l} = {W * Ln - w * l}"]


@reg("floor", "space", (1, 2, 3),
     hint=("Split the shape into rectangles, or take a big rectangle and subtract the missing corner.",
           "Разбейте фигуру на прямоугольники или возьмите большой прямоугольник и вычтите недостающий угол.",
           "Фигураны тікбұрыштарға бөліңіз немесе үлкен тікбұрыштан жетіспейтін бұрышты алып тастаңыз."),
     topic=("area of rectangle composite figure", "площадь прямоугольника площадь составной фигуры", "тіктөртбұрыштың ауданы күрделі фигураның ауданы"))
def floor(level, L, R):
    W, Ln, w, l = floor_params(R)
    area = W * Ln - w * l
    base = floor_base(W, Ln, w, l, L)
    st = area_steps(W, Ln, w, l, L)
    f = lambda x, d=3: fmt(x, L, d)
    if level == 1:
        return {**base, "title": tx(L, "Floor area", "Площадь пола", "Еден ауданы"), "question": tx(L, "What is the area of the floor in m²?", "Чему равна площадь пола в м²?", "Еденнің ауданы неше м²?"),
                "answer": num(area, 0.01, u("m2", L)), "steps": st, "wrong": [{"value": W * Ln, "id": "ignored_cutout"}]}
    cov = R.choice([1.5, 2, 2.5])
    if level == 2:
        boxes = math.ceil(area / cov - 1e-9)
        return {**base, "title": tx(L, "Buying tiles", "Покупка плитки", "Плитка сатып алу"),
                "question": tx(L, f"One box of tiles covers {fmt(cov, L)} m². How many boxes must be bought to cover the floor?", f"Одна коробка плитки покрывает {fmt(cov, L)} м². Сколько коробок нужно купить, чтобы покрыть пол?",
                               f"Бір қорап плитка {fmt(cov, L)} м² алаңды жабады. Еденді жабу үшін неше қорап сатып алу керек?"),
                "answer": num(boxes, 0.01, u("boxes", L)),
                "steps": st + [f"{area} ÷ {fmt(cov, L)} = {f(area / cov)}", tx(L, f"You cannot buy part of a box, so round UP: {boxes}", f"Нельзя купить часть коробки, округляем ВВЕРХ: {boxes}", f"Қораптың бөлігін сатып алуға болмайды, ЖОҒАРЫ дөңгелектейміз: {boxes}")],
                "wrong": [{"value": math.floor(area / cov), "id": "round_up"}, {"value": W * Ln / cov, "id": "ignored_cutout"}]}
    need = area * 1.1
    boxes = math.ceil(need / cov - 1e-9)
    return {**base, "title": tx(L, "Tiles with waste", "Плитка с запасом", "Қоса алынған плитка"),
            "question": tx(L, f"One box covers {fmt(cov, L)} m². The builder adds 10% extra for broken and cut tiles. How many boxes are needed?", f"Одна коробка покрывает {fmt(cov, L)} м². Строитель добавляет 10% на бой и подрезку. Сколько коробок нужно?",
                           f"Бір қорап {fmt(cov, L)} м² жабады. Құрылысшы сынған және кесілген плиткаларға 10% қосады. Неше қорап қажет?"),
            "answer": num(boxes, 0.01, u("boxes", L)),
            "steps": st + [f"{area} × 1.1 = {f(need)} m²", f"{f(need)} ÷ {fmt(cov, L)} = {f(need / cov)} → {boxes}"],
            "wrong": [{"value": math.ceil(area / cov), "id": "forgot_step"}, {"value": math.floor(need / cov), "id": "round_up"}]}


@reg("tank", "space", (1, 2, 3),
     hint=("Volume of a box = length × width × height (in cm³). 1 litre = 1000 cm³.",
           "Объём параллелепипеда = длина × ширина × высота (в см³). 1 литр = 1000 см³.",
           "Параллелепипед көлемі = ұзындық × ен × биіктік (см³). 1 литр = 1000 см³."),
     topic=("volume of cuboid cylinder litre", "объём параллелепипеда цилиндра литр", "параллелепипед цилиндр көлемі литр"))
def tank(level, L, R):
    f = lambda x, d=2: fmt(x, L, d)
    if level <= 2:
        a, b, h = R.randint(4, 12) * 10, R.randint(3, 6) * 10, R.randint(3, 6) * 10
        V = a * b * h / 1000
        ctx = tx(L, f"An aquarium is shaped like a box: {a} cm long, {b} cm wide and {h} cm high.", f"Аквариум имеет форму параллелепипеда: длина {a} см, ширина {b} см, высота {h} см.",
                 f"Аквариум параллелепипед пішінді: ұзындығы {a} см, ені {b} см, биіктігі {h} см.")
        vs = [f"{a} × {b} × {h} = {f(a * b * h, 0)} cm³", tx(L, f"1 litre = 1000 cm³, so {f(V)} litres", f"1 литр = 1000 см³, значит {f(V)} л", f"1 литр = 1000 см³, яғни {f(V)} л")]
        if level == 1:
            return {"title": tx(L, "Aquarium volume", "Объём аквариума", "Аквариум көлемі"), "context": ctx, "question": tx(L, "How many litres of water does it hold when full?", "Сколько литров воды в нём помещается, когда он полон?", "Толық болғанда онда неше литр су сыяды?"),
                    "answer": num(V, 0.01, u("L", L)), "steps": vs, "wrong": [{"value": a * b * h, "id": "forgot_convert"}]}
        r = R.choice([4, 5, 6, 8, 10, 12])
        return {"title": tx(L, "Filling the aquarium", "Наполнение аквариума", "Аквариумді толтыру"),
                "context": ctx + " " + tx(L, f"A hose fills it at {r} litres per minute.", f"Шланг наполняет его со скоростью {r} л в минуту.", f"Шланг оны минутына {r} л жылдамдықпен толтырады."),
                "question": tx(L, "How many minutes does it take to fill the empty aquarium? (Round to 1 decimal place.)", "Сколько минут нужно, чтобы наполнить пустой аквариум? (Округлите до 1 знака после запятой.)", "Бос аквариумді толтыруға неше минут керек? (1 ондық таңбаға дейін дөңгелектеңіз.)"),
                "answer": num(rd(V / r, 1), 0.11, u("min", L)), "steps": vs + [f"{f(V)} ÷ {r} = {f(V / r, 1)}"], "wrong": [{"value": a * b * h / r, "id": "forgot_convert"}]}
    r, h = R.randint(3, 8) * 10, R.randint(8, 15) * 10
    V = math.pi * r * r * h / 1000
    return {"title": tx(L, "Rainwater tank", "Бак для дождевой воды", "Жаңбыр суына арналған бак"),
            "context": tx(L, f"A cylindrical rainwater tank has an inner radius of {r} cm and a height of {h} cm.", f"Цилиндрический бак для дождевой воды имеет внутренний радиус {r} см и высоту {h} см.", f"Цилиндр пішінді жаңбыр суы багының ішкі радиусы {r} см, биіктігі {h} см."),
            "question": tx(L, "How many litres does it hold when full? (Round to the nearest litre.)", "Сколько литров он вмещает, когда полон? (Округлите до целого литра.)", "Толық болғанда ол неше литр сыйғызады? (Бүтін литрге дейін дөңгелектеңіз.)"),
            "answer": num(round(V), max(1.01, V * 0.003), u("L", L)),
            "steps": [f"V = π × r² × h = π × {r}² × {h}", f"≈ {f(math.pi * r * r * h, 0)} cm³", f"÷ 1000 ≈ {round(V)}"],
            "wrong": [{"value": math.pi * r * r * h, "id": "forgot_convert"}, {"value": math.pi * (2 * r) ** 2 * h / 1000, "id": "used_diameter"}]}


@reg("ladder", "space", (1, 2, 3),
     hint=("The wall, the ground and the ladder form a right triangle. Which side is the longest (hypotenuse)?",
           "Стена, земля и лестница образуют прямоугольный треугольник. Какая сторона самая длинная (гипотенуза)?",
           "Қабырға, жер және саты тікбұрышты үшбұрыш құрайды. Қай қабырға ең ұзын (гипотенуза)?"),
     topic=("Pythagorean theorem right triangle", "теорема Пифагора прямоугольный треугольник", "Пифагор теоремасы тік бұрышты үшбұрыш"))
def ladder(level, L, R):
    f = lambda x, d=2: fmt(x, L, d)
    if level == 1:
        opts = []
        for a, b, c in [(3, 4, 5), (5, 12, 13), (8, 15, 17), (6, 8, 10)]:
            for k in (0.25, 0.5, 1):
                if 2.5 <= c * k <= 8.5:
                    opts.append((a * k, b * k, c * k))
        base, height, ln = R.choice(opts)
        return {"title": tx(L, "How long is the ladder?", "Какой длины лестница?", "Сатының ұзындығы қанша?"),
                "context": tx(L, f"A ladder leans against a vertical wall. Its foot is {f(base)} m from the wall and its top touches the wall {f(height)} m above the ground.",
                              f"Лестница приставлена к вертикальной стене. Её основание находится в {f(base)} м от стены, а верх касается стены на высоте {f(height)} м.",
                              f"Саты тік қабырғаға сүйеулі. Оның табаны қабырғадан {f(base)} м қашықтықта, ал ұшы қабырғаға жерден {f(height)} м биіктікте тиіп тұр."),
                "question": tx(L, "How long is the ladder in metres?", "Какова длина лестницы в метрах?", "Сатының ұзындығы неше метр?"),
                "answer": num(ln, 0.01, u("m", L)),
                "steps": [tx(L, "The ladder is the hypotenuse of a right triangle.", "Лестница — гипотенуза прямоугольного треугольника.", "Саты — тікбұрышты үшбұрыштың гипотенузасы."),
                          f"L² = {f(base)}² + {f(height)}² = {f(base * base, 4)} + {f(height * height, 4)} = {f(ln * ln, 4)}", f"L = √{f(ln * ln, 4)} = {f(ln)}"],
                "wrong": [{"value": base + height, "id": "added_legs"}]}
    Ln = R.randint(30, 80) / 10
    b = R.randint(5, int(Ln * 4)) / 10
    h = math.sqrt(Ln * Ln - b * b)
    if level == 2:
        return {"title": tx(L, "How high does it reach?", "На какую высоту она достаёт?", "Қандай биіктікке жетеді?"),
                "context": tx(L, f"A {f(Ln, 1)} m ladder leans against a wall. Its foot is {f(b, 1)} m from the wall.", f"Лестница длиной {f(Ln, 1)} м приставлена к стене. Её основание находится в {f(b, 1)} м от стены.", f"Ұзындығы {f(Ln, 1)} м саты қабырғаға сүйеулі. Оның табаны қабырғадан {f(b, 1)} м қашықтықта."),
                "question": tx(L, "How high up the wall does the ladder reach? (Round to 2 decimal places.)", "На какую высоту по стене достаёт лестница? (Округлите до 2 знаков после запятой.)", "Саты қабырғаның қандай биіктігіне жетеді? (2 ондық таңбаға дейін дөңгелектеңіз.)"),
                "answer": num(rd(h), 0.011, u("m", L)),
                "steps": [f"h² = {f(Ln, 1)}² − {f(b, 1)}² = {f(Ln * Ln)} − {f(b * b)} = {f(h * h)}", f"h = √{f(h * h)} ≈ {f(h)}"],
                "wrong": [{"value": math.sqrt(Ln * Ln + b * b), "id": "added_squares"}]}
    s = R.choice([0.3, 0.4, 0.5])
    b2 = math.sqrt(Ln * Ln - (h - s) ** 2)
    mv = b2 - b
    return {"title": tx(L, "The sliding ladder", "Скользящая лестница", "Сырғыған саты"),
            "context": tx(L, f"A {f(Ln, 1)} m ladder leans against a wall with its foot {f(b, 1)} m from the wall. The top slips {f(s, 1)} m down the wall.",
                          f"Лестница длиной {f(Ln, 1)} м приставлена к стене, основание в {f(b, 1)} м от стены. Верх сползает вниз по стене на {f(s, 1)} м.",
                          f"Ұзындығы {f(Ln, 1)} м саты қабырғаға сүйеулі, табаны қабырғадан {f(b, 1)} м қашықтықта. Ұшы қабырға бойымен {f(s, 1)} м төмен сырғиды."),
            "question": tx(L, "How far does the foot of the ladder move away from the wall? (Round to 2 decimal places.)", "На сколько отодвигается от стены основание лестницы? (Округлите до 2 знаков после запятой.)", "Сатының табаны қабырғадан қаншаға алыстайды? (2 ондық таңбаға дейін дөңгелектеңіз.)"),
            "answer": num(rd(mv), 0.021, u("m", L)),
            "steps": [f"√({f(Ln, 1)}² − {f(b, 1)}²) ≈ {f(h, 3)}", f"{f(h, 3)} − {f(s, 1)} = {f(h - s, 3)}", f"√({f(Ln, 1)}² − {f(h - s, 3)}²) ≈ {f(b2, 3)}", f"{f(b2, 3)} − {f(b, 1)} ≈ {f(mv)}"],
            "wrong": [{"value": s, "id": "same_distance", "tol": 0.011}, {"value": b2, "id": "other_quantity"}]}


@reg("shadow", "space", (1, 2, 3),
     hint=("At the same time of day, height ÷ shadow is the same for every object. Set up that ratio.",
           "В одно и то же время суток отношение высоты к тени одинаково для всех предметов. Составьте это отношение.",
           "Тәуліктің бір уақытында биіктік ÷ көлеңке қатынасы барлық заттар үшін бірдей. Осы қатынасты құрыңыз."),
     topic=("similar triangles proportion shadow", "подобные треугольники пропорция тень", "ұқсас үшбұрыштар пропорция көлеңке"))
def shadow(level, L, R):
    f = lambda x, d=2: fmt(x, L, d)
    if level == 1:
        p, s = 2, 3
        k = R.randint(3, 9)
        S, H = s * k, p * k
    elif level == 2:
        p, s = 1.5, 2
        S = R.randint(5, 30)
        H = p * S / s
    else:
        p, H = R.choice([1.5, 1.6, 1.8]), R.choice([9, 12, 15])
        S = R.choice([10, 12, 15, 20])
        s = p * S / H
        return {"title": tx(L, "Shadows", "Тени", "Көлеңкелер"),
                "context": tx(L, f"A tree {H} m tall casts a shadow {S} m long. At the same time, a person {f(p)} m tall stands nearby.", f"Дерево высотой {H} м отбрасывает тень длиной {S} м. В то же время рядом стоит человек ростом {f(p)} м.",
                              f"Биіктігі {H} м ағаш {S} м көлеңке түсіреді. Дәл сол уақытта жанында бойы {f(p)} м адам тұр."),
                "question": tx(L, "How long is the person's shadow? (Round to 2 decimal places.)", "Какой длины тень человека? (Округлите до 2 знаков после запятой.)", "Адамның көлеңкесі қанша? (2 ондық таңбаға дейін дөңгелектеңіз.)"),
                "answer": num(rd(s), 0.011, u("m", L)),
                "steps": [f"{f(p)} ÷ s = {H} ÷ {S}", f"s = {f(p)} × {S} ÷ {H} = {f(s)}"], "wrong": [{"value": H * S / p, "id": "inverted_ratio"}]}
    return {"title": tx(L, "Shadows", "Тени", "Көлеңкелер"),
            "context": tx(L, f"A pole {f(p)} m tall casts a shadow {f(s)} m long. At the same time, a tree casts a shadow {S} m long.", f"Шест высотой {f(p)} м отбрасывает тень длиной {f(s)} м. В то же время дерево отбрасывает тень длиной {S} м.",
                          f"Биіктігі {f(p)} м діңгек {f(s)} м ұзындықты көлеңке түсіреді. Дәл сол уақытта ағаш {S} м көлеңке түсіреді."),
            "question": tx(L, "How tall is the tree? (Round to 2 decimal places.)", "Какова высота дерева? (Округлите до 2 знаков после запятой.)", "Ағаштың биіктігі қанша? (2 ондық таңбаға дейін дөңгелектеңіз.)"),
            "answer": num(rd(H), 0.011, u("m", L)),
            "steps": [f"{f(p)} ÷ {f(s)} = H ÷ {S}", f"H = {f(p)} × {S} ÷ {f(s)} = {f(H)}"], "wrong": [{"value": s * S / p, "id": "inverted_ratio"}]}

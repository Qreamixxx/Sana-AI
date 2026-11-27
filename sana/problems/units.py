"""Units: one context with three questions, like real PISA items."""
from .core import *
from .space import floor_params, floor_base, area_steps


@reg("floor_unit", "space", (2, 3),
     hint=("Start with the area of the floor: a big rectangle minus the missing corner.",
           "Начните с площади пола: большой прямоугольник минус недостающий угол.",
           "Еденнің ауданынан бастаңыз: үлкен тікбұрыш минус жетіспейтін бұрыш."),
     topic=("area of composite figure cost", "площадь составной фигуры стоимость", "күрделі фигураның ауданы құны"))
def floor_unit(level, L, R):
    W, Ln, w, l = floor_params(R)
    area = W * Ln - w * l
    cov = R.choice([1.5, 2, 2.5])
    price = R.choice([4500, 5200, 6000, 7500])
    extra = 1.1 if level == 3 else 1.0
    need = area * extra
    boxes = math.ceil(need / cov - 1e-9)
    f = lambda x, d=3: fmt(x, L, d)
    base = floor_base(W, Ln, w, l, L)
    base["context"] += " " + tx(L, f"The floor will be covered with tiles. One box covers {fmt(cov, L)} m² and costs {cnt(price, 'tenge', L, 0)}." + (" The builder adds 10% extra for broken and cut tiles." if level == 3 else ""),
                                f"Пол покроют плиткой. Одна коробка покрывает {fmt(cov, L)} м² и стоит {cnt(price, 'tenge', L, 0)}." + (" Строитель добавляет 10% на бой и подрезку." if level == 3 else ""),
                                f"Еден плиткамен жабылады. Бір қорап {fmt(cov, L)} м² жабады және {cnt(price, 'tenge', L, 0)} тұрады." + (" Құрылысшы сынған және кесілген плиткаларға 10% қосады." if level == 3 else ""))
    st = area_steps(W, Ln, w, l, L)
    return {**base, "title": tx(L, "Tiling a room", "Укладка плитки", "Плитка төсеу"), "items": [
        {"question": tx(L, "What is the area of the floor in m²?", "Чему равна площадь пола в м²?", "Еденнің ауданы неше м²?"), "answer": num(area, 0.01, u("m2", L)), "steps": st, "wrong": [{"value": W * Ln, "id": "ignored_cutout"}]},
        {"question": tx(L, "How many boxes of tiles must be bought?", "Сколько коробок плитки нужно купить?", "Неше қорап плитка сатып алу керек?"), "answer": num(boxes, 0.01, u("boxes", L)),
         "steps": st + [f"{f(need)} ÷ {fmt(cov, L)} = {f(need / cov)} → {boxes}"], "wrong": [{"value": math.floor(need / cov), "id": "round_up"}, {"value": math.ceil(area / cov), "id": "forgot_step"}]},
        {"question": tx(L, "What is the total cost of the tiles, in tenge?", "Какова общая стоимость плитки, в тенге?", "Плитканың жалпы құны неше теңге?"), "answer": num(boxes * price, 0.01, u("tenge", L)),
         "steps": st + [f"{boxes} × {fmt(price, L, 0)} = {fmt(boxes * price, L, 0)}"], "wrong": [{"value": need / cov * price, "id": "round_up", "tol": 0.011}, {"value": area * price, "id": "other_quantity"}]},
    ]}


@reg("trip_unit", "change", (2, 3),
     hint=("Time = distance ÷ speed; litres = distance ÷ 100 × consumption; cost = litres × price.",
           "Время = путь ÷ скорость; литры = путь ÷ 100 × расход; стоимость = литры × цена.",
           "Уақыт = жол ÷ жылдамдық; литр = жол ÷ 100 × шығын; құн = литр × баға."),
     topic=("speed time distance consumption cost", "скорость время расстояние расход стоимость", "жылдамдық уақыт қашықтық шығын құн"))
def trip_unit(level, L, R):
    v = R.choice([60, 80, 90, 100])
    hrs = R.choice([2, 2.5, 3, 4, 5])
    D = int(v * hrs)
    c, p = R.choice([6, 7, 8, 9]), R.choice([250, 280, 300])
    k = R.choice([2, 3, 4])
    f = lambda x, d=2: fmt(x, L, d)
    litres = c * D / 100
    ctx = tx(L, f"A family drives {D} km to a lake at a steady {v} km/h. Their car uses {c} litres of petrol per 100 km, and petrol costs {p} tenge per litre.",
             f"Семья едет {D} км к озеру с постоянной скоростью {v} км/ч. Автомобиль расходует {c} л бензина на 100 км, а бензин стоит {p} тенге за литр.",
             f"Отбасы көлге дейін {D} км қашықтықты тұрақты {v} км/сағ жылдамдықпен жүреді. Автомобиль 100 км-ге {c} л бензин жұмсайды, бензин литрі {p} теңге.")
    items = [
        {"question": tx(L, "How many minutes does the drive take?", "Сколько минут длится поездка?", "Сапар неше минутқа созылады?"), "answer": num(int(hrs * 60), 0.01, u("min", L)),
         "steps": [f"{D} ÷ {v} = {f(hrs)} h", f"{f(hrs)} × 60 = {int(hrs * 60)}"], "wrong": [{"value": hrs, "id": "forgot_convert"}]},
        {"question": tx(L, "How many litres of petrol are used for the drive?", "Сколько литров бензина расходуется на поездку?", "Сапарға неше литр бензин жұмсалады?"), "answer": num(rd(litres), 0.011, u("L", L)),
         "steps": [f"{D} ÷ 100 × {c} = {f(litres)}"], "wrong": [{"value": c * D, "id": "per_100"}]},
    ]
    if level == 2:
        items.append({"question": tx(L, "How much does the petrol for the drive cost, in tenge?", "Сколько стоит бензин на поездку, в тенге?", "Сапарға кететін бензин неше теңге тұрады?"), "answer": num(rd(litres * p, 0), 1.01, u("tenge", L)),
                      "steps": [f"{f(litres)} × {p} = {f(litres * p)}"], "wrong": [{"value": litres, "id": "other_quantity"}]})
    else:
        items.append({"question": tx(L, f"The family drives there and back, and {k} people share the petrol cost equally. How much does each person pay, in tenge? (Round to the nearest tenge.)",
                                     f"Семья едет туда и обратно, и {k} человека делят стоимость бензина поровну. Сколько платит каждый, в тенге? (Округлите до целого тенге.)",
                                     f"Отбасы барып-қайтады, бензин құнын {k} адам тең бөліседі. Әрқайсысы неше теңге төлейді? (Бүтін теңгеге дейін дөңгелектеңіз.)"),
                      "answer": num(rd(2 * litres * p / k, 0), 1.01, u("tenge", L)), "steps": [f"2 × {f(litres)} × {p} = {f(2 * litres * p)}", f"÷ {k} = {f(2 * litres * p / k, 0)}"],
                      "wrong": [{"value": litres * p / k, "id": "forgot_step", "tol": 1.01}]})
    return {"title": tx(L, "A family trip", "Поездка семьи", "Отбасы сапары"), "context": ctx, "items": items}

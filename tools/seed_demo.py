"""Fill a SEPARATE data folder with a demo class (12 weeks of practice and exams) for screenshots and demos.

    python tools/seed_demo.py            # creates ./data-demo
    python -m sana --port 8001 --data data-demo

Teacher: class code and PIN are printed at the end. Student: sign in as Aida (class code, no PIN).
Never touches the real ./data folder. Random but repeatable (fixed seed).
"""
import os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sana.db import DB, CATS
from sana.problems import core

DAY, PIN = 86400, "4821"
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data-demo")
if os.path.exists(os.path.join(out, "sana.db")):
    sys.exit(f"{out} already has a database. Delete that folder first, or pass another folder name.")
db = DB(os.path.join(out, "sana.db"))
R = random.Random(7)
now = time.time()
cls = db.create_class("Demo 8A", PIN)
tpls = {}
for t, (cat, *_rest) in core.REG.items() if hasattr(core, "REG") else []:
    tpls.setdefault(cat, []).append(t)
if not tpls:                                       # fall back to a fixed list if the registry has another name
    tpls = {"quantity": ["percent", "unit_price"], "change": ["speed", "fuel"], "space": ["floor", "tank"], "data": ["mean_median", "probability"]}

# name, starting skill (0..1), improvement per week
kids = [("Aida", .45, .035), ("Dias", .35, .02), ("Aruzhan", .6, .015), ("Timur", .3, .04), ("Madina", .5, .025), ("Yerlan", .4, .005)]
for name, base, gain in kids:
    sid = db.create_student(name, None, cls["id"], "en")
    for w in range(12, -1, -1):                                      # 12 weeks ago ... this week
        p = min(.95, base + gain * (12 - w))
        for _ in range(R.randint(0, 6) if w else 5):                 # practice
            cat = R.choice(CATS)
            ok = int(R.random() < p)
            ts = now - w * 7 * DAY - R.randint(0, 6 * DAY)
            db.x("INSERT INTO attempts(student_id,ts,tpl,level,seed,k,lang,category,correct,raw,hints,ms,wrong_id,mode,exam_id) "
                 "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                 (sid, ts, R.choice(tpls[cat]), R.randint(1, 3), R.randint(1, 10**6), 0, "en", cat, ok, "", 0, R.randint(20000, 90000),
                  None if ok else R.choice([None, "ignored_cutout", "round_up"]), "practice"))
        if w % 3 == 1 or w == 0:                                     # a mock exam every ~3 weeks
            score = max(.1, min(.97, p + R.uniform(-.08, .08)))
            eid = db.exam_new(sid, [], 30)
            db.x("UPDATE exams SET started=?, finished=?, theta=?, score=? WHERE id=?",
                 (now - w * 7 * DAY - 3600, now - w * 7 * DAY - R.randint(0, 5 * DAY), (score - .5) * 4, round(score, 3), eid))
    for c in CATS:
        db.set_skill(sid, c, round((min(.95, base + gain * 12) - .5) * 4 + R.uniform(-.4, .4), 2), 20)
print(f"Demo data written to {out}\nClass code: {cls['code']}   Teacher PIN: {PIN}   Student to try: Aida\nStart:  python -m sana --port 8001 --data \"{out}\"")

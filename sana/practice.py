"""Practice + exam orchestration. The server owns seeds and answers; the browser only gets public views."""
import json, random, time

from . import problems as P, security as sec, skill as SK

EXAM_MINUTES = 30
EXAM_PER_CAT = 3


def _kd(iss):
    return json.loads(iss["k_done"] or "{}")


def _gen(db, iss, k=0):
    if P.is_custom(iss["tpl"]):
        row = db.custom_get(P.custom_id(iss["tpl"]))
        if not row:
            raise KeyError("this problem was removed by the teacher")
        return P.custom_problem(row, iss["lang"])
    return P.generate(iss["tpl"], iss["level"], iss["lang"], iss["seed"], k)


def _view(db, iss, k=0):
    p = _gen(db, iss, k)
    return p, P.public(p)


def new_problem(db, sid, lang, tpl=None, level=None, category=None, class_id=None):
    review = False
    seed = random.randrange(1, 2 ** 31)
    due = None if (tpl or category) else db.due_review(sid)
    if tpl and P.is_custom(tpl):         # teacher-written: must belong to the student's class
        row = db.custom_get(P.custom_id(tpl))
        if not row or row["class_id"] != class_id:
            raise ValueError("unknown problem")
        level = 2
    elif tpl:
        if tpl not in P.TEMPLATES:
            raise ValueError("unknown template")
        level = P.nearest_level(tpl, level or 2)
    elif due:
        tpl, level, seed, review = due["tpl"], due["level"], due["seed"], True
    else:
        sk = db.skill(sid)
        if category in P.CATEGORIES:
            sk = {category: sk[category]}
        tpl, level = SK.pick_next(sk, db.recent_templates(sid), P.TEMPLATES)
    tok = sec.new_token()
    db.issue(tok, sid, tpl, level, seed, lang)
    p, pub = _view(db, {"tpl": tpl, "level": level, "seed": seed, "lang": lang})
    return {"token": tok, "problem": pub, "review": review, "k": 0, "n_items": p["n_items"]}


def get_item(db, sid, tok, k):
    iss = db.issued(tok, sid)
    if not iss:
        raise KeyError("unknown problem")
    p, pub = _view(db, iss, int(k))
    return {"problem": pub, "k": int(k), "n_items": p["n_items"]}


def _resolve(db, sid, iss, k, first_ok, hints):
    """Update skill + spaced-review once per item, when it's resolved."""
    if P.is_custom(iss["tpl"]):          # teacher-written problems have no calibrated difficulty: log only
        return
    cat = P.TEMPLATES[iss["tpl"]]["category"]
    th, n = db.skill(sid).get(cat, (0.0, 0))
    b = SK.difficulty(iss["level"])
    db.set_skill(sid, cat, SK.update_theta(th, n, b, first_ok, hints), n + 1)
    rv = db.review_get(sid, iss["tpl"], iss["level"], iss["seed"])
    if first_ok:
        if rv:
            step, due = SK.next_review(rv["step"], True)
            (db.review_del(sid, iss["tpl"], iss["level"], iss["seed"]) if step is None
             else db.review_set(sid, iss["tpl"], iss["level"], iss["seed"], step, due))
    else:
        step, due = SK.next_review(0, False)
        db.review_set(sid, iss["tpl"], iss["level"], iss["seed"], step, due)


def submit(db, sid, tok, raw, k=0, ms=0):
    iss = db.issued(tok, sid)
    if not iss:
        raise KeyError("unknown problem")
    k = int(k)
    if iss["mode"] == "exam":
        return exam_answer(db, sid, iss, k, raw, ms)
    p = _gen(db, iss, k)
    kd = _kd(iss)
    st = kd.setdefault(str(k), {"tries": 0, "done": False, "first": False})
    if st["done"]:
        return {"valid": True, "correct": False, "done": True, "steps": p["steps"], "answer": P.answer_text(p), "already": True}
    res = P.check(p, raw)
    if not res["valid"]:
        return {"valid": False}
    st["tries"] += 1
    hints = iss["hints"]
    is_choice = p["answer"].get("type") == "choice"
    out = {"valid": True, "correct": res["correct"], "tries": st["tries"]}
    wrong_id = res.get("wrong_id")
    db.log_attempt(sid, iss, k, res["correct"], raw, ms, wrong_id, hints)
    if res["correct"]:
        st.update(done=True, first=st["tries"] == 1)
        _resolve(db, sid, iss, k, st["first"], hints)
    elif is_choice:                      # multiple choice: one try, then reveal
        st.update(done=True, first=False)
        _resolve(db, sid, iss, k, False, hints)
    if wrong_id:
        out["misconception"] = P.misconception_text(wrong_id, iss["lang"])
    if st["done"]:
        out.update(done=True, steps=p["steps"], answer=P.answer_text(p))
    db.issued_update(tok, k_done=json.dumps(kd), tries=iss["tries"] + 1,
                     solved=int(all(v["done"] for v in kd.values()) and len(kd) >= p["n_items"]))
    db.touch(sid)
    return out


def give_up(db, sid, tok, k=0):
    iss = db.issued(tok, sid)
    if not iss or iss["mode"] == "exam":
        raise KeyError("unknown problem")
    k = int(k)
    p = _gen(db, iss, k)
    kd = _kd(iss)
    st = kd.setdefault(str(k), {"tries": 0, "done": False, "first": False})
    if not st["done"]:
        st.update(done=True, first=False)
        db.log_attempt(sid, iss, k, False, "<gave up>", 0, None, iss["hints"])
        _resolve(db, sid, iss, k, False, iss["hints"])
        db.issued_update(tok, k_done=json.dumps(kd))
    return {"done": True, "steps": p["steps"], "answer": P.answer_text(p)}


def problem_context(db, sid, tok, k=0):
    """Server-side view used by the tutor: includes answer, never sent to the browser."""
    iss = db.issued(tok, sid)
    if not iss:
        raise KeyError("unknown problem")
    p = _gen(db, iss, int(k))
    st = _kd(iss).get(str(int(k)), {})
    return p, iss, st


# ---------------------------------------------------------------- exam
def exam_start(db, sid, lang):
    open_id = db.open_exam(sid)
    if open_id:
        ex = db.exam(open_id, sid)
        if ex["ends"] > time.time():
            return exam_view(db, sid, ex)
        exam_finish(db, sid, open_id)
    rng = random.Random()
    items = []
    for cat in P.CATEGORIES:
        pool = [t for t, v in P.TEMPLATES.items() if v["category"] == cat]
        picks = rng.sample(pool, EXAM_PER_CAT)
        for i, tpl in enumerate(picks):
            lv = P.nearest_level(tpl, 1 + (i % 3))
            tok = sec.new_token()
            seed = rng.randrange(1, 2 ** 31)
            eid_placeholder = None
            items.append({"token": tok, "tpl": tpl, "level": lv, "seed": seed})
    rng.shuffle(items)
    eid = db.exam_new(sid, [], EXAM_MINUTES)
    flat = []
    for it in items:
        db.issue(it["token"], sid, it["tpl"], it["level"], it["seed"], lang, mode="exam", exam_id=eid)
        n = P.generate(it["tpl"], it["level"], lang, it["seed"])["n_items"]
        for k in range(n):
            flat.append({"token": it["token"], "k": k, "tpl": it["tpl"], "level": it["level"], "ans": None})
    with db.lock:
        db.c.execute("UPDATE exams SET items=? WHERE id=?", (json.dumps(flat), eid))
    return exam_view(db, sid, db.exam(eid, sid))


def exam_view(db, sid, ex):
    items = []
    for i, it in enumerate(ex["items"]):
        iss = db.issued(it["token"], sid)
        p = _gen(db, iss, it["k"])
        items.append({"i": i, "token": it["token"], "k": it["k"], "answered": it["ans"] is not None,
                      "problem": P.public(p)})
    return {"exam_id": ex["id"], "ends": ex["ends"], "now": time.time(), "items": items}


def exam_answer(db, sid, iss, k, raw, ms):
    ex = db.exam(iss["exam_id"], sid)
    if not ex or ex["finished"] or ex["ends"] < time.time():
        return {"valid": True, "closed": True}
    for it in ex["items"]:
        if it["token"] == iss["token"] and it["k"] == k:
            p = _gen(db, iss, k)
            res = P.check(p, raw)
            if not res["valid"]:
                return {"valid": False}
            if it["ans"] is None:
                it["ans"] = {"raw": raw[:100], "ok": bool(res["correct"])}
                db.log_attempt(sid, iss, k, res["correct"], raw, ms, None, 0)
                with db.lock:
                    db.c.execute("UPDATE exams SET items=? WHERE id=?", (json.dumps(ex["items"]), ex["id"]))
            return {"valid": True, "saved": True}
    raise KeyError("not an exam item")


def exam_finish(db, sid, eid):
    ex = db.exam(eid, sid)
    if not ex:
        raise KeyError("no exam")
    if ex["finished"]:
        return exam_result(db, sid, ex)
    res = [(SK.difficulty(it["level"]), bool(it["ans"] and it["ans"]["ok"])) for it in ex["items"]]
    theta = SK.estimate_theta(res)
    score = sum(1 for _, ok in res if ok) / max(1, len(res))
    db.exam_finish(eid, theta, score)
    return exam_result(db, sid, db.exam(eid, sid))


def exam_result(db, sid, ex):
    rows = []
    for it in ex["items"]:
        iss = db.issued(it["token"], sid)
        p = _gen(db, iss, it["k"])
        rows.append({"tpl": it["tpl"], "category": p["category"], "level": it["level"], "ok": bool(it["ans"] and it["ans"]["ok"]),
                     "answered": it["ans"] is not None, "answer": P.answer_text(p), "given": (it["ans"] or {}).get("raw"),
                     "question": p["question"]})
    return {"exam_id": ex["id"], "theta": ex["theta"], "band": SK.band(ex["theta"]), "score": ex["score"], "items": rows}

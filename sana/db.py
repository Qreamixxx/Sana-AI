"""SQLite storage: classes, students, sessions, attempts, skill, review, exams, ratings, lockouts."""
import json, os, sqlite3, threading, time

from . import security as sec

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS classes(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, code TEXT UNIQUE NOT NULL, pin_hash TEXT NOT NULL, own_only INTEGER DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS students(
  id INTEGER PRIMARY KEY, class_id INTEGER, name TEXT NOT NULL, pin_hash TEXT, lang TEXT DEFAULT 'en',
  created REAL, last_seen REAL, UNIQUE(class_id, name));
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY, role TEXT NOT NULL, uid INTEGER, class_id INTEGER, created REAL, expires REAL);
CREATE TABLE IF NOT EXISTS attempts(
  id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL, ts REAL, tpl TEXT, level INTEGER, seed INTEGER, k INTEGER,
  lang TEXT, category TEXT, correct INTEGER, raw TEXT, hints INTEGER, ms INTEGER, wrong_id TEXT, mode TEXT, exam_id INTEGER);
CREATE INDEX IF NOT EXISTS ix_att_student ON attempts(student_id, ts);
CREATE TABLE IF NOT EXISTS issued(
  token TEXT PRIMARY KEY, student_id INTEGER, tpl TEXT, level INTEGER, seed INTEGER, lang TEXT,
  mode TEXT, exam_id INTEGER, created REAL, tries INTEGER DEFAULT 0, hints INTEGER DEFAULT 0,
  solved INTEGER DEFAULT 0, k_done TEXT DEFAULT '{}');
CREATE TABLE IF NOT EXISTS skill(student_id INTEGER, category TEXT, theta REAL, n INTEGER, PRIMARY KEY(student_id, category));
CREATE TABLE IF NOT EXISTS review(student_id INTEGER, tpl TEXT, level INTEGER, seed INTEGER, step INTEGER, due REAL,
  PRIMARY KEY(student_id, tpl, level, seed));
CREATE TABLE IF NOT EXISTS exams(
  id INTEGER PRIMARY KEY, student_id INTEGER, started REAL, ends REAL, items TEXT, finished REAL, theta REAL, score REAL);
CREATE TABLE IF NOT EXISTS ratings(id INTEGER PRIMARY KEY, student_id INTEGER, ts REAL, rating INTEGER, tpl TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS custom_problems(
  id INTEGER PRIMARY KEY, class_id INTEGER NOT NULL, created REAL, category TEXT, title TEXT, context TEXT, question TEXT,
  answer REAL, unit TEXT, solution TEXT, hint TEXT);
CREATE TABLE IF NOT EXISTS assignments(
  id INTEGER PRIMARY KEY, class_id INTEGER NOT NULL, created REAL, title TEXT, tpl TEXT, level INTEGER, count INTEGER, due REAL);
CREATE TABLE IF NOT EXISTS lockouts(key TEXT PRIMARY KEY, strikes INTEGER, fails INTEGER, until REAL);
"""

CATS = ("quantity", "change", "space", "data")


class DB:
    def __init__(self, path):
        self.path = path
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.lock = threading.RLock()
        self.c = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.c.row_factory = sqlite3.Row
        self.c.execute("PRAGMA journal_mode=WAL")
        self.c.executescript(SCHEMA)

    # ---------- helpers
    def q(self, sql, args=()):
        with self.lock:
            return [dict(r) for r in self.c.execute(sql, args).fetchall()]

    def one(self, sql, args=()):
        r = self.q(sql, args)
        return r[0] if r else None

    def x(self, sql, args=()):
        with self.lock:
            cur = self.c.execute(sql, args)
            return cur.lastrowid

    def backup(self, dest):
        with self.lock:
            out = sqlite3.connect(dest)
            self.c.backup(out)
            out.close()

    # ---------- meta / admin
    def meta(self, k, default=None):
        r = self.one("SELECT v FROM meta WHERE k=?", (k,))
        return r["v"] if r else default

    def set_meta(self, k, v):
        self.x("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))

    def admin_set(self, password):
        self.set_meta("admin", sec.hash_secret(password))

    def admin_exists(self):
        return self.meta("admin") is not None

    def admin_check(self, password):
        return sec.verify_secret(password, self.meta("admin"))

    # ---------- lockout
    def locked_for(self, key):
        r = self.one("SELECT until FROM lockouts WHERE key=?", (key,))
        return max(0, int(r["until"] - time.time())) if r and r["until"] > time.time() else 0

    def fail(self, key):
        r = self.one("SELECT * FROM lockouts WHERE key=?", (key,)) or {"strikes": 0, "fails": 0, "until": 0}
        fails = r["fails"] + 1
        strikes, until = r["strikes"], r["until"]
        if fails >= sec.LOCK_AFTER:
            strikes += 1
            until = time.time() + sec.lock_duration(strikes)
            fails = 0
        self.x("INSERT INTO lockouts(key,strikes,fails,until) VALUES(?,?,?,?) ON CONFLICT(key) DO UPDATE SET "
               "strikes=excluded.strikes, fails=excluded.fails, until=excluded.until", (key, strikes, fails, until))

    def succeed(self, key):
        self.x("DELETE FROM lockouts WHERE key=?", (key,))

    # ---------- sessions
    def new_session(self, role, uid=None, class_id=None, ttl=14 * 86400):
        tok = sec.new_token()
        now = time.time()
        self.x("INSERT INTO sessions VALUES(?,?,?,?,?,?)", (sec.token_hash(tok), role, uid, class_id, now, now + ttl))
        return tok

    def session(self, tok):
        if not tok:
            return None
        r = self.one("SELECT * FROM sessions WHERE token=?", (sec.token_hash(tok),))
        if not r or r["expires"] < time.time():
            return None
        return r

    def end_session(self, tok):
        self.x("DELETE FROM sessions WHERE token=?", (sec.token_hash(tok),))

    def purge(self):
        now = time.time()
        self.x("DELETE FROM sessions WHERE expires<?", (now,))
        self.x("DELETE FROM issued WHERE created<?", (now - 86400,))

    # ---------- classes
    def create_class(self, name, pin):
        for _ in range(20):
            code = sec.new_code()
            if not self.one("SELECT 1 FROM classes WHERE code=?", (code,)):
                break
        cid = self.x("INSERT INTO classes(name,code,pin_hash,created) VALUES(?,?,?,?)",
                     (name[:60], code, sec.hash_secret(pin), time.time()))
        return {"id": cid, "code": code, "name": name[:60]}

    def class_by_code(self, code):
        return self.one("SELECT * FROM classes WHERE code=?", ((code or "").strip().upper(),))

    def class_check_pin(self, cls, pin):
        return sec.verify_secret(pin, cls["pin_hash"])

    def class_set_mode(self, cid, own_only):
        self.x("UPDATE classes SET own_only=? WHERE id=?", (int(bool(own_only)), cid))

    def class_by_id(self, cid):
        return self.one("SELECT * FROM classes WHERE id=?", (cid,))

    def class_set_pin(self, cid, pin):
        self.x("UPDATE classes SET pin_hash=? WHERE id=?", (sec.hash_secret(pin), cid))

    def classes(self):
        return self.q("SELECT c.id,c.name,c.code,c.own_only,c.created,(SELECT COUNT(*) FROM students s WHERE s.class_id=c.id) AS students FROM classes c ORDER BY c.id")

    def delete_class(self, cid):
        for s in self.q("SELECT id FROM students WHERE class_id=?", (cid,)):
            self.delete_student(s["id"])
        for t in ("custom_problems", "assignments"):
            self.x(f"DELETE FROM {t} WHERE class_id=?", (cid,))
        self.x("DELETE FROM classes WHERE id=?", (cid,))
        self.x("DELETE FROM sessions WHERE class_id=? AND role='teacher'", (cid,))

    # ---------- students
    def student_count(self):
        return self.one("SELECT COUNT(*) n FROM students")["n"]

    def create_student(self, name, pin=None, class_id=None, lang="en"):
        sid = self.x("INSERT INTO students(class_id,name,pin_hash,lang,created,last_seen) VALUES(?,?,?,?,?,?)",
                     (class_id, name[:40], sec.hash_secret(pin) if pin else None, lang, time.time(), time.time()))
        for c in CATS:
            self.x("INSERT OR IGNORE INTO skill VALUES(?,?,0,0)", (sid, c))
        return sid

    def student(self, sid):
        return self.one("SELECT * FROM students WHERE id=?", (sid,))

    def find_student(self, name, class_id=None):
        if class_id is None:
            return self.one("SELECT * FROM students WHERE class_id IS NULL AND name=? COLLATE NOCASE", (name,))
        return self.one("SELECT * FROM students WHERE class_id=? AND name=? COLLATE NOCASE", (class_id, name))

    def students(self, class_id=None):
        if class_id is None:
            return self.q("SELECT id,name,class_id,pin_hash IS NOT NULL AS has_pin,last_seen FROM students ORDER BY name")
        return self.q("SELECT id,name,class_id,pin_hash IS NOT NULL AS has_pin,last_seen FROM students WHERE class_id=? ORDER BY name", (class_id,))

    def set_student_pin(self, sid, pin):
        self.x("UPDATE students SET pin_hash=? WHERE id=?", (sec.hash_secret(pin) if pin else None, sid))

    def touch(self, sid):
        self.x("UPDATE students SET last_seen=? WHERE id=?", (time.time(), sid))

    def delete_student(self, sid):
        for t in ("attempts", "issued", "skill", "review", "exams", "ratings"):
            self.x(f"DELETE FROM {t} WHERE student_id=?", (sid,))
        self.x("DELETE FROM sessions WHERE role='student' AND uid=?", (sid,))
        self.x("DELETE FROM students WHERE id=?", (sid,))

    def export_student(self, sid):
        return {"student": {k: v for k, v in (self.student(sid) or {}).items() if k != "pin_hash"},
                "skill": self.q("SELECT category,theta,n FROM skill WHERE student_id=?", (sid,)),
                "attempts": self.q("SELECT * FROM attempts WHERE student_id=? ORDER BY ts", (sid,))}

    # ---------- issued problems (server remembers what it generated)
    def issue(self, token, sid, tpl, level, seed, lang, mode="practice", exam_id=None):
        self.x("INSERT INTO issued(token,student_id,tpl,level,seed,lang,mode,exam_id,created) VALUES(?,?,?,?,?,?,?,?,?)",
               (token, sid, tpl, level, seed, lang, mode, exam_id, time.time()))

    def issued(self, token, sid):
        return self.one("SELECT * FROM issued WHERE token=? AND student_id=?", (token, sid))

    def issued_update(self, token, **kw):
        sets = ",".join(f"{k}=?" for k in kw)
        self.x(f"UPDATE issued SET {sets} WHERE token=?", (*kw.values(), token))

    # ---------- attempts / skill / review
    def log_attempt(self, sid, iss, k, correct, raw, ms, wrong_id, hints):
        from . import problems as P
        cat = P.category_of(iss["tpl"], self)
        self.x("INSERT INTO attempts(student_id,ts,tpl,level,seed,k,lang,category,correct,raw,hints,ms,wrong_id,mode,exam_id) "
               "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (sid, time.time(), iss["tpl"], iss["level"], iss["seed"], k, iss["lang"], cat, int(correct), (raw or "")[:200],
                hints, ms, wrong_id, iss["mode"], iss["exam_id"]))

    def skill(self, sid):
        return {r["category"]: (r["theta"], r["n"]) for r in self.q("SELECT * FROM skill WHERE student_id=?", (sid,))}

    def set_skill(self, sid, cat, theta, n):
        self.x("INSERT INTO skill VALUES(?,?,?,?) ON CONFLICT(student_id,category) DO UPDATE SET theta=excluded.theta,n=excluded.n",
               (sid, cat, theta, n))

    def recent_templates(self, sid, n=6):
        return [r["tpl"] for r in self.q("SELECT tpl FROM attempts WHERE student_id=? ORDER BY ts DESC LIMIT ?", (sid, n))]

    def due_review(self, sid):
        return self.one("SELECT * FROM review WHERE student_id=? AND due<=? ORDER BY due LIMIT 1", (sid, time.time()))

    def review_count(self, sid):
        return self.one("SELECT COUNT(*) n FROM review WHERE student_id=?", (sid,))["n"]

    def review_set(self, sid, tpl, level, seed, step, due):
        self.x("INSERT INTO review VALUES(?,?,?,?,?,?) ON CONFLICT(student_id,tpl,level,seed) DO UPDATE SET step=excluded.step,due=excluded.due",
               (sid, tpl, level, seed, step, due))

    def review_get(self, sid, tpl, level, seed):
        return self.one("SELECT * FROM review WHERE student_id=? AND tpl=? AND level=? AND seed=?", (sid, tpl, level, seed))

    def review_del(self, sid, tpl, level, seed):
        self.x("DELETE FROM review WHERE student_id=? AND tpl=? AND level=? AND seed=?", (sid, tpl, level, seed))

    # ---------- stats
    def progress(self, sid):
        by_cat = self.q("SELECT category, COUNT(*) n, SUM(correct) ok FROM attempts WHERE student_id=? AND mode!='exam' GROUP BY category", (sid,))
        tpl = self.q("SELECT tpl, COUNT(*) n, SUM(correct) ok FROM attempts WHERE student_id=? AND mode!='exam' GROUP BY tpl", (sid,))
        mis = self.q("SELECT wrong_id, COUNT(*) n FROM attempts WHERE student_id=? AND wrong_id IS NOT NULL GROUP BY wrong_id ORDER BY n DESC LIMIT 5", (sid,))
        days = self.q("SELECT DISTINCT date(ts,'unixepoch','localtime') d FROM attempts WHERE student_id=? ORDER BY d DESC LIMIT 60", (sid,))
        week = self.q("SELECT date(ts,'unixepoch','localtime') d, COUNT(*) n, SUM(correct) ok FROM attempts WHERE student_id=? AND mode!='exam' "
                      "AND ts>=strftime('%s','now','-7 day') GROUP BY d", (sid,))
        today = self.one("SELECT COUNT(*) n, COALESCE(SUM(correct),0) ok FROM attempts WHERE student_id=? AND mode!='exam' "
                         "AND date(ts,'unixepoch','localtime')=date('now','localtime')", (sid,))
        return {"by_category": by_cat, "by_template": tpl, "misconceptions": mis, "days": [d["d"] for d in days],
                "week": week, "today": {"n": today["n"], "ok": today["ok"]}}

    WEEK = 7 * 86400

    def _buckets(self, rows, weeks, key):
        """Group (ts, value) rows into `weeks` weekly averages, oldest first (None = no data that week)."""
        now = time.time()
        b = [[] for _ in range(weeks)]
        for r in rows:
            i = weeks - 1 - int((now - r["ts"]) // self.WEEK)
            if 0 <= i < weeks:
                b[i].append(r["v"])
        return [{"start": now - (weeks - 1 - i) * self.WEEK, "n": len(x), key: round(sum(x) / len(x), 3) if x else None}
                for i, x in enumerate(b)]

    def exam_trend(self, sid=None, cid=None, weeks=13):
        """Average exam score per week for the last ~3 months: one student, or a whole class."""
        since = time.time() - weeks * self.WEEK
        if sid:
            rows = self.q("SELECT finished ts, score v FROM exams WHERE student_id=? AND finished>=?", (sid, since))
        else:
            rows = self.q("SELECT e.finished ts, e.score v FROM exams e JOIN students s ON s.id=e.student_id "
                          "WHERE s.class_id=? AND e.finished>=?", (cid, since))
        return self._buckets(rows, weeks, "avg")

    def practice_trend(self, cid, weeks=13):
        """Class practice accuracy per week (exam attempts excluded)."""
        since = time.time() - weeks * self.WEEK
        rows = self.q("SELECT a.ts ts, a.correct v FROM attempts a JOIN students s ON s.id=a.student_id "
                      "WHERE s.class_id=? AND a.mode!='exam' AND a.ts>=?", (cid, since))
        return self._buckets(rows, weeks, "acc")

    def class_overview(self, cid):
        rows = self.q("""SELECT s.id, s.name, s.last_seen,
              (SELECT COUNT(*) FROM attempts a WHERE a.student_id=s.id AND a.mode!='exam') AS n,
              (SELECT SUM(correct) FROM attempts a WHERE a.student_id=s.id AND a.mode!='exam') AS ok
              FROM students s WHERE s.class_id=? ORDER BY s.name""", (cid,))
        for r in rows:
            r["skill"] = self.skill(r["id"])
            r["misconceptions"] = self.q("SELECT wrong_id, COUNT(*) n FROM attempts WHERE student_id=? AND wrong_id IS NOT NULL GROUP BY wrong_id ORDER BY n DESC LIMIT 3", (r["id"],))
            r["exams"] = self.q("SELECT id,finished,theta,score FROM exams WHERE student_id=? AND finished IS NOT NULL ORDER BY finished DESC LIMIT 3", (r["id"],))
        return rows

    # ---------- teacher-written problems and assignments
    MAX_CUSTOM = 100

    def custom_get(self, cid):
        return self.one("SELECT * FROM custom_problems WHERE id=?", (cid,))

    def custom_list(self, class_id):
        return self.q("SELECT * FROM custom_problems WHERE class_id=? ORDER BY id DESC", (class_id,))

    def custom_save(self, class_id, f, cid=None):
        vals = (f["category"], f["title"], f["context"], f["question"], f["answer"], f["unit"], f["solution"], f["hint"])
        if cid:
            row = self.custom_get(cid)
            if not row or row["class_id"] != class_id:
                return None
            self.x("UPDATE custom_problems SET category=?,title=?,context=?,question=?,answer=?,unit=?,solution=?,hint=? WHERE id=?", (*vals, cid))
            return cid
        if len(self.custom_list(class_id)) >= self.MAX_CUSTOM:
            raise ValueError("Too many own problems in this class")
        return self.x("INSERT INTO custom_problems(class_id,created,category,title,context,question,answer,unit,solution,hint) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (class_id, time.time(), *vals))

    def custom_delete(self, class_id, cid):
        row = self.custom_get(cid)
        if not row or row["class_id"] != class_id:
            return False
        self.x("DELETE FROM assignments WHERE class_id=? AND tpl=?", (class_id, f"custom:{cid}"))
        self.x("DELETE FROM custom_problems WHERE id=?", (cid,))
        return True

    def assignment_add(self, class_id, title, tpl, level, count, due):
        return self.x("INSERT INTO assignments(class_id,created,title,tpl,level,count,due) VALUES(?,?,?,?,?,?,?)",
                      (class_id, time.time(), title, tpl, level, count, due))

    def assignment(self, aid):
        return self.one("SELECT * FROM assignments WHERE id=?", (aid,))

    def assignment_delete(self, class_id, aid):
        a = self.assignment(aid)
        if not a or a["class_id"] != class_id:
            return False
        self.x("DELETE FROM assignments WHERE id=?", (aid,))
        return True

    def solved_count(self, sid, a):
        return self.one("SELECT COUNT(*) n FROM issued WHERE student_id=? AND tpl=? AND created>=? AND solved=1 AND mode='practice'",
                        (sid, a["tpl"], a["created"]))["n"]

    def assignments_for_student(self, sid, class_id):
        out = []
        for a in self.q("SELECT * FROM assignments WHERE class_id=? ORDER BY COALESCE(due,9e15), id DESC", (class_id,)):
            a["done"] = min(a["count"], self.solved_count(sid, a))
            out.append(a)
        return out

    def assignments_overview(self, class_id):
        students = [s["id"] for s in self.q("SELECT id FROM students WHERE class_id=?", (class_id,))]
        out = []
        for a in self.q("SELECT * FROM assignments WHERE class_id=? ORDER BY id DESC", (class_id,)):
            a["finished"] = sum(1 for sid in students if self.solved_count(sid, a) >= a["count"])
            a["students"] = len(students)
            out.append(a)
        return out

    def class_mistakes(self, class_id, limit=8):
        return self.q("SELECT wrong_id, COUNT(*) n, COUNT(DISTINCT student_id) kids FROM attempts WHERE wrong_id IS NOT NULL AND mode!='exam' "
                      "AND student_id IN (SELECT id FROM students WHERE class_id=?) GROUP BY wrong_id ORDER BY n DESC LIMIT ?", (class_id, limit))

    # ---------- exams
    def exam_new(self, sid, items, minutes):
        now = time.time()
        return self.x("INSERT INTO exams(student_id,started,ends,items) VALUES(?,?,?,?)", (sid, now, now + minutes * 60, json.dumps(items)))

    def exam(self, eid, sid):
        r = self.one("SELECT * FROM exams WHERE id=? AND student_id=?", (eid, sid))
        if r:
            r["items"] = json.loads(r["items"])
        return r

    def exam_finish(self, eid, theta, score):
        self.x("UPDATE exams SET finished=?, theta=?, score=? WHERE id=?", (time.time(), theta, score, eid))

    def open_exam(self, sid):
        r = self.one("SELECT id FROM exams WHERE student_id=? AND finished IS NULL ORDER BY id DESC LIMIT 1", (sid,))
        return r["id"] if r else None

    # ---------- pilot statistics (no names: class-level aggregates only)
    def usage_rows(self, days=30):
        since = time.time() - days * 86400
        rows = []
        for c in self.q("SELECT id,name,code FROM classes ORDER BY name"):
            n = self.one("SELECT COUNT(*) n FROM students WHERE class_id=?", (c["id"],))["n"]
            a = self.one("SELECT COUNT(*) n, COALESCE(SUM(correct),0) ok, COALESCE(SUM(hints),0) h, COUNT(DISTINCT student_id) act, "
                         "COALESCE(SUM(ms),0) ms FROM attempts WHERE ts>? AND mode!='exam' AND student_id IN "
                         "(SELECT id FROM students WHERE class_id=?)", (since, c["id"]))
            rows.append({"class": c["name"], "students": n, "active_students": a["act"], "attempts": a["n"],
                         "correct_pct": round(100 * a["ok"] / a["n"]) if a["n"] else 0, "hints_used": a["h"],
                         "minutes": round(a["ms"] / 60000)})
        return rows

    def reports(self, limit=200):
        return self.q("SELECT ts,tpl,rating,note FROM ratings WHERE note!='' OR rating<0 ORDER BY ts DESC LIMIT ?", (limit,))

    # ---------- ratings
    def rate(self, sid, rating, tpl, note=""):
        self.x("INSERT INTO ratings(student_id,ts,rating,tpl,note) VALUES(?,?,?,?,?)", (sid, time.time(), rating, tpl, note[:300]))

    def rating_summary(self):
        return self.q("SELECT tpl, SUM(rating>0) up, SUM(rating<0) down FROM ratings GROUP BY tpl")

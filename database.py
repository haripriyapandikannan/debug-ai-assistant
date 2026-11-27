import os
import sqlite3
from datetime import date, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "debug.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            topic TEXT NOT NULL, level TEXT NOT NULL, q_index INTEGER NOT NULL,
            solved INTEGER NOT NULL DEFAULT 0,
            attempts INTEGER NOT NULL DEFAULT 0,
            hints_used INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, topic, level, q_index)
        );
        CREATE TABLE IF NOT EXISTS mistakes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            topic TEXT, bug_type TEXT, note TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS xp_streak (
            user_id INTEGER PRIMARY KEY,
            xp INTEGER NOT NULL DEFAULT 0,
            streak INTEGER NOT NULL DEFAULT 0,
            last_practice_date TEXT
        );
        CREATE TABLE IF NOT EXISTS question_notes (
            topic TEXT NOT NULL, level TEXT NOT NULL, q_index INTEGER NOT NULL,
            notes TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (topic, level, q_index)
        );
        CREATE TABLE IF NOT EXISTS topic_guides (
            topic TEXT PRIMARY KEY, guide TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS quizzes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, topic TEXT NOT NULL,
            data TEXT NOT NULL, submitted INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS quiz_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, topic TEXT NOT NULL,
            score INTEGER NOT NULL, total INTEGER NOT NULL, passed INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS api_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            endpoint TEXT,
            input_tokens INTEGER DEFAULT 0,
            output_tokens INTEGER DEFAULT 0,
            cost_usd REAL DEFAULT 0,
            success INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        try:  # upgrade a database created by an older version
            db.execute("ALTER TABLE api_usage ADD COLUMN user_id INTEGER")
        except sqlite3.OperationalError:
            pass


# ---------- Users ----------
def create_user(name, email, password_hash):
    """Returns the new user id, or None if the email is already registered."""
    try:
        with get_db() as db:
            cur = db.execute("INSERT INTO users (name, email, password_hash) VALUES (?,?,?)",
                             (name, email, password_hash))
            db.execute("INSERT OR IGNORE INTO xp_streak (user_id) VALUES (?)", (cur.lastrowid,))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        return None


def get_user_by_email(email):
    with get_db() as db:
        row = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(row) if row else None


# ---------- XP and streak ----------
def get_stats(uid):
    with get_db() as db:
        db.execute("INSERT OR IGNORE INTO xp_streak (user_id) VALUES (?)", (uid,))
        row = db.execute("SELECT * FROM xp_streak WHERE user_id = ?", (uid,)).fetchone()
        solved = db.execute("SELECT COUNT(*) FROM progress WHERE user_id = ? AND solved = 1", (uid,)).fetchone()[0]
    streak, last = row["streak"], row["last_practice_date"]
    if last is None or date.fromisoformat(last) < date.today() - timedelta(days=1):
        streak = 0  # streak breaks if the last practice day was before yesterday
    return {"xp": row["xp"], "level": row["xp"] // 100 + 1, "streak": streak, "solved": solved}


def add_xp_and_streak(uid, xp_gain):
    today = date.today()
    get_stats(uid)
    with get_db() as db:
        row = db.execute("SELECT * FROM xp_streak WHERE user_id = ?", (uid,)).fetchone()
        last = row["last_practice_date"]
        if last == today.isoformat():
            streak = row["streak"]
        elif last == (today - timedelta(days=1)).isoformat():
            streak = row["streak"] + 1
        else:
            streak = 1
        db.execute("UPDATE xp_streak SET xp = xp + ?, streak = ?, last_practice_date = ? WHERE user_id = ?",
                   (xp_gain, streak, today.isoformat(), uid))
    return get_stats(uid)


# ---------- Progress ----------
def _ensure(db, uid, topic, level, idx):
    db.execute("INSERT OR IGNORE INTO progress (user_id, topic, level, q_index) VALUES (?,?,?,?)",
               (uid, topic, level, idx))
    return db.execute("SELECT * FROM progress WHERE user_id=? AND topic=? AND level=? AND q_index=?",
                      (uid, topic, level, idx)).fetchone()


def record_attempt(uid, topic, level, idx, solved):
    """Returns (newly_solved, hints_used)."""
    with get_db() as db:
        row = _ensure(db, uid, topic, level, idx)
        newly = bool(solved) and not row["solved"]
        db.execute("UPDATE progress SET attempts = attempts + 1, solved = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                   (1 if (solved or row["solved"]) else 0, row["id"]))
    return newly, row["hints_used"]


def get_hints_used(uid, topic, level, idx):
    with get_db() as db:
        return _ensure(db, uid, topic, level, idx)["hints_used"]


def set_hints_used(uid, topic, level, idx, n):
    with get_db() as db:
        row = _ensure(db, uid, topic, level, idx)
        db.execute("UPDATE progress SET hints_used = MAX(hints_used, ?) WHERE id = ?", (n, row["id"]))


def get_progress(uid):
    with get_db() as db:
        return [dict(r) for r in db.execute("SELECT * FROM progress WHERE user_id = ?", (uid,))]


# ---------- Mistakes ----------
def add_mistake(uid, topic, bug_type, note):
    with get_db() as db:
        db.execute("INSERT INTO mistakes (user_id, topic, bug_type, note) VALUES (?,?,?,?)",
                   (uid, topic, bug_type, note))


def mistake_summary(uid):
    with get_db() as db:
        by_type = [dict(r) for r in db.execute(
            "SELECT bug_type, COUNT(*) n FROM mistakes WHERE user_id=? GROUP BY bug_type ORDER BY n DESC", (uid,))]
        recent = [dict(r) for r in db.execute(
            "SELECT topic, bug_type, note, created_at FROM mistakes WHERE user_id=? ORDER BY id DESC LIMIT 10", (uid,))]
    return {"by_type": by_type, "recent": recent}


# ---------- API usage (whole project, because one API key is shared) ----------
def record_usage(endpoint, input_tokens, output_tokens, cost_usd, success, user_id=None):
    with get_db() as db:
        db.execute("INSERT INTO api_usage (user_id, endpoint, input_tokens, output_tokens, cost_usd, success) "
                   "VALUES (?,?,?,?,?,?)", (user_id, endpoint, input_tokens, output_tokens, cost_usd, 1 if success else 0))


def usage_summary():
    with get_db() as db:
        r = db.execute(
            "SELECT COUNT(*) AS requests, COALESCE(SUM(success),0) AS successful, "
            "COALESCE(SUM(input_tokens),0) AS input_tokens, COALESCE(SUM(output_tokens),0) AS output_tokens, "
            "COALESCE(SUM(cost_usd),0) AS cost_usd FROM api_usage").fetchone()
    return dict(r)


def usage_history(limit=50):
    with get_db() as db:
        return [dict(r) for r in db.execute(
            "SELECT created_at, endpoint, input_tokens, output_tokens, cost_usd, success "
            "FROM api_usage ORDER BY id DESC LIMIT ?", (limit,))]


# ---------- AI notes and guides (saved once, read many times) ----------
def get_note(topic, level, idx):
    with get_db() as db:
        r = db.execute("SELECT notes FROM question_notes WHERE topic=? AND level=? AND q_index=?",
                       (topic, level, idx)).fetchone()
    return r["notes"] if r else None


def save_note(topic, level, idx, notes):
    with get_db() as db:
        db.execute("INSERT OR REPLACE INTO question_notes (topic, level, q_index, notes) VALUES (?,?,?,?)",
                   (topic, level, idx, notes))


def count_notes():
    with get_db() as db:
        return db.execute("SELECT COUNT(*) FROM question_notes").fetchone()[0]


def get_guide(topic):
    with get_db() as db:
        r = db.execute("SELECT guide FROM topic_guides WHERE topic=?", (topic,)).fetchone()
    return r["guide"] if r else None


def save_guide(topic, guide):
    with get_db() as db:
        db.execute("INSERT OR REPLACE INTO topic_guides (topic, guide) VALUES (?,?)", (topic, guide))


def usage_by_feature():
    with get_db() as db:
        return [dict(r) for r in db.execute(
            "SELECT endpoint AS feature, COUNT(*) AS requests, COALESCE(SUM(input_tokens),0) AS input_tokens, "
            "COALESCE(SUM(output_tokens),0) AS output_tokens, COALESCE(SUM(cost_usd),0) AS cost_usd, "
            "COUNT(*) - COALESCE(SUM(success),0) AS failed FROM api_usage GROUP BY endpoint ORDER BY cost_usd DESC")]


# ---------- Topic quizzes ----------
def save_quiz(uid, topic, data_json):
    with get_db() as db:
        return db.execute("INSERT INTO quizzes (user_id, topic, data) VALUES (?,?,?)", (uid, topic, data_json)).lastrowid


def get_quiz(uid, quiz_id):
    with get_db() as db:
        r = db.execute("SELECT * FROM quizzes WHERE id = ? AND user_id = ?", (quiz_id, uid)).fetchone()
    return dict(r) if r else None


def open_quiz(uid, topic):
    """The latest quiz the user has started but not submitted (so a page refresh costs nothing)."""
    with get_db() as db:
        r = db.execute("SELECT * FROM quizzes WHERE user_id=? AND topic=? AND submitted=0 ORDER BY id DESC LIMIT 1",
                       (uid, topic)).fetchone()
    return dict(r) if r else None


def submit_quiz(uid, quiz_id, topic, score, total, passed):
    """Saves the attempt. Returns True when this is the first passed attempt for the topic (bonus XP)."""
    with get_db() as db:
        before = db.execute("SELECT 1 FROM quiz_attempts WHERE user_id=? AND topic=? AND passed=1 LIMIT 1",
                            (uid, topic)).fetchone()
        db.execute("UPDATE quizzes SET submitted = 1 WHERE id = ?", (quiz_id,))
        db.execute("INSERT INTO quiz_attempts (user_id, topic, score, total, passed) VALUES (?,?,?,?,?)",
                   (uid, topic, score, total, 1 if passed else 0))
    return bool(passed) and before is None


def quiz_summary(uid):
    """{topic: {best, total, passed, attempts}}"""
    out = {}
    with get_db() as db:
        for r in db.execute("SELECT topic, score, total, passed FROM quiz_attempts WHERE user_id = ?", (uid,)):
            o = out.setdefault(r["topic"], {"best": 0, "total": r["total"], "passed": False, "attempts": 0})
            o["attempts"] += 1
            o["passed"] = o["passed"] or bool(r["passed"])
            if r["score"] >= o["best"]:
                o["best"], o["total"] = r["score"], r["total"]
    return out

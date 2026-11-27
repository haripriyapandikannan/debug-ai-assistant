import csv
import io
import json
import os
import re
import secrets
from functools import wraps

from dotenv import load_dotenv
from flask import (Flask, Response, abort, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

import ai
import ai_tasks
import questionbank as qb
import quiz as quiz_mod
from database import (add_mistake, add_xp_and_streak, create_user, get_guide, get_hints_used,
                      get_note, get_progress, get_quiz, get_stats, get_user_by_email, init_db,
                      mistake_summary, open_quiz, quiz_summary, save_quiz, submit_quiz, record_attempt, save_guide, save_note, set_hints_used,
                      usage_by_feature, usage_history, usage_summary)
from runner import norm, run_python
from topics import LEVEL_LABELS, LEVELS, TOPIC_BY_ID, TOPICS, XP

BASE = os.path.dirname(os.path.abspath(__file__))


def get_secret_key():
    key = os.getenv("SECRET_KEY")
    if key:
        return key
    path = os.path.join(BASE, ".secret_key")  # created once, so logins survive restarts
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip()


app = Flask(__name__)
app.secret_key = get_secret_key()
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True)
init_db()

PUBLIC_FIELDS = ("title", "statement", "input_format", "output_format",
                 "sample_input", "sample_output", "hint1", "hint2")
BUDGET = float(os.getenv("PROJECT_BUDGET_USD", "5"))
USD_TO_INR = float(os.getenv("USD_TO_INR", "88"))
PASS_MARK, QUIZ_XP = 7, 50  # 7 out of 10 passes; first pass of a topic quiz gives 50 XP
try:
    with open(os.path.join(BASE, "solutions.json"), encoding="utf-8") as _f:
        SOLUTIONS = json.load(_f)  # used only on the server, for notes and reviews
except FileNotFoundError:
    SOLUTIONS = {}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

if not os.getenv("ANTHROPIC_API_KEY"):
    print("WARNING: ANTHROPIC_API_KEY not found. Create a .env file (see .env.example).")


# ---------------- Auth ----------------
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "uid" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Please log in"}), 401
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


@app.context_processor
def inject_user():
    return {"user": {"name": session["name"]} if "uid" in session else None}


@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    error = None
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not EMAIL_RE.match(email):
            error = "Enter your name and a valid email address."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        else:
            uid = create_user(name, email, generate_password_hash(password))
            if uid is None:
                error = "This email is already registered. Please log in."
            else:
                session.clear()
                session.update(uid=uid, name=name)
                return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="signup", error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        u = get_user_by_email(email)
        if u and check_password_hash(u["password_hash"], request.form.get("password", "")):
            session.clear()
            session.update(uid=u["id"], name=u["name"])
            return redirect(url_for("dashboard"))
        error = "Email or password is not correct."
    return render_template("auth.html", mode="login", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("landing"))


# ---------------- Pages ----------------
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


def solved_map(uid):
    """{(topic, level): set of solved question numbers}"""
    m = {}
    for p in get_progress(uid):
        if p["solved"]:
            m.setdefault((p["topic"], p["level"]), set()).add(p["q_index"])
    return m


def topic_levels(uid, tid, bank=None, solved=None):
    """Levels of one topic with progress. Easy is always open; Medium opens when Easy is
    complete; Hard opens when Medium is complete."""
    bank = bank if bank is not None else qb.load_bank()
    solved = solved if solved is not None else solved_map(uid)
    out, previous_complete = [], True
    for lv in LEVELS:
        total = len(bank.get(tid, {}).get(lv, []))
        done = len([i for i in solved.get((tid, lv), set()) if i < total])
        complete = total > 0 and done == total
        out.append({"key": lv, "label": LEVEL_LABELS[lv], "total": total, "solved": done,
                    "complete": complete, "unlocked": previous_complete})
        previous_complete = complete
    return out


def level_unlocked(uid, tid, level):
    return any(l["key"] == level and l["unlocked"] for l in topic_levels(uid, tid))


@app.route("/practice")
@login_required
def practice():
    uid, bank, solved = session["uid"], qb.load_bank(), solved_map(session["uid"])
    quizzes, topics = quiz_summary(uid), []
    for t in TOPICS:
        levels = topic_levels(uid, t["id"], bank, solved)
        topics.append({**t, "levels": levels, "complete": all(l["complete"] for l in levels),
                       "quiz": quizzes.get(t["id"])})
    message = None
    lock_t, lock_l = request.args.get("topic"), request.args.get("locked")
    if lock_t in TOPIC_BY_ID and lock_l in LEVELS and LEVELS.index(lock_l) > 0:
        before = LEVEL_LABELS[LEVELS[LEVELS.index(lock_l) - 1]]
        message = f"Complete {before} in {TOPIC_BY_ID[lock_t]['name']} first to unlock {LEVEL_LABELS[lock_l]}."
    if request.args.get("quiz") in TOPIC_BY_ID:
        message = f"Finish all 15 questions in {TOPIC_BY_ID[request.args['quiz']]['name']} to unlock its topic quiz."
    return render_template("practice.html", topics=topics, message=message)


@app.route("/practice/<tid>/<level>")
@login_required
def question_page(tid, level):
    if tid not in TOPIC_BY_ID or level not in LEVELS:
        abort(404)
    if not level_unlocked(session["uid"], tid, level):
        return redirect(url_for("practice", topic=tid, locked=level))
    return render_template("question.html", topic=TOPIC_BY_ID[tid], level=level,
                           level_label=LEVEL_LABELS[level])


@app.route("/track")
@login_required
def track():
    return render_template("track.html")


@app.route("/usage")
@login_required
def usage():
    return render_template("usage.html")


@app.route("/topic/<tid>")
@login_required
def topic_page(tid):
    if tid not in TOPIC_BY_ID:
        abort(404)
    return render_template("topic.html", topic=TOPIC_BY_ID[tid])


@app.route("/tutor")
@login_required
def tutor():
    return render_template("tutor.html", topics=TOPICS)


@app.route("/tips")
@login_required
def tips():
    return render_template("tips.html")


# ---------------- Practice API ----------------
@app.route("/api/stats")
@login_required
def api_stats():
    return jsonify(get_stats(session["uid"]))


@app.route("/api/questions")
@login_required
def api_questions():
    uid, tid, level = session["uid"], request.args.get("topic"), request.args.get("level")
    if tid not in TOPIC_BY_ID or level not in LEVELS:
        return jsonify({"error": "Unknown topic or level"}), 400
    if not level_unlocked(uid, tid, level):
        return jsonify({"error": "This level is locked"}), 403
    qs = qb.get_level(tid, level)
    done = solved_map(uid).get((tid, level), set())
    flags = [i in done for i in range(len(qs))]
    start = flags.index(False) if False in flags else 0  # resume at the first unsolved question
    return jsonify({"questions": [{k: q.get(k, "") for k in PUBLIC_FIELDS} for q in qs],  # tests stay on the server
                    "solved": flags, "start": start})


@app.route("/api/run", methods=["POST"])
@login_required
def api_run():
    d = request.get_json(force=True)
    return jsonify(run_python(d.get("code", ""), d.get("input", "")))


def find_question(d):
    tid, level, idx = d.get("topic"), d.get("level"), d.get("q")
    if tid not in TOPIC_BY_ID or level not in LEVELS or not level_unlocked(session["uid"], tid, level):
        return None, idx
    qs = qb.get_level(tid, level)
    return (qs[idx] if isinstance(idx, int) and 0 <= idx < len(qs) else None), idx


@app.route("/api/hint", methods=["POST"])
@login_required
def api_hint():
    d = request.get_json(force=True)
    q, idx = find_question(d)
    if q:
        set_hints_used(session["uid"], d["topic"], d["level"], idx, 2 if d.get("n") == 2 else 1)
    return jsonify({"ok": True})


@app.route("/api/submit", methods=["POST"])
@login_required
def api_submit():
    d = request.get_json(force=True)
    q, idx = find_question(d)
    if not q:
        return jsonify({"error": "Question not found"}), 404
    uid, tid, level = session["uid"], d["topic"], d["level"]

    results = []
    for t in q.get("tests", []):
        r = run_python(d.get("code", ""), t["input"])
        results.append(r["ok"] and norm(r["output"]) == norm(t["output"]))
    all_ok = bool(results) and all(results)

    newly, hints = record_attempt(uid, tid, level, idx, all_ok)
    xp = 0
    if newly:
        xp = max(5, XP[level] - 5 * hints)  # each hint costs 5 XP
        add_xp_and_streak(uid, xp)
    info = next(l for l in topic_levels(uid, tid) if l["key"] == level)
    nxt = LEVELS[LEVELS.index(level) + 1] if level != LEVELS[-1] else None
    return jsonify({"results": results, "passed": sum(results), "total": len(results),
                    "all_passed": all_ok, "xp": xp, "already_solved": all_ok and not newly,
                    "level_complete": info["complete"],
                    "unlocked_next": LEVEL_LABELS[nxt] if (newly and info["complete"] and nxt) else None})


def ask_ai(feature, prompt, max_tokens):
    """Returns (text, None) or (None, error_response). Every call is logged for the usage dashboard."""
    try:
        return ai.call_claude(feature, prompt, max_tokens=max_tokens, user_id=session["uid"]).strip(), None
    except ai.BudgetExceeded:
        return None, (jsonify({"error": "The AI budget is finished, so AI features are paused. Practice, Run and Submit still work."}), 402)
    except Exception as e:
        print("AI error:", e)
        return None, (jsonify({"error": "AI is not available right now. Practice, Run and Submit still work. Check your API key and internet."}), 502)


def failed_tests(q, code, limit=2):
    """Hidden test results for the AI. They are used on the server and never sent to the browser."""
    out = []
    for i, t in enumerate(q.get("tests", []), 1):
        r = run_python(code, t["input"])
        if r["ok"] and norm(r["output"]) == norm(t["output"]):
            continue
        got = r["output"] if r["ok"] else "(error) " + r["error"][-300:]
        out.append(f"Test {i}: input {t['input']!r}, expected {t['output']!r}, program gave {got.strip()!r}")
        if len(out) >= limit:
            break
    return out


def solved_question(d):
    """(question, index, topic id, level) when the user has already solved it, else None."""
    q, idx = find_question(d)
    if not q or idx not in solved_map(session["uid"]).get((d["topic"], d["level"]), set()):
        return None
    return q, idx, d["topic"], d["level"]


@app.route("/api/debug", methods=["POST"])
@login_required
def api_debug():
    d = request.get_json(force=True)
    q, idx = find_question(d)
    if not q:
        return jsonify({"error": "Question not found"}), 404
    uid, tid, level = session["uid"], d["topic"], d["level"]
    hints = get_hints_used(uid, tid, level, idx)
    failures = failed_tests(q, d.get("code", ""))
    test_info = "\n".join(failures) if failures else "All hidden test cases pass for this code."

    prompt = f"""You are a patient Python tutor helping a beginner debug their code.

Problem: {q['statement']}
Input format: {q.get('input_format', '')}
Output format: {q.get('output_format', '')}
Sample input: {q.get('sample_input', '')}
Sample output: {q.get('sample_output', '')}

Student code:
```python
{d.get('code', '')}
```
Last run output: {d.get('output', '')}
Last run error: {d.get('error', '')}
Hidden test results (private, use them to find the bug):
{test_info}
Hints the student has opened: {hints} of 2

Describe the difference between the expected and the actual behaviour in words. Do not copy the hidden test data or the full solution into your reply.
Reply in exactly this format. The first line must be:
BUG_TYPE: <one of none, syntax, indentation, name, type, logic, input-parsing, off-by-one, output-format, other>
Then markdown with these sections:
## Result
One line: "Bug found" or "No bug found".
## What is wrong
Explain in simple words. Point to the line. Do not rewrite the whole solution here.
## Hint
One nudge so the student can fix it themselves.
## Corrected code
{"Show the corrected code." if hints >= 2 else "Write only: Open Hint 2 first to unlock the corrected code."}"""

    text, err = ask_ai("debug", prompt, 900)
    if err:
        return err
    bug, lines = "other", text.splitlines()
    if lines and lines[0].upper().startswith("BUG_TYPE:"):
        bug = lines[0].split(":", 1)[1].strip().lower() or "other"
        text = "\n".join(lines[1:]).strip()
    if bug != "none":
        add_mistake(uid, tid, bug, q["title"])
    return jsonify({"analysis": text, "bug_type": bug})


@app.route("/api/notes", methods=["POST"])
@login_required
def api_notes():
    """Study notes for a question. Only after the student has solved it."""
    d = request.get_json(force=True)
    s = solved_question(d)
    if not s:
        return jsonify({"error": "Solve the question first to open its notes."}), 403
    q, idx, tid, level = s
    note = get_note(tid, level, idx)
    if note is None:  # not created in advance: create it now and save it
        sol = SOLUTIONS.get(tid, {}).get(level, [None] * 5)[idx] or "(not available)"
        note, err = ask_ai("notes", ai_tasks.notes_prompt(TOPIC_BY_ID[tid]["name"], level, q, sol), 900)
        if err:
            return err
        save_note(tid, level, idx, note)
    return jsonify({"notes": note})


@app.route("/api/review", methods=["POST"])
@login_required
def api_review():
    """AI review of the student's own correct code. Only after the question is solved."""
    d = request.get_json(force=True)
    s = solved_question(d)
    if not s:
        return jsonify({"error": "Solve the question first to get a review."}), 403
    q, idx, tid, level = s
    ref = SOLUTIONS.get(tid, {}).get(level, [None] * 5)[idx] or "(not available)"
    text, err = ask_ai("review", ai_tasks.review_prompt(TOPIC_BY_ID[tid]["name"], q, d.get("code", ""), ref), 700)
    return err if err else jsonify({"review": text})


@app.route("/api/guide")
@login_required
def api_guide():
    tid = request.args.get("topic")
    if tid not in TOPIC_BY_ID:
        return jsonify({"error": "Unknown topic"}), 400
    g = get_guide(tid)
    if g is None:
        t = TOPIC_BY_ID[tid]
        g, err = ask_ai("guide", ai_tasks.guide_prompt(t["name"], t["subtopics"]), 1100)
        if err:
            return err
        save_guide(tid, g)
    return jsonify({"guide": g})


@app.route("/api/doubt", methods=["POST"])
@login_required
def api_doubt():
    d = request.get_json(force=True)
    msg = str(d.get("message", "")).strip()[:1000]
    if not msg:
        return jsonify({"error": "Type your doubt first."}), 400
    hist = [{"role": "user" if m.get("role") == "user" else "ai", "text": str(m.get("text", ""))[:800]}
            for m in (d.get("history") or [])[-6:] if isinstance(m, dict)]
    topic = TOPIC_BY_ID.get(d.get("topic"), {}).get("name")
    text, err = ask_ai("doubt", ai_tasks.doubt_prompt(topic, hist, msg), 700)
    return err if err else jsonify({"answer": text})


@app.route("/api/coach", methods=["POST"])
@login_required
def api_coach():
    t = api_track().get_json()
    text, err = ask_ai("coach", ai_tasks.coach_prompt(session["name"], t["stats"], t["topics"], t["weak"],
                                                       t["mistakes"]["by_type"]), 700)
    return err if err else jsonify({"plan": text})


def topic_complete(uid, tid):
    return all(l["complete"] for l in topic_levels(uid, tid))


@app.route("/quiz/<tid>")
@login_required
def quiz_page(tid):
    if tid not in TOPIC_BY_ID:
        abort(404)
    if not topic_complete(session["uid"], tid):
        return redirect(url_for("practice", quiz=tid))
    return render_template("quiz.html", topic=TOPIC_BY_ID[tid], pass_mark=PASS_MARK, bonus=QUIZ_XP)


def quiz_for_client(quiz_id, data):
    """The questions without the answers. Answers stay on the server until the quiz is submitted."""
    return {"quiz_id": quiz_id, "questions": [
        {"n": i + 1, "type": x["type"], "level": x["level"], "question": x["question"],
         "code": x["code"], "options": x["options"]} for i, x in enumerate(data)]}


@app.route("/api/quiz/start", methods=["POST"])
@login_required
def api_quiz_start():
    d, uid = request.get_json(force=True), session["uid"]
    tid = d.get("topic")
    if tid not in TOPIC_BY_ID:
        return jsonify({"error": "Unknown topic"}), 400
    if not topic_complete(uid, tid):
        return jsonify({"error": "Finish all 15 questions of this topic first."}), 403
    row = open_quiz(uid, tid)
    if row:  # unfinished quiz: open it again, no new AI call
        return jsonify(quiz_for_client(row["id"], json.loads(row["data"])))
    bank = qb.load_bank()
    titles = {lv: [q["title"] for q in bank[tid][lv]] for lv in LEVELS}
    items, picked = [], None
    for _ in range(2):
        text, err = ask_ai("quiz", quiz_mod.prompt(TOPIC_BY_ID[tid], titles), 2400)
        if err:
            return err
        try:
            raw = quiz_mod.parse(text)
        except Exception:
            raw = []
        items += [c for c in (quiz_mod.clean_item(x) for x in raw) if c]
        picked = quiz_mod.pick(items)
        if picked:
            break
    if not picked:
        return jsonify({"error": "Could not make a good quiz this time. Please try again."}), 502
    return jsonify(quiz_for_client(save_quiz(uid, tid, json.dumps(picked)), picked))


@app.route("/api/quiz/submit", methods=["POST"])
@login_required
def api_quiz_submit():
    d, uid = request.get_json(force=True), session["uid"]
    row = get_quiz(uid, d.get("quiz_id"))
    if not row:
        return jsonify({"error": "Quiz not found"}), 404
    if row["submitted"]:
        return jsonify({"error": "This quiz was already submitted. Start a new one."}), 409
    data, answers = json.loads(row["data"]), d.get("answers") or []
    results, score = [], 0
    for i, item in enumerate(data):
        chosen = answers[i] if i < len(answers) and isinstance(answers[i], int) and 0 <= answers[i] < 4 else None
        right = chosen == item["answer"]
        score += right
        results.append({"correct": item["answer"], "chosen": chosen, "right": right, "explanation": item["explanation"]})
    total = len(data)
    passed = score * 10 >= total * PASS_MARK
    xp = QUIZ_XP if submit_quiz(uid, row["id"], row["topic"], score, total, passed) else 0
    if xp:
        add_xp_and_streak(uid, xp)
    return jsonify({"score": score, "total": total, "passed": passed, "xp": xp, "results": results})


# ---------------- Track and usage API ----------------
@app.route("/api/track")
@login_required
def api_track():
    uid = session["uid"]
    bank, prog = qb.load_bank(), get_progress(uid)
    topics_out, weak = [], []
    for t in TOPICS:
        total = sum(len(bank.get(t["id"], {}).get(lv, [])) for lv in LEVELS)
        rows = [p for p in prog if p["topic"] == t["id"]]
        solved = sum(1 for p in rows if p["solved"])
        attempts = sum(p["attempts"] for p in rows)
        topics_out.append({"name": t["name"], "solved": solved, "total": total,
                           "complete": total > 0 and solved >= total})
        if attempts > 0 and total and solved / total < 0.5:
            weak.append({"name": t["name"], "solved": solved, "total": total, "attempts": attempts})
    weak.sort(key=lambda w: (w["solved"] / w["total"], -w["attempts"]))

    levels_out = []
    for lv in LEVELS:
        total = sum(len(bank.get(t["id"], {}).get(lv, [])) for t in TOPICS)
        levels_out.append({"name": LEVEL_LABELS[lv], "total": total,
                           "solved": sum(1 for p in prog if p["level"] == lv and p["solved"])})

    m = mistake_summary(uid)
    for r in m["recent"]:
        r["topic"] = TOPIC_BY_ID.get(r["topic"], {}).get("name", r["topic"])
    qs = [{"name": TOPIC_BY_ID[tid]["name"], **v} for tid, v in quiz_summary(uid).items() if tid in TOPIC_BY_ID]
    return jsonify({"stats": get_stats(uid), "topics": topics_out, "levels": levels_out,
                    "weak": weak[:5], "mistakes": m, "quizzes": qs})


@app.route("/api/usage")
@login_required
def api_usage():
    s = usage_summary()
    return jsonify({
        "budget_usd": BUDGET, "spent_usd": s["cost_usd"], "remaining_usd": BUDGET - s["cost_usd"],
        "usd_to_inr": USD_TO_INR, "requests": s["requests"], "successful": s["successful"],
        "failed": s["requests"] - s["successful"], "input_tokens": s["input_tokens"],
        "output_tokens": s["output_tokens"], "total_tokens": s["input_tokens"] + s["output_tokens"],
        "history": usage_history(50), "by_feature": usage_by_feature(),
    })


@app.route("/usage.csv")
@login_required
def usage_csv():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["time", "feature", "input_tokens", "output_tokens", "cost_usd", "success"])
    for r in usage_history(100000):
        w.writerow([r["created_at"], r["endpoint"], r["input_tokens"], r["output_tokens"],
                    f"{r['cost_usd']:.6f}", r["success"]])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=api_usage.csv"})


if __name__ == "__main__":
    app.run(debug=True)

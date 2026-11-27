"""Uses the remaining AI budget to create study material once and save it in the database:
  - AI Question Notes for all 225 questions (shown after a student solves a question)
  - a guide for each of the 15 topics (shown on the Explain Topic page)

Run:   python generate_notes.py
Options:
  --keep 0.30     stop when the estimated remaining budget falls to this many dollars (default 0.30)
  --topic loops   only one topic (use the ids from topics.py)
  --level easy    only one level
  --guides-only / --notes-only
  --limit 20      stop after this many AI calls
You can stop at any time (Ctrl+C) and run it again. Finished items are skipped."""
import argparse
import json
import os

from ai import BudgetExceeded, call_claude, remaining_budget
from ai_tasks import guide_prompt, notes_prompt
from database import get_guide, get_note, init_db, save_guide, save_note
from questionbank import load_bank
from topics import LEVELS, TOPICS

HERE = os.path.dirname(os.path.abspath(__file__))
EST_NOTE, EST_GUIDE = 0.016, 0.025  # rough cost of one call in dollars


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=float, default=0.30)
    ap.add_argument("--topic")
    ap.add_argument("--level", choices=LEVELS)
    ap.add_argument("--limit", type=int, default=10 ** 9)
    ap.add_argument("--guides-only", action="store_true")
    ap.add_argument("--notes-only", action="store_true")
    a = ap.parse_args()
    init_db()
    bank = load_bank()
    with open(os.path.join(HERE, "solutions.json"), encoding="utf-8") as f:
        sols = json.load(f)

    jobs = []  # (kind, label, estimate, function)
    for t in TOPICS:
        if a.topic and t["id"] != a.topic:
            continue
        if not a.notes_only and get_guide(t["id"]) is None and not a.level:
            jobs.append(("guide", f"guide: {t['name']}", EST_GUIDE,
                         lambda t=t: save_guide(t["id"], call_claude("guide", guide_prompt(t["name"], t["subtopics"]), 1100))))
        if a.guides_only:
            continue
        for lv in LEVELS:
            if a.level and lv != a.level:
                continue
            for i, q in enumerate(bank[t["id"]][lv]):
                if get_note(t["id"], lv, i) is None:
                    jobs.append(("note", f"notes: {t['name']} / {lv} / {i + 1}", EST_NOTE,
                                 lambda t=t, lv=lv, i=i, q=q: save_note(
                                     t["id"], lv, i, call_claude("notes", notes_prompt(t["name"], lv, q, sols[t["id"]][lv][i]), 900))))
    print(f"{len(jobs)} items to create. Remaining budget (estimate): ${remaining_budget():.4f}. Keeping ${a.keep:.2f}.")
    done = failures = 0
    for kind, label, est, fn in jobs[: a.limit]:
        if remaining_budget() - est < a.keep:
            print(f"Stopped: the remaining budget would fall below ${a.keep:.2f}.")
            break
        try:
            fn()
            done += 1
            failures = 0
            print(f"[{done}] {label}  (remaining ${remaining_budget():.4f})")
        except BudgetExceeded:
            print("Stopped: the AI budget is finished.")
            break
        except Exception as e:
            failures += 1
            print(f"FAILED {label}: {e}")
            if "API_KEY" in str(e) or failures >= 3:
                print("Stopping. Check your API key and internet connection, then run the command again.")
                break
    print(f"Finished. Created {done} items. Remaining budget (estimate): ${remaining_budget():.4f}")


if __name__ == "__main__":
    main()

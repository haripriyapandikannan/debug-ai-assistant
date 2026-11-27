"""Topic quiz: 10 multiple-choice questions made by the AI, then checked by the server.
- "output" questions (What will this code print?) are verified by RUNNING the code. The correct
  option is the real program output, so the AI cannot give a wrong answer for them.
- "concept" questions come from the AI and must have no code in them."""
import json
import random

from runner import norm, run_python
from topics import LEVELS

TOTAL, OUTPUT_COUNT, MIN_OK = 10, 4, 8


def prompt(topic, titles, n_concept=7, n_output=5):
    lines = "\n".join(f"{lv.capitalize()}: " + "; ".join(titles[lv]) for lv in LEVELS)
    return f"""You are creating a multiple-choice quiz for beginners on the Python topic: {topic['name']}.
Subtopics: {', '.join(topic['subtopics'])}.
The student has solved these practice questions in this topic. Use them as the range of ideas, do not copy them:
{lines}

Create {n_concept + n_output} questions:
- {n_concept} of type "concept": short questions about ideas, rules or terms. No code in these.
- {n_output} of type "output": the question is "What will this code print?" and "code" holds a complete Python program of 2 to 8 lines. The program must not use input(), must be deterministic and must print exactly one line. Each option is the exact printed line.
Spread the difficulty: about 40 percent easy, 35 percent medium, 25 percent hard.
Every question has exactly 4 different options and exactly one correct option.

Return ONLY a JSON array (no markdown fences). Each item:
{{"type": "concept or output", "level": "easy or medium or hard", "question": "text", "code": "" for concept questions, "options": ["a", "b", "c", "d"], "answer": index 0 to 3 of the correct option, "explanation": "one or two simple sentences"}}"""


def parse(text):
    return json.loads(text[text.find("["): text.rfind("]") + 1])


def clean_item(x):
    """Returns a checked item with shuffled options, or None if the item is not good enough."""
    try:
        typ, q = x["type"], str(x["question"]).strip()
        opts = [str(o).strip() for o in x["options"]]
        ans, expl = int(x["answer"]), str(x["explanation"]).strip()
        code = str(x.get("code") or "").strip()
        level = x.get("level") if x.get("level") in LEVELS else "medium"
        if typ not in ("concept", "output") or not q or not expl:
            return None
        if len(opts) != 4 or len(set(opts)) != 4 or "" in opts or not 0 <= ans < 4:
            return None
        if typ == "concept":
            if code:
                return None
        else:
            if not code or "input(" in code:
                return None
            r = run_python(code, "")
            if not r["ok"]:
                return None
            got = norm(r["output"])
            hits = [i for i, o in enumerate(opts) if norm(o) == got]
            if len(hits) != 1:
                return None
            ans = hits[0]  # the real output decides the answer, not the AI
        order = list(range(4))
        random.shuffle(order)
        return {"type": typ, "level": level, "question": q, "code": code,
                "options": [opts[i] for i in order], "answer": order.index(ans), "explanation": expl}
    except Exception:
        return None


def pick(items):
    """Up to 10 questions (at most 4 output ones), easy first. None if fewer than 8 are good."""
    outs = [i for i in items if i["type"] == "output"][:OUTPUT_COUNT]
    rest = [i for i in items if i["type"] == "concept"][: TOTAL - len(outs)]
    chosen = outs + rest
    if len(chosen) < MIN_OK:
        return None
    return sorted(chosen, key=lambda i: LEVELS.index(i["level"]))

"""The question bank is the file questions.json (15 topics x 3 levels x 5 questions).
It is read-only for the app: questions are written in advance, not created by the API."""
import json
import os

BANK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "questions.json")


def load_bank():
    with open(BANK_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_level(tid, level):
    return load_bank().get(tid, {}).get(level, [])

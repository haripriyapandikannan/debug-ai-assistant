"""Prompts for the AI features. Each one is used by the app and by generate_notes.py."""

LEVEL_NOTE = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}


def notes_prompt(topic_name, level, q, solution):
    return f"""You are a friendly Python tutor writing study notes for a beginner who has just solved this practice question.
Topic: {topic_name}. Level: {LEVEL_NOTE.get(level, level)}.
Problem: {q['statement']}
Input format: {q.get('input_format', '')}
Output format: {q.get('output_format', '')}
Reference solution:
```python
{solution}
```
Write short notes in markdown with exactly these sections:
## The idea
2 to 3 simple sentences.
## Step by step
3 to 5 numbered steps.
## Solution with comments
The reference solution with a short comment on the key lines.
## Common mistakes
2 or 3 bullets about mistakes beginners make on this problem.
## Remember
One sentence the student should remember.
Keep the text under 300 words (code does not count)."""


def guide_prompt(topic_name, subtopics):
    return f"""You are a friendly Python tutor. Write a beginner guide for the Python topic: {topic_name}
Subtopics to cover: {', '.join(subtopics)}.
Use markdown with exactly these sections:
## What it is
## Key ideas
Bullets.
## Examples
Two small examples, each with the code and its output.
## Common mistakes
## Practice tips
Keep it under 450 words (code does not count)."""


def review_prompt(topic_name, q, student_code, reference):
    return f"""You are a kind Python mentor. The student has already solved this question (all tests passed). Review their code so they learn something new.
Topic: {topic_name}
Problem: {q['statement']}
Student code:
```python
{student_code}
```
A reference solution, for comparison only:
```python
{reference}
```
Reply in markdown with these sections, in under 250 words:
## What you did well
## Can be improved
Readability, naming, simplicity or efficiency. If the code is already good, say so.
## Another approach
One different way to solve it, in a few lines of code.
## Remember
One sentence."""


def doubt_prompt(topic_name, history, message):
    chat = "\n".join(f"{'Student' if m['role'] == 'user' else 'Tutor'}: {m['text']}" for m in history)
    return f"""You are a patient Python tutor for a beginner. Topic: {topic_name or 'Python in general'}.
Rules:
- Reply in the same language the student uses (English, Tamil or Tanglish).
- Explain concepts with small examples. Keep the answer under 200 words.
- If the student asks for the full solution of a practice question, give hints and the idea instead of the full code.
- If the question is not about programming, politely bring the student back to Python.

Conversation so far:
{chat or '(none)'}
Student: {message}
Tutor:"""


def coach_prompt(name, stats, topics, weak, mistakes):
    t = "\n".join(f"- {x['name']}: {x['solved']}/{x['total']} solved" for x in topics)
    w = "\n".join(f"- {x['name']} ({x['solved']}/{x['total']} solved, {x['attempts']} attempts)" for x in weak) or "- none yet"
    m = "\n".join(f"- {x['bug_type']}: {x['n']} times" for x in mistakes) or "- none recorded yet"
    return f"""You are an encouraging Python coach. Write a personal study plan for {name}.
Progress: {stats['solved']} questions solved, {stats['xp']} XP, a {stats['streak']} day streak.
Topic progress:
{t}
Weak topics:
{w}
Common mistake types found by AI Debug:
{m}
Reply in simple English with these markdown sections, in under 250 words:
## Where you are
## What to practise next
Name specific topics and levels, in order, as a short list.
## Mistakes to watch
Explain the top mistake types and how to avoid them.
## This week
A simple 3-day plan."""

# Debug. (AI Code Debugging Assistant)

Landing page, sign up and login, dashboard, Python practice (15 topics x Easy / Medium / Hard),
Run, Submit, Hint 1 / Hint 2, AI features, progress report, and an API usage dashboard.

## Run
1. Open a terminal INSIDE this folder (you should see app.py when you type `dir`).
2. `pip install -r requirements.txt`
3. `copy .env.example .env`, then open `.env` and paste your Claude API key.
4. `python app.py`, then open http://127.0.0.1:5000

## Use the remaining API budget (do this once)
`python generate_notes.py`
Creates and saves, using the Claude API:
- AI Question Notes for all 225 questions (about $3.6)
- a guide for each of the 15 topics (about $0.4)
It stops when the estimated remaining budget falls to $0.30 (change it with `--keep 0.50`).
You can stop with Ctrl+C and run it again. Finished items are skipped.
Other options: `--topic loops`, `--level easy`, `--notes-only`, `--guides-only`, `--limit 20`.
Then check your real balance in the Claude Console (Billing, Usage and Cost pages).

## AI features (the Claude API is used only for these)
| Feature | Where | Rule |
|---|---|---|
| AI Debug | Question page | Also gets the failed hidden test results. Corrected code only after Hint 2. |
| Learn more (notes) | Question page | Only after the question is solved. |
| Review my solution | Question page | Only after the question is solved. |
| Explain Topic | Practice page, each topic | Guide is saved after the first time. |
| AI Tutor | Navbar | Doubts in English, Tamil or Tanglish. Gives hints, not full answers. |
| AI Coach | Report page | Plan from progress, weak topics and mistakes. |
| Topic Quiz | Practice page, after all 15 questions of a topic | 10 multiple-choice questions. See below. |
When the budget is finished, AI features pause with a clear message. Practice, Run and Submit keep working.
The API Usage Dashboard shows every feature separately.

## Topic Quiz
- Opens when Easy, Medium and Hard of a topic are all solved (15 of 15).
- 10 multiple-choice questions with 4 options, mixed from all three levels (about 4 are
  "What will this code print?" and 6 are concept questions).
- The "print" questions are verified by running the code on the server, so the answer is the real
  output. The correct answers and explanations stay on the server until the quiz is submitted.
- 7 out of 10 passes: a badge on the topic card and 50 bonus XP (first pass of a topic only).
- Retake any time with new questions. The best score is saved and shown in the Report page.
- One quiz costs about $0.02. The usage dashboard lists it as the feature `quiz`.

## How it works
- **Questions:** 225 ready-made questions (15 topics x 3 levels x 5) are in `questions.json`.
  Each was checked: its reference solution (in `solutions.json`, used only on the server) was run
  against every test case. Practice, Run and Submit work without the internet or an API key.
- **Levels:** in every topic only Easy is open at first. Medium opens after all 5 Easy questions are
  solved, and Hard opens after all 5 Medium questions are solved. The server enforces this.
- **Progress:** a solved question is saved permanently and shows a tick. Opening a level jumps to
  the first unsolved question. Topic cards show a tick when all 15 questions are solved.
- **XP:** Easy 10, Medium 20, Hard 30, only the first time a question is solved. Each hint
  opened before solving costs 5 XP (minimum 5). XP, level and streak are shown in the Report page.

## Notes
- Student code runs in a separate process with a 5 second limit. This is not a full sandbox.
  Before putting the site on the internet, run it inside Docker.
- Keep `.env` and `.secret_key` private. Never upload them.
- The usage dashboard shows the whole project, because all users share one API key. Its cost is an
  estimate from the prices in `.env`. The real balance is in the Claude Console.

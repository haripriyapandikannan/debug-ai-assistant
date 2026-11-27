# Debug. (AI Code Debugging Assistant)

A web app for learning Python. It has a landing page, sign up and login, a dashboard,
Python practice (15 topics, each with Easy, Medium and Hard levels), a code editor with
Run and Submit, hints, AI help, a progress report and an API usage dashboard.

## Features

- 225 ready-made Python questions: 15 topics x 3 levels x 5 questions, each with hidden test cases
- Levels unlock in order: Easy first, then Medium, then Hard
- Hint 1, Hint 2 and AI Debug (corrected code only after Hint 2)
- XP, streak and a progress report with weak topics and common mistakes
- Topic Quiz (10 multiple-choice questions) after a topic is finished
- AI Tutor, AI Coach, topic guides, study notes and solution review
- API usage dashboard with budget, tokens, cost and usage by feature

## Screenshots

### Landing page

![Landing page](screenshots/landing.png)

### Dashboard

![Dashboard](screenshots/dashboard.png)

### Practice: topics, levels, ticks and locks

![Practice page](screenshots/practice.png)

### Question page: code editor, hints, Run and Submit

![Question page](screenshots/question.png)

### AI Debug analysis

![AI Debug](screenshots/ai-debug.png)

### Topic Quiz

![Topic quiz](screenshots/quiz.png)

### Progress report: XP, streak, weak topics and mistakes

![Progress report](screenshots/report.png)

### API usage dashboard

![API usage dashboard](screenshots/api-usage.png)

<!-- Demo video: remove these arrows and put your link below
[Watch the demo video](PASTE-YOUR-VIDEO-LINK-HERE)
-->

## Tech stack

Python, Flask, SQLite, HTML, CSS, JavaScript and the Claude API.

## Run it on your computer

1. Open a terminal inside this folder. You should see `app.py` when you type `dir`.

2. Install the packages:

   ```
   pip install -r requirements.txt
   ```

3. Create your settings file and add your own Claude API key:

   ```
   copy .env.example .env
   notepad .env
   ```

4. Start the app:

   ```
   python app.py
   ```

5. Open http://127.0.0.1:5000 in your browser and sign up.

Your `.env` file holds your API key. It is private and is never uploaded to GitHub.

## Use the remaining API budget (do this once)

```
python generate_notes.py
```

This creates and saves, using the Claude API:

- AI Question Notes for all 225 questions (about $3.6)
- A guide for each of the 15 topics (about $0.4)

It stops when the estimated remaining budget falls to $0.30. You can stop it with Ctrl+C and
run it again. Finished items are skipped.

Options:

```
python generate_notes.py --keep 0.50
python generate_notes.py --topic loops
python generate_notes.py --level easy
python generate_notes.py --notes-only
python generate_notes.py --guides-only
python generate_notes.py --limit 20
```

Then check your real balance in the Claude Console (Billing, Usage and Cost pages).

## AI features

The Claude API is used only for these:

| Feature | Where | Rule |
|---|---|---|
| AI Debug | Question page | Also gets the failed hidden test results. Corrected code only after Hint 2. |
| Learn more (notes) | Question page | Only after the question is solved. |
| Review my solution | Question page | Only after the question is solved. |
| Explain Topic | Practice page, each topic | The guide is saved after the first time. |
| AI Tutor | Navbar | Doubts in English, Tamil or Tanglish. Gives hints, not full answers. |
| AI Coach | Report page | A plan from progress, weak topics and mistakes. |
| Topic Quiz | Practice page, after all 15 questions of a topic | 10 multiple-choice questions. See below. |

When the budget is finished, AI features pause with a clear message. Practice, Run and Submit
keep working. The API Usage Dashboard shows every feature separately.

## Topic Quiz

- It opens when Easy, Medium and Hard of a topic are all solved (15 of 15).
- It has 10 multiple-choice questions with 4 options, mixed from all three levels.
- About 4 questions are "What will this code print?". These are checked by running the code on
  the server, so the answer is the real output.
- The correct answers stay on the server until the quiz is submitted.
- Score 7 out of 10 to pass: you get a badge on the topic card and 50 bonus XP (first pass only).
- You can retake it with new questions. The best score is shown in the Report page.

## How it works

- **Questions:** all 225 questions are in `questions.json`. Each one was checked by running its
  reference solution (`solutions.json`, used only on the server) against every test case.
  Practice, Run and Submit work without the internet or an API key.
- **Levels:** in every topic only Easy is open at first. Medium opens after all 5 Easy questions
  are solved, and Hard opens after all 5 Medium questions are solved. The server enforces this.
- **Progress:** a solved question is saved and shows a tick. A level opens at the first
  unsolved question.
- **XP:** Easy 10, Medium 20, Hard 30, only the first time a question is solved. Each hint
  opened before solving costs 5 XP (minimum 5).

## Notes

- Student code runs in a separate process with a 5 second limit. This is not a full sandbox.
  Before putting the site on the internet, run it inside Docker.
- Never upload `.env`, `.secret_key` or `debug.db`. They are listed in `.gitignore`.
- The usage dashboard shows the whole project, because all users share one API key. Its cost is
  an estimate from the prices in `.env`. The real balance is in the Claude Console.

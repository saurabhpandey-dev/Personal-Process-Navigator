# Personal Process Navigator

A guided-paperwork web app: pick a process (passport, GST, education loan...), see the exact documents and
steps, upload each document **once** into a private vault, get file/AI checks, and track progress.

**Stack:** Flask, SQLite, Jinja templates, vanilla JS, optional Google Gemini (AI).

## Features
- Accounts with hashed passwords, CSRF protection, login rate-limit, safe redirects
- 11 curated processes (documents + steps), plus optional AI-generated guides for anything else
- Document vault: upload once, reuse in every process; files are private (served only to the owner)
- Upload safety: extension + magic-byte check, 10 MB limit, random file names, replace/delete
- Automatic basic file check (valid file, resolution, blur) and optional AI review (type, readability, name match)
- Per-user process tracking with progress %, dashboard with next action
- "Ask about this process" assistant (English/Hinglish), profile edit, password change, account deletion

## Run it
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                    # then edit: SECRET_KEY (+ GEMINI_API_KEY optional)
python app.py                                           # http://127.0.0.1:5000
```
The database and the 11 curated processes are created automatically on first run.
Without a Gemini key everything works except the AI features (they show a friendly message).

## Tests
```bash
pip install pytest && python -m pytest -q tests
```

## Project layout
```
app.py          routes + app factory        ai.py         Gemini calls + offline fallbacks
db.py           SQLite helpers              seed_data.py  curated processes
schema.sql      tables                      templates/ static/  UI
tests/          pytest suite                config.py     env-based settings
```

## Privacy notes
- Uploaded files live in `uploads/<user_id>/` (not in `static/`), and are only served to their owner.
- The AI review sends the file to Google Gemini **only when the user clicks "Run AI check"**.
- Never commit `.env`, `uploads/` or the database (already in `.gitignore`).

## Disclaimer
Guidance only. Fees, forms and eligibility change; confirm on the official portal.

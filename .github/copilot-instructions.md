# Copilot instructions: invoice checker

A small web tool for a council accounts team. A clerk uploads a supplier invoice. Gemini extracts the fields, and deterministic Python decides what's safe to approve. The main risk it guards against is paying an invoice twice.

## Core rule: AI reads, code judges
- `app/extract.py` is the **only** code that calls Gemini. It returns, per field, `{value, confidence, quote}`, with amounts as plain decimals and dates as ISO strings. Never let the model compute, correct or approve anything. The prompt says "copy numbers exactly as printed".
- Every OK / Check / Problem verdict comes from `app/checks.py` (pure functions, no I/O). New rules go there, with a test in `tests/test_checks.py`.
- Approval rules are enforced on the server in `approval_error()` and `/api/approve`. The page only mirrors them. Never move a rule into the browser alone.
- A duplicate is a Problem that can only be approved with a written reason. Don't weaken duplicate matching in `app/db.py` without a test: a false alarm costs a click, a miss costs a payment.

## Layout
- `app/main.py`: FastAPI routes `/`, `/api/extract`, `/api/check`, `/api/approve`. Sync handlers; a global lock wraps check + save on approve.
- `app/db.py`: SQLite store of approved invoices, plus duplicate lookup. The connection is shared and guarded by `_lock`.
- `app/static/index.html`: a single page, vanilla JS and CSS, no framework and no build step.
- `samples/`: generated fictional invoices. `samples/make_samples.py` is the source of truth for `expected.json`.
- `scripts/verify.py`: runs the samples through real Gemini and writes `samples/results.md`.

## Conventions
- Money is `Decimal`, parsed with `checks.parse_amount` (strips `£`, commas and spaces; rejects garbage and values over 1e12). Never use float for money. Tolerance is 0.01.
- In the page, insert any value from an invoice with `textContent` or `h()`. **Never use `innerHTML`**: invoice text is untrusted, and could carry XSS or prompt injection.
- Keep it small: standard library and existing dependencies first. No new framework, ORM or JS library without a clear need. Dependencies are pinned in `requirements.txt`.
- Mark deliberate shortcuts with a `# ponytail:` comment that names the limit and the upgrade path.
- Tests stub Gemini (monkeypatch `app.main.extract` or `extract._client`). Tests must never need an API key or the network.

## Run / test
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # Windows: py -m venv .venv; .venv\Scripts\pip ...
.venv/bin/uvicorn app.main:app --reload   # http://127.0.0.1:8000; key comes from .env (loaded by app/__init__.py)
.venv/bin/pytest -q                       # all tests must pass before committing
```

## Gotchas
- Default model is `gemini-3.5-flash` (env `GEMINI_MODEL`). `gemini-3.8-flash` was overloaded in testing (87s per invoice, 503/504 errors).
- Gemini's self-reported confidence came back "high" for every field in testing. Don't build features that rely on it.
- `.env` holds `GEMINI_API_KEY` and is git-ignored. Never commit keys, `.env` or `*.db`.
- The server reads `.env` only at start-up: restart after changing it.
- On the Render free tier the SQLite file is wiped on redeploy. Duplicate history is per deployment.
- Assumptions (GBP, UK VAT 0/5/20%, English, one approver) are listed in `QUESTIONS.md`. Update it and the README's known limits when you change one.

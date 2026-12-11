# Invoice checker

A small web tool for a council accounts team. A clerk uploads a supplier invoice (PDF, photo or scan). AI reads the fields, and **plain code decides what's safe to approve**. Every field gets a badge: OK, Check or Problem, with the reason. Duplicate invoices are caught before they're paid twice.

- **Live demo:** _TBD (Render free tier: first load after idle takes ~1 minute)_
- **Questions & assumptions:** [QUESTIONS.md](QUESTIONS.md)
- **Verification log:** [VERIFICATION.md](VERIFICATION.md)
- **How it works (diagram):** [docs/flow.html](docs/flow.html), download and open in a browser

## How a clerk uses it

1. Drop an invoice on the page. It appears on the left, and the extracted fields appear on the right.
2. The banner says **Ready to approve**, **Needs review** or **Possible duplicate payment**.
3. Each field shows what was read, the text it was read from ("Read as: “£1,381.20”"), and a badge:
   - **OK:** passed every check.
   - **Check:** plausible, but compare it with the document (the AI was unsure, the VAT rate is unusual, a date is odd). Tick "I've checked this" to continue.
   - **Problem:** wrong or missing (the lines don't add up, subtotal + VAT ≠ total, a required field is missing, a duplicate). Approval stays locked until it's fixed.
4. Editing any field re-runs the checks immediately, without calling the AI again.
5. **Approve** saves the invoice so later copies are caught. A duplicate can only be approved with a written reason, which is stored.

## Design choices

- **AI reads, code judges.** Gemini only extracts. For each field it returns a normalised value, a confidence, and the exact text it read from. Every pass/fail decision is deterministic Python in [`app/checks.py`](app/checks.py), so the same invoice always gets the same verdict, and the rules can be read, tested and changed by a developer without prompt-tuning.
- **The prompt says "copy, never correct".** If a supplier's sums are wrong, we want to see the wrong numbers so the check catches them. If the AI quietly fixed them, the error would get paid.
- **Rules are enforced on the server, not just in the page.** `/api/approve` re-runs every check and refuses if anything is unresolved. A lock stops two simultaneous approvals of the same invoice from both getting through.
- **Duplicates are matched loosely on purpose.** Vendor names ignore case, punctuation and Ltd/Limited/PLC. Invoice numbers ignore spaces, dashes, an "INV" prefix and leading zeros. Separately, the same vendor + same total within 30 days is flagged. A false alarm costs a click; a missed duplicate costs a payment.
- **Small stack.** One FastAPI app, one HTML page with no framework or build step, SQLite from the standard library. The Gemini key stays on the server.
- **Text in the invoice is treated as data.** The prompt tells the model to ignore instructions in the document. Even if it obeyed one, the arithmetic checks would still catch a changed total (see sample 08).

| Check | Badge when it fails |
|---|---|
| Vendor, invoice number, issue date, total present | Problem |
| quantity × unit price = line total (1p tolerance) | Problem on that line |
| Lines add up to the subtotal | Problem |
| Subtotal + VAT = total | Problem |
| VAT is 0%, 5% or 20% of the subtotal | Check |
| Dates valid, due date not before issue date, issue date not in the future | Check |
| AI confidence is not low, and it can quote where it read the value | Check |
| Currency is GBP | Check |
| Not already approved (number match, or vendor + total within 30 days) | Problem |

## Setup

Needs Python 3.12+ and a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). Works on macOS, Linux and Windows. The app reads `.env` itself, so no shell setup is needed.

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env                       # then put your key in .env
.venv/bin/uvicorn app.main:app --reload    # http://127.0.0.1:8000
.venv/bin/pytest -q                        # tests: no API key needed, Gemini is stubbed
```

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env                     # then put your key in .env (e.g. notepad .env)
.venv\Scripts\uvicorn app.main:app --reload
.venv\Scripts\pytest -q
```

Regenerate the test invoices and re-run the verification against the real API (use `.venv\Scripts\` on Windows):

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python samples/make_samples.py   # macOS or Windows fonts; the handwritten sample looks different on Windows
.venv/bin/python scripts/verify.py         # writes samples/results.md (about 16 API calls)
```

### Deploy (Render free tier)

1. In Render: **New > Blueprint**, then pick this repo. It reads `render.yaml`.
2. Set `GEMINI_API_KEY` when prompted.
3. Settings: `GEMINI_MODEL` (default `gemini-3.5-flash`; `gemini-3.8-flash` was overloaded in testing), `DB_PATH` (default `invoices.db`).

## Layout

```
app/main.py         FastAPI routes: /, /api/extract, /api/check, /api/approve
app/extract.py      the only code that calls Gemini (schema, prompt, file type check)
app/checks.py       all pass/fail rules and the approval rule
app/db.py           approved invoices + duplicate lookup (SQLite)
app/static/         the single page
samples/            8 fictional test invoices, their generator and expected values
scripts/verify.py   runs samples through the real pipeline and diffs against expected values
tests/              pytest suite
```

## Assumptions

All listed with the matching question in [QUESTIONS.md](QUESTIONS.md). In short: English, GBP, UK VAT rates; one clerk approves; the tool doesn't connect to the payment system; demo data only.

## Known limits

- **Copies not yet approved don't flag each other.** If two copies are uploaded at the same time, both look clean until one is approved. After that, the other copy can't be approved without a reason.
- **The duplicate history resets.** On Render's free tier the SQLite file is wiped on every redeploy or restart. A real deployment needs a persistent database.
- **It only knows what went through it.** Invoices paid outside the tool aren't checked.
- **Data protection.** On Gemini's free tier, Google may use uploaded content to improve its products. Don't upload real invoices to the demo. Production would need a paid tier or Vertex AI with a data processing agreement.
- **No login, audit trail or rate limiting.** Anyone with the link can use the demo's API quota.
- **Mixed-rate VAT invoices** (e.g. zero-rated food plus standard-rated goods) get a Check badge, a known false alarm.
- **Dates printed as dd/mm vs mm/dd** are read by the AI as UK format. If it gets one wrong and the dates stay plausible, no check catches it. The "Read as" quote is the clerk's safeguard.
- **Duplicate matching trades misses for false alarms.**
  - Invoice numbers ignore separators, so `12-3` and `1-23` from the same supplier match.
  - Same-amount monthly bills dated 30 days apart are flagged.
  - Vendors match on name, or on VAT number when one is printed. A supplier with no VAT number trading under two names won't match.
- **The approve API trusts what the page sends.** A direct API call could mark a field "high confidence" to clear an "AI was unsure" Check, or approve an invoice that was never uploaded. The arithmetic, missing-field and duplicate rules are still enforced on the server. A real deployment needs login, plus keeping the extraction on the server instead of round-tripping it through the browser.
- **Credit notes and zero-value invoices** are blocked with a Problem rather than processed.
- Line items can be edited but not added or deleted. No PO matching, no bank-detail change detection, no credit notes.
- **The AI's confidence score told us nothing in testing.** Every field came back "high", even handwriting and a crossed-out amount, so the arithmetic, date and duplicate checks do the real work (see [VERIFICATION.md](VERIFICATION.md)).
- **Gemini's free tier is flaky and rate-limited.** 2 of 16 test requests timed out at Google's end, and the daily quota can run out, so the clerk then sees an error and re-uploads.
- Extraction takes about 5 seconds per invoice with `gemini-3.5-flash`. Two runs over the 8 test invoices gave identical results.

## How I used AI tools

- **Claude Code (Claude Opus)** was my pair programmer: brainstorming the design, writing the plan, generating the code and tests, rendering the test invoices, and driving the page in a headless browser. I reviewed and ran every line. The tests were written before the code they test.
- **Gemini** is the extraction model inside the product.
- The test invoices are generated by code (`samples/make_samples.py`), so the expected values are known exactly. The verification log compares Gemini's output against them field by field.

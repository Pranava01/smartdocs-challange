# SmartDocs invoice challenge: Pranava Kovvuru

- **Live app:** _TBD (Render free tier: the first load after it has been idle takes about a minute)_
- **Demo video:** see [Demo](#demo) at the end
- **Full question list:** [QUESTIONS.md](QUESTIONS.md) · **Verification log:** [VERIFICATION.md](VERIFICATION.md) · **Flow diagram:** [docs/flow.html](docs/flow.html) (download and open in a browser)

## The problem, in my words

A city council's accounts team gets hundreds of supplier invoices a week as PDFs and scans, and staff retype them into the payment system. Retyping causes mistakes, and last month one invoice was paid twice.

They don't need a clever reader as much as one they can **trust**. A clerk has to be able to see, field by field, what's safe to approve and what needs a human look, and the tool must stop the same invoice from being paid twice. So the hard part isn't getting AI to read an invoice. It's making sure the AI can never be the thing that says "this is fine".

## Questions I asked (and the answers), and questions I'd still ask

I had no channel to the council for this challenge, so **none of my questions have answers yet**. Wherever an answer was missing, I made an assumption (next section) and built on it. These are the ones that would change the build most:

1. **How was last month's invoice paid twice?** The same file twice, a "reminder" copy, or the same invoice under a different number? This decides how loose duplicate matching should be.
2. **Can invoice data be sent to a third-party AI service (Google Gemini), and under what data-processing terms?** This decides whether the free tier is even allowed.
3. **Who approves, and is there a value threshold or a second approver?**
4. **Do suppliers bill the same amount every month?** If so, "same vendor, same total within 30 days" will raise false alarms.
5. **Can we read the payment system,** so we can check against what has actually been paid, not just what went through this tool?
6. **Can we have 20 real, redacted invoices?** Every test so far uses invoices I generated.

All 19 questions, each with the assumption I took, are in [QUESTIONS.md](QUESTIONS.md).

## Assumptions I made

- Invoices are in English, in GBP, with UK VAT rates of 0%, 5% or 20%.
- A single clerk approves. There's no value threshold or second approver.
- The tool doesn't connect to the payment system. It keeps its own record of the invoices it has approved, and uses that to catch duplicates.
- Duplicates are matched loosely on purpose: a false alarm costs a click, but a miss costs a payment.
- Demo data only. All test invoices are fictional, because Gemini's free tier may use uploads to improve Google's products.
- Uploads are a PDF, PNG or JPEG of 10 MB or less. Credit notes are out of scope.

## What I built and how to run it

A small web tool. A clerk uploads a supplier invoice (PDF, photo or scan), and Gemini reads the fields. Then **plain code decides what's safe to approve**. Every field gets a badge, OK, Check or Problem, with the reason, and duplicate invoices are caught before they're paid twice.

### How a clerk uses it

1. Drop an invoice on the page. It appears on the left, and the extracted fields appear on the right.
2. The banner says **Ready to approve**, **Needs review** or **Possible duplicate payment**.
3. Each field shows what was read, the text it was read from ("Read as: “£1,381.20”"), and a badge:
   - **OK:** passed every check.
   - **Check:** plausible, but compare it with the document (the AI was unsure, the VAT rate is unusual, a date is odd). Tick "I've checked this" to continue.
   - **Problem:** wrong or missing (the lines don't add up, subtotal + VAT ≠ total, a required field is missing, a duplicate). Approval stays locked until it's fixed.
4. Editing any field re-runs the checks immediately, without calling the AI again.
5. **Approve** saves the invoice so later copies are caught. A duplicate can only be approved with a written reason, which is stored.

### Design choices

- **AI reads, code judges.** Gemini only extracts. For each field it returns a normalised value, a confidence, and the exact text it read from. Every pass/fail decision is deterministic Python in [`app/checks.py`](app/checks.py), so the same invoice always gets the same verdict, and the rules can be read, tested and changed by a developer without prompt-tuning.
- **The prompt says "copy, never correct".** If a supplier's sums are wrong, we want to see the wrong numbers so the check catches them. If the AI quietly fixed them, the error would get paid.
- **Rules are enforced on the server, not just in the page.** `/api/approve` re-runs every check and refuses if anything is unresolved. A lock stops two simultaneous approvals of the same invoice from both getting through.
- **Duplicates are matched loosely on purpose.** The vendor matches on name (ignoring case, punctuation, "&" vs "and", and Ltd/Limited/PLC) or on VAT number. Invoice numbers ignore spaces, dashes, an "INV"/"Invoice No." prefix and leading zeros. Separately, the same vendor + same total within 30 days is flagged. A false alarm costs a click; a missed duplicate costs a payment.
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

### How to run it

Works on macOS, Linux and Windows. Commands are shown for macOS/Linux (bash) and Windows (PowerShell). Run them from the project folder. **Git Bash on Windows:** use the macOS/Linux commands but with `py` instead of `python3`, and `.venv/Scripts/` instead of `.venv/bin/`.

**You need:** Python 3.12 or newer (check with `python3 --version`, or `py --version` on Windows; get it from [python.org](https://www.python.org/downloads/)), git, and a free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

**1. Get the code**

```bash
git clone https://github.com/Pranava01/smartdocs-challange.git
cd smartdocs-challange
```

**2. Install**

```bash
python3 -m venv .venv                          # Windows: py -m venv .venv
.venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip install -r requirements.txt
```

**3. Add your Gemini key.** Copy the example file:

```bash
cp .env.example .env                           # Windows: copy .env.example .env
```

Open `.env` in any text editor (Windows: `notepad .env`) and put your key after the `=`:

```
GEMINI_API_KEY=your-key-here
```

`.env` is git-ignored, so the key is never committed. The app reads it on start-up.

**4. Run**

```bash
.venv/bin/uvicorn app.main:app --reload        # Windows: .venv\Scripts\uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 and drop in `samples/01_clean.pdf`. It should say **Ready to approve** within a few seconds. Then try `samples/04_bad_maths.pdf` (a Problem on line 3), or approve 01 and upload `samples/05_duplicate.pdf` (a possible duplicate). Press Ctrl+C to stop the server.

**5. Run the tests** (in a second terminal; no API key needed, Gemini is stubbed)

```bash
.venv/bin/pytest -q                            # Windows: .venv\Scripts\pytest -q
```

Expect `39 passed`.

#### Troubleshooting

| You see | Fix |
|---|---|
| `GEMINI_API_KEY is not set on the server` | Put the key in `.env` (step 3), then stop the server with Ctrl+C and start it again. |
| Same message on Windows, though the key is in `.env` | Windows may have saved the file as `.env.txt`. Run `dir` in the project folder: if you see `.env.txt`, rename it with `ren .env.txt .env`. |
| `429 RESOURCE_EXHAUSTED` | The free Gemini quota has run out. Wait, or use another key. |
| `503 UNAVAILABLE` / `504 DEADLINE_EXCEEDED` | Gemini is busy. Upload the file again. |
| `address already in use` | Another program is using port 8000. Add `--port 8001` and open http://127.0.0.1:8001. |
| pip install errors | Check that Python is 3.12 or newer. |
| "Possible duplicate" on something you're testing again | Expected: you approved it earlier. Stop the server, delete `invoices.db`, and start again for a clean history. |

#### Optional: regenerate the test invoices and re-run the verification

Uses the real API, about 16 calls. On Windows use `.venv\Scripts\` instead of `.venv/bin/`.

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python samples/make_samples.py   # macOS or Windows fonts; the handwritten sample looks different on Windows
.venv/bin/python scripts/verify.py         # writes samples/results.md
```

#### Deploy (Render free tier)

1. Push the repo to GitHub. Sign in at [render.com](https://render.com) with GitHub, choose **New > Blueprint**, and pick this repo. It reads `render.yaml`.
2. Set `GEMINI_API_KEY` when prompted.
3. Settings: `GEMINI_MODEL` (default `gemini-3.5-flash`; `gemini-3.8-flash` was overloaded in testing), `DB_PATH` (default `invoices.db`).

### Layout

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

### Known limits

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
- Line items can be edited but not added or deleted. No PO matching, no bank-detail change detection.
- **The AI's confidence score told us nothing in testing.** Every field came back "high", even handwriting and a crossed-out amount, so the arithmetic, date and duplicate checks do the real work (see [VERIFICATION.md](VERIFICATION.md)).
- **Gemini's free tier is flaky and rate-limited.** 2 of 16 test requests timed out at Google's end, and the daily quota can run out, so the clerk then sees an error and re-uploads.
- Extraction takes about 5 seconds per invoice with `gemini-3.5-flash`. Two runs over the 8 test invoices gave identical results.

## How I checked it works

- **8 test invoices with known answers.** They're generated by code ([`samples/make_samples.py`](samples/make_samples.py)), so every true value is known exactly:
  - clean
  - phone photo
  - fax
  - supplier maths error
  - re-sent duplicate
  - two pages with mixed VAT
  - handwritten with a crossed-out amount
  - hidden text trying to trick the AI
- **The real pipeline, run twice.** [`scripts/verify.py`](scripts/verify.py) sent every invoice to Gemini, ran the checks, and compared each field with the known answer.
  - All 13 reads that came back were **100% correct**, and every verdict was right.
  - The maths error, the duplicate and the hidden instruction were all handled.
  - 3 of the 16 requests failed on Google's side (two timeouts, one quota limit).
- **What it got wrong, or couldn't do:**
  - Gemini's confidence score was "high" for every field, even handwriting, so it's useless as a safety signal.
  - Mixed-rate VAT raises a false alarm.
  - `gemini-3.8-flash` was too overloaded to use.

  Details in [VERIFICATION.md](VERIFICATION.md).
- **39 automated tests** cover every check and approval rule, and the API's error paths. They run without an API key.
- **In a browser:** upload, edit, re-check, approve, and two clerks approving the same invoice at once. Testing by hand found a Reject button that stayed clickable after approving; it's fixed.
- **Independent review:** a separate AI reviewer read the whole codebase cold. It found that the database wasn't thread-safe, that credit notes could show "Ready to approve", and that some duplicates were missed. All three were fixed, each with a test that failed first.

## How I used AI tools

- **Claude Code (Claude Opus)** was my pair programmer. It helped with:
  - brainstorming the design and writing a plan
  - writing the code test-first
  - generating the test invoices
  - driving the page in a headless browser
- **A second AI agent** reviewed the finished code independently. Its findings are listed above.
- **Gemini** is the extraction model inside the product. I compared three Gemini models on speed and accuracy before choosing `gemini-3.5-flash`.
- **Where AI got it wrong:**
  - The first model choice was overloaded.
  - The invoice generator drew a correction over the wrong column.
  - A same-day duplicate gap was raised by a side agent, not caught by the first design.
  - I found the Reject-button bug by testing by hand.

  The rule I kept to: AI writes and reads, but the tests, known-answer invoices and checks in code decide whether it's right.

## What I'd do next with more time

1. **Test on 20+ real, redacted council invoices.** This is the biggest gap in the evidence.
2. **Make the duplicate check see the payment system,** and warn about copies that are uploaded but not yet approved.
3. **Add login (council SSO) and an audit trail** of who approved what, and keep the extracted data on the server, so the browser can't send altered trust signals.
4. **Use a persistent database and a paid, UK/EU-hosted model** (Vertex AI with a data-processing agreement), with a queue and retries for Gemini timeouts.
5. **Replace the useless confidence score** with two independent reads, flagging any field where they disagree.
6. **Check VAT per rate** (removing the mixed-rate false alarm), **match purchase orders**, and **flag changed supplier bank details**, a common fraud.
7. **Let the clerk add or delete line items.** Compare line values in the verification script, not just their count.

## Demo

_TBD: link to a 3–5 minute video._

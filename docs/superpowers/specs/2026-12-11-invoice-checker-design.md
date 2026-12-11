# Invoice checker — design

## Intent
A council accounts clerk uploads a supplier invoice (PDF or scan) and gets structured fields they can trust. Staff currently retype invoices; errors slip through and one invoice was paid twice. The tool must make "safe to approve" vs "needs a human look" obvious, and must catch duplicates.

## Goals
- Extract: vendor, vendor VAT number, invoice number, issue date, due date, currency, line items (description, quantity, unit price, line total), subtotal, VAT, total.
- Every field shows a badge: OK / Check / Problem, with the reason.
- Overall banner: "Ready to approve" or "Needs review".
- Catch duplicates against previously approved invoices.
- Deployed on free hosting; repo with README, QUESTIONS.md, VERIFICATION.md.

## Non-goals
Integration with the payment system, user accounts, multi-currency conversion, batch upload, non-English invoices.

## Anti-goals
- AI deciding trust. Gemini only reads; all pass/fail is deterministic code.
- A green banner on an invoice whose numbers don't add up.
- Leaking the Gemini key to the browser.

## Approaches considered
1. **FastAPI + one plain HTML page on Render (chosen).** Smallest moving parts; key stays server-side.
2. Next.js on Vercel: more framework for the same result.
3. Browser-only: exposes the API key. Rejected.

## Decided
- AI: Gemini API via `google-genai` (user has no Claude access). Model from env `GEMINI_MODEL`.
- Gemini returns per field: normalised `value` (amounts as plain decimals, dates ISO), `confidence` (high/medium/low), `quote` (text as printed).
- Checks (code), tolerance 0.01:
  - Required (vendor, invoice number, issue date, total) missing → Problem
  - qty × unit price ≠ line total → Problem on the line
  - sum of lines ≠ subtotal → Problem; no line items → Check
  - subtotal + VAT ≠ total → Problem
  - VAT not 0/5/20% of subtotal (±0.5pt) → Check
  - Date unparseable, due before issue, or issue in the future → Check
  - Confidence low, or value present without a quote → Check
  - Currency not GBP → Check
  - Duplicate among approved: same vendor + invoice number, or same vendor + total with issue dates within 30 days → Problem
- Approval: a Check field must be confirmed by the clerk; a non-duplicate Problem blocks approval; a duplicate can be approved only with a written reason. Enforced server-side.
- Clerk edits re-run checks without calling Gemini. Approval stores the record in SQLite.
- Upload: PDF/PNG/JPEG by magic bytes, ≤ 10 MB.

## Left to the builder
UI details, error copy, test-invoice generation method.

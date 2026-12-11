# Questions for the council, and what I assumed

These are the questions I'd ask the accounts team before building this for real. Where I couldn't get an answer, I made the assumption shown and built on it.

## The duplicate payment

| # | Question | What I assumed |
|---|---|---|
| 1 | How was last month's invoice paid twice? Was it the same document submitted twice, a supplier reminder or copy, or the same invoice under two numbers? | Any of these. The tool flags the same vendor + invoice number (ignoring case, spaces, "INV" prefixes and leading zeros), **or** the same vendor + total with issue dates within 30 days. |
| 2 | Is 30 days the right window for "same vendor, same amount"? Some suppliers bill the same amount every month (e.g. a cleaning contract). | 30 days, flagged as a *possible* duplicate. The clerk can still approve with a written reason, which is stored. |
| 3 | Can two clerks work on the same supplier's invoices at the same time? | Yes. A second approval of the same invoice is refused on the server. **Gap:** two copies that are uploaded but not yet approved both look clean until one is approved. Should the tool also warn about copies uploaded but not yet approved? |
| 4 | Is the payment system the record of what's been paid? Can we read from it? | No access. The tool keeps its own list of invoices approved through it, so it can't see invoices paid outside the tool. |

## What "safe to approve" means

| # | Question | What I assumed |
|---|---|---|
| 5 | Who approves: the clerk who keyed it, or a second person above a threshold? | A single clerk approves in this tool. No value thresholds or second approver. |
| 6 | Which fields does the payment system actually need? | Vendor, VAT number, invoice number, issue and due dates, currency, line items, subtotal, VAT, total. No PO number, cost centre or supplier bank details. |
| 7 | Do invoices quote a purchase order we should match against? | Not checked. PO matching would be the next most valuable check. |
| 8 | Do suppliers ever change their bank details on an invoice? (A common fraud.) | Bank details aren't extracted or compared. |
| 9 | What rounding do you accept between lines, VAT and total? | 1p tolerance. |

## The invoices themselves

| # | Question | What I assumed |
|---|---|---|
| 10 | What proportion are scans, photos or handwritten? Can we have 20 real (redacted) examples? | A mix. I generated 8 fictional test invoices covering clean, photo, fax, handwritten, multi-page, maths errors, a duplicate and a prompt-injection attempt. |
| 11 | Are all invoices in GBP and English? | Yes. Any other currency gets a Check badge. |
| 12 | Which VAT rates appear? Any mixed-rate invoices (e.g. catering, where food is zero-rated)? | 0%, 5% or 20% of the subtotal. A mixed-rate invoice gets a Check badge, which is a known false alarm. |
| 13 | Do you receive credit notes through the same route? | No. A credit note would probably confuse the total checks. |
| 14 | How big can an invoice be, and how many pages? | Up to 10 MB. Page count isn't limited. |

## Data, security and hosting

| # | Question | What I assumed |
|---|---|---|
| 15 | Can invoice data be sent to a third-party AI service (Google Gemini)? Under what data processing terms? | For this demo, yes, with **fictional invoices only**. On Gemini's free tier Google may use submitted content to improve its products, so real invoices would need a paid tier or Vertex AI with UK/EU data residency and a DPA. |
| 16 | How long should approved records and uploaded files be kept? | Uploaded files aren't stored, only extracted fields of approved invoices. The demo database resets when the host redeploys. |
| 17 | Who should be able to use the tool? Is there single sign-on? | No login (demo). Real use needs council SSO and an audit trail of who approved what. |
| 18 | Are there accessibility requirements (e.g. WCAG 2.2 AA)? | Built with labelled inputs, keyboard access and readable contrast, but not formally audited. |
| 19 | What volume should it handle at peak? | Hundreds a week: one at a time, about 10–30 seconds each. |

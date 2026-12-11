"""Deterministic checks on an extracted invoice. No AI here: this decides what the clerk can trust."""
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Callable

FIELDS = ["vendor", "vendor_vat_number", "invoice_number", "issue_date", "due_date",
          "currency", "subtotal", "vat", "total"]
REQUIRED = {"vendor", "invoice_number", "issue_date", "total"}
AMOUNTS = {"subtotal", "vat", "total"}
TOLERANCE = Decimal("0.01")
VAT_RATES = [Decimal("0"), Decimal("0.05"), Decimal("0.20")]
VAT_RATE_TOLERANCE = Decimal("0.005")
RANK = {"ok": 0, "check": 1, "problem": 2}
MAX_AMOUNT = Decimal("1e12")  # anything bigger is a misread, and keeps Decimal maths from overflowing


class _Bad(Exception):
    pass


def parse_amount(value):
    """'£1,234.50' -> Decimal('1234.50'); None -> None; garbage -> _Bad."""
    if value is None or str(value).strip() == "":
        return None
    s = str(value).replace("£", "").replace(",", "").replace(" ", "")
    try:
        d = Decimal(s)
    except InvalidOperation:
        raise _Bad
    if not d.is_finite() or abs(d) > MAX_AMOUNT:
        raise _Bad
    return d


def _val(field):
    v = (field or {}).get("value")
    return None if v is None or str(v).strip() == "" else v


def run_checks(inv: dict, find_duplicates: Callable[[dict], list], today: date) -> dict:
    fields = {k: {"status": "ok", "reasons": []} for k in FIELDS + ["line_items"]}
    lines = [{"status": "ok", "reasons": []} for _ in inv.get("line_items") or []]
    blocking = []  # non-duplicate problems: these lock approval

    def flag(entry, level, reason, label):
        if RANK[level] > RANK[entry["status"]]:
            entry["status"] = level
        entry["reasons"].append(reason)
        if level == "problem" and label is not None:
            blocking.append(f"{label}: {reason}")

    def mark(name, level, reason):
        flag(fields[name], level, reason, name)

    def trust(entry, field, label):
        if _val(field) is None:
            return
        if (field or {}).get("confidence") == "low":
            flag(entry, "check", "AI was unsure reading this", label)
        if not (field or {}).get("quote"):
            flag(entry, "check", "AI couldn't point to where it read this", label)

    # Presence and AI confidence
    for name in FIELDS:
        fld = inv.get(name)
        if name in REQUIRED and _val(fld) is None:
            mark(name, "problem", "Missing")
        trust(fields[name], fld, name)

    # Amounts
    amt = {}
    for name in AMOUNTS:
        try:
            amt[name] = parse_amount(_val(inv.get(name)))
        except _Bad:
            amt[name] = None
            mark(name, "problem", "Can't read this amount")
    bad_amount = {n for n in AMOUNTS if fields[n]["status"] == "problem" and "Can't read this amount" in fields[n]["reasons"]}

    # Line items
    line_totals = []
    items = inv.get("line_items") or []
    if not items:
        mark("line_items", "check", "No line items found")
    for i, item in enumerate(items):
        entry, label = lines[i], f"line {i + 1}"
        for part in ("description", "quantity", "unit_price", "line_total"):
            trust(entry, item.get(part), label)
        try:
            q, u, t = (parse_amount(_val(item.get(p))) for p in ("quantity", "unit_price", "line_total"))
        except _Bad:
            flag(entry, "problem", "Can't read a number on this line", label)
            line_totals.append(None)
            continue
        line_totals.append(t)
        if t is None:
            flag(entry, "check", "No line total", label)
        elif q is None or u is None:
            flag(entry, "check", "No quantity or unit price to check against", label)
        elif abs(q * u - t) > TOLERANCE:
            flag(entry, "problem", f"{q} × {u} = {q * u:.2f}, but line says {t:.2f}", label)

    sub, vat, total = amt["subtotal"], amt["vat"], amt["total"]
    if items:
        if None in line_totals:
            if "subtotal" not in bad_amount:
                mark("subtotal", "check", "Can't add up the lines: a line total is missing")
        else:
            lines_sum = sum(line_totals, Decimal(0))
            if sub is None:
                if "subtotal" not in bad_amount:
                    mark("subtotal", "check", f"Not shown; lines add to {lines_sum:.2f}")
                sub = lines_sum
            elif abs(lines_sum - sub) > TOLERANCE:
                mark("subtotal", "problem", f"Lines add to {lines_sum:.2f}, subtotal says {sub:.2f}")

    if vat is None and "vat" not in bad_amount:
        mark("vat", "check", "No VAT shown; treated as 0.00")
        vat = Decimal(0)

    if sub is not None and vat is not None and total is not None:
        if abs(sub + vat - total) > TOLERANCE:
            mark("total", "problem", f"Subtotal + VAT = {sub + vat:.2f}, total says {total:.2f}")
    elif total is not None and "total" not in bad_amount:
        mark("total", "check", "Can't verify: subtotal or VAT unreadable")

    if total is not None and total <= 0:
        mark("total", "problem", "Zero or negative total: credit notes are handled outside this tool")

    if sub and vat is not None and sub > 0:
        rate = vat / sub
        if not any(abs(rate - r) <= VAT_RATE_TOLERANCE for r in VAT_RATES):
            mark("vat", "check", f"VAT is {rate * 100:.1f}% of subtotal, not 0%, 5% or 20%")

    # Dates
    parsed = {}
    for name in ("issue_date", "due_date"):
        v = _val(inv.get(name))
        if v is None:
            continue
        try:
            parsed[name] = date.fromisoformat(str(v))
        except ValueError:
            mark(name, "check", f"'{v}' is not a valid date")
    if parsed.get("issue_date") and parsed["issue_date"] > today:
        mark("issue_date", "check", "Issue date is in the future")
    if parsed.get("issue_date") and parsed.get("due_date") and parsed["due_date"] < parsed["issue_date"]:
        mark("due_date", "check", "Due date is before the issue date")

    # Currency
    cur = _val(inv.get("currency"))
    if cur is None:
        mark("currency", "check", "Currency not shown")
    elif str(cur).strip().upper() != "GBP":
        mark("currency", "check", f"Currency is {cur}, not GBP")

    # Duplicates against approved invoices
    duplicates = find_duplicates(inv)
    for d in duplicates:
        reason = (f"Possible duplicate of approved invoice #{d.get('id')}"
                  f" ({d.get('vendor', '')} {d.get('invoice_number', '')}, total {d.get('total', '')},"
                  f" approved {d.get('approved_at', '')})")
        flag(fields["invoice_number"], "problem", reason, None)

    needs_confirm = [k for k, v in fields.items() if v["status"] == "check"]
    needs_confirm += [f"line:{i}" for i, v in enumerate(lines) if v["status"] == "check"]
    clean = not blocking and not duplicates and not needs_confirm
    return {"fields": fields, "lines": lines, "duplicates": duplicates, "blocking": blocking,
            "needs_confirm": needs_confirm, "overall": "ready" if clean else "review"}


def approval_error(report: dict, confirmed: set, reason) -> str | None:
    """None means the clerk may approve. Enforced server-side, the UI only mirrors it."""
    if report["blocking"]:
        return "Fix these first: " + "; ".join(report["blocking"])
    missing = [k for k in report["needs_confirm"] if k not in confirmed]
    if missing:
        return "Confirm you've checked: " + ", ".join(missing)
    if report["duplicates"] and not (reason or "").strip():
        return "This looks like a duplicate. Give a reason to approve it anyway, or reject it."
    return None

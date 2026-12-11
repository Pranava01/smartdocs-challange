from datetime import date

from app.checks import approval_error, run_checks

TODAY = date(2026, 12, 11)


def f(value, confidence="high", quote="__same__"):
    return {"value": value, "confidence": confidence, "quote": value if quote == "__same__" else quote}


def good():
    return {
        "vendor": f("Acme Supplies Ltd"),
        "vendor_vat_number": f("GB123456789"),
        "invoice_number": f("INV-0042"),
        "issue_date": f("2026-11-01"),
        "due_date": f("2026-12-01"),
        "currency": f("GBP"),
        "subtotal": f("50.00"),
        "vat": f("10.00"),
        "total": f("60.00"),
        "line_items": [
            {"description": f("Paper"), "quantity": f("2"), "unit_price": f("10.00"), "line_total": f("20.00")},
            {"description": f("Toner"), "quantity": f("1"), "unit_price": f("30.00"), "line_total": f("30.00")},
        ],
    }


def run(inv, dups=()):
    return run_checks(inv, lambda _inv: list(dups), TODAY)


def st(report, name):
    return report["fields"][name]["status"]


def test_clean_invoice_is_ready():
    r = run(good())
    assert r["overall"] == "ready"
    assert all(v["status"] == "ok" for v in r["fields"].values())
    assert all(line["status"] == "ok" for line in r["lines"])


def test_missing_total_is_problem():
    inv = good()
    inv["total"] = f(None, quote=None)
    r = run(inv)
    assert st(r, "total") == "problem"
    assert r["overall"] == "review"


def test_line_math_wrong():
    inv = good()
    inv["line_items"][0]["line_total"] = f("25.00")
    r = run(inv)
    assert r["lines"][0]["status"] == "problem"
    assert st(r, "subtotal") == "problem"


def test_total_mismatch():
    inv = good()
    inv["total"] = f("61.00")
    assert st(run(inv), "total") == "problem"


def test_odd_vat_rate():
    inv = good()
    inv["vat"] = f("7.00")
    inv["total"] = f("57.00")
    r = run(inv)
    assert st(r, "vat") == "check"
    assert st(r, "total") == "ok"


def test_due_before_issue():
    inv = good()
    inv["due_date"] = f("2026-10-01")
    assert st(run(inv), "due_date") == "check"


def test_future_issue_date():
    inv = good()
    inv["issue_date"] = f("2027-01-05")
    inv["due_date"] = f("2027-02-05")
    assert st(run(inv), "issue_date") == "check"


def test_bad_date_string():
    inv = good()
    inv["issue_date"] = f("31/02/2026")
    assert st(run(inv), "issue_date") == "check"


def test_low_confidence_is_check():
    inv = good()
    inv["vendor"] = f("Acme Supplies Ltd", confidence="low")
    assert st(run(inv), "vendor") == "check"


def test_value_without_quote_is_check():
    inv = good()
    inv["invoice_number"] = f("INV-0042", quote=None)
    assert st(run(inv), "invoice_number") == "check"


def test_non_gbp_is_check():
    inv = good()
    inv["currency"] = f("EUR")
    assert st(run(inv), "currency") == "check"


def test_unparseable_amount():
    inv = good()
    inv["total"] = f("£1,2O0")
    r = run(inv)
    assert st(r, "total") == "problem"


def test_amount_with_symbol_and_commas_parses():
    inv = good()
    inv["line_items"] = [{"description": f("Works"), "quantity": f("1"), "unit_price": f("£1,000.00"), "line_total": f("£1,000.00")}]
    inv["subtotal"] = f("£1,000.00")
    inv["vat"] = f("200.00")
    inv["total"] = f("£1,200.00")
    assert run(inv)["overall"] == "ready"


def test_null_quantity_line():
    inv = good()
    inv["line_items"][1]["quantity"] = f(None, quote=None)
    inv["line_items"][1]["unit_price"] = f(None, quote=None)
    r = run(inv)
    assert r["lines"][1]["status"] == "check"
    assert st(r, "subtotal") == "ok"


def test_no_line_items_is_check():
    inv = good()
    inv["line_items"] = []
    r = run(inv)
    assert st(r, "line_items") == "check"


def test_duplicate_is_problem():
    r = run(good(), dups=[{"id": 1}])
    assert st(r, "invoice_number") == "problem"
    assert len(r["duplicates"]) == 1


def test_approval_rules():
    inv = good()
    inv["vendor"] = f("Acme Supplies Ltd", confidence="low")
    r = run(inv)
    assert approval_error(r, set(), None)
    assert approval_error(r, {"vendor"}, None) is None

    inv = good()
    inv["total"] = f("61.00")
    assert approval_error(run(inv), {"total"}, "because") is not None

    r = run(good(), dups=[{"id": 1}])
    assert approval_error(r, set(), None)
    assert approval_error(r, set(), "   ")
    assert approval_error(r, set(), "Credit note issued, re-billed") is None


def test_credit_note_is_problem():
    inv = good()
    for li in inv["line_items"]:
        li["line_total"]["value"] = "-" + li["line_total"]["value"]
        li["unit_price"]["value"] = "-" + li["unit_price"]["value"]
    inv["subtotal"] = f("-50.00")
    inv["vat"] = f("-10.00")
    inv["total"] = f("-60.00")
    r = run(inv)
    assert st(r, "total") == "problem"
    assert approval_error(r, set(r["needs_confirm"]), "x") is not None


def test_zero_total_is_problem():
    inv = good()
    inv["line_items"] = []
    inv["subtotal"] = f("0.00")
    inv["vat"] = f("0.00")
    inv["total"] = f("0.00")
    assert st(run(inv), "total") == "problem"


def test_absurd_amount_does_not_crash():
    inv = good()
    inv["line_items"][0]["quantity"] = f("1e999999")
    inv["line_items"][0]["unit_price"] = f("1e999999")
    r = run(inv)
    assert r["lines"][0]["status"] == "problem"

from app import db


def inv(vendor="Acme Supplies Ltd", number="INV-0042", total="60.00", issue="2026-11-01"):
    v = lambda x: {"value": x, "confidence": "high", "quote": x}
    return {"vendor": v(vendor), "invoice_number": v(number), "total": v(total), "issue_date": v(issue)}


def test_same_number_different_format():
    c = db.connect(":memory:")
    db.save(c, inv(), None)
    found = db.find_duplicates(c, inv(vendor="ACME SUPPLIES LIMITED", number="inv 42", total="99.00"))
    assert len(found) == 1 and found[0]["invoice_number"] == "INV-0042"


def test_same_vendor_total_within_30_days():
    c = db.connect(":memory:")
    db.save(c, inv(), None)
    assert len(db.find_duplicates(c, inv(number="INV-0050", issue="2026-11-11"))) == 1
    assert db.find_duplicates(c, inv(number="INV-0050", issue="2026-12-16")) == []


def test_other_vendor_not_duplicate():
    c = db.connect(":memory:")
    db.save(c, inv(), None)
    assert db.find_duplicates(c, inv(vendor="Bolt Electrical")) == []


def test_save_returns_id_and_keeps_reason():
    c = db.connect(":memory:")
    i = db.save(c, inv(), "re-billed after credit note")
    assert i == 1
    assert c.execute("select override_reason from approved").fetchone()[0] == "re-billed after credit note"

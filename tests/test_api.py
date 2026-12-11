import copy

import pytest
from fastapi.testclient import TestClient

from app import main
from app.extract import ExtractError
from tests.test_checks import good

PDF = b"%PDF-1.7 fake"


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(main, "extract", lambda data, mime: copy.deepcopy(good()))
    with TestClient(main.app) as c:
        yield c


def up(c, data=PDF):
    return c.post("/api/extract", files={"file": ("inv.pdf", data, "application/pdf")})


def test_index(client):
    r = client.get("/")
    assert r.status_code == 200 and "<html" in r.text.lower()


def test_extract_returns_report(client):
    r = up(client)
    assert r.status_code == 200
    assert r.json()["report"]["overall"] == "ready"
    assert r.json()["invoice"]["vendor"]["value"] == "Acme Supplies Ltd"


def test_rejects_zip(client):
    assert up(client, b"PK\x03\x04zip").status_code == 400


def test_rejects_big(client):
    assert up(client, PDF + b"0" * (10 * 1024 * 1024)).status_code == 413


def test_gemini_failure_502(client, monkeypatch):
    def boom(*_):
        raise ExtractError("Gemini request failed: timeout")
    monkeypatch.setattr(main, "extract", boom)
    r = up(client)
    assert r.status_code == 502 and "timeout" in r.json()["detail"]


def test_check_reruns_on_edit(client):
    inv = good()
    inv["total"]["value"] = "99.00"
    r = client.post("/api/check", json={"invoice": inv})
    assert r.json()["report"]["fields"]["total"]["status"] == "problem"


def test_cleared_required_field_blocks_approve(client):
    inv = good()
    inv["vendor"] = {"value": "", "confidence": "high", "quote": None}
    r = client.post("/api/approve", json={"invoice": inv, "confirmed": [], "reason": None})
    assert r.status_code == 409


def test_approve_then_duplicate(client):
    inv = up(client).json()["invoice"]
    assert client.post("/api/approve", json={"invoice": inv, "confirmed": [], "reason": None}).status_code == 200
    again = up(client).json()["report"]
    assert again["fields"]["invoice_number"]["status"] == "problem"
    assert client.post("/api/approve", json={"invoice": inv, "confirmed": [], "reason": None}).status_code == 409
    assert client.post("/api/approve", json={"invoice": inv, "confirmed": [], "reason": "Re-issued after credit note"}).status_code == 200

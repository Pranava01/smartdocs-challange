import pytest

from app import extract


def test_sniff_pdf_png_jpeg():
    assert extract.sniff(b"%PDF-1.7 ...") == "application/pdf"
    assert extract.sniff(b"\x89PNG\r\n\x1a\n...") == "image/png"
    assert extract.sniff(b"\xff\xd8\xff\xe0...") == "image/jpeg"


def test_sniff_rejects_other():
    with pytest.raises(ValueError):
        extract.sniff(b"PK\x03\x04zip")


def test_extract_wraps_sdk_errors(monkeypatch):
    class Boom:
        class models:
            @staticmethod
            def generate_content(**_):
                raise RuntimeError("quota")
    monkeypatch.setattr(extract, "_client", lambda: Boom)
    with pytest.raises(extract.ExtractError):
        extract.extract(b"%PDF", "application/pdf")


def test_extract_rejects_non_json(monkeypatch):
    class Resp:
        text = "sorry, I can't"
    class C:
        class models:
            @staticmethod
            def generate_content(**_):
                return Resp
    monkeypatch.setattr(extract, "_client", lambda: C)
    with pytest.raises(extract.ExtractError):
        extract.extract(b"%PDF", "application/pdf")

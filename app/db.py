"""Approved invoices, kept so the next copy of one is caught as a duplicate."""
import re
import sqlite3
import threading
from datetime import date, datetime, timezone

from app.checks import _Bad, _val, parse_amount

DUPLICATE_WINDOW_DAYS = 30
_COMPANY_WORDS = {"ltd", "limited", "plc"}
_lock = threading.Lock()  # sqlite3 connections are not safe to share across threads unguarded


def vendor_key(name) -> str:
    words = re.findall(r"[a-z0-9]+", str(name or "").lower().replace("&", " and "))
    return "".join(w for w in words if w not in _COMPANY_WORDS)


def number_key(number) -> str:
    s = re.sub(r"[^A-Z0-9]", "", str(number or "").upper())
    s = re.sub(r"^(INVOICE|INV)(NUMBER|NO)?", "", s)
    return s.lstrip("0") or s


def vat_key(vat) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(vat or "").upper()).removeprefix("GB")


def _total_key(inv):
    try:
        t = parse_amount(_val(inv.get("total")))
    except _Bad:
        return None
    return None if t is None else f"{t:.2f}"


def _date(inv):
    try:
        return date.fromisoformat(str(_val(inv.get("issue_date"))))
    except ValueError:
        return None


def connect(path: str) -> sqlite3.Connection:
    # ponytail: one shared connection; fine for one small web worker, use a pool if it grows
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("""create table if not exists approved (
        id integer primary key, vendor_key text, number_key text, vendor text,
        invoice_number text, total text, issue_date text, approved_at text, override_reason text)""")
    try:
        conn.execute("alter table approved add column vat_key text")
    except sqlite3.OperationalError:
        pass  # already there
    return conn


def find_duplicates(conn, inv: dict) -> list[dict]:
    vk = vendor_key(_val(inv.get("vendor")))
    if not vk:
        return []
    nk, tk, issued = number_key(_val(inv.get("invoice_number"))), _total_key(inv), _date(inv)
    vat = vat_key(_val(inv.get("vendor_vat_number")))
    with _lock:
        rows = conn.execute("select * from approved where vendor_key = ? or (vat_key = ? and vat_key != '')",
                            (vk, vat)).fetchall()
    out = []
    for row in rows:
        same_number = bool(nk) and row["number_key"] == nk
        same_total = tk is not None and row["total"] == tk
        if same_total and not same_number:
            try:
                other = date.fromisoformat(row["issue_date"] or "")
            except ValueError:
                other = None
            # ponytail: missing dates count as "close"; a false alarm costs a click, a miss costs a payment
            same_total = issued is None or other is None or abs((issued - other).days) <= DUPLICATE_WINDOW_DAYS
        if same_number or same_total:
            out.append(dict(row))
    return out


def save(conn, inv: dict, reason) -> int:
    issued = _date(inv)
    with _lock:
        return _insert(conn, inv, issued, reason)


def _insert(conn, inv, issued, reason):
    cur = conn.execute(
        "insert into approved (vendor_key, number_key, vendor, invoice_number, total, issue_date, approved_at,"
        " override_reason, vat_key) values (?,?,?,?,?,?,?,?,?)",
        (vendor_key(_val(inv.get("vendor"))), number_key(_val(inv.get("invoice_number"))),
         _val(inv.get("vendor")), _val(inv.get("invoice_number")), _total_key(inv),
         issued.isoformat() if issued else None,
         datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), (reason or "").strip() or None,
         vat_key(_val(inv.get("vendor_vat_number")))))
    conn.commit()
    return cur.lastrowid

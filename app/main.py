import os
import threading
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import db
from app.checks import approval_error, run_checks
from app.extract import MAX_BYTES, ExtractError, Invoice, extract, sniff

STATIC = Path(__file__).parent / "static"
# ponytail: one global lock so two approvals of the same invoice can't both pass the duplicate check
_lock = threading.Lock()
state = {}


@asynccontextmanager
async def lifespan(_app):
    state["conn"] = db.connect(os.environ.get("DB_PATH", "invoices.db"))
    yield
    state["conn"].close()


app = FastAPI(title="Invoice checker", lifespan=lifespan)


def _report(inv: dict) -> dict:
    return run_checks(inv, lambda i: db.find_duplicates(state["conn"], i), date.today())


class CheckBody(BaseModel):
    invoice: Invoice


class ApproveBody(BaseModel):
    invoice: Invoice
    confirmed: list[str] = []
    reason: str | None = None


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/extract")
def api_extract(file: UploadFile = File(...)):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is over 10 MB")
    try:
        mime = sniff(data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    try:
        inv = extract(data, mime)
    except ExtractError as e:
        raise HTTPException(502, str(e))
    return {"invoice": inv, "report": _report(inv)}


@app.post("/api/check")
def api_check(body: CheckBody):
    return {"report": _report(body.invoice.model_dump())}


@app.post("/api/approve")
def api_approve(body: ApproveBody):
    inv = body.invoice.model_dump()
    with _lock:
        report = _report(inv)
        err = approval_error(report, set(body.confirmed), body.reason)
        if err:
            raise HTTPException(409, err)
        return {"id": db.save(state["conn"], inv, body.reason if report["duplicates"] else None)}

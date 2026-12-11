"""Run every sample through the real pipeline (Gemini + checks) and diff against samples/expected.json.

Run: .venv/bin/python scripts/verify.py [runs]   (needs GEMINI_API_KEY; default 2 runs to spot non-determinism)
Writes samples/results.md. Samples are "approved" into a throwaway DB in order, so 05 is checked against 01.
"""
import json
import os
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

from app import db  # noqa: E402
from app.checks import _Bad, parse_amount, run_checks  # noqa: E402
from app.extract import ExtractError, extract, sniff  # noqa: E402

AMOUNTS = {"subtotal", "vat", "total"}
PAUSE = 7  # seconds between calls; free tier allows ~10 requests a minute


def same(field, want, got):
    if want is None or got is None:
        return want == got
    if field in AMOUNTS:
        try:
            return parse_amount(got) == Decimal(want)
        except _Bad:
            return False
    return str(want).strip() == str(got).strip()


def main(runs: int):
    cases = json.loads((ROOT / "samples/expected.json").read_text())
    out = [f"# Verification run {date.today()} (model {os.environ.get('GEMINI_MODEL', 'gemini-3.5-flash')}, {runs} run(s) each)\n"]
    for run in range(runs):
        conn = db.connect(":memory:")
        out.append(f"\n## Run {run + 1}\n")
        for case in cases:
            data = (ROOT / "samples" / case["file"]).read_bytes()
            try:
                inv = extract(data, sniff(data))
            except ExtractError as e:
                out.append(f"\n### {case['file']}\nEXTRACT FAILED: {e}\n")
                continue
            finally:
                time.sleep(PAUSE)
            rep = run_checks(inv, lambda i: db.find_duplicates(conn, i), date.today())
            rows, wrong = [], 0
            for k, want in case["truth"].items():
                got = inv[k]["value"]
                ok = same(k, want, got)
                wrong += not ok
                rows.append(f"| {k} | {want} | {got} | {inv[k]['confidence']} | {rep['fields'][k]['status']} | {'' if ok else 'WRONG'} |")
            nl = len(inv["line_items"])
            exp = case["expect"]
            flags_ok = all((rep["lines"][int(k[5:])]["status"] if k.startswith("line:") and int(k[5:]) < nl
                            else rep["fields"].get(k, {}).get("status")) == v for k, v in exp.get("flags", {}).items())
            out.append(f"\n### {case['file']}\n{case['note']}\n")
            out.append(f"- Fields wrong: **{wrong}** / {len(case['truth'])}; line items: {nl} (expected {case['lines']})")
            out.append(f"- Overall: **{rep['overall']}** (expected {exp['overall']}); expected flags raised: {'yes' if flags_ok else '**NO**'}")
            if rep["blocking"] or rep["needs_confirm"]:
                out.append(f"- Problems: {rep['blocking'] or 'none'}; to check: {rep['needs_confirm'] or 'none'}")
            for i, li in enumerate(inv["line_items"]):
                if rep["lines"][i]["status"] != "ok":
                    out.append(f"  - line {i + 1} ({li['description']['value']}): {rep['lines'][i]['status']}: {'; '.join(rep['lines'][i]['reasons'])}")
            out.append("\n| field | expected | got | confidence | badge | |\n|---|---|---|---|---|---|")
            out.extend(rows)
            db.save(conn, inv, None)
            print("done", case["file"], file=sys.stderr)
    (ROOT / "samples/results.md").write_text("\n".join(out) + "\n")
    print("wrote samples/results.md", file=sys.stderr)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2)

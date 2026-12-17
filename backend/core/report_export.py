"""Rebuild exports only from server-calculated data and validated view selections."""
import csv
from html import escape
import io
import re

from core.content_validation import require
from core.governance import _hash


def selection(data):
    require(isinstance(data, dict) and set(data) == {"run", "format", "indices", "baseline"},
            "Choose a calculation and report format.")
    require(isinstance(data["run"], str) and re.fullmatch(r"[a-f0-9-]{36}", data["run"])
            and data["format"] in ("html", "csv"), "Invalid report.")
    indices, baseline = data["indices"], data["baseline"]
    require(isinstance(indices, list) and len(indices) <= 100
            and all(type(i) is int and 0 <= i < 100 for i in indices)
            and len(indices) == len(set(indices))
            and (baseline is None or type(baseline) is int and 0 <= baseline < 100),
            "Invalid chart selection.")
    return data


async def source(db, ctx, request, digest):
    row = await db.execution_audit.find_one({
        "execution_id": request["run"], "tenant_id": ctx["tenant_id"], "user_id": ctx["user_id"],
        "agent_id": ctx["asset_id"], "mode": ctx["mode"], "capability": "dataset.calculate",
        "resource.shadow": {"$ne": True}, "input_hash": digest, "outcome": "completed", "result_hash": {"$exists": True}})
    require(row, "Run the calculation again in this workspace.", 409)
    return row


def safe_cell(value):
    if isinstance(value, str) and re.match(r"^[\s\ufeff]*[=+@＝＋＠－-]|^[\t\r\n]", value):
        return "'" + value
    return value


def render(source_row, request, question, text, chart):
    require(source_row["result_hash"] == _hash([text, chart]), "Results changed. Calculate again.", 409)
    pts, ids, base = chart.get("points", []), request["indices"], request["baseline"]
    require(all(i < len(pts) for i in ids) and (base is None or base < len(pts))
            and (ids or (not pts and request["format"] == "html")), "No matching report selection.")
    ref = pts[base] if base is not None else None
    unit = chart.get("unit", "")
    diff_unit = "percentage points" if unit == "%" else unit
    meta = [source_row[k] for k in ("mode", "agent_id", "execution_id", "timestamp")]
    rows = []
    for i in ids:
        p = pts[i]
        rows.append([p["label"], p["value"], unit, p.get("detail",""), ref["label"] if ref else "",
                     round(p["value"]-ref["value"], 12) if ref else "", diff_unit if ref else ""])
    headers = ["Group","Value","Unit","Detail","Reference","Difference","Difference unit"]
    if request["format"] == "csv":
        out = io.StringIO(newline="")
        writer = csv.writer(out, quoting=csv.QUOTE_NONNUMERIC)
        writer.writerow(headers + ["Measure","Source","Question","Mode","Agent","Run","UTC"])
        for row in rows:
            writer.writerow(list(map(safe_cell, row + [chart["note"],text.splitlines()[-1],question,*meta])))
        return "\ufeff" + out.getvalue()
    doc = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
           '<meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; style-src &apos;unsafe-inline&apos;">',
           '<title>Argov analytics</title><style>body{max-width:800px;margin:auto;padding:18px;font:16px/1.5 system-ui;color:#182043;overflow-wrap:anywhere}h2{color:#5836c9}pre{white-space:pre-wrap;font:inherit}meter{width:100%}</style>',
           '<h2>Argov Studio · Analytics</h2><strong>'+escape(question)+'</strong>']
    if rows:
        low = min(0, *(p["value"] for p in pts))
        high = 100 if unit == "%" else max(0, *(p["value"] for p in pts))
        doc.append(f'<h3>{escape(chart["title"])}</h3><p>{escape(chart["note"])}</p>{len(ids)} of {len(pts)} shown')
        for row in rows:
            doc.append('<p>'+' · '.join(escape(str(x)) for x in row[:4] if x != ""))
            if ref:
                doc.append(f' · {row[5]:+.6g} {escape(diff_unit)} vs {escape(ref["label"])}')
            if low == 0 and high:
                doc.append(f'<meter min="0" max="{high}" value="{row[1]}"></meter>')
            doc.append('</p>')
    doc.append('<h3>Full calculation and source</h3><pre>'+escape(text)+'</pre><small>'+escape(" · ".join(meta))+'</small></html>')
    return "".join(doc)

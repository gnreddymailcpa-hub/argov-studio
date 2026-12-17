"""Deterministic questions over a single pinned source. No expression evaluation."""
import json
import re
from collections import Counter
from decimal import Decimal, InvalidOperation, localcontext
from statistics import median

from core.db import db
from core.content_validation import require
from core import datasets, postgres

HELP = ("Try How many rows in ADSL? Average AGE in ADSL, Count distinct USUBJID in ADAE, "
        "or Match ADSL and ADAE on USUBJID. Use exact sheet and column names.")


def number(value):
    try:
        n = Decimal(str(value))
    except InvalidOperation:
        n = None
    require(n is not None and n.is_finite() and abs(n.adjusted()) <= 100 and len(n.as_tuple().digits) <= 40,
            "Select a numeric column without mixed values.")
    return n


def arm_report(rows, chart, facts=None):
    """Shared display and denominator contract for workbook and PostgreSQL."""
    require(0 < len(rows) <= 20 and all(total >= 5 for _, total, _, _ in rows),
            "Each arm must have at least five subjects.")
    total = sum(row[1] for row in rows)
    affected = sum(row[2] for row in rows)
    records = sum(row[3] for row in rows)
    text = (f"{affected} of {total} subjects have at least one ADAE record ({100*affected/total:.2f}%). "
            f"{records} matching rows. {total-affected} subjects without events. "
            "Missing keys 0, duplicate ADSL keys 0, unmatched events 0.")
    if facts is not None:
        facts.update(arms=sorted(rows), total=total, affected=affected, records=records,
                     rates=[f"{100*k/n:.2f}" for _, n, k, _ in sorted(rows)],
                     overall=f"{100*affected/total:.2f}")
    points = []
    for arm, n, count, _ in sorted(rows):
        points.append(dict(label=arm, value=100*count/n, detail=f"{count} of {n}"))
        text += f"\n{arm} · {count} of {n} ({100*count/n:.2f}%)"
    if chart is not None:
        chart.update(title="Subjects with adverse events by arm", unit="%", points=points,
                     note="ADSL.ARM grouped by subject, matched on USUBJID to ADAE. All events included. Descriptive only.")
    return text + "\nADSL.USUBJID ↔ ADAE.USUBJID grouped by ADSL.ARM"


def resource(pin):
    return dict(dataset_id=pin["id"], version=pin["version"],
                source="postgres" if pin["id"].startswith("pg_") else "workbook")


def calculate(content, question, chart=None, facts=None):
    def series(title, unit, points, note):
        if chart is not None:
            chart.update(title=title, unit=unit, points=points, note=note)

    q = " ".join(question.strip().rstrip("?.").split()).casefold()
    sheets = {p["sheet"].casefold(): (p, rows) for p, rows in
              zip(content["profile"], json.loads(content["tables"]))}
    evidence = []

    def column(table, key):
        p, rows = table
        names = [c["name"] for c in p["columns"]]
        matches = [i for i, name in enumerate(names) if name.casefold() == key]
        require(len(matches) == 1, "Check the column name in "+p["sheet"]+".")
        i = matches[0]
        evidence.append(p["sheet"]+"."+names[i])
        return [r[i] for r in rows]

    if q in ("summary", "summarize the dataset", "what sheets are available"):
        series("Workbook overview", "rows",
               [dict(label=p["sheet"], value=len(rows), detail=f'{len(p["columns"])} columns')
                for p, rows in sheets.values()], "Row counts describe each sheet independently.")
        return "\n".join(f'{p["sheet"]} · {len(rows)} rows · {len(p["columns"])} columns'
                         for p, rows in sheets.values())
    match = re.fullmatch(r"match (.+?) and (.+?) on (.+)", q)
    events = re.fullmatch(r"how many (?:subjects|patients) had (?:adverse events|an adverse event|at least one adverse event)( by (?:treatment )?arm)?", q)
    by_arm = bool(events and events.group(1))
    clinical = events is not None
    if match or clinical:
        left, right, key = ("adsl", "adae", "usubjid") if clinical else match.groups()
        require(left in sheets and right in sheets and left != right, HELP)
        def keys(sheet):
            values = column(sheets[sheet], key)
            return Counter((type(v), v) for v in values if v is not None), values.count(None)
        a, ma = keys(left)
        b, mb = keys(right)
        common = a.keys() & b.keys()
        require(a and b, "No populated keys to compare.")
        if clinical:
            require(not ma and not mb and len(a) == sum(a.values()) and not (b.keys()-a.keys()),
                    "Check missing, duplicate or unmatched subject IDs before estimating a proportion.")
        result = (f"{len(common)} of {len(a)} distinct keys matched ({100*len(common)/len(a):.2f}%). "
                  f"{sum(b[k] for k in common)} matching rows on the right. "
                  f"Left only {len(a)-len(common)}, right only {len(b)-len(common)}. "
                  f"Missing keys excluded left {ma}, right {mb}. Exact matches by value and type.")
        if clinical:
            result = f"{len(common)} subjects have at least one ADAE record. All events included. " + result
        if not by_arm:
            series("Distinct key overlap", "keys",
                   [dict(label=label, value=n) for label, n in
                    [("Both sheets", len(common)), ("Left only", len(a)-len(common)), ("Right only", len(b)-len(common))]],
                   " ↔ ".join(evidence) + " · Missing keys excluded.")
        if by_arm:
            groups = {}
            ids = column(sheets[left], key)
            arms = column(sheets[left], "arm")
            for subject, arm in zip(ids, arms):
                require(isinstance(arm, str) and arm.isprintable() and len(arm) <= 80,
                        "Check missing or invalid ARM labels.")
                groups.setdefault(arm, []).append((type(subject), subject))
            rows = [(arm, len(group), sum(k in common for k in group), sum(b[k] for k in group))
                    for arm, group in groups.items()]
            return arm_report(rows, chart, facts)
        return result + "\n" + " ↔ ".join(evidence[:2])

    if q in ("how many patients", "how many subjects", "how many subjects are there"):
        q = "count distinct usubjid in adsl"
    q = re.sub(r"^what is (the )?", "", q)
    q = re.sub(r"^how many (rows|records|subjects|patients) (are there |are )?in ", r"count \1 in ", q)
    q = re.sub(r"^count (subjects|patients) in ", "count distinct usubjid in ", q)
    choices = [key for key in sheets if q.endswith(" in "+key)]
    require(len(choices) == 1, HELP)
    key = choices[0]
    p, rows = table = sheets[key]
    expr = q[:-len(key)-4]
    if expr in ("count rows", "count records", "row count"):
        return f'{len(rows)} rows · {p["sheet"]}'
    if expr == "missing values":
        points = [dict(label=c["name"], value=c["missing"]) for c in p["columns"]]
        series("Missing values by column", "missing", points, f'{p["sheet"]} · {len(rows)} rows')
        return f'{p["sheet"]} · {sum(pt["value"] for pt in points)} missing cells in {len(rows)} rows'
    m = re.fullmatch(r"(?:count )?(distinct|unique|missing|average|mean|median|sum|min|max|minimum|maximum|summary|count by) (?:of )?(.+)", expr)
    require(m, HELP)
    op, field = m.groups()
    values = column(table, field)
    valid = [v for v in values if v is not None]
    missing = len(values)-len(valid)
    if op == "missing":
        answer = str(missing)
    elif op in ("unique", "distinct"):
        answer = str(len({(type(v), v) for v in valid}))
    elif op == "count by":
        counts = Counter(map(str, valid))
        require(0 < len(counts) <= 20 and min(counts.values()) >= 5 and all(len(k)<=60 and k.isprintable() for k in counts),
                "Choose up to 20 short categories with at least five records each.")
        series("Category counts", "rows", [dict(label=k, value=n) for k,n in counts.most_common()],
               f"{evidence[0]} · {missing} missing rows excluded")
        answer = "\n".join(f"{k} · {n}" for k, n in counts.most_common())
    else:
        require(valid, "No numeric values available.")
        with localcontext() as ctx:
            ctx.prec = 260
            nums = list(map(number, valid))
            stats = dict(min=min(nums), max=max(nums), mean=sum(nums)/len(nums), median=median(nums), sum=sum(nums))
            op = {"average":"mean", "maximum":"max", "minimum":"min"}.get(op, op)
            answer = " · ".join(f"{k} {v:.10g}" for k,v in stats.items() if k == op or op == "summary")
            if facts is not None and op == "mean":
                facts.update(mean=f"{stats['mean']:.10g}", total=len(valid))
            if op == "summary":
                series("Numeric summary", "value", [dict(label=k, value=float(stats[k])) for k in ("min","median","mean","max")],
                       f"{evidence[0]} · {len(valid)} populated · {missing} missing · Sum excluded from chart")
    return f"{evidence[0]} · {op}\n{answer}\n{len(valid)} populated of {len(values)} rows · {missing} missing"


async def linked(scope, aid, snapshot, pin):
    if snapshot is None:
        ws = await db.workspaces.find_one({"workspace_id":scope, "saved":True}, {"version":1})
        row = await db.agents.find_one({"workspace_id":scope, "version":(ws or {}).get("version"),
                                        "config.agentId":aid}, {"config.datasetRefs":1}) if ws else None
        snapshot = (row or {}).get("config", {})
    require(pin in snapshot.get("datasetRefs", []), "Save this dataset link on the selected agent version first.", 409)


async def source(scope, aid, snapshot, pin, question):
    await linked(scope, aid, snapshot, pin)
    if pin["id"].startswith("pg_"):
        require(" ".join(question.split()).casefold().rstrip("?.") == postgres.QUESTION[:-1].casefold(),
                "This source supports one approved question. " + postgres.QUESTION)
        rows, label = await postgres.calculate(scope, aid, pin)
        return rows, label
    await datasets.check(scope, [pin], agent_id=aid)
    v = pin["version"]
    query = {"workspace_id":scope, "asset_type":"dataset", "asset_id":pin["id"],
             "operational_status":"active", "lifecycle_status":{"$ne":"deprecated"}}
    if not scope.startswith("person-"):
        query["approved_versions"] = v
    row = await db.assets.find_one(query, {"revisions":{"$slice":[v-1,1]}})
    require(row and row["revisions"] and row["revisions"][0]["number"] == v, "Dataset unavailable.", 409)
    content = row["revisions"][0]["content"]
    return content, f'{content["name"]} v{v}'


async def answer(scope, aid, snapshot, pin, question, chart=None):
    data, label = await source(scope, aid, snapshot, pin, question)
    result = arm_report(data, chart) if pin["id"].startswith("pg_") else calculate(data, question, chart)
    return result + "\nSource · " + label

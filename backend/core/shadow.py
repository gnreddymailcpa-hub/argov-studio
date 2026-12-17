"""Read-only, rule-based shadow policy. Only the server selects the checks."""
import json
import time
from collections import defaultdict
from decimal import Decimal, localcontext

from core import analytics, postgres
from core.content_validation import require
from core.governance import _hash

VERSION = 2
AGE = "Average AGE in ADSL"
ARMS = postgres.QUESTION
MAX_CHECKS = 5
SECONDS = 15
CHECKS = {
    "subjects": "Verify one ADSL row per subject to establish the denominator.",
    "events": "Match every ADAE event to a subject using USUBJID.",
    "repeats": "Repeated events found. Reconcile event rows and unique subjects separately.",
    "arms": "Recount subjects and events within each treatment arm.",
    "ages": "Check age coverage and calculate the mean across subjects.",
    "snapshot": "Verify the pinned aggregate against the approved snapshot totals.",
    "cells": "Check the arm sizes and suppression rules before calculating rates.",
    "compare": "Compare all counts and rounded results with the fixed calculation.",
}


def contract(question, pg):
    require(question == ARMS or (not pg and question == AGE),
            "Select one supported shadow question for this source.")
    return dict(shadow=True, planner_version=VERSION, metric="age" if question == AGE else "incidence",
                max_checks=MAX_CHECKS, seconds=SECONDS, max_replans=1)


def columns(data, name, *fields):
    sheets = [i for i, p in enumerate(data["profile"]) if p["sheet"].upper() == name]
    require(len(sheets) == 1, "Missing or ambiguous worksheet. Check the source.")
    i = sheets[0]
    names = [c["name"].upper() for c in data["profile"][i]["columns"]]
    require(all(names.count(f) == 1 for f in fields), "Missing or ambiguous column. Check the source.")
    indices = [names.index(f) for f in fields]
    return [tuple(row[k] for k in indices) for row in data["tables"][i]]


def subject_id(value):
    require(type(value) in (str, int, float) and str(value).strip(), "Missing or invalid subject ID.")
    return type(value), value


def incidence(rows, minimum):
    require(0 < len(rows) <= 20 and len({r[0] for r in rows}) == len(rows),
            "Ambiguous treatment groups.")
    for label, n, k, events in rows:
        require(isinstance(label, str) and label.isprintable() and label.strip() == label and
                0 < len(label) <= 80 and n >= 5 and min(k, n-k) >= minimum and events >= k and
                bool(k) == bool(events), "Insufficient evidence or suppressed group.", 409)
    total, affected, records = (sum(row[i] for row in rows) for i in (1, 2, 3))
    def rate(k, n):
        return f"{Decimal(k * 100) / n:.2f}"
    return dict(arms=sorted(rows), rates=[rate(k, n) for _, n, k, _ in sorted(rows)],
                total=total, affected=affected, records=records, overall=rate(affected, total))


def plan(data, question, profile, step):
    if profile is not None:
        step("snapshot")
        require(sum(r[1] for r in data) == profile["subjects"] and
                sum(r[3] for r in data) == profile["events"], "Snapshot totals changed.", 409)
        step("cells")
        return incidence(data, profile["min_cell"])

    step("subjects")
    workbook = {**data, "tables": json.loads(data["tables"])}
    subjects = {}
    for value, field in columns(workbook, "ADSL", "USUBJID", "AGE" if question == AGE else "ARM"):
        key = subject_id(value)
        require(key not in subjects, "Duplicate ADSL subject ID.")
        subjects[key] = field
    require(len(subjects) >= 5, "Insufficient subject evidence.")
    if question == AGE:
        step("ages")
        with localcontext() as context:
            context.prec = 260
            ages = [analytics.number(v) for v in subjects.values()]
            require(all(0 <= v <= 130 for v in ages), "Check the age units and range.")
            mean = sum(ages, Decimal(0)) / len(ages)
            return dict(total=len(ages), mean=f"{mean:.10g}")

    step("events")
    events = columns(workbook, "ADAE", "USUBJID")
    require(events, "No event evidence.")
    ids = [subject_id(value) for (value,) in events]
    unique = set(ids)
    require(unique <= subjects.keys(), "Unmatched event. Check the subject IDs.")
    if len(unique) == len(ids):
        matches = dict.fromkeys(ids, 1)
    else:
        # A one-to-one join would inflate the denominator. Replan once by subject.
        step("repeats")
        matches = defaultdict(int)
        for key in ids:
            matches[key] += 1
        require(sum(matches.values()) == len(events) and matches.keys() == unique,
                "Repeated events could not be reconciled.", 409)
    step("arms")
    grouped = defaultdict(list)
    for key, arm in subjects.items():
        grouped[arm].append(matches.get(key, 0))
    return incidence([(arm, len(counts), sum(map(bool, counts)), sum(counts))
                      for arm, counts in grouped.items()], 0)


def compare(data, question, profile, trace, deadline):
    contract(question, profile is not None)

    def step(code):
        require(time.monotonic() < deadline and len(trace) < MAX_CHECKS and code not in trace,
                "Shadow check limit reached. Ask a reviewer.", 409)
        trace.append(code)

    fixed = {}
    if profile is None:
        baseline = analytics.calculate(data, question, facts=fixed)
    else:
        baseline = analytics.arm_report(data, None, facts=fixed)
    candidate = plan(data, question, profile, step)
    step("compare")
    require(fixed == candidate, "Results disagree. Withheld for human review.", 409)
    n = candidate["total"]
    if question == AGE:
        draft = f"Mean AGE was {candidate['mean']} across {n} distinct ADSL subjects. All had an age recorded."
    else:
        k = candidate["affected"]
        draft = (f"{k} of {n} subjects ({candidate['overall']}%) had at least one event. "
                 f"{candidate['records']} event records contributed. Each subject counts once.")
        for (arm, size, count, _), rate in zip(candidate["arms"], candidate["rates"]):
            draft += f"\n{arm} · {count} of {size} ({rate}%)"
        if profile is not None:
            draft += "\nRates checked against the same approved SQL aggregates. No independent row recount."
    return dict(_outcome=_hash(candidate), baseline=baseline, draft=draft, checks=[CHECKS[c] for c in trace],
                status="matched", maxChecks=MAX_CHECKS, plannerVersion=VERSION)


def verify(review, question, pg, trace, attempts):
    """Enforce the end state before a grant is spent or a draft can leave the server."""
    expected = (["snapshot", "cells"] if pg else ["subjects", "ages"] if question == AGE
                else ["subjects", "events"] + (["repeats"] if "repeats" in trace else []) + ["arms"])
    require(trace == expected + ["compare"] and len(trace) <= MAX_CHECKS and
            attempts in ((1, 2) if pg else (1,)) and review.get("status") == "matched" and
            review.get("plannerVersion") == VERSION and
            review.get("checks") == [CHECKS[c] for c in trace] and
            all(isinstance(review.get(k), str) and review[k].strip() for k in ("draft", "baseline")),
            "Incomplete review. Ask a reviewer.", 409)
    if attempts == 2:
        return "timeout_retry"
    if "repeats" in trace:
        return "group_repeated_events"
    return "direct"

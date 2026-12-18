"""Read-only evidence inventory and paired operating-cost comparison. Never releases a build."""
import argparse
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path
import re
import sys

PILOT = Path(__file__).resolve().parents[1] / "pilot"
sys.path.insert(0, str(PILOT))
from check import verify  # noqa: E402

GATES = (
    "hosted_source_and_redeploy", "https_and_headers", "identity_mfa_and_recovery",
    "tenant_privacy_and_roles", "published_agent_and_data", "release_drift_and_rollback",
    "connector_isolation", "capacity_region_and_alerts", "backup_restore_and_failover",
    "physical_android", "independent_security", "pricing_and_contracts",
    "support_and_incidents", "blind_outcome_review", "payments_and_merchant_approval",
)
COSTS = ("inference", "database", "orchestration", "hosting", "support", "other")
FIELDS = {"accepted", "latency_ms", "review_seconds", "corrections"}
DESIGNS = ("fixed", "shadow")


def template(revision):
    return dict(revision=revision, environment="", implementer="", reviewer="",
                checks={gate:dict(status="PENDING", evidence_sha256="") for gate in GATES},
                comparison=None)


def integer(value, minimum=0):
    if type(value) is not int or not minimum <= value <= 10**12:
        raise ValueError("Expected a bounded non-negative integer.")
    return value


def money(value):
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def comparison(data):
    """All amounts in USD cents. Allocate the full period's costs including failed attempts."""
    if set(data) != {"hourly_cents", "costs_cents", "pairs"} or set(data["costs_cents"]) != set(DESIGNS):
        raise ValueError("Incomplete comparison.")
    rate = integer(data["hourly_cents"], 1)
    pairs = data["pairs"]
    if not isinstance(pairs, list) or not pairs or any(set(pair) != set(DESIGNS) for pair in pairs):
        raise ValueError("Pair both designs for each case.")
    results = {}
    for design in DESIGNS:
        costs = data["costs_cents"][design]
        if set(costs) != set(COSTS):
            raise ValueError("Include every allocated cost.")
        overhead = sum(integer(c) for c in costs.values())
        accepted = corrections = review = 0
        times = []
        for pair in pairs:
            row = pair[design]
            if set(row) != FIELDS or type(row["accepted"]) is not bool:
                raise ValueError("Invalid observation.")
            accepted += int(row["accepted"])
            review += integer(row["review_seconds"])
            corrections += integer(row["corrections"])
            times.append(integer(row["latency_ms"], 1))
        total = (Decimal(overhead) + Decimal(rate)*review/3600)/100
        results[design] = dict(attempts=len(times), accepted=accepted, corrections=corrections,
                               p95_ms=sorted(times)[(95*len(times)-1)//100],
                               reviewer_minutes=money(Decimal(review)/60), total_usd=money(total),
                               usd_per_accepted=money(total/accepted) if accepted else None)
    return results


def comparison_digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def assess(record, revision, evidence):
    if set(record) != set(template(revision)) or record["revision"] != revision:
        raise ValueError("The record must match the pinned application revision.")
    checks = record["checks"]
    if set(checks) != set(GATES):
        raise ValueError("Unexpected or missing gates.")
    blockers = []
    if not all(isinstance(record[k], str) and record[k].strip() for k in ("environment","implementer","reviewer")):
        blockers.append("review_metadata")
    elif record["reviewer"].strip().casefold() == record["implementer"].strip().casefold():
        blockers.append("independent_reviewer")
    for gate, item in checks.items():
        if set(item) != {"status","evidence_sha256"} or item["status"] not in ("PASS","FAIL","PENDING","BLOCKED"):
            raise ValueError("Invalid gate.")
        digest = item["evidence_sha256"]
        if item["status"] != "PASS" or not isinstance(digest,str) or not re.fullmatch("[a-f0-9]{64}",digest):
            blockers.append(gate)
            continue
        path = evidence/(gate+".json")
        if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            blockers.append(gate)
            continue
        proof = json.loads(path.read_text())
        if (not isinstance(proof,dict) or any(proof.get(k) != record[k] for k in ("revision","environment","reviewer"))
                or (gate == "blind_outcome_review" and
                    proof.get("comparison_sha256") != comparison_digest(record["comparison"]))
                or proof.get("gate") != gate or proof.get("status") != "PASS"
                or not isinstance(proof.get("reference"),str) or not proof["reference"].strip()):
            blockers.append(gate)
    metrics = comparison(record["comparison"]) if record["comparison"] is not None else None
    if not metrics or not all(v["accepted"] for v in metrics.values()):
        blockers.append("measured_outcomes")
    return dict(revision=revision, decision="HOLD" if blockers else "READY_FOR_HUMAN_REVIEW",
                blockers=sorted(blockers), comparison=metrics, release_authorized=False)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("record", nargs="?", type=Path)
    cli.add_argument("--template",action="store_true")
    cli.add_argument("--root",type=Path,default=PILOT.parents[1])
    args = cli.parse_args()
    manifest = json.loads((PILOT/"source.json").read_text())
    revision = manifest["revision"]
    if args.template:
        print(json.dumps(template(revision),indent=2))
        return 0
    if verify(args.root,manifest["files"]):
        print("HOLD — application source mismatch")
        return 1
    try:
        record = json.loads(args.record.read_text()) if args.record else template(revision)
        result = assess(record,revision,args.record.parent if args.record else PILOT)
    except (ValueError, TypeError, KeyError, AttributeError, OSError):
        print("HOLD — missing, malformed or mismatched evidence")
        return 1
    print(json.dumps(result,indent=2))
    return 2 if result["blockers"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

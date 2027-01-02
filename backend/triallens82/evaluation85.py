"""Two fixed, paid preview checks. No study input, general inference or self-approval."""
import json
import os

from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from core import models, releases
from core.db import Audit, new_id, now_iso
from triallens82 import policy_package83 as policies
from triallens82.managed_model import managed_profile_allowed

CASES = (("quality", "safety"), ("quality", "serious_events"))
OPTIONAL = ("population",)
PROMPT = "2fb943502277e63e45e603f4cd47eee74dd4ebc54284133aa1fbb732dd651302"
EVALUATOR = "TrialLens85F-plan-conformance-v1"
INTENT = "Plan bounded descriptive investigations on synthetic clinical workbooks; deterministic tools compute results; human review required"


def check(ok, detail="Evaluation evidence missing or stale"):
    if not ok:
        raise HTTPException(409, detail)


def enabled():
    return (os.getenv("APP_ENV") == "staging" and os.getenv("STUDIO82D_MANAGEMENT_ENABLED") == "preview"
            and os.getenv("STUDIO85F_EVALUATION") == "preview"
            and not os.getenv("STUDIO82_ENABLED") and not os.getenv("STUDIO82D_RELEASE_APPROVED")
            and os.getenv("STUDIO82D_RECOVERY_VERIFIED") == "yes"
            and os.getenv("STUDIO82_BILLING_APPROVED") == "yes"
            and os.getenv("STUDIO82_MODEL_LIMIT") == "4")


async def candidate(db, oid, aid, pins, *, approving=False):
    from routes.stage82_service import Runtime
    cfg = dict(ORG_ID=oid, AGENT_ID=aid, SERVICE_USER_ID=pins["SERVICE"], MODEL_LIMIT="4",
               MODEL_PROFILE=policies.PROFILE, MODEL_ID="gpt-5.4-mini", PROMPT_SHA256=PROMPT)
    check(len(set(pins.values())) == 3 and os.getenv("STUDIO82_MODEL_LIMIT") == "4")
    rt = Runtime(cfg, new_id(), db)
    await rt._prepare(evaluation=True, approving=approving)
    check(rt.route["fingerprint"] == policies.FINGERPRINT and rt.route["agents"] == [aid]
          and 0 < rt.cap_nanousd <= 1_000_000_000)
    view = await releases.view(rt.scope, pins["OWNER"], database=db)
    check(any(p["fingerprint"] == policies.FINGERPRINT for p in view["profiles"])
          and any(a["pin"] == rt.pin for a in view["agents"]))
    rows = await db.governance_policies.find({"tenant_id": rt.scope}, {"_id": 0}).to_list(16)
    check(len(rows) == 15 and {r["conditions"]["capability"]: r["effect"] for r in rows} == policies.EXPECTED
          and all(r["enabled"] and r["version"] == 2 and r["stage82_requester"] == pins["OWNER"]
                  and r["stage82_reviewer"] == pins["REVIEWER"] for r in rows))
    binding = dict(scope=rt.scope, pin=models.digest(rt.pin), routeRevision=rt.route["revision"],
                   profile=policies.FINGERPRINT, prompt=PROMPT, identities=pins, cap=rt.cap_nanousd,
                   policies=models.digest(sorted(rows, key=lambda r: r["policy_id"])),
                   evaluator=EVALUATOR, cases=CASES, optional=OPTIONAL)
    return rt, models.digest(binding)


def key(oid):
    return "stage85f:evaluation:" + oid


async def read(db, oid):
    row = await db.platform_settings.find_one({"key": key(oid)})
    return row["value"] if row else {}


def criteria_digest(row):
    return models.digest({k: row[k] for k in ("binding", "threshold", "reviewer", "time", "reason")})


async def verify_criteria(db, scope, aid, row):
    check(await db.audit_log.find_one({"scope": scope, "actor": row["reviewer"],
          "action": "evaluation_criteria", "subject": aid, "detail": criteria_digest(row)}),
          "Evaluation criteria do not match the independent review")


async def dispatch(rt, evaluation, body):
    # Called only after authorization, budget reservation and durable dispatch marking.
    index, token, binding = evaluation
    row = await read(rt.database, rt.cfg["ORG_ID"])
    check(enabled() and row.get("binding") == binding and row.get("running") == token
          and index == len(row["results"]) and index in (0, 1))
    check(body == rt.plan_body(list(CASES[index]), OPTIONAL)
          and rt.route["fingerprint"] == policies.FINGERPRINT)
    from triallens82.protocol import digest
    check(digest(rt.pub["instructions"].encode()) == PROMPT)
    current = await releases.read(rt.scope, database=rt.database)
    control = current.get("release", {})
    check(not control.get("active") and not control.get("pending") and not control.get("blocked")
          and current["value"]["revision"] == rt.route["revision"])
    profile = next(p for p in json.loads(os.environ["ARGOV_MODELS"])
                   if models.digest(p) == policies.FINGERPRINT)
    check(managed_profile_allowed(rt.scope, profile, os.environ))
    return await models._post(profile, [{"role": "system", "content": body["instructions"]},
                                        {"role": "user", "content": body["input"]}], [], True)


async def command(db, oid, aid, pins, actor, data, reason):
    check(enabled() and len(reason.strip()) >= 3, "Evaluation disabled or reason missing")
    reviewer = actor == pins["REVIEWER"]
    if reviewer:
        check(set(data) == {"threshold"} and type(data["threshold"]) is int and 1 <= data["threshold"] <= 100)
    else:
        check(actor == pins["OWNER"] and set(data) == {"case", "confirm", "binding"}
              and type(data["case"]) is int and data["case"] in (1, 2) and data["confirm"] is True)
    rt, binding = await candidate(db, oid, aid, pins)
    collection = db.platform_settings
    if reviewer:
        value = dict(binding=binding, threshold=data["threshold"], reviewer=actor, time=now_iso(),
                     reason=reason, results=[], running=None)
        try:
            await collection.insert_one({"key": key(oid), "value": value})
        except DuplicateKeyError:
            raise HTTPException(409, "Evaluation criteria already locked") from None
        await Audit.log(rt.scope, actor, "evaluation_criteria", criteria_digest(value), subject=aid, database=db)
        return
    row = await read(db, oid)
    check(row.get("binding") and row["binding"] == binding)
    await verify_criteria(db, rt.scope, aid, row)
    i = data["case"] - 1
    check(row.get("binding") == binding == data["binding"] and row["reviewer"] == pins["REVIEWER"]
          and not row["running"] and len(row["results"]) == i
          and all(r["passed"] for r in row["results"]), "Refresh evaluation state before continuing")
    attempts = await db.stage82_budget.find_one({"_id": "stage82:" + rt.scope})
    check((attempts or {}).get("attempts", 0) == i, "Attempt counter requires reconciliation")
    token = rt.correlation
    claim = await collection.update_one({"key": key(oid), "value": row},
                                        {"$set": {"value.running": token}})
    check(claim.modified_count == 1, "Case already claimed")
    record = dict(case=i+1, owner=actor, correlation=token, time=now_iso(), passed=False, reason=reason)
    await Audit.log(rt.scope, actor, "evaluation_started", token, subject=aid, database=db)
    tasks = list(CASES[i])
    try:
        result = await rt.invoke("triallens.plan", {"tasks": tasks, "optional": list(OPTIONAL),
                                 "evaluation": token},
                                 lambda ctx: rt._metered_plan(ctx, tasks, OPTIONAL, evaluation=(i, token, binding)))
        record.update(configured_model=result["configured_model"], provider_model=result["model"],
                      plan=result["plan"], receipt=result["response_id"], usage=result["usage_event_id"],
                      tokens=result["total_tokens"], audit=rt.trace[-1]["attempt_id"])
        usage = await verify_row(rt, record, i)
        record.update(passed=True, cost_nanousd=usage["cost"], charge_nanousd=usage["charge"])
    except Exception as exc:
        if str(exc) == "INVALID_MODEL_PLAN":
            record["failure"] = "INVALID_MODEL_PLAN"
        # Never retry an uncertain dispatch or score transport failures as model quality.
        record.update(status="withheld", audit=rt.trace[-1]["attempt_id"] if rt.trace else None)
    await Audit.log(rt.scope, actor, "evaluation_result", models.digest(record), subject=aid, database=db)
    saved = await collection.update_one({"key": key(oid), "value.running": token},
        {"$push": {"value.results": record}, "$set": {"value.running": None}})
    check(saved.modified_count == 1 and record["passed"], "Case withheld. Review audit and meter before proceeding.")


async def verify_row(rt, record, i):
    from routes.stage82_service import compatible_response_model
    from triallens82.safety83 import plan_ids
    check(record.get("configured_model") == rt.route["model"] and
          compatible_response_model(rt.route["model"], record.get("provider_model")))
    db = rt.database
    plan_ids({"plan": record["plan"]}, list(CASES[i]), OPTIONAL)
    check(record["case"] == i+1 and record["receipt"] and record["usage"])
    usage = await db.usage_events.find_one({"event_id": record["usage"], "scope": rt.scope,
                                            "state": "Completed"})
    check(usage and usage.get("model") == "openai:gpt-5.4-mini" and usage["input"] + usage["output"] == record["tokens"] and usage["output"] > 0)
    check(await db.execution_audit.find_one({
        "event_id": record["audit"], "tenant_id": rt.scope, "agent_id": rt.cfg["AGENT_ID"],
        "stage82_correlation": record["correlation"], "tool_name": "triallens.plan",
        "model": "openai:gpt-5.4-mini", "outcome": "completed", "meter_state": "Completed",
        "provider_model": record["provider_model"],
        "provider_receipt": record["receipt"], "usage_event_id": record["usage"],
        "cost_nanousd": usage["cost"], "charge_nanousd": usage["charge"]}))
    return usage


def evidence(row):
    rows = row.get("results", [])
    if row.get("running") or len(rows) != len(CASES):
        return None
    # Binary conformance on each complete case. A failure cannot be averaged away.
    passed = sum(r.get("passed") is True for r in rows)
    if passed != len(CASES) or len({r["receipt"] for r in rows}) != len(CASES):
        return None
    return dict(category="generative", intendedUse=INTENT, evaluator=EVALUATOR,
                cohort="synthetic85f-"+models.digest(row), baseline={"score": 100 * passed // len(CASES)}, threshold=row["threshold"])


async def summary(db, oid):
    row = await read(db, oid)
    return dict(enabled=enabled(), criteria=row, evidence=evidence(row))


async def require_evidence(db, oid, aid, pins, item):
    if item.action == "reject":
        return
    rt, binding = await candidate(db, oid, aid, pins, approving=item.action == "approve")
    row = await read(db, oid)
    expected = evidence(row)
    check(expected and row["binding"] == binding and row["reviewer"] == pins["REVIEWER"])
    await verify_criteria(db, rt.scope, aid, row)
    for field in ("receipt", "usage", "correlation", "audit"):
        check(len({r[field] for r in row["results"]}) == 2)
    for i, r in enumerate(row["results"]):
        check(r["owner"] == pins["OWNER"] and await db.audit_log.find_one({
            "scope": rt.scope, "actor": pins["OWNER"], "action": "evaluation_result",
            "subject": aid, "detail": models.digest(r)}))
        usage = await verify_row(rt, r, i)
        check(r["cost_nanousd"] == usage["cost"] and r["charge_nanousd"] == usage["charge"])
    if item.action == "propose":
        check(item.profile == policies.FINGERPRINT and item.pins == [models.digest(rt.pin)])
        values = item.model_dump()
    else:
        control = (await releases.read(rt.scope, database=db)).get("release", {})
        pending = control.get("pending")
        check(pending and pending["requester"] == pins["OWNER"] and pending["kind"] == "propose")
        values = pending["candidate"]
        check(values["profile"]["fingerprint"] == policies.FINGERPRINT and values["pins"] == [rt.pin])
    expected["baseline"].update(calibration=None, groups=[])
    check(all(values.get(k) == v for k, v in expected.items()), "Release values differ from measured evidence")

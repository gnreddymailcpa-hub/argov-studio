"""Atomic independent review for the fixed TrialLens championship policy set."""
import hashlib
import json
import os
import uuid

from fastapi import HTTPException
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern

from core.actions import TRIALLENS82_TOOLS
from core.db import new_id, now_iso
from triallens82.championship_recovery import budget_nanousd

PROFILE = "triallens82-gpt54mini"
FINGERPRINT = "dc44325357509791efe011149076d3c9a9b983dbf1ef24bb5512aa5c166359be"
PROTECTED = "triallens.protected_action"
EXPECTED = {name: "DENY" if name == PROTECTED else "MONITOR" for name in TRIALLENS82_TOOLS}
FIELDS = {"policy_id", "tenant_id", "name", "effect", "conditions", "priority", "enabled",
          "version", "created_by", "created_at", "stage82_requester", "stage82_reason"}


def check(ok, message):
    if not ok:
        raise HTTPException(409, message)


def describe(oid, aid, pins, reviewer, account, asset, rule, billing, rows, published_hash):
    """Hash the entire reviewed set, including exact IDs, versions, restrictions and reasons."""
    owner = pins["OWNER"]
    check(reviewer.user_id == pins["REVIEWER"] and reviewer.user_id != owner,
          "Independent reviewer required")
    check(account and account.get("role") == "Owner" and not account.get("suspended")
          and account.get("email") and account["email"].casefold() != reviewer.email.casefold(),
          "A separate active Owner is required")
    check(asset and asset.get("asset_id") == aid and asset.get("lifecycle_status") == "published"
          and asset.get("published_version") and asset["published_version"] == asset.get("version")
          and asset.get("published_hash") == published_hash and not asset.get("republish_required"),
          "Publish the approved TrialLens draft first")
    check(rule and rule.get("id") == PROFILE and rule.get("agents") == [aid]
          and rule.get("fingerprint") == FINGERPRINT, "Check the approved model route")
    check(billing and billing.get("approved_by") == owner and billing.get("attempt_limit") == 4
          and os.getenv("STUDIO82_MODEL_LIMIT") == "4"
          and billing.get("cap_nanousd") == budget_nanousd(os.environ)
          and 0 < billing["cap_nanousd"] <= 1_000_000_000
          and billing.get("cap_usd") == billing["cap_nanousd"] / 1_000_000_000,
          "Check the Owner-approved budget")
    check(len(rows) == len(EXPECTED) == 15 and PROTECTED in EXPECTED,
          "Exactly 15 pending proposals are required")
    seen = set()
    for row in rows:
        cap = row.get("conditions", {}).get("capability")
        check(isinstance(cap, str) and cap in EXPECTED and cap not in seen
              and set(row) == FIELDS and row["conditions"] == {"capability": cap, "role": "Editor"}
              and row["effect"] == EXPECTED[cap] and row["tenant_id"] == "org-" + oid
              and row["priority"] == 100 and row["name"] == cap and row["version"] == 1
              and row["enabled"] is False and row["stage82_requester"] == owner
              and row["created_by"] == account["email"] and row["stage82_reason"].strip(),
              "A policy is changed, duplicated, previously decided or outside the approved scope")
        seen.add(cap)
        try:
            check(str(uuid.UUID(row["policy_id"])) == row["policy_id"], "Invalid policy ID")
        except (TypeError, ValueError, AttributeError):
            raise HTTPException(409, "Invalid policy ID") from None
    check(len({p["policy_id"] for p in rows}) == 15, "Duplicate policy ID")
    package = dict(organization=oid, agent=aid, version=asset["published_version"],
                   published_hash=published_hash, reviewer=reviewer.user_id, owner=owner,
                   route=rule, budget=billing, policies=sorted(rows, key=lambda p: p["name"]))
    raw = json.dumps(package, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


async def decide(database, oid, aid, pins, ident, data, reason, published_hash):
    if ident.user_id != pins["REVIEWER"] or ident.user_id == pins["OWNER"]:
        raise HTTPException(403, "Independent reviewer required")
    if (set(data) != {"digest", "decision", "confirmed"} or data["confirmed"] is not True
            or data["decision"] not in ("approve", "reject") or not isinstance(data["digest"], str)
            or not 3 <= len(reason.strip()) <= 240):
        raise HTTPException(400, "Confirm the reviewed package with a reason")
    scope = "org-" + oid
    approved = data["decision"] == "approve"
    # No non-transactional fallback. Reconcile ambiguous commits by inspecting state.
    async with await database.client.start_session() as session:
        async with session.start_transaction(read_concern=ReadConcern("snapshot"),
                                             write_concern=WriteConcern("majority")):
            async def read(collection, criteria):
                return await collection.find_one(criteria, {"_id": 0}, session=session)

            org = await read(database.organizations, {"org_id": oid})
            check(org and not org.get("suspended") and org.get("created_by") == pins["OWNER"],
                  "Organisation changed")
            member = await read(database.memberships, {"org_id": oid, "user_id": ident.user_id})
            check(member and member.get("role") == "Owner" and not member.get("suspended")
                  and member.get("email") == ident.email, "Reviewer membership changed")
            account = await read(database.memberships, {"org_id": oid, "user_id": pins["OWNER"]})
            asset = await read(database.assets, {"workspace_id": scope, "asset_id": aid})
            route = await read(database.platform_settings, {"key": "models:" + scope})
            bill = await read(database.platform_settings, {"key": "stage82d:billing"})
            rows = await database.governance_policies.find(
                {"tenant_id": scope}, {"_id": 0}, session=session).to_list(16)
            digest = describe(oid, aid, pins, ident, account, asset, (route or {}).get("value"),
                              (bill or {}).get("value"), rows, published_hash)
            check(data["digest"] == digest, "Package changed. Refresh and review again.")
            stamp = now_iso()
            audit = []
            for row in rows:
                audit.append(dict(event_id=new_id(), time=stamp, scope=scope, subject=aid,
                                  action="stage82d_policy_review", actor=ident.email, detail=reason.strip(),
                                  reviewer_id=ident.user_id, requester_id=pins["OWNER"], package_id=digest,
                                  policy_id=row["policy_id"], capability=row["name"], effect=row["effect"],
                                  decision=data["decision"], from_version=1, to_version=2,
                                  agent_version=asset["published_version"]))
            result = await database.governance_policies.update_many(
                {"tenant_id": scope, "policy_id": {"$in": [r["policy_id"] for r in rows]},
                 "stage82_requester": pins["OWNER"], "enabled": False, "version": 1,
                 "stage82_reviewer": {"$exists": False}},
                {"$set": {"enabled": approved, "stage82_reviewer": ident.user_id,
                          "stage82_review_reason": reason.strip(), "stage82_reviewed_at": stamp,
                          "stage83_package": digest}, "$inc": {"version": 1}}, session=session)
            check(result.modified_count == 15, "Concurrent change. Refresh and review again.")
            saved = await database.audit_log.insert_many(audit, session=session)
            check(len(saved.inserted_ids) == 15, "Incomplete policy audit")
    return {"status": "saved", "action": "policy_package", "package_id": digest,
            "decision": data["decision"], "count": 15}

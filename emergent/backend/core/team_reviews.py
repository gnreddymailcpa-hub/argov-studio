"""Independent review of an immutable synthesis. No external actions or execution grants."""
from datetime import datetime, timedelta, timezone

from core import governance
from core.authz import eligible_approvers
from core.content_validation import require
from core.db import new_id, now_iso


async def check(scope, role, ident, team, agents):
    require(scope.startswith("org-") and role in ("Owner", "Editor"), "Choose an organization.", 403)
    require(await eligible_approvers(scope, ident.user_id, allow_fallback=False),
            "A different active Owner is required for team review.", 403)
    members = team.get("members")
    require(isinstance(members, list) and 1 <= len(members) <= 8, "Choose one to eight specialists.")
    seen = set()
    for slot in [team.get("manager"), *members, team.get("reviewer")]:
        aid = slot.get("agentId") if isinstance(slot, dict) else None
        require(isinstance(aid, str) and aid in agents, "Assign a saved agent to every role.", 409)
        if aid in seen:
            continue
        seen.add(aid)
        ctx = dict(tenant_id=scope, workspace_id=scope, user_id=ident.user_id, email=ident.email,
                   role=role, kind="Team", asset_id=aid, mode="draft", tools_offered=[])
        decision, _ = await governance.evaluate(ctx, consume=False, check_only=True)
        require(decision.effect != "DENY", "A team agent is unavailable under current policy.", 403)


async def submit(db, scope, ident, team, result, version, origin=None):
    text = result["text"]
    require(isinstance(text, str) and 0 < len(text.strip()) <= 20000, "Team synthesis unavailable or too long.", 409)
    record = dict(id=new_id(), scope=scope, team=str(team.get("name") or "Team")[:100],
                  requester=ident.user_id, author=ident.email, created=now_iso(), status="pending",
                  text=text, digest=governance._hash(text), workspaceVersion=version,
                  expires_at=datetime.now(timezone.utc)+timedelta(days=7))
    if origin:
        record["workflowRunId"] = origin
    await db.team_reviews.insert_one(record)
    return {"reviewId": record["id"], "status": "pending"}


async def manage(db, scope, role, ident, body=None):
    require(scope.startswith("org-") and role in ("Owner", "Editor"), "Organization access required.", 403)
    query = {"scope":scope, "expires_at":{"$gt":datetime.now(timezone.utc)}}
    if body is None:
        if role != "Owner":
            query["requester"] = ident.user_id
        items = []
        async for item in db.team_reviews.find(query).sort("created",-1).limit(50):
            mine = item["requester"] == ident.user_id
            can_decide = not mine and role == "Owner" and item["status"] == "pending"
            row = {k:item.get(k) for k in ("id","team","author","status","created","decided","reviewer","digest")}
            if item.get("workflowRunId"):
                row["workflowRunId"] = item["workflowRunId"]
            row["canDecide"] = can_decide
            if not mine or item["status"] == "approved":
                row["text"] = item["text"]
            items.append(row)
        return {"items":items}
    require(role == "Owner", "Only an independent Owner can decide.", 403)
    require(isinstance(body, dict) and set(body)=={"id","decision","digest"}
            and all(isinstance(v,str) for v in body.values())
            and body["decision"] in ("approved","rejected"), "Invalid review decision.")
    query.update(id=body["id"], digest=body["digest"], requester={"$ne":ident.user_id}, status="pending")
    changed = await db.team_reviews.update_one(query, {"$set":dict(status=body["decision"],
        reviewer=ident.email, reviewerId=ident.user_id, decided=now_iso())})
    require(changed.modified_count == 1, "Review unavailable, already decided or your own.", 409)
    return {"status":body["decision"]}

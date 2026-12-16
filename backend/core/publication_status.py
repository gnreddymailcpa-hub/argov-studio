"""Display-only publication state. Authorization stays with the publish gate."""
from datetime import datetime, timezone


async def request_status(collection, wid, user_id, agents, fingerprint):
    drafts = {}
    for agent in agents:
        aid = agent.get("agentId")
        if not aid:
            continue
        # Mirror the snapshot created by Studio, including older clients without IDs.
        draft = {k: v for k, v in agent.items()
                 if k not in ("published", "flows", "draftChat", "liveChat", "recall", "chatRevision")}
        hashes = {fingerprint(draft)}
        draft.pop("agentId", None)
        hashes.add(fingerprint(draft))
        if agent.get("published") and fingerprint(agent["published"]) in hashes:
            continue
        drafts[aid] = hashes
    if not drafts:
        return {}
    query = {"tenant_id": wid, "workspace_id": wid, "requested_by": user_id,
             "action": "Publish", "agent_id": {"$in": list(drafts)}}
    fields = dict(agent_id=1, input_hash=1, status=1, expires_at=1, _id=0)
    now = datetime.now(timezone.utc)
    result = {}
    async for row in collection.find(query, fields).sort("created_at", -1):
        aid = row["agent_id"]
        if row["input_hash"] not in drafts.get(aid, ()):
            continue
        del drafts[aid]
        status = row["status"]
        if status in ("pending", "approved"):
            expiry = row["expires_at"]
            if (expiry if expiry.tzinfo else expiry.replace(tzinfo=timezone.utc)) <= now:
                status = "expired"
        if status in ("pending", "approved", "rejected", "expired"):
            result[aid] = status
        if not drafts:
            break
    return result

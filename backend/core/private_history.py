"""Concurrency checks for private history. Call while holding the workspace lease."""
import hashlib
import json


def revision(fields):
    return hashlib.sha256(json.dumps(fields, sort_keys=True, default=str).encode()).hexdigest()


async def validate(collection, wid, uid, incoming, expected):
    if not isinstance(expected, dict):
        return False
    rows = await collection.find({"workspace_id": wid, "user_id": uid,
                                  "agent_id": {"$in": list(incoming)}}).to_list(None)
    for row in rows:
        aid, fields = row["agent_id"], row.get("fields") or {}
        if incoming[aid] != fields and expected.get(aid) != revision(fields):
            return False
    return True

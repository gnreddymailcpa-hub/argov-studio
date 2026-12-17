"""Versioned workbook assets. Only schema and aggregate counts leave the library."""
import asyncio
import json

from fastapi import HTTPException

from core import safe, postgres
from core.db import db
from core.document_import import parse
from core.knowledge import READERS
from core.library import change, clean, project, require


def extract(name, encoded):
    result = []
    for title, headers, rows in parse(name, encoded, structured=True):
        columns = []
        for header, values in zip(headers, zip(*rows)):
            present = [v for v in values if v is not None]
            for v in present:
                if isinstance(v, str):
                    clean(v, 4000)
            columns.append(dict(name=clean(header, 120), missing=len(rows)-len(present),
                                distinct=len({(type(v), v) for v in present})))
        profile = dict(sheet=clean(title, 80), rows=len(rows), columns=columns)
        result.append((profile, rows))
    return result


async def save_import(tenant, ident, payload):
    """Serialize the check and write per creator. Never compare another user's private rows."""
    scope, uid = tenant.tenant_id, ident.user_id
    content = payload["content"]
    editing = payload["action"] == "edit"
    query = {"workspace_id": scope, "author_id": uid, "asset_type": "dataset",
             "lifecycle_status": {"$ne": "deprecated"}, "operational_status": "active"}
    if editing:
        require(isinstance(payload.get("id"), str), "Choose a dataset.")
        query["asset_id"] = payload["id"]
    try:
        async with safe.lease("dataset:" + json.dumps([scope, uid])):
            # Compare the parsed selection, including headings, types and row order.
            # Existing versions need no migration. Keep cell values out of query logs.
            candidates = {**query, "revisions.content.profile": content["profile"]}
            async for row in db.assets.find(candidates, {"asset_id": 1, "revisions": 1}).sort("updated_at", -1):
                for version in reversed(row["revisions"]):
                    old = version["content"]
                    if old["profile"] == content["profile"] and old["tables"] == content["tables"]:
                        return dict(id=row["asset_id"], version=version["number"], duplicate=True)
            if editing:
                require(await db.assets.find_one(query, {"_id": 1}), "Dataset unavailable.", 409)
            elif payload.get("separate") is not True:
                choices = []
                async for row in db.assets.find(query, {"asset_id": 1, "name": 1, "revision": 1,
                                                        "version": 1, "created_at": 1, "review": 1}):
                    if row["name"].casefold() == content["name"].casefold():
                        choices.append(dict(id=row["asset_id"], revision=row["revision"], version=row["version"],
                                            created=row["created_at"], review=bool(row.get("review"))))
                if choices:
                    return {"chooseVersion": choices}
            return await change(tenant, ident, payload, ("dataset",))
    except safe.Busy:
        raise HTTPException(409, "Another import is finishing. Try again shortly.")


async def manage(tenant, ident, data):
    require(isinstance(data, dict), "Invalid dataset request.")
    action = data.get("action")
    owner = tenant.role == "Owner"
    require(owner or tenant.role == "Editor", "Read-only access.", 403)
    if action == "list":
        items = []
        filters = [{"author_id": ident.user_id}, {"released": {"$gt": 0}}]
        if owner:
            filters.append({"review": {"$gt": 0}})
        query = {"workspace_id": tenant.tenant_id, "asset_type": "dataset", "$or": filters}
        async for row in db.assets.find(query, {"revisions.content.tables": 0}).sort("updated_at", -1):
            item = project(row, ident.user_id, owner)
            if item:
                item["history"] = [dict(number=v["number"], name=v["content"]["name"], uploadedAt=v.get("at"),
                                        profile=v["content"]["profile"]) for v in item["history"]]
                items.append(item)
        items.extend(await postgres.catalog(tenant.tenant_id))
        return dict(items=items, personal=tenant.personal, role=tenant.role)
    require(action in ("preview", "create", "edit", "submit", "approve", "reject", "deprecate"), "Invalid action.")
    payload = {**data, "kind": "dataset"}
    if action in ("preview", "create", "edit"):
        name = clean(data.get("name"), 100)
        async with READERS:
            tables = await asyncio.to_thread(extract, name, data.get("file"))
        if action == "preview":
            return {"profile": [p for p, _ in tables]}
        selected = data.get("sheets")
        require(isinstance(selected, list) and selected and all(isinstance(s, str) for s in selected)
                and len(set(selected)) == len(selected), "Choose one or more sheets.")
        picked = [(p, rows) for p, rows in tables if p["sheet"] in selected]
        require(len(picked) == len(selected), "Check the sheet selection.")
        payload["content"] = dict(name=name, profile=[p for p, _ in picked],
                                  tables=json.dumps([rows for _, rows in picked]))
        return await save_import(tenant, ident, payload)
    return await change(tenant, ident, payload, ("dataset",))


async def check(scope, refs, existing=(), agent_id=None):
    require(isinstance(refs, list) and len(refs) <= 5, "Link up to five datasets.")
    seen = set()
    for ref in refs:
        require(isinstance(ref, dict) and set(ref) == {"id", "version"} and isinstance(ref["id"], str)
                and ref["id"] not in seen and type(ref["version"]) is int, "Invalid dataset link.")
        seen.add(ref["id"])
        # A withdrawn pin must not block unrelated saves. Always recheck publication.
        if ref in existing:
            continue
        if ref["id"].startswith("pg_"):
            await postgres.resolve(scope, agent_id, ref)
            continue
        query = {"workspace_id": scope, "asset_type": "dataset", "asset_id": ref["id"],
                 "operational_status": "active", "lifecycle_status": {"$ne": "deprecated"}}
        row = await db.assets.find_one(query, {"version": 1, "approved_versions": 1})
        v = ref["version"]
        require(row and 1 <= v <= row["version"] and (scope.startswith("person-") or v in row.get("approved_versions", [])),
                "Remove or replace the unavailable dataset version.", 409)

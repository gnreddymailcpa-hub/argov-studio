"""Workspace-scoped skills and templates. Revision and visibility updates are atomic per asset."""
from core.content_validation import require, clean

from core import skill_md as md
from fastapi import HTTPException

from core.db import db, new_id, now_iso, Audit

KINDS = ("skill", "template")


def content(kind, data):
    require(isinstance(data, dict), "Provide asset content.")
    if kind == "dataset":
        return {key: data[key] for key in ("name", "tables", "profile")}
    if kind == "knowledge":
        return {"name": clean(data["name"],100), "passages": data["passages"]}
    if kind == "skill":
        return md.normalize(data)
    out = {"name": clean(data.get("name"), 100), "body": clean(data.get("body"), 16000)}
    if kind == "template":
        steps = data.get("steps")
        require(isinstance(steps, list) and 1 <= len(steps) <= 20, "Provide 1 to 20 steps.")
        out["steps"] = [clean(v, 500) for v in steps]
    return out


def visible(row, uid, owner):
    if row["author_id"] == uid:
        return row["version"]
    if owner and row.get("review"):
        return row["review"]
    return row.get("released") or next((g["version"] for g in row.get("shares", []) if g["uid"] == uid), 0)


def project(row, uid, owner):
    mine = row["author_id"] == uid
    current = visible(row, uid, owner)
    if not current:
        return None
    available = set(row.get("approved_versions", [])) if row.get("released") else set()
    available.add(current)
    available.update(g["version"] for g in row.get("shares", []) if g["uid"] == uid)
    revisions = [v for v in row["revisions"] if mine or v["number"] in available]
    return {"id": row["asset_id"], "kind": row["asset_type"], "mine": mine, "owner": row["business_owner"],
            "sharedVersion": next((g["version"] for g in row.get("shares", []) if g["uid"] == uid), None), "shareCount": len(row.get("shares", [])) if mine else 0,
            "revision": row["revision"], "released": row.get("released"), "version": current,
            "review": row.get("review") if mine or owner else None, "history": revisions,
            "deprecated": row["lifecycle_status"] == "deprecated", "source": row.get("source")}


async def listing(tenant, ident):
    scope, uid, owner = tenant.tenant_id, ident.user_id, tenant.role == "Owner"
    filters = [{"author_id": uid}, {"shares.uid": uid}, {"released": {"$gt": 0}}]
    if owner:
        filters.append({"review": {"$gt": 0}})
    query = {"workspace_id": scope, "asset_type": {"$in": list(KINDS)}, "$or": filters}
    rows = {}
    async for row in db.assets.find(query).sort("updated_at", -1):
        item = project(row, uid, owner)
        if item:
            rows[item["id"]] = {**item, "uses": []}
    ws = await db.workspaces.find_one({"workspace_id": scope})
    if rows and ws and tenant.role != "Viewer":
        async for doc in db.agents.find({"workspace_id": scope, "version": ws["version"]}):
            cfg = doc["config"]
            for label, obj in (("draft", cfg), ("published", cfg.get("published"))):
                if not isinstance(obj, dict):
                    continue
                skills = obj.get("skills")
                for ref in [obj.get("templateRef"), *(skills if isinstance(skills, list) else [])]:
                    if not isinstance(ref, dict) or not isinstance(ref.get("libraryId"), str):
                        continue
                    item = rows.get(ref["libraryId"])
                    if item and type(ref.get("libraryVersion")) is int:
                        item["uses"].append({"name": cfg.get("nameInput"), "mode": label, "version": ref["libraryVersion"]})
    return {"items": list(rows.values()), "role": tenant.role, "personal": tenant.personal}


async def change(tenant, ident, data, kinds=KINDS):
    scope, uid, owner = tenant.tenant_id, ident.user_id, tenant.role == "Owner"
    require(tenant.role in ("Owner", "Editor"), "Read-only access.", 403)
    require(isinstance(data, dict), "Invalid library request.")
    action, aid = data.get("action"), data.get("id")
    now = now_iso()
    source = None
    if action == "preview_md" and "skill" in kinds:
        return {"content": md.parse_md(data.get("markdown"))}
    if action != "create":
        require(isinstance(aid, str), "Choose an asset.")
        query = {"workspace_id": scope, "asset_type": {"$in": list(kinds)}, "asset_id": aid}
        row = await db.assets.find_one(query)
        require(row and visible(row, uid, owner), "Asset unavailable.", 404)
        require(type(data.get("revision")) is int and data["revision"] == row["revision"], "Asset changed. Refresh the library.", 409)
        kind = row["asset_type"]
        mine = row["author_id"] == uid
        version = data.get("version", visible(row, uid, owner))
        require(type(version) is int and version in [v["number"] for v in project(row, uid, owner)["history"]], "Version unavailable.", 409)
        snapshot = row["revisions"][version-1]["content"]
        rev = row["revisions"][version-1]
        if action == "export_md" and kind == "skill":
            text = md.export_md(snapshot)
            await Audit.log(scope, ident.email, "skill_export", f"v{version}", subject=aid)
            return {"markdown": text}
        if action in ("use", "duplicate", "customize"):
            require(row["lifecycle_status"] != "deprecated" and row["operational_status"] == "active", "Asset unavailable.", 409)
            if action == "use":
                require(tenant.personal or (version == row.get("released") and (kind != "skill" or md.approved(row, version))), "Release this version to the organization before using it in shared drafts.", 403)
                await Audit.log(scope, ident.email, "library_use", f"v{version}", subject=aid)
                return {"content": snapshot, "libraryId": aid, "libraryVersion": version}
            source = {"id": aid, "version": version}
        else:
            require(mine or (owner and action in ("approve", "reject", "deprecate")), "Only the creator can edit this asset.", 403)
            edits = {"updated_at": now, "updated_by": ident.email}
            update = {"$set": edits, "$inc": {"revision": 1}}
            detail = f"v{version}"
            if action == "test_skill" and kind == "skill":
                require(mine and version == row["version"] and not row.get("review")
                        and version != row.get("released") and not rev.get("decision")
                        and row["lifecycle_status"] != "deprecated", "Test the current editable skill.", 409)
                test = md.test_reference(snapshot, data.get("expected"), data.get("forbidden"))
                edits[f"revisions.{version-1}.test"] = dict(test, at=now, tester=uid)
                detail += " " + ("pass " if test["passed"] else "fail ") + test["digest"]
            elif action in ("edit", "rollback"):
                require(row["version"] < (10 if kind in ("knowledge", "dataset") else 50), "History full. Duplicate this asset to continue.", 409)
                next_content = content(kind, data.get("content")) if action == "edit" else snapshot
                edits.update(name=next_content["name"], review=None)
                update["$inc"]["version"] = 1
                update["$push"] = {"revisions": {"number": row["version"]+1, "content": next_content, "at": now, "governed": kind == "skill"}}
            elif action == "share":
                require(not tenant.personal and row["lifecycle_status"] != "deprecated", "Choose an organization workspace.")
                email = clean(data.get("email"), 254).lower()
                member = await db.memberships.find_one({"org_id": scope[4:], "email": email, "suspended": {"$ne": True}})
                require(member and member["user_id"] != uid, "Choose another active member.")
                shares = [g for g in row.get("shares", []) if g["uid"] != member["user_id"]]
                edits["shares"] = shares + [{"uid": member["user_id"], "version": version}]
            elif action == "unshare":
                edits["shares"] = []
            elif action == "submit":
                require(not tenant.personal and version == row["version"] and row["lifecycle_status"] != "deprecated", "Select the current draft.")
                if kind == "skill":
                    test = rev.get("test", {})
                    require(not row.get("review") and not rev.get("decision") and version != row.get("released")
                            and test.get("passed") and test.get("digest") == md.digest(snapshot),
                            "Pass a reference test on the new version first.", 409)
                edits.update(review=version)
            elif action in ("approve", "reject"):
                require(owner and not mine and row.get("review") == version, "A different owner must review the submitted version.", 403)
                if kind == "skill":
                    require(not tenant.personal and ident.email.casefold() != row["business_owner"].casefold()
                            and row["version"] == version and row["lifecycle_status"] != "deprecated"
                            and not rev.get("decision"), "Independent organization review required.", 403)
                    test = rev.get("test", {})
                    fingerprint = md.digest(snapshot)
                    if action == "approve":
                        require(test.get("passed") and test.get("digest") == fingerprint,
                                "Untested draft. Reject and request a new version.", 409)
                    reason = clean(data.get("reason"), 150)
                    edits[f"revisions.{version-1}.decision"] = dict(action=action, at=now, reviewer=uid,
                                                                    reason=reason, digest=fingerprint)
                    detail += " " + fingerprint + " " + reason
                edits.update(review=None)
                if action == "approve":
                    edits.update(released=version, lifecycle_status="approved", approver=ident.email)
                    update["$addToSet"] = {"approved_versions": version}
            elif action == "deprecate":
                require(mine or row.get("released"), "Cannot withdraw another creator's private draft.", 403)
                edits.update(lifecycle_status="deprecated", review=None)
            else:
                raise HTTPException(400, "Unknown action.")
            result = await db.assets.update_one({**query, "revision": row["revision"]}, update)
            require(result.modified_count, "Asset changed. Refresh the library.", 409)
            await Audit.log(scope, ident.email, "library_"+action, detail, subject=aid)
            return {"id": aid}
    else:
        kind = data.get("kind")
        require(kind in kinds, "Choose a skill or template.")
    if action == "duplicate":
        item = {**snapshot, "name": (snapshot["name"][:93] + " (copy)")}
    else:
        item = content(kind, data.get("content"))
    aid = new_id()
    await db.assets.insert_one({"asset_id": aid, "asset_type": kind, "tenant_id": scope, "workspace_id": scope,
                                "name": item["name"], "version": 1, "revision": 1, "author_id": uid,
                                "business_owner": ident.email, "risk_class": "limited", "lifecycle_status": "draft",
                                "operational_status": "active", "source": source, "created_at": now, "updated_at": now,
                                "revisions": [{"number": 1, "content": item, "at": now, "governed": kind == "skill"}]})
    await Audit.log(scope, ident.email, "library_"+action, kind, subject=aid)
    return {"id": aid}


def references(cfg):
    if not isinstance(cfg, dict):
        return
    if isinstance(cfg.get("templateRef"), dict):
        yield "template", cfg["templateRef"]
    if isinstance(cfg.get("skills"), list):
        for skill in cfg["skills"]:
            if isinstance(skill, dict) and "libraryId" in skill:
                yield "skill", skill


async def check_pins(scope, agents):
    """Verify provenance on saves. Existing dependencies survive withdrawal but cannot spread."""
    def pins(a):
        for cfg in (a, a.get("published")):
            if scope.startswith("org-") and isinstance(cfg, dict):
                skills = cfg.get("skills") or []
                require(isinstance(skills, list), "Invalid skill list.")
                for skill in skills:
                    require(isinstance(skill, dict), "Invalid skill.")
                    if "libraryId" not in skill and not (isinstance(skill.get("name"), str)
                            and skill["name"] in md.STARTERS and md.STARTERS[skill["name"]] == skill.get("body")):
                        yield (a.get("agentId"), "legacy", md.digest(skill), cfg is not a), skill
            for kind, ref in references(cfg):
                key, version = ref.get("libraryId"), ref.get("libraryVersion")
                require(isinstance(key, str) and type(version) is int and version > 0, "Invalid asset reference.")
                yield (a.get("agentId"), kind, key, version), ref

    required = [pin for agent in agents for pin in pins(agent)]
    if not required:
        return
    ws = await db.workspaces.find_one({"workspace_id": scope})
    existing = set()
    if ws:
        async for doc in db.agents.find({"workspace_id": scope, "version": ws["version"]}):
            existing.update(key for key, _ in pins(doc["config"]))
    query = {"workspace_id": scope, "asset_type": {"$in": list(KINDS)},
             "asset_id": {"$in": list({key[2] for key, _ in required})}}
    rows = {r["asset_id"]: r async for r in db.assets.find(query)}
    for key, ref in required:
        _, kind, aid, version = key
        if kind == "legacy":
            require(key in existing, "Save custom skills in the library and attach an approved version.", 409)
            continue
        row = rows.get(aid)
        require(row and row["asset_type"] == kind and version <= row["version"], "Invalid library version.", 409)
        if key not in existing:
            require(row["lifecycle_status"] != "deprecated" and row["operational_status"] == "active"
                    and (scope.startswith("person-") or row.get("released") == version),
                    "Choose the current approved library version.", 409)
        if kind == "skill":
            require(scope.startswith("person-") or md.approved(row, version), "Unapproved skill.", 409)
            snapshot = row["revisions"][version-1]["content"]
            require(all(ref.get(k) == snapshot[k] for k in ("name", "body", "description") if k in snapshot), "Skill changed. Customize a copy instead.", 409)

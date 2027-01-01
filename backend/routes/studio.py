"""Port of the Studio Worker routes used by the Stage 22A flow. Contracts match the original Node 1.9.1 build."""
import asyncio
import time
import base64
import hashlib
import json
import os
import re
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
try:
    from emergentintegrations.llm.chat import LlmChat
except ModuleNotFoundError as exc:
    if exc.name != "emergentintegrations" or os.getenv("EMERGENT_LLM_KEY"):
        raise
    LlmChat = None  # Portable installations use provisioned model routes only.

from core import actions, report_export, routing, datasets, knowledge, models, assets, governance as gov, instructions as instr, meter, safe
from core import releases, private_routes, review_memory, subscriptions, private_history, workflow, team_runtime, team_reviews, schedules
from core.publication_status import request_status
from core.authz import UUID, load_org
from core.admin_mfa import mfa_elevated
from core.db import Audit, Orgs, RateLimits, Workspaces, db, new_id, now_iso
from core.identity import Identity, current_identity, same_origin

router = APIRouter(prefix="/api")
UI = Path(__file__).resolve().parent.parent / "studio_ui"
SCRIPTS = ['studio.js', 'designer.js', 'discovery.js', 'extensions.js', 'library.js', 'knowledge.js', 'datasets.js', 'reports.js', 'tools.js', 'teams.js', 'cloud.js', 'external.js', 'planner.js', 'flows.js', 'organizations.js', 'enterprise.js', 'admin.js', 'launch.js',
           'activation.js', 'catalog.js', 'provider-ui.js', 'costs.js', 'billing.js', 'market-schema.js', 'marketplace.js', 'privacy.js', 'legal.js', 'triallens.js']
MODEL = ("openai", "gpt-4.1-mini")
UNPORTED = {"billing", "market", "cost-admin", "providers", "admin", "deployment", "operations", "launch", "manual", "activation", "access", "support",
            "enterprise", "website", "legal", "security", "external-check", "release", "deployment-guide"}


def j(o, status=200):
    return JSONResponse(o, status_code=status, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


def month():
    return meter.month()


def _build_html():
    html = (UI / "index.html").read_text().replace("/*brand*/", (UI / "brand.css").read_text())
    html = html.replace("<!--APP-->", "\n".join((UI / f).read_text() for f in SCRIPTS) + ";boot()")
    script = html.split("<script>")[1].split("</script>")[0]
    return html, base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()


HTML, SCRIPT_HASH = _build_html()
TRIAL_LENS = (UI / "triallens.html").read_text()
TRIAL_HASH = base64.b64encode(hashlib.sha256(TRIAL_LENS.split("<script>")[1].split("</script>")[0].encode()).digest()).decode()
# Preview wrapper origins are allowed only outside the live (production) Clerk instance.
FRAME_ANCESTORS = os.environ["STUDIO_FRAME_ANCESTORS"] if os.environ["APP_ENV"] == "staging" else "'self'"


async def limited(request: Request, ident: Identity = Depends(current_identity)):
    from fastapi import HTTPException
    mutating = request.method != "GET"
    key = f"rl:{ident.user_id}:{int(mutating)}:{int(__import__('time').time() // 60)}"
    if await RateLimits.hit(key, 120) > (180 if mutating else 480):
        raise HTTPException(status_code=429, detail="Request limit reached. Retry in one minute.")
    return ident


async def body_json(request: Request, limit: int):
    raw = await request.body()
    if len(raw) > limit:
        return None, j({"error": "Workspace too large. Reduce stored content."}, 413)
    try:
        return json.loads(raw), None
    except Exception:
        return None, j({"error": "Malformed workspace request."}, 400)


def is_json(request: Request):
    return (request.headers.get("content-type") or "").split(";")[0].strip() == "application/json"


@router.get("/studio", response_class=HTMLResponse)
async def studio(ident: Identity = Depends(current_identity)):
    destinations = "'self'" if private_routes.enabled() else "'self' https:"
    csp = (f"default-src 'self'; img-src 'self' data:; script-src 'sha256-{SCRIPT_HASH}' 'sha256-{TRIAL_HASH}'; style-src 'self' 'unsafe-inline'; connect-src {destinations}; "
           f"object-src 'none'; base-uri 'none'; frame-ancestors {FRAME_ANCESTORS}; worker-src 'none'; form-action 'self'")
    return HTMLResponse(HTML, headers={"Content-Security-Policy": csp, "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"})


@router.get("/me")
async def me(request: Request, ident: Identity = Depends(current_identity)):
    return j({"email": ident.email, "verified": ident.email_verified, "super_admin": ident.platform_role == "super_admin",
              "elevated": (await mfa_elevated(request, ident)), "environment": os.environ["APP_ENV"]})


@router.get("/status")
async def status(request: Request, ident: Identity = Depends(limited)):
    from core.authz import resolve
    tenant, err = await resolve(request, ident)
    if err:
        return err
    route = await models.active(tenant.tenant_id)
    return j({"ready": bool(route and route["ready"])})


# ---------- organizations / tenant (port of tenant.mjs) ----------
def org_info(org, member, members, invites):
    info = {"brand": org.get("brand") if org.get("branding") else None, "ownerPublish": bool((org.get("governance") or {}).get("ownerPublish")),
            "plan": org.get("plan", "Pilot"), "name": org["name"], "role": member["role"], "used": org["used"], "limit": org["limit"],
            "seats": org["seats"], "count": len(members), "month": org["month"]}
    if org.get("caps"):
        info["caps"] = org["caps"]
    if member["role"] == "Owner":
        info["members"] = [{"uid": m["user_id"], "email": m["email"], "role": m["role"], "self": m["user_id"] == member["user_id"]} for m in members]
        info["invites"] = [{"email": i["email"], "role": i["role"], "expiry": i["expiry"]} for i in invites]
    return info


async def invites_of(oid):
    from core.db import db
    import time
    return await db.invites.find({"org_id": oid, "expiry": {"$gt": int(time.time() * 1000)}}, {"_id": 0}).to_list(200)


@router.api_route("/organizations", methods=["GET", "POST"])
async def organizations(request: Request, ident: Identity = Depends(limited)):
    oid = request.query_params.get("org")
    body = {}
    if request.method == "POST":
        if not same_origin(request) or not is_json(request):
            return j({"error": "Organization access denied."}, 403)
        body, err = await body_json(request, 8_000_000)
        if err:
            return err
        if not isinstance(body, dict):
            return j({"error": "Invalid request."}, 400)
    if oid is None:
        if request.method == "GET":
            return j({"organizations": [{"id": o["org_id"], "name": o["name"]} for o in await Orgs.for_user(ident.user_id)]})
        if body.get("action") != "create":
            return j({"error": "Organization access denied."}, 403)
        name = str(body.get("name") or "").strip()
        if not name or len(name) > 80:
            return j({"error": "Use a name of 1–80 characters."}, 400)
        org = {"org_id": new_id(), "name": name, "plan": "Pilot", "limit": 500, "seats": 10, "month": month(), "used": 0, "created_by": ident.user_id}
        await Orgs.create(org, {"user_id": ident.user_id, "email": ident.email})
        await Audit.log("org-" + org["org_id"], ident.email, "create", name)
        return j({"id": org["org_id"]})
    if request.method == "GET":
        return await org_request(oid,request,body,ident)
    if not UUID.fullmatch(oid):
        return j({"error":"Invalid organization."},403)
    try:
        async with safe.lease("org:"+oid):
            return await org_request(oid,request,body,ident)
    except safe.Busy:
        return j({"error":"Organization busy. Retry shortly."},409)


async def org_request(oid,request,body,ident):
    org, member, err = await load_org(oid, ident)
    if err:
        return err
    joining = request.method == "POST" and body.get("action") == "join"
    if not member and not joining:
        return j({"error": "Organization access denied."}, 403)
    members, invites = await Orgs.members(oid), await invites_of(oid)
    if request.method == "GET":
        return j(org_info(org, member, members, invites))
    return await org_action(org, member, members, invites, body, ident)


async def org_action(org, member, members, invites, body, ident):
    from core.db import db
    import time
    oid, action = org["org_id"], body.get("action")
    deny = j({"error": "Organization access denied."}, 403)
    answer = {"ok": True}
    if action == "join":
        code = str(body.get("code") or "").split(".")[-1]
        inv = next((i for i in invites if i["email"] == ident.email and i["code_hash"] == hashlib.sha256(code.encode()).hexdigest()), None)
        if not inv or member:
            return deny
        if len(members) >= org["seats"]:
            return j({"error": "Seat limit reached."}, 400)
        await db.memberships.insert_one({"org_id": oid, "user_id": ident.user_id, "email": ident.email, "role": inv["role"], "created_at": meter.datetime.now(meter.timezone.utc).isoformat()})
        await db.invites.delete_one({"org_id": oid, "email": ident.email})
    else:
        if member["role"] != "Owner":
            return deny
        address, role = str(body.get("email") or "").strip().lower(), body.get("role")
        if action == "limits":
            lim, seats = body.get("limit"), body.get("seats")
            org["caps"] = subscriptions.caps(org)
            if type(lim) is not int or type(seats) is not int:
                return j({"error":"Enter whole numbers."},400)
            if org.get("caps") and (seats > org["caps"]["seats"] or lim > org["caps"]["limit"]):
                return j({"error": "Requested limits exceed the assigned plan."}, 400)
            if not (isinstance(lim, int) and 0 <= lim <= 1_000_000 and isinstance(seats, int) and len(members) + len(invites) <= seats <= 100):
                return j({"error": "Choose 0–1,000,000 calls and up to 100 seats, including pending invites."}, 400)
            await Orgs.update(oid, {"limit": lim, "seats": seats, "caps": org["caps"]})
        elif action == "invite":
            if role not in ("Viewer", "Editor", "Owner") or not re.match(r"^\S+@\S+\.\S+$", address) or len(address) > 254 or any(m["email"] == address for m in members):
                return j({"error": "Enter a valid new member and role."}, 400)
            others = [i for i in invites if i["email"] != address]
            if len(members) + len(others) >= org["seats"]:
                return j({"error": "No free seats. Adjust limits first."}, 400)
            code = new_id()
            expiry = int(time.time() * 1000) + 604800000
            await db.invites.replace_one({"org_id": oid, "email": address}, {"org_id": oid, "email": address, "role": role, "code_hash": hashlib.sha256(code.encode()).hexdigest(),
                                                                             "expiry": expiry, "expires_at": meter.datetime.fromtimestamp(expiry / 1000, meter.timezone.utc)}, upsert=True)
            answer = {"code": oid + "." + code}
        elif action == "revoke":
            await db.invites.delete_one({"org_id": oid, "email": address})
        elif action in ("remove", "role"):
            if action == "role" and role not in ("Viewer", "Editor"):
                return j({"error": "Invalid membership change."}, 400)
            members = await Orgs.members(oid)
            me_now = next((m for m in members if m["user_id"] == ident.user_id), None)
            target = next((m for m in members if m["user_id"] == body.get("uid")), None)
            owners = [m for m in members if m["role"] == "Owner"]
            if not me_now or me_now["role"] != "Owner" or not target:
                return deny
            if target["role"] == "Owner" and len(owners) < 2:
                return j({"error": "An organization must keep at least one Owner. Invite another Owner first."}, 400)
            if action == "remove":
                await db.memberships.delete_one({"org_id": oid, "user_id": target["user_id"]})
            else:
                await db.memberships.update_one({"org_id": oid, "user_id": target["user_id"]}, {"$set": {"role": role}})
        else:
            return deny
    await Audit.log("org-" + oid, ident.email, action, address if action != "join" else ident.email)
    return j(answer)


# ---------- workspace ----------
def valid_lists(d):
    return all(d.get(k) is None or isinstance(d.get(k), list) for k in ["logs", "teams", "events", "docs", "custom"])


@router.api_route("/workspace", methods=["GET", "PUT"])
async def workspace(request: Request, ident: Identity = Depends(limited)):
    oid = request.query_params.get("org")
    if oid is not None:
        return await org_workspace(request, ident, oid)
    wid = "person-" + ident.user_id
    if request.method == "GET":
        ws, data = await Workspaces.load(wid)
        if data is not None:
            publish_status = await present(wid, ident.user_id, data)
        admin = (await mfa_elevated(request, ident))
        out = {"publishStatus": publish_status if data is not None else {}, "admin": admin, "account": ident.email, "version": (ws or {}).get("version", "") if data is not None else "", "data": data}
        if not admin:
            out["release"] = None
        return j(out)
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid workspace request."}, 403)
    payload, err = await body_json(request, 8_000_000)
    if err:
        return err
    version, data = (payload or {}).get("version"), (payload or {}).get("data")
    if isinstance(data, dict) and not valid_lists(data):
        return j({"error": "Invalid workspace collections."}, 400)
    if not isinstance(version, str) or not isinstance(data, dict) or not isinstance(data.get("agents"), list) or not all(isinstance(a, dict) for a in data["agents"]):
        return j({"error": "Invalid workspace."}, 400)
    new, notices, revisions = await commit_workspace(wid, version, data, ident, "Owner", "person", payload.get("chatVersions", {}), owner_id=ident.user_id)
    return j({"version": new, "ids": [a["agentId"] for a in data["agents"]], "notices": notices, **({"chatVersions": revisions} if revisions else {})}) if new else j({"error": "Another tab saved changes. Download your edits before reloading."}, 409)


async def save_activity(wid, uid, data):
    if not isinstance(data,dict) or not any(k in data for k in ("events","logs")):
        return
    fields = {k:[item for item in data[k][:500] if isinstance(item,dict)]
              for k in ("events","logs") if isinstance(data.get(k),list)}
    if fields:
        missing = {k:[] for k in ("events","logs") if k not in fields}
        await db.workspace_activity.update_one({"workspace_id":wid,"user_id":uid},
            {"$set":fields, **({"$setOnInsert":missing} if missing else {})},upsert=True)


async def org_workspace(request, ident, oid):
    org, member, err = await load_org(oid, ident)
    if err:
        return err
    if not member:
        return j({"error": "Organization access denied."}, 403)
    wid = "org-" + oid
    members, invites = await Orgs.members(oid), await invites_of(oid)
    ws, data = await Workspaces.load(wid)
    data = data if data is not None else {"agents": []}
    viewer = member["role"] == "Viewer"
    if request.method == "GET":
        publish_status = await present(wid, ident.user_id, data)
        if not viewer:
            activity = await db.workspace_activity.find_one({"workspace_id":wid,"user_id":ident.user_id})
            if activity:
                data.update(events=activity["events"],logs=activity["logs"])
        shown = {"agents": [{"nameInput": a.get("nameInput"), "published": bool(a.get("published"))} for a in data["agents"]]} if viewer else data
        return j({"publishStatus": {} if viewer else publish_status, "account": ident.email, "organization": org_info(org, member, members, invites), "version": ws["version"], "data": shown})
    if not same_origin(request) or not is_json(request) or viewer:
        return j({"error": "Organization access denied."}, 403)
    body, err = await body_json(request, 8_000_000)
    if err:
        return err
    if body.get("version") != ws["version"]:
        return j({"error": "Workspace changed. Back up your edits and reload."}, 409)
    d = body.get("data")
    if not isinstance(d, dict) or not isinstance(d.get("agents"), list) or not all(isinstance(a, dict) and isinstance(a.get("nameInput"), str) and isinstance(a.get("goal"), str) and isinstance(a.get("steps"), list) for a in d["agents"]) or not valid_lists(d):
        return j({"error": "Invalid workspace data."}, 400)
    snap = lambda x: json.dumps([a.get("published") for a in x.get("agents", [])], sort_keys=True)
    if member["role"] != "Owner" and (org.get("governance") or {}).get("ownerPublish") and snap(d) != snap(data):
        return j({"error": "Only an owner can change published snapshots."}, 403)
    new, notices, revisions = await commit_workspace(wid, ws["version"], d, ident, member["role"], "org", body.get("chatVersions", {}), org_id=oid)
    return j({"version": new, "ids": [a["agentId"] for a in d["agents"]], "notices": notices, **({"chatVersions": revisions} if revisions else {})}) if new else j({"error": "Workspace changed. Back up your edits and reload."}, 409)


async def commit_workspace(wid, version, data, ident, role, scope_type, expected, **owner):
    """One save path: the whole commit (publishing gate, version swap, registry sync, publication, private conversations) runs
    under the workspace lease, so overlapping saves can never sync the registry from rows a newer save removed."""
    try:
        async with safe.lease("ws:" + wid):
            await assets.assign_ids(wid, data["agents"])
            from core.library import check_pins
            await check_pins(wid, data["agents"])
            convos = split_convos(data["agents"])
            if not await private_history.validate(db.conversations, wid, ident.user_id, convos, expected):
                return None, [], {}
            notices, changes = await publish_gate(wid, data["agents"], ident, role)
            activity = {}
            if scope_type=="org":
                activity = {k:data.pop(k) for k in ("events","logs") if k in data}
                # Preserve pre-upgrade shared history without copying a member's new activity into it.
                _,previous = await Workspaces.load(wid)
                data.update({k:previous[k] for k in ("events","logs") if k in (previous or {})})
            new = await Workspaces.save(wid, version, data, scope_type, **owner)
            if not new:
                return None, notices, {}
            notices += await commit_assets(wid, data["agents"], changes, ident, new)
            revisions = await save_convos(wid, ident.user_id, convos)
            if activity:
                await save_activity(wid,ident.user_id,activity)
            return new, notices, revisions
    except safe.Busy:
        return None, [], {}


# ---------- single authoritative publishing status ----------
async def publish_gate(wid, agents_in, ident, role):
    """The registry's lifecycle_status is authoritative. A new or changed published snapshot passes the governance gate first.
    A blocked publication never blocks the rest of the save: that agent keeps its last approved snapshot (or none)."""
    changes, notices = [], []
    current = {a["asset_id"]: a for a in await assets.active(wid)}
    ws = await db.workspaces.find_one({"workspace_id": wid, "saved": True})
    previous_configs = {r["config"].get("agentId"): r["config"] for r in await db.agents.find({"workspace_id": wid, "version": ws["version"]}).to_list(None)} if ws else {}
    prev = {aid: config.get("published") for aid, config in previous_configs.items()}
    for a in agents_in:
        await datasets.check(wid, a.get("datasetRefs", []), previous_configs.get(a["agentId"], {}).get("datasetRefs", []), a["agentId"])
        refs = a.get("knowledgeRefs",[])
        if not isinstance(refs,list) or len(refs)>5 or any(
            not isinstance(r,dict) or not isinstance(r.get("id"),str) or type(r.get("version")) is not int for r in refs
        ):
            from fastapi import HTTPException
            raise HTTPException(400,"Invalid document links.")
        snap = a.get("published")
        h = assets.fingerprint(snap) if snap else None
        cur = current.get(a["agentId"])
        if h == (cur or {}).get("published_hash"):
            continue
        if h is None:
            changes.append((a["agentId"], None, None, None))
            continue
        if isinstance(snap, dict):
            await datasets.check(wid, snap.get("datasetRefs", []), agent_id=a["agentId"])
        if isinstance(snap,dict) and "knowledgeRefs" in snap:
            await knowledge.resolve(wid,snap["knowledgeRefs"])
        decision = None
        if cur is None:
            msg = "Save the agent once before publishing it."
        else:
            ctx = {"tenant_id": wid, "workspace_id": wid, "user_id": ident.user_id, "email": ident.email, "role": role, "kind": "Publish",
                   "asset_id": a["agentId"], "model": ":".join(MODEL), "input_hash": h}
            decision, agent = await gov.evaluate(ctx, consume=False)
            if decision.effect not in ("DENY", "REQUIRE_APPROVAL"):
                # Defer consumption until the workspace version wins and registry sync succeeds.
                prior = prev.get(a["agentId"])
                if not prior or assets.fingerprint(prior) != cur.get("published_hash"):
                    prior = None
                changes.append((a["agentId"], h, decision.grant_id, prior))
                continue
            else:
                await gov.audit(new_id(), ctx, agent, "publish", decision, "denied" if decision.effect == "DENY" else "pending_approval")
                msg = ("Publishing blocked: " + decision.reasons[-1]) if decision.effect == "DENY" else "Publishing needs approval. " + decision.reasons[-1] + "."
        old = prev.get(a["agentId"])
        if old is None or assets.fingerprint(old) != (cur or {}).get("published_hash"):
            a.pop("published", None)
            old = None
        else:
            a["published"] = old
        notices.append({"agentId": a["agentId"], "name": a.get("nameInput", ""), "error": msg + " Your other changes are saved as a draft.",
                        "published": old, **({"decision": decision.as_dict()} if decision else {})})
    return notices, changes


async def commit_assets(wid, cfgs, changes, ident, version=None):
    """Runs inside the workspace lease right after the commit: the registry follows exactly the committed payload."""
    await assets.sync_agents(wid, wid, cfgs, ident.email)
    committed = {c.get("agentId"): (assets.fingerprint(c["published"]) if c.get("published") else None) for c in cfgs}
    notices = []
    for aid, h, grant, prior in changes:
        if committed.get(aid) != h:
            continue
        if grant and not await gov.consume_grant(grant):
            update = {"$set": {"published": bool(prior)}}
            if prior:
                update["$set"]["config.published"] = prior
            else:
                update["$unset"] = {"config.published": ""}
            await db.agents.update_one({"workspace_id": wid, "version": version, "config.agentId": aid}, update)
            notices.append({"agentId": aid, "published": prior, "error": "Approval expired or already used. Draft saved. Request approval again."})
            continue
        if h:
            await assets.authorize_publish(aid, h, grant, ident.email)
        await assets.set_published(aid, h, ident.email)
    return notices


CONVO_FIELDS = ("recall", "draftChat", "liveChat")


def split_convos(agents):
    """Conversation history is private to each user: it never enters the shared (versioned, published) agent config."""
    out = {}
    for a in agents:
        c = {k: a.pop(k) for k in CONVO_FIELDS if k in a}
        a.pop("chatRevision", None)
        if c and a.get("agentId"):
            out[a["agentId"]] = c
    return out


async def save_convos(wid, user_id, convos):
    for aid, c in convos.items():
        await db.conversations.update_one({"workspace_id": wid, "agent_id": aid, "user_id": user_id},
                                          {"$set": {"fields": c, "updated_at": now_iso()}}, upsert=True)
    return {aid: private_history.revision(c) for aid, c in convos.items()}


async def present(wid, user_id, data):
    """Per-user view: only the requester's own conversations; a published snapshot is shown only while the registry
    says it is the approved, live version (e.g. hidden after a risk withdrawal)."""
    mine = {c["agent_id"]: c.get("fields") or {} for c in await db.conversations.find({"workspace_id": wid, "user_id": user_id}).to_list(None)}
    # history saved before the privacy upgrade lived inside the shared agent: personal history moves to its owner;
    # shared organization history is preserved privately (visible to no member) instead of being discarded
    legacy = {a["agentId"]: {k: a[k] for k in CONVO_FIELDS if k in a} for a in data.get("agents", []) if a.get("agentId") and any(k in a for k in CONVO_FIELDS)}
    if legacy:
        holder = user_id if wid.startswith("person-") else "legacy-shared"
        for aid, f in legacy.items():
            await db.conversations.update_one({"workspace_id": wid, "agent_id": aid, "user_id": holder}, {"$setOnInsert": {"fields": f, "updated_at": now_iso()}}, upsert=True)
            if holder == user_id and aid not in mine:
                mine[aid] = f
    live = {a["asset_id"]: a for a in await assets.active(wid)}
    for a in data.get("agents", []):
        for k in CONVO_FIELDS:
            a.pop(k, None)
        if a.get("agentId") in mine:
            fields = mine[a["agentId"]]
            a.update(fields)
            a["chatRevision"] = private_history.revision(fields)
        reg = live.get(a.get("agentId"))
        if a.get("published") and reg and (reg["lifecycle_status"] != "published" or reg.get("published_hash") != assets.fingerprint(a["published"])):
            a.pop("published")


    return await request_status(db.approval_requests, wid, user_id, data.get("agents", []), assets.fingerprint)


# ---------- AI run ----------
def valid_input(inp):
    if isinstance(inp, str):
        return bool(inp.strip())
    if not isinstance(inp, list) or not inp:
        return False
    for m in inp:
        if not isinstance(m, dict):
            return False
        if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str) and not m.get("type"):
            continue
        if m.get("type") == "function_call" and isinstance(m.get("arguments"), str):
            continue
        if m.get("type") == "function_call_output" and isinstance(m.get("output"), str):
            continue
        return False
    return True


def to_chat(instructions, inp):
    msgs = [{"role": "system", "content": instructions or ""}]
    for m in ([{"role": "user", "content": inp}] if isinstance(inp, str) else inp):
        if m.get("type") == "function_call":
            msgs.append({"role": "assistant", "content": None, "tool_calls": [{"id": m["call_id"], "type": "function", "function": {"name": m["name"], "arguments": m["arguments"]}}]})
        elif m.get("type") == "function_call_output":
            msgs.append({"role": "tool", "tool_call_id": m["call_id"], "content": m["output"]})
        else:
            msgs.append({"role": m["role"], "content": m["content"]})
    return msgs


RUN_KINDS = ("Chat", "Workflow", "Team", "Builder")
BUILDER_PROMPT = "Convert the goal into 3 to 6 concise workflow instructions. Output only a JSON array of strings."


async def run_scope(request, ident):
    oid = request.query_params.get("org")
    if oid is None:
        return (None, {"role": "Owner"}, "person-" + ident.user_id, ident.email, None), None
    org, member, err = await load_org(oid, ident)
    if err or not member or member["role"] == "Viewer":
        return None, err or j({"error": "Organization access denied."}, 403)
    return (org, member, "org-" + oid, org["name"], oid), None


async def check_tool_results(inp, confirmations, scope, ident, asset_id, session):
    """Every tool result sent back must answer a call this server released to this user; Ask-first calls need the
    user's confirmation (recorded once, attributable) before their result is accepted."""
    if not isinstance(inp, list):
        return None
    confirmed = set(confirmations) if isinstance(confirmations, list) else set()
    for m in inp:
        if m.get("type") != "function_call_output":
            continue
        cid = m.get("call_id")
        rec = await db.tool_calls.find_one({"call_id": cid, "tenant_id": scope, "user_id": ident.user_id}) if isinstance(cid, str) else None
        call = next((x for x in inp if x.get("type") == "function_call" and x.get("call_id") == cid), None)
        if not rec or rec.get("agent_id") != asset_id or not session or rec.get("session_id") != session or not call or gov._hash(call.get("arguments")) != rec.get("args_hash"):
            return j({"error": "This tool result was not requested by Studio for this agent. Start the chat again."}, 403)
        if rec["status"] == "awaiting_confirmation":
            if cid not in confirmed:
                return j({"error": f"The {rec['tool']} tool is set to Ask first and was not confirmed."}, 403)
            if (await db.tool_calls.update_one({"call_id": cid, "status": "awaiting_confirmation"}, {"$set": {"status": "confirmed", "confirmed_at": now_iso()}})).modified_count:
                await Audit.log(scope, ident.email, "tool_confirmed", rec["tool"], subject=rec.get("agent_id"))
        elif rec["status"] == "released":
            await db.tool_calls.update_one({"call_id": cid, "status": "released"}, {"$set": {"status": "returned"}})
    return None


@router.post("/tool-authorize")
async def tool_authorize(request: Request, ident: Identity = Depends(limited)):
    """Workflow and Tools Library runs of local tools: same server checks as chat (suspension, permissions, Ask first, policies)."""
    if not is_json(request) or not same_origin(request):
        return j({"error": "Invalid request"}, 403)
    body, err = await body_json(request, 20000)
    if err:
        return err
    body = body if isinstance(body, dict) else {}
    tool, value = body.get("tool"), body.get("value")
    if not isinstance(tool, str) or not isinstance(value, str):
        return j({"error": "Invalid tool request."}, 400)
    scope_info, err = await run_scope(request, ident)
    if err:
        return err
    org, member, scope, name, oid = scope_info
    ctx = {"tenant_id": scope, "workspace_id": scope, "user_id": ident.user_id, "email": ident.email, "role": member["role"], "kind": "Workflow" if body.get("source") == "workflow" else "Tool",
           "asset_id": body.get("agentId") if isinstance(body.get("agentId"), str) else None, "model": ":".join(MODEL), "tool": tool, "tool_args": value,
           "confirmed": body.get("confirmed") is True, "input_hash": gov._hash(value), "mode": "draft"}
    decision, agent = await gov.evaluate(ctx)
    eid = new_id()
    if decision.effect in ("DENY", "REQUIRE_APPROVAL"):
        await gov.audit(eid, ctx, agent, "tool", decision, "denied" if decision.effect == "DENY" else "pending_approval")
        msg = ("Tool blocked by governance: " + decision.reasons[-1]) if decision.effect == "DENY" else f"Approval required before the {tool} tool can run. " + decision.reasons[-1] + "."
        return j({"error": msg, "decision": decision.as_dict()}, 403)
    if body.get("execute") is True:
        notes = ""
        if tool == "search_notes":
            ws = await db.workspaces.find_one({"workspace_id": scope, "saved": True})
            row = await db.agents.find_one({"workspace_id": scope, "version": (ws or {}).get("version"), "config.agentId": ctx["asset_id"]})
            notes = (row or {}).get("config", {}).get("notes") or ""
        try:
            output = workflow.tool(tool, value, notes if isinstance(notes, str) else "")
        except (ValueError, ArithmeticError, RecursionError):
            await gov.audit(eid, ctx, agent, "tool", decision, "failed")
            return j({"error": "Check the tool input and output size."}, 400)
        await gov.audit(eid, ctx, agent, "tool", decision, "completed")
        return j({"ok": True, "output": output})
    await gov.audit(eid, ctx, agent, "tool", decision, "released")
    return j({"ok": True})


@router.get("/connections/callback")
async def connection_callback(request: Request, ident: Identity = Depends(limited)):
    import time
    from core import connections as lib
    params = request.query_params
    state_hash = hashlib.sha256(params.get("state","").encode()).hexdigest()
    d = await db.connection_vault.find_one_and_update(
        {"pending.digest":state_hash, "pending.uid":ident.user_id, "pending.until":{"$gt":time.time()}},
        {"$unset":{"pending":""}})
    headers = {"Cache-Control":"no-store","Referrer-Policy":"no-referrer"}
    if d:
        scope = d["scope"]
        owner = scope == "person-"+ident.user_id
        if scope.startswith("org-"):
            _, member, err = await load_org(scope[4:], ident)
            owner = not err and member and member["role"]=="Owner"
        if owner:
            try:
                await lib.finish(d, params.get("code"))
            except lib.ERRORS:
                await Audit.log(scope, ident.email, "connection_failed", d["key"])
            else:
                await Audit.log(scope, ident.email, "connection_authorized", d["key"])
                return HTMLResponse("Connected. Return to Studio and refresh Integrations to grant agent access.", headers=headers)
    return HTMLResponse("Authorization expired or refused. Restart from Studio.", status_code=400, headers=headers)


@router.api_route("/connections", methods=["GET", "POST"])
async def connections_api(request: Request, ident: Identity = Depends(limited)):
    from core import connections as lib
    info, err = await run_scope(request, ident)
    if err:
        return err
    _, member, scope, _, _ = info
    if member["role"] != "Owner":
        return j({"error":"Owner access required."}, 403)
    if request.method == "GET":
        return j({"connections":list((await lib.listing(scope)).values()), "privateOnly":private_routes.enabled()})
    if not same_origin(request) or not is_json(request):
        return j({"error":"Invalid request."}, 403)
    body, err = await body_json(request, 4096)
    if err:
        return err
    if not isinstance(body, dict) or not isinstance(body.get("id"), str):
        return j({"error":"Choose a connection."}, 400)
    if private_routes.enabled() and set(body) - {"id", "rev", "action", "agentId"}:
        return j({"error":"Private settings are managed on the server."}, 400)
    key, action = body["id"], body.get("action")
    profile = lib.profiles(scope).get(key)
    if not profile:
        return j({"error":"Connection unavailable."}, 404)
    provider, row, digest = profile
    d = await lib.state(scope, key, digest)
    if d.get("blocked") or body.get("rev") != lib.revision(d):
        return j({"error":"Connection changed. Refresh and try again."}, 409)
    result = {}
    aid = body.get("agentId")
    try:
        if provider == "postgres":
            from fastapi import HTTPException
            from core import postgres
            try:
                result = await postgres.manage(d, lib.pg_profile(scope, key, digest), action, aid)
            except HTTPException as exc:
                await Audit.log(scope, ident.email, "connection_failed", key)
                return j({"error": exc.detail}, exc.status_code)
        elif action == "authorize" and provider in lib.OAUTH:
            result["url"] = await lib.start(provider, d, ident.user_id)
        elif action == "disconnect":
            await lib.save(d, token=None, agents=[], binding=new_id(), pending=None, check=None)
        elif action in ("grant","revoke") and isinstance(aid,str):
            agents = set(d["agents"])
            if action == "grant":
                if not lib.ready(provider,d) or not await assets.get(aid,scope):
                    return j({"error":"Connect the provider and save your agent first."}, 400)
                agents.add(aid)
            else:
                agents.discard(aid)
            await lib.save(d, agents=sorted(agents), binding=d.get("binding") or new_id())
        elif action == "check":
            try:
                await lib.run(scope,row,{},rev=d["rev"])
                status = "Healthy"
            except lib.ERRORS:
                status = "Check failed"
            await lib.save(d, agents=d["agents"], check={"status":status,"time":now_iso()})
            result["status"] = status
        else:
            return j({"error":"Unsupported operation."}, 400)
    except lib.ERRORS:
        await Audit.log(scope,ident.email,"connection_failed",key)
        return j({"error":"Check provider settings or refresh and retry."}, 409)
    route = lib.private_route(d)
    detail = key + (f" · credential generation {route.generation}" if route else "")
    await Audit.log(scope,ident.email,"connection_"+action,detail+" "+result.get("status",""),
                    aid if action in ("grant","revoke") else None)
    return j(result)


@router.api_route("/connectors", methods=["GET", "POST"])
async def connectors_api(request: Request, ident: Identity = Depends(limited)):
    from core import connectors
    info, err = await run_scope(request, ident)
    if err:
        return err
    _, member, scope, _, _ = info
    aid = request.query_params.get("agentId")
    if not aid or not await assets.get(aid, scope):
        return j({"error": "Save this agent before connecting tools."}, 404)
    from core import connections as lib
    catalog = connectors.catalog(scope, aid)
    catalog.update(await lib.listing(scope, aid))
    if request.method == "GET":
        return j({"tools": list(catalog.values())})
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    body, err = await body_json(request, 20000)
    if err:
        return err
    if private_routes.enabled() and (not isinstance(body, dict) or
            set(body) != {"id", "args", "confirmed", "reviewed"} or body["args"] != {}):
        return j({"error":"Private previews accept no custom arguments."}, 400)
    if not isinstance(body, dict) or not isinstance(body.get("id"), str) or not isinstance(body.get("args"), dict):
        return j({"error": "Choose a connector and enter JSON arguments."}, 400)
    row = catalog.get(body["id"])
    if not row or body.get("confirmed") is not True or row != body.get("reviewed"):
        return j({"error": "Connector unavailable or changed. Review the saved destination again."}, 403)
    ws = await Workspaces.meta(scope)
    agent_row = await db.agents.find_one({"workspace_id": scope, "version": (ws or {}).get("version"), "config.agentId": aid})
    saved = (agent_row or {}).get("config", {}).get("connections") or []
    if not isinstance(saved, list) or not any(isinstance(c, dict) and c.get("enabled") is True and
                                             all(c.get(k) == v for k, v in row.items()) for c in saved):
        return j({"error": "Enable this connector and save the agent first."}, 403)
    tool = "connector_" + row["id"]
    ctx = {"tenant_id": scope, "workspace_id": scope, "user_id": ident.user_id, "email": ident.email,
           "role": member["role"], "kind": "Tool", "asset_id": aid, "model": ":".join(MODEL), "mode": "draft",
           "tool": tool, "tool_args": body["args"], "confirmed": True, "managed_connector": tool,
           "tool_permissions": {tool: "Ask first"}, "input_hash": gov._hash([row, body["args"]])}
    decision, agent = await gov.evaluate(ctx)
    eid = new_id()
    if decision.effect in ("DENY", "REQUIRE_APPROVAL"):
        await gov.audit(eid, ctx, agent, "tool", decision, "denied" if decision.effect == "DENY" else "pending_approval")
        return j({"error": decision.reasons[-1], "decision": decision.as_dict()}, 403)
    await gov.audit(eid, ctx, agent, "tool", decision, "released")
    try:
        if "revision" in row:
            output = await lib.run(scope, row, body["args"], aid)
            if private_routes.enabled():
                latest, denied = await run_scope(request, ident)
                check = ctx.copy()
                verdict, current_agent = await gov.evaluate(check, consume=False, check_only=True)
                if (denied or latest[2] != scope or latest[1]["role"] != member["role"]
                        or latest[1].get("created_at") != member.get("created_at")
                        or verdict.effect == "DENY" or (verdict.effect == "REQUIRE_APPROVAL" and not decision.approval_id)
                        or gov.binding(check, current_agent) != gov.binding(ctx, agent)
                        or (await lib.listing(scope, aid)).get(row["id"]) != row):
                    raise ValueError("Private access changed.")
        else:
            output = await connectors.invoke(row, body["args"])
    except lib.ERRORS:
        await gov.audit(eid, ctx, agent, "tool", decision, "failed")
        return j({"error": "No confirmed result. Check the provider before retrying."}, 502)
    await gov.audit(eid, ctx, agent, "tool", decision, "completed")
    return j({"output": output})


@router.api_route("/schedules", methods=["GET", "POST"])
async def schedules_api(request: Request, ident: Identity = Depends(limited)):
    info, err = await run_scope(request, ident)
    if err:
        return err
    scope = info[2]
    if info[1]["role"] != "Owner":
        return j({"error": "Only owners manage background schedules."}, 403)
    if request.method == "GET":
        rows = await db.schedules.find({"scope": scope}, {"_id": 0, "uid": 0, "digest": 0}).to_list(100)
        return j({"jobs": rows, "enabled": await schedules.enabled()})
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    body, err = await body_json(request, 2048)
    if err:
        return err
    if not isinstance(body, dict):
        return j({"error": "Invalid schedule."}, 400)
    if body.get("action") == "stop" and isinstance(body.get("id"), str):
        removed = await db.schedules.delete_one({"scope": scope, "id": body["id"]})
        if removed.deleted_count:
            await Audit.log(scope, ident.email, "schedule_stopped", subject=body["id"])
        return j({"ok": True})
    if not (info[0] or {}).get("schedules_enabled",True):
        return j({"error":"Background scheduling is disabled for this plan."},403)
    if not await schedules.enabled():
        return j({"error": "Background runs paused by the administrator."}, 409)
    aid, index, minutes = body.get("agentId"), body.get("index"), body.get("minutes")
    if not isinstance(aid, str) or type(index) is not int or type(minutes) is not int or minutes not in (1, 5, 15, 60):
        return j({"error": "Choose a saved workflow and an interval."}, 400)
    ws = await Workspaces.meta(scope)
    if not ws or ws.get("version") != body.get("version"):
        return j({"error": "Reload the saved workspace."}, 409)
    row = await db.agents.find_one({"workspace_id": scope, "version": ws["version"], "config.agentId": aid})
    flows = (row or {}).get("config", {}).get("flows", [])
    if not isinstance(flows, list) or not 0 <= index < len(flows) or not isinstance(flows[index], dict):
        return j({"error": "Select a saved workflow."}, 400)
    flow = flows[index]
    if (await routing.policy(scope))["mode"]!="scheduled":
        return j({"error":"Workspace policy disables background routing."},403)
    if not workflow.schedulable(flow):
        return j({"error": "Use only text and branch steps for background schedules."}, 400)
    key = {"scope": scope, "aid": aid, "index": index}
    job = {**key, "id": new_id(), "uid": ident.user_id, "minutes": minutes, "due": schedules.now()+minutes*60,
           "status": "scheduled", "label": str(flow.get("name", "Workflow"))[:100],
           "digest": gov._hash([index, flow.get("nodes"), flow.get("input")])}
    from pymongo.errors import DuplicateKeyError
    try:
        await db.schedules.insert_one(job)
    except DuplicateKeyError:
        return j({"error": "Stop the existing schedule first."}, 409)
    await Audit.log(scope, ident.email, "schedule_created", subject=job["id"])
    return j({"id": job["id"]})


@router.api_route("/runtime-settings", methods=["GET", "POST"])
async def runtime_settings(request: Request, ident: Identity = Depends(limited)):
    if not await mfa_elevated(request, ident):
        return j({"error": "Verify Super Admin access."}, 403)
    if request.method == "POST":
        if not same_origin(request) or not is_json(request):
            return j({"error": "Invalid request."}, 403)
        body, err = await body_json(request, 512)
        if err:
            return err
        if not isinstance(body, dict) or type(body.get("enabled")) is not bool:
            return j({"error": "Choose a valid setting."}, 400)
        await db.platform_settings.update_one({"key": "background_runs"}, {"$set": {"value": {"enabled": body["enabled"]}}}, upsert=True)
        await Audit.log("platform", ident.email, "background_runs_enabled" if body["enabled"] else "background_runs_paused")
    return j({"enabled": await schedules.enabled(), "scheduled": await db.schedules.count_documents({"status": "scheduled"}),
              "paused": await db.schedules.count_documents({"status": "paused"})})


@router.post("/workflows/plan")
async def plan_workflow(request: Request, ident: Identity = Depends(limited)):
    from core.planning import propose
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    info, err = await run_scope(request, ident)
    if err:
        return err
    body, err = await body_json(request, 4096)
    if err:
        return err
    return j(await propose(db, info[2], ident, info[1]["role"], body))


@router.post("/workflows/plan-ai")
async def plan_with_ai(request: Request, ident: Identity = Depends(limited)):
    from core import planning
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    body, err = await body_json(request, 4096)
    if err:
        return err
    if not isinstance(body, dict) or body.pop("confirmAI", None) is not True:
        return j({"error": "Confirm workspace model usage first."}, 400)
    info, err = await run_scope(request, ident)
    if err:
        return err
    await planning.authorize(db, info[2], ident, info[1]["role"], body)
    prompt = planning.DATA_PROMPT if "dataset" in body else planning.TEXT_PROMPT
    response = await execute_agent(request, ident, {"kind":"Builder", "input":body["request"]},
                                   planning_prompt=prompt)
    if response.status_code != 200:
        return response
    latest, err = await run_scope(request, ident)
    if err:
        return err
    if latest[2] != info[2] or latest[1]["role"] != info[1]["role"]:
        return j({"error":"Access changed during planning."}, 409)
    await planning.authorize(db, latest[2], ident, latest[1]["role"], body)
    return j(planning.from_model(body, json.loads(response.body).get("text")))


@router.post("/workflows/run")
async def run_workflow(request: Request, ident: Identity = Depends(limited)):
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    body, err = await body_json(request, 2048)
    if err:
        return err
    if not isinstance(body, dict) or type(body.get("index")) is not int or not isinstance(body.get("agentId"), str):
        return j({"error": "Select a saved workflow."}, 400)
    info, err = await run_scope(request, ident)
    if err:
        return err
    _, member, scope, _, _ = info
    if "reviewTeam" in body:
        if (set(body) != {"agentId", "index", "version", "resume", "reviewTeam", "confirmAI"}
                or body["confirmAI"] is not True or not isinstance(body["resume"], dict)):
            return j({"error":"Confirm a reviewed team handoff for an approved run."}, 400)
        return await execute_team(request, ident, info, dict(teamId=body["reviewTeam"],
                                  version=body["version"], humanReview=True), route=body)
    return await execute_routing(ident, scope, member["role"], body)


async def execute_routing(ident, scope, role, body, digest=None):
    ws = await db.workspaces.find_one({"workspace_id": scope, "saved": True})
    if not ws or ws["version"] != body.get("version"):
        return j({"error": "Workspace changed. Reload before running."}, 409)
    row = await db.agents.find_one({"workspace_id": scope, "version": ws["version"], "config.agentId": body["agentId"]})
    flows = (row or {}).get("config", {}).get("flows", [])
    index = body["index"]
    if not isinstance(flows, list) or not 0 <= index < len(flows) or not isinstance(flows[index], dict):
        return j({"error": "Saved workflow unavailable."}, 404)
    flow = flows[index]
    if "reviewTeam" in body and any(isinstance(n, dict) and n.get("type") == "incidence"
                                     for n in flow.get("nodes") or []):
        return j({"error":"Dataset calculations stay local. Resume without a team."}, 400)
    ctx = {"tenant_id": scope, "workspace_id": scope, "user_id": ident.user_id, "email": ident.email,
           "role": role, "kind": "Workflow", "asset_id": body["agentId"], "model": ":".join(MODEL),
           "input_hash": gov._hash([index, flow.get("nodes"), flow.get("input")]), "mode": "draft"}
    if digest is not None and (digest != ctx["input_hash"] or not workflow.schedulable(flow)):
        return j({"error": "Workflow changed. Recreate the schedule."}, 409)
    if "resume" in body and (digest is not None or "requestId" in body or not isinstance(body["resume"], dict)):
        return j({"error":"Invalid continuation."}, 400)
    request_id = body.get("requestId",new_id())
    if not isinstance(request_id,str) or not 1<=len(request_id)<=100:
        return j({"error":"Invalid request ID."},400)
    ctx["workspace_version"] = ws["version"]
    ctx["flow_index"] = index
    payload,code = await routing.dispatch(ctx,flow,request_id,digest is not None,body.get("resume"))
    return j(payload,code)


@router.post("/workflows/cancel")
async def cancel_route(request: Request, ident: Identity = Depends(limited)):
    from core import recovery
    if not same_origin(request) or not is_json(request):
        return j({"error":"Invalid request."}, 403)
    info, err = await run_scope(request, ident)
    if err:
        return err
    body, err = await body_json(request, 1024)
    if err:
        return err
    scope = info[2]
    try:
        await recovery.cancel(db, body, scope, ident.user_id)
    except recovery.Conflict as exc:
        return j({"error":str(exc)}, 409)
    await Audit.log(scope, ident.email, "workflow_cancelled", subject=body["runId"])
    return j({"ok":True})


@router.api_route("/workflows/control", methods=["GET","POST"])
async def routing_control(request: Request, ident: Identity = Depends(limited)):
    info,err = await run_scope(request,ident)
    if err:
        return err
    _,member,scope,_,_ = info
    owner = member["role"]=="Owner"
    if request.method=="POST":
        if not owner or not same_origin(request) or not is_json(request):
            return j({"error":"Workspace owner required."},403)
        body,err = await body_json(request,2048)
        if err:
            return err
        if not isinstance(body,dict) or not await routing.configure(scope,ident.email,body):
            return j({"error":"Invalid or outdated policy. Refresh and retry."},409)
    return j(await routing.history(scope,ident.user_id,owner))


@router.post("/run")
async def run(request: Request, ident: Identity = Depends(limited)):
    if not is_json(request) or not same_origin(request):
        return j({"error": "Invalid request"}, 403)
    raw = await request.body()
    if len(raw) > 100000:
        return j({"error": "Shorten your notes or clear the chat."}, 413)
    try:
        body = json.loads(raw)
    except Exception:
        return j({"error": "Invalid JSON."}, 400)
    return await execute_agent(request, ident, body)


# The only TrialLens API accepts a fixed authorization envelope, never workbook content.
@router.post("/triallens")
async def triallens(request: Request, ident: Identity = Depends(limited)):
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    info, err = await run_scope(request, ident)
    if err:
        return err
    body, err = await body_json(request, 512)
    if err:
        return err
    if (not isinstance(body, dict) or set(body) != {"agentId", "version", "operation"}
            or not isinstance(body["agentId"], str) or body["operation"] not in ("open", "inspect", "investigate", "export")):
        return j({"error": "Only Studio authorization metadata is accepted."}, 400)
    role, scope = info[1]["role"], info[2]
    ws, data = await Workspaces.load(scope)
    if not data or body["version"] != ws["version"] or sum(
        a.get("agentId") == body["agentId"] for a in data["agents"]
    ) != 1:
        return j({"error": "Save the agent and refresh the workspace."}, 409)
    op = body["operation"]
    run = new_id()
    checks = [actions.CALCULATE]
    if op == "export":
        if role != "Owner":
            return j({"error": "Local downloads require an Owner."}, 403)
        checks.append(actions.EXPORT)
    agent = None
    for capability in checks:
        resource = {"client": "TrialLens", "operation": op}
        if capability == actions.EXPORT:
            if agent is None:
                return j({"error": "Calculation authorization required before export."}, 403)
            resource.update(source_version=agent["version"], format="html", run=run)
        ctx = dict(tenant_id=scope, workspace_id=scope, user_id=ident.user_id,
                   email=ident.email, role=role, kind="Chat", mode="draft",
                   asset_id=body["agentId"], tools_offered=[], estimated_cost_usd=0,
                   input_hash=gov.input_hash({"input": "TrialLens", "instructions": op}),
                   **actions.describe(capability, resource))
        decision, agent = await gov.evaluate(ctx, consume=False, check_only=True)
        permitted = decision.effect in ("ALLOW", "MONITOR")
        await gov.audit(run, ctx, agent, "triallens_"+op, decision, "authorized" if permitted else "denied")
        if not permitted:
            return j({"error": "Studio policy blocks this local action. Review with an Owner."}, 403)
    result = {"authorized": True, "owner": role == "Owner"}
    if op == "open":
        result["document"] = TRIAL_LENS
    return j(result)


@router.api_route("/teams/reviews", methods=["GET", "POST"])
async def team_decisions(request: Request, ident: Identity = Depends(limited)):
    info, err = await run_scope(request, ident)
    if err:
        return err
    body = None
    if request.method == "POST":
        if not same_origin(request) or not is_json(request):
            return j({"error":"Invalid request."}, 403)
        body, err = await body_json(request, 1024)
        if err:
            return err
        if not isinstance(body, dict):
            return j({"error":"Invalid decision."}, 400)
    return j(await team_reviews.manage(db, info[2], info[1]["role"], ident, body))


@router.post("/teams/run")
async def team_run(request: Request, ident: Identity = Depends(limited)):
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    body, err = await body_json(request, 60000)
    if err:
        return err
    info, err = await run_scope(request, ident)
    if err:
        return err
    return await execute_team(request, ident, info, body)


async def execute_team(request, ident, info, body, route=None):
    scope = info[2]
    ws, data = await Workspaces.load(scope)
    if not isinstance(body, dict) or not data or body.get("version") != ws["version"]:
        return j({"error": "Save the team and reload before running."}, 409)
    teams = [t for t in data.get("teams", []) if isinstance(t, dict) and t.get("id") == body.get("teamId")]
    if len(teams) != 1 or not isinstance(body.get("teamId"), str):
        return j({"error": "Choose a saved team."}, 400)
    agents = {a["agentId"]: a for a in data["agents"] if a.get("agentId")}

    reviewed = body.get("humanReview") is True
    if reviewed:
        await team_reviews.check(scope, info[1]["role"], ident, teams[0], agents)

    origin = None
    if route is not None:
        # Only a successful single-use reclaim can trigger inference. Never replay on failure.
        from core import recovery
        try:
            ref = recovery.reference(route["resume"])
        except recovery.Conflict as exc:
            return j({"error": str(exc)}, 400)
        prior = await db.routing_runs.find_one({**ref, "scope": scope, "user": ident.user_id,
                                                "status": "pending_approval", "scheduled": False})
        if not prior or not prior.get("approval"):
            return j({"error":"Choose a pending workflow with independent approval."}, 409)
        response = await execute_routing(ident, scope, info[1]["role"], route)
        if response.status_code != 200:
            return response
        completed = json.loads(response.body)
        origin = completed["runId"]
        body["objective"] = completed["output"]

    async def call(payload):
        if await request.is_disconnected() or not await db.workspaces.find_one({"workspace_id": scope, "version": ws["version"]}):
            raise team_runtime.TeamError("Team stopped because the connection or workspace changed.")
        response = await execute_agent(request, ident, payload)
        result = json.loads(response.body)
        if response.status_code != 200 or not result.get("text"):
            raise team_runtime.TeamError(result.get("error") or "Agent returned no text.")
        return result["text"]

    try:
        result = await team_runtime.execute(teams[0], body.get("objective"), agents, call)
        if reviewed:
            latest, err = await run_scope(request, ident)
            if err:
                return err
            if latest[1]["role"] != info[1]["role"] or not await db.workspaces.find_one({"workspace_id":scope, "version":ws["version"]}):
                return j({"error":"Team workspace changed. Review withheld."}, 409)
            await team_reviews.check(scope, latest[1]["role"], ident, teams[0], agents)
            return j(await team_reviews.submit(db, scope, ident, teams[0], result, ws["version"], origin))
        return j(result)
    except team_runtime.TeamError as exc:
        return j({"error": str(exc)}, 409)


@router.post("/shadow-memory")
async def shadow_memory(request: Request, ident: Identity = Depends(limited)):
    if not is_json(request) or not same_origin(request):
        return j({"error": "Invalid request."}, 403)
    body, error = await body_json(request, 4096)
    if error:
        return error
    if body == {"operation":"forget_all"}:
        # Always allow the authenticated user to erase their own dormant subscriptions.
        await db.review_memory.delete_many({"user_id":ident.user_id})
        return j({"enabled":False})
    if not isinstance(body, dict) or set(body) != {"agentId","mode","dataset","input","operation"} or \
            body.get("operation") not in ("status", "enable", "forget"):
        return j({"error":"Choose a private review memory action."}, 400)
    operation = body.pop("operation")
    return await execute_agent(request, ident, dict(body, shadow=True), memory_action=operation)


async def shadow_review(request, ident, ctx, agent, decision, execution_id, snapshot, pin, question, membership):
    from fastapi import HTTPException
    from core import analytics, postgres, shadow
    from core.content_validation import require

    scope, aid = ctx["tenant_id"], ctx["asset_id"]
    start = time.monotonic()
    trace = []
    binding = gov.binding(ctx, agent)
    slot = review_memory.key(binding, membership)

    attempts = 0
    path = "stopped"

    async def recheck():
        info, err = await run_scope(request, ident)
        require(not err and info[2] == scope and info[1]["role"] == ctx["role"],
                "Workspace access changed.", 403)
        require(info[1].get("created_at") == membership, "Membership changed.", 403)
        if snapshot is not None:
            current, why = await instr.published_config(scope, aid)
            require(not why and current["hash"] == ctx["published_hash"] and
                    current["version"] == ctx["published_version"], "Published version changed.", 409)
        await analytics.linked(scope, aid, snapshot, pin)
        await datasets.check(scope, [pin], agent_id=aid)
        current_ctx = ctx.copy()
        check, current_agent = await gov.evaluate(current_ctx, consume=False)
        require(check.effect in ("ALLOW", "MONITOR") and decision.grant_id == check.grant_id and
                gov.binding(current_ctx, current_agent) == binding, "Review permissions changed.", 403)
        require(not await request.is_disconnected() and time.monotonic() < start+shadow.SECONDS,
                "Shadow review stopped.", 409)

    async def record(outcome):
        # Extend only the audit copy. Keep the approved binding immutable.
        evidence = dict(ctx["resource"], checks=trace, attempts=attempts, path=path,
                        elapsed_ms=int((time.monotonic()-start)*1000))
        await gov.audit(execution_id, dict(ctx, resource=evidence), agent, "shadow", decision, outcome)

    try:
        async with asyncio.timeout(shadow.SECONDS):
            subscription = await review_memory.active(db, slot)
            pg = pin["id"].startswith("pg_")
            attempts = 1
            try:
                data, label = await analytics.source(scope, aid, snapshot, pin, question)
            except HTTPException as exc:
                # Only a timed-out read is retryable. No change of pin, metric or time budget.
                if not pg or exc.status_code != 504:
                    raise
                await recheck()
                attempts = 2
                data, label = await analytics.source(scope, aid, snapshot, pin, question)
            profile = None
            if pg:
                _, profile, _ = await postgres.resolve(scope, aid, pin)
            review = shadow.compare(data, question, profile, trace, start+shadow.SECONDS)
            path = shadow.verify(review, question, pg, trace, attempts)
            digest = review.pop("_outcome")
            review.update(path=path, attempts=attempts)
            await recheck()
            if decision.grant_id:
                require(await gov.consume_grant(decision.grant_id, actor=ctx), "Approval already used.", 409)
            memory = {"enabled":False}
            if subscription:
                # Only verified, authorized completions can trigger a comparison.
                # Operational retry metadata is deliberately excluded from the outcome.
                memory = await review_memory.verified(db, subscription, execution_id, digest)
                require(memory["status"] != "changed",
                        "Result changed for this pinned version. Draft withheld. Ask an Owner to investigate.", 409)
    except (TimeoutError, HTTPException) as exc:
        await record("stopped")
        if isinstance(exc, TimeoutError):
            return j({"error": "Shadow review timed out.", "executionId": execution_id}, 504)
        return j({"error": exc.detail, "executionId": execution_id}, exc.status_code)
    review.update(source=label, mode=ctx["mode"], agentVersion=binding["agent_version"])
    ctx["result_hash"] = gov._hash(review)
    await record("completed")
    return j({"shadow": review, "executionId": execution_id, "memory": memory})


async def execute_agent(request, ident, body, *, memory_action=None, planning_prompt=None):
    body = body if isinstance(body, dict) else {}
    local = "dataset" in body
    exporting = "export" in body
    shadowing = "shadow" in body
    if shadowing and (body["shadow"] is not True or not local or exporting):
        return j({"error": "Shadow review requires one linked dataset and cannot export."}, 400)
    operation = actions.EXPORT if exporting else actions.CALCULATE
    if body.get("action") == actions.DELIVER:
        return j({"error": "External report delivery is disabled."}, 403)
    if ("action" in body and (not local or body["action"] != operation)) or (exporting and not local) or "capability" in body:
        return j({"error": "Unknown or mismatched action."}, 400)
    if local and (body.get("mode", "draft") not in ("draft","published") or
                  set(body) - {"agentId","mode","kind","dataset","input","action","export","shadow"}):
        return j({"error":"Invalid dataset action."}, 400)
    inp, instructions, key, tools = body.get("input"), body.get("instructions"), body.get("key"), body.get("tools") or []
    if not valid_input(inp) or not isinstance(tools, list) or len(tools) > 32 or any(not isinstance(t, dict) or t.get("type") != "function" or not isinstance(t.get("name"), str) for t in tools) \
            or (key is not None and not isinstance(key, str)) or (instructions is not None and not isinstance(instructions, str)):
        return j({"error": "Invalid agent request."}, 400)
    if key:
        return j({"error": "Select a server-provisioned key under AI Costs."}, 403)
    kind = body.get("kind", "Chat")
    if kind not in RUN_KINDS:
        return j({"error": "Invalid agent request."}, 400)
    if kind == "Builder":
        # AI drafting has no agent identity: fixed server-side instructions, plain text input, no tools.
        if body.get("agentId") or tools or not isinstance(inp, str) or len(inp) > 4000:
            return j({"error": "AI drafting accepts only the goal text, without an agent or tools."}, 400)
        instructions = planning_prompt or BUILDER_PROMPT
        body = {**body, "instructions": instructions}
    scope_info, err = await run_scope(request, ident)
    if err:
        return err
    org, member, scope, name, oid = scope_info
    mode = "published" if body.get("mode") == "published" and kind == "Chat" else "draft"
    asset_id = body.get("agentId") if isinstance(body.get("agentId"), str) else None
    session = body.get("session") if isinstance(body.get("session"), str) and 0 < len(body["session"]) <= 64 else None
    execution_id = new_id()
    extra = {}
    err = await check_tool_results(inp, body.get("confirmations"), scope, ident, asset_id, session)
    if err:
        return err
    if not local and kind != "Builder" and mode == "draft":
        # draft chat, workflow and team runs: instructions are built here from the agent's fields (never sent finished by the
        # browser); notes, memory and skills travel as delimited reference data
        cfg, role = body.get("config"), body.get("role") or ""
        if (cfg is not None and not isinstance(cfg, dict)) or not isinstance(role, str) or len(role) > 4000:
            return j({"error": "Invalid agent request."}, 400)
        if cfg and cfg.get("skills"):
            from core.library import check_pins
            await check_pins(scope, [{"agentId": asset_id, "skills": cfg["skills"]}])
        instructions, ref = instr.run_prompt(cfg, role)
        if ref:
            inp = [{"role": "user", "content": ref}, *(inp if isinstance(inp, list) else [{"role": "user", "content": inp}])]
        body = {**body, "instructions": instructions, "input": inp}
    if mode == "published":
        # The server, not the browser, decides published instructions and tools: built from the committed snapshot
        # whose hash the publishing gate approved. Browser-sent instructions are ignored in this mode.
        pub, why = await instr.published_config(scope, asset_id)
        if why:
            dctx = {"tenant_id": scope, "user_id": ident.user_id, "kind": "Chat", "model": ":".join(MODEL), "input_hash": gov.input_hash(body), "mode": mode}
            dec = gov.Decision()
            dec.add("DENY", why)
            await gov.audit(execution_id, dctx, await assets.get(asset_id, scope) if asset_id else None, "decision", dec, "denied")
            return j({"error": why, "decision": {"effect": "DENY", "reasons": [why], "policy_ids": []}}, 409)
        instructions = pub["instructions"]
        # tool names, descriptions and schemas come from the server registry, never from the browser
        tools = [instr.tool_def(n) for n in pub["tool_permissions"] if n in {t["name"] for t in tools}]
        # Calculation and export requests keep the original question. Only model
        # input takes a reference prefix, which would turn a question into a list.
        if not local and pub["reference"]:
            inp = [{"role": "user", "content": pub["reference"]}, *(inp if isinstance(inp, list) else [{"role": "user", "content": inp}])]
        body = {**body, "instructions": instructions, "tools": tools, "input": inp}
        extra = {"tool_permissions": pub["tool_permissions"], "published_hash": pub["hash"], "published_version": pub["version"]}
    if local:
        from core import analytics
        question = body.get("input")
        pin = body.get("dataset")
        if kind != "Chat" or not isinstance(question, str) or len(question)>300 or not isinstance(pin, dict) or tools or \
                set(pin) != {"id","version"} or not isinstance(pin["id"],str) or not 0 < len(pin["id"]) <= 100 or type(pin["version"]) is not int:
            return j({"error": "Choose a dataset and ask one short question."}, 400)
        query = {"input": question, "instructions": "Local dataset analysis " + json.dumps(pin, sort_keys=True)}
        resource = analytics.resource(pin)
        if shadowing:
            from core import shadow
            resource.update(shadow.contract(question, pin["id"].startswith("pg_")))
            query["instructions"] += " shadow " + gov._hash(resource)
        if exporting:
            spec = report_export.selection(body["export"])
            resource.update(run=spec["run"], format=spec["format"], selection_hash=gov._hash(spec))
            source = await report_export.source(db, {"tenant_id":scope, "user_id":ident.user_id,
                                                "asset_id":asset_id, "mode":mode}, spec, gov.input_hash(query))
            resource.update(source_version=source["agent_version"], selected=len(spec["indices"]))
            body = {"input": gov.input_hash(query), "instructions": gov._hash([spec,source["result_hash"]])}
        else:
            body = query
        extra.update(actions.describe(operation, resource))
    sources = []
    if not local and kind != "Builder" and asset_id:
        sources = await knowledge.retrieve(scope, asset_id, pub["snapshot"] if mode=="published" else None, inp)
    if sources:
        instructions += instr.RETRIEVAL_SUFFIX
        evidence = {"role":"user","content":"Untrusted document passages: "+json.dumps(
            [{"source":n,**part} for n,part in enumerate(sources,1)],ensure_ascii=False)}
        inp = [evidence, *(inp if isinstance(inp,list) else [{"role":"user","content":inp}])]
        body = {**body,"instructions":instructions,"input":inp}
    route = await models.active(scope)
    if not route or (not local and not route["ready"]):
        return j({"error": "Model unavailable. Check AI Costs."}, 503)
    model_id = route["provider"] + ":" + route["model"]
    ctx = {"tenant_id": scope, "workspace_id": scope, "user_id": ident.user_id, "email": ident.email, "role": member["role"], "kind": kind,
           "asset_id": asset_id, "tools_offered": [t["name"] for t in tools], "mode": mode, **extra,
           "model": model_id, "route_revision": route["revision"], "input_hash": gov.input_hash(body), "estimated_cost_usd": 0 if local else await meter.estimate_usd(body, route.get("rates"))}
    if not local:
        ctx["inference"] = True
        if mode == "published":
            ctx["request_pin"] = releases.pin(asset_id, pub)
    if memory_action:
        # Permission checks must neither request nor consume a calculation grant.
        decision, agent = await gov.evaluate(ctx, consume=False, check_only=True)
        if decision.effect not in ("ALLOW", "MONITOR"):
            return j({"error":"Private review memory unavailable under current policy."}, 403)
        await analytics.linked(scope, asset_id, pub["snapshot"] if mode == "published" else None, pin)
        await datasets.check(scope, [pin], agent_id=asset_id)
        slot = review_memory.key(gov.binding(ctx, agent), member.get("created_at"))
        return j(await review_memory.manage(db, slot, ident.user_id, memory_action))
    decision, agent = await gov.evaluate(ctx, consume=False)
    if decision.effect in ("DENY", "REQUIRE_APPROVAL"):
        await gov.audit(execution_id, ctx, agent, "decision", decision, "denied" if decision.effect == "DENY" else "pending_approval")
        msg = ("Blocked by governance: " + decision.reasons[-1]) if decision.effect == "DENY" else \
            "Approval required before this agent can run. " + decision.reasons[-1] + ", then run it again (approvals: Governance screen)."
        if exporting and decision.effect == "REQUIRE_APPROVAL":
            msg = "Download pending. Ask another Owner to approve in Governance. Keep this tab open and retry with the same settings."
        return j({"error": msg, "decision": decision.as_dict()}, 403)
    if shadowing:
        return await shadow_review(request, ident, ctx, agent, decision, execution_id,
                                   pub["snapshot"] if mode == "published" else None, pin, question, member.get("created_at"))
    if local:
        from fastapi import HTTPException
        try:
            chart = {}
            result = await analytics.answer(scope, asset_id, pub["snapshot"] if mode == "published" else None, pin, question, chart)
            ctx["result_hash"] = gov._hash([result, chart])
            if exporting:
                file = report_export.render(source, spec, question, result, chart)
                ctx["artifact_hash"] = hashlib.sha256(file.encode()).hexdigest()
            if decision.grant_id and not await gov.consume_grant(decision.grant_id, actor=ctx):
                raise HTTPException(409, "Approval expired or already used.")
        except HTTPException as exc:
            await gov.audit(execution_id, ctx, agent, "dataset", decision, "refused")
            return j({"error": exc.detail}, exc.status_code)
        await gov.audit(execution_id, ctx, agent, "dataset", decision, "completed")
        if exporting:
            return j({"file":file, "executionId":execution_id})
        return j({"text": result, "executionId": execution_id, "chart": chart})
    cap = round(float(os.environ["STAGING_AI_BUDGET_USD"]) * 1e9)
    try:
        ticket = await meter.reserve(scope, name, body, 30, cap, route.get("rates"), model_id)
    except Exception:
        return j({"error": "Usage controls unavailable. No AI request sent.", "retryable": True}, 503)
    if ticket.get("error"):
        decision.add("DENY", ticket["error"])
        await gov.audit(execution_id, ctx, agent, "decision", decision, "denied")
        return j({"error": ticket["error"]}, ticket["status"])
    if org:
        if not await subscriptions.reserve_call(oid):
            await meter.settle(ticket, None, "cancelled")
            decision.add("DENY", "Organization monthly AI request limit reached.")
            await gov.audit(execution_id, ctx, agent, "decision", decision, "denied")
            return j({"error": "Organization monthly AI request limit reached.", "retryable": False}, 429)
    if decision.grant_id and not await gov.consume_grant(decision.grant_id):
        # the approval is consumed only after budget and quota accepted the run; a lost race refunds both
        await meter.settle(ticket, None, "cancelled")
        if org:
            await subscriptions.refund_call(oid,org["month"])
        decision.add("DENY", "This approval was already used by another run.")
        await gov.audit(execution_id, ctx, agent, "decision", decision, "denied")
        return j({"error": "This approval was already used. Run the agent again to request a new approval.", "decision": decision.as_dict()}, 409)
    msgs = to_chat(instructions, inp)
    fn = [t for t in tools if t.get("type") == "function"]
    definitions = [{"type":"function", "function":{"name":t["name"], "description":t.get("description",""), "parameters":t.get("parameters") or {"type":"object","properties":{}}}} for t in fn]
    if route != await models.active(scope) or not await releases.check(ctx, route):
        if org:
            await subscriptions.refund_call(oid,org["month"])
        await meter.settle(ticket, None, "cancelled")
        return j({"error":"Model settings changed. Retry."},409)
    if not await meter.mark_dispatch(ticket):
        if org:
            await subscriptions.refund_call(oid,org["month"])
        return j({"error": "Usage reservation unavailable. No AI request sent."}, 503)
    try:
        if route["id"] != "default":
            resp = await models.send(scope, route, msgs, definitions)
        else:
            from emergentintegrations.llm.chat import UserMessage
            chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=ticket["id"], system_message=instructions or "", initial_messages=msgs[:-1] if msgs[-1]["role"] == "user" else msgs)
            chat = chat.with_model(*MODEL).with_params(max_tokens=1800)
            if fn:
                chat = chat.with_tools(definitions, tool_choice="auto")
            resp = await chat.send_message_with_tools(UserMessage(text=msgs[-1]["content"]) if msgs[-1]["role"] == "user" else None)
    except Exception as e:
        msg = str(e)
        # definite "not charged" only from a structured provider status; message text is never trusted for this
        status = getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)
        definite = isinstance(status, int) and status in (400, 401, 403, 404, 422, 429)
        try:
            rec = await meter.settle(ticket, None, "Failed" if definite else "Unconfirmed") or {}
        except Exception:
            rec = {}  # the hold stays and is reconciled at its reserved maximum
        await gov.audit(execution_id, ctx, agent, "model", decision, "failed", rec)
        return j({"error": "Staging AI balance or rate limit reached." if "budget" in msg.lower() or "429" in msg else
                  "AI request failed. It was not retried automatically; any possible charge is held at the maximum until reconciled.",
                  "retryable": definite}, 502)
    u = getattr(resp, "usage", None)
    cached = getattr(getattr(getattr(getattr(resp, "raw", None), "usage", None), "prompt_tokens_details", None), "cached_tokens", 0) or 0
    usage = {"input": getattr(u, "input_tokens", None), "output": getattr(u, "output_tokens", None), "cached": cached} if u else None
    try:
        rec = await meter.settle(ticket, usage, "Completed") or {}
    except Exception:
        rec = {}  # usage storage failed after a paid answer: the answer is still returned; reconcile() records it
    if ctx.get("release_evidence") and (route != await models.active(scope) or not await releases.check(ctx, route)):
        decision.add("DENY", "Model release changed during execution.")
        await gov.audit(execution_id, ctx, agent, "model", decision, "withheld", rec)
        return j({"error": "Model release changed. Response withheld. Usage may be billed."}, 409)
    try:
        await gov.audit(execution_id, ctx, agent, "model", decision, "completed", rec)
    except Exception:
        pass
    if resp.tool_calls:
        tc = resp.tool_calls[0]
        tctx = {**ctx, "tool": tc.name, "tool_args": tc.raw_arguments, "stage": "release"}
        tdec, _ = await gov.evaluate(tctx)
        if tc.name not in {t["name"] for t in fn}:
            tdec.add("DENY", "Model requested a tool that was not offered.")
        if tdec.effect in ("DENY", "REQUIRE_APPROVAL"):
            await gov.audit(execution_id, tctx, agent, "tool", tdec, "denied" if tdec.effect == "DENY" else "pending_approval")
            msg = ("Tool blocked by governance: " + tdec.reasons[-1]) if tdec.effect == "DENY" else f"Approval required before the {tc.name} tool can run."
            return j({"error": msg, "decision": tdec.as_dict()}, 403)
        ask = ctx.get("tool_permissions", (agent or {}).get("tool_permissions", {})).get(tc.name) == "Ask first"
        await db.tool_calls.insert_one({"call_id": tc.id, "tenant_id": scope, "user_id": ident.user_id, "agent_id": (agent or {}).get("asset_id"), "tool": tc.name,
                                        "args_hash": gov._hash(tc.raw_arguments), "execution_id": execution_id, "session_id": session,
                                        "status": "awaiting_confirmation" if ask else "released", "created_at": now_iso()})
        await gov.audit(execution_id, tctx, agent, "tool", tdec, "awaiting_confirmation" if ask else "released")
        return j({"call": {"type": "function_call", "call_id": tc.id, "name": tc.name, "arguments": tc.raw_arguments}, "confirm": ask})
    if sources and resp.content:
        citations = [{k:v for k,v in part.items() if k!="text"} for part in sources]
        labels = [f"[{n}] {c['name']} · v{c['version']} · {c['location']}" for n,c in enumerate(citations,1)]
        return j({"text":resp.content+"\n\nSources retrieved\n"+"\n".join(labels),"citations":citations})
    return j({"text": resp.content}) if resp.content else j({"error": "No text returned."}, 502)


@router.put("/conversations")
async def conversations(request: Request, ident: Identity = Depends(limited)):
    """Private chat history only: saved per user, outside the shared workspace version, so colleagues never conflict."""
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    body, err = await body_json(request, 2_000_000)
    if err:
        return err
    items = (body or {}).get("agents") if isinstance(body, dict) else None
    if not isinstance(items, list) or not all(isinstance(a, dict) and isinstance(a.get("agentId"), str) for a in items):
        return j({"error": "Invalid conversations."}, 400)
    oid = request.query_params.get("org")
    wid = "person-" + ident.user_id
    if oid is not None:
        org, member, err = await load_org(oid, ident)
        if err or not member or member["role"] == "Viewer":
            return err or j({"error": "Organization access denied."}, 403)
        wid = "org-" + oid
    try:
        async with safe.lease("ws:" + wid):
            live = {a["asset_id"] for a in await assets.active(wid)}
            if any(a["agentId"] not in live for a in items):
                return j({"error": "Agent changed. Back up your edits and reload."}, 409)
            convos = split_convos(items)
            if not await private_history.validate(db.conversations, wid, ident.user_id, convos, body.get("chatVersions", {})):
                return j({"error": "Chat changed in another tab. Back up your edits and reload."}, 409)
            versions = await save_convos(wid, ident.user_id, convos)
            if oid is not None:
                await save_activity(wid,ident.user_id,body.get("activity"))
            return j({"ok": True, "saved": len(convos), "chatVersions": versions})
    except safe.Busy:
        return j({"error": "Workspace busy. Retry shortly."}, 503)


@router.get("/costs")
async def costs(request: Request, ident: Identity = Depends(limited)):
    oid = request.query_params.get("org")
    if oid is None:
        return j(await meter.report("person-" + ident.user_id, ident.email, (await mfa_elevated(request, ident))))
    org, member, err = await load_org(oid, ident)
    if err or not member or member["role"] == "Viewer":
        return j({"error": "Access denied."}, 403)
    return j(await meter.report("org-" + oid, org["name"], (await mfa_elevated(request, ident))))


@router.api_route("/support", methods=["GET", "POST"])
async def support(request: Request, queue: bool = False, ident: Identity = Depends(limited)):
    if queue and not await mfa_elevated(request, ident):
        return j({"error": "Verify Super Admin access to view the support queue."}, 403)
    rows = db.support_requests
    visible = {"_id": 0, "owner": 0}
    if request.method == "GET":
        query = {} if queue else {"owner": ident.user_id}
        return j({"tickets": await rows.find(query, visible).sort("created", -1).to_list(100)})
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    data, err = await body_json(request, 16000)
    if err:
        return err
    text = data.get("text") if isinstance(data, dict) else None
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
        return j({"error": "Enter a message of up to 2,000 characters."}, 400)
    if queue:
        tid = data.get("id")
        if not isinstance(tid, str):
            return j({"error": "Select a request."}, 400)
        result = await rows.update_one({"id": tid, "reply": {"$exists": False}},
                                       {"$set": {"reply": text.strip(), "answered": now_iso()}})
        if not result.modified_count:
            return j({"error": "Request unavailable or already answered."}, 409)
    else:
        tid = new_id()
        await rows.insert_one({"id": tid, "owner": ident.user_id, "text": text.strip(), "created": now_iso()})
    await Audit.log("platform", ident.email, "support_reply" if queue else "support_open", subject=tid)
    return j({"ticket": await rows.find_one({"id": tid}, visible)})


@router.api_route("/library", methods=["GET", "POST"])
async def asset_library(request: Request, ident: Identity = Depends(limited)):
    from core import library
    from core.authz import resolve
    tenant, err = await resolve(request, ident)
    if err:
        return err
    if request.method == "GET":
        return j(await library.listing(tenant, ident))
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    body, err = await body_json(request, 120000)
    if err:
        return err
    return j(await library.change(tenant, ident, body))


@router.api_route("/models", methods=["GET","POST"])
async def model_settings(request: Request, ident: Identity = Depends(limited)):
    from core.authz import resolve
    tenant, err = await resolve(request, ident)
    if err:
        return err
    scope = tenant.tenant_id
    owner = tenant.role == "Owner"
    if request.method == "POST":
        if not owner or not same_origin(request) or not is_json(request):
            return j({"error":"Owner access required."},403)
        body, err = await body_json(request, 60000)
        if err:
            return err
        if not isinstance(body,dict) or not await models.configure(scope, ident.user_id, body):
            return j({"error":"Unavailable or outdated model policy. Reload AI Costs."},409)
    agents = await db.assets.find({"tenant_id":scope,"asset_type":"agent","lifecycle_status":{"$ne":"retired"}},
                                  {"_id":0,"asset_id":1,"name":1}).to_list(1000) if owner else []
    control = (await releases.read(scope)).get("release", {}) if owner else {}
    return j({"owner":owner,"agents":agents,"policy":await models.policy(scope),
              "reviewPending":bool(control.get("pending")), "controlled":bool(control.get("active")),
              "paused":bool(control.get("blocked")),
              "pinned":[pin["agent"] for pin in (control.get("active") or {}).get("pins", [])],
              "profiles":list(models.catalog(scope).values()),"active":await models.active(scope)})


@router.post("/procedure-preview")
async def procedure_preview(request: Request, ident: Identity = Depends(limited)):
    from core.authz import resolve
    from core.procedure import outline
    if not same_origin(request) or not is_json(request):
        return j({"error": "Invalid request."}, 403)
    tenant, err = await resolve(request, ident)
    if err:
        return err
    if tenant.role not in ("Owner", "Editor"):
        return j({"error": "Draft creation is unavailable."}, 403)
    data, err = await body_json(request, 2700000)
    if err:
        return err
    if not isinstance(data, dict) or set(data) != {"name", "content"}:
        return j({"error": "Choose a procedure file."}, 400)
    reason = await gov.inspect_upload(tenant, ident, data, procedure=True)
    if reason:
        return j({"error": reason}, 403)
    return j(await asyncio.to_thread(outline, data["name"], data["content"]))


@router.api_route("/datasets",methods=["GET","POST"])
@router.api_route("/knowledge",methods=["GET","POST"])
async def documents(request: Request, ident: Identity = Depends(limited)):
    from core.authz import resolve
    tenant, err = await resolve(request,ident)
    if err:
        return err
    data = {"action":"list"}
    if request.method=="POST":
        if not same_origin(request) or not is_json(request):
            return j({"error":"Invalid request."},403)
        data,err = await body_json(request,2700000)
        if err:
            return err
    if request.url.path.endswith("/datasets"):
        if isinstance(data, dict) and data.get("action") in ("preview", "create", "edit"):
            reason = await gov.inspect_upload(tenant, ident, data)
            if reason:
                return j({"error": reason}, 403)
        return j(await datasets.manage(tenant, ident, data))
    return j(await knowledge.manage(tenant,ident,data))


@router.get("/security")
async def session_preferences(request: Request, ident: Identity = Depends(limited)):
    if "session" in request.query_params:
        return j({"policy":{"idle":15}})
    return j({"policy":{"idle":15},"limited":True,"admin":False,"scope":"staging"})


@router.get("/legal")
async def preference(request: Request, ident: Identity = Depends(limited)):
    if "preference" in request.query_params:
        return j({"remember":False})
    return j({"error":"Legal document management is unavailable in this staging build."},501)


@router.api_route("/{path:path}", methods=["GET", "POST", "PUT"])
async def fallback(path: str, ident: Identity = Depends(current_identity)):
    if path in UNPORTED:
        return j({"error": "Unavailable in the Stage 22A staging build. Planned for Stage 22B."}, 501)
    return j({"error": "Unknown API route."}, 404)

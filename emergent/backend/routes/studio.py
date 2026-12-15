"""Port of the Studio Worker routes used by the Stage 22A flow. Contracts match the original Node 1.9.1 build."""
import base64
import hashlib
import json
import os
import re
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
from emergentintegrations.llm.chat import LlmChat

from core import assets, governance as gov, instructions as instr, meter
from core.authz import UUID, load_org
from core.admin_mfa import mfa_elevated
from core.db import Audit, Orgs, RateLimits, Workspaces, new_id
from core.identity import Identity, current_identity, same_origin

router = APIRouter(prefix="/api")
UI = Path(__file__).resolve().parent.parent / "studio_ui"
SCRIPTS = ['studio.js', 'extensions.js', 'tools.js', 'teams.js', 'cloud.js', 'external.js', 'flows.js', 'organizations.js', 'enterprise.js', 'admin.js', 'launch.js',
           'activation.js', 'catalog.js', 'provider-ui.js', 'costs.js', 'billing.js', 'market-schema.js', 'marketplace.js', 'privacy.js', 'legal.js']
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
# Preview wrapper origins are allowed only outside the live (production) Clerk instance.
FRAME_ANCESTORS = "'self'" if os.environ.get("CLERK_PUBLISHABLE_KEY", "").startswith("pk_live_") else os.environ["STUDIO_FRAME_ANCESTORS"]


async def limited(request: Request, ident: Identity = Depends(current_identity)) -> Identity:
    mutating = request.method != "GET"
    key = f"rl:{ident.user_id}:{int(mutating)}:{int(__import__('time').time() // 60)}"
    if await RateLimits.hit(key, 120) > (180 if mutating else 480):
        from fastapi import HTTPException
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
    csp = (f"default-src 'self'; img-src 'self' data:; script-src 'sha256-{SCRIPT_HASH}'; style-src 'self' 'unsafe-inline'; connect-src 'self' https:; "
           f"object-src 'none'; base-uri 'none'; frame-ancestors {FRAME_ANCESTORS}; worker-src 'none'; form-action 'self'")
    return HTMLResponse(HTML, headers={"Content-Security-Policy": csp, "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"})


@router.get("/me")
async def me(request: Request, ident: Identity = Depends(current_identity)):
    return j({"email": ident.email, "verified": ident.email_verified, "super_admin": ident.platform_role == "super_admin",
              "elevated": (await mfa_elevated(request, ident)), "environment": os.environ["APP_ENV"]})


@router.get("/status")
async def status(ident: Identity = Depends(limited)):
    return j({"ready": bool(os.environ.get("EMERGENT_LLM_KEY"))})


# ---------- organizations / tenant (port of tenant.mjs) ----------
def org_info(org, member, members, invites):
    info = {"brand": org.get("brand") if org.get("branding") else None, "ownerPublish": bool((org.get("governance") or {}).get("ownerPublish")),
            "plan": org.get("plan", "Pilot"), "name": org["name"], "role": member["role"], "used": org["used"], "limit": org["limit"],
            "seats": org["seats"], "count": len(members), "month": org["month"]}
    if org.get("caps"):
        info["caps"] = org["caps"]
    if member["role"] == "Owner":
        info["members"] = [{"uid": m["user_id"], "email": m["email"], "role": m["role"]} for m in members]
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
            if org.get("caps") and (seats > org["caps"]["seats"] or lim > org["caps"]["limit"]):
                return j({"error": "Requested limits exceed the assigned plan."}, 400)
            if not (isinstance(lim, int) and 0 <= lim <= 1_000_000 and isinstance(seats, int) and len(members) + len(invites) <= seats <= 100):
                return j({"error": "Choose 0–1,000,000 calls and up to 100 seats, including pending invites."}, 400)
            await Orgs.update(oid, {"limit": lim, "seats": seats})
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
            target = next((m for m in members if m["user_id"] == body.get("uid")), None)
            if not target or target["role"] == "Owner":
                return deny
            if action == "remove":
                await db.memberships.delete_one({"org_id": oid, "user_id": target["user_id"]})
            elif role in ("Viewer", "Editor"):
                await db.memberships.update_one({"org_id": oid, "user_id": target["user_id"]}, {"$set": {"role": role}})
            else:
                return j({"error": "Invalid membership change."}, 400)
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
        admin = (await mfa_elevated(request, ident))
        out = {"admin": admin, "account": ident.email, "version": (ws or {}).get("version", "") if data is not None else "", "data": data}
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
    await assets.assign_ids(wid, data["agents"])
    blocked, changes = await publish_gate(wid, data["agents"], ident, "Owner")
    if blocked:
        return blocked
    new = await Workspaces.save(wid, version, data, "person", owner_id=ident.user_id)
    if new:
        await commit_assets(wid, data["agents"], changes, ident)
    return j({"version": new, "ids": [a["agentId"] for a in data["agents"]]}) if new else j({"error": "Another tab saved changes. Download your edits before reloading."}, 409)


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
        shown = {"agents": [{"nameInput": a.get("nameInput"), "published": bool(a.get("published"))} for a in data["agents"]]} if viewer else data
        return j({"account": ident.email, "organization": org_info(org, member, members, invites), "version": ws["version"], "data": shown})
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
    await assets.assign_ids(wid, d["agents"])
    blocked, changes = await publish_gate(wid, d["agents"], ident, member["role"])
    if blocked:
        return blocked
    new = await Workspaces.save(wid, ws["version"], d, "org", org_id=oid)
    if new:
        await commit_assets(wid, d["agents"], changes, ident)
    return j({"version": new, "ids": [a["agentId"] for a in d["agents"]]}) if new else j({"error": "Workspace changed. Back up your edits and reload."}, 409)


# ---------- single authoritative publishing status ----------
async def publish_gate(wid, agents_in, ident, role):
    """The registry's lifecycle_status is authoritative. A new or changed published snapshot passes the governance gate first."""
    changes = []
    current = {a["asset_id"]: a for a in await assets.active(wid)}
    for a in agents_in:
        snap = a.get("published")
        h = assets.fingerprint(snap) if snap else None
        cur = current.get(a["agentId"])
        if h == (cur or {}).get("published_hash"):
            continue
        if h is None:
            changes.append((a["agentId"], None))
            continue
        if cur is None:
            return j({"error": "Save the agent once before publishing it.", "decision": {"effect": "DENY"}}, 409), []
        ctx = {"tenant_id": wid, "workspace_id": wid, "user_id": ident.user_id, "email": ident.email, "role": role, "kind": "Publish",
               "asset_id": a["agentId"], "model": ":".join(MODEL), "input_hash": h}
        decision, agent = await gov.evaluate(ctx)
        if decision.effect in ("DENY", "REQUIRE_APPROVAL"):
            await gov.audit(new_id(), ctx, agent, "publish", decision, "denied" if decision.effect == "DENY" else "pending_approval")
            msg = ("Publishing blocked: " + decision.reasons[-1]) if decision.effect == "DENY" else "Publishing needs approval. " + decision.reasons[-1] + "."
            return j({"error": msg, "decision": decision.as_dict()}, 403), []
        changes.append((a["agentId"], h))
    return None, changes


async def commit_assets(wid, agents_in, changes, ident):
    await assets.sync_agents(wid, wid, agents_in, ident.email)
    for aid, h in changes:
        await assets.set_published(aid, h, ident.email)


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
    body = body if isinstance(body, dict) else {}
    inp, instructions, key, tools = body.get("input"), body.get("instructions"), body.get("key"), body.get("tools") or []
    if not valid_input(inp) or not isinstance(tools, list) or len(tools) > 32 or any(not isinstance(t, dict) or t.get("type") != "function" or not isinstance(t.get("name"), str) for t in tools) \
            or (key is not None and not isinstance(key, str)) or (instructions is not None and not isinstance(instructions, str)):
        return j({"error": "Invalid agent request."}, 400)
    if key:
        return j({"error": "Customer API keys are disabled in this staging build. Runs use the managed staging key."}, 403)
    if not os.environ.get("EMERGENT_LLM_KEY"):
        return j({"error": "Connect your API key."}, 401)
    oid = request.query_params.get("org")
    if oid is not None:
        org, member, err = await load_org(oid, ident)
        if err or not member or member["role"] == "Viewer":
            return err or j({"error": "Organization access denied."}, 403)
        scope, name = "org-" + oid, org["name"]
    else:
        org, member, scope, name = None, {"role": "Owner"}, "person-" + ident.user_id, ident.email
    mode = "published" if body.get("mode") == "published" else "draft"
    asset_id = body.get("agentId") if isinstance(body.get("agentId"), str) else None
    execution_id = new_id()
    extra = {}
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
        tools = [t for t in tools if t["name"] in pub["tool_permissions"]]
        body = {**body, "instructions": instructions, "tools": tools}
        extra = {"tool_permissions": pub["tool_permissions"], "published_hash": pub["hash"], "published_version": pub["version"]}
    ctx = {"tenant_id": scope, "workspace_id": scope, "user_id": ident.user_id, "email": ident.email, "role": member["role"], "kind": body.get("kind") if isinstance(body.get("kind"), str) else "Chat",
           "asset_id": asset_id, "tools_offered": [t["name"] for t in tools], "mode": mode, **extra,
           "model": ":".join(MODEL), "input_hash": gov.input_hash(body), "estimated_cost_usd": await meter.estimate_usd(body)}
    decision, agent = await gov.evaluate(ctx)
    if decision.effect in ("DENY", "REQUIRE_APPROVAL"):
        await gov.audit(execution_id, ctx, agent, "decision", decision, "denied" if decision.effect == "DENY" else "pending_approval")
        msg = ("Blocked by governance: " + decision.reasons[-1]) if decision.effect == "DENY" else "Approval required before this agent can run. An owner must approve the waiting request, then run it again."
        return j({"error": msg, "decision": decision.as_dict()}, 403)
    cap = round(float(os.environ["STAGING_AI_BUDGET_USD"]) * 1e9)
    try:
        ticket = await meter.reserve(scope, name, body, 30, cap)
    except Exception:
        return j({"error": "Usage controls unavailable. No AI request sent."}, 503)
    if ticket.get("error"):
        decision.add("DENY", ticket["error"])
        await gov.audit(execution_id, ctx, agent, "decision", decision, "denied")
        return j({"error": ticket["error"]}, ticket["status"])
    if org:
        from core.db import db
        res = await db.organizations.update_one({"org_id": oid, "used": {"$lt": org["limit"]}}, {"$inc": {"used": 1}})
        if res.modified_count == 0:
            await meter.settle(ticket, None, "cancelled")
            decision.add("DENY", "Organization monthly AI request limit reached.")
            await gov.audit(execution_id, ctx, agent, "decision", decision, "denied")
            return j({"error": "Organization monthly AI request limit reached."}, 429)
    msgs = to_chat(instructions, inp)
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=ticket["id"], system_message=instructions or "", initial_messages=msgs[:-1] if msgs[-1]["role"] == "user" else msgs)
    chat = chat.with_model(*MODEL).with_params(max_tokens=1800)
    fn = [t for t in tools if t.get("type") == "function"]
    if fn:
        chat = chat.with_tools([{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""), "parameters": t.get("parameters") or {"type": "object", "properties": {}}}} for t in fn], tool_choice="auto")
    from emergentintegrations.llm.chat import UserMessage
    try:
        resp = await chat.send_message_with_tools(UserMessage(text=msgs[-1]["content"]) if msgs[-1]["role"] == "user" else None)
    except Exception as e:
        await meter.settle(ticket, None, "Failed")
        await gov.audit(execution_id, ctx, agent, "model", decision, "failed")
        msg = str(e)
        return j({"error": "Staging AI balance or rate limit reached." if "budget" in msg.lower() or "429" in msg else "AI request failed."}, 502)
    cached = getattr(getattr(getattr(resp.raw, "usage", None), "prompt_tokens_details", None), "cached_tokens", 0) or 0
    rec = await meter.settle(ticket, {"input": resp.usage.input_tokens, "output": resp.usage.output_tokens, "cached": cached}, "Completed") or {}
    await gov.audit(execution_id, ctx, agent, "model", decision, "completed", rec)
    if resp.tool_calls:
        tc = resp.tool_calls[0]
        tctx = {**ctx, "tool": tc.name, "tool_args": tc.raw_arguments}
        tdec, _ = await gov.evaluate(tctx)
        if tc.name not in {t["name"] for t in fn}:
            tdec.add("DENY", "Model requested a tool that was not offered.")
        if tdec.effect in ("DENY", "REQUIRE_APPROVAL"):
            await gov.audit(execution_id, tctx, agent, "tool", tdec, "denied" if tdec.effect == "DENY" else "pending_approval")
            msg = ("Tool blocked by governance: " + tdec.reasons[-1]) if tdec.effect == "DENY" else f"Approval required before the {tc.name} tool can run."
            return j({"error": msg, "decision": tdec.as_dict()}, 403)
        await gov.audit(execution_id, tctx, agent, "tool", tdec, "released")
        return j({"call": {"type": "function_call", "call_id": tc.id, "name": tc.name, "arguments": tc.raw_arguments}})
    return j({"text": resp.content}) if resp.content else j({"error": "No text returned."}, 502)


@router.get("/costs")
async def costs(request: Request, ident: Identity = Depends(limited)):
    oid = request.query_params.get("org")
    if oid is None:
        return j(await meter.report("person-" + ident.user_id, ident.email, (await mfa_elevated(request, ident))))
    org, member, err = await load_org(oid, ident)
    if err or not member or member["role"] == "Viewer":
        return j({"error": "Access denied."}, 403)
    return j(await meter.report("org-" + oid, org["name"], (await mfa_elevated(request, ident))))


@router.api_route("/{path:path}", methods=["GET", "POST", "PUT"])
async def fallback(path: str, ident: Identity = Depends(current_identity)):
    if path in UNPORTED:
        return j({"error": "Unavailable in the Stage 22A staging build. Planned for Stage 22B."}, 501)
    return j({"error": "Unknown API route."}, 404)

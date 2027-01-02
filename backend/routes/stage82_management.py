"""Narrow operator-only championship setup. Never accepts caller-supplied database or tenant."""
import asyncio
import hashlib
import json
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from core import actions, assets, governance, instructions, meter, models, releases, safe, gate
from core.db import Audit, Orgs, Users, Workspaces, new_id, now_iso
from core.identity import Identity, current_identity, same_origin
from triallens82.atlas_scope import configuration, verified_connection
from triallens82 import championship_recovery, policy_package83

router = APIRouter(prefix="/api/championship82")
PROMPT = {
    "nameInput": "TrialLens",
    "goal": "Plan bounded descriptive clinical-study investigations from the supplied task identifiers only.",
    "tone": "Precise and evidence-based",
    "steps": ["Select and order required task identifiers; use optional identifiers only if useful.",
              "Never invent data, results, approvals, clinical recommendations or unsupported actions.",
              "Respect missing evidence, policy denials and independent human review."],
    "review": True, "memory": "", "notes": "", "skills": [], "knowledgeRefs": [],
    "datasetRefs": [], "permissions": {},
}


def require(ok, detail="Championship access refused", status=403):
    if not ok:
        raise HTTPException(status, detail)


def settings(ident):
    # Separate preparation switch. Even an accidentally enabled live service closes setup.
    require(os.getenv("STUDIO82D_MANAGEMENT_ENABLED") == "preview"
            and os.getenv("APP_ENV") == "staging"
            and not os.getenv("STUDIO82_ENABLED")
            and not os.getenv("STUDIO82D_RELEASE_APPROVED"), "Championship setup disabled", 503)
    configuration(os.environ)
    keys = ["OWNER", "REVIEWER", "SERVICE"]
    pins = {k: os.getenv("STUDIO82D_" + k + "_USER_ID", "") for k in keys}
    require(all(pins.values()) and len(set(pins.values())) == 3)
    require(pins["SERVICE"] == os.getenv("STUDIO82_SERVICE_USER_ID"))
    require(ident.email_verified and bool(ident.session_id) and ident.user_id in pins.values())
    # No super-admin fallback; Editor cannot be a platform super-admin.
    role = next(k for k in keys if pins[k] == ident.user_id)
    require(role != "SERVICE" or ident.platform_role == "user")
    oid = os.getenv("STUDIO82_ORG_ID", "")
    aid = os.getenv("STUDIO82_AGENT_ID", "")
    require(all(str(uuid.UUID(v)) == v for v in (oid, aid)))
    return oid, aid, role, pins


@asynccontextmanager
async def scoped(request, ident, *, write=False):
    client = None
    try:
        oid, aid, role, pins = settings(ident)
        require(not request.query_params, "No query parameters accepted", 400)
        if write:
            require(same_origin(request) and request.headers.get("content-type", "").split(";")[0] == "application/json")
        client, database = await verified_connection(os.environ)
        # No provisioning against a partially migrated database.
        marker = await database.platform_settings.find_one({"key": "stage82d:schema", "value.status": "verified", "value.version": "stage82d3"})
        require(bool(marker), "Championship schema verification pending", 409)
        async with gate.request_slot(database):
            require(await championship_recovery.ready(request.app.state, database),
                    "Championship recovery not ready", 503)
            async with safe.lease("stage82d:management:" + oid, database=database):
                yield database, oid, aid, role, pins
    except HTTPException:
        raise
    except asyncio.CancelledError:
        raise
    except Exception:
        raise HTTPException(503, "Championship setup unavailable; inspect redacted operator logs") from None
    finally:
        if client is not None:
            client.close()


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["join", "draft", "model", "publish", "policy_propose", "policy_review", "policy_package",
                    "approval_review", "release", "billing", "evaluate"]
    reason: str = Field(min_length=3, max_length=240)
    data: dict = Field(default_factory=dict)


async def membership(database, oid, ident, role):
    member = await Orgs.membership(oid, ident.user_id, database=database)
    org = await Orgs.get(oid, database=database)
    require(org and not org.get("suspended") and member and not member.get("suspended")
            and member["role"] == ("Editor" if role == "SERVICE" else "Owner"))
    return member


@router.get("/state")
async def state(request: Request, ident: Identity = Depends(current_identity)):
    async with scoped(request, ident) as (database, oid, aid, role, pins):
        member = await Orgs.membership(oid, ident.user_id, database=database)
        result = {"role": role, "joined": bool(member), "organization": oid, "agent": aid,
                  "live": False}
        if not member or role == "SERVICE":
            return result
        await membership(database, oid, ident, role)
        scope = "org-" + oid
        pub, _ = await instructions.published_config(scope, aid, database=database)
        result.update(people=await Orgs.members(oid, database=database),
                      agent_record=await assets.get(aid, scope, database=database),
                      planner_prompt=instructions.build_prompt(PROMPT)[0],
                      prompt_sha256=hashlib.sha256(pub["instructions"].encode()).hexdigest() if pub else None,
                      profiles=[p for p in models.catalog(scope).values() if p["id"] != "default"],
                      model_rule=await models.policy(scope, database=database),
                      release=await releases.view(scope, ident.user_id, database=database),
                      policies=await database.governance_policies.find({"tenant_id": scope}, {"_id": 0}).to_list(50),
                      approvals=await database.approval_requests.find({"tenant_id": scope, "status": "pending"},
                          {"_id": 0, "binding_hash": 0, "input_hash": 0}).to_list(30),
                      billing=await database.platform_settings.find_one({"key": "stage82d:billing"}, {"_id": 0}),
                      configured_budget={"cap_usd": championship_recovery.budget_nanousd(os.environ) / 1_000_000_000,
                                         "attempt_limit": int(os.environ["STUDIO82_MODEL_LIMIT"])})
        from triallens82 import evaluation85
        result["evaluation"] = await evaluation85.summary(database, oid)
        if role == "REVIEWER":
            try:
                owner = await Orgs.membership(oid, pins["OWNER"], database=database)
                result["policy_package"] = {"digest": policy_package83.describe(
                    oid, aid, pins, ident, owner, result["agent_record"], result["model_rule"],
                    (result["billing"] or {}).get("value"), result["policies"], assets.fingerprint(PROMPT))}
            except HTTPException as exc:
                result["policy_package"] = {"unavailable": exc.detail}
        return result


@router.post("/command")
async def command(body: Command, request: Request, ident: Identity = Depends(current_identity)):
    require(len(json.dumps(body.data)) <= 12000, "Request too large", 413)
    async with scoped(request, ident, write=True) as (database, oid, aid, role, pins):
        scope, action, data = "org-" + oid, body.action, body.data
        actor = ident.user_id
        if action == "join":
            require(not data, "No join parameters", 400)
            org = await Orgs.get(oid, database=database)
            if not org:
                require(role == "OWNER", "Owner must initialize first", 409)
                require(not await database.organizations.find_one({}), "Unexpected organization in target", 409)
                limit = int(os.environ["STUDIO82_MODEL_LIMIT"])
                require(1 <= limit <= 10)
                await Users.upsert(actor, ident.email, True, "preview", database=database)
                await Orgs.create({"org_id": oid, "name": "TrialLens Championship", "plan": "Pilot",
                                   "limit": limit, "seats": 3, "month": meter.month(), "used": 0,
                                   "created_by": actor, "schedules_enabled": False},
                                  {"user_id": actor, "email": ident.email}, database=database)
            else:
                require(org.get("created_by") == pins["OWNER"] and not org.get("suspended"))
                existing = await Orgs.membership(oid, actor, database=database)
                require(not existing or not existing.get("suspended"))
                await Users.upsert(actor, ident.email, True, "preview", database=database)
                await database.memberships.update_one({"org_id": oid, "user_id": actor},
                    {"$setOnInsert": {"email": ident.email, "role": "Editor" if role == "SERVICE" else "Owner",
                                      "created_at": now_iso()}}, upsert=True)
            await membership(database, oid, ident, role)
        else:
            await membership(database, oid, ident, role)
            require(role in {"OWNER", "REVIEWER"})
            if action == "draft":
                require(role == "OWNER" and not data)
                ws, existing = await Workspaces.load(scope, database=database)
                require(ws, "Workspace changed", 409)
                draft = dict(PROMPT, agentId=aid)
                saved = (existing or {}).get("agents") or []
                if saved:
                    # Retry after an interrupted save: only the exact fixed draft is accepted; registry re-sync is idempotent.
                    require(saved == [draft], "Agent already saved", 409)
                else:
                    require(await Workspaces.save(scope, ws["version"], {"agents": [draft]}, "org",
                                                   org_id=oid, database=database), "Workspace changed", 409)
                await assets.sync_agents(scope, scope, [draft], ident.email, database=database)
            elif action == "model":
                require(role == "OWNER" and set(data) == {"profile"} and isinstance(data["profile"], str))
                p = models.catalog(scope).get(data["profile"])
                require(p and p["id"] != "default" and p["ready"] and p.get("releaseVersion")
                        and p["id"] == os.getenv("STUDIO82_MODEL_PROFILE")
                        and p["model"] == os.getenv("STUDIO82_MODEL_ID"), "Approved profile not provisioned", 409)
                rule = await models.policy(scope, database=database)
                require(await models.configure(scope, ident.email,
                    {"id": p["id"], "agents": [aid], "revision": rule["revision"], "region": p["region"],
                     "fingerprint": p["fingerprint"]}, database=database), "Model configuration denied", 409)
            elif action == "billing":
                require(role == "OWNER" and not data)
                cap_nano = championship_recovery.budget_nanousd(os.environ)
                cap = cap_nano / 1_000_000_000
                limit = int(os.environ["STUDIO82_MODEL_LIMIT"])
                require(0 < cap <= 10 and 1 <= limit <= 10, "Budget outside setup limits", 409)
                await database.platform_settings.update_one({"key": "stage82d:billing"},
                    {"$set": {"value": {"cap_usd": cap, "cap_nanousd": cap_nano, "attempt_limit": limit, "approved_by": actor,
                                        "reason": body.reason, "at": now_iso()}}}, upsert=True)
            elif action == "publish":
                require(role == "OWNER" and not data)
                ws, stored = await Workspaces.load(scope, database=database)
                require(ws and stored and stored["agents"] == [dict(PROMPT, agentId=aid)], "Unexpected draft", 409)
                snap = dict(PROMPT)
                h = assets.fingerprint(snap)
                ctx = {"tenant_id": scope, "workspace_id": scope, "user_id": actor, "email": ident.email,
                       "role": "Owner", "kind": "Publish", "asset_id": aid, "input_hash": h}
                decision, agent = await governance.evaluate(ctx, consume=False, database=database)
                if decision.effect not in ("ALLOW", "MONITOR"):
                    await governance.audit(new_id(), ctx, agent, "publish", decision, "held", database=database)
                    return {"status": "HOLD", "decision": decision.as_dict()}
                if decision.grant_id:
                    require(await governance.consume_grant(decision.grant_id, actor=ctx, database=database), "Grant no longer valid", 409)
                draft = dict(PROMPT, agentId=aid, published=snap)
                require(await Workspaces.save(scope, ws["version"], {"agents": [draft]}, "org",
                                               org_id=oid, database=database), "Workspace changed", 409)
                await assets.sync_agents(scope, scope, [draft], ident.email, database=database)
                await assets.authorize_publish(aid, h, decision.grant_id, ident.email, database=database)
                await assets.set_published(aid, h, ident.email, database=database)
                await governance.audit(new_id(), ctx, agent, "publish", decision, "completed", database=database)
            elif action == "policy_propose":
                require(role == "OWNER" and set(data) == {"capability", "effect"})
                name, effect = data["capability"], data["effect"]
                if name in actions.TRIALLENS88_TOOLS:
                    # Preserve the fixed, independently evaluated 15-policy package.
                    # Do not add an investigator policy before a valid baseline release.
                    current = await releases.read(scope, database=database)
                    require(current.get("release", {}).get("active") and not current["release"].get("blocked"),
                            "A valid base release is required before the investigator policy", 409)
                require(name in (actions.TRIALLENS82_TOOLS | actions.TRIALLENS88_TOOLS) and effect in (
                    {"DENY"} if name == "triallens.protected_action" else {"ALLOW", "MONITOR"}))
                require(not await database.governance_policies.find_one({"tenant_id": scope, "conditions.capability": name}),
                        "Existing policy requires separate review", 409)
                await database.governance_policies.insert_one({"policy_id": new_id(), "tenant_id": scope,
                    "name": name, "effect": effect, "conditions": {"capability": name, "role": "Editor"},
                    "priority": 100, "enabled": False, "version": 1, "created_by": ident.email,
                    "created_at": now_iso(), "stage82_requester": actor, "stage82_reason": body.reason})
            elif action == "policy_package":
                require(role == "REVIEWER")
                return await policy_package83.decide(database, oid, aid, pins, ident, data,
                                                     body.reason, assets.fingerprint(PROMPT))
            elif action == "policy_review":
                require(role == "REVIEWER" and set(data) == {"policy_id", "decision"}
                        and data["decision"] in {"approve", "reject"}
                        and isinstance(data.get("policy_id"), str)
                        and str(uuid.UUID(data["policy_id"])) == data["policy_id"])
                res = await database.governance_policies.update_one(
                    {"tenant_id": scope, "policy_id": data["policy_id"], "enabled": False,
                     "stage82_requester": pins["OWNER"], "stage82_reviewer": {"$exists": False}, "version": 1},
                    {"$set": {"enabled": data["decision"] == "approve", "stage82_reviewer": actor,
                              "stage82_review_reason": body.reason, "stage82_reviewed_at": now_iso()},
                     "$inc": {"version": 1}})
                require(res.modified_count == 1, "Pending policy not found", 409)
            elif action == "approval_review":
                require(role == "REVIEWER" and set(data) == {"approval_id", "decision"}
                        and data["decision"] in {"approve", "reject"}
                        and isinstance(data.get("approval_id"), str)
                        and str(uuid.UUID(data["approval_id"])) == data["approval_id"])
                res = await database.approval_requests.update_one(
                    {"tenant_id": scope, "approval_id": data["approval_id"], "requested_by": pins["OWNER"],
                     "agent_id": aid, "action": "Publish",
                     "status": "pending", "expires_at": {"$gt": datetime.now(timezone.utc)}},
                    {"$set": {"status": "approved" if data["decision"] == "approve" else "rejected",
                              "decided_by": ident.email, "decided_by_id": actor, "decided_as": "Owner",
                              "decision_reason": body.reason, "decided_at": now_iso()}})
                require(res.modified_count == 1, "Pending approval not found", 409)
            elif action == "evaluate":
                from triallens82 import evaluation85
                await evaluation85.command(database, oid, aid, pins, actor, data, body.reason)
            elif action == "release":
                from triallens82 import evaluation85
                from pydantic import TypeAdapter
                item = TypeAdapter(releases.Command).validate_python({**data, "reason": body.reason})
                require((role == "OWNER" and item.action == "propose")
                        or (role == "REVIEWER" and item.action in {"approve", "reject"}))
                await evaluation85.require_evidence(database, oid, aid, pins, item)
                await releases.change(scope, actor, item, database=database)
        await Audit.log(scope, ident.email, "stage82d_" + action, body.reason, subject=aid, database=database)
        return {"status": "saved", "action": action}


# This deliberately narrow console uses existing same-origin Studio session authentication.
CONSOLE_SCRIPT = r"""
const out=document.getElementById('out'), status=document.getElementById('status');
const action=document.getElementById('action'), payload=document.getElementById('payload');
const examples={join:{},draft:{},model:{profile:""},publish:{},billing:{},
policy_propose:{capability:"",effect:"MONITOR"},policy_review:{policy_id:"",decision:"approve"},
approval_review:{approval_id:"",decision:"approve"},release:{action:"propose",revision:0,routeRevision:0,
profile:"",pins:[],category:"generative",intendedUse:"",evaluator:"",cohort:"",baseline:{score:null},threshold:null}};
action.addEventListener('change',()=>{payload.value=JSON.stringify(examples[action.value],null,2);});
async function refresh(){
    const r=await fetch('/api/championship82/state',{credentials:'same-origin',cache:'no-store'});
    const j=await r.json();out.textContent=JSON.stringify(j,null,2);
    status.textContent=r.ok?'Connected to championship setup. Live execution off.':'Setup unavailable or sign-in required.';
}
document.getElementById('refresh').addEventListener('click',()=>refresh().catch(()=>{status.textContent='Connection unavailable';}));
document.getElementById('submit').addEventListener('click',async()=>{
    const btn=document.getElementById('submit');btn.disabled=true;
    try{
        if(!confirm('Submit this real governance action as your signed-in identity?'))return;
        const body={action:action.value,reason:document.getElementById('reason').value,data:JSON.parse(payload.value)};
        const r=await fetch('/api/championship82/command',{method:'POST',credentials:'same-origin',
                         headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
        const j=await r.json();status.textContent=JSON.stringify(j);
        if(r.ok){const view=await fetch('/api/championship82/state',{cache:'no-store'});out.textContent=JSON.stringify(await view.json(),null,2);}
    }catch(e){status.textContent='Invalid input or connection unavailable.';}
    finally{btn.disabled=false;}
});
refresh().catch(()=>{status.textContent='Connection unavailable';});
"""
CONSOLE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARGOV | Championship governance setup</title>
<style>body{font:16px system-ui;background:#f5f4fa;color:#201b37;margin:0}main{max-width:850px;margin:auto;padding:24px}header{background:#231c3d;color:white;padding:20px;border-radius:12px}section{background:white;border:1px solid #ddd8ea;border-radius:12px;padding:18px;margin:16px 0}label{display:block;font-weight:600;margin-top:12px}input,textarea,select{box-sizing:border-box;width:100%;padding:12px;border:1px solid #aaa3bd;border-radius:6px;font:inherit}button{background:#5630c5;color:white;border:0;padding:12px 18px;border-radius:6px;margin:12px 6px 0 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}p{line-height:1.5}</style>
</head><body><main><header><strong>ARGOV STUDIO / TRIAL LENS</strong><h1>Championship governance setup</h1><p>Real operator actions only. Live execution is disabled.</p></header>
<section><p>Use the existing Studio login. The designated Owner creates the workspace and requests policies; the independent Reviewer signs in separately. The service Editor joins using its own account. Do not enter passwords, credentials or workbook data here.</p>
<label for="action">Action</label><select id="action"><option value="join">Join championship</option><option value="draft">Save fixed TrialLens draft</option><option value="model">Approve and configure model profile</option><option value="billing">Approve configured budget</option><option value="publish">Publish through governance</option><option value="policy_propose">Propose capability policy</option><option value="policy_review">Review capability policy</option><option value="approval_review">Review pending publication approval</option><option value="release">Model release proposal or independent decision</option></select>
<label for="reason">Actual review reason</label><input id="reason" maxlength="240" autocomplete="off">
<label for="payload">Action parameters</label><textarea id="payload" rows="9">{}</textarea>
<p>Use current IDs and revisions from the state below. Release evidence scores must come from real evaluations; no default score is supplied.</p>
<button id="submit" type="button">Submit action</button><button id="refresh" type="button">Refresh state</button><p id="status" role="status"></p></section>
<section><h2>Current championship records</h2><pre id="out">Loading...</pre></section></main><script>""" + CONSOLE_SCRIPT + "</script></body></html>"


@router.get("/console", response_class=HTMLResponse)
async def console(ident: Identity = Depends(current_identity)):
    import base64
    try:
        settings(ident)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(403, "Championship setup unavailable") from None
    digest = base64.b64encode(hashlib.sha256(CONSOLE_SCRIPT.encode()).digest()).decode()
    return HTMLResponse(CONSOLE, headers={"Content-Security-Policy":
        f"default-src 'self'; script-src 'sha256-{digest}'; style-src 'unsafe-inline'; frame-ancestors 'none'; "
        "object-src 'none'; base-uri 'none'; form-action 'none'", "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer"})


@router.get("/readiness")
async def championship_readiness(request: Request, ident: Identity = Depends(current_identity)):
    from fastapi.responses import JSONResponse
    pins = {os.getenv("STUDIO82D_" + key + "_USER_ID") for key in ("OWNER", "REVIEWER", "SERVICE")}
    require(ident.email_verified and bool(ident.session_id) and ident.user_id in pins)
    client = None
    try:
        if not getattr(request.app.state, "stage82d_ready", False):
            return JSONResponse({"ready": False}, status_code=503, headers={"Cache-Control": "no-store"})
        client, database = await verified_connection(os.environ)
        ok = await championship_recovery.ready(request.app.state, database)
        return JSONResponse({"ready": ok}, status_code=200 if ok else 503, headers={"Cache-Control": "no-store"})
    except Exception:
        return JSONResponse({"ready": False}, status_code=503, headers={"Cache-Control": "no-store"})
    finally:
        if client is not None:
            client.close()

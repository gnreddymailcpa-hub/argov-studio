"""Compile supported business requests to editable, review-gated server routes."""
import re

from core import actions, analytics, datasets, governance, routing
from core.authz import eligible_approvers
from core.content_validation import clean, require


def compile_request(request):
    clean(request, 400)
    text = " ".join(request.split()).rstrip(".?")
    text = re.sub(r"^(?:please |i want to )", "", text, flags=re.I)
    if re.fullmatch(r"(?:how many subjects had |count (?:subjects with )?|calculate )?adverse events by (?:treatment )?arm", text, re.I):
        return "incidence", None
    if re.fullmatch(r"(?:prepare |create |draft )?(?:a |an )?(?:refund |case |owner )?review (?:brief|handoff|request)", text, re.I):
        return "handoff", None
    match = re.fullmatch(r'(?:prioriti[sz]e|route) (?:tickets|requests|messages) (?:containing|that contain) "([^"{}]{1,60})"', text, re.I)
    if match and match[1].strip():
        return "priority", match[1].strip()
    if re.fullmatch(r"(?:prioriti[sz]e|route) urgent (?:tickets|requests|messages)", text, re.I):
        return "priority", "urgent"
    require(False, 'Choose a supported request below. External actions and free-form instructions are unavailable.')


async def propose(db, scope, ident, role, body):
    require(scope.startswith("org-"), "Choose an organization with another Owner.", 403)
    require(isinstance(body, dict) and set(body) <= {"agentId", "version", "request", "dataset"}
            and isinstance(body.get("agentId"), str) and body["agentId"], "Select a saved agent.")
    kind, term = compile_request(body.get("request"))
    aid = body["agentId"]
    ws = await db.workspaces.find_one({"workspace_id": scope, "saved": True}, {"version": 1})
    require(ws and ws["version"] == body.get("version"), "Reload the changed workspace.", 409)
    row = await db.agents.find_one({"workspace_id": scope, "version": ws["version"], "config.agentId": aid},
                                   {"config.datasetRefs": 1})
    asset = await db.assets.find_one({"workspace_id": scope, "asset_type": "agent", "asset_id": aid,
                                     "operational_status": "active", "risk_class": {"$ne": "prohibited"},
                                     "lifecycle_status": {"$nin": ["retired", "deprecated"]}})
    require(row and asset, "Choose an active saved agent.", 403)
    require((await routing.policy(scope))["mode"] != "paused", "Server routing is paused.", 403)
    require(await eligible_approvers(scope, ident.user_id, allow_fallback=False), "A different active Owner must be available.", 403)
    ctx = dict(tenant_id=scope, workspace_id=scope, user_id=ident.user_id, email=ident.email,
               role=role, kind="Workflow", mode="draft", asset_id=aid, route_review=True)
    review = dict(type="review", value="")
    steps = ["Request approval from a different Owner."]
    if kind == "incidence":
        pin = body.get("dataset")
        require(isinstance(pin, dict) and pin in row["config"].get("datasetRefs", []),
                "Choose a version already linked to this agent.", 409)
        await datasets.check(scope, [pin], agent_id=aid)
        ctx.update(actions.describe(actions.CALCULATE, {**analytics.resource(pin), "metric": "adverse_events_by_arm"}))
        name = "Adverse events by arm"
        nodes = [review, dict(type="incidence", value="", dataset=pin)]
        steps += [f"Use linked source {pin['id'][:8]} v{pin['version']} after approval.",
                  "Count distinct subjects with adverse events by arm. Requires compatible ADSL and ADAE data."]
    else:
        require("dataset" not in body, "Clear the dataset for a text route.")
        if kind == "priority":
            name = "Priority routing"
            nodes = [dict(type="branch", op="contains", value=term,
                          yes=[dict(type="text", value="Priority · {{input}}")],
                          no=[dict(type="text", value="Standard · {{input}}")]), review]
            steps.insert(0, f'Label input containing “{term}” as Priority, otherwise Standard. Ignore case.')
        else:
            name = "Review handoff"
            nodes = [dict(type="text", value="Case: {{input}}\nDecision requested: Review the evidence and record next steps."), review]
            steps.insert(0, "Format the trigger input as a case with a request for a decision.")
        steps.append("Show the formatted input to the requester after approval. No external delivery.")
    decision, _ = await governance.evaluate(ctx, consume=False, check_only=True)
    require(decision.effect != "DENY", "Workspace policy blocks this plan.", 403)
    return dict(flow=dict(name=name, input="", nodes=nodes, runs=[]), steps=steps)

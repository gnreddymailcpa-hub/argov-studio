"""Independent release review. Model selection and release state share one atomic document."""
from typing import Annotated, Literal, Union

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from core import assets, instructions, models, sovereignty
from core.db import Orgs, ReleaseStore, now_iso

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100,
                                        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9 _./:+-]*$")]
Score = Annotated[int, Field(ge=0, le=100)]
Revision = Annotated[int, Field(ge=0, le=2147483647)]
Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class Group(Strict):
    label: Code
    score: Score


class Metrics(Strict):
    score: Score
    calibration: Score | None = None
    groups: list[Group] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def complete(self):
        labels = {g.label.casefold() for g in self.groups}
        if len(labels) != len(self.groups) or (self.calibration is None and self.groups) or (
                self.calibration is not None and len(labels) < 2):
            raise ValueError("Predictive evidence needs calibration and distinct subgroup scores.")
        return self


class Change(Strict):
    revision: Revision
    routeRevision: Revision
    reason: str = Field(min_length=3, max_length=240)


class Proposal(Change):
    action: Literal["propose"]
    profile: Digest
    pins: list[Digest] = Field(min_length=1, max_length=25)
    category: Literal["generative", "predictive"]
    intendedUse: str = Field(min_length=5, max_length=240)
    evaluator: Code
    cohort: Code
    baseline: Metrics
    threshold: int = Field(ge=1, le=100)

    @model_validator(mode="after")
    def valid(self):
        if (self.category == "predictive") != (self.baseline.calibration is not None):
            raise ValueError("Supply calibration and groups only for predictive models.")
        return self


class Observation(Change):
    action: Literal["observe"]
    observed: Metrics
    evaluator: Code
    cohort: Code


class Decision(Change):
    action: Literal["approve", "reject", "rollback"]


Command = Union[Proposal, Observation, Decision]


def drift(reference, sample):
    def scores(row):
        return {g["label"]: g["score"] for g in row["groups"]}
    base, current = scores(reference), scores(sample)
    if base.keys() != current.keys():
        raise HTTPException(409, "Use the same evaluation subgroups.")
    changes = {"overall": reference["score"] - sample["score"]}
    if base:
        changes["calibration"] = sample["calibration"] - reference["calibration"]
        changes.update({"group "+k: v-current[k] for k, v in base.items()})
    return max(0, *changes.values()), changes


read = ReleaseStore.read


def pin(aid, pub):
    return dict(agent=aid, version=pub["version"], snapshot=pub["hash"],
                prompt=models.digest([pub["instructions"], instructions.RETRIEVAL_SUFFIX if pub["snapshot"].get("knowledgeRefs") else ""]),
                skills=models.digest(pub["snapshot"].get("skills", [])))


async def published(scope, aid, *, database=None):
    pub, error = await instructions.published_config(scope, aid, database=database)
    return None if error or not pub.get("version") else pin(aid, pub)


async def options(scope, *, database=None):
    boundary = await sovereignty.policy(scope, database=database)
    choices = []
    for p in models.catalog(scope).values():
        if not p.get("releaseVersion") or not p["ready"] or not sovereignty.permits(boundary, p):
            continue
        mid = p["provider"]+":"+p["model"]
        row = await ReleaseStore.registered(mid, database=database)
        if not row or row["status"] != "approved":
            continue
        choices.append({k: p[k] for k in ("id", "provider", "model", "region", "releaseVersion", "fingerprint")})
    return choices


async def inventory(scope, *, database=None):
    agents = []
    async for agent, snapshot in ReleaseStore.eligible(scope, database=database):
        if (not agent.get("republish_required") and agent.get("published_version") and isinstance(snapshot, dict)
                and assets.fingerprint(snapshot) == agent.get("published_hash")):
            proof = pin(agent["asset_id"], dict(snapshot=snapshot, version=agent["published_version"],
                        hash=agent["published_hash"], instructions=instructions.build_prompt(snapshot)[0]))
            agents.append(dict(name=agent["name"], pin=proof, digest=models.digest(proof)))
    return agents


def _release_state(doc):
    # Route upserts can materialize null active/pending fields before the first proposal.
    state = doc.get("release", {})
    if isinstance(state, dict):
        if "revision" in state:
            if type(state["revision"]) is int and state["revision"] >= 0:
                return state.copy()
        elif all(k in ("active", "pending") and v is None for k, v in state.items()):
            return dict(state, revision=0)
    raise HTTPException(409, "Invalid release state. Review the stored revision before continuing.")


async def view(scope, actor, *, database=None):
    doc = await read(scope, database=database)
    control = _release_state(doc)
    pending = control.get("pending")
    return dict(control=control, routeRevision=doc.get("value", {}).get("revision", 0),
                profiles=await options(scope, database=database), agents=await inventory(scope, database=database),
                independent=bool(pending and pending["requester"] != actor))


async def verify(scope, candidate, *, database=None):
    profile = candidate["profile"]
    if profile not in await options(scope, database=database):
        raise HTTPException(409, "Model profile unavailable or changed. Review the current provisioned version.")
    mid = profile["provider"]+":"+profile["model"]
    for proof in candidate["pins"]:
        agent = await assets.get(proof["agent"], scope, database=database)
        if (not agent or agent["operational_status"] != "active" or agent["risk_class"] == "prohibited"
                or (agent["approved_model_ids"] != [assets.DEFAULT_MODEL] and mid not in agent["approved_model_ids"])
                or proof != await published(scope, proof["agent"], database=database)):
            raise HTTPException(409, "Agent no longer eligible or publication changed. Evaluate again.")


async def change(scope, actor, body, *, database=None):
    doc = await read(scope, database=database)
    state = _release_state(doc)
    route = doc.get("value", dict(id="default", revision=0, agents=[], region="unspecified"))
    if body.revision != state["revision"] or body.routeRevision != route["revision"]:
        raise HTTPException(409, "Review changed. Refresh before deciding.")
    pending, active = state.get("pending"), state.get("active")
    event = dict(action=body.action, actor=actor, reason=body.reason, time=now_iso(), revision=body.revision+1)
    if body.action in ("propose", "rollback"):
        if pending:
            raise HTTPException(409, "Decide the pending proposal first.")
        if body.action == "rollback":
            candidate = state.get("previous")
            if not candidate:
                raise HTTPException(409, "No eligible previous release.")
        else:
            profile = next((p for p in await options(scope, database=database) if p["fingerprint"] == body.profile), None)
            pins = {a["digest"]: a["pin"] for a in await inventory(scope, database=database)}
            if not profile or len(set(body.pins)) != len(body.pins) or not set(body.pins) <= pins.keys():
                raise HTTPException(409, "Model or publication changed. Refresh and evaluate again.")
            candidate = dict(profile=profile, pins=[pins[k] for k in sorted(body.pins)],
                             **body.model_dump(include={"category", "intendedUse", "evaluator", "cohort",
                                                        "baseline", "threshold"}))
            candidate["id"] = models.digest([scope, candidate, event["revision"]])
        await verify(scope, candidate, database=database)
        state["pending"] = dict(candidate=candidate, requester=actor, reason=body.reason, kind=body.action)
        event["candidate"] = candidate
    elif body.action == "observe":
        if not active or body.evaluator != active["evaluator"] or body.cohort != active["cohort"]:
            raise HTTPException(409, "Use the approved cohort and evaluator version.")
        sample = body.observed.model_dump()
        worst, changes = drift(active["baseline"], sample)
        event.update(release=active["id"], observed=sample, changes=changes, worst=worst)
        state["last"] = event
        if worst >= active["threshold"]:
            state["blocked"] = True
            if pending:
                event["invalidated"] = pending["candidate"]["id"]
                state["pending"] = None
        event["blocked"] = state["blocked"]
    else:
        if not pending:
            raise HTTPException(409, "No proposal to decide.")
        candidate = pending["candidate"]
        event.update(release=candidate["id"], requester=pending["requester"], kind=pending["kind"])
        if body.action == "approve":
            if actor == pending["requester"]:
                raise HTTPException(403, "Another Owner must approve the release.")
            member = await Orgs.membership(scope[4:], pending["requester"], database=database)
            if not member or member["role"] != "Owner" or member.get("suspended"):
                raise HTTPException(409, "The proposing Owner is no longer eligible.")
            await verify(scope, candidate, database=database)
            p = candidate["profile"]
            route = dict(id=p["id"], region=p["region"], fingerprint=p["fingerprint"], actor=actor,
                         revision=body.routeRevision+1, agents=[a["agent"] for a in candidate["pins"]])
            previous = state.get("previous") if state.get("blocked") else active
            if pending["kind"] == "rollback":
                previous = None
            state.update(active=candidate, previous=previous, pending=None, blocked=False, last=None,
                         activation=dict(event, proposalReason=pending["reason"]))
        else:
            state["pending"] = None
    state["revision"] = event["revision"]
    state["history"] = (state.get("history", []) + [event])[-100:]
    if await ReleaseStore.replace(scope, doc, route, state, body.routeRevision, body.revision, database=database):
        return {"revision": state["revision"]}
    raise HTTPException(409, "Concurrent update. Refresh and review again.")


async def check(ctx, route, *, database=None):
    """Revalidate the actual server-built request, including the captured publication."""
    scope = ctx["tenant_id"]
    doc = await read(scope, database=database)
    state = doc.get("release", {})
    active = state.get("active")
    if not active:
        return not ctx.get("release_evidence") and doc.get("value", {}).get("revision", 0) == route["revision"]
    proof = next((p for p in active["pins"] if p["agent"] == ctx.get("asset_id")), None)
    evidence = dict(release=active["id"], revision=state["revision"], evaluator=active["evaluator"],
                    profile=active["profile"]["fingerprint"], pin=proof)
    if evidence != ctx.setdefault("release_evidence", evidence):
        return False
    if (state["blocked"] or ctx.get("mode") != "published" or not proof or proof != ctx.get("request_pin")
            or doc["value"]["revision"] != route["revision"] or route.get("fingerprint") != evidence["profile"]):
        return False
    agent = await assets.get(proof["agent"], scope, database=database)
    if not agent or agent["operational_status"] != "active" or agent["risk_class"] == "prohibited":
        return False
    mid = route["provider"]+":"+route["model"]
    registered = await ReleaseStore.registered(mid, database=database)
    return bool(registered and registered["status"] == "approved" and proof == await published(scope, proof["agent"], database=database))

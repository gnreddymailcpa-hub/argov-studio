"""Centralized server-side authorization: tenant resolution, membership, roles and the staging fallback approver."""
import os
import re
from dataclasses import dataclass

from fastapi import Request
from fastapi.responses import JSONResponse

from core.admin_mfa import mfa_elevated
from core.db import Orgs, db
from core.identity import Identity
from core import meter

UUID = re.compile(r"^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$")


def deny(msg, status=403):
    return JSONResponse({"error": msg}, status_code=status, headers={"Cache-Control": "no-store"})


@dataclass
class Tenant:
    tenant_id: str
    role: str            # Owner | Editor | Viewer | FallbackApprover
    org: dict | None
    personal: bool


def fallback_orgs() -> set[str]:
    if os.environ["APP_ENV"] != "staging":
        return set()
    return {x.strip() for x in os.environ.get("STAGING_FALLBACK_APPROVAL_ORGS", "").split(",") if x.strip()}


async def load_org(oid, ident, *, database=None):
    """Returns (org, member, error). Membership is always read server-side."""
    database = db if database is None else database
    if not oid or not UUID.fullmatch(oid):
        return None, None, deny("Organization access denied.")
    org = await Orgs.get(oid, database=database)
    member = await Orgs.membership(oid, ident.user_id, database=database) if org else None
    if not org:
        return None, None, deny("Organization access denied.")
    if org.get("suspended") or (member or {}).get("suspended"):
        return None, None, deny("Organization access is suspended.")
    from core.subscriptions import state
    if state(org) not in ("active","trial"):
        return None, None, deny("Organization subscription unavailable. Contact your administrator.")
    if org["month"] != meter.month():
        await database.organizations.update_one({"org_id":oid,"month":org["month"]},
                                          {"$set":{"used":0,"month":meter.month()}})
        org = await Orgs.get(oid, database=database)
    return org, member, None


async def resolve(request: Request, ident: Identity, allow_fallback=False):
    """Returns (Tenant, error). A verified Super Admin is a FallbackApprover only for explicitly authorized staging orgs."""
    oid = request.query_params.get("org")
    if oid is None:
        return Tenant("person-" + ident.user_id, "Owner", None, True), None
    org, member, err = await load_org(oid, ident)
    if err:
        return None, err
    if member:
        return Tenant("org-" + oid, member["role"], org, False), None
    if allow_fallback and oid in fallback_orgs() and await mfa_elevated(request, ident):
        return Tenant("org-" + oid, "FallbackApprover", org, False), None
    return None, deny("Organization access denied.")


async def eligible_approvers(tenant_id: str, requester_id: str, *, allow_fallback=True, database=None) -> str | None:
    """Returns a description of who can approve, or None when no independent approver exists."""
    if tenant_id.startswith("person-"):
        return None
    oid = tenant_id[4:]
    owners = [m for m in await Orgs.members(oid, database=database) if m["role"] == "Owner" and not m.get("suspended") and m["user_id"] != requester_id]
    if owners:
        return "an organization owner"
    if allow_fallback and oid in fallback_orgs():
        return "the Argov staging Super Admin"
    return None

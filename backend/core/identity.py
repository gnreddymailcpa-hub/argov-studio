"""Replaceable identity interface. Studio code depends only on `Identity` and `current_identity`;
swap ClerkIdentityProvider for another provider without touching routes."""
import os
from dataclasses import dataclass

import requests
from fastapi import Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from clerk_auth import require_user
from core.db import Users, Audit

ENV = "live" if os.environ.get("CLERK_PUBLISHABLE_KEY", "").startswith("pk_live_") else "preview"


@dataclass
class Identity:
    user_id: str
    session_id: str
    email: str
    email_verified: bool
    platform_role: str


class ClerkIdentityProvider:
    @staticmethod
    def _fetch(user_id: str) -> tuple[str, bool]:
        r = requests.get(f"https://api.clerk.com/v1/users/{user_id}", timeout=10,
                         headers={"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "argov-studio"})
        r.raise_for_status()
        u = r.json()
        primary = next((e for e in u["email_addresses"] if e["id"] == u.get("primary_email_address_id")), (u["email_addresses"] or [None])[0])
        if not primary:
            return "", False
        return primary["email_address"].lower(), (primary.get("verification") or {}).get("status") == "verified"

    async def resolve(self, session: dict) -> Identity:
        uid = session["user_id"]
        user = await Users.get(uid)
        if os.getenv("ARGOV_IDENTITY") == "gateway":
            email = session["gateway_email"]
            if not user or user.get("email") != email or not user.get("email_verified"):
                user = await Users.upsert(uid, email, True, ENV)
            return Identity(uid, session["session_id"], email, True, user.get("platform_role","user"))
        if not user or not user.get("email_verified"):
            email, verified = await run_in_threadpool(self._fetch, uid)
            user = await Users.upsert(uid, email, verified, ENV)
        return Identity(uid, session.get("session_id") or "", user["email"], bool(user.get("email_verified")), user.get("platform_role", "user"))


provider = ClerkIdentityProvider()


async def current_identity(session: dict = Depends(require_user)) -> Identity:
    ident = await provider.resolve(session)
    if not ident.email_verified:
        raise HTTPException(status_code=403, detail="Verify your email address before using Studio.")
    await sync_super_admin(ident)
    allowed = {e.strip().lower() for e in (os.environ["STAGING_ALLOWED_EMAILS"] + "," + os.environ.get("SUPER_ADMIN_EMAIL", "")).split(",") if e.strip()}
    if ident.email not in allowed:
        raise HTTPException(status_code=403, detail=f"This staging environment is restricted to authorized testers. You are signed in as {ident.email}, which is not on the tester list.")
    return ident


async def sync_super_admin(ident: Identity):
    """Grants the platform role only to the verified SUPER_ADMIN_EMAIL; never to the first user."""
    configured = {e.strip().lower() for e in os.environ.get("SUPER_ADMIN_EMAIL", "").split(",") if e.strip()}
    if ident.email in configured and ident.email_verified and ident.platform_role != "super_admin":
        await Users.set_role(ident.user_id, "super_admin")
        await Audit.log("platform", ident.email, "super_admin_granted", "verified SUPER_ADMIN_EMAIL")
        ident.platform_role = "super_admin"
    elif ident.platform_role == "super_admin" and (ident.email not in configured or not ident.email_verified):
        # Removed from SUPER_ADMIN_EMAIL (or email no longer verified): withdraw immediately, end elevated sessions.
        from core.db import AdminSessions
        await Users.set_role(ident.user_id, "user")
        await AdminSessions.revoke_user(ident.user_id, "super admin role withdrawn")
        await Audit.log("platform", ident.email, "super_admin_revoked", "no longer in SUPER_ADMIN_EMAIL")
        ident.platform_role = "user"


def same_origin(request: Request) -> bool:
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host", "")).split(",")[0].strip()
    origin = request.headers.get("origin", "")
    return bool(origin) and origin.split("://", 1)[-1] == host

"""Super Admin MFA: authenticator-app TOTP, hashed one-time recovery codes, rate-limited verification,
and a short-lived signed elevation cookie bound to the Clerk session."""
import base64
import hashlib
import io
import os
import secrets
import time

import jwt
import pyotp
import qrcode
import qrcode.image.svg
from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from core.db import AdminSessions, Audit, MfaStore, RateLimits
from core.identity import Identity, current_identity, same_origin

router = APIRouter(prefix="/api/admin-security")
COOKIE = "argov_admin_mfa"
TTL = 8 * 3600
MAX_FAILS = 5
LOCK_SECONDS = 900
_fernet = Fernet(os.environ["MFA_ENCRYPTION_KEY"].encode())


def _hash(code: str) -> str:
    return hashlib.sha256(code.strip().upper().replace("-", "").encode()).hexdigest()


async def _issue(resp: Response, ident: Identity):
    """Elevation is a server-side session record; the cookie only carries its id, so revocation is immediate."""
    jti = await AdminSessions.open(ident.user_id, ident.session_id, TTL)
    token = jwt.encode({"sub": ident.user_id, "sid": ident.session_id, "jti": jti, "exp": int(time.time()) + TTL, "mfa": True}, os.environ["MFA_SESSION_SECRET"], algorithm="HS256")
    resp.set_cookie(COOKIE, token, max_age=TTL, httponly=True, secure=True, samesite="strict", path="/")


async def mfa_elevated(request: Request, ident: Identity) -> bool:
    if ident.platform_role != "super_admin":
        return False
    try:
        c = jwt.decode(request.cookies.get(COOKIE, ""), os.environ["MFA_SESSION_SECRET"], algorithms=["HS256"])
    except jwt.PyJWTError:
        return False
    if not (c.get("sub") == ident.user_id and c.get("sid") == ident.session_id and c.get("mfa") is True):
        return False
    return await AdminSessions.active(c.get("jti", ""), ident.user_id, ident.session_id)


def _require_admin(ident: Identity):
    if ident.platform_role != "super_admin":
        raise HTTPException(status_code=403, detail="Super Admin access required.")


def _check_origin(request: Request):
    if not same_origin(request):
        raise HTTPException(status_code=403, detail="Invalid request origin.")


class Code(BaseModel):
    code: str


@router.get("/status")
async def status(request: Request, ident: Identity = Depends(current_identity)):
    rec = await MfaStore.get(ident.user_id) if ident.platform_role == "super_admin" else None
    return {"email": ident.email, "super_admin": ident.platform_role == "super_admin", "enrolled": bool(rec and rec.get("enrolled")),
            "elevated": (await mfa_elevated(request, ident)), "recovery_remaining": len(rec.get("recovery_hashes", [])) if rec else 0}


@router.post("/enroll")
async def enroll(request: Request, ident: Identity = Depends(current_identity)):
    _check_origin(request)
    _require_admin(ident)
    rec = await MfaStore.get(ident.user_id)
    if rec and rec.get("enrolled"):
        raise HTTPException(status_code=409, detail="Authenticator already enrolled. Use recovery to reset it.")
    secret = pyotp.random_base32()
    await MfaStore.put(ident.user_id, {"secret_enc": _fernet.encrypt(secret.encode()).decode(), "enrolled": False, "recovery_hashes": []})
    uri = pyotp.TOTP(secret).provisioning_uri(name=ident.email, issuer_name="Argov Studio Staging")
    buf = io.BytesIO()
    qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage).save(buf)
    await Audit.log("platform", ident.email, "mfa_enroll_started")
    return {"secret": secret, "otpauth_uri": uri, "qr_svg": "data:image/svg+xml;base64," + base64.b64encode(buf.getvalue()).decode()}


async def _verify(ident: Identity, code: str, allow_recovery: bool) -> bool:
    key = "mfa-fail:" + ident.user_id
    if await RateLimits.hit(key, LOCK_SECONDS) > MAX_FAILS:  # atomic: concurrent guesses each take a slot first
        await Audit.log("platform", ident.email, "mfa_locked")
        raise HTTPException(status_code=429, detail="Too many failed codes. Try again in 15 minutes.")
    rec = await MfaStore.get(ident.user_id)
    if not rec:
        raise HTTPException(status_code=400, detail="Start authenticator enrollment first.")
    secret = _fernet.decrypt(rec["secret_enc"].encode()).decode()
    totp, entered, now = pyotp.TOTP(secret), code.strip().replace(" ", ""), time.time()
    step = next((totp.timecode(now + o * 30) for o in (-1, 0, 1) if totp.at(now + o * 30) == entered), None) if entered.isdigit() else None
    ok = step is not None and await MfaStore.advance_step(ident.user_id, step)  # each TOTP code works once, atomically
    if not ok and allow_recovery and await MfaStore.consume_recovery(ident.user_id, _hash(code)):
        await Audit.log("platform", ident.email, "mfa_recovery_code_used")
        ok = True
    if not ok:
        await Audit.log("platform", ident.email, "mfa_failed")
        return False
    await RateLimits.clear(key)
    return True


@router.post("/confirm")
async def confirm(body: Code, request: Request, response: Response, ident: Identity = Depends(current_identity)):
    _check_origin(request)
    _require_admin(ident)
    rec = await MfaStore.get(ident.user_id)
    if not rec or rec.get("enrolled"):
        raise HTTPException(status_code=409, detail="No pending enrollment.")
    if not await _verify(ident, body.code, False):
        raise HTTPException(status_code=400, detail="Code not accepted. Check your authenticator time and retry.")
    codes = ["-".join([secrets.token_hex(2).upper(), secrets.token_hex(2).upper()]) for _ in range(10)]
    await MfaStore.put(ident.user_id, {"enrolled": True, "recovery_hashes": [_hash(c) for c in codes]})
    await Audit.log("platform", ident.email, "mfa_enrolled")
    await _issue(response, ident)
    return {"recovery_codes": codes}


@router.post("/verify")
async def verify(body: Code, request: Request, response: Response, ident: Identity = Depends(current_identity)):
    _check_origin(request)
    _require_admin(ident)
    rec = await MfaStore.get(ident.user_id)
    if not rec or not rec.get("enrolled"):
        raise HTTPException(status_code=400, detail="Enroll an authenticator first.")
    if not await _verify(ident, body.code, True):
        raise HTTPException(status_code=400, detail="Code not accepted.")
    await Audit.log("platform", ident.email, "mfa_verified")
    await _issue(response, ident)
    return {"elevated": True}


@router.post("/end")
async def end(request: Request, response: Response, ident: Identity = Depends(current_identity)):
    _check_origin(request)
    response.delete_cookie(COOKIE, path="/")
    await AdminSessions.revoke_user(ident.user_id, "ended by user")
    if ident.platform_role == "super_admin":
        await Audit.log("platform", ident.email, "admin_session_ended")
    return {"ok": True}


@router.get("/audit")
async def audit(request: Request, ident: Identity = Depends(current_identity)):
    if not (await mfa_elevated(request, ident)):
        raise HTTPException(status_code=403, detail="Super Admin MFA required.")
    return {"events": await Audit.recent("platform")}


class UsageCorrection(Code):
    event_id: str
    input_tokens: int
    output_tokens: int
    cached: int = 0
    not_charged: bool = False

    class Config:
        extra = "forbid"


@router.post("/usage-correction")
async def correct_usage(body: UsageCorrection, request: Request, ident: Identity = Depends(current_identity)):
    from core import meter
    _check_origin(request)
    _require_admin(ident)
    if not await mfa_elevated(request, ident) or not await _verify(ident, body.code, False):
        raise HTTPException(403, "An elevated session and a fresh authenticator code are required.")
    counts = body.input_tokens, body.output_tokens, body.cached
    if (min(counts) < 0 or max(counts) > 10_000_000 or body.cached > body.input_tokens
            or body.not_charged != (sum(counts) == 0)):
        raise HTTPException(422, "Provide the provider's token counts or confirm zero usage.")
    result = await meter.adjust_unconfirmed(body.event_id, *counts, ident.email, body.not_charged)
    if result is None:
        raise HTTPException(409, "No matching unconfirmed event.")
    return result

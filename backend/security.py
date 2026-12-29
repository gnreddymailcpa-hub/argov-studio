import os, hashlib, time, re
from types import SimpleNamespace
from fastapi import Request, HTTPException
from pymongo import AsyncMongoClient

env=os.environ
db=AsyncMongoClient(env["MONGO_URL"])[env["DB_NAME"]]
def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()
def need(ok,status=403):
    if not ok: raise HTTPException(status,"Access denied or request expired")
def same_origin(r):
    return r.headers.get("origin")==env["TL67_PUBLIC_ORIGIN"]
def eat_mode():
    origin = env.get("TL67_PUBLIC_ORIGIN", "")
    return bool(
        env.get("TL_ENVIRONMENT") == "preproduction"
        and env.get("TL71_SYNTHETIC_ONLY") == "yes"
        and env.get("TL71_EAT_ORIGIN") == origin
        and re.fullmatch(r"https://[a-z0-9-]+[.]preview[.]emergentagent[.]com", origin)
        and re.fullmatch(r"cpvia_eat_[a-z0-9_]+", env.get("DB_NAME", ""))
        and env.get("TL67_KILL_SWITCH") == "on"
    )

def shared_eat_password_only():
    return bool(env.get("TL_ENVIRONMENT") == "shared"
                and env.get("TL71_SHARED_ADMIN_PASSWORD_ONLY") == "on"
                and env.get("TL_ADMIN_MFA_REQUIRED") == "false"
                and env.get("TL67_KILL_SWITCH") == "on")

def password_only():
    return (eat_mode() and env.get("TL_ADMIN_MFA_REQUIRED") == "false") or shared_eat_password_only()

def session_policy():
    return digest(str((env["TL67_PUBLIC_ORIGIN"], eat_mode(), password_only(), env["TL67_ADMIN_EMAIL"])))

async def current_identity(request:Request):
    s=await db.sessions.find_one({"_id":digest(request.cookies.get("__Host-tl","")),"until":{"$gt":time.time()}})
    need(s,401)
    u=await db.members.find_one({"_id":s["email"],"active":True})
    need(u and s.get("policy") == session_policy()
         and s.get("generation") == u.get("generation"), 401)
    if u["role"] == "Admin":
        need(u["_id"] == env["TL67_ADMIN_EMAIL"].lower()
             and (password_only() or s.get("mfa") is True), 401)
    return SimpleNamespace(email=u["_id"],role=u["role"],org=u["org"])
async def mfa_elevated(request,ident):
    return ident.role=="Admin"
class Audit:
    @staticmethod
    async def log(org,email,event,detail):
        await db.audit.insert_one(dict(org=org,email=email,event=event,detail=detail,at=int(time.time())))

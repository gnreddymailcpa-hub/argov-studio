import os, hashlib, secrets, time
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
async def current_identity(request:Request):
    s=await db.sessions.find_one({"_id":digest(request.cookies.get("__Host-tl","")),"until":{"$gt":time.time()}})
    need(s,401)
    u=await db.members.find_one({"_id":s["email"],"active":True})
    need(u,401)
    return SimpleNamespace(email=u["_id"],role=u["role"],org=u["org"])
async def mfa_elevated(request,ident):
    return ident.role=="Admin"
class Audit:
    @staticmethod
    async def log(org,email,event,detail):
        await db.audit.insert_one(dict(org=org,email=email,event=event,detail=detail,at=int(time.time())))

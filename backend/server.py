from fastapi import FastAPI, Depends
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import asyncio
import datetime
import hashlib
import re
import secrets
import time
import pyotp
import qrcode
import qrcode.image.svg
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request
from security import Audit, current_identity, db, digest, env, need, same_origin
import triallens66 as ai
from security import eat_mode, password_only, session_policy

def password(p,salt):
    return hashlib.scrypt(p.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
def expiry(t):
    return datetime.datetime.fromtimestamp(t,datetime.timezone.utc)
@asynccontextmanager
async def lifespan(app):
    need(env["TL67_PUBLIC_ORIGIN"].startswith("https://") and len(env["TL67_ADMIN_PASSWORD"])>=16)
    if not password_only():
        key = env.get("TL67_TOTP_SECRET", "")
        need(len(key) >= 32 and re.fullmatch(r"[A-Za-z2-7]+={0,6}", key))
        pyotp.TOTP(key).now()  # Validate decoding before accepting requests.
    if env.get("TL_ENVIRONMENT") == "preproduction":
        need(eat_mode() and env.get("TL_TESTER_MFA_REQUIRED", "false") == "false")
    await db.members.create_index("username", unique=True, sparse=True)
    await db.platform_settings.create_index("key",unique=True)
    await db.sessions.create_index("email")
    await db.audit.create_index([("org",1),("at",-1)])
    await db.reports.create_index([("org",1),("created",-1)])
    await db.reports.create_index([("org",1),("author",1),("created",-1)])
    for c in [db.sessions,db.reports,db.limits]:
        await c.create_index("expires",expireAfterSeconds=0)
    await db.members.update_one({"_id":env["TL67_ADMIN_EMAIL"].lower(),"role":"Admin"},{"$set":dict(org="platform",active=True)},upsert=True)
    yield
app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
app.include_router(ai.router)
import stage80
app.include_router(stage80.router)
import stage81
app.include_router(stage81.router)
import stage82_remote
app.include_router(stage82_remote.router)
@app.middleware("http")
async def secure(r,nxt):
    if r.method!="GET" and not same_origin(r):return JSONResponse({},403)
    res=await nxt(r)
    res.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","Strict-Transport-Security":"max-age=31536000"})
    return res
@app.get("/api/health")
async def health():
    await db.command("ping")
    return {"version":"68"}
def temporary_login():
    return eat_mode() or env.get("TL71_TEMP_PASSWORD_LOGIN") == "on"

@app.get("/api/access-mode")
async def access_mode():
    return {"eat": eat_mode(), "passwordOnlyAdmin": password_only(), "temporaryLogin": temporary_login()}

@app.post("/api/login")
async def login(request:Request):
    a=await ai.read(request,2048)
    email=str(a.get("email")).lower().strip()
    pwd=str(a.get("password",""))
    now=time.time()
    need(12<=len(pwd)<=200 and len(email)<=200,400)
    if "@" not in email:
        alias = await db.members.find_one({"username": email}, {"_id": 1})
        if alias:
            email = alias["_id"]
    n=await db.limits.find_one_and_update({"_id":digest(email)+str(int(now//300))},{"$inc":{"n":1},"$set":{"expires":expiry(now+600)}},upsert=True,return_document=True)
    need(n["n"]<=10,429)
    u=await db.members.find_one({"_id":email,"active":True})
    mfa = False
    try:
        need(u)
        if u["role"] == "Admin":
            need(email == env["TL67_ADMIN_EMAIL"].lower() and
                 secrets.compare_digest(pwd.encode(), env["TL67_ADMIN_PASSWORD"].encode()))
            if not password_only():
                need(pyotp.TOTP(env["TL67_TOTP_SECRET"]).verify(str(a.get("code"))))
                tick = int(now // 30)
                need((await db.members.update_one({"_id": email, "tick": {"$ne": tick}},
                                                  {"$set": {"tick": tick}})).modified_count)
                mfa = True
        elif "invite" in u:
            if temporary_login() and not a.get("code"):
                need(secrets.compare_digest(digest(pwd), u["invite"]) and u["until"] > now)
                return {"changeRequired": True}
            code = digest(str(a.get("code")))
            need(code == u["invite"] and u["until"] > now and digest(pwd) != code)
            salt = secrets.token_hex()
            value = await asyncio.to_thread(password, pwd, salt)
            need((await db.members.update_one(
                {"_id": email, "invite": code, "active": True, "until": {"$gt": time.time()}},
                {"$set": dict(salt=salt, value=value), "$unset": {"invite": 1, "until": 1}}
            )).modified_count)
        else:
            need(secrets.compare_digest(u["value"], await asyncio.to_thread(password, pwd, u["salt"])))
    except HTTPException:
        if u:
            await Audit.log(u["org"], email, "login denied", u["role"])
        raise
    token=secrets.token_urlsafe(32)
    ttl=int(env.get("TL67_SESSION_SECONDS",3600))
    await db.sessions.insert_one(dict(_id=digest(token),email=email,mfa=mfa,policy=session_policy(),generation=u.get("generation"),until=now+ttl,expires=expiry(now+ttl)))
    await Audit.log(u["org"],email,"login",u["role"])
    res=JSONResponse({"path":"/admin" if u["role"]=="Admin" else "/workspace"})
    res.set_cookie("__Host-tl",token,secure=True,httponly=True,samesite="strict",max_age=ttl)
    return res
@app.post("/api/logout")
async def logout(request:Request):
    await db.sessions.delete_one({"_id":digest(request.cookies.get("__Host-tl",""))})
    res=JSONResponse({})
    res.delete_cookie("__Host-tl",secure=True,httponly=True)
    return res
@app.get("/api/me")
async def me(u=Depends(current_identity)):
    return vars(u)
@app.get("/api/members")
async def members(u=Depends(current_identity)):
    need(u.role == "Admin")
    now = time.time()
    rows = []
    fields = {"username": 1, "org": 1, "role": 1, "active": 1, "until": 1, "invite": 1}
    async for m in db.members.find({"role": {"$in": ["Owner", "Reviewer", "Analyst"]}}, fields).sort("_id", 1):
        status = "Active" if m.get("active") else "Revoked"
        # Activated legacy records may retain an old expiry. Match the login check.
        if status == "Active" and "invite" in m:
            status = "Pending" if (m.get("until") or 0) > now else "Expired"
        rows.append(dict(email=m["_id"], username=m.get("username", ""), org=m["org"],
                         role=m["role"], status=status))
    return JSONResponse(rows, headers={"Cache-Control": "no-store"})


@app.post("/api/member")
async def member(request:Request,u=Depends(current_identity)):
    need(u.role=="Admin")
    a=await ai.read(request,1024)
    email=str(a.get("email")).lower().strip()
    org=str(a.get("org")).strip().lower()
    role=a.get("role")
    need(re.fullmatch(r"[a-z0-9-]{3,60}",org) and org!="platform" and re.fullmatch(r"[^@\s]+@[^@\s]+",email),400)
    code = secrets.token_urlsafe(32)
    if role in ("Revoke", "Reset", "Reactivate", "End sessions"):
        query = {"_id": email, "org": org, "role": {"$ne": "Admin"}}
        values = {"generation": secrets.token_hex()}
        update = {"$set": values}
        if role == "Revoke":
            values["active"] = False
            code = "Access disabled"
        elif role == "End sessions":
            code = "Sessions ended"
        else:
            query["active"] = role == "Reset"
            values.update(active=True, invite=digest(code), until=time.time()+86400)
            update["$unset"] = {"salt": 1, "value": 1}
        need((await db.members.update_one(query, update)).modified_count)
        await db.sessions.delete_many({"email": email})
    else:
        need(role in ("Analyst","Reviewer","Owner"))
        record = dict(_id=email, org=org, role=role, active=True, invite=digest(code), until=time.time()+86400)
        username = str(a.get("username", "")).lower().strip()
        if username:
            need(re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,49}", username), 400)
            record["username"] = username
        try:
            await db.members.insert_one(record)
        except ai.DuplicateKeyError:
            if await db.members.find_one({"_id": email}, {"_id": 1}):
                raise HTTPException(409, "Email already registered. Find the existing user in Users & roles.")
            if username and await db.members.find_one({"username": username}, {"_id": 1}):
                raise HTTPException(409, "Username already taken. Choose another username.")
            raise HTTPException(409, "Account conflict. Refresh Users & roles.")
    await Audit.log(org,u.email,"membership "+role,email)
    return JSONResponse({"code": code}, headers={"Cache-Control": "no-store"})
vault=Fernet(env["TL67_EVIDENCE_KEY"])
def live(u):
    need(u.role!="Admin")
    return {"org":u.org,"until":{"$gt":time.time()}}
@app.post("/api/reports")
async def submit(request:Request,u=Depends(current_identity)):
    live(u)
    a=await ai.read(request,160000)
    need(set(a)=={"text"} and isinstance(a["text"],str) and 1<len(a["text"])<=100000,400)
    text=a["text"]
    key=secrets.token_hex(12)
    until=time.time()+86400*int(env.get("TL67_REPORT_DAYS",7))
    await db.reports.insert_one(dict(_id=key,org=u.org,author=u.email,state="Pending",sha=digest(text),body=vault.encrypt(text.encode()),until=until,expires=expiry(until),created=int(time.time())))
    await Audit.log(u.org,u.email,"submitted",key+" "+digest(text))
    return {"id":key}
@app.get("/api/reports")
async def history(u=Depends(current_identity)):
    q=live(u)
    if u.role=="Analyst":q["author"]=u.email
    return [r async for r in db.reports.find(q,{"body":0}).sort("created",-1).limit(100)]
def verified_text(report):
    try:
        text = vault.decrypt(report["body"]).decode("utf-8")
        if digest(text) == report["sha"]:
            return text
    except (InvalidToken, UnicodeError, TypeError, KeyError, ValueError):
        pass
    raise HTTPException(409, "Evidence integrity check failed. Review and export are blocked.")

@app.get("/api/reports/{key}")
async def view(key:str,download:bool=False,u=Depends(current_identity)):
    r=await db.reports.find_one({**live(u),"_id":key})
    need(r and (u.role!="Analyst" or r["author"]==u.email))
    need(not download or r["state"]=="Approved")
    text=verified_text(r)
    del r["body"]
    await Audit.log(u.org,u.email,"export" if download else "view",key)
    return dict(**r,text=text)
@app.post("/api/reports/{key}")
async def decide(key:str,request:Request,u=Depends(current_identity)):
    need(u.role in ("Owner","Reviewer"))
    a=await ai.read(request,512)
    need(a.get("state") in ("Approved","Rejected") and isinstance(a.get("sha"),str))
    criteria={**live(u),"_id":key,"author":{"$ne":u.email},"sha":a["sha"],"state":"Pending"}
    report=await db.reports.find_one(criteria)
    need(report,409)
    verified_text(report)
    criteria["body"]=report["body"]
    criteria.update(live(u))
    result=await db.reports.update_one(criteria,{"$set":{"state":a["state"],"reviewer":u.email,"decided":int(time.time())}})
    need(result.modified_count,409)
    await Audit.log(u.org,u.email,a["state"],key+" "+a["sha"])
    return {"ok":True}
@app.get("/api/audit")
async def audit(u=Depends(current_identity)):
    need(u.role in ("Owner","Admin"))
    scope = {"org": u.org} if u.role == "Owner" else {"event": {"$regex": "^(login|membership )"}}
    return [r async for r in db.audit.find(scope,{"_id":0}).sort("at",-1).limit(200)]


ENROL = {"key": "mfa_enrolment"}
NO_STORE = {"Cache-Control": "no-store"}

async def enrolment():
    doc = await db.platform_settings.find_one(ENROL)
    need(doc and doc["until"] > time.time() and doc["tries"] < 5, 409)
    return doc, vault.decrypt(doc["body"]).decode()

@app.post("/api/admin/mfa/start")
async def mfa_start(u=Depends(current_identity)):
    need(u.role == "Admin")
    key = pyotp.random_base32(32)
    await db.platform_settings.update_one(ENROL, {"$set": dict(body=vault.encrypt(key.encode()), until=time.time()+900, tries=0, verified=False)}, upsert=True)
    uri = pyotp.TOTP(key).provisioning_uri(name=u.email, issuer_name="TrialLens production")
    svg = qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage, box_size=8).to_string(encoding="unicode")
    await Audit.log("platform", u.email, "login MFA enrolment started", "Admin")
    return JSONResponse({"svg": svg, "account": u.email, "issuer": "TrialLens production"}, headers=NO_STORE)

@app.post("/api/admin/mfa/verify")
async def mfa_verify(request: Request, u=Depends(current_identity)):
    need(u.role == "Admin")
    doc, key = await enrolment()
    code = str((await request.json()).get("code", ""))
    if not (re.fullmatch(r"\d{6}", code) and pyotp.TOTP(key).verify(code, valid_window=1)):
        await db.platform_settings.update_one(ENROL, {"$inc": {"tries": 1}})
        raise HTTPException(403, "Code not accepted. Wait for a new code and try again.")
    await db.platform_settings.update_one(ENROL, {"$set": {"verified": True}})
    await Audit.log("platform", u.email, "login MFA enrolment verified", "Admin")
    return JSONResponse({"secret": key}, headers=NO_STORE)

@app.post("/api/admin/mfa/key")
async def mfa_key(request: Request, u=Depends(current_identity)):
    need(u.role == "Admin")
    doc, key = await enrolment()
    pwd = str((await request.json()).get("password", ""))
    if not secrets.compare_digest(pwd.encode(), env["TL67_ADMIN_PASSWORD"].encode()):
        await db.platform_settings.update_one(ENROL, {"$inc": {"tries": 1}})
        await Audit.log("platform", u.email, "login MFA manual key denied", "Admin")
        raise HTTPException(403, "Password not accepted.")
    await Audit.log("platform", u.email, "login MFA manual key revealed", "Admin")
    return JSONResponse({"secret": key}, headers=NO_STORE)

@app.post("/api/admin/mfa/clear")
async def mfa_clear(u=Depends(current_identity)):
    need(u.role == "Admin")
    await db.platform_settings.delete_one(ENROL)
    await Audit.log("platform", u.email, "login MFA enrolment cleared", "Admin")
    return JSONResponse({}, headers=NO_STORE)

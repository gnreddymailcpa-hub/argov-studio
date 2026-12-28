import hashlib, json, os, secrets, sys, time
import httpx, pyotp
from dotenv import dotenv_values
from pymongo import MongoClient
from cryptography.fernet import Fernet

E = dotenv_values("/app/backend/.env")
URL = E["TL67_PUBLIC_ORIGIN"]
db = MongoClient(E["MONGO_URL"])[E["DB_NAME"]]
results = []
ACC = "/app/memory/synthetic_accounts.json"

def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (" · " + str(detail) if detail else ""), flush=True)

def client(origin=URL):
    h = {"origin": origin} if origin else {}
    return httpx.Client(base_url=URL + "/api/", headers=h, timeout=30)

def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()

def cookie_attrs(r):
    sc = r.headers.get("set-cookie", "")
    return sorted(p.strip().split("=")[0].lower() for p in sc.split(";")[1:])

# 67A health and headers
c = client()
r = c.get("health")
check("health version 68", r.status_code == 200 and r.json() == {"version": "68"})
check("API security headers", all(k in r.headers for k in ["strict-transport-security", "x-content-type-options", "referrer-policy", "cache-control"]), r.headers.get("strict-transport-security"))

# 67I origin checks
check("POST without Origin refused", client(None).post("login", json={}).status_code == 403)
check("POST cross-origin refused", client("https://evil.example").post("login", json={}).status_code == 403)
check("Non-JSON content type refused", c.post("login", content="email=x", headers={"content-type": "application/x-www-form-urlencoded"}).status_code == 403)

# 67B admin MFA
admin_email = E["TL67_ADMIN_EMAIL"]
check("Admin wrong password refused", c.post("login", json=dict(email=admin_email, password="wrong-password-123", code="000000")).status_code == 403)
check("Admin missing TOTP refused", c.post("login", json=dict(email=admin_email, password=E["TL67_ADMIN_PASSWORD"], code="")).status_code == 403)
while time.time() % 30 > 25:
    time.sleep(1)
code = pyotp.TOTP(E["TL67_TOTP_SECRET"]).now()
admin = client()
r = admin.post("login", json=dict(email=admin_email, password=E["TL67_ADMIN_PASSWORD"], code=code))
check("Admin password + TOTP login", r.status_code == 200 and r.json()["path"] == "/admin")
attrs = cookie_attrs(r)
check("Session cookie __Host- Secure HttpOnly SameSite=Strict Path=/", r.headers.get("set-cookie", "").startswith("__Host-tl=") and {"secure", "httponly", "samesite", "path", "max-age"} <= set(attrs), attrs)
check("TOTP replay in same window refused", client().post("login", json=dict(email=admin_email, password=E["TL67_ADMIN_PASSWORD"], code=code)).status_code == 403)

# 67D model policy
v = admin.get("triallens/admin").json()
s = v["settings"]
check("Kill switch: provider not configured, cloud inactive", v["configured"] is False and v["active"] is False, dict(profiles=v["profiles"], attempts=v["attempts"]))
check("Enable cloud refused while kill switch on", admin.post("triallens/admin", json=dict(s, enabled=True)).status_code == 409)
check("Out-of-range timeout refused", admin.post("triallens/admin", json=dict(s, timeout=99)).status_code == 400)
check("Unknown setting refused", admin.post("triallens/admin", json=dict(s, extra=1)).status_code == 400)
r = admin.post("triallens/admin", json=dict(s, timeout=12, daily=20, minute=4, priority="safety"))
check("Quota/timeout/priority update saved", r.status_code == 200 and r.json()["settings"]["revision"] == s["revision"] + 1 and r.json()["settings"]["timeout"] == 12)
check("Stale revision refused", admin.post("triallens/admin", json=dict(s, timeout=10)).status_code == 409)

# 67C tenants
orgs = ["championship", "partner-test"]
roles = ["Owner", "Analyst", "Reviewer"]
acc = json.load(open(ACC)) if os.path.exists(ACC) else {}
U = {}
for org in orgs:
    for role in roles:
        email = f"{role.lower()}@{org}.synthetic"
        u = client()
        if email in acc:
            ok = u.post("login", json=dict(email=email, password=acc[email]["password"])).status_code == 200
        else:
            r = admin.post("member", json=dict(org=org, email=email, role=role))
            pwd = secrets.token_urlsafe(18)
            ok = r.status_code == 200 and u.post("login", json=dict(email=email, password=pwd, code=r.json()["code"])).status_code == 200
            acc[email] = dict(org=org, role=role, password=pwd)
        check(f"Provision + login {role} @ {org}", ok)
        U[(org, role)] = u
json.dump(acc, open(ACC, "w"), indent=1)
os.chmod(ACC, 0o600)
check("Duplicate invitation refused", admin.post("member", json=dict(org="championship", email="owner@championship.synthetic", role="Owner")).status_code == 409)
check("Reserved 'platform' org refused", admin.post("member", json=dict(org="platform", email="x@y.synthetic", role="Owner")).status_code == 400)
check("Invalid role refused", admin.post("member", json=dict(org="championship", email="z@y.synthetic", role="Admin")).status_code == 403)
co, ca, cr = U[("championship", "Owner")], U[("championship", "Analyst")], U[("championship", "Reviewer")]
po, pa, pr = U[("partner-test", "Owner")], U[("partner-test", "Analyst")], U[("partner-test", "Reviewer")]
me = {k: v.get("me").json() for k, v in U.items()}
check("Identity reports correct org/role", all(me[(o, r)]["org"] == o and me[(o, r)]["role"] == r for o, r in U))
check("Owner cannot provision", co.post("member", json=dict(org="championship", email="a@b.synthetic", role="Analyst")).status_code == 403)
check("Non-admin cannot read model policy", co.get("triallens/admin").status_code == 403)
check("Analyst cannot read audit", ca.get("audit").status_code == 403)
check("Admin cannot use evidence queue", admin.get("reports").status_code == 403)
cfg = ca.get("triallens/config").json()
check("Workspace config: cloud off, no model exposed", cfg["cloud"] is False and cfg["model"] is None)
check("Raw question to planner refused", ca.post("triallens/plan", json={"question": "How common was headache?"}).status_code == 400)
check("Concept plan falls back locally (no provider call)", ca.post("triallens/plan", json={"concepts": [3, 15], "revision": cfg["revision"]}).status_code == 409)

# 67F evidence
draft = "ARGOV TrialLens · Exploratory evidence · Synthetic only\nTEST_ synthetic draft " + secrets.token_hex(4)
check("Extra fields in submission refused", ca.post("reports", json={"text": draft, "workbook": "x"}).status_code == 400)
rid = ca.post("reports", json={"text": draft}).json()["id"]
stored = db.reports.find_one({"_id": rid})
check("Evidence encrypted at rest", stored and draft.encode() not in stored["body"] and stored["sha"] == sha(draft))
path = "reports/" + rid
check("Analyst cannot decide", ca.post(path, json=dict(state="Approved", sha=sha(draft))).status_code == 403)
check("Premature export refused", ca.get(path + "?download=true").status_code == 403)
for name, u in [("Owner", po), ("Reviewer", pr), ("Analyst", pa)]:
    check(f"Other org {name}: list excludes", all(x["_id"] != rid for x in u.get("reports").json()))
    check(f"Other org {name}: view refused", u.get(path).status_code == 403)
    check(f"Other org {name}: export refused", u.get(path + "?download=true").status_code == 403)
check("Other org reviewer cannot decide", pr.post(path, json=dict(state="Approved", sha=sha(draft))).status_code == 409)
check("Altered digest refused", cr.post(path, json=dict(state="Approved", sha=sha(draft + "x"))).status_code == 409)
check("Analyst sees only own reports", all(x["author"] == "analyst@championship.synthetic" for x in ca.get("reports").json()))
own = co.post("reports", json={"text": draft + " owner"}).json()["id"]
check("Self-approval refused", co.post("reports/" + own, json=dict(state="Approved", sha=sha(draft + " owner"))).status_code == 409)
check("Independent reviewer approves", cr.post(path, json=dict(state="Approved", sha=sha(draft))).status_code == 200)
check("Duplicate decision refused", cr.post(path, json=dict(state="Approved", sha=sha(draft))).status_code == 409)
check("Conflicting second decision refused", co.post(path, json=dict(state="Rejected", sha=sha(draft))).status_code == 409)
d = ca.get(path + "?download=true")
check("Approved report downloads; SHA-256 matches", d.status_code == 200 and sha(d.json()["text"]) == d.json()["sha"] == sha(draft) and d.json()["text"] == draft)
check("Other org export after approval refused", po.get(path + "?download=true").status_code == 403)
rej = ca.post("reports", json={"text": draft + " reject"}).json()["id"]
check("Reviewer rejects", cr.post("reports/" + rej, json=dict(state="Rejected", sha=sha(draft + " reject"))).status_code == 200)
check("Rejected report export refused", ca.get("reports/" + rej + "?download=true").status_code == 403)
exp = ca.post("reports", json={"text": draft + " expire"}).json()["id"]
db.reports.update_one({"_id": exp}, {"$set": {"until": time.time() - 1}})
check("Expired report refused", cr.get("reports/" + exp).status_code == 403 and cr.post("reports/" + exp, json=dict(state="Approved", sha=sha(draft + " expire"))).status_code == 409)
alt = ca.post("reports", json={"text": draft + " alter"}).json()["id"]
db.reports.update_one({"_id": alt}, {"$set": {"body": Fernet(E["TL67_EVIDENCE_KEY"]).encrypt(b"tampered text")}})
check("Altered stored evidence (re-encrypted): view refused 409", cr.get("reports/" + alt).status_code == 409)
check("Altered stored evidence: approval refused 409", cr.post("reports/" + alt, json=dict(state="Approved", sha=sha(draft + " alter"))).status_code == 409)
tam = ca.post("reports", json={"text": draft + " corrupt"}).json()["id"]
db.reports.update_one({"_id": tam}, {"$set": {"body": b"corrupted-ciphertext"}})
st = cr.get("reports/" + tam).status_code
check("D1 corrupted ciphertext: view refused 409 (no 500)", st == 409, f"status {st}")
st = cr.post("reports/" + tam, json=dict(state="Approved", sha=sha(draft + " corrupt"))).status_code
check("D1 corrupted ciphertext: approval refused 409", st == 409, f"status {st}")
st2 = db.reports.find_one({"_id": tam})["state"]
check("D1 corrupted report stays Pending", st2 == "Pending")
good = ca.post("reports", json={"text": draft + " postcorrupt"}).json()["id"]
cr.post("reports/" + good, json=dict(state="Approved", sha=sha(draft + " postcorrupt")))
db.reports.update_one({"_id": good}, {"$set": {"body": b"damaged"}})
st = ca.get("reports/" + good + "?download=true").status_code
check("D1 corrupted approved report: export refused 409", st == 409, f"status {st}")
ix = {c: [list(i["key"].items()) for i in db[c].list_indexes()] for c in ["reports", "audit", "sessions"]}
check("Indexes present", [("org", 1), ("created", -1)] in ix["reports"] and [("org", 1), ("author", 1), ("created", -1)] in ix["reports"] and [("org", 1), ("at", -1)] in ix["audit"] and [("email", 1)] in ix["sessions"], ix)

aud = co.get("audit").json()
check("Owner audit history scoped to org", aud and all(x["org"] == "championship" for x in aud), f"{len(aud)} entries")
check("Audit has submit/approve/reject/export events", {"submitted", "Approved", "Rejected", "export"} <= {x["event"] for x in aud})
check("Audit excludes draft text and secrets", not any("synthetic draft" in json.dumps(x) or E["TL67_ADMIN_PASSWORD"] in json.dumps(x) for x in aud))
check("Partner-test audit isolated", all(x["org"] == "partner-test" for x in po.get("audit").json()))

# 67B session lifecycle
tmp = client()
tmp.post("login", json=dict(email="reviewer@partner-test.synthetic", password=acc["reviewer@partner-test.synthetic"]["password"]))
tok = tmp.cookies.get("__Host-tl")
db.sessions.update_one({"_id": sha(tok)}, {"$set": {"until": time.time() - 1}})
check("Expired session refused", tmp.get("me").status_code == 401)
tmp2 = client()
tmp2.post("login", json=dict(email="reviewer@partner-test.synthetic", password=acc["reviewer@partner-test.synthetic"]["password"]))
tok2 = tmp2.cookies.get("__Host-tl")
lo = tmp2.post("logout", json={})
check("Logout clears cookie", lo.status_code == 200 and "max-age=0" in lo.headers.get("set-cookie", "").lower())
replay = client()
replay.cookies.set("__Host-tl", tok2, domain=URL.split("//")[1])
check("Token reuse after logout refused", replay.get("me").status_code == 401)
check("Wrong password refused", client().post("login", json=dict(email="owner@championship.synthetic", password="not-the-password-x")).status_code == 403)
rv = f"revoke-{secrets.token_hex(3)}@partner-test.synthetic"
code = admin.post("member", json=dict(org="partner-test", email=rv, role="Analyst")).json()["code"]
rvc = client()
p = secrets.token_urlsafe(18)
check("Invitation code single-use", rvc.post("login", json=dict(email=rv, password=p, code=code)).status_code == 200 and client().post("login", json=dict(email=rv, password=p + "x", code=code)).status_code == 403)
check("Wrong-org revocation refused", admin.post("member", json=dict(org="championship", email=rv, role="Revoke")).status_code == 403)
check("Revocation applied", admin.post("member", json=dict(org="partner-test", email=rv, role="Revoke")).json()["code"] == "Revoked")
check("Revoked session refused", rvc.get("me").status_code == 401)
check("Revoked login refused", client().post("login", json=dict(email=rv, password=p)).status_code == 403)
ex = f"expired-{secrets.token_hex(3)}@partner-test.synthetic"
code = admin.post("member", json=dict(org="partner-test", email=ex, role="Reviewer")).json()["code"]
db.members.update_one({"_id": ex}, {"$set": {"until": time.time() - 1}})
check("Expired invitation refused", client().post("login", json=dict(email=ex, password=p, code=code)).status_code == 403)
junk = f"ratelimit-{secrets.token_hex(3)}@none.synthetic"
codes = [client().post("login", json=dict(email=junk, password="x" * 12)).status_code for _ in range(11)]
check("Login rate limit (11th attempt 429)", codes[-1] == 429, codes[-2:])

# Cleanup synthetic test residue (keep the 6 provisioned accounts)
db.reports.delete_many({"_id": {"$in": [own, rej, exp, alt, tam, good]}})
db.members.delete_many({"_id": {"$in": [rv, ex]}})
db.sessions.delete_many({"email": {"$in": [rv, ex]}})
ai = admin.get("triallens/admin").json()
check("Zero model attempts recorded today", ai["attempts"] == 0 and not db.platform_settings.find_one({"key": "tl66_day"}))
admin.post("logout", json={})
print(f"\nSUMMARY {sum(ok for _, ok in results)}/{len(results)} passed")
sys.exit(0 if all(ok for _, ok in results) else 1)

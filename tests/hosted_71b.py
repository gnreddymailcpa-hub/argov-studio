import hashlib, json, re, secrets, sys, time
import httpx
from dotenv import dotenv_values
from pymongo import MongoClient

E = dotenv_values("/app/backend/.env")
for line in open("/dev/shm/emergent/app.env").read().splitlines():
    m = re.match(r"(?:export )?(TL67_[A-Z_]+)=(.*)", line)
    if m:
        E[m[1]] = m[2].strip().strip("'\"")
URL = E["TL67_PUBLIC_ORIGIN"]
db = MongoClient(E["MONGO_URL"])[E["DB_NAME"]]
res = []
made = []

def check(name, ok, detail=""):
    res.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""), flush=True)

def client():
    return httpx.Client(base_url=URL + "/api/", headers={"origin": URL}, timeout=30)

def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()

r = client().get("health")
check("Health 68", r.json() == {"version": "68"})
check("Access mode shared: eat false, password-only admin, temporary login", client().get("access-mode").json() == {"eat": False, "passwordOnlyAdmin": True, "temporaryLogin": True})
check("Security headers present", all(k in r.headers for k in ["strict-transport-security", "x-content-type-options", "referrer-policy"]))
check("Cross-origin POST refused", httpx.post(URL + "/api/login", json={}, headers={"origin": "https://evil.example"}).status_code == 403)

adm_email = E["TL67_ADMIN_EMAIL"]
check("Admin is traillens.admin@argov.ai", adm_email == "traillens.admin@argov.ai")
check("Admin wrong password refused", client().post("login", json=dict(email=adm_email, password="wrong-password-1234")).status_code == 403)
check("Retired admin admin@triallens.synthetic refused", client().post("login", json=dict(email="admin@triallens.synthetic", password=E["TL67_ADMIN_PASSWORD"])).status_code == 403)
admin = client()
r = admin.post("login", json=dict(email=adm_email, password=E["TL67_ADMIN_PASSWORD"]))
check("Admin email + password login (no MFA code)", r.status_code == 200 and r.json()["path"] == "/admin")
sc = next((h.lower() for h in r.headers.get_list("set-cookie") if h.startswith("__Host-tl=")), "")
check("Admin cookie __Host- Secure HttpOnly SameSite=Strict", sc and all(x in sc for x in ["secure", "httponly", "samesite=strict", "path=/"]))
check("Admin can read model policy; kill switch inactive", admin.get("triallens/admin").json()["active"] is False)

tag = secrets.token_hex(3)
def create(org, role, user):
    email = f"tmp.{user}.{tag}@{org}.synthetic"
    r = admin.post("member", json=dict(org=org, email=email, role=role, username=f"tmp.{user}.{tag}"))
    made.append((org, email))
    return email, f"tmp.{user}.{tag}", r.json().get("code")

U = {}
for org, role, user in [("cpvia-eat", "Owner", "owner"), ("cpvia-eat", "Analyst", "analyst"), ("cpvia-eat", "Reviewer", "reviewer"), ("partner-test", "Reviewer", "control")]:
    email, uname, temp = create(org, role, user)
    c = client()
    r = c.post("login", json=dict(email=uname, password=temp))
    step1 = r.status_code == 200 and r.json() == {"changeRequired": True} and c.get("me").status_code == 401
    pwd = secrets.token_urlsafe(18)
    short = c.post("login", json=dict(email=uname, password="short", code=temp)).status_code == 400
    same = c.post("login", json=dict(email=uname, password=temp, code=temp)).status_code == 403
    r = c.post("login", json=dict(email=uname, password=pwd, code=temp))
    step2 = r.status_code == 200 and c.get("me").json()["org"] == org
    again = client()
    step3 = again.post("login", json=dict(email=uname, password=pwd)).status_code == 200
    step4 = client().post("login", json=dict(email=email, password=pwd)).status_code == 200
    reuse = client().post("login", json=dict(email=uname, password=temp)).status_code == 403
    check(f"{role}@{org}: username + temporary password -> change required, no session", step1)
    check(f"{role}@{org}: short or reused temp password refused", short and same)
    check(f"{role}@{org}: personal password set, workspace access", step2)
    check(f"{role}@{org}: later sign-in by username and by email", step3 and step4)
    check(f"{role}@{org}: temporary password no longer valid", reuse)
    U[user] = dict(c=again, email=email, uname=uname, pwd=pwd, org=org)

co, ca, cr, ctl = (U[k]["c"] for k in ["owner", "analyst", "reviewer", "control"])
check("Wrong password refused", client().post("login", json=dict(email=U["analyst"]["uname"], password="not-the-right-pass")).status_code == 403)
check("Unknown username refused", client().post("login", json=dict(email="nobody.here", password="not-the-right-pass")).status_code == 403)
check("Duplicate username refused", admin.post("member", json=dict(org="cpvia-eat", email=f"dup.{tag}@cpvia-eat.synthetic", role="Analyst", username=U["analyst"]["uname"])).status_code == 409)
check("Owner cannot create users", co.post("member", json=dict(org="cpvia-eat", email="x@y.synthetic", role="Analyst")).status_code == 403)
check("Analyst cannot read audit", ca.get("audit").status_code == 403)
check("Non-admin cannot read model policy", co.get("triallens/admin").status_code == 403)
check("Admin cannot use evidence queue", admin.get("reports").status_code == 403)

a = U["analyst"]
r = admin.post("member", json=dict(org="cpvia-eat", email=a["email"], role="Reset"))
temp = r.json()["code"]
check("Reset ends sessions and old password", ca.get("me").status_code == 401 and client().post("login", json=dict(email=a["uname"], password=a["pwd"])).status_code == 403)
c = client()
newp = secrets.token_urlsafe(18)
ok = c.post("login", json=dict(email=a["uname"], password=temp)).json() == {"changeRequired": True} and c.post("login", json=dict(email=a["uname"], password=newp, code=temp)).status_code == 200
check("Reset: temporary password then new personal password", ok)
ca, a["pwd"] = c, newp
check("End sessions", admin.post("member", json=dict(org="cpvia-eat", email=a["email"], role="End sessions")).status_code == 200 and ca.get("me").status_code == 401)
db.limits.delete_many({"_id": {"$regex": "^" + sha(a["email"])}})
ca = client(); ca.post("login", json=dict(email=a["uname"], password=a["pwd"]))
check("Wrong-org lifecycle action refused", admin.post("member", json=dict(org="championship", email=a["email"], role="Revoke")).status_code == 403)
check("Revoke", admin.post("member", json=dict(org="cpvia-eat", email=a["email"], role="Revoke")).status_code == 200 and ca.get("me").status_code == 401 and client().post("login", json=dict(email=a["uname"], password=a["pwd"])).status_code == 403)
temp = admin.post("member", json=dict(org="cpvia-eat", email=a["email"], role="Reactivate")).json()["code"]
c = client()
ok = c.post("login", json=dict(email=a["uname"], password=temp)).json() == {"changeRequired": True} and c.post("login", json=dict(email=a["uname"], password=a["pwd"], code=temp)).status_code == 200
check("Reactivate: fresh temporary password and personal password", ok)
ca = c
e, un, tp = create("cpvia-eat", "Analyst", "expired")
db.members.update_one({"_id": e}, {"$set": {"until": time.time() - 1}})
check("Temporary password expired after 24 h refused", client().post("login", json=dict(email=un, password=tp)).status_code == 403)
junk = f"rl.{tag}"
codes = [client().post("login", json=dict(email=junk, password="x" * 12)).status_code for _ in range(11)]
check("Rate limit on 11th attempt", codes[-1] == 429)

draft = "ARGOV TrialLens · TEST_ synthetic draft " + tag
rid = ca.post("reports", json={"text": draft}).json()["id"]
own = co.post("reports", json={"text": draft + " own"}).json()["id"]
check("Self-approval refused", co.post("reports/" + own, json=dict(state="Approved", sha=sha(draft + " own"))).status_code == 409)
check("Control tenant cannot view, decide or export", ctl.get("reports/" + rid).status_code == 403 and ctl.post("reports/" + rid, json=dict(state="Approved", sha=sha(draft))).status_code == 409 and all(x["_id"] != rid for x in ctl.get("reports").json()))
check("Independent cpvia reviewer approves", cr.post("reports/" + rid, json=dict(state="Approved", sha=sha(draft))).status_code == 200)
d = ca.get("reports/" + rid + "?download=true")
check("Exact export, SHA-256 matches", d.status_code == 200 and d.json()["text"] == draft and d.json()["sha"] == sha(draft))
rej = ca.post("reports", json={"text": draft + " reject"}).json()["id"]
cr.post("reports/" + rej, json=dict(state="Rejected", sha=sha(draft + " reject")))
check("Rejected report export refused", ca.get("reports/" + rej + "?download=true").status_code == 403)
champ = [x["_id"] for x in db.reports.find({"org": "championship"}, {"_id": 1})]
check("cpvia-eat sees no other tenant reports", all(x["org"] == "cpvia-eat" for x in db.reports.find({"_id": {"$in": [x["_id"] for x in cr.get("reports").json()]}})))
aud = co.get("audit").json()
check("Owner audit scoped to cpvia-eat", aud and all(x["org"] == "cpvia-eat" for x in aud))
check("Admin audit shows login and membership events", {"login", "membership Revoke"} <= {x["event"] for x in admin.get("audit").json()})

db.reports.delete_many({"_id": {"$in": [rid, own, rej]}})
for org, email in made:
    admin.post("member", json=dict(org=org, email=email, role="Revoke"))
check("All temporary accounts revoked (audit kept)", db.members.count_documents({"_id": {"$in": [e for _, e in made]}, "active": True}) == 0)
check("Zero AI usage", not db.platform_settings.find_one({"key": "tl66_day"}))
admin.post("logout", json={})
print(f"SUMMARY {sum(res)}/{len(res)}")
sys.exit(0 if all(res) else 1)

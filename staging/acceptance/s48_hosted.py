"""Stage 48 hosted checks with private mode OFF: standard connection library, roles, preflight disabled. Synthetic org, no providers."""
import json, sys, time, os
from dotenv import dotenv_values
from pymongo import MongoClient
import httpx
sys.path.insert(0, "/app/backend/tests")
import e2e_live as E

R = []
def check(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name, str(detail)[:220])

env = dotenv_values("/app/backend/.env"); db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
check("Private settings absent from backend env", not any(k.startswith("ARGOV_PRIVATE") for k in env))
ids = {k: E.user(f"{k}+clerk_test@example.com")["id"] for k in ("alice", "bob", "carol", "sa-verify")}
t = {k: E.login(v)[1] for k, v in ids.items()}; c = E.call
A, Bo, V, OUT = t["alice"], t["bob"], t["carol"], t["sa-verify"]
o = c(A, "POST", "/api/organizations", {"action": "create", "name": "Stage 48 Standard %d" % int(time.time())})[1]
oid = o.get("id") or o.get("org_id"); q = "?org=" + oid
for who, role in (("bob", "Editor"), ("carol", "Viewer")):
    inv = c(A, "POST", "/api/organizations" + q, {"action": "invite", "email": f"{who}+clerk_test@example.com", "role": role})[1]
    c(t[who], "POST", "/api/organizations" + q, {"action": "join", "code": inv["code"]})
ue = db.usage_events.count_documents({}); au = db.audit_logs.count_documents({}) if "audit_logs" in db.list_collection_names() else None
st, lib = c(A, "GET", "/api/connections" + q)
check("Owner: standard library loads, privateOnly false, no configured profiles", st == 200 and lib.get("privateOnly") is False and lib.get("connections") == [], lib)
for name, tok in (("Editor", Bo), ("Viewer", V), ("Outsider", OUT)):
    st, x = c(tok, "GET", "/api/connections" + q)
    check(f"{name} cannot open connection library", st == 403, (st, x.get("error")))
st, x = c(A, "POST", "/api/connections" + q, {"id": "lib_stock", "action": "check"})
check("Unknown connection refused", st == 404, (st, x.get("error")))
st, x = c(A, "POST", "/api/connections" + q, {"id": "lib_stock", "action": "check", "region": "x", "generation": 9})
check("Standard mode keeps previous validation (no private-field error)", st == 404 and "Private" not in str(x.get("error")), (st, x.get("error")))
base = E.BASE if hasattr(E, "BASE") else env.get("APP_URL")
ws = c(Bo, "GET", "/api/workspace" + q)[1]
sv = c(Bo, "PUT", "/api/workspace" + q, {"version": ws["version"], "data": {"agents": [{"nameInput": "Connector check", "goal": "Read", "steps": ["Look up"]}]}})[1]
aid = sv["ids"][0]
for name, tok, want in (("Owner", A, 200), ("Editor", Bo, 200)):
    st, x = c(tok, "GET", f"/api/connectors{q}&agentId={aid}")
    check(f"{name}: agent tool catalog loads (standard mode, none configured)", st == want and x.get("tools") == [], (st, x))
st, x = c(OUT, "GET", f"/api/connectors{q}&agentId={aid}")
check("Outsider cannot read agent tool catalog", st in (403, 404), st)
st, x = c(A, "POST", f"/api/connectors{q}&agentId={aid}", {"id": "x", "args": {"path": "/etc"}, "confirmed": True, "reviewed": {}})
check("Unconfigured connector preview refused", st == 403 and "Private" not in str(x.get("error")), (st, x.get("error")))
check("Zero AI usage", db.usage_events.count_documents({}) == ue)
json.dump({"candidate": "0e6b843", "org": oid, "agent": aid, "results": R}, open("/app/staging/evidence/s48_hosted.json", "w"), indent=1)
print("ORG", oid, "TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))

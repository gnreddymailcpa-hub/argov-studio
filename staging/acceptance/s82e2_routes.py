"""Stage 82-E2 hosted route security + isolation checks with only recovery enabled. Synthetic accounts; no model calls."""
import asyncio, hashlib, json, os, sys, time
import httpx
sys.path.insert(0, "/app/backend"); sys.path.insert(0, "/app/backend/tests")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import e2e_live as E

API = dotenv_values("/app/frontend/.env")["REACT_APP_BACKEND_URL"]
R = []
def rec(name, ok, detail=""):
    R.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail}); print(("PASS " if ok else "FAIL ") + name, detail)

async def champ_state():
    from triallens82.atlas_scope import verified_connection
    c, d = await verified_connection(os.environ)
    try:
        names = await d.list_collection_names()
        docs = {n: await d[n].count_documents({}) for n in names}
        r = await d.platform_settings.find_one({"key": "stage82d:recovery"}, {"_id": 0})
        idx = await d.stage82_requests.index_information() if "stage82_requests" in names else {}
        return {"collections": len(names), "documents": sum(docs.values()), "non_empty": {k: v for k, v in docs.items() if v},
                "recovery": {k: (str(v) if k in ("started", "finished") else v) for k, v in ((r or {}).get("value") or {}).items()},
                "nonce_ttl_index": "stage82_nonce_expiry" in idx}
    finally:
        c.close()

def main():
    st = asyncio.run(champ_state())
    rec("Durable recovery record ready, version stage82d4", st["recovery"].get("status") == "ready" and st["recovery"].get("version") == "stage82d4", json.dumps(st))
    gen1 = st["recovery"].get("generation")
    with httpx.Client(timeout=30) as h:
        u = h.get(API + "/api/championship82/readiness"); rec("Readiness: signed out refused", u.status_code in (401, 403), str(u.status_code))
        u = h.post(API + "/api/internal/triallens82/status", json={}); rec("Service status: signed out refused", u.status_code in (401, 403, 503), str(u.status_code))
        for who in ("alice", "bob", "carol"):
            tok = E.login(E.user(who + "+clerk_test@example.com")["id"])[1]
            H = {"Authorization": "Bearer " + tok}
            r = h.get(API + "/api/championship82/readiness", headers=H)
            rec(f"Readiness: unpinned {who} refused", r.status_code == 403 and "ready" not in r.text, f"{r.status_code} {r.text[:80]}")
            r = h.get(API + "/api/championship82/state", headers=H)
            rec(f"Management state disabled for {who}", r.status_code == 503 and "disabled" in r.text.lower(), f"{r.status_code} {r.text[:80]}")
            r = h.post(API + "/api/championship82/command", headers={**H, "Origin": API, "Content-Type": "application/json"},
                       json={"action": "join", "reason": "e2 security test"})
            rec(f"Management command disabled for {who}", r.status_code == 503, f"{r.status_code} {r.text[:80]}")
            r = h.post(API + "/api/championship82/command", headers={**H, "Origin": "https://evil.example", "Content-Type": "text/plain"}, content="{}")
            rec(f"Cross-origin command refused for {who}", r.status_code in (403, 422, 503), f"{r.status_code}")
            r = h.get(API + "/api/championship82/console", headers=H)
            rec(f"Console disabled or locked for {who}", r.status_code in (403, 503) or ("frame-ancestors 'none'" in r.headers.get("content-security-policy", "")), f"{r.status_code}")
            r = h.post(API + "/api/internal/triallens82/status", headers=H, json={})
            rec(f"Signed service status refused for {who} (no signature, live off)", r.status_code in (401, 403, 404, 503), f"{r.status_code} {r.text[:60]}")
            r = h.post(API + "/api/internal/triallens82/run", headers=H, json={})
            rec(f"Signed service run refused for {who} (no signature, live off)", r.status_code in (401, 403, 404, 503), f"{r.status_code} {r.text[:60]}")
        r = h.get(API + "/api/readyz"); rec("Shared readiness unaffected", r.status_code == 200, str(r.status_code))
    return gen1

if __name__ == "__main__":
    g = main()
    json.dump({"results": R, "generation_before_restart": g}, open("/root/s82/e2_routes.json", "w"), indent=1)
    print("TOTAL", sum(x["result"] == "PASS" for x in R), "/", len(R))

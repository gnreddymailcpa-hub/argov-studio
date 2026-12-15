"""Shared contract scenario: the same calls run against the original Node build and the FastAPI port."""
AGENT = {"nameInput": "Contract agent", "goal": "Answer return-policy questions.", "steps": ["Read", "Answer"],
         "notes": "Unused items can be returned within 30 days.", "sample": "", "tone": "Warm and concise", "review": True}


def shape(v):
    if isinstance(v, dict):
        return {k: (x if k == "error" else shape(x)) for k, x in sorted(v.items())}
    if isinstance(v, list):
        return [shape(v[0])] if v else []
    return type(v).__name__


def run(call):
    """call(method, path, user, body) -> (status, json). Returns recorded steps."""
    out = []
    rec = lambda name, r: out.append({"step": name, "status": r[0], "shape": shape(r[1])}) or r[1]
    rec("workspace_get_empty", call("GET", "/api/workspace", "A", None))
    v = rec("workspace_put_create", call("PUT", "/api/workspace", "A", {"version": "", "data": {"agents": [AGENT]}}))
    rec("workspace_put_stale", call("PUT", "/api/workspace", "A", {"version": "", "data": {"agents": [AGENT]}}))
    rec("workspace_put_invalid", call("PUT", "/api/workspace", "A", {"version": v.get("version", ""), "data": {"agents": "x"}}))
    rec("workspace_get_saved", call("GET", "/api/workspace", "A", None))
    org = rec("org_create", call("POST", "/api/organizations", "A", {"action": "create", "name": "Org A"}))
    rec("org_create_invalid", call("POST", "/api/organizations", "A", {"action": "create", "name": ""}))
    rec("org_list", call("GET", "/api/organizations", "A", None))
    oid = org.get("id", "00000000-0000-0000-0000-000000000000")
    ow = rec("org_workspace_get", call("GET", f"/api/workspace?org={oid}", "A", None))
    rec("org_workspace_put", call("PUT", f"/api/workspace?org={oid}", "A", {"version": ow.get("version", ""), "data": {"agents": [AGENT]}}))
    rec("org_info", call("GET", f"/api/organizations?org={oid}", "A", None))
    rec("other_user_org_workspace", call("GET", f"/api/workspace?org={oid}", "B", None))
    rec("other_user_org_put", call("PUT", f"/api/workspace?org={oid}", "B", {"version": "", "data": {"agents": []}}))
    rec("bad_org_id", call("GET", "/api/workspace?org=not-a-uuid", "A", None))
    rec("status", call("GET", "/api/status", "A", None))
    rec("costs", call("GET", "/api/costs", "A", None))
    rec("unknown_route", call("GET", "/api/nope", "A", None))
    return out

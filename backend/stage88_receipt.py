"""Release only evidence from two metered, signed and audited Studio plans."""
import hashlib, json
GROUPS={"subject","safety","tumour","endpoint"}
TESTS={"coordinate_pattern","pfs_endpoint_dates"}
OPTIONAL={"coordinate_subject_independence"}
CASES={"01_population","02_assignment","03_disposition","04_safety","05_event_derivation",
       "06_dlt","07_baseline","08_tumour_change","09_os","10_pfs","11_cross_dataset"}

def check(ok):
    if not ok:raise ValueError("INVALID_INVESTIGATOR_RECEIPT")

def plan(m, required, optional):
    check(isinstance(m,dict) and m.get("configured_model")=="gpt-5.4-mini" and
          m.get("model") in ("gpt-5.4-mini","gpt-5.4-mini-2026-03-17") and
          isinstance(m.get("response_id"),str) and m["response_id"] and
          isinstance(m.get("usage_event_id"),str) and m["usage_event_id"] and
          type(m.get("total_tokens")) is int and m["total_tokens"]>0)
    p=m.get("plan");r=m.get("required_tasks");o=m.get("optional_tasks")
    check(isinstance(p,list) and isinstance(r,list) and isinstance(o,list) and
          all(type(x) is str for x in p+r+o) and len(p)==len(set(p)) and
          set(r)==required and set(o)<=optional and required<=set(p)<=required|set(o))
    return p

def verify(result):
    check(result.get("scenario")=="agentic_investigation" and result.get("state")=="DRAFT_READY")
    first=result.get("model")
    follow=result.get("followups")
    check(isinstance(follow,list) and len(follow)==1 and isinstance(follow[0],dict) and follow[0].get("tool")=="live_hypothesis_plan")
    second=follow[0].get("result")
    ordered=plan(first,GROUPS,set())
    tests=plan(second,TESTS,OPTIONAL)
    check(first["response_id"]!=second["response_id"] and first["usage_event_id"]!=second["usage_event_id"])
    trace=result.get("trace")
    check(isinstance(trace,list) and all(isinstance(t,dict) for t in trace))
    done=[t for t in trace if t.get("status")=="COMPLETED"]
    expected=["ingest","prepare","initial_plan",*["probe:"+x for x in ordered],
              "hypothesis_plan","hypothesis_tests","evidence_report"]
    check([x.get("step_id") for x in done]==expected and len({t.get("execution_id") for t in done})==len(expected))
    for t in done:
        step=t["step_id"]
        capability="triallens.plan" if step in ("initial_plan","hypothesis_plan") else "triallens.ingest" if step=="ingest" else "triallens.investigate"
        check(t.get("tool_id")==capability and t.get("decision") in ("ALLOW","MONITOR") and
              t.get("attempt_id") and t.get("policy_version") and t.get("request_hash") and t.get("result_hash"))
    by_step={t["step_id"]:t for t in done}
    for k,m in (("initial_plan",first),("hypothesis_plan",second)):
        t=by_step[k]
        check(t.get("provider_receipt")==m["response_id"] and t.get("usage_event_id")==m["usage_event_id"] and t.get("provider_model")==m["model"])
    check(set(result.get("results",{}))=={"agentic_investigation"})
    report=result["results"]["agentic_investigation"]
    check(report.get("workbook_sha256")==result.get("workbook_sha256") and
          report.get("clinical_status")=="REVIEW_REQUIRED" and report.get("knowledge_status")=="NOT_PUBLISHED")
    check(CASES<=set(report["investigations"]) and set(report["hypotheses"])==set(tests))
    graph=report["evidence_graph"]
    check(isinstance(graph["nodes"],list) and isinstance(graph["edges"],list))
    ids={n["id"] for n in graph["nodes"]}
    check(len(ids)==len(graph["nodes"]) and all(e["source"] in ids and e["target"] in ids for e in graph["edges"]))
    check(hashlib.sha256(json.dumps(graph,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()==report["evidence_sha256"])
    check(hashlib.sha256(json.dumps(report,sort_keys=True,default=str).encode()).hexdigest()==by_step["evidence_report"]["result_hash"])
    check(all(c.get("reuse_allowed") is False and c.get("review_status")=="PENDING_INDEPENDENT_REVIEW" for c in report["knowledge_candidates"]))
    return result

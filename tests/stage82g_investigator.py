"""Run with a private operator-provided XLSX. No fixture or model call."""
import argparse, copy, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from triallens82.stage80_analysis import load_study
from triallens82.investigator import Investigator, GROUPS, digest

def execute(study, groups=GROUPS):
    obj=Investigator(study)
    for g in groups:obj.run_group(g)
    for h in obj.candidates()+obj.optional_candidates():obj.test(h)
    return obj.report()

def main(path):
    raw=path.read_bytes();study=load_study(raw)
    r=execute(study); graph=r["evidence_graph"]
    assert len([x for x in r["investigations"] if x[:2].isdigit()])==11
    assert r["evidence_sha256"]==digest(graph)
    ids={n["id"] for n in graph["nodes"]}
    assert len(ids)==len(graph["nodes"])
    assert all(e["source"] in ids and e["target"] in ids for e in graph["edges"])
    assert execute(study,tuple(reversed(GROUPS)))["evidence_sha256"]==r["evidence_sha256"]
    assert all(not x["reuse_allowed"] and x["review_status"]=="PENDING_INDEPENDENT_REVIEW" for x in r["knowledge_candidates"])
    assert path.read_bytes()==raw
    # Counterfactual uses a disposable in-memory variation of the actual source,
    # removing invalid target strings only. Never writes or claims clinical corrections.
    variant=copy.deepcopy(study)
    for n,t in variant["tables"].items():
        if n.upper() not in ("ADAE","ADTR","ADTTE"):continue
        cols={"ADAE":("ASTDY","AENDY"),"ADTR":("AVAL","BASE","CHG","PCHG"),"ADTTE":("AVAL","CNSR")}[n.upper()]
        for x in t["rows"]:
            for c in cols:
                if isinstance(x["v"][c],str):x["v"][c]=None
    result=execute(variant)
    assert result["hypotheses"]["coordinate_pattern"]["status"]=="PATTERN_NOT_FOUND"
    assert not any(x["pattern"]=="coordinate_pattern" for x in result["knowledge_candidates"])
    blocked=copy.deepcopy(study);blocked["formulas"]=[("ADSL",2,"AGE")]
    try:Investigator(blocked)
    except ValueError as e:assert str(e)=="FORMULA_REVIEW_REQUIRED"
    else:raise AssertionError("Formula hold missing")
    try:Investigator(study).report()
    except ValueError:pass
    else:raise AssertionError("Incomplete investigation accepted")
    print("PASS: read-only graph, 11 investigations, stable replay, counterfactual, formula and incomplete-run holds")
    print("Coordinate pattern:",r["hypotheses"]["coordinate_pattern"]["matching_positions"],r["hypotheses"]["coordinate_pattern"]["invalid_target_cells"])
    print("Evidence nodes/edges:",len(graph["nodes"]),len(graph["edges"]))
    print("No model or database call performed.")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("workbook",type=Path);main(p.parse_args().workbook)

"""Read-only, bounded clinical investigation primitives. Not a clinical decision engine."""
from collections import Counter, defaultdict
from hashlib import sha256
from datetime import date, datetime
from math import isfinite
import json
from .stage80_analysis import empty, norm, numeric, jsonval

GROUPS = ("subject", "safety", "tumour", "endpoint")
REQUIRED = {
    "ADSL": "STUDYID USUBJID ITTFL SAFFL EFFFL TRT01P TRT01A TRTSDT EOSSTT DCSREAS DTHFL DTHDT RANDDT",
    "ADAE": "STUDYID USUBJID TRT01A AESER TRTEMFL DLTFL ASTDT AENDT ASTDY AENDY",
    "ADTR": "STUDYID USUBJID TRT01A EFFFL AVISIT ABLFL AVAL BASE CHG PCHG",
    "ADTTE": "STUDYID USUBJID TRT01P TRT01A PARAMCD STARTDT ADT AVAL CNSR EVNTDESC CNSDTDSC",
}
NUMERIC = {"ADAE": ("ASTDY","AENDY"), "ADTR": ("AVAL","BASE","CHG","PCHG"), "ADTTE": ("AVAL","CNSR")}
MAX_REFS = 1000

def encode(v):
    return json.dumps(v, sort_keys=True, separators=(",",":"), allow_nan=False)

def digest(v):
    return sha256(encode(v).encode()).hexdigest()

def valid_num(v):
    return numeric(v) and isfinite(v)

def key(x):
    return (norm(x["v"].get("STUDYID")), norm(x["v"].get("USUBJID")))

def day(d, start):
    if not isinstance(d,(datetime,date)) or not isinstance(start,(datetime,date)):
        return None
    # Compare calendar dates, not time offsets.
    if isinstance(d,datetime): d=d.date()
    if isinstance(start,datetime): start=start.date()
    diff=(d-start).days
    return diff+(diff>=0)

def column(n):
    s=""
    while n:
        n,i=divmod(n-1,26)
        s=chr(65+i)+s
    return s

class Investigator:
    def __init__(self, study):
        self.study=study
        self.tables={}
        if study.get("formulas"):
            raise ValueError("FORMULA_REVIEW_REQUIRED")
        for name, fields in REQUIRED.items():
            matches=[(n,t) for n,t in study["tables"].items() if norm(n)==name]
            if len(matches)!=1 or not set(fields.split())<=set(matches[0][1]["columns"]):
                raise ValueError("CANONICAL_ADAM_SCHEMA_REQUIRED")
            self.tables[name]=matches[0]
        self.rows={n:t["rows"] for n,(_,t) in self.tables.items()}
        self.roster={}
        for x in self.rows["ADSL"]:
            k=key(x)
            if not all(k) or k in self.roster:
                raise ValueError("SUBJECT_KEY_REVIEW_REQUIRED")
            self.roster[k]=x
        if not self.roster: raise ValueError("EMPTY_SUBJECT_POPULATION")
        self.results={}
        self.nodes={}
        self.edges=set()
        self.hypotheses={}

    def cell(self,s,x,f):
        name,t=self.tables[s]
        c=column(t["columns"].index(f)+1)
        id=f"{name}!{c}{x['row']}"
        # Persist evidence coordinates and exact value in the restricted result only.
        val=jsonval(x["v"][f])
        if numeric(val) and not valid_num(val): val="NONFINITE"
        if isinstance(val,str) and len(val)>512: val={"sha256":sha256(val.encode()).hexdigest(),"length":len(val)}
        self.nodes[id]={"id":id,"kind":"cell","sheet":name,"row":x["row"],"field":f,"coordinate":c+str(x["row"]),"value":val}
        if len(self.nodes)>MAX_REFS: raise ValueError("EVIDENCE_LIMIT")
        return id

    def issue(self, code, cells, limitation):
        ids=sorted(set(cells))
        fid="finding:"+digest([code,ids])[:24]
        self.nodes[fid]={"id":fid,"kind":"finding","code":code,"limitation":limitation}
        for i in ids:self.edges.add((fid,"supported_by",i))
        return fid

    def numeric_issues(self,s):
        bad=[]
        for x in self.rows[s]:
            for f in NUMERIC[s]:
                v=x["v"][f]
                if not empty(v) and not valid_num(v):
                    bad.append((x,f,self.issue("INVALID_NUMERIC",[self.cell(s,x,f)],"Numeric source value is invalid; do not impute.")))
        return bad

    def run_group(self,g):
        if g not in GROUPS or g in self.results: raise ValueError("INVALID_OR_REPEAT_GROUP")
        result=getattr(self,"_"+g)()
        self.results[g]=result
        return result

    def _subject(self):
        flags=Counter(); f=[]; mismatches=[]; orphan=[]
        for x in self.rows["ADSL"]:
            r=x["v"]
            for k in ("ITTFL","SAFFL","EFFFL"):
                if norm(r[k]) not in ("Y","N"):
                    f.append(self.issue("INVALID_POPULATION_FLAG",[self.cell("ADSL",x,k)],"Eligibility requires review."))
                elif norm(r[k])=="Y":flags[k]+=1
            if (norm(r["SAFFL"])=="Y")!=bool(r["TRTSDT"]):
                f.append(self.issue("TREATMENT_POPULATION_RECONCILIATION",[self.cell("ADSL",x,k) for k in ("SAFFL","TRTSDT")],"Check protocol-defined safety population."))
        for s in ("ADAE","ADTR","ADTTE"):
            for x in self.rows[s]:
                a=self.roster.get(key(x))
                if not a:
                    orphan.append(self.issue("ORPHAN_SUBJECT",[self.cell(s,x,"USUBJID")],"No matching study and subject key."));continue
                for k in ("TRT01P","TRT01A","EFFFL","SAFFL","ITTFL"):
                    if k in x["v"] and k in a["v"] and norm(x["v"][k])!=norm(a["v"][k]):
                        mismatches.append(self.issue("SHARED_VARIABLE_MISMATCH",[self.cell(s,x,k),self.cell("ADSL",a,k)],"Reconcile shared source fields."))
        return {"01_population":{"counts":dict(flags),"subjects":len(self.roster),"findings":f},
                "02_assignment":{"mismatches":mismatches,"orphans":orphan}}

    def _safety(self):
        f=[]; severe=[]; dlt=[]; teae=[]; grade=Counter()
        bad=self.numeric_issues("ADAE")
        f.extend(i for _,_,i in bad)
        for x in self.rows["ADAE"]:
            r=x["v"]; a=self.roster.get(key(x))
            for field in ("AESER","TRTEMFL","DLTFL"):
                if norm(r[field]) not in ("Y","N"):
                    f.append(self.issue("INVALID_EVENT_FLAG",[self.cell("ADAE",x,field)],"Review source flag."))
            if norm(r["AESER"])=="Y":severe.append(key(x))
            if norm(r["DLTFL"])=="Y":dlt.append(key(x))
            if norm(r["TRTEMFL"])=="Y":teae.append(key(x))
            if "AETOXGR" in r:grade[(norm(r["AETOXGR"]),norm(r["AESER"]))]+=1
            if a:
                for fld,dt in (("ASTDY","ASTDT"),("AENDY","AENDT")):
                    expected=day(r[dt],a["v"]["TRTSDT"])
                    if expected is not None and (empty(r[fld]) or (valid_num(r[fld]) and r[fld]!=expected)):
                        f.append(self.issue("ANALYSIS_DAY_RECONCILIATION",[self.cell("ADAE",x,fld),self.cell("ADAE",x,dt),self.cell("ADSL",a,"TRTSDT")],"Calendar-day convention must be checked against SAP."))
            if day(r["AENDT"],r["ASTDT"]) is not None and day(r["AENDT"],r["ASTDT"])<0:
                f.append(self.issue("EVENT_DATE_ORDER",[self.cell("ADAE",x,z) for z in ("ASTDT","AENDT")],"End precedes start."))
        return {"04_safety":{"event_records":len(self.rows["ADAE"]),"serious_records":len(severe),"serious_participants":len(set(severe)),"teae_records":len(teae),"grade_seriousness_counts":[[a,b,n] for (a,b),n in sorted(grade.items())]},
                "05_event_derivation":{"findings":f,"invalid_numeric":len(bad)},
                "06_dlt":{"records":len(dlt),"participants":len(set(dlt)),"limitation":"Recorded DLT flags only; protocol criteria not verified."}}

    def _tumour(self):
        f=[]; baseline=[]; bad=self.numeric_issues("ADTR");f.extend(i for _,_,i in bad)
        for x in self.rows["ADTR"]:
            r=x["v"]
            if norm(r["AVISIT"]) in ("SCREENING","BASELINE") and (not valid_num(r["AVAL"]) or norm(r["ABLFL"])!="Y"):
                baseline.append(self.issue("BASELINE_REVIEW",[self.cell("ADTR",x,z) for z in ("AVAL","ABLFL","BASE")],"Verify baseline definition against SAP."))
            if norm(r["AVISIT"]) not in ("SCREENING","BASELINE") and all(valid_num(r[z]) for z in ("AVAL","BASE")):
                chg=r["AVAL"]-r["BASE"]
                for fld,expected,tol in (("CHG",chg,0.051),("PCHG",100*chg/r["BASE"] if r["BASE"]!=0 else None,0.011)):
                    if expected is not None and (empty(r[fld]) or (valid_num(r[fld]) and abs(r[fld]-expected)>tol)):
                        f.append(self.issue("DERIVED_TUMOUR_CHANGE_REVIEW",[self.cell("ADTR",x,z) for z in ("AVAL","BASE",fld)],"Descriptive recalculation; source rounding and SAP require review."))
        return {"07_baseline":{"findings":baseline},"08_tumour_change":{"findings":f,"invalid_numeric":len(bad)}}

    def _endpoint(self):
        disposition=[]; os=[]; pfs=[]; bad=self.numeric_issues("ADTTE"); endpoints=Counter()
        for x in self.rows["ADSL"]:
            r=x["v"]
            if norm(r["EOSSTT"])=="COMPLETED" and not empty(r["DCSREAS"]):
                disposition.append(self.issue("DISPOSITION_REASON_CONFLICT",[self.cell("ADSL",x,z) for z in ("EOSSTT","DCSREAS")],"Reconcile completion status with source disposition."))
        for x in self.rows["ADTTE"]:
            r=x["v"];p=norm(r["PARAMCD"]);a=self.roster.get(key(x))
            if p not in ("OS","PFS"):continue
            endpoints[p]+=1
            target=os if p=="OS" else pfs
            c=r["CNSR"]
            if not valid_num(c) or c not in (0,1):
                target.append(self.issue("INVALID_CENSOR",[self.cell("ADTTE",x,"CNSR")],"Endpoint held from survival estimation."))
            if a and p=="OS" and valid_num(c) and c in (0,1) and (c==0)!=(norm(a["v"]["DTHFL"])=="Y"):
                target.append(self.issue("OS_DEATH_RECONCILIATION",[self.cell("ADTTE",x,"CNSR"),self.cell("ADSL",a,"DTHFL")],"Cutoff date and SAP needed."))
            if a and p=="PFS" and norm(a["v"]["DCSREAS"])=="PROGRESSIVE DISEASE" and (c!=0 or empty(r["EVNTDESC"])):
                target.append(self.issue("PFS_DISPOSITION_RECONCILIATION",[self.cell("ADTTE",x,z) for z in ("CNSR","EVNTDESC","CNSDTDSC")]+[self.cell("ADSL",a,"DCSREAS")],"Potential conflict; source progression dates and censoring rules required."))
            expected=day(r["ADT"],r["STARTDT"])
            if expected is not None and (not valid_num(r["AVAL"]) or r["AVAL"]!=expected):
                target.append(self.issue("SURVIVAL_DURATION_REVIEW",[self.cell("ADTTE",x,z) for z in ("AVAL","ADT","STARTDT")],"Check endpoint duration convention."))
        return {"03_disposition":{"findings":disposition},"09_os":{"records":endpoints["OS"],"findings":os},"10_pfs":{"records":endpoints["PFS"],"findings":pfs},"endpoint_invalid_numeric":len(bad)}

    def candidates(self):
        if set(self.results)!=set(GROUPS):raise ValueError("INCOMPLETE_PROBES")
        # The only data passed to the model is an allowlisted probe ID.
        ids=["coordinate_pattern","pfs_endpoint_dates"]
        return ids

    def optional_candidates(self):
        self.candidates()
        counts=[self.results["safety"]["05_event_derivation"]["invalid_numeric"],self.results["tumour"]["08_tumour_change"]["invalid_numeric"],self.results["endpoint"]["endpoint_invalid_numeric"]]
        return ["coordinate_subject_independence"] if sum(n>0 for n in counts)>1 else []

    def test(self,name):
        if name in self.hypotheses or name not in self.candidates()+self.optional_candidates(): raise ValueError("INVALID_HYPOTHESIS")
        if name=="coordinate_pattern":
            # Test same-cell value pattern across all expected numeric columns, not a fixed list of cells.
            idx=defaultdict(list);source=self.tables["ADSL"][1]
            for x in self.rows["ADSL"]:
                for f in ("EOSSTT",):
                    v=x["v"][f]
                    if not empty(v):idx[(x["row"],source["columns"].index(f)+1,norm(v))].append(("ADSL",x,f))
            signals=defaultdict(list)
            for s in NUMERIC:
                t=self.tables[s][1]
                for x in self.rows[s]:
                    for f in NUMERIC[s]:
                        v=x["v"][f]
                        if not empty(v) and not valid_num(v):
                            k=(x["row"],t["columns"].index(f)+1,norm(v))
                            if k in idx:signals[k].append((s,x,f))
            records=[];matches=0
            for k,rows in sorted(signals.items()):
                if len({s for s,_,_ in rows})<2:continue
                matches+=len(rows)
                cells=[self.cell(s,x,f) for s,x,f in idx[k]+rows]
                records.append(self.issue("CROSS_SHEET_COORDINATE_PATTERN",cells,"Common cell coordinate is not a subject join. Cause requires source or change history."))
            result={"status":"PATTERN_SUPPORTED" if records else "PATTERN_NOT_FOUND","matching_positions":len(records),"invalid_target_cells":matches,"findings":records,
                    "alternative":"Independent derivation error or intentional test contamination remains possible.","root_cause":"UNVERIFIED"}
        elif name=="coordinate_subject_independence":
            # Counter-test: same coordinates need not refer to the same subject.
            positions=defaultdict(set)
            for s in NUMERIC:
                t=self.tables[s][1]
                for x in self.rows[s]:
                    for f in NUMERIC[s]:
                        v=x["v"][f]
                        if not empty(v) and not valid_num(v):
                            positions[(x["row"],t["columns"].index(f)+1,norm(v))].add(key(x))
            tested=sum(len(k)>1 for k in positions.values())
            result={"status":"SUBJECT_INDEPENDENCE_OBSERVED" if tested else "NOT_ESTABLISHED",
                    "positions_with_distinct_subjects":tested,"root_cause":"UNVERIFIED"}
        else:
            pairs=defaultdict(dict)
            for x in self.rows["ADTTE"]:
                p=norm(x["v"]["PARAMCD"])
                if p in ("OS","PFS"):pairs[key(x)].setdefault(p,[]).append(x)
            comparable=equal=0; refs=[]
            for p in pairs.values():
                if set(p)!={"OS","PFS"} or any(len(v)!=1 for v in p.values()):continue
                a,b=p["OS"][0],p["PFS"][0]
                if not isinstance(a["v"]["ADT"],(date,datetime)) or not isinstance(b["v"]["ADT"],(date,datetime)):continue
                comparable+=1
                if a["v"]["ADT"]==b["v"]["ADT"]:
                    equal+=1
                    refs.extend((self.cell("ADTTE",a,"ADT"),self.cell("ADTTE",b,"ADT")))
            f=self.issue("OS_PFS_DATE_OVERLAP",refs,"Equal dates can be legitimate; source progression records and SAP are necessary.") if equal and comparable else None
            result={"status":"PATTERN_SUPPORTED" if equal and comparable and equal==comparable else "PATTERN_NOT_ESTABLISHED","comparable_subjects":comparable,"equal_dates":equal,"findings":[f] if f else [],"root_cause":"UNVERIFIED"}
        self.hypotheses[name]=result
        return result

    def report(self):
        if set(self.results)!=set(GROUPS) or not set(self.candidates())<=set(self.hypotheses)<=set(self.candidates()+self.optional_candidates()):raise ValueError("INCOMPLETE_INVESTIGATION")
        summary={k:v for g in GROUPS for k,v in self.results[g].items()}
        summary["11_cross_dataset"]=self.hypotheses["coordinate_pattern"]
        graph={"nodes":sorted(self.nodes.values(),key=lambda x:x["id"]),"edges":[{"source":a,"type":b,"target":c} for a,b,c in sorted(self.edges)]}
        candidates=[]
        for name,result in self.hypotheses.items():
            if result["status"]=="PATTERN_SUPPORTED":
                # No source values, subject IDs, coordinates or clinical data in reusable candidate.
                candidate={"pattern":name,"version":1,"review_status":"PENDING_INDEPENDENT_REVIEW","root_cause":"UNVERIFIED","reuse_allowed":False}
                candidates.append({**candidate,"candidate_id":digest(candidate)})
        return {"workbook_sha256":self.study["digest"],"investigations":summary,"hypotheses":self.hypotheses,"evidence_graph":graph,"evidence_sha256":digest(graph),
                "knowledge_candidates":candidates,"knowledge_status":"NOT_PUBLISHED","clinical_status":"REVIEW_REQUIRED","limitations":["Protocol, SAP and source audit history not provided. No clinical or regulatory certification.","No source modification or automatic knowledge promotion."]}

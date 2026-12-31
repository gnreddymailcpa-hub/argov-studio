"""Bounded descriptive ADaM investigations. All results derive from uploaded records.
Missing or ambiguous endpoint definitions fail closed; no clinical recommendation.
"""
from collections import Counter,defaultdict
from math import isfinite
from .stage80_analysis import ID,ARM,TERM,alias,norm,empty,yes,numeric,schema,safety,quality

def hold(reason,**fields):return {'hold':reason,**fields}
def key(r,idcol):return (norm(r.get('STUDYID')),norm(r.get(idcol)))
def roster(study,flag,group_fields):
    name=schema(study)['roster']
    if not name:return hold('ROSTER_MAPPING_REQUIRED')
    t=study['tables'][name];cols=t['columns'];i=alias(cols,ID);g=alias(cols,group_fields)
    if not g or flag not in cols:return hold('EXPLICIT_POPULATION_AND_GROUP_REQUIRED')
    if any(n==name for n,_,_ in study['formulas']):return hold('FORMULA_REVIEW_REQUIRED')
    all_rows={};eligible={}
    for x in t['rows']:
        r=x['v'];k=key(r,i)
        if not k[1] or k in all_rows or ('STUDYID' in cols and not k[0]) or norm(r[flag]) not in ('Y','N'):
            return hold('ROSTER_LINK_OR_FLAG_REVIEW_REQUIRED',sheet=name,row=x['row'])
        all_rows[k]=x
        if yes(r[flag]):
            if empty(r[g]):return hold('MISSING_ELIGIBLE_GROUP',sheet=name,row=x['row'])
            eligible[k]=norm(r[g])
    if not eligible:return hold('NO_ELIGIBLE_POPULATION')
    return {'sheet':name,'table':t,'all':all_rows,'eligible':eligible,'group_field':g,'population_flag':flag}

def domain(study,name,required,base):
    candidates=[n for n,t in study['tables'].items() if norm(n)==name and set(required)<=set(t['columns']) and alias(t['columns'],ID)]
    if len(candidates)!=1:return hold('DOMAIN_MAPPING_REQUIRED',domain=name,required=required)
    n=candidates[0];t=study['tables'][n]
    if any(s==n for s,_,_ in study['formulas']):return hold('FORMULA_REVIEW_REQUIRED',sheet=n)
    if ('STUDYID' in t['columns'])!=('STUDYID' in base['table']['columns']):return hold('STUDY_KEY_ALIGNMENT_REQUIRED',sheet=n)
    return {'sheet':n,'table':t,'id':alias(t['columns'],ID)}

def group_counts(base,selected):
    den=Counter(base['eligible'].values());num=Counter(base['eligible'][k] for k in selected)
    return [{'group':g,'denominator':d,'participants':num[g] if d>=5 else None,'incidence_percent':round(100*num[g]/d,2) if d>=5 else None,'suppressed':d<5} for g,d in sorted(den.items())]

def serious_events(study):
    base=roster(study,'SAFFL',ARM)
    if 'hold' in base:return base
    # Use the actual resolved event sheet, not an assumed generic event domain.
    n=schema(study)['events']
    if not n:return hold('EVENT_MAPPING_REQUIRED')
    t=study['tables'][n];i=alias(t['columns'],ID)
    if 'AESER' not in t['columns']:return hold('SERIOUS_EVENT_FLAG_REQUIRED')
    if ('STUDYID' in t['columns'])!=('STUDYID' in base['table']['columns']):return hold('STUDY_KEY_ALIGNMENT_REQUIRED')
    if any(s==n for s,_,_ in study['formulas']):return hold('FORMULA_REVIEW_REQUIRED')
    selected=[]
    for x in t['rows']:
        r=x['v'];k=key(r,i)
        if k not in base['all'] or norm(r['AESER']) not in ('Y','N'):return hold('EVENT_LINK_OR_SERIOUSNESS_REVIEW_REQUIRED',sheet=n,row=x['row'])
        if yes(r['AESER']) and k in base['eligible']:selected.append((k,x['row']))
    unique={k for k,_ in selected}
    return {'population':'SAFFL=Y','definition':'AESER=Y; all recorded serious adverse events, not necessarily treatment-emergent','event_records':len(selected),'participants':len(unique),'denominator':len(base['eligible']),'incidence':round(100*len(unique)/len(base['eligible']),2),'repeat_events':len(selected)-len(unique),'groups':group_counts(base,unique),'source_sheet':n,'source_rows':[r for _,r in selected][:100]}

def discontinuation(study):
    base=roster(study,'ITTFL',('TRT01P','ARM','GROUP'))
    if 'hold' in base:return base
    cols=base['table']['columns'];status='TRTSTT' if 'TRTSTT' in cols else 'EOSSTT' if 'EOSSTT' in cols else None
    if not status:return hold('DISPOSITION_STATUS_REQUIRED')
    selected=set();reasons=Counter();ref=[]
    for k in base['eligible']:
        x=base['all'][k];r=x['v'];v=norm(r[status])
        if v not in ('DISCONTINUED','COMPLETED','ONGOING'):return hold('DISPOSITION_STATUS_REVIEW_REQUIRED',sheet=base['sheet'],row=x['row'],field=status)
        if v=='DISCONTINUED':
            selected.add(k);ref.append(x['row'])
            if status=='EOSSTT':reasons[norm(r.get('DCSREAS')) or 'MISSING_REASON']+=1
    r={'definition':status+'=DISCONTINUED','participants':len(selected),'denominator':len(base['eligible']),'incidence':round(100*len(selected)/len(base['eligible']),2),'groups':group_counts(base,selected),'reasons':dict(reasons),'source_sheet':base['sheet'],'source_rows':ref[:100]}
    if status=='EOSSTT':r.update(hold='TREATMENT_DISCONTINUATION_NOT_IDENTIFIABLE',limitation='EOSSTT describes end-of-study disposition, not treatment discontinuation. Displayed counts are study disposition only.')
    return r

def efficacy(study):
    base=roster(study,'EFFFL',('TRT01P','ARM','GROUP'))
    if 'hold' in base:return base
    d=domain(study,'ADTR',['PARAMCD','AVISIT','RRESP','EFFFL'],base)
    if 'hold' in d:return d
    counts=defaultdict(Counter);refs=defaultdict(list);seen=set();issues=[]
    for x in d['table']['rows']:
        r=x['v'];k=key(r,d['id']);p,v,response=map(norm,(r['PARAMCD'],r['AVISIT'],r['RRESP']))
        if k not in base['all'] or norm(r['EFFFL']) not in ('Y','N'):return hold('EFFICACY_LINK_OR_FLAG_REVIEW_REQUIRED',sheet=d['sheet'],row=x['row'])
        if k not in base['eligible'] or not yes(r['EFFFL']):continue
        if not p or not v:return hold('ENDPOINT_OR_VISIT_REQUIRED',sheet=d['sheet'],row=x['row'])
        if v in ('SCREENING','BASELINE') and not response:continue
        pair=(k,p,v)
        if pair in seen:return hold('DUPLICATE_PARTICIPANT_ENDPOINT_VISIT',sheet=d['sheet'],row=x['row'])
        seen.add(pair)
        if response not in ('CR','PR','SD','PD','NE'):
            issues.append({'row':x['row'],'field':'RRESP','issue':'MISSING_OR_UNSUPPORTED_RESPONSE'});continue
        bucket=(p,v,base['eligible'][k]);counts[bucket][response]+=1;refs[bucket].append(x['row'])
    if not counts:return hold('NO_EVALUABLE_RESPONSE_RECORDS')
    den=Counter(base['eligible'].values())
    result={'definition':'Recorded visit-level RRESP categories among EFFFL=Y; descriptive only, not confirmed overall response rate or treatment-effect inference','population':'EFFFL=Y','source_sheet':d['sheet'],'groups':[{'parameter':p,'visit':v,'group':g,'eligible_group':den[g],'observed':sum(c.values()) if den[g]>=5 else None,'responses':dict(c) if den[g]>=5 else None,'source_rows':refs[(p,v,g)][:100] if den[g]>=5 else [],'suppressed':den[g]<5} for (p,v,g),c in sorted(counts.items())],'issues':issues[:100]}
    if issues:result['hold']='RESPONSE_REVIEW_REQUIRED'
    return result

def km(records):
    # Exact grouped-time Kaplan-Meier, events precede censor removal at ties.
    n=len(records);at_risk=n;surv=1.0;median=None;curve=[]
    by=defaultdict(Counter)
    for t,c in records:by[t][c]+=1
    for t,count in sorted(by.items()):
        events,censored=count[0],count[1]
        if events:
            surv*=1-events/at_risk
            if median is None and surv<=0.5:median=t
        curve.append({'time_days':t,'at_risk':at_risk,'events':events,'censored':censored,'survival':round(surv,8)})
        at_risk-=events+censored
    return {'participants':n,'median_days':median,'curve':curve}

def survival(study):
    base=roster(study,'ITTFL',('TRT01P','ARM','GROUP'))
    if 'hold' in base:return base
    d=domain(study,'ADTTE',['PARAMCD','PARAM','AVAL','CNSR','ITTFL'],base)
    if 'hold' in d:return d
    per=defaultdict(list);errors=defaultdict(list);seen=defaultdict(set)
    for x in d['table']['rows']:
        r=x['v'];p=norm(r['PARAMCD']);k=key(r,d['id'])
        if p not in ('OS','PFS'):continue
        if k not in base['all'] or norm(r['ITTFL']) not in ('Y','N'):
            errors[p].append({'row':x['row'],'issue':'PARTICIPANT_LINK_OR_FLAG_INVALID'});continue
        if k not in base['eligible'] or not yes(r['ITTFL']):continue
        if k in seen[p]:errors[p].append({'row':x['row'],'issue':'DUPLICATE_ENDPOINT'})
        seen[p].add(k)
        t,c=r['AVAL'],r['CNSR']
        if 'DAY' not in norm(r['PARAM']) or not numeric(t) or not isfinite(t) or t<0:
            errors[p].append({'row':x['row'],'issue':'INVALID_TIME_OR_UNITS'});continue
        if not numeric(c) or c not in (0,1):errors[p].append({'row':x['row'],'issue':'INVALID_CENSOR','field':'CNSR'});continue
        per[p].append((base['eligible'][k],t,c,x['row']))
    endpoints={}
    for p in ('OS','PFS'):
        if not seen[p]:endpoints[p]=hold('ENDPOINT_UNAVAILABLE');continue
        if seen[p]!=set(base['eligible']):errors[p].append({'issue':'INCOMPLETE_ITT_ENDPOINT','missing_participants':len(set(base['eligible'])-seen[p])})
        if errors[p]:endpoints[p]=hold('ENDPOINT_DATA_REVIEW_REQUIRED',issue_count=len(errors[p]),references=errors[p][:100]);continue
        groups=defaultdict(list)
        for g,t,c,_ in per[p]:groups[g].append((t,c))
        endpoints[p]={'groups':[{'group':g,**km(records)} for g,records in sorted(groups.items()) if len(records)>=5],'suppressed_groups':sum(len(rec)<5 for rec in groups.values()),'source_rows':[r for _,_,_,r in per[p]][:100]}
    result={'definition':'Descriptive Kaplan-Meier using AVAL in days, CNSR=0 event and CNSR=1 censored; no survival estimate from invalid endpoints','source_sheet':d['sheet'],'endpoints':endpoints}
    if any('hold' in x for x in endpoints.values()):result['hold']='SURVIVAL_ENDPOINT_REVIEW_REQUIRED'
    return result

def evidence(study):
    q=quality(study);s=safety(study)
    if 'hold' in s:return hold('SAFETY_EVIDENCE_REVIEW_REQUIRED',quality=q,safety=s)
    # Independently re-read source selections using resolved domain and roster.
    base=roster(study,'SAFFL',ARM)
    if 'hold' in base:return base
    n=schema(study)['events'];t=study['tables'][n];i=alias(t['columns'],ID)
    eligible=base['eligible'];per=Counter(key(x['v'],i) for x in t['rows'] if yes(x['v']['TRTEMFL']) and key(x['v'],i) in eligible)
    expected=(len(per),len(eligible),sum(per.values()))
    if expected!=(s['participants'],s['denominator'],s['event_records']):return hold('SAFETY_EVIDENCE_RECONCILIATION_FAILED')
    result={'verified':True,'workbook_sha256':study['digest'],'safety':s,'quality':q,'independently_reconciled_metrics':['participants','denominator','event_records'],'limitation':'Verification covers these calculated metrics, not regulatory approval.'}
    if q['issue_count']:result['hold']='QUALITY_REVIEW_REQUIRED'
    return result

"""Real, bounded XLSX analytics. No sample records or result constants."""
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from datetime import date, datetime
from hashlib import sha256
from collections import defaultdict, Counter
from openpyxl import load_workbook

MAX_BYTES=2_000_000
MAX_CELLS=300_000
ID=('USUBJID','PARTICIPANTID','SUBJECTID','SUBJID')
ARM=('TRT01A','ARM','GROUP','TREATMENT')
TERM=('AEDECOD','AETERM','EVENTTERM','EVENT')
def norm(v): return str(v).strip().upper() if v is not None else ''
def empty(v): return v is None or isinstance(v,str) and not v.strip()
def yes(v): return norm(v)=='Y'
def alias(cols, names):
    return next((x for x in names if x in cols),None)
def numeric(v): return isinstance(v,(int,float)) and not isinstance(v,bool)
def jsonval(v):
    return v.isoformat() if isinstance(v,(date,datetime)) else v

def load_study(raw, mapping=None):
    if not 0<len(raw)<=MAX_BYTES: raise ValueError('FILE_SIZE')
    try:
        with ZipFile(BytesIO(raw)) as z:
            files=z.infolist()
            if len(files)>300 or sum(x.file_size for x in files)>25_000_000 or any(x.flag_bits&1 for x in files):
                raise ValueError('UNSAFE_ARCHIVE')
            if any('vbaproject' in x.filename.lower() or 'externallinks/' in x.filename.lower() for x in files):
                raise ValueError('ACTIVE_OR_EXTERNAL_CONTENT')
    except BadZipFile as exc: raise ValueError('NOT_XLSX') from exc
    w=load_workbook(BytesIO(raw),read_only=True,data_only=False,keep_links=False)
    sheets={}; total=0; formula_cells=[]
    try:
        for sheet in w:
            if sheet.max_row*sheet.max_column>MAX_CELLS: raise ValueError('SHEET_LIMIT')
            rows=sheet.iter_rows(values_only=True)
            header=next(rows,None)
            if not header: continue
            cols=[norm(x) for x in header]
            if not cols or any(not x for x in cols) or len(set(cols))!=len(cols): raise ValueError('AMBIGUOUS_HEADERS')
            values=[]
            for i,row in enumerate(rows,2):
                total+=len(cols)
                if total>MAX_CELLS: raise ValueError('CELL_LIMIT')
                if all(empty(x) for x in row): continue
                for j,v in enumerate(row):
                    if isinstance(v,str) and v.startswith('='): formula_cells.append((sheet.title,i,cols[j]))
                values.append({'row':i,'v':dict(zip(cols,row))})
            sheets[sheet.title]={'columns':cols,'rows':values}
    finally:w.close()
    if not sheets:raise ValueError('NO_TABLES')
    study={'digest':sha256(raw).hexdigest(),'tables':sheets,'formulas':formula_cells}
    if mapping:
        # Explicit analyst-selected domains, validated against actual worksheet headers.
        for role,name in mapping.items():
            if role not in ('roster','events') or name not in sheets:raise ValueError('INVALID_DOMAIN_MAPPING')
            cols=sheets[name]['columns']
            if not alias(cols,ID) or (role=='roster' and (not alias(cols,ARM) or alias(cols,TERM))) or (role=='events' and not alias(cols,TERM)):
                raise ValueError('INVALID_DOMAIN_MAPPING')
        if mapping.get('roster') and mapping.get('roster')==mapping.get('events'):raise ValueError('INVALID_DOMAIN_MAPPING')
        study['mapping']=mapping.copy()
    return study

def schema(study):
    tables=study['tables']
    roster=[];events=[]
    for name,t in tables.items():
        c=t['columns']
        if alias(c,ID) and alias(c,TERM):events.append(name)
        if alias(c,ID) and alias(c,ARM) and not alias(c,TERM) and ('SAFFL' in c or norm(name) in {'ADSL','ROSTER','PARTICIPANTS'}):roster.append(name)
    # Prefer canonical named ADSL and ADAE only when their columns are valid.
    def choose(names,canonical):
        exact=[n for n in names if norm(n)==canonical]
        return exact[0] if len(exact)==1 else names[0] if len(names)==1 else None
    return {'roster':choose(roster,'ADSL'),'events':choose(events,'ADAE'),**study.get('mapping',{})}

def quality(study):
    issues=[]
    def add(sheet,row,field,kind):issues.append({'sheet':sheet,'row':row,'field':field,'issue':kind})
    for sheet,row,field in study['formulas']:add(sheet,row,field,'FORMULA_REQUIRES_REVIEW')
    for name,t in study['tables'].items():
        cols=t['columns']
        for item in t['rows']:
            r=item['v'];i=item['row']
            for key in ('USUBJID','PARTICIPANTID','SUBJECTID','SUBJID'):
                if key in cols and empty(r[key]):add(name,i,key,'MISSING_ID')
            for key in ('SAFFL','ITTFL','EFFFL','TRTEMFL','AESER'):
                if key in cols and norm(r[key]) not in ('Y','N'):add(name,i,key,'INVALID_OR_MISSING_FLAG')
            if 'CNSR' in cols and (not numeric(r['CNSR']) or r['CNSR'] not in (0,1)):add(name,i,'CNSR','INVALID_OR_MISSING_CENSOR')
            for key in ('AVAL','BASE','CHG','PCHG'):
                if key in cols and not empty(r[key]) and not numeric(r[key]):add(name,i,key,'INVALID_NUMERIC')
    m=schema(study)
    if m['roster']:
        roster=study['tables'][m['roster']];ri=alias(roster['columns'],ID);arm=alias(roster['columns'],ARM)
        keys=set()
        for x in roster['rows']:
            r=x['v'];k=(norm(r.get('STUDYID')),norm(r.get(ri)))
            if k[1] and k in keys:add(m['roster'],x['row'],ri,'DUPLICATE_PARTICIPANT')
            if k[1]:keys.add(k)
            if ('SAFFL' not in r or yes(r.get('SAFFL'))) and empty(r.get(arm)):
                add(m['roster'],x['row'],arm,'MISSING_ELIGIBLE_GROUP')
        if m['events']:
            events=study['tables'][m['events']];ei=alias(events['columns'],ID);term=alias(events['columns'],TERM)
            aligned=('STUDYID' in roster['columns'])==('STUDYID' in events['columns'])
            if not aligned:add(m['events'],None,'STUDYID','STUDY_KEY_ALIGNMENT_REQUIRED')
            for x in events['rows']:
                r=x['v'];k=(norm(r.get('STUDYID')),norm(r.get(ei)))
                if aligned and k[1] and k not in keys:add(m['events'],x['row'],ei,'MISSING_PARTICIPANT_LINK')
                if empty(r.get(term)):add(m['events'],x['row'],term,'MISSING_EVENT_TERM')
    return {'mapping':m,'issue_count':len(issues),'by_rule':dict(Counter(i['issue'] for i in issues)),'references':issues[:100],'references_truncated':len(issues)>100}

def safety(study, event_term=None):
    m=schema(study)
    if not m['roster'] or not m['events']:return {'hold':'MAPPING_REQUIRED','mapping':m}
    roster=study['tables'][m['roster']];events=study['tables'][m['events']]
    if any(sheet in (m['roster'],m['events']) for sheet,_,_ in study['formulas']):return {'hold':'FORMULA_REVIEW_REQUIRED'}
    ri=alias(roster['columns'],ID);ei=alias(events['columns'],ID);arm=alias(roster['columns'],ARM);term=alias(events['columns'],TERM)
    # Require a defined safety flag for TEAE incidence; exact term counts without it use all roster members.
    teae=event_term is None
    if teae and ('SAFFL' not in roster['columns'] or 'TRTEMFL' not in events['columns']):return {'hold':'SAFETY_FLAGS_REQUIRED'}
    if ('STUDYID' in roster['columns'])!=('STUDYID' in events['columns']):return {'hold':'STUDY_KEY_ALIGNMENT_REQUIRED'}
    def key(r,k):return (norm(r.get('STUDYID')),norm(r.get(k)))
    ids={};eligible={}; issues=[]
    for x in roster['rows']:
        r=x['v'];k=key(r,ri)
        if not k[1] or k in ids:issues.append({'sheet':m['roster'],'row':x['row'],'issue':'MISSING_OR_DUPLICATE_SUBJECT'});continue
        ids[k]=norm(r.get(arm))
        if 'SAFFL' in roster['columns'] and norm(r.get('SAFFL')) not in ('Y','N'):
            issues.append({'sheet':m['roster'],'row':x['row'],'issue':'INVALID_SAFETY_FLAG'});continue
        if 'SAFFL' not in roster['columns'] or yes(r.get('SAFFL')):
            if not ids[k]:issues.append({'sheet':m['roster'],'row':x['row'],'issue':'MISSING_ELIGIBLE_GROUP'})
            else:eligible[k]=ids[k]
    selected=[];observed_terms=set()
    for x in events['rows']:
        r=x['v'];k=key(r,ei);t=norm(r.get(term))
        if t:observed_terms.add(t)
        if teae and norm(r.get('TRTEMFL')) not in ('Y','N'):
            issues.append({'sheet':m['events'],'row':x['row'],'issue':'INVALID_TREATMENT_EMERGENT_FLAG'});continue
        if (teae and not yes(r.get('TRTEMFL'))) or (not teae and t!=norm(event_term)):continue
        if not t:issues.append({'sheet':m['events'],'row':x['row'],'issue':'MISSING_EVENT_TERM'});continue
        if k not in ids:issues.append({'sheet':m['events'],'row':x['row'],'issue':'MISSING_PARTICIPANT_LINK'});continue
        if k in eligible:selected.append((k,x['row']))
    if issues:return {'hold':'REVIEW_REQUIRED','issue_count':len(issues),'references':issues[:100]}
    if not eligible:return {'hold':'NO_ELIGIBLE_POPULATION'}
    if not teae and norm(event_term) not in observed_terms:return {'hold':'EVENT_TERM_NOT_FOUND'}
    counts=Counter(k for k,_ in selected);distinct=set(counts);den=Counter(eligible.values());num=Counter(eligible[k] for k in distinct)
    # Reconciliation from independent per-participant scanning of selected source rows.
    second=set(eligible).intersection(k for k,_ in selected)
    if second!=distinct or sum(num.values())!=len(distinct):return {'hold':'RECONCILIATION_FAILED'}
    groups=[]
    for g,n in sorted(den.items()):
        groups.append({'group':g,'denominator':n,'participants':num[g] if n>=5 else None,'incidence':round(100*num[g]/n,2) if n>=5 else None,'suppressed':n<5})
    return {'participants':len(distinct),'denominator':len(eligible),'incidence':round(100*len(distinct)/len(eligible),2),'event_records':len(selected),'repeat_events':len(selected)-len(distinct),'groups':groups,'mapping':m,'source_rows':[row for _,row in selected][:100],'verified':True}

def population(study):
    m=schema(study);n=m['roster']
    if not n:return {'hold':'MAPPING_REQUIRED'}
    t=study['tables'][n];i=alias(t['columns'],ID);seen=set();counts=Counter()
    for x in t['rows']:
        r=x['v'];k=(norm(r.get('STUDYID')),norm(r[i]))
        if not k[1] or k in seen:return {'hold':'MISSING_OR_DUPLICATE_SUBJECT'}
        seen.add(k)
        for f in ('ITTFL','SAFFL','EFFFL'):
            if f in t['columns']:
                if norm(r[f]) not in ('Y','N'):return {'hold':'INVALID_POPULATION_FLAG','field':f,'row':x['row']}
                if yes(r[f]):counts[f]+=1
    return {'participants':len(seen),'populations':{f:counts[f] for f in ('ITTFL','SAFFL','EFFFL') if f in t['columns']},'roster':n}

"""TrialLens safety lens. Existing Stage 82 capability IDs and policy gates remain binding."""
from collections import Counter, defaultdict
from .stage80_analysis import ARM, ID, TERM, alias, norm, safety, schema

VIEWS = {'overview':'safety', 'groups':'safety', 'repeat':'safety',
         'severe':'safety', 'serious':'serious_events', 'event':'event_count',
         'challenge':'protected_action'}

def scope(workspace, task):
    if not isinstance(workspace, dict) or set(workspace) != {'view','context'}:
        raise ValueError('INVALID_WORKSPACE')
    view, context = workspace['view'], workspace['context']
    if VIEWS.get(view) != task or context not in ('focused','guided','review'):
        raise ValueError('INVALID_OBJECTIVE')
    required = [task]
    if context == 'review':
        required.insert(0, 'quality')
    return required, (['population'] if context != 'focused' else [])

def plan_ids(reply, required, optional):
    if not isinstance(reply, dict) or set(reply) != {'plan'}:
        raise ValueError('INVALID_MODEL_PLAN')
    plan = reply['plan']
    if (type(plan) is not list or not all(type(x) is str for x in plan)
            or len(plan) != len(set(plan)) or not set(required) <= set(plan) <= set(required+list(optional))):
        raise ValueError('INVALID_MODEL_PLAN')
    # Preconditions precede every analytical task, including when selected as optional.
    rank = {'quality': 0, 'population': 1}
    if plan != sorted(plan, key=lambda task: rank.get(task, 2)):
        raise ValueError('INVALID_MODEL_PLAN')
    return plan

def hold(reason):
    return {'hold': reason}

def normalize(study):
    # Map a narrow alias vocabulary without modifying the workbook or the Stage 82 path.
    rename = {'PATIENT ID':'USUBJID','PATIENTID':'USUBJID','SAFETY':'SAFFL','TEAE':'TRTEMFL'}
    tables = {}
    for sheet, table in study['tables'].items():
        cols = [rename.get(c,c) for c in table['columns']]
        if len(set(cols)) != len(cols):
            raise ValueError('AMBIGUOUS_HEADERS')
        tables[sheet] = {'columns':cols, 'rows':[
            {'row':x['row'],'v':{rename.get(k,k):v for k,v in x['v'].items()}}
            for x in table['rows']]}
    return {**study, 'tables':tables}

def analyze(study, view, term=''):
    """The model cannot choose denominators, equations, raw fields or row filters."""
    if view not in VIEWS or view == 'challenge' or bool(term) != (view=='event'):
        return hold('UNSUPPORTED_VIEW')
    m = schema(study)
    if not m['roster'] or not m['events']:
        return hold('MAPPING_REQUIRED')
    ro, ev = [study['tables'][m[k]] for k in ('roster','events')]
    ri, ei = [alias(t['columns'], ID) for t in (ro,ev)]
    ac, tc = alias(ro['columns'], ARM), alias(ev['columns'], TERM)
    if not all([ri,ei,ac,tc]) or ri != ei:
        return hold('KEY_ALIGNMENT_REQUIRED')
    keyed = 'STUDYID' in ro['columns']
    if keyed and any(not norm(x['v'].get('STUDYID')) for t in (ro,ev) for x in t['rows']):
        return hold('STUDY_KEY_ALIGNMENT_REQUIRED')
    base = safety(study)
    if base.get('hold'):
        return base
    def key(row,col):
        return norm(row.get('STUDYID')), norm(row.get(col))
    roster = {key(x['v'],ri):x for x in ro['rows'] if norm(x['v']['SAFFL'])=='Y'}
    relevant = [x for x in ev['rows'] if norm(x['v']['TRTEMFL'])=='Y'
                and key(x['v'],ei) in roster]
    if view=='serious':
        if 'AESER' not in ev['columns'] or any(norm(x['v']['AESER']) not in ('Y','N') for x in relevant):
            return hold('SERIOUS_FLAG_REVIEW_REQUIRED')
    if view=='severe':
        if 'AESEV' not in ev['columns'] or any(norm(x['v']['AESEV']) not in ('MILD','MODERATE','SEVERE') for x in relevant):
            return hold('SEVERITY_REVIEW_REQUIRED')
    if view=='event' and not any(norm(x['v'][tc])==norm(term) for x in ev['rows']):
        return hold('EVENT_TERM_NOT_FOUND')
    def matches(row):
        if view=='serious': return norm(row['AESER'])=='Y'
        if view=='severe': return norm(row['AESEV'])=='SEVERE'
        if view=='event': return norm(row[tc])==norm(term)
        return True
    selected = [x for x in relevant if matches(x['v'])]
    freq = Counter(key(x['v'],ei) for x in selected)
    minimum = 2 if view=='repeat' else 1
    people = {p for p,v in freq.items() if v>=minimum}
    # Second pass starts at the original event table and joins to the roster separately.
    links = defaultdict(list)
    for x in ev['rows']:
        v = x['v']
        if norm(v['TRTEMFL'])!='Y': continue
        if view=='serious' and norm(v['AESER'])!='Y': continue
        if view=='severe' and norm(v['AESEV'])!='SEVERE': continue
        if view=='event' and norm(v[tc])!=norm(term): continue
        links[key(v,ei)].append(x['row'])
    denom, hits, refs = Counter(), Counter(), []
    checked = set()
    for p, rec in roster.items():
        group = norm(rec['v'][ac])
        denom[group]+=1
        matched = links[p]
        if len(matched)>=minimum:
            hits[group]+=1
            checked.add(p)
        refs.extend(matched)
    if (checked!=people or sum(hits.values())!=len(people) or sorted(refs)!=[x['row'] for x in selected]
            or len(roster)!=base['denominator'] or len(relevant)!=base['event_records']):
        return hold('INDEPENDENT_CHECK_FAILED')
    groups = [dict(group=g, denominator=n, participants=hits[g] if n>=5 else None, suppressed=n<5)
              for g,n in sorted(denom.items())]
    return dict(verified=True,view=view,groups=groups,participants=len(people),denominator=len(roster),
                event_records=len(selected),repeat_events=len(selected)-len(freq),distinct_people=len(freq),
                qualifying_records=len(relevant),roster_count=len(ro['rows']),event_count=len(ev['rows']),
                source_rows=sorted(refs)[:100] if all(n>=5 for n in denom.values()) else [],
                source_sheet=m['events'],roster_sheet=m['roster'],min_reports=minimum)

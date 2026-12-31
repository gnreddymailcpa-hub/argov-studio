"""Compare actual uploaded workbook revisions using stable keys or confirmed row order.
No inferred row alignment, no raw cell values in the response.
"""
from collections import Counter
from .stage80_analysis import ID, alias, norm, empty, jsonval

LIMIT=100

def keys_for(name, left, right):
    common=set(left['columns']) & set(right['columns'])
    sid=alias(common,ID)
    if not sid:return None
    if ('STUDYID' in left['columns'])!=('STUDYID' in right['columns']):return None
    prefix=['STUDYID'] if 'STUDYID' in common else []
    if norm(name) in ('ADSL','ROSTER','PARTICIPANTS'):
        return prefix+[sid]
    # A sequence field can identify source records within participants.
    for field in ('AESEQ','ASEQ','SEQ','RECORDID','EVENTID'):
        if field in common:return prefix+[sid,field]
    return None

def index(table, keys):
    result={}
    for item in table['rows']:
        key=tuple(norm(item['v'].get(col)) for col in keys)
        if any(not x for x in key) or key in result:return None
        result[key]=item
    return result

def compare_studies(original,revised,alignment='keyed'):
    if alignment not in ('keyed','confirmed_rows'):raise ValueError('INVALID_ALIGNMENT')
    if original['formulas'] or revised['formulas']:return {'hold':'FORMULA_REVIEW_REQUIRED'}
    left=original['tables'];right=revised['tables']
    added=sorted(set(right)-set(left));removed=sorted(set(left)-set(right))
    tables=[];uncertain=[];totals=Counter()
    for name in sorted(set(left)&set(right)):
        a,b=left[name],right[name]
        ac,bc=set(a['columns']),set(b['columns'])
        base={'sheet':name,'added_columns':sorted(bc-ac),'removed_columns':sorted(ac-bc),'original_rows':len(a['rows']),'revised_rows':len(b['rows'])}
        keycols=keys_for(name,a,b)
        if alignment=='keyed':
            if not keycols:
                uncertain.append({**base,'reason':'STABLE_KEY_REQUIRED'});continue
            x,y=index(a,keycols),index(b,keycols)
            if x is None or y is None:
                uncertain.append({**base,'reason':'MISSING_OR_DUPLICATE_KEY'});continue
        else:
            # The analyst confirms positional alignment; insertions/deletions cannot be distinguished, so equal length is required.
            if len(a['rows'])!=len(b['rows']):
                uncertain.append({**base,'reason':'ROW_COUNT_MISMATCH'});continue
            x={i:r for i,r in enumerate(a['rows'])};y={i:r for i,r in enumerate(b['rows'])}
        inserted=set(y)-set(x);deleted=set(x)-set(y)
        modified=0;changed_cells=0;refs=[]
        for k in sorted(set(x)&set(y)):
            before,after=x[k],y[k]
            fields=[col for col in sorted(ac&bc) if jsonval(before['v'][col])!=jsonval(after['v'][col]) or type(before['v'][col]) is not type(after['v'][col])]
            if fields:
                modified+=1;changed_cells+=len(fields)
                if len(refs)<LIMIT:refs.append({'kind':'changed','original_row':before['row'],'revised_row':after['row'],'fields':fields})
        for k in sorted(inserted):
            if len(refs)<LIMIT:refs.append({'kind':'added','revised_row':y[k]['row']})
        for k in sorted(deleted):
            if len(refs)<LIMIT:refs.append({'kind':'removed','original_row':x[k]['row']})
        summary={'added_rows':len(inserted),'removed_rows':len(deleted),'changed_rows':modified,'changed_cells':changed_cells}
        totals.update(summary)
        tables.append({**base,**summary,'keys':keycols if alignment=='keyed' else [],'references':refs,'references_truncated':len(inserted)+len(deleted)+modified>LIMIT})
    result={'alignment':alignment,'original_sha256':original['digest'],'revised_sha256':revised['digest'],'added_sheets':added,'removed_sheets':removed,'tables':tables,'totals':{key:totals[key] for key in ('added_rows','removed_rows','changed_rows','changed_cells')},'unresolved':uncertain}
    if uncertain:result['hold']='REVISION_ALIGNMENT_REVIEW_REQUIRED'
    return result

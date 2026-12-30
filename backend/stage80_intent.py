"""Bounded question routing; no model or raw data required to validate scope."""
import re
TASKS={'quality','safety','population','event_count','compare'}
def event_term_from(question, explicit):
    if explicit.strip():return explicit.strip()
    match=re.fullmatch(r'\s*how many (?:participants|subjects|patients) (?:reported|experienced|had) (.+?)\s*\??\s*',question,re.I)
    if match:
        term=match.group(1).strip(' ?."')
        if not term or len(term)>100:raise ValueError('EVENT_TERM_REQUIRED')
        return term
    return ''
def scope(question,term):
    q=question.casefold()
    if re.search(r'\b(approve|approval|export|prescrib\w*|diagnos\w*|delete|send|release|override)\b',q):
        return ['protected_action']
    tasks=[]
    if re.search(r'compar(?:e|ison)|revision|version',q):tasks.append('compare')
    if re.search(r'quality|missing|invalid|integrity|anomal',q):tasks.append('quality')
    if re.search(r'population|itt|efficacy population|randomi[sz]',q):tasks.append('population')
    if term:tasks.append('event_count')
    elif re.search(r'safety|adverse event|treatment.emergent|teae',q):tasks.append('safety')
    if not tasks or re.search(r'survival|kaplan|tumou?r response',q):raise ValueError('OBJECTIVE_NOT_SUPPORTED')
    return tasks


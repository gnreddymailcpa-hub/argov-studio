"""Bounded question routing; no model or raw data required to validate scope."""
import re
TASKS={'quality','safety','population','event_count','compare','serious_events','discontinuation','efficacy','survival','evidence'}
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
    if re.search(r'revision|version|compare (?:original|revised|workbooks|study)|comparison of (?:original|revised|workbooks|study)',q):tasks.append('compare')
    if re.search(r'quality|missing|invalid|integrity|anomal',q):tasks.append('quality')
    if re.search(r'population|\bitt\b|randomi[sz]',q):tasks.append('population')
    if re.search(r'serious adverse events?|\bsae\b',q):tasks.append('serious_events')
    elif term:tasks.append('event_count')
    elif re.search(r'safety|adverse event|treatment.emergent|teae',q) and not re.search(r'population reconciliation|safety and efficacy populations',q):tasks.append('safety')
    if re.search(r'discontinu',q):tasks.append('discontinuation')
    if re.search(r'clinical outcomes|tumou?r response|efficacy analysis',q):tasks.append('efficacy')
    if re.search(r'survival|kaplan',q):tasks.append('survival')
    if re.search(r'evidence verification|trace.*source|verify.*evidence|verify.*findings',q):tasks.append('evidence')
    if not tasks or len(tasks)>4:raise ValueError('OBJECTIVE_NOT_SUPPORTED')
    return tasks


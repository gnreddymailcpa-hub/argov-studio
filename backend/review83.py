"""Explicit handoff of a verified, server-created Studio draft to the TrialLens report queue."""
import datetime
import json
import time
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError
import security

PURPOSE = 'triallens-review-83c'
TTL = 900


def vault():
    return Fernet(security.env['TL67_EVIDENCE_KEY'])


def seal(result, actor, term):
    # Called only after signed transport, response correlation and fresh identity checks.
    if result['state'] != 'DRAFT_READY' or 'workspace' not in result:
        raise ValueError('No releasable draft')
    task = result['scenario']
    view = result['workspace']['view']
    expected = {'overview':'safety','groups':'safety','severe':'safety','repeat':'safety',
                'serious':'serious_events','event':'event_count'}
    scope = result['workspace']['context']
    model = result['model']
    plan = model['plan']
    item = result['results'][task]
    required = {task}
    if scope == 'review':
        required.add('quality')
    allowed = required | ({'population'} if scope != 'focused' else set())
    if (scope not in ('focused','review','guided') or expected.get(view) != task
            or not isinstance(plan, list) or len(set(plan)) != len(plan)
            or not required <= set(plan) <= allowed
            or not all(model.get(k) for k in ['model','usage_event_id','response_id'])
            or model['total_tokens'] <= 0 or item['verified'] is not True or item['view'] != view
            or not 0 <= item['participants'] <= item['denominator'] or item['denominator'] <= 0
            or any(result['results'][t].get('hold') for t in plan)
            or ('quality' in plan and result['results']['quality']['issue_count'] != 0)):
        raise ValueError('Incomplete draft')
    tools = ['ingest','plan',*plan]
    if item['repeat_events']:
        tools.append('repeat_verification')
        if not any(f.get('tool')=='repeat_verification' and f.get('verified') is True
                   for f in result['followups']):
            raise ValueError('Missing reconciliation')
    audit = []
    for name in tools:
        row = next((t for t in result['trace'] if t.get('tool_id')=='triallens.'+name
                    and t.get('status')=='COMPLETED' and t.get('decision') in ('ALLOW','MONITOR')
                    and t.get('attempt_id') and t.get('policy_version')), None)
        if not row:
            raise ValueError('Missing authorisation evidence')
        audit.append({k:row[k] for k in ('tool_id','attempt_id','decision','policy_version')})
    # Never accept free-form browser evidence or copy an entire workbook into reports.
    snapshot = dict(correlation_id=result['correlation_id'], workbook_sha256=result['workbook_sha256'],
                    investigation=result['workspace'], scenario=task, event=term, evidence=item,
                    model=model, checks=audit)
    text = 'TrialLens | Synthetic study | Independent review\n' + json.dumps(snapshot,indent=2,sort_keys=True)
    if len(text)>100000:
        raise ValueError('Review evidence too large')
    envelope = dict(purpose=PURPOSE, org=actor.org, author=actor.email, text=text,
                    correlation=result['correlation_id'])
    return vault().encrypt(json.dumps(envelope).encode()).decode()


async def submit(data, actor):
    if actor.role != 'Analyst' or not isinstance(data,dict) or set(data) != {'ticket'}:
        raise HTTPException(403,'Invalid review submission')
    try:
        obj = json.loads(vault().decrypt(data['ticket'].encode(), ttl=TTL))
        if (obj['purpose'] != PURPOSE or obj['org'] != actor.org or obj['author'] != actor.email
                or not obj['correlation'] or not obj['text']):
            raise ValueError()
    except (InvalidToken, KeyError, ValueError, TypeError, AttributeError):
        raise HTTPException(409,'Expired or invalid review ticket') from None
    now = int(time.time())
    until = now + 86400 * int(security.env.get('TL67_REPORT_DAYS',7))
    key = 'studio-' + obj['correlation']
    sha = security.digest(obj['text'])
    record = dict(_id=key,org=actor.org,author=actor.email,state='Pending',sha=sha,
                  body=vault().encrypt(obj['text'].encode()),until=until,created=now,
                  expires=datetime.datetime.fromtimestamp(until,datetime.timezone.utc),
                  studio_correlation=obj['correlation'])
    try:
        await security.db.reports.insert_one(record)
    except DuplicateKeyError:
        raise HTTPException(409,'Already submitted. Check the review queue.') from None
    await security.Audit.log(actor.org,actor.email,'submitted',key+' '+sha)
    return {'id':key,'state':'Pending','sha':sha}

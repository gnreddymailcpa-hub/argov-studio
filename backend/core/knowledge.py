"""Scoped document revisions and server-side retrieval over approved pins."""
import asyncio
import base64
from collections import Counter
import json
import math
from pathlib import Path
import re
import subprocess
import sys

from core.db import db
from core.library import change, clean, project, require

READERS = asyncio.Semaphore(2)
SEARCHES = asyncio.Semaphore(2)
KINDS = ("knowledge",)
CONCEPTS = {word: group.split()[0] for group in (
    "refund refunds return returns reimbursement reimburse moneyback",
    "cost price prices pricing fee fees charges expense expenses",
    "employee employees staff worker workers personnel",
    "holiday holidays vacation leave pto", "shipping shipment delivery dispatch",
    "purchase purchases order orders buying", "client clients customer customers",
    "revenue sales turnover", "duration deadline window timeframe period",
    "cancel cancellation terminate termination", "invoice invoices bill billing",
    "salary wages pay compensation", "support assistance help") for word in group.split()}


def parse(name, encoded):
    try:
        raw = base64.b64decode(encoded, validate=True)
        if not 0 < len(raw) <= 2000000:
            raise ValueError()
        result = subprocess.run([sys.executable,"-I",str(Path(__file__).with_name("document_reader.py")),name.split(".")[-1].lower()],
                                input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10,
                                env={"OPENBLAS_NUM_THREADS":"1","PYTHONDONTWRITEBYTECODE":"1"}, check=True)
        passages = json.loads(result.stdout)
    except (ValueError, TypeError, subprocess.SubprocessError, OSError):
        require(False,"Check the format and limits. Use a readable file under 2 MB, 100,000 characters and 1,500 passages.")
    require(passages,"No readable text found. Scanned PDFs need OCR before import.")
    for label, value in passages:
        clean(label,150)
        clean(value,1000)
    return passages


def tokens(text):
    words = re.findall(r"\w+", text.lower())
    return Counter(CONCEPTS.get(w,w) for w in words if len(w)>1 and w not in
                   "a an the is are was how when what where why of on and for to in do does my can you your with from this".split())


def rank(query, passages):
    # Weight exact and concept overlap, then rerank a bounded shortlist with latent semantic analysis.
    import numpy as np
    q = tokens(query)
    counts = [tokens(p["text"]) for p in passages]
    df = Counter(t for row in counts for t in row)
    def weight(t):
        return 1 + math.log((1+len(counts))/(1+df[t]))
    def score(i):
        return sum(weight(t)*min(counts[i][t],q[t]) for t in q) / (1+len(counts[i])**0.35)
    shortlist = sorted(range(len(counts)),key=score,reverse=True)[:48]
    if not shortlist or not score(shortlist[0]):
        return []
    if len(shortlist)>=4:
        vocab = list(dict.fromkeys([*q,*(t for i in shortlist for t in counts[i])]))[:512]
        matrix = np.array([[math.log1p(row[t])*weight(t) for t in vocab] for row in [q]+[counts[i] for i in shortlist]])
        matrix /= np.maximum(np.linalg.norm(matrix,axis=1,keepdims=True),1e-9)
        values, vectors = np.linalg.eigh(matrix @ matrix.T)
        basis = vectors[:,-min(10,len(shortlist)//2):]
        affinity = (basis * values[-basis.shape[1]:]) @ basis[0]
        bonus = dict(zip(shortlist,affinity[1:]))
        shortlist.sort(key=lambda i: score(i)+0.35*bonus[i], reverse=True)
    return [passages[i] for i in shortlist if score(i)>0][:4]


def excerpts(item, version):
    return [dict(name=" ".join(item["name"].split()),version=version,location=" ".join(label.split()),text=text) for label,text in item["passages"]]


async def manage(tenant, ident, data):
    scope = tenant.tenant_id
    owner = tenant.role == "Owner"
    require(isinstance(data,dict),"Invalid document request.")
    action = data.get("action")
    query = {"workspace_id":scope,"asset_type":"knowledge"}
    if action == "list":
        items = []
        filters = [{"author_id":ident.user_id},{"released":{"$gt":0}}]
        if owner:
            filters.append({"review":{"$gt":0}})
        async for row in db.assets.find({**query,"$or":filters}).sort("updated_at",-1).batch_size(4):
            item = project(row,ident.user_id,owner)
            if item:
                item["history"] = [dict(number=v["number"],name=v["content"]["name"],count=len(v["content"]["passages"])) for v in item["history"]]
                items.append(item)
        return dict(items=items,personal=tenant.personal,role=tenant.role)
    if action in ("search","read"):
        require(isinstance(data.get("id"),str),"Select a document.")
        row = await db.assets.find_one({**query,"asset_id":data["id"]})
        item = project(row,ident.user_id,owner) if row else None
        version = data.get("version")
        require(item and not item["deprecated"] and type(version) is int and version in [v["number"] for v in item["history"]],"Document unavailable.",404)
        parts = excerpts(row["revisions"][version-1]["content"],version)
        if action=="search":
            async with SEARCHES:
                parts = await asyncio.to_thread(rank,clean(data.get("query"),500),parts)
        return {"results":parts}
    require(tenant.role in ("Editor","Owner"),"Read-only access.",403)
    require(action in ("create","edit","submit","approve","reject","rollback","deprecate"),"Invalid action.")
    payload = {**data,"kind":"knowledge"}
    if action in ("create","edit"):
        name = clean(data.get("name"),100)
        async with READERS:
            parts = await asyncio.to_thread(parse,name,data.get("file"))
        payload["content"] = {"name":name,"passages":parts}
    return await change(tenant,ident,payload,kinds=KINDS)


async def resolve(scope, refs):
    require(isinstance(refs,list) and len(refs)<=5,"Choose up to five documents.")
    parts = []
    for ref in refs:
        require(isinstance(ref,dict) and isinstance(ref.get("id"),str) and type(ref.get("version")) is int,"Invalid document link.")
        v = ref["version"]
        row = await db.assets.find_one({"workspace_id":scope,"asset_type":"knowledge","asset_id":ref["id"],
                                        "operational_status":"active","lifecycle_status":{"$ne":"deprecated"}})
        require(row and 1<=v<=len(row["revisions"]) and (scope.startswith("person-") or v in row.get("approved_versions",[])),
                "A linked document is withdrawn or unapproved. Remove or replace the link.",409)
        parts.extend(excerpts(row["revisions"][v-1]["content"],v))
    return parts


async def retrieve(scope, aid, snapshot, inp):
    if snapshot is None:
        ws = await db.workspaces.find_one({"workspace_id":scope},{"version":1})
        row = await db.agents.find_one({"workspace_id":scope,"version":(ws or {}).get("version"),"config.agentId":aid},{"config.knowledgeRefs":1})
        snapshot = (row or {}).get("config",{})
    refs = snapshot.get("knowledgeRefs",[])
    if refs == []:
        return []
    query = inp if isinstance(inp,str) else next((m.get("content","") for m in reversed(inp) if m.get("role")=="user"),"")
    async with SEARCHES:
        return await asyncio.to_thread(rank,str(query)[-2000:],await resolve(scope,refs))

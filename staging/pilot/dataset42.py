"""Offline Chromium test helper. Synthetic users and an in-memory store only."""
import asyncio
import base64
import io
import json
import logging
import os
import sys
import uuid
from pathlib import Path

import httpx
from cryptography.fernet import Fernet
from fastapi import Request
from mongomock_motor import AsyncMongoMockClient
from synthetic41 import fixture


async def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
    os.environ.update(MONGO_URL="mongodb://127.0.0.1:1", DB_NAME="offline42", APP_ENV="staging",
                      PYTHON_DOTENV_DISABLED="1", STUDIO_FRAME_ANCESTORS="'self'",
                      MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),
                      MFA_SESSION_SECRET=Fernet.generate_key().decode())
    from core import db
    store = db.db = AsyncMongoMockClient().stage42
    import server
    from core import assets, meter
    from core.identity import Identity
    from routes import studio
    logging.getLogger("httpx").setLevel(logging.WARNING)

    async def actor(request: Request):
        uid = request.headers["x-role"]
        return Identity(uid, "test", uid+"@example.invalid", True, "user")

    server.app.dependency_overrides[studio.current_identity] = actor
    org, agent = str(uuid.uuid4()), str(uuid.uuid4())
    scope = "org-" + org
    await store.organizations.insert_one(dict(org_id=org, name="Synthetic", month=meter.month()))
    for role in ("Owner", "Editor"):
        await store.memberships.insert_one(dict(org_id=org, user_id=role, role=role))
    await store.model_registry.insert_one(dict(model_id=assets.DEFAULT_MODEL, status="approved"))
    stream = io.BytesIO()
    fixture().save(stream)
    encoded = base64.b64encode(stream.getvalue()).decode()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="https://testserver") as client:
        async def post(route, role, body):
            return await client.post("/api/"+route+"?org="+org, json=body,
                                     headers={"origin": "https://testserver", "x-role": role})

        upload = dict(action="create", sheets=["ADSL", "ADAE"], name="test.xlsx", file=encoded)
        response = await post("datasets", "Editor", upload)
        response.raise_for_status()
        key = response.json()["id"]
        for role, action, revision in [("Editor", "submit", 1), ("Owner", "approve", 2)]:
            (await post("datasets", role, dict(action=action, revision=revision, id=key))).raise_for_status()
        published = dict(nameInput="Synthetic analyst", goal="Summarize data", steps=["Calculate"],
                         tone="Direct", notes="Synthetic data", memory="Use the approved source",
                         skills=[dict(name="Review", body="Verify the totals")],
                         datasetRefs=[dict(id=key, version=1)])
        config = dict(**published, agentId=agent, published=published)
        await store.workspaces.insert_one(dict(workspace_id=scope, version=1, saved=True))
        await store.agents.insert_one(dict(workspace_id=scope, version=1, config=config))
        await store.assets.insert_one(dict(workspace_id=scope, asset_id=agent, asset_type="agent", name="Test",
                                           risk_class="limited", autonomy_level=1, lifecycle_status="published", version=1,
                                           published_version=1, published_hash=assets.fingerprint(published),
                                           operational_status="active", approved_model_ids=[assets.DEFAULT_MODEL]))
        print(json.dumps(dict(agentId=agent, file=encoded, html=studio.HTML, config=config)), flush=True)
        for line in sys.stdin:
            result = await post(**json.loads(line))
            print(json.dumps(dict(body=result.json(), status=result.status_code)), flush=True)


if __name__ == "__main__":
    asyncio.run(main())

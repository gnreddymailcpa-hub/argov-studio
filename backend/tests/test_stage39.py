"""Generated records only."""
import asyncio
import base64
import io
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from test_stage35 import app35


def workbook():
    book = Workbook()
    for name in ("Subjects", "Events", "Hidden"):
        sheet = book.create_sheet(name)
        sheet.append(["ID", "Count"])
        sheet.append(["001", 0])
        sheet.append(["002", None])
    book["Hidden"].sheet_state = "hidden"
    out = io.BytesIO()
    book.save(out)
    return dict(name="test.xlsx", file=base64.b64encode(out.getvalue()).decode())


def test_dataset_flow(app35, monkeypatch):  # noqa: F811
    from mongomock_motor import AsyncMongoMockClient
    from core import datasets, library, db, safe
    store = AsyncMongoMockClient().pilot
    for module in (db, library, datasets, safe):
        monkeypatch.setattr(module, "db", store)

    async def inline(fn, *args):
        return fn(*args)
    monkeypatch.setattr(asyncio, "to_thread", inline)

    async def flow():
        async def send(role, action, **fields):
            tenant = SimpleNamespace(role=role, tenant_id="org-one", personal=False)
            actor = SimpleNamespace(user_id=role, email=role+"@example.invalid")
            return await datasets.manage(tenant, actor, dict(action=action, **fields))
        file = workbook()
        result = await send("Editor", "preview", **file)
        assert [p["sheet"] for p in result["profile"]] == ["Subjects", "Events"]
        assert result["profile"][0]["columns"][1]["missing"] == 1
        assert await store.assets.count_documents({}) == 0
        with pytest.raises(HTTPException):
            await send("Viewer", "create", **file, sheets=["Subjects"])
        key = await send("Editor", "create", **file, sheets=["Subjects"])
        row = await store.assets.find_one({})
        assert json.loads(row["revisions"][0]["content"]["tables"]) == [[["001", 0], ["002", None]]]
        assert not (await send("Owner", "list"))["items"]
        pin = [{**key, "version": 1}]
        with pytest.raises(HTTPException):
            await datasets.check("org-one", pin)
        await send("Editor", "submit", revision=1, **key)
        review = await send("Owner", "list")
        assert review["items"][0]["review"] == 1 and "001" not in json.dumps(review)
        with pytest.raises(HTTPException):
            await send("Editor", "approve", revision=2, **key)
        await send("Owner", "approve", revision=2, **key)
        await send("Editor", "edit", revision=3, sheets=["Events"], **key, **file)
        await datasets.check("org-one", pin)
        with pytest.raises(HTTPException):
            await datasets.check("org-other", pin)
        with pytest.raises(HTTPException):
            await datasets.check("org-one", [{**key, "version": 2}])
        await send("Editor", "deprecate", revision=4, **key)
        await datasets.check("org-one", pin, existing=pin)
        with pytest.raises(HTTPException):
            await datasets.check("org-one", pin)
    asyncio.run(flow())


def test_csv_structure(app35):  # noqa: F811
    from core.datasets import extract
    def read(s):
        return extract("test.csv", base64.b64encode(s.encode()))
    assert read("code,value\n001,abc\n")[0][1] == [["001", "abc"]]
    for invalid in ("a,A\n1,2", "a\n1,2", "a,b\n", "a,b\n1,ghp_12345678901234567890"):
        with pytest.raises(HTTPException):
            read(invalid)


def test_dataset_endpoint(app35, monkeypatch):  # noqa: F811
    import httpx
    from unittest.mock import AsyncMock
    from core import authz
    from core import db, governance
    from mongomock_motor import AsyncMongoMockClient
    monkeypatch.setattr(db, "db", AsyncMongoMockClient().pilot)
    monkeypatch.setattr(governance, "db", db.db)
    from routes import studio

    tenant = SimpleNamespace(tenant_id="person-test", personal=True, role="Owner")
    monkeypatch.setattr(authz, "resolve", AsyncMock(return_value=(tenant, None)))
    monkeypatch.setattr(studio, "same_origin", lambda req: True)
    async def identity():
        return SimpleNamespace(user_id="one")
    monkeypatch.setitem(app35.dependency_overrides, studio.limited, identity)

    async def inline(fn, *args):
        return fn(*args)
    monkeypatch.setattr(asyncio, "to_thread", inline)

    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app35), base_url="https://testserver") as client:
            r = await client.post("/api/datasets", json=dict(action="preview", **workbook()))
            assert r.status_code == 200
            assert r.headers["cache-control"] == "no-store"
            assert len(r.json()["profile"]) == 2
    asyncio.run(check())

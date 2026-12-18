"""Synthetic procedure imports with no model calls."""
from base64 import b64encode

import pytest
from fastapi import HTTPException
from test_stage35 import app35  # noqa: F401
from test_stage45 import pilot


def encoded(text):
    return b64encode(text.encode()).decode()


def test_outline():
    from core.procedure import outline
    result = outline("Returns.md", encoded("# Title: Returns\nReviewer: Sam\n1. Check policy\n- Draft reply"))
    assert result["context"] == {"title": "Returns", "reviewer": "Sam"}
    assert [c["text"] for c in result["candidates"]] == ["Check policy", "Draft reply"]
    assert result["candidates"][0]["location"] == "Text · line 3"
    assert outline("test.txt", encoded("x"*1002))["candidates"][0]["text"] == "x"*1002
    for name, text in [("file.csv", "text"), ("test.txt", " "), ("test.txt", "x\n"*201),
                       ("file.docx", "invalid"), ("test.txt", "Bearer "+"x"*20)]:
        with pytest.raises(HTTPException):
            outline(name, encoded(text))


def test_preview(pilot, monkeypatch):  # noqa: F811
    from core import governance

    async def check(store, post, run):
        data = dict(name="test.txt", content=encoded("Step 1: Review returns"))
        for role in ["Owner", "Editor", "Viewer", "Outsider"]:
            response = await post(data, role, "procedure-preview")
            if role in ("Owner", "Editor"):
                assert response.status_code == 200, response.text
                assert response.json()["candidates"][0]["text"] == "Review returns"
                assert "no-store" in response.headers["cache-control"]
            else:
                assert response.status_code in (403, 404)
        assert await store.agents.count_documents({}) == 1
        assert await store.assets.count_documents({}) == 2

        async def deny(ctx, decision):
            assert ctx["capability"] == "procedure.preview"
            decision.add("DENY", "Blocked")

        monkeypatch.setattr(governance, "apply_policies", deny)
        assert (await post(data, "Editor", "procedure-preview")).status_code == 403
    pilot(check)

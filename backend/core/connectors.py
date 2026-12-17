"""Operator-provisioned HTTPS integrations. Unconfigured workspaces make no network calls."""
import asyncio
import json
import os
import re
from urllib.parse import urlsplit

import httpx
from core import private_routes


def catalog(scope, aid):
    if private_routes.enabled():
        return {}
    try:
        rows = json.loads(os.getenv("ARGOV_CONNECTORS", "[]"))
    except ValueError:
        return {}
    if not isinstance(rows, list):
        return {}
    result = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("scope") != scope or row.get("agentId") != aid:
            continue
        if not all(isinstance(row.get(k), str) for k in ("id", "kind", "url", "label")):
            continue
        if row["id"].startswith("lib_") or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", row["id"]) or row["kind"] not in ("GET", "POST", "MCP"):
            continue
        if row["kind"] == "MCP" and not re.fullmatch(r"[\w.-]{1,100}", str(row.get("operation") or "")):
            continue
        try:
            url = urlsplit(row["url"])
            if url.scheme != "https" or not url.hostname or url.username is not None or url.query or url.fragment or url.port not in (None, 443):
                continue
        except ValueError:
            continue
        result[row["id"]] = {k: row.get(k) for k in ("id", "kind", "url", "label", "operation")}
    return result


async def exchange(client, row, args, *, credential=None, probe=False):
    if private_routes.enabled():
        raise ValueError("Only private read profiles are available.")
    headers = {"Accept": "application/json"}
    token = credential if credential is not None else os.getenv("ARGOV_TOKEN_" + row["id"].upper())
    if token:
        headers["Authorization"] = "Bearer " + token

    async def send(method, body, notify=False):
        options = {"params": body} if method == "GET" else {"json": body}
        async with client.stream(method, row["url"], headers=headers, **options) as response:
            response.raise_for_status()
            if notify:
                return
            session = response.headers.get("mcp-session-id")
            if session:
                headers["Mcp-Session-Id"] = session
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data) > 100000:
                    raise ValueError("Response too large")
            raw = data.decode()
            if row["kind"] != "MCP":
                return raw
            message = json.loads(raw)
            if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or message.get("id") != body["id"]
                    or "error" in message or not isinstance(message.get("result"), dict)):
                raise ValueError("Invalid MCP reply")
            return message["result"]

    if row["kind"] != "MCP":
        return await send(row["kind"], args)
    headers["Accept"] = "application/json, text/event-stream"
    init = await send("POST", {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                              "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                         "clientInfo": {"name": "Argov Studio", "version": "22B"}}})
    if init.get("protocolVersion") not in ("2025-06-18", "2025-03-26", "2025-11-25"):
        raise ValueError("Unsupported protocol")
    headers["MCP-Protocol-Version"] = init["protocolVersion"]
    await send("POST", {"jsonrpc": "2.0", "method": "notifications/initialized"}, notify=True)
    if probe:
        listing = await send("POST", {"jsonrpc":"2.0", "id":2, "method":"tools/list", "params":{}})
        if not any(isinstance(t, dict) and t.get("name") == row["operation"] for t in listing.get("tools", [])):
            raise ValueError("Configured operation unavailable")
        return "available"
    result = await send("POST", {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                "params": {"name": row["operation"], "arguments": args}})
    if result.get("isError"):
        raise ValueError("Tool failed")
    return json.dumps(result.get("content", []), ensure_ascii=False)


async def invoke(row, args):
    async with asyncio.timeout(25):
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=12) as client:
            return (await exchange(client, row, args))[:20000]

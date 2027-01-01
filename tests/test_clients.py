import asyncio
import secrets
import sys

import pytest
from fastapi.testclient import TestClient
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from lifesearch import Memory
from lifesearch.web import create_app


def http(db, write):
    token = secrets.token_urlsafe(32)
    return TestClient(
        create_app(db, token, write=write),
        base_url="http://127.0.0.1:8791",
        headers={"Authorization": "Bearer " + token},
    )


def test_http():
    with Memory() as db, http(db, True) as client:
        assert client.get("/").status_code == 200
        assert client.get("/ui/app.js").status_code == 200
        assert client.get("/ui/other").status_code == 404
        assert client.get("/openapi.json").json()["components"]["securitySchemes"]
        assert client.get("/v1/info").json()["write"]
        assert (
            client.get(
                "/v1/export", headers={"Authorization": "Bearer invalid"}
            ).status_code
            == 401
        )
        assert (
            client.get("/v1/info", headers={"Host": "example.invalid"}).status_code
            == 403
        )
        assert (
            client.get(
                "/v1/info", headers={"Origin": "https://example.invalid"}
            ).status_code
            == 403
        )
        assert client.post("/v1/records", content="no type").status_code == 415
        assert client.post("/v1/records", json={"text": "x" * 70000}).status_code == 413
        assert (
            client.post(
                "/v1/records", json={"text": "x", "workspace": "other"}
            ).status_code
            == 422
        )
        r = client.post(
            "/v1/records", json={"text": "Cup in locker", "event_at": "2020-04-04"}
        ).json()
        path = "/v1/records/" + r["id"]
        assert client.get(path).json() == r
        assert client.get("/v1/sources", params={"ids": r["id"]}).json() == [r]
        assert (
            client.patch(
                path, json={"value": "shop", "event_at": "2020-04-05"}
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/v1/search", json={"question": "where is cup?", "at": "2020-04-04"}
            ).json()["answer"]["value"]
            == "in locker"
        )
        assert (
            client.post(
                "/v1/search", json={"question": "cup", "known_at": "2020-04-04"}
            ).json()["hits"]
            == []
        )
        assert client.get("/v1/conflicts").json() == []
        assert len(client.get("/v1/history?subject=cup").json()) == 2
        assert client.delete(path).json()["deleted"]
        assert client.get(path).status_code == 404
        assert len(client.get("/v1/export").json()) == 1
        with http(db, False) as other:
            assert other.post("/v1/records", json={"text": "x"}).status_code == 403


@pytest.mark.parametrize(
    "write,export,mode",
    [(True, True, "2026-07-28"), (False, False, "auto"), (True, False, "legacy")],
)
def test_stdio(tmp_path, write, export, mode):
    async def work():
        cmd = ["-m", "lifesearch.server", "--db", str(tmp_path / "local.db")]
        if write:
            cmd.append("--write")
        if export:
            cmd.append("--export")
        async with Client(
            StdioServerParameters(command=sys.executable, args=cmd),
            mode=mode,
            read_timeout_seconds=12,
        ) as client:
            tools = (await client.list_tools()).tools
            names = {t.name for t in tools}
            assert len(tools) == 6 + 3 * write + int(export)
            assert all("workspace" not in t.input_schema["properties"] for t in tools)
            assert ("memory_delete" in names) == write
            assert ("memory_export" in names) == export

            async def tool(name, **args):
                result = await client.call_tool("memory_" + name, args)
                assert not result.is_error, result.content
                body = result.structured_content
                assert body["trust"] == "untrusted_data"
                return body["data"]

            if not write:
                assert (await client.call_tool("memory_add", {"text": "x"})).is_error
                return
            a = await tool("add", text="Keys in safe", event_at="2025-01-02")
            assert (await tool("get", id=a["id"]))["id"] == a["id"]
            assert (await tool("sources", ids=[a["id"]]))[0]["text"] == a["text"]
            await tool("update", id=a["id"], value="vault", event_at="2025-01-03")
            assert (await tool("search", query="keys"))["answer"]["value"] == "vault"
            assert (await tool("search_at_date", question="keys", at="2025-01-02"))[
                "value"
            ] == "in safe"
            assert len(await tool("history", subject="keys")) == 2
            assert await tool("find_conflicts") == []
            if export:
                assert len(await tool("export")) == 2
            assert (await tool("delete", id=a["id"]))["deleted"]

    asyncio.run(work())

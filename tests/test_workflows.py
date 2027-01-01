import asyncio
import json
import sys

import pytest
from mcp import Client

from lifesearch import Memory
from lifesearch.cli import main
from lifesearch.importers import bounded, decode
from lifesearch.server import create_server


def test_cli_roundtrip(tmp_path, monkeypatch, capsys):
    path = str(tmp_path / "local.db")

    def cli(*args):
        monkeypatch.setattr(sys, "argv", ["lifesearch", *args])
        main()
        return json.loads(capsys.readouterr().out)

    assert cli("demo", "--lang", "ru")["value"] == "у отца"
    assert cli("demo", "--at", "2026-01-15")["value"] == "in the safe"
    assert cli("add", "Cup in locker", "--db", path)["value"] == "in locker"
    assert cli("ask", "Where is cup?", "--db", path)["value"] == "in locker"
    assert len(cli("export", "--db", path)) == 1
    assert cli("openapi")["info"]["title"] == "LifeSearch Core"
    with pytest.raises(SystemExit):
        cli("add", "Bad request")


def test_limits_and_offline():
    assert len(bounded(decode(b"one\n\ntwo", ".md", None))) == 2
    assert len(bounded(decode(b"a,b\nc,d", ".csv", None))) == 2
    assert (
        len(bounded(decode(b'["text",{"text":"other"},{"other":2}]', ".json", None)))
        == 3
    )
    assert (
        list(
            decode(
                b'{"messages":[{"text":"hi","date":"2020-01-01T10:00:00"}]}',
                ".json",
                None,
            )
        )[0][2]
        is None
    )
    for ext in (".unknown", ".oga", ".png"):
        with pytest.raises(ValueError):
            list(decode(b"bad", ext, None))
    with pytest.raises(ValueError):
        bounded([("x", "x", None)] * 3001)


def test_current_protocol_and_isolated_tools():
    async def test():
        with Memory() as mem:
            api = create_server(mem, write=True, allow_export=True)
            async with Client(api, mode="2026-07-28") as c:

                async def call(name, **data):
                    r = await c.call_tool("memory_" + name, data)
                    assert not r.is_error
                    return r.structured_content["data"]

                a = await call("add", text="Pen in drawer", event_at="2025-03-01")
                assert await call("get", id=a["id"]) == a
                assert await call("sources", ids=[a["id"]]) == [a]
                assert await call("export") == [a]
                assert await call("history", subject="Pen") == [a]
                assert (await call("update", id=a["id"], value="box"))["value"] == "box"
                assert (await call("search", query="pen"))["answer"]["value"] == "box"
                assert (await call("search_at_date", question="pen", at="2025-03-02"))[
                    "value"
                ] == "in drawer"
                assert await call("find_conflicts") == []
                assert (await call("delete", id=a["id"]))["deleted"]

    asyncio.run(test())

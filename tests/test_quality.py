"""Check the evidence contract, clock semantics, and benchmark failure policy."""

import json
import runpy
from pathlib import Path

import pytest

from lifesearch import Memory
from lifesearch.importers import Importer
from lifesearch.web import create_app

ROOT = Path(__file__).parents[1]
runner = runpy.run_path(str(ROOT / "benchmark" / "run.py"))


def test_benchmark_contract():
    case = json.loads(
        (ROOT / "benchmark" / "cases.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    predictions = list(runner["reference"](case))
    correct = runner["score"]([case], predictions)
    assert correct["passed"] == correct["total"] == 2
    predictions[0]["sources"] = ["D"]
    wrong = runner["score"]([case], predictions)
    assert wrong["passed"] == 1
    assert runner["regressions"](
        dict(wrong, dataset_sha256="X"), dict(correct, dataset_sha256="X")
    ) == [(case["id"], "en", "sources")]
    with pytest.raises(ValueError):
        runner["regressions"](
            dict(wrong, dataset_sha256="Y"), dict(correct, dataset_sha256="X")
        )
    assert runner["score"]([case], [])["passed"] == 0
    with pytest.raises(ValueError):
        runner["score"]([case], predictions * 2)
    with pytest.raises(ValueError):
        runner["score"]([case], [dict(predictions[0], id="missing")])


def test_openapi_contract():
    with Memory() as db:
        doc = create_app(db, "x" * 32).openapi()
        assert doc == json.loads(
            (ROOT / "docs/openapi.json").read_text(encoding="utf-8")
        )
        assert all(
            method["security"]
            for actions in doc["paths"].values()
            for method in actions.values()
        )


def test_export_is_scoped_and_paged():
    with Memory() as db:
        rows = [db.add(f"note {n}", source=f"source {n}") for n in range(5)]
        assert db.export(limit=2, offset=1) == rows[1:3]
        assert db.export(offset=5) == []
        for options in [dict(limit=0), dict(limit=1001), dict(offset=-2)]:
            with pytest.raises(ValueError):
                db.export(**options)


def test_import_does_not_import_modules_from_the_cwd(tmp_path, monkeypatch):
    folder = tmp_path / "lifesearch"
    folder.mkdir()
    (folder / "__init__.py").write_text("raise RuntimeError('untrusted path')")
    note = tmp_path / "a.txt"
    note.write_text("Keys in garage")
    monkeypatch.chdir(tmp_path)
    with Memory() as db:
        assert Importer(db).load(note)[0]["text"] == "Keys in garage"


def test_late_correction_does_not_rewrite_earlier_knowledge():
    with Memory() as db:
        a = db.add("Bike in garage", event_at="2025-08-06", uploaded_at="2025-08-07")
        b = db.add(
            "Bike in loft",
            event_at="2025-08-06",
            uploaded_at="2025-09-10",
            supersedes=a["id"],
        )
        args = {"at": "2025-08-06"}
        assert db.ask("Where is the bike?", **args, known_at="2025-08-08")[
            "source_ids"
        ] == [a["id"]]
        assert db.ask("Где велосипед?", **args)["source_ids"] == [b["id"]]
        assert db.delete(a["id"])
        assert db.get(b["id"])["supersedes"] is None
        assert not db.search("garage", mode="semantic")


def test_colliding_clocks_preserve_dispute():
    with Memory() as db:
        when = "2025-04-04T10:20:30Z"
        a = db.add("Box in hall", uploaded_at=when, source="one")
        b = db.add("Box in locker", uploaded_at=when, source="two")
        answer = db.ask("Where is the box?")
        assert answer["status"] == "conflict" and answer["value"] is None
        assert answer["source_ids"] == [a["id"], b["id"]]
        assert db.relations("box") == []

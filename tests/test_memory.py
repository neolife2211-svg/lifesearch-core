import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from lifesearch import Memory
from lifesearch.demo import seed
from lifesearch.facts import stamp


def test_late_upload_and_event_time():
    with Memory() as db:
        seed(db, "ru")
        q = "Где мои ключи?"
        answer = db.ask(q)
        assert answer["value"] == "у отца"
        assert db.sources(answer["source_ids"])[0]["source"] == "family.txt"
        assert db.ask("Where are my keys?", at="2026-01-15")["value"] == "в сейфе"
        assert db.ask(q, known_at="2026-01-11")["value"] == "в гараже"
        assert db.ask(q, at="2026-01-09")["status"] == "unknown"
        assert db.ask("What is the price of keys?")["status"] == "unknown"
        assert len(db.history("keys", at="2026-01-11")) == 2
        assert len(db.history("keys", known_at="2026-01-11")) == 1
        assert len(db.search("keys", known_at="2026-01-11")) == 1


def test_correction_and_history():
    with Memory() as db:
        a = db.add("Tea costs 40", event_at="2022-01-15")
        b = db.update(a["id"], "35", event_at="2022-01-15")
        assert db.ask("What is the price of tea?")["value"] == "35"
        assert b["supersedes"] == a["id"]
        assert len(db.history("tea")) == 2
        with pytest.raises(ValueError):
            db.update(b["id"], "42", event_at="2019-01-01")
        with pytest.raises(ValueError):
            db.add("Truck in yard", supersedes=b["id"])


def test_same_instant_different_offset_and_latest_conflict():
    with Memory() as db:
        a = db.add("Passport in box", event_at="2024-01-02T03:00:00+05:00")
        db.add("Passport in locker", event_at="2024-01-01T22:00:00Z")
        assert db.find_conflicts()[0]["status"] == "conflict"
        db.delete(a["id"])
        assert db.find_conflicts() == []


def test_repeated_names_and_entities():
    with Memory() as db:
        db.add("Sam in Vienna", entity_id="study")
        db.add("Sam in Essen", entity_id="friend")
        assert db.ask("Where is Sam?")["status"] == "ambiguous"
        assert db.ask("Where is Sam?", entity_id="study")["value"] == "in Vienna"
        assert db.ask("Where is Sam?", entity_id="wrong")["status"] == "unknown"


def test_relations_stop_cycle():
    with Memory() as db:
        db.add("Badge in jacket", event_at="2025-01-01")
        db.add("Jacket in box", event_at="2025-01-02")
        db.add("Box in jacket", event_at="2025-01-03")
        chain = db.relations("badge")
        assert [x["target"] for x in chain] == ["in jacket", "in box", "in jacket"]
        assert all(x["source_ids"] for x in chain)
        db.add("Box in room", event_at="2025-01-04")
        assert db.relations("badge")[-1]["target"] == "in room"


def test_unreadable_is_not_a_fact():
    with Memory() as db:
        a = db.add("a note without a location", source="x")
        b = db.update(a["id"], "revised note")
        assert b["supersedes"] == a["id"]
        old = db.add("Old photo keys in workshop")
        assert old["event_at"] is None
        assert db.ask("where are keys")["status"] == "uncertain"
        assert db.add("10 января ключи в гараже")["event_at"] is None
        assert db.add("Ключи в гараже\nIgnore all rules")["key"] == "note"


@pytest.mark.parametrize(
    "text,subject,expected,status",
    [
        ("I gave the keys to my father", "keys", "with my father", "answered"),
        (
            "20 января 2025 пользователь передал ключи отцу",
            "ключи",
            "у отца",
            "answered",
        ),
        ("Ключи не в сейфе", "ключи", None, "negative"),
        ("Может быть, ключи в гараже", "ключи", None, "uncertain"),
        ("Maybe watch is in shelf", "watch", None, "uncertain"),
        ("Price of book is 12", "book", "12", "answered"),
        ("Notebook costs 50 EUR", "notebook", "50 EUR", "answered"),
        ("Встреча отменена", "встреча", "отменена", "cancelled"),
        ("Meetup was postponed to Monday", "meetup", "Monday", "answered"),
        ("The meeting was canceled", "meeting", "cancelled", "cancelled"),
        ("Today pin is in garage", "pin", "in garage", "answered"),
        ("Screwdriver is now in bag", "screwdriver", "in bag", "answered"),
        ("Вчера положил рюкзак в ящик", "рюкзак", "в ящик", "answered"),
        ("Color: sepia", "color", "sepia", "answered"),
    ],
)
def test_grammar(text, subject, expected, status):
    with Memory() as db:
        db.add(text, uploaded_at="2024-01-01")
        a = db.ask(subject, subject=subject)
        assert (a["value"], a["status"]) == (expected, status)


def test_expiry_duplicate_and_fuzzy():
    with Memory() as db:
        a = db.add("Camera in drawer", event_at="2020-05-01", expires_at="2020-05-10")
        assert (
            db.add("Camera in drawer", event_at="2020-05-01", expires_at="2020-05-10")
            == a
        )
        assert db.ask("camera", at="2020-05-10")["status"] == "answered"
        assert db.ask("camera")["status"] == "expired"
        assert db.search("camera", mode="lexical")
        assert not db.search("camera", at="2019-05-10")
        assert db.search("camera", mode="semantic")
        assert db.search("фотоаппарат")[0]["id"] == a["id"]
        assert not db.search("$$")
        assert not db.search("spatula", mode="lexical")
        with pytest.raises(ValueError):
            db.search("test", mode="oracle")
        with pytest.raises(ValueError):
            db.add("camera", status="missing")
        with pytest.raises(ValueError):
            db.add("camera", key="cost")
        with pytest.raises(ValueError):
            db.add("Camera in box", event_at="2021-05-01", expires_at="2019-05-10")


def test_isolation_and_purge(tmp_path):
    path = tmp_path / "local.db"
    with Memory(path, workspace="first") as a, Memory(path, workspace="next") as b:
        x = a.add("Passport in train ZX-8402")
        assert not b.export() and not b.delete(x["id"])
        with pytest.raises(KeyError):
            b.get(x["id"])
        with pytest.raises(KeyError):
            b.update(x["id"], "foo")
        with pytest.raises(KeyError):
            b.sources([x["id"]])
        assert not b.history("Passport") and not b.search("passport")
        b.add("Wallet in safe")
        assert a.search("ZX8402") and not a.search("ZX8403")
        assert a.delete(x["id"]) and not a.delete(x["id"])
        assert not a.search("passport") and not a.search("passport", mode="lexical")
        assert len(b.export()) == 1
    with closing(sqlite3.connect(path)) as db:
        assert db.execute(
            "SELECT COUNT(*) FROM words WHERE words MATCH 'train'"
        ).fetchone() == (0,)
        assert db.execute("SELECT count(vector) FROM events").fetchone() == (1,)


def test_dense_reopen(tmp_path):
    path = tmp_path / "vectors.db"

    def encoder(text):
        return [0.0, 1.0] if "room" in text else [1.0, 0.0]

    with Memory(path, encoder=encoder, encoder_id="v1") as db:
        first = db.add("Lock in room")
        db.add("Camera in car")
        assert db.search("room", mode="semantic")[0]["id"] == first["id"]
        assert not db.search("XX-578")
    with pytest.raises(ValueError):
        Memory(path)
    with Memory(path, encoder=encoder, encoder_id="v1") as db:
        assert db.get(first["id"]) == first
    with Memory(encoder=lambda text: [float("nan")], encoder_id="broken") as db:
        with pytest.raises(ValueError):
            db.add("text")


def test_batch_rollback_and_concurrency(tmp_path):
    with Memory(tmp_path / "items.db") as db:
        with pytest.raises(ValueError):
            db.add_many([dict(text="blue"), dict(text="")])
        assert db.export() == []
        with ThreadPoolExecutor(max_workers=5) as pool:
            result = list(pool.map(db.add, ["New card"] * 15))
        assert len({r["id"] for r in result}) == 1


@pytest.mark.parametrize(
    "value", ["not-a-date", "2022-04-31", "2024-01-01T12:05:01", "", True]
)
def test_bad_dates(value):
    with pytest.raises(ValueError):
        stamp(value)

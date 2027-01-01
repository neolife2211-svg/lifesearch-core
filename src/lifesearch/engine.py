"""SQLite evidence store. Every public operation is scoped to the host's workspace."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import threading
import uuid
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from rapidfuzz.distance import OSA

from .facts import clean, identifier, parse, stamp, subject_query
from .lexicon import ALIASES, WORD, normalize, tokens

Record = dict[str, Any]
SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
 row INTEGER PRIMARY KEY, workspace TEXT NOT NULL, id TEXT NOT NULL UNIQUE,
 text TEXT NOT NULL, subject TEXT NOT NULL, label TEXT NOT NULL, entity TEXT NOT NULL,
 key TEXT NOT NULL, value TEXT NOT NULL, status TEXT NOT NULL, event_at TEXT,
 uploaded_at TEXT NOT NULL, expires_at TEXT, source TEXT NOT NULL,
 supersedes TEXT REFERENCES events(id) ON DELETE SET NULL, fingerprint TEXT NOT NULL,
 encoder TEXT NOT NULL, vector TEXT NOT NULL,
 UNIQUE(workspace,fingerprint));
CREATE INDEX IF NOT EXISTS stream ON events(workspace,label,key,event_at);
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(body);
CREATE TRIGGER IF NOT EXISTS purge AFTER DELETE ON events BEGIN
 DELETE FROM words WHERE rowid=old.row;
END;
"""
COLUMNS = "id,text,subject,entity,key,value,status,event_at,uploaded_at,expires_at,source,supersedes"
STATES = {"confirmed", "negative", "uncertain", "cancelled", "obsolete"}


def literal(text: str) -> list[str]:
    return list(dict.fromkeys(w for w in WORD.findall(normalize(text)) if len(w) <= 80))


def distance(q: list[str], words: list[str]) -> float:
    """Sparse binary concept vectors. Never fuzzy-match numbers or identifiers."""
    if not q or not words:
        return 0.0
    seen = set(words)
    hit = sum(
        1
        if w in seen
        else 0.75
        if len(w) >= 5
        and not any(c.isdigit() for c in w)
        and any(
            not any(c.isdigit() for c in x) and OSA.distance(w, x, score_cutoff=1) == 1
            for x in words[:64]
        )
        else 0
        for w in q
    )
    return 0.8 * hit / len(q) + 0.2 * hit / math.sqrt(len(q) * len(seen))


class Memory:
    """Bind the owner at construction, outside any untrusted tool parameters."""

    def __init__(
        self,
        path: str | Path = ":memory:",
        *,
        workspace: str = "default",
        encoder: Callable[[str], list[float]] | None = None,
        encoder_id: str | None = None,
    ):
        self._owner = clean(workspace, 96)
        self._encode = encoder
        self._model = clean(
            encoder_id or getattr(encoder, "identity", "") if encoder else "concepts-v1"
        )
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, timeout=10, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.execute("PRAGMA secure_delete=ON")
        self._db.execute("PRAGMA temp_store=MEMORY")
        self._db.executescript(SCHEMA)
        if sqlite3.sqlite_version_info >= (3, 42, 0):
            self._db.execute("INSERT INTO words(words,rank) VALUES('secure-delete',1)")
            self._db.commit()
        old = self._db.execute(
            "SELECT DISTINCT encoder FROM events WHERE workspace=?", (self._owner,)
        ).fetchall()
        if any(r[0] != self._model for r in old):
            self.close()
            raise ValueError(
                "Reopen with the original encoder or choose another workspace"
            )

    def __enter__(self) -> Memory:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _vector(self, text: str) -> list:
        if not self._encode:
            return tokens(text)[:512]
        vector = self._encode(text)
        norm = math.hypot(*vector)
        if not 0 < norm < math.inf or len(vector) > 8192:
            raise ValueError("Invalid embedding")
        return [v / norm for v in vector]

    def _rows(
        self, suffix: str = "", *params: Any, columns: str = COLUMNS
    ) -> list[Record]:
        with self._lock:
            rows = self._db.execute(
                f"SELECT {columns} FROM events WHERE workspace=? " + suffix,
                (self._owner, *params),
            )
            return [dict(row) for row in rows]

    def get(self, id: str) -> Record:
        records = self._rows("AND id=?", clean(id, 64))
        if not records:
            raise KeyError("Record unavailable")
        return records[0]

    def add(
        self,
        text: str,
        *,
        subject: str | None = None,
        key: str | None = None,
        value: str | None = None,
        event_at: str | None = None,
        uploaded_at: str | None = None,
        source: str = "manual",
        status: str | None = None,
        entity_id: str | None = None,
        expires_at: str | None = None,
        supersedes: str | None = None,
        undated: bool = False,
    ) -> Record:
        """Append one assertion. Uncertain and undated records remain searchable."""
        return self.add_many(
            [
                dict(
                    text=text,
                    subject=subject,
                    key=key,
                    value=value,
                    event_at=event_at,
                    uploaded_at=uploaded_at,
                    source=source,
                    status=status,
                    entity_id=entity_id,
                    expires_at=expires_at,
                    supersedes=supersedes,
                    undated=undated,
                )
            ]
        )[0]

    def add_many(self, items: Iterable[Record]) -> list[Record]:
        """Atomic batch, including full-text rows. A failed parse rolls back the batch."""
        with self._lock, self._db:
            self._db.execute("BEGIN IMMEDIATE")
            return [self._append(**item) for item in items]

    def _append(
        self,
        text: str,
        *,
        subject=None,
        key=None,
        value=None,
        event_at=None,
        uploaded_at=None,
        source="manual",
        status=None,
        entity_id=None,
        expires_at=None,
        supersedes=None,
        undated=False,
    ) -> Record:
        text = clean(text, 16000)
        source = clean(source, 512)
        uploaded = stamp(uploaded_at)
        parsed = parse(text, uploaded)
        if key == "note":
            parsed.update(subject="", value="")
        subject = clean(subject, 160) if subject is not None else parsed["subject"]
        key = clean(key, 60) if key is not None else parsed["key"]
        value = clean(value, 500) if value is not None else parsed["value"]
        status = status or parsed["status"]
        if status not in STATES:
            raise ValueError("Unsupported assertion status")
        if key != "note" and (not subject or not value):
            raise ValueError("Facts require a subject and value")
        label = identifier(subject)
        entity = clean(entity_id, 160) if entity_id is not None else label
        date = event_at if event_at is not None else parsed["day"]
        when = (
            stamp(date)
            if date is not None
            else None
            if undated or parsed["undated"]
            else uploaded
        )
        expiry = stamp(expires_at, end=True) if expires_at else None
        if expiry and when and expiry < when:
            raise ValueError("Expiry precedes event")
        if supersedes is not None:
            old = self.get(supersedes)
            if (
                (old["entity"], old["key"], identifier(old["subject"]))
                != (entity, key, label)
                or not when
                or (old["event_at"] and when < old["event_at"])
            ):
                raise ValueError("Correction must follow the same entity and attribute")
        fields = [
            text,
            subject,
            label,
            entity,
            key,
            value,
            status,
            when,
            uploaded,
            expiry,
            source,
            supersedes,
        ]
        identity = [
            *fields[:7],
            when if date or uploaded_at or not when else "capture",
            expiry,
            source,
            supersedes,
        ]
        digest = hashlib.sha256(
            json.dumps(identity, ensure_ascii=False).encode()
        ).hexdigest()
        prior = self._rows("AND fingerprint=?", digest)
        if prior:
            return prior[0]
        if self._rows("AND encoder<>? LIMIT 1", self._model):
            raise ValueError("Encoder changed")
        vector = self._vector(text + " " + subject + " " + value)
        uid = uuid.uuid4().hex
        args = [
            self._owner,
            uid,
            *fields,
            digest,
            self._model,
            json.dumps(vector, ensure_ascii=False),
        ]
        cursor = self._db.execute(
            "INSERT INTO events VALUES(NULL," + ",".join("?" * len(args)) + ")", args
        )
        self._db.execute(
            "INSERT INTO words(rowid,body) VALUES(?,?)",
            (cursor.lastrowid, " ".join(literal(text + " " + subject + " " + value))),
        )
        return self.get(uid)

    def update(
        self,
        id: str,
        value: str,
        *,
        event_at: str | None = None,
        source: str = "correction",
        text: str | None = None,
        status: str = "confirmed",
    ) -> Record:
        old = self.get(id)
        if old["key"] == "note":
            return self.add(
                text or value,
                source=source,
                event_at=event_at,
                key="note",
                supersedes=id,
            )
        return self.add(
            text or f"{old['subject']} — {value}",
            subject=old["subject"],
            key=old["key"],
            entity_id=old["entity"],
            value=value,
            event_at=event_at,
            status=status,
            source=source,
            supersedes=id,
        )

    def delete(self, id: str) -> bool:
        with self._lock, self._db:
            return (
                self._db.execute(
                    "DELETE FROM events WHERE workspace=? AND id=?",
                    (self._owner, clean(id, 64)),
                ).rowcount
                == 1
            )

    def export(self, *, offset: int = 0, limit: int | None = None) -> list[Record]:
        if offset < 0 or (limit is not None and not 1 <= limit <= 1000):
            raise ValueError("Use a nonnegative offset and a page of 1–1000 rows")
        return self._rows(
            "ORDER BY uploaded_at,row LIMIT ? OFFSET ?",
            -1 if limit is None else limit,
            offset,
        )

    def history(
        self,
        subject: str,
        *,
        key: str | None = None,
        entity_id: str | None = None,
        at: str | None = None,
        known_at: str | None = None,
    ) -> list[Record]:
        """Event-time history, optionally limited by when evidence was ingested."""
        sql = "AND label=?"
        args = [identifier(clean(subject))]
        for value, clause in [(key, " AND key=?"), (entity_id, " AND entity=?")]:
            if value is not None:
                sql += clause
                args.append(clean(value))
        if at:
            sql += " AND event_at<=?"
            args.append(stamp(at, end=True))
        if known_at:
            sql += " AND uploaded_at<=?"
            args.append(stamp(known_at, end=True))
        return self._rows(sql + " ORDER BY event_at,uploaded_at,row", *args)

    def search(
        self,
        query: str,
        *,
        mode: str = "hybrid",
        at: str | None = None,
        known_at: str | None = None,
        limit: int = 10,
    ) -> list[Record]:
        """Rank source passages, including historical or disputed mentions."""
        query = clean(query, 500)
        if mode not in {"lexical", "semantic", "hybrid"} or not 1 <= limit <= 100:
            raise ValueError("Use lexical, semantic or hybrid and a limit of 1–100")
        words = literal(subject_query(query))[:32]
        concepts = tokens(query, query=True)[:32]
        if not words or not concepts:
            return []
        # Correct only unambiguous single edits to a concept from the shared vocabulary.
        for i, term in enumerate(concepts):
            if term not in ALIASES and term.isalpha() and len(term) >= 5:
                options = {
                    v
                    for k, v in ALIASES.items()
                    if abs(len(k) - len(term)) <= 1
                    and OSA.distance(k, term, score_cutoff=1) == 1
                }
                if len(options) == 1:
                    concepts[i] = options.pop()
        concepts = list(dict.fromkeys(concepts))
        q = self._vector(query) if self._encode and mode != "lexical" else concepts
        numeric = {w for w in concepts if any(c.isdigit() for c in w)}
        suffix = " AND event_at<=?" if at else ""
        args = [stamp(at, end=True)] if at else []
        if known_at:
            suffix += " AND uploaded_at<=?"
            args.append(stamp(known_at, end=True))
        matches = {}
        with self._lock:
            if mode != "semantic":
                match = " OR ".join('"' + w + '"' for w in words)
                hits = self._db.execute(
                    "SELECT events.id FROM words JOIN events ON events.row=words.rowid WHERE words MATCH ? AND workspace=?"
                    + suffix
                    + " ORDER BY events.row",
                    (match, self._owner, *args),
                )
                matches = {r[0]: 1 for r in hits}
            if mode == "lexical" and not matches:
                return []
            if mode == "lexical":
                suffix += " AND row IN (SELECT rowid FROM words WHERE words MATCH ?)"
                args.append(match)
            rows = self._rows(suffix, *args, columns=COLUMNS + ",vector")
        result = []
        for r in rows:
            vector = json.loads(r.pop("vector"))
            if numeric and not numeric.issubset(
                tokens(r["text"] + " " + r["subject"] + " " + r["value"])
                if self._encode
                else vector
            ):
                continue
            lex = 0.0
            if r["id"] in matches:
                surface = set(
                    literal(r["text"] + " " + r["subject"] + " " + r["value"])
                )
                lex = len(surface.intersection(words)) / len(words)
            sem = 0.0
            if mode != "lexical":
                sem = (
                    sum(a * b for a, b in zip(q, vector, strict=True))
                    if self._encode
                    else distance(q, vector)
                )
                if self._encode and sem < 0.35:
                    sem = 0.0
            if not lex and not sem:
                continue
            score = (
                lex
                if mode == "lexical"
                else sem
                if mode == "semantic"
                else 0.22 * lex + 0.78 * sem
            )
            result.append(dict(r, score=round(score, 6)))
        return sorted(result, key=lambda r: (-r["score"], r["source"], r["text"]))[
            :limit
        ]

    def sources(self, ids: list[str]) -> list[Record]:
        return [self.get(i) for i in dict.fromkeys(ids)]

    def ask(
        self,
        question: str,
        *,
        at: str | None = None,
        known_at: str | None = None,
        subject: str | None = None,
        key: str | None = None,
        entity_id: str | None = None,
    ) -> Record:
        """Resolve current state without treating text similarity as evidence."""
        question = clean(question, 500)
        target = subject or subject_query(question)
        if not key and not subject:
            if re.match(r"^(?:where|где|у кого)\b", question, re.I):
                key = "location"
            elif re.search(
                r"\b(?:how much|price of|сколько стоит|цена)\b", question, re.I
            ):
                key = "price"
            elif re.match(r"^(?:when|когда)\b", question, re.I):
                key = "schedule"

        cutoff = stamp(at, end=True)
        rows = (
            self.history(target, key=key, entity_id=entity_id, known_at=known_at)
            if target
            else []
        )

        def ids(seq):
            return [r["id"] for r in seq]

        def outcome(
            reason: str,
            evidence: list[Record],
            value: str | None = None,
            confidence: float = 0.0,
        ) -> Record:
            return dict(
                status=reason,
                value=value,
                confidence=confidence,
                source_ids=ids(evidence),
                evidence=evidence,
                as_of=cutoff,
                subject=target,
                explanation={
                    "unknown": "No supported dated fact matches this question.",
                    "ambiguous": "Specify an entity ID and attribute before choosing a value.",
                    "uncertain": "Only unconfirmed or undated evidence is available.",
                    "conflict": "Independent sources disagree at the same event time.",
                    "negative": "The latest assertion rules out a value without establishing a replacement.",
                    "expired": "The most recent evidence is obsolete or expired.",
                    "cancelled": "A cancellation supersedes the earlier agreement.",
                    "answered": "Latest supported event at the cutoff. Upload order does not determine the answer.",
                }[reason],
            )

        candidates = [
            r
            for r in rows
            if r["key"] != "note" and (not r["event_at"] or r["event_at"] <= cutoff)
        ]
        if not candidates:
            return outcome("unknown", [])
        if len({(r["entity"], r["key"]) for r in candidates}) > 1:
            return outcome("ambiguous", candidates[-10:])
        dated = [r for r in candidates if r["event_at"] and r["status"] != "uncertain"]
        if not dated:
            return outcome("uncertain", candidates[-5:])
        replaced = {r["supersedes"] for r in dated}
        latest = dated[-1]["event_at"]
        group = [
            r for r in dated if r["event_at"] == latest and r["id"] not in replaced
        ]
        live = [
            r
            for r in group
            if r["status"] != "obsolete"
            and (not r["expires_at"] or r["expires_at"] >= cutoff)
        ]
        if not live:
            return outcome("expired", group)
        positive = [r for r in live if r["status"] != "negative"]
        if not positive:
            return outcome("negative", live)
        values = {(r["status"], normalize(r["value"])) for r in positive}
        if len(values) > 1 or any(
            normalize(r["value"]) == normalize(positive[0]["value"])
            for r in live
            if r["status"] == "negative"
        ):
            return outcome("conflict", live)
        winner = positive[0]
        cancelled = winner["status"] == "cancelled" or (
            winner["key"] == "schedule"
            and normalize(winner["value"])
            in ("cancelled", "canceled", "отменена", "отменено")
        )
        confidence = 0.95 if len({r["source"] for r in positive}) > 1 else 0.8
        answer = outcome(
            "cancelled" if cancelled else "answered",
            positive,
            winner["value"],
            confidence,
        )
        answer["event_at"] = latest
        answer["superseded_ids"] = ids([r for r in dated if r not in group])
        return answer

    def find_conflicts(self, *, at: str | None = None) -> list[Record]:
        groups = self._rows("GROUP BY label,key,entity", columns="subject,key,entity")
        answers = [
            self.ask(
                g["subject"],
                at=at,
                subject=g["subject"],
                key=g["key"],
                entity_id=g["entity"],
            )
            for g in groups
            if g["subject"]
        ]
        return [a for a in answers if a["status"] == "conflict"]

    def relations(
        self, subject: str, *, at: str | None = None, entity_id: str | None = None
    ) -> list[Record]:
        """Trace a location through nested containers, stopping at ambiguity or loops."""
        chain = []
        seen = set()
        for _ in range(8):
            if identifier(subject) in seen:
                break
            seen.add(identifier(subject))
            a = self.ask(
                subject, subject=subject, at=at, key="location", entity_id=entity_id
            )
            if a["status"] != "answered":
                break
            chain.append(
                dict(
                    subject=subject,
                    relation="location",
                    target=a["value"],
                    source_ids=a["source_ids"],
                )
            )
            subject = re.sub(
                r"^(?:(?:in|on|at|with|inside|to|the|в|во|на|под|у|к) +)+",
                "",
                a["value"],
                flags=re.I,
            )
            entity_id = None
        return chain

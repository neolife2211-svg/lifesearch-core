# Python and HTTP interfaces

This is the 0.1.0rc1 contract. Use `from lifesearch import Memory, LocalEncoder` and `from lifesearch.importers import Importer`. The package includes `py.typed`. Keep to public methods and tolerate additional response fields. The pre-1.0 schema may change. Save an authorized export before upgrading.

## Memory

`Memory(path=":memory:", *, workspace="default", encoder=None, encoder_id=None)` owns one connection. Use a context manager or `close()`. Choose the workspace in trusted host code. Independent people should have separate OS-protected files. A workspace is a query scope within a trusted process. A person able to open the file can read all workspaces.

```python
from lifesearch import Memory

with Memory() as db:
    a = db.add(
        "Catalog lists a fee",
        subject="Workshop",
        key="price",
        value="18 EUR",
        event_at="2025-03-01",
        source="catalog / row 4",
    )
    b = db.update(a["id"], "22 EUR", event_at="2025-04-01", source="signed revision")
    print(
        db.ask("What was the price?", subject="Workshop", key="price", at="2025-03-08")[
            "value"
        ]
    )
    assert db.sources([b["id"]])[0]["supersedes"] == a["id"]
    print(db.history("Workshop", key="price"))
    print(db.export(limit=10, offset=0))
    assert db.delete(b["id"])
```

| Method | Contract |
|---|---|
| `add(text, **fields)` | One observation. Optional `subject`, `key`, `value`, `source`, `entity_id`, `status`, `event_at`, `uploaded_at`, `expires_at`, `supersedes`, `undated`. For opaque text use `key="note"`. |
| `add_many(items)` | Iterable of add dictionaries. One transaction with rollback on error. |
| `get(id)`, `sources(ids)` | Fetch accessible records. IDs are opaque and local. Repeated source IDs are collapsed. |
| `update(id, value, *, event_at=None, source="correction", text=None, status="confirmed")` | Append a revision. The original remains available. Use a same-time correction to replace an error at its effective date. |
| `ask(question, *, subject=None, key=None, entity_id=None, at=None, known_at=None)` | Resolve a fact. Use explicit identifiers for ambiguous names. |
| `history(subject, *, key=None, entity_id=None, at=None, known_at=None)` | All matching observations, including replaced ones. A cutoff omits undated observations. |
| `search(query, *, mode="hybrid", limit=10, at=None, known_at=None)` | Top 1–100 passages. Modes are `lexical`, `semantic` and `hybrid`. Includes historical and uncertain mentions. Scores rank passages within a query. |
| `relations(subject, *, at=None, entity_id=None)` | Follow up to eight location links with supporting IDs. Stops on a cycle or unresolved claim. |
| `find_conflicts(*, at=None)` | Simultaneous unresolved claims per subject, entity and attribute. |
| `export(*, offset=0, limit=None)` | List of evidence rows, without fingerprints or vectors. Optional 1–1000 row pages. Use a stable library while paging. |
| `delete(id)` | True if removed. Deletes one observation including its vector and search entry. Older revisions and independent copies remain traceable until deleted individually. |

Rows contain `id, text, subject, entity, key, value, status, event_at, uploaded_at, expires_at, source, supersedes`. Dates use YYYY-MM-DD or an offset-aware ISO timestamp. A date cutoff includes the full UTC day. `at` limits events. `known_at` limits ingestion independently. Omit the latter to use late evidence when reconstructing history.

Input states are `confirmed`, `uncertain`, `negative`, `cancelled` and `obsolete`. Answers include `status, value, subject, as_of, explanation, confidence, source_ids, evidence` and for winners `event_at, superseded_ids`. Only `answered` is a current affirmative value. Handle `cancelled` separately. For `unknown`, `conflict`, `negative`, `uncertain`, `expired` and `ambiguous` do not infer a replacement value. A score of 0.80 represents a supported claim, 0.95 multiple agreeing source labels. Labels may refer to the same underlying source. Scores are heuristic.

Expect `ValueError` for validation, `KeyError` for unavailable IDs and OS/SQLite exceptions for storage failures. Async hosts can call `await asyncio.to_thread(db.ask, question)` as in [the example](../examples/agent.py). Serialize application-level read-modify-write transactions.

## REST

Install `.[web]`. Start `python -m lifesearch web --db memory.sqlite`. The default persistent session exposes reads including history and export. Append `--write` only when required. An empty demo without `--db` accepts writes in memory. Bind and connect to `127.0.0.1`. The default port is 8791. Treat the URL fragment printed by this process as a credential. Never paste it into tickets or use it as a query parameter.

```python
import getpass, json, urllib.request

token = getpass.getpass("Session token (characters following #) ")
request = urllib.request.Request(
    "http://127.0.0.1:8791/v1/search",
    data=json.dumps({"question": "Where are my keys?", "at": "2026-01-15"}).encode(),
    headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
)
with urllib.request.urlopen(request, timeout=5) as response:
    print(json.load(response)["answer"]["status"])
```

Consult [OpenAPI](openapi.json) or authenticated `GET /openapi.json`. `POST /v1/search` returns `answer` and `hits`. `GET /v1/info` advertises language, demo and write status. History, conflicts, sources and export are GET operations. Use POST on `/v1/records` and GET, PATCH or DELETE on `/v1/records/{id}`. An absent bearer yields 401, a forbidden origin or write yields 403, missing IDs return 404 on fetch, oversized bodies 413, wrong media type 415 and validation errors 422. Supply a JSON body with explicit Content-Length up to 64 KiB. Import is available only through the SDK and CLI.

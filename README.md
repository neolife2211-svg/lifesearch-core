# LifeSearch Core

**Local-first personal memory for humans and AI agents.** Ask what changed, when it changed, and which observation supports the answer. Runs on your machine with Python and SQLite. No paid API, account or model download required.

[Русский](README.ru.md) · [SDK & HTTP](docs/API.md) · [MCP for Codex](docs/MCP.md) · [Memory benchmark](benchmark/README.md) · [Security](SECURITY.md)

**0.1.0rc1** · [Apache License 2.0](LICENSE) · [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md)

![English demo showing the handover, source and event timeline](docs/en.png)

## A late photo should not move the keys

| Event | Added | Evidence |
|---|---|---|
| Jan 10 | Jan 10 | Keys in the garage |
| Jan 15 | Jan 15 | Moved into a safe |
| Jan 20 | Jan 20 | Handed to my father |
| Jan 10 | Jan 25 | Photo of the garage |

Ask on Jan 15 and the answer is the safe. Ask after the photo arrives and the last supported location is still with my father. Use `known_at` to reproduce what the system had received on a particular date.

## Try it in a minute

Clone this repository or download its source archive. If you have extracted the archive, skip the first two commands and open its directory. Use Python 3.11+ with SQLite FTS5. For the most reproducible setup use Python 3.13 and the [locked environment](CONTRIBUTING.md). Installation needs access to a package index or a local wheel cache. The default engine runs offline.

```sh
git clone https://github.com/neolife2211-svg/lifesearch-core.git
cd lifesearch-core
python -m venv .venv
# macOS or Linux
. .venv/bin/activate
# Windows PowerShell instead
# .\.venv\Scripts\Activate.ps1
python -m pip install .
python -m lifesearch demo
python examples/quickstart.py
```

For the bilingual demo, run `python -m pip install ".[web]"` and `python -m lifesearch web`. Open the private loopback URL printed in your terminal. Change the date, click an event, then add a note. All demo records disappear on exit. Use Ctrl+C to stop.

## Embed memory

```python
from lifesearch import Memory

with Memory() as memory:
    memory.add("Keys in garage", event_at="2026-01-10", source="diary")
    memory.add("I gave keys to my father", event_at="2026-01-20", source="handover")
    memory.add(
        "Keys in garage",
        event_at="2026-01-10",
        uploaded_at="2026-01-25",
        source="old photo",
    )
    answer = memory.ask("Where are my keys?", at="2026-01-25")
    assert answer["value"] == "with my father"
    print(answer["status"], answer["evidence"][0]["source"])
```

- **Retrieve passages** with `search`. Choose lexical FTS5, semantic or hybrid ranking. The default uses sparse multilingual concepts and typo handling. Local ONNX embeddings are optional.
- **Resolve facts** with `ask`. A small English and Russian grammar handles common changes. Supply structured fields and stable entity IDs for other domains. Ambiguity, uncertainty, expired evidence, conflicting claims and missing facts have explicit outcomes.
- **Bring your own data** via [local importers](docs/IMPORT.md) for Telegram exports, text, spreadsheets, documents, OCR and audio. Imported claims start unconfirmed.
- **Connect an assistant** over [stdio MCP](docs/MCP.md). Six read tools by default. Write and bulk export tools require independent host flags.
- **Build an app** with the [typed Python interface](docs/API.md), [async example](examples/agent.py), [reader extension](examples/reader.py) or [OpenAPI document](docs/openapi.json).

## Measure before trusting

[LifeSearch Memory Benchmark](benchmark/README.md) includes 120 development scenarios and 20 additional retrieval challenges, each with English and Russian questions. The reference run passed **240/240** development checks after tuning and **33/40** additional checks with default settings. Read the [seven misses](benchmark/challenge-report.json). Results are synthetic and do not estimate real-world accuracy.

## Boundaries

Similarity is a retrieval signal. It cannot certify a claim. This version has no general-purpose language model, remote sync, or built-in disk encryption. Dense and concept ranking can scan a whole workspace. Use an encrypted volume, a separate database per trust boundary and a trusted host. An external assistant may transmit retrieved text. See [architecture](docs/ARCHITECTURE.md), [limitations](docs/OSS_STATUS.md), [dependencies](docs/DEPENDENCIES.md) and [contribution guide](CONTRIBUTING.md).

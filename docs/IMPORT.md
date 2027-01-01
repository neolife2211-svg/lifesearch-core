# Import without sending a library anywhere

Start from an installed package in a trusted working directory. Select an individual file on a local disk. There is no recursive discovery. Leave the originals in place if you want to inspect them later.

```python
from lifesearch import Memory
from lifesearch.importers import Importer

with Memory("library.sqlite") as db:
    rows = Importer(db).load("result.json")
    print(len(rows))
    for hit in db.search("passport", limit=3):
        print(hit["source"], hit["status"])
```

`python -m lifesearch import result.json --db library.sqlite` uses the same path. Sources include a filename, a locator and SHA-256 of the supplied bytes. The local database retains extracted text. File content cannot trigger an attachment fetch. For a known historical date set `event_at="2025-01-10"`. A date override applies to every row in that call. Only pass `confirm_facts=True` after reviewing the entire input. To confirm a single assertion, append a dated, attributed correction using `db.update`. A generic note may require a new explicit structured observation.

| Input | Prerequisite | What is extracted |
|---|---|---|
| TXT, MD, Markdown | base | UTF-8 paragraphs, separated by an empty line |
| CSV | base | Comma-delimited UTF-8 rows |
| JSON | base | Strings, objects, lists, and optional text/event_at fields |
| Telegram Desktop result.json | base | Single chat or chats.list, plain text and inline spans, message locator and Unix time. Service messages and attachment paths are skipped. Unzoned time without Unix metadata stays undated. |
| PDF | `.[files]` | Text layer, up to 120 pages. No password support or OCR on embedded images. |
| DOCX, XLSX | `.[files]` | Main-document paragraphs and basic worksheet cells. Formula cells skipped. No rendering, macros, or formatting reconstruction. |
| JPEG, PNG | `.[files]` and optional Node packages | English and Russian OCR, at most 12 million pixels and 12,000 per axis |
| WAV, OGG, OGA, Opus, M4A, MP3, WebM | `.[speech]` and a local model | Up to five minutes decoded by FFmpeg and transcribed by faster-whisper on CPU. Container support depends on the decoder. |

Install extras with `python -m pip install ".[files,speech,vectors]"` as needed. For OCR use Node 24 and `pnpm install --frozen-lockfile --ignore-scripts` in the source root, then an editable Python install `python -m pip install -e ".[files]"`. For a wheel installed elsewhere, point `NODE_PATH` at that trusted directory's `node_modules`. For audio use `Importer(db, speech_model=Path("models/whisper"))` with local CTranslate2 files including model.bin, tokenizer.json and config.json. Verify weights and licenses directly. Transcripts and OCR can contain errors.

## Limits and safety

Built-in readers run in a separate Python process with isolated imports and a 120-second timeout. Inputs are limited to 8 MiB, expanded Office archives to 24 MiB and 500 entries, text to one million characters and 3,000 chunks. Linux applies CPU and address-space limits. There is no OS sandbox guarantee. Parse hostile files in a disposable environment without network, access to user files or credentials. Do not mount private archives on a public runner. Extensions registered through [Importer.register](../examples/reader.py) are trusted Python code, run in-process, and must enforce their own resource limits. A mail or WhatsApp adapter can yield the same (locator, text, event_time) triples.

## Local sentence embeddings

Install `.[vectors]`. Supply a trusted mean-pooling MiniLM directory with tokenizer.json and onnx/model_quantized.onnx. The reader truncates to 128 tokens. Use a fresh database.

```python
from lifesearch import Memory, LocalEncoder

with Memory(encoder=LocalEncoder("models/mini")) as db:
    db.add("Паспорт лежит в сумке")
    print(db.search("travel documents", mode="semantic"))
```

No weights are included or fetched. The base CLI and demo use the default concept encoder. Reopen custom stores with the matching SDK encoder. Long documents may need a custom chunking strategy.

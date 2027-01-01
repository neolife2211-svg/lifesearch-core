# LifeSearch Memory Benchmark

A small, bilingual, synthetic test suite for stateful retrieval. Use the JSONL data and standard-library scorer independently of the Python engine. Every case defines ordered operations, a workspace, English and Russian questions, structured expectations, acceptable values, provenance and an absence check. Each scenario is counted once per language. The two questions share evidence and are correlated.

## Reproduce

From the repository root in an environment installed with `python -m pip install .` or the [locked setup](../CONTRIBUTING.md) run the following.

```sh
python benchmark/run.py --report local.json --save predictions.jsonl --strict
python benchmark/run.py --cases benchmark/challenge.jsonl --report extra.json --baseline benchmark/challenge-report.json
python benchmark/performance.py --size 2500 --repeats 40 --report timing.json
```

An ordinary run prints all misses. `--strict` exits nonzero for any miss. `--baseline` rejects a changed dataset or newly failed (case, language, check) triples, even if another answer improved. Keep reports separate from the reference files. Never fabricate or edit observed results.

| Reference run | EN | RU | Strict total |
|---|---:|---:|---:|
| [Development](report.json), default | 120/120 | 120/120 | 240/240 |
| [Additional retrieval](challenge-report.json), default | 16/20 | 17/20 | 33/40 |
| [Same additional set](local-encoder.json), local MiniLM hybrid | 13/20 | 18/20 | 31/40 |

**Interpretation.** Development data influenced the vocabulary, parser and ranking. Its 104 fact scenarios include structured assertions, special cutoffs and some explicit subject or key selectors. The remaining 16 use top-one passage retrieval. The additional 20 cases were written after tuning and include near matches and paraphrases. They share the authors of the original set and are small. Errors include a library due date and conflicting garden gate passages. No result here measures general assistant accuracy, external adoption or comparative performance against another product.

The MiniLM comparison used local Xenova/paraphrase-multilingual-MiniLM-L12-v2 quantized ONNX with the same hybrid ranking. Use `python benchmark/run.py --cases benchmark/challenge.jsonl --encoder models/mini --report my-dense.json` with [local files](../docs/IMPORT.md). The report records both file hashes concatenated in model then tokenizer order. Different weights and runtimes may change results. The default tests require neither these files nor API access.

## Bring another adapter

Replay each case independently. Use `events` in list order. Operations are `add`, `update` and `delete`. Map local `ref` handles to returned IDs. Updates take `of` and create a new handle. `owner` overrides the case workspace for that operation only. Preserve event and upload time separately. Resolve `ask` with `options` or return the single best `search` passage. The latter uses status `found` with the full text or `unknown` with null. Both language prompts run against the same final state. A question may require supporting evidence even when the answer is withheld.

Output one JSON object per line, for example the following answer to the first case.

```json
{"id":"late-photograph","language":"ru","status":"answered","value":"у отца","sources":["C"],"absent":[],"ms":0.41}
```

`sources` uses the original case handles. `absent` lists handles independently verified invisible to both lookup and export from the queried owner. `ms` is optional. Score with `python -I -S benchmark/run.py --predictions predictions.jsonl --report scored.json`. This path requires only a standard Python installation. The scorer compares exact status, membership in the acceptable value list, exact source handles independent of order and required absence. Missing predictions fail. Duplicate or unexpected keys are rejected. An external adapter self-reports absence, so validate its isolation separately. Per-check counts include cases with no absence requirement.

## Contents and extension

The 13 categories cover temporal reasoning, fact updates, contradictions, attribution, forgotten information, event ordering, entity resolution, multilingual retrieval, negatives, unanswerable questions, privacy and isolation, long-term memory and deletion. Add one independently motivated synthetic story per line with a stable unique ID. Include both languages, plausible distractors and the smallest sufficient proof. Include null in acceptable values for abstention. Use explicit fixed dates. For a larger suite, keep separate development and evaluation shards and run each with `--cases`. No change to the scorer is needed for 1,000 scenarios. Avoid multiplying scenarios by renaming objects.

[Performance](performance.json) is a single Windows Python 3.13 run over 2,500 synthetic passport codes in a temporary SQLite file. Each group discards two warm-ups and measures 40 sequential queries including retrieval and result checks. Percentiles use a sorted sample index rounded down. No concurrent clients or cloud requests were involved. Compare performance on matching hardware and workloads.

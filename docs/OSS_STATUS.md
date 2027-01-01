# LifeSearch Core · release candidate status

Version 0.1.0rc1 · 2027-01-01 · [Apache License 2.0](../LICENSE)

This snapshot records pre-publication tests of the source distribution. For current checks see the repository's Actions tab. The software is intended for local evaluation with synthetic examples first.

| Area | Verified behavior and limits |
|---|---|
| Core | Working local SDK, storage, search modes, optional encoder, provenance, deduplication, corrections, abstention, graph traversal, export and deletion. |
| Temporal behavior | Event and ingestion dates, late evidence, overrides, conflicts, rescheduling and cancellations represented as facts, historical cutoffs, ambiguous entities, negative and uncertain evidence. Extraction uses limited English and Russian rules. |
| Import | Text and Telegram JSON, CSV, Markdown, PDF, DOCX, XLSX, JPEG, PNG and audio. Checked sample documents, local OCR and WAV transcription separately. A short transcript contained a word error. No live messaging account is needed. |
| MCP | Ten tools implemented. Default six read tools. Optional writes and paged export. Local protocol tests include modern and legacy stdio clients. No live external assistant connection was made. |
| Interfaces | Python, CLI, async host example, local REST and [OpenAPI](openapi.json). Built a wheel and installed in a new environment. The contract test compares the generated API specification. |
| Benchmark | 120 development and 20 additional synthetic scenarios. 280 bilingual evaluations. Default scores 240/240 after tuning and 33/40 on the additional retrieval set. The optional encoder scored 31/40 on the latter. [Reports and methodology](../benchmark/README.md). |
| Privacy | Local scopes, logical deletion, untrusted-data labels, size limits, isolation and safe rendering tests. SQLite itself is unencrypted. Separate protected volumes are required for sensitive work. Review staged changes and Git history before each release. |
| Scope | No billing, cloud control plane, private account sync, production configurations, messaging credentials or existing product history. |
| Quality | 45 pytest tests passed on Windows with both Python 3.11.18 and 3.13.7. On 3.13, statement coverage was 98% for engine.py and 84% for the package. Ruff passed. Optional model and browser smoke runs are separate. |
| Demo | Edge checked in two languages, two themes, source, timeline, as-of, note addition, inert markup, and widths of 320, 390, 720 and 1280 pixels. See [English](en.png) and [Russian](ru.png) screenshots. |

## Checks and boundaries

- [Fixed benchmark](../benchmark/report.json) also scored using the independent JSONL path with standard Python and no site packages. [Challenge misses](../benchmark/challenge-report.json) are retained. The development score is not a forecast.
- One local [latency run](../benchmark/performance.json) measured 2,500 records and 40 queries per mode. It is not a concurrency or capacity test. Large hybrid searches currently scan rows.
- The complete Windows 3.13 installation used 63 third-party Python distributions plus this project. The installed third-party inventory and the optional Node dependency tree had no known findings in local pip-audit and pnpm audit checks at review time. The unpublished local package is outside the advisory database. See [dependency review](DEPENDENCIES.md).
- The local test results above exclude hosted CI and Docker. No independent penetration test, certified compliance review, native mobile tests or public usage study is included. Check [security](../SECURITY.md) before use and [roadmap](../ROADMAP.md) before release.

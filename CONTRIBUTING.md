# Contributing to LifeSearch Core

Contributions are welcome under the [Apache License 2.0](LICENSE). By submitting work for inclusion, you confirm that you have the right to contribute it under the project's license. Please use synthetic examples in every issue and pull request.

## Run locally

Use a fresh checkout, Python 3.13 with FTS5, and synthetic inputs. Pin the toolchain for development.

```sh
python -m pip install uv==0.14.0
uv sync --locked --extra web --extra mcp --extra files --extra test --python 3.13
uv run --no-sync ruff check
uv run --no-sync ruff format --check
uv run --no-sync pytest -q --cov=lifesearch --cov-fail-under=80
uv run --no-sync python examples/quickstart.py
uv run --no-sync python benchmark/run.py --strict
uv run --no-sync python benchmark/run.py --cases benchmark/challenge.jsonl --baseline benchmark/challenge-report.json
uv build --wheel
```

Optional browser test on Windows with Edge installed, or on Linux with Playwright Chromium installed in its browser cache, uses `uv run --no-sync --with playwright python tests/browser_flow.py`. Supply `--screenshots` only to regenerate the two synthetic images. Review them visually before staging. OCR and speech smoke tests require separately installed [local assets](docs/IMPORT.md).

## Make a useful change

1. Reproduce the behavior with a small synthetic example. For a wrong answer specify effective time, when the evidence became known, acceptable values and required citations.
2. Keep the change focused. Include tests for adjacent failures such as time zones, disputed observations or identical names. Preserve workspace checks at every entry point.
3. Review both benchmark reports. Explain changes to misses per language. Never silently update a reference score. Keep evaluation cases separate from tuning.
4. Update examples and documentation. For HTTP changes regenerate `docs/openapi.json` with `python -m lifesearch openapi` and save UTF-8 output. Keep permissions conservative.
5. Include only code and data you have the right to contribute. Review staged files, history and image metadata. Never commit user data, local paths, private credentials, generated builds, models, real chats or machine-specific logs.

Good first contributions include synthetic multilingual counterexamples, new trusted local readers, memory-bounded ranking and accessibility improvements. Follow the [community guidelines](CODE_OF_CONDUCT.md). Report sensitive issues [privately](SECURITY.md).

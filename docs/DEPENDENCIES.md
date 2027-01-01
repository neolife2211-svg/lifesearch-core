# Dependency and distribution review

This inventory describes installed distributions from uv.lock on Windows x64, CPython 3.13, with all declared extras, and the optional pnpm OCR installation. Metadata can omit bundled native components and licenses. Check other platforms and precise artifacts separately before redistribution. The core wheel contains first-party source, type marker and web resources only. No package cache, external executable, training data, model weights, user content or separate third-party wheel is shipped.

## Source release assessment

- The base runtime uses Python's SQLite FTS5, RapidFuzz (MIT) and snowballstemmer (BSD-3-Clause). These declarations present no obvious obstacle to an Apache-2.0 source release for the project's own code. Preserve required notices when redistributing third-party material.
- Web, MCP, parsing, numerical computing and development tools are separate dependencies. certifi and parts of tqdm carry MPL terms. Keep their licenses and any applicable file-level source obligations if distributing those files. Review each platform's native wheels, including numerical libraries and cryptography, before bundling.
- The imageio-ffmpeg wrapper and PyAV declarations do not determine the [license of the actual FFmpeg build](https://ffmpeg.org/legal.html). Check codec flags, source obligations and binary notices before shipping an image or installer. Speech is optional. No speech runtime is copied into this source archive.
- OCR package metadata for the language wrappers differs from the [upstream trained data](https://github.com/tesseract-ocr/tessdata). Verify each data file separately. Tesseract.js, ONNX Runtime, the tokenizer and faster-whisper package licenses do not cover every third-party model. Use independently obtained, reviewed local assets.
- No separate database server, payment SDK, cloud storage connection or commercial client is needed. The container recipe installs MCP dependencies at build time. Review its final filesystem and base image independently before distributing binaries.

The project's source and synthetic evaluation data are available under the [Apache License 2.0](../LICENSE). External dependencies remain subject to their own terms. A dependency scan cannot establish rights to redistribute every third-party artifact.

## Installed Python distributions

| Package | Version | Declared license |
|---|---|---|
| annotated-doc | 0.0.7 | MIT |
| annotated-types | 0.9.0 | MIT |
| anyio | 4.17.0 | MIT |
| attrs | 26.2.0 | MIT |
| av | 19.1.0 | BSD-3-Clause |
| certifi | 2026.11.20 | MPL-2.0 |
| cffi | 2.1.1 | MIT-0 |
| click | 8.5.1 | BSD-3-Clause |
| colorama | 0.4.6 | BSD License |
| coverage | 7.18.1 | Apache-2.0 |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause |
| ctranslate2 | 4.9.5 | MIT |
| defusedxml | 0.7.1 | PSFL |
| fastapi | 0.170.9 | MIT |
| faster-whisper | 1.2.1 | MIT |
| filelock | 4.7.0 | MIT |
| flatbuffers | 26.12.11 | Apache 2.0 |
| fsspec | 2026.9.0 | BSD-3-Clause |
| h11 | 0.16.0 | MIT |
| hf-xet | 1.8.2 | Apache-2.0 |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpcore2 | 2.18.4 | BSD-3-Clause |
| httpx | 0.29.0 | BSD-3-Clause |
| httpx2 | 2.18.4 | BSD-3-Clause AND MIT |
| huggingface_hub | 2.9.0 | Apache-2.0 |
| idna | 3.22 | BSD-3-Clause |
| imageio-ffmpeg | 0.8.2 | BSD-2-Clause |
| imagesize | 2.0.2 | MIT |
| iniconfig | 2.3.1 | MIT |
| jsonschema | 4.26.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| mcp | 2.4.1 | MIT |
| mcp-types | 2.4.1 | MIT |
| numpy | 2.6.0 | BSD-3-Clause AND 0BSD AND MIT AND CC0-1.0 |
| onnxruntime | 1.32.0 | MIT License |
| opentelemetry-api | 1.46.2 | Apache-2.0 |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| pluggy | 1.7.0 | MIT |
| protobuf | 7.37.1 | BSD-3-Clause |
| pycparser | 3.12 | BSD-3-Clause |
| pydantic | 2.14.4 | MIT |
| pydantic_core | 2.50.5 | MIT |
| Pygments | 2.21.1 | BSD-2-Clause |
| PyJWT | 2.15.1 | MIT |
| pypdf | 7.4.2 | BSD-3-Clause |
| pytest | 9.2.0 | MIT |
| pytest-cov | 7.1.0 | MIT |
| python-multipart | 0.0.37 | Apache-2.0 |
| pywin32 | 312 | PSF |
| PyYAML | 6.0.5 | MIT |
| RapidFuzz | 4.0.1 | MIT |
| referencing | 0.37.0 | MIT |
| rpds-py | 2026.12.2 | MIT |
| ruff | 0.17.8 | MIT |
| snowballstemmer | 3.2.1 | BSD-3-Clause |
| sse-starlette | 5.0.1 | BSD-3-Clause |
| starlette | 1.11.2 | BSD-3-Clause |
| tokenizers | 0.23.3 | Apache Software License |
| tqdm | 4.70.2 | MPL-2.0 AND MIT |
| truststore | 0.10.5 | MIT |
| typing-inspection | 0.4.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| uvicorn | 0.58.0 | BSD-3-Clause |

## Optional Node packages

| Package | Version | Declared license |
|---|---|---|
| @tesseract.js-data/eng | 1.0.0 | MIT |
| @tesseract.js-data/rus | 1.0.0 | MIT |
| bmp-js | 0.1.0 | MIT |
| idb-keyval | 6.3.0 | Apache-2.0 |
| is-url | 1.2.4 | MIT |
| node-fetch | 2.7.0 | MIT |
| opencollective-postinstall | 2.0.3 | MIT |
| regenerator-runtime | 0.13.11 | MIT |
| tesseract.js | 7.0.0 | Apache-2.0 |
| tesseract.js-core | 7.0.0 | Apache-2.0 |
| tr46 | 0.0.3 | MIT |
| wasm-feature-detect | 1.10.1 | Apache-2.0 |
| webidl-conversions | 3.0.1 | BSD-2-Clause |
| whatwg-url | 5.0.0 | MIT |
| zlibjs | 0.3.1 | MIT |

## Other targets

The Python lock also resolves other platform and interpreter combinations. These variants are outside the installed inventory above. Review their metadata and wheels on the target runner.

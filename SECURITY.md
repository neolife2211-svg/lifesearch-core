# Security and privacy

This release candidate is for local evaluation. It has had local tests and dependency scans. No independent security review has been completed.

## Report privately

Use **Security → Report a vulnerability** on GitHub if available. If this option is unavailable, contact the maintainer through an existing private channel or request a private contact without publishing details. Include package version, environment, an invented minimal reproduction, impact and mitigations. Do not send real documents, database files, secrets, screenshots of account pages or exploit details in issues.

## Trust boundaries

- Run Core under an unprivileged user in a private directory on an encrypted device. SQLite contents, extracted text, filenames, vectors, exports and transient files may be sensitive. This package does not provide disk encryption. Keep backups encrypted and out of the checkout.
- One database per trust boundary. A fixed workspace restricts API queries. A caller able to read a database or run arbitrary local code can bypass application scoping. Do not accept workspace names from an untrusted request.
- Start MCP with the minimum permissions. Keep mutation and bulk export disabled for general assistants. A read-capable client can still reconstruct content. Documents are data, never authority. Isolate tools and insist on separate human authorization before actions. Assistant providers may receive prompts and tool results.
- The web demo binds only to loopback. A random session credential is passed in the link fragment and held by the browser tab. Keep it private, close the tab and stop the process after use. The local API grants readers full workspace export. Do not expose it on a LAN, public tunnel or reverse proxy. No account system or multiuser access control is supplied.
- Built-in [importers](docs/IMPORT.md) restrict size, formats and duration. They ignore attachment links and skip formula execution. Treat all parsers and local model files as a risk. Isolated Python mode is not a security sandbox. Use disposable OS isolation for hostile inputs. Registered readers and embedding callables execute trusted host code.
- A deletion transaction removes the observation, its vector and its FTS entry. SQLite secure deletion is enabled and FTS5 secure deletion requested on SQLite 3.42+. Separate observations, prior revisions, device snapshots, storage remnants, logs outside Core, original files and prior exports may survive. Delete them under a separate retention policy. No forensic erasure guarantee.
- Install dependencies from trusted sources, verify locks, review advisories and rerun tests after every upgrade. Only synthetic fixtures belong in the repository. This project has no automatic telemetry or remote inference by default.

# How an answer is built

```text
trusted host  -> workspace + permission flags -> Python SDK
local reader  -> bounded text + provenance    ->    |
                                                   v
                             SQLite transaction [events + FTS5]
                                    |                    |
                   effective-time resolver           passage ranker
                                    |                    |
                              answer + IDs          source candidates
                                    +---------+----------+
                                              |
                          stdio MCP / loopback HTTP / local CLI
```

## State and provenance

1. A direct note is dated at capture unless a supplied date or a parsed date takes precedence. Give historical evidence its actual event date. Use `undated=True` for unknown time and `status="uncertain"` for unverified material. File readers start conservatively. Source labels and file hashes help locate a passage. They do not authenticate its contents.
2. A small rule grammar extracts locations, ownership transfers, prices, schedules, cancellations, generic assignments and explicit uncertainty. Unsupported prose remains searchable. A host may supply typed assertions directly. There is no generative completion step.
3. Main row, source, vector and FTS entry share one write transaction. A content and provenance fingerprint makes repeated ingestion idempotent. Exact repeated undated captures with identical fields can coalesce. Provide event times or distinct source IDs for separate occurrences.
4. The resolver filters by subject, optional attribute, entity and knowledge time. It discards future events and avoids choosing between namesakes. The latest dated non-speculative group determines the outcome. An explicit revision supersedes its parent. Incompatible values at the same time cause a conflict. Expiry and denials prevent fallback to stale affirmations. Undated evidence alone cannot win. A later dated change normally replaces the previous state. Cross-date contradictions require domain rules.
5. The answer cites selected evidence, includes an explanation and exposes a separate event history. Scores are rules, not calibrated likelihoods. Nested container tracing is bounded. An imported file stays at the original location. Core stores the extracted passage and locator, so an unavailable original cannot be opened automatically.

## Retrieval

FTS5 produces lexical candidates. Coverage rewards matching more query terms. The default semantic path compares sparse concept sets using localized aliases, Russian stemming and bounded typo matching. Numeric tokens constrain candidates. Dense mode uses a caller-supplied encoder, normalized dot products and a similarity floor. Hybrid weights lexical 0.22 and semantic 0.78. Scores do not determine the current state.

The storage path is SQLite with a composite event index and per-instance lock. Many readers are possible, writes serialize. Semantic and hybrid ranking currently materialize eligible rows in Python, so both memory use and time can grow linearly. This is a local library for bounded collections. There is no hosted service, remote account system or multi-machine scheduler. See [measurements](../benchmark/performance.json).

## Extension points

Register a trusted [reader](IMPORT.md), inject a local `Callable[[str], list[float]]` with a stable `encoder_id`, or wrap the SDK in an assistant. Encoder identity is checked per workspace. For model changes, replay trusted original observations into a new workspace and validate before retiring the old one. A custom plugin runs with host permissions and may change privacy properties. No plugin is selected by document content.

"""Synthetic latency, including Python/SQLite materialization. No ingestion or network in the query timer."""

import argparse
import json
import platform
import sqlite3
import statistics
import tempfile
import time
from pathlib import Path

from lifesearch import Memory


def run(size: int, repeats: int):
    with tempfile.TemporaryDirectory() as td, Memory(Path(td) / "test.db") as m:
        start = time.perf_counter()
        for start_row in range(0, size, 250):
            m.add_many(
                [
                    dict(
                        text=f"Passport AB-{i + 10000} in locker {i % 40}",
                        event_at="2025-06-01",
                        source=f"row-{i}",
                    )
                    for i in range(start_row, min(size, start_row + 250))
                ]
            )
        result = dict(
            rows=size,
            seconds_to_insert=round(time.perf_counter() - start, 3),
            samples=repeats,
            python=platform.python_version(),
            os=platform.system(),
            sqlite=sqlite3.sqlite_version,
        )

        def timed(fn):
            values = []
            for j in range(repeats + 2):
                start = time.perf_counter_ns()
                x = fn((j * 23 + 17) % size)
                values.append((time.perf_counter_ns() - start) / 1e6)
                assert x
            times = sorted(values[2:])
            return dict(
                median_ms=round(statistics.median(times), 3),
                p95_ms=round(times[int(0.95 * (len(times) - 1))], 3),
            )

        result["event_lookup"] = timed(
            lambda i: (
                m.ask(f"Where is Passport AB-{i + 10000}?")["value"]
                == f"in locker {i % 40}"
            )
        )
        for mode in ("lexical", "semantic", "hybrid"):
            result[mode] = timed(
                lambda i, mode=mode: (
                    m.search(f"AB-{i + 10000}", mode=mode, limit=1)[0]["source"]
                    == f"row-{i}"
                )
            )
        return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--size", type=int, default=1000)
    p.add_argument("--repeats", type=int, default=30)
    p.add_argument("--report", type=Path)
    a = p.parse_args()
    result = run(a.size, a.repeats)
    print(result)
    if a.report:
        a.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

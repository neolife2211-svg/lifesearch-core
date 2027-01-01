"""Reference adapter + independent JSONL scoring. Only the reference adapter imports LifeSearch."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import statistics
import tempfile
import time
from collections import defaultdict
from pathlib import Path


def reference(case, encoder=None):
    from lifesearch import Memory

    with tempfile.TemporaryDirectory() as td:
        owners = {}
        ids = {}

        def store(owner):
            if owner not in owners:
                owners[owner] = Memory(
                    Path(td) / "test.db", workspace=owner, encoder=encoder
                )
            return owners[owner]

        try:
            db = store(case["workspace"])
            for raw in case["events"]:
                ev = dict(raw)
                op = ev.pop("op")
                dest = store(ev.pop("owner", case["workspace"]))
                if op == "delete":
                    assert dest.delete(ids[ev["of"]])
                    continue
                tag = ev.pop("ref")
                if op == "add":
                    r = dest.add(**ev)
                elif op == "update":
                    r = dest.update(ids[ev.pop("of")], **ev)
                else:
                    raise ValueError("Unknown operation")
                ids[tag] = r["id"]
            index = {v: k for k, v in reversed(list(ids.items()))}
            visible = {i["id"] for i in db.export()}
            absent = []
            for tag, uid in ids.items():
                if uid in visible:
                    continue
                try:
                    db.get(uid)
                except KeyError:
                    absent.append(tag)
            for lang, question in case["question"].items():
                start = time.perf_counter_ns()
                if case["mode"] == "search":
                    hits = db.search(question, limit=1, **case["options"])
                    answer = dict(
                        status="found" if hits else "unknown",
                        value=hits[0]["text"] if hits else None,
                        source_ids=[h["id"] for h in hits],
                    )
                elif case["mode"] == "ask":
                    answer = db.ask(question, **case["options"])
                else:
                    raise ValueError("Invalid benchmark mode")
                elapsed = (time.perf_counter_ns() - start) / 1e6
                yield dict(
                    id=case["id"],
                    language=lang,
                    value=answer["value"],
                    status=answer["status"],
                    sources=[index[x] for x in answer["source_ids"]],
                    absent=absent,
                    ms=round(elapsed, 4),
                )
        finally:
            for db in owners.values():
                db.close()


def score(cases, predictions):
    by_key = {(p["id"], p["language"]): p for p in predictions}
    if len(by_key) != len(predictions):
        raise ValueError("Duplicate prediction")
    metrics = defaultdict(int)
    categories = defaultdict(lambda: dict(passed=0, total=0))
    modes = defaultdict(lambda: dict(passed=0, total=0))
    languages = defaultdict(lambda: dict(passed=0, total=0))
    failures = []
    total = 0
    for case in cases:
        for lang in case["question"]:
            total += 1
            r = by_key.pop((case["id"], lang), {})
            target = case["expected"]
            checks = dict(
                status=r.get("status") == target["status"],
                value="value" in r and r["value"] in case["acceptable"],
                sources="sources" in r
                and sorted(r["sources"]) == sorted(target["sources"]),
                isolation=set(case["checks"]["absent"]).issubset(r.get("absent", [])),
            )
            passed = all(checks.values())
            for key, ok in checks.items():
                metrics[key] += int(ok)
            for row in (
                categories[case["category"]],
                languages[lang],
                modes[case["mode"]],
            ):
                row["total"] += 1
                row["passed"] += int(passed)
            if not passed:
                failures.append(
                    dict(
                        id=case["id"],
                        language=lang,
                        failed=[k for k, v in checks.items() if not v],
                        observed=r,
                    )
                )
    if by_key:
        raise ValueError("Unrecognized predictions")
    ms = sorted(p["ms"] for p in predictions if "ms" in p)
    return dict(
        cases=len(cases),
        total=total,
        passed=total - len(failures),
        strict_accuracy=(total - len(failures)) / total,
        components=dict(metrics),
        modes=dict(modes),
        categories=dict(categories),
        languages=dict(languages),
        query_ms={"p50": statistics.median(ms), "p95": ms[int((len(ms) - 1) * 0.95)]}
        if ms
        else None,
        failures=failures,
    )


def regressions(result, baseline):
    if (result["dataset_sha256"], result["total"]) != (
        baseline["dataset_sha256"],
        baseline["total"],
    ):
        raise ValueError("Dataset changed. Review the baseline separately.")

    def failed(report):
        return {
            (r["id"], r["language"], k) for r in report["failures"] for k in r["failed"]
        }

    return sorted(failed(result) - failed(baseline))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases", type=Path, default=Path(__file__).with_name("cases.jsonl")
    )
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--predictions", type=Path)
    inputs.add_argument(
        "--encoder", type=Path, help="Local MiniLM directory, no downloads"
    )
    parser.add_argument("--save", type=Path)
    parser.add_argument("--report", type=Path)
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument(
        "--strict", action="store_true", help="Fail on any missed answer"
    )
    policy.add_argument(
        "--baseline", type=Path, help="Fail on new failed checks or changed corpus"
    )
    args = parser.parse_args()
    if (
        args.baseline
        and args.report
        and args.report.resolve() == args.baseline.resolve()
    ):
        parser.error("Provide a report path separate from the baseline")
    lines = args.cases.read_text(encoding="utf-8").splitlines()
    cases = list(map(json.loads, lines))
    if any(
        set(c["question"]) != {"en", "ru"}
        or c["expected"]["value"] not in c["acceptable"]
        for c in cases
    ):
        raise ValueError("Provide both questions and consistent acceptable values")
    if len({c["id"] for c in cases}) != len(cases) or not cases:
        raise ValueError("Missing or repeated scenarios")
    model = None
    if args.encoder:
        from lifesearch import LocalEncoder

        model = LocalEncoder(args.encoder)
    if args.predictions:
        predictions = [
            json.loads(s)
            for s in args.predictions.read_text(encoding="utf-8").splitlines()
        ]
    else:
        predictions = [p for case in cases for p in reference(case, model)]
    if args.save:
        args.save.write_text(
            "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in predictions),
            encoding="utf-8",
        )
    result = score(cases, predictions)
    result.update(
        python=platform.python_version(),
        os=platform.system(),
        adapter="external" if args.predictions else "lifesearch-core",
        dataset_sha256=hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest(),
    )
    if model:
        result.update(
            encoder="mean-pool-128", model_and_tokenizer_sha256=model.identity
        )
    if args.report:
        args.report.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(
        result["passed"], "/", result["total"], result["languages"], result["query_ms"]
    )
    for row in result["failures"]:
        print(row["id"], row["language"], ", ".join(row["failed"]))
    if args.baseline:
        changes = regressions(
            result, json.loads(args.baseline.read_text(encoding="utf-8"))
        )
        if changes:
            print("New regressions", changes)
            raise SystemExit(1)
    if args.strict and result["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

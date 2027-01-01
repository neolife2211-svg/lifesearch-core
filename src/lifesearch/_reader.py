"""Bounded subprocess for optional local file formats. No network or tool callbacks."""

import json
import sys
from pathlib import Path

from .importers import MAX_BYTES, bounded, decode


def main():
    if sys.platform == "linux":
        import resource

        memory = 4 * 1024**3 if sys.argv[2] else 1536 * 1024**2
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_CPU, (90, 90))
    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Too large")
    result = bounded(
        decode(raw, sys.argv[1], Path(sys.argv[2]) if sys.argv[2] else None)
    )
    sys.stdout.buffer.write(json.dumps(result).encode())


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit(2) from None

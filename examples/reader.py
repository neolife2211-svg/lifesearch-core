"""Extend with a trusted host-side reader. No plugins are loaded from imports."""

from pathlib import Path
from tempfile import TemporaryDirectory

from lifesearch import Memory
from lifesearch.importers import Importer


def journal(data: bytes):
    for n, line in enumerate(data.decode("utf-8").splitlines(), 1):
        when, body = line.split("|", 1)
        yield f"line/{n}", body, when


with TemporaryDirectory() as d, Memory() as m:
    f = Path(d) / "synthetic.journal"
    f.write_text("2025-11-26|Book in cabinet", encoding="utf-8")
    reader = Importer(m)
    reader.register(".journal", journal)
    reader.load(f)
    print(m.ask("Book")["status"])  # uncertain until the host confirms evidence

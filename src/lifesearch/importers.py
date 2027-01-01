"""Local imports. Only explicitly passed files are opened. No paths from messages are followed."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from pathlib import Path

from .engine import Memory, Record
from .facts import clean

MAX_BYTES = 8 * 1024**2
MAX_EXPANDED = 24 * 1024**2
MAX_CHARS = 1_000_000
MAX_ITEMS = 3000
Part = tuple[str, str, str | None]
Reader = Callable[[bytes], Iterable[Part]]


def documents(raw: bytes) -> Iterable[Part]:
    data = json.loads(raw.decode("utf-8-sig"))
    if isinstance(data, dict) and ("chats" in data or "messages" in data):
        chats = data.get("chats", {}).get("list", [data])
        for i, chat in enumerate(chats):
            for j, m in enumerate(chat.get("messages", [])):
                if m.get("type", "message") != "message":
                    continue
                t = m.get("text", "")
                if isinstance(t, list):
                    t = "".join(
                        p.get("text", "") if isinstance(p, dict) else p for p in t
                    )
                if not t.strip():
                    continue
                date = m.get("date_unixtime")
                time = (
                    datetime.fromtimestamp(int(date), timezone.utc).isoformat()
                    if date is not None
                    else m.get("date")
                )
                if (
                    time
                    and len(time) > 10
                    and not (time.endswith("Z") or "+" in time[10:] or "-" in time[10:])
                ):
                    time = None
                yield f"chat/{i}/message/{m.get('id', j)}", t, time
        return
    for i, x in enumerate(data if isinstance(data, list) else [data]):
        if isinstance(x, str):
            yield str(i), x, None
        elif isinstance(x, dict) and isinstance(x.get("text"), str):
            yield str(i), x["text"], x.get("event_at")
        else:
            yield str(i), json.dumps(x, ensure_ascii=False), None


def office(raw: bytes, kind: str) -> Iterable[Part]:
    from defusedxml.ElementTree import fromstring

    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files = z.infolist()
        if (
            len(files) > 500
            or sum(f.file_size for f in files) > MAX_EXPANDED
            or len(set(z.namelist())) != len(files)
        ):
            raise ValueError("Oversized or ambiguous Office archive")
        if any(
            f.flag_bits & 1
            or f.filename.lower().endswith((".bin", ".exe"))
            or ".." in Path(f.filename).parts
            for f in files
        ):
            raise ValueError("Encrypted or active Office content is unsupported")

        def xml(path):
            return fromstring(z.read(path), forbid_dtd=True)

        if kind == ".docx":
            for n, p in enumerate(xml("word/document.xml").findall(".//{*}p"), 1):
                yield (
                    f"paragraph/{n}",
                    "".join(el.text or "" for el in p.findall(".//{*}t")),
                    None,
                )
        else:
            strings = []
            if "xl/sharedStrings.xml" in z.namelist():
                strings = ["".join(s.itertext()) for s in xml("xl/sharedStrings.xml")]
            for sheet in sorted(
                s
                for s in z.namelist()
                if s.startswith("xl/worksheets/sheet") and s.endswith(".xml")
            ):
                for n, row in enumerate(xml(sheet).findall(".//{*}row"), 1):
                    values = []
                    for c in row.findall("{*}c"):
                        if c.find("{*}f") is not None:
                            continue
                        v = c.findtext("{*}v") or ""
                        if c.get("t") == "s":
                            v = strings[int(v)]
                        elif c.get("t") == "inlineStr":
                            v = "".join(c.itertext())
                        values.append(v)
                    yield (
                        f"{Path(sheet).stem}/row/{row.get('r', n)}",
                        " | ".join(values),
                        None,
                    )


def decode(raw: bytes, ext: str, model: Path | None) -> Iterable[Part]:
    if ext in {".txt", ".md", ".markdown"}:
        for i, p in enumerate(raw.decode("utf-8-sig").split("\n\n"), 1):
            yield f"block/{i}", p, None
    elif ext == ".json":
        yield from documents(raw)
    elif ext == ".csv":
        for i, row in enumerate(csv.reader(io.StringIO(raw.decode("utf-8-sig"))), 1):
            yield f"row/{i}", " | ".join(row), None
    elif ext in {".xlsx", ".docx"}:
        yield from office(raw, ext)
    elif ext == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(io.BytesIO(raw))
        if pdf.is_encrypted or len(pdf.pages) > 120:
            raise ValueError("PDF is encrypted or too long")
        for i, page in enumerate(pdf.pages, 1):
            yield f"page/{i}", (page.extract_text() or ""), None
    elif ext in {".jpg", ".jpeg", ".png"}:
        import imagesize

        magic = b"\x89PNG\r\n\x1a\n" if ext == ".png" else b"\xff\xd8\xff"
        if not raw.startswith(magic):
            raise ValueError("Image format mismatch")
        width, height = imagesize.get(io.BytesIO(raw))
        if (
            min(width, height) <= 0
            or max(width, height) > 12000
            or width * height > 12_000_000
        ):
            raise ValueError("Invalid image dimensions")
        child = subprocess.run(
            ["node", str(Path(__file__).with_name("ocr.cjs")), "fast"],
            input=raw,
            timeout=60,
            capture_output=True,
            check=True,
        )
        yield "ocr", child.stdout.decode(), None
    elif ext in {".wav", ".ogg", ".oga", ".opus", ".m4a", ".mp3", ".webm"}:
        if model is None or not all(
            (model / n).is_file()
            for n in ("model.bin", "tokenizer.json", "config.json")
        ):
            raise ValueError("Supply a local Whisper model directory")
        import imageio_ffmpeg
        import numpy as np
        from faster_whisper import WhisperModel

        pcm = subprocess.run(
            [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "pipe",
                "-i",
                "pipe:0",
                "-t",
                "301",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-f",
                "f32le",
                "pipe:1",
            ],
            input=raw,
            capture_output=True,
            timeout=25,
            check=True,
        ).stdout
        if not pcm or len(pcm) > 300 * 16000 * 4:
            raise ValueError("Audio must be at most five minutes")
        engine = WhisperModel(
            str(model),
            device="cpu",
            compute_type="int8",
            local_files_only=True,
            cpu_threads=2,
        )
        segments, _ = engine.transcribe(
            np.frombuffer(pcm, dtype=np.float32),
            condition_on_previous_text=False,
            beam_size=4,
            vad_filter=True,
        )
        for seg in segments:
            yield f"seconds/{seg.start:.2f}-{seg.end:.2f}", seg.text.strip(), None
    else:
        raise ValueError("Unsupported file extension")


def bounded(parts: Iterable[Part]) -> list[Part]:
    result = []
    length = 0
    for n, (label, text, date) in enumerate(parts):
        length += len(text)
        if n >= MAX_ITEMS or length > MAX_CHARS:
            raise ValueError("Too many import items or characters")
        if not text.strip():
            continue
        for offset in range(0, len(text), 12000):
            chunk = text[offset : offset + 12000].strip()
            if chunk:
                result.append(
                    (clean(label, 120) + f"@{offset}", clean(chunk, 12000), date)
                )
        if len(result) > MAX_ITEMS:
            raise ValueError("Too many chunks")
    if not result:
        raise ValueError("No readable content")
    return result


class Importer:
    """Trusted code registers readers. File contents cannot select an executable."""

    def __init__(self, memory: Memory, *, speech_model: Path | None = None):
        self.memory = memory
        self.speech_model = speech_model
        self.readers: dict[str, Reader] = {}

    def register(self, suffix: str, reader: Reader) -> None:
        if not suffix.startswith(".") or not callable(reader):
            raise ValueError("Provide a suffix and a reader")
        self.readers[suffix.lower()] = reader

    def load(
        self,
        path: str | Path,
        *,
        confirm_facts: bool = False,
        event_at: str | None = None,
    ) -> list[Record]:
        p = Path(path)
        if p.is_symlink() or not p.is_file():
            raise ValueError("Select one regular file")
        with p.open("rb") as f:
            raw = f.read(MAX_BYTES + 1)
        if not 0 < len(raw) <= MAX_BYTES:
            raise ValueError("Choose a nonempty file up to 8 MiB")
        ext = p.suffix.lower()
        if ext in self.readers:
            parts = bounded(self.readers[ext](raw))
        else:
            # One process per file. Pass bytes, never document-provided paths or arguments.
            cmd = [
                sys.executable,
                "-I",
                "-m",
                "lifesearch._reader",
                ext,
                str(self.speech_model or ""),
            ]
            env = {
                k: v
                for k, v in os.environ.items()
                if k.upper()
                in {
                    "PATH",
                    "SYSTEMROOT",
                    "WINDIR",
                    "TEMP",
                    "TMP",
                    "HOME",
                    "USERPROFILE",
                    "LOCALAPPDATA",
                    "LANG",
                    "NODE_PATH",
                }
            }
            env.update(HF_HUB_OFFLINE="1", PYTHONUTF8="1", PYTHONNOUSERSITE="1")
            try:
                reply = subprocess.run(
                    cmd,
                    input=raw,
                    capture_output=True,
                    timeout=120,
                    env=env,
                    check=False,
                )
            except subprocess.TimeoutExpired as e:
                raise ValueError("Reader timed out") from e
            if reply.returncode != 0:
                raise ValueError(
                    "Unreadable, unsupported or oversized input. Check optional dependencies and local models."
                )
            parts = json.loads(reply.stdout)
        digest = hashlib.sha256(raw).hexdigest()
        records = [
            dict(
                text=t,
                source=f"{p.name}#{loc} sha256={digest}",
                event_at=event_at or date,
                undated=True,
                status=None if confirm_facts else "uncertain",
            )
            for loc, t, date in parts
        ]
        return self.memory.add_many(records)

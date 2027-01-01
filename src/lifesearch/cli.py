"""The default demo never opens a personal library."""

import argparse
import json
from pathlib import Path

from . import Memory
from .demo import seed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["demo", "web", "ask", "add", "import", "export", "openapi"]
    )
    parser.add_argument("text", nargs="?")
    parser.add_argument("--db", type=Path)
    parser.add_argument("--workspace", default="default")
    parser.add_argument("--at")
    parser.add_argument("--lang", choices=("en", "ru"), default="en")
    parser.add_argument("--port", type=int, default=8791)
    parser.add_argument("--speech-model", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.command not in ("web", "demo", "openapi") and not args.db:
        parser.error("--db is required")
    if args.command in ("add", "ask", "import") and not args.text:
        parser.error("Provide text or a file")
    with Memory(
        ":memory:" if args.command in ("demo", "openapi") else args.db or ":memory:",
        workspace=args.workspace,
    ) as mem:
        if args.command == "demo" or (args.command == "web" and not args.db):
            seed(mem, args.lang)
        if args.command in ("web", "openapi"):
            import secrets

            from .web import create_app

            token = secrets.token_urlsafe(32)
            app = create_app(
                mem,
                token,
                write=args.write or not args.db,
                demo=not args.db,
                lang=args.lang,
                port=args.port,
            )
            if args.command == "openapi":
                print(json.dumps(app.openapi(), indent=2, ensure_ascii=False))
                return
            import uvicorn

            print(f"Open http://127.0.0.1:{args.port}/#{token}", flush=True)
            uvicorn.run(
                app,
                host="127.0.0.1",
                port=args.port,
                access_log=False,
                proxy_headers=False,
                ws="none",
            )
            return
        if args.command == "import":
            from .importers import Importer

            result = {
                "imported": len(
                    Importer(mem, speech_model=args.speech_model).load(args.text)
                )
            }
        elif args.command == "add":
            result = mem.add(args.text, event_at=args.at)
        elif args.command == "export":
            result = mem.export()
        else:
            result = mem.ask(
                args.text
                or ("Где мои ключи?" if args.lang == "ru" else "Where are my keys?"),
                at=args.at,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

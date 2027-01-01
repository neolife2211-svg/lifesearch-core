"""Loopback HTTP surface. Workspace and write policy are selected by the host."""

import secrets
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from . import Memory, __version__

UI = Path(__file__).with_name("ui")
auth = HTTPBearer(auto_error=False)


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Question(Body):
    question: str = Field(min_length=1, max_length=500)
    subject: str | None = None
    key: str | None = None
    entity_id: str | None = None
    at: str | None = None
    known_at: str | None = None
    mode: Literal["lexical", "semantic", "hybrid"] = "hybrid"


class Add(Body):
    text: str = Field(min_length=1, max_length=16000)
    source: str = "manual"
    subject: str | None = None
    key: str | None = None
    value: str | None = None
    entity_id: str | None = None
    event_at: str | None = None
    expires_at: str | None = None
    status: str | None = None
    undated: bool = False


class Change(Body):
    value: str
    event_at: str | None = None
    source: str = "correction"


def create_app(
    memory: Memory,
    token: str,
    *,
    write: bool = False,
    demo: bool = False,
    lang: str = "en",
    port: int = 8791,
) -> FastAPI:
    if len(token) < 32 or not token.isascii():
        raise ValueError("Provide at least 32 random ASCII characters")
    if demo and not write:
        raise ValueError("Demo needs a disposable writable store")
    api = FastAPI(
        title="LifeSearch Core",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    origin = f"127.0.0.1:{port}"

    @api.middleware("http")
    async def guard(req: Request, call_next):
        if (
            req.headers.get("host") != origin
            or req.headers.get("origin", "http://" + origin) != "http://" + origin
        ):
            return Response(status_code=403)
        if req.method in {"POST", "PUT", "PATCH"}:
            size = req.headers.get("content-length", "")
            if (
                not size.isdigit()
                or len(size) > 6
                or int(size) > 65536
                or "transfer-encoding" in req.headers
            ):
                return Response(status_code=413)
            if req.headers.get("content-type", "").split(";")[0] != "application/json":
                return Response(status_code=415)
        res = await call_next(req)
        res.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'",
            }
        )
        return res

    @api.exception_handler(RequestValidationError)
    @api.exception_handler(ValueError)
    @api.exception_handler(KeyError)
    def invalid(req, exc):
        return JSONResponse(
            {"error": "Unavailable record or invalid input"},
            status_code=404 if isinstance(exc, KeyError) else 422,
        )

    def verify(creds: HTTPAuthorizationCredentials | None = Security(auth)):
        if not creds or not secrets.compare_digest(
            creds.credentials.encode(), token.encode()
        ):
            raise HTTPException(401, "Local authorization required")

    def change(creds: HTTPAuthorizationCredentials | None = Security(auth)):
        verify(creds)
        if not write:
            raise HTTPException(403, "Read only")

    read = [Security(verify)]
    edit = [Security(change)]

    @api.get("/", include_in_schema=False)
    def page():
        return FileResponse(UI / "index.html")

    @api.get("/ui/{name}", include_in_schema=False)
    def asset(name: str):
        if name not in ("app.js", "app.css"):
            raise HTTPException(404)
        return FileResponse(
            UI / name,
            media_type="text/javascript" if name.endswith("js") else "text/css",
        )

    @api.get("/openapi.json", include_in_schema=False, dependencies=read)
    def spec():
        return api.openapi()

    @api.get("/v1/info", dependencies=read)
    def info():
        return dict(demo=demo, lang=lang, write=write)

    @api.post("/v1/search", dependencies=read)
    def search(data: Question):
        answer = memory.ask(**data.model_dump(exclude={"mode"}))
        return dict(
            answer=answer,
            hits=memory.search(
                data.question,
                mode=data.mode,
                at=data.at,
                known_at=data.known_at,
                limit=8,
            ),
        )

    @api.get("/v1/history", dependencies=read)
    def history(
        subject: str,
        entity_id: str | None = None,
        key: str | None = None,
        at: str | None = None,
        known_at: str | None = None,
    ):
        return memory.history(
            subject, entity_id=entity_id, key=key, at=at, known_at=known_at
        )

    @api.get("/v1/sources", dependencies=read)
    def sources(ids: list[str] = Query(max_length=20)):
        return memory.sources(ids)

    @api.get("/v1/conflicts", dependencies=read)
    def conflicts(at: str | None = None):
        return memory.find_conflicts(at=at)

    @api.get("/v1/export", dependencies=read)
    def export():
        return memory.export()

    @api.get("/v1/records/{id}", dependencies=read)
    def get(id: str):
        return memory.get(id)

    @api.post("/v1/records", dependencies=edit, status_code=201)
    def add(data: Add):
        return memory.add(**data.model_dump())

    @api.patch("/v1/records/{id}", dependencies=edit)
    def update(id: str, data: Change):
        return memory.update(id, **data.model_dump())

    @api.delete("/v1/records/{id}", dependencies=edit)
    def delete(id: str):
        return {"deleted": memory.delete(id)}

    return api

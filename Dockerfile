FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv
WORKDIR /opt/core
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src/ src/
RUN uv sync --locked --extra mcp --no-dev --no-editable --no-cache

FROM python:3.13-slim
WORKDIR /opt/core
COPY LICENSE ./
COPY --from=build /opt/core/.venv .venv
RUN mkdir /data && chown 10001:10001 /data && chmod 700 /data
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 HOME=/tmp
USER 10001:10001
ENTRYPOINT ["/opt/core/.venv/bin/lifesearch-mcp"]
CMD ["--db", "/data/memory.sqlite"]

# Theo: the web app and its study agent in one image. The library (data/theology.db and
# data/vectors/) lives on a volume mounted at /data; see deploy/README.md.

FROM node:20-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.8.17 /uv /uvx /usr/local/bin/
ENV UV_PROJECT_ENVIRONMENT=/app/.venv \
    UV_FROZEN=1 \
    UV_NO_SYNC=1 \
    UV_COMPILE_BYTECODE=1 \
    FASTEMBED_CACHE_PATH=/opt/fastembed \
    ST_DATA=/data \
    PYTHONUNBUFFERED=1
WORKDIR /app

# dependencies first, so code changes don't reinstall them
COPY pyproject.toml uv.lock ./
RUN uv sync --no-dev --no-install-project
COPY src/ src/
COPY study/ study/
COPY catalog.yaml README.md ./
COPY sources/ sources/
COPY data/corrections.yaml data/loci.yaml data/
RUN uv sync --no-dev
COPY --from=web /web/dist web/dist

# the query embedding model, so the first search doesn't download it
RUN uv run python -c "from st.index.vectors import _model; _model()"

# Writable places live on the data volume: saved conversations, the improvement log, and
# Claude Code's own session files (so conversations can be continued after a restart).
RUN useradd --create-home --uid 1000 theo \
 && ln -s /data/conversations /app/conversations \
 && ln -s /data/improvements /app/improvements \
 && ln -s /data/claude /home/theo/.claude \
 && chown -R theo /app/study /opt/fastembed
USER theo
ENV HOME=/home/theo
EXPOSE 8000
CMD ["sh", "-c", "mkdir -p /data/conversations /data/improvements /data/claude && exec uv run theo serve --host 0.0.0.0 --port 8000"]

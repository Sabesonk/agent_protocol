FROM python:3.12-slim

WORKDIR /app

# Build deps: gcc for compiled extensions, libpq-dev for psycopg, curl for healthcheck
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv (fast Python package manager)
RUN pip install --no-cache-dir uv

# Copy manifest first — allows Docker layer cache to skip install when only app code changes
COPY pyproject.toml .

# Install production deps (no dev extras)
RUN uv venv && uv sync --no-dev

# Copy application code
COPY graphs/ graphs/
COPY mcp_server/ mcp_server/
COPY server/ server/
COPY aegra.json .
COPY langgraph.json .

EXPOSE 2026

# Assert OPENAI_BASE_URL at startup (NFR-1, §7): prevents silent embed-model egress.
# Run DB migrations (idempotent) then start the server.
CMD ["/bin/sh", "-c", "\
  [ -n \"$OPENAI_BASE_URL\" ] || { echo 'FATAL: OPENAI_BASE_URL must be set (NFR-1)' >&2; exit 1; }; \
  .venv/bin/aegra db upgrade && \
  exec .venv/bin/aegra dev --port 2026 --no-reload"]

FROM python:3.12-slim

WORKDIR /app

# netcat for the Docker healthcheck (nc -z localhost 8000)
RUN apt-get update \
    && apt-get install -y --no-install-recommends netcat-openbsd \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

COPY pyproject.toml .
RUN uv venv && uv sync --no-dev

COPY mcp_server/ mcp_server/

EXPOSE 8000

CMD [".venv/bin/python", "mcp_server/math_server.py"]

# AI Agent Context — CR1: Self-Hosted Agent-Protocol Runtime

This file provides technical context specifically for AI coding agents working on this project.
Keep it **purely operational** — run/build/test commands only. No status updates or progress notes.

---

## Directory Map

```
experiment/
├── pyproject.toml           # uv project; pins all deps (Python 3.11+)
├── .env.example             # copy to .env; model creds + OPENAI_BASE_URL
├── graphs/                  # three co-hosted build styles
│   ├── chat_stategraph.py   # (a) raw StateGraph → exports `graph`
│   ├── react_agent.py       # (b) create_agent + tool → exports `graph`
│   └── configurable_deep_agent.py  # (c) factory → exports `make_graph(config)`
├── mcp_server/
│   └── math_server.py       # FastMCP add/multiply at :8000/mcp
├── server/
│   └── option_d_app.py      # Option D fallback FastAPI app (activated if U007 fails)
├── scripts/                 # SDK management scripts + parity checks
├── ui/                      # agent-chat-ui, deep-agents-ui, agent-inbox, design-console
├── tests/                   # pytest unit + integration tests
│   └── test_scaffold.py
└── e2e/                     # Playwright E2E tests
```

---

## Python Environment

```bash
# Create virtual environment and install all dependencies
uv venv
uv sync --extra dev

# Alternative (pip)
pip install -e ".[dev]"
```

---

## Backend (Python — runs from project root, no backend/ subdirectory)

- **Language:** Python 3.11+, langgraph, langchain, deepagents, FastAPI
- **Run Aegra runtime:** `aegra start --manifest aegra.json` (port 2026)
- **Run Option D fallback:** `uvicorn server.option_d_app:app --port 2026 --reload`
- **Run MCP server:** `python -m mcp_server.math_server` (port 8000)
- **Run tests (Layer 1 — no Docker):** `pytest tests/ -q`
- **Run all tests with coverage:** `pytest tests/ -v`
- **Dependency smoke:** `uv sync --extra dev && python -m pytest tests/test_scaffold.py -q`

---

## Frontend

- **Design Console:** `ui/design-console/` (Next.js + @langchain/langgraph-sdk)
  - Install: `(cd ui/design-console && pnpm install)`
  - Dev server: `(cd ui/design-console && pnpm dev)` (default port 3000)
  - Tests: `(cd ui/design-console && pnpm test)`

- **agent-chat-ui:**
  - Config: `NEXT_PUBLIC_API_URL=http://localhost:2026` (no LangSmith key)
  - Run: `(cd ui/agent-chat-ui && pnpm dev)`

---

## Docker

- **Start all services (dev):** `docker compose up -d`
- **Stop all services:** `docker compose down`
- **Full test stack (Layer 2 — API integration):** `bash scripts/test-api.sh`
- **Full test stack (Layer 3 — E2E):** `bash scripts/test-e2e.sh`
- **Interactive E2E session:** `bash scripts/test-e2e.sh --up` → Playwright MCP at http://localhost:5174

---

## Key Conventions

- Graph code MUST NOT embed `checkpointer` or `store` — the runtime injects them.
- MCP client transport: server uses `"streamable-http"` (hyphen); adapter config uses `"http"` (no hyphen).
- MCP URL must end in `/mcp` (e.g. `http://mcp:8000/mcp`).
- `deepagents.create_deep_agent` prompt param is `system_prompt` (NOT `instructions`).
- Subagents must be baked into dicts at build time (deepagents #569 mitigation).
- Runtime port: **2026**; MCP port: **8000**; no `LANGSMITH_API_KEY` / `LANGGRAPH_CLOUD_LICENSE_KEY`.

---

## Smoke checks (fast, no Docker)

```bash
# Verify create_deep_agent signature accepts system_prompt
python scripts/verify_signature.py

# Standalone deep-agent smoke (InMemorySaver — no Postgres/Redis)
python scripts/smoke_deep_agent.py
```

# Orion Substrate-B Runtime — Experiment Plan (Option B spike)

> Status: buildable PROTOTYPE PLAN (not the implementation). Target: validate **Option B** from
> [`../registry_changes/architecture/05-runtime-build-options.md`](../registry_changes/architecture/05-runtime-build-options.md).
> Date: 2026-06-18. All wiring below is checked against the verified-research APIs (see [Sources](#sources)).

## Goal

Stand up a **runnable, fully self-hosted (air-gappable, OSS-only) Agent-Protocol runtime** on the MIT
`langgraph` engine, using the **Apache-2.0 [Aegra](https://github.com/aegra/aegra)** server for the
Assistants / Threads / Runs / Store / streaming / interrupt-HITL surface (Option B). If Aegra's endpoint
parity proves insufficient, fall back to a **minimal custom FastAPI server (Option D)** — same engine, you
own the protocol layer.

**What it proves**

1. A self-hosted Agent-Protocol server runs on **Postgres + Redis** with **no LangSmith, no license key,
   no phone-home** (durable graph state, zero external egress).
2. **Three build styles co-host in ONE runtime** via one manifest: (a) raw `StateGraph` chat,
   (b) LangChain `create_agent` + a tool, (c) deepagents `create_deep_agent` deep agent (subagents,
   planning, virtual FS).
3. A **sample MCP server** (FastMCP) feeds tools into a **configurable deep agent** whose
   prompt/model/tools/subagents come from **per-assistant config** — many assistants over one deep graph.
4. A **UI** (`agent-chat-ui`) drives run/test/stream against the self-hosted server, with notes on
   `deep-agents-ui` and `agent-inbox` for the deep-agent and HITL surfaces.
5. **Management functions**: create/configure assistants (config snapshots), list threads + runs, stream a
   run, interrupt + resume (HITL), register/deploy a graph, basic observability.
6. A custom **deep-agent design console** authors the **entire** deep agent from the UI — name, model,
   system prompt, MCP tools, and **subagents (each with its own prompt / model / tools)** — persists it as an
   assistant config snapshot, then runs it. This is the OSS, self-hosted **seed of LangSmith Fleet** (which is
   proprietary; no OSS equivalent — see `../registry_changes/architecture/05-runtime-build-options.md`).
7. Both run modes: **stateless one-shot runs** (`runs.wait(None, …)`) *and* durable **threads**.

**Out of scope** (later phases): authentication, multi-tenancy, A2A federation, RemoteGraph,
webhooks/rate-limiting, production hardening (TLS, secrets, HA, backups), and the **full LangSmith-Fleet
product** (templates, model/tool catalogs, multi-agent fleet management, eval, polished versioning UI) — the
spike includes only a **minimal design console** that proves full deep-agent authoring from the UI.

---

## Architecture

```mermaid
flowchart LR
  subgraph UI["UI layer (MIT, Next.js)"]
    ACU["agent-chat-ui<br/>run / test / stream"]
    DAU["deep-agents-ui<br/>plan / files / subagents"]
    INB["agent-inbox<br/>HITL approve / edit"]
  end

  subgraph SRV["Agent-Protocol server (Aegra, Apache-2.0)"]
    API["REST: Assistants / Threads / Runs / Store<br/>+ 7 SSE stream modes + interrupt-resume"]
    ENG["langgraph engine (MIT)"]
    subgraph GRAPHS["graphs co-hosted via one manifest"]
      G1["chat<br/>raw StateGraph"]
      G2["agent<br/>create_agent + tool"]
      G3["deep<br/>create_deep_agent (factory)"]
    end
  end

  MCP["sample MCP server<br/>FastMCP /mcp (streamable-http)"]

  PG[("Postgres<br/>checkpoints + store (pgvector)")]
  RDS[("Redis<br/>run queue + stream pub-sub")]

  ACU -->|"langgraph-sdk @ :2026"| API
  DAU -->|"settings dialog @ :2026"| API
  INB -->|"settings dialog @ :2026"| API
  API --> ENG
  ENG --> G1 & G2 & G3
  G3 -->|"MultiServerMCPClient.get_tools()"| MCP
  API -->|"checkpointer + store inject"| PG
  API -->|"streaming + queue"| RDS

  classDef existing fill:#d5e8d4,stroke:#2d6a2d,color:#000;
  classDef added fill:#dae8fc,stroke:#1f5fb0,color:#000;
  class PG,RDS existing;
  class SRV,API,ENG,GRAPHS,G1,G2,G3,MCP,ACU,DAU,INB added;
```

Green = existing on-prem infra (Postgres, Redis — MinIO available but unused in this spike).
Blue = added by the spike.

---

## Directory layout

```text
experiment/
├── README.md                       # this plan
├── pyproject.toml                  # uv project; pins deepagents/langgraph/mcp deps
├── .env.example                    # model creds / OPENAI_BASE_URL (air-gap) ; NO langsmith key
├── docker-compose.yml              # postgres + redis + runtime + mcp + ui (all OSS images)
├── aegra.json                      # Aegra manifest: graph_id -> import path (Option B)
├── langgraph.json                  # equivalent manifest (Option D fallback / langgraph dev)
├── graphs/
│   ├── __init__.py
│   ├── chat_stategraph.py          # (a) raw LangGraph StateGraph -> `graph`
│   ├── react_agent.py              # (b) LangChain create_agent + a tool -> `graph`
│   └── configurable_deep_agent.py  # (c) deepagents factory -> `make_graph(config)`
├── mcp_server/
│   └── math_server.py              # FastMCP server: add/multiply tools at http://mcp:8000/mcp
├── server_d/                       # Option D fallback ONLY (built if Aegra parity insufficient)
│   ├── app.py                      # minimal FastAPI Agent-Protocol server on the MIT engine
│   └── store.py                    # Postgres-backed assistants/threads/runs tables
├── scripts/
│   ├── verify_signature.py         # asserts create_deep_agent signature (system_prompt, not instructions)
│   ├── smoke_deep_agent.py         # standalone deep-agent smoke test (InMemorySaver)
│   ├── create_assistants.py        # seeds per-assistant config snapshots over `deep`
│   └── drive_run.py                # langgraph-sdk: create thread, stream run, resume after interrupt
└── ui/
    ├── agent-chat-ui.env           # NEXT_PUBLIC_API_URL=http://localhost:2026 ; ASSISTANT_ID=chat
    └── design-console/             # (g) custom fleets-like deep-agent builder (Next.js + @langchain/langgraph-sdk)
        ├── lib/deepAgentConfig.ts  # DeepAgentConfig schema = the config.configurable contract
        └── app/page.tsx            # form: name/model/prompt/MCP-tools/subagents[] -> assistants.create
```

---

## Components

### (a) Runtime server — Aegra (primary) / custom FastAPI (Option D fallback)

**Primary: Aegra (Apache-2.0).** FastAPI + the LangGraph engine, persisting to Postgres (checkpoints +
store via pgvector) and coordinating runs over Redis. Wire-compatible with the official `langgraph-sdk`,
so `agent-chat-ui` / `deep-agents-ui` / `agent-inbox` connect unmodified. **No license key, no phone-home,
no LangSmith.** Listens on **port 2026**; OpenAPI at `http://localhost:2026/docs`. Graphs are registered in
`aegra.json` (same `module:variable` convention as `langgraph.json`).

Run it (canonical, provisions Postgres + Redis):

```bash
git clone https://github.com/aegra/aegra.git && cd aegra
cp .env.example .env          # set model creds; for air-gap set OPENAI_BASE_URL -> local endpoint
docker compose up             # Postgres + Redis + server on :2026 ; docs at /docs
```

**Decision trigger → fall back to Option D** if any of these fail during M3–M4:

- Aegra's **Assistants** surface cannot store/version per-assistant **config snapshots** (`config.configurable`).
- **Runs streaming** (`messages`/`values` SSE) or **interrupt + resume** (`Command(resume=...)`) is missing
  or wire-incompatible with `langgraph-sdk` (the UIs assume LangGraph-server-style routes).
- The graph **factory** form (`module:make_graph` reading `config["configurable"]`) is not honored.

If triggered, build `server_d/app.py`: a thin FastAPI app on the MIT engine implementing
`/assistants`, `/threads`, `/runs` (+ SSE stream + resume) backed by `langgraph-checkpoint-postgres` and a
small Postgres table set in `server_d/store.py`. Same graphs, same manifest semantics — you only own the
protocol layer. (Gaps Aegra does *not* cover — RemoteGraph, webhooks, rate limiting, multi-tenancy — are
all out of scope, so they do **not** trigger the fallback.)

### (b) Sample graphs — minimal sketches

**(a) `graphs/chat_stategraph.py` — raw LangGraph StateGraph**

```python
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain.chat_models import init_chat_model

class State(TypedDict):
    messages: Annotated[list, add_messages]

llm = init_chat_model("anthropic:claude-sonnet-4-6")  # air-gap: openai:* + OPENAI_BASE_URL

def chat(state: State):
    return {"messages": [llm.invoke(state["messages"])]}

_b = StateGraph(State)
_b.add_node("chat", chat)
_b.add_edge(START, "chat")
_b.add_edge("chat", END)
graph = _b.compile()   # CompiledStateGraph; runtime injects checkpointer/store
```

**(b) `graphs/react_agent.py` — LangChain `create_agent` + a tool**

```python
from langchain.agents import create_agent
from langchain_core.tools import tool

@tool
def word_count(text: str) -> int:
    """Count the words in a string."""
    return len(text.split())

graph = create_agent("anthropic:claude-sonnet-4-6", tools=[word_count])  # CompiledStateGraph
```

**(c) `graphs/configurable_deep_agent.py` — deepagents `create_deep_agent` (factory)**

See [the configurable deep agent](#d-configurable-deep-agent) below — it is a graph **factory**
(`make_graph(config)`) so per-assistant config drives prompt/model/tools/subagents.

> All three emit a `CompiledStateGraph`, which is why one runtime hosts all of them. **Do not** pass
> `checkpointer`/`store` inside graph code — the server injects the Postgres checkpointer + Postgres/Redis
> store. Use `InMemorySaver` only in standalone smoke tests.

### (c) Sample MCP server + wiring

**`mcp_server/math_server.py` — minimal FastMCP server** (MIT, air-gappable, no phone-home):

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("math")

@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b

@mcp.tool()
def multiply(a: int, b: int) -> int:
    """Multiply two integers."""
    return a * b

if __name__ == "__main__":
    mcp.run(transport="streamable-http")   # serves http://localhost:8000/mcp
```

**Wire into the deep agent** via `langchain-mcp-adapters` 0.3.0 (`get_tools()` is **async**):

```python
from langchain_mcp_adapters.client import MultiServerMCPClient

client = MultiServerMCPClient({
    "math": {"transport": "http", "url": "http://localhost:8000/mcp"},  # URL MUST include /mcp
})
tools = await client.get_tools()   # -> list[BaseTool], pass straight to create_deep_agent(tools=...)
```

> Spelling traps: FastMCP uses `transport="streamable-http"` (hyphen); the adapter config uses
> `"transport": "http"` (== `"streamable_http"`, underscore). Bare `host:port` without `/mcp` 404s.
> Prefer the long-lived HTTP service over `stdio` (which spawns the server as a child of the runtime).

### (d) Configurable deep agent

One graph (`deep`) backs **many assistants**. The manifest points `deep` at a **factory**
`make_graph(config)` that reads the per-assistant snapshot from `config["configurable"]` and builds the
prompt/model/MCP-tools/subagents per run.

```python
# graphs/configurable_deep_agent.py
from langchain_core.runnables import RunnableConfig
from langchain_mcp_adapters.client import MultiServerMCPClient
from deepagents import create_deep_agent

async def _load_mcp_tools(mcp_servers: dict) -> list:
    if not mcp_servers:
        return []
    client = MultiServerMCPClient(mcp_servers)   # CONFIRMED
    return await client.get_tools()              # CONFIRMED -> list[BaseTool], async

async def make_graph(config: RunnableConfig):
    cfg = (config or {}).get("configurable", {}) or {}
    model         = cfg.get("model", "anthropic:claude-sonnet-4-6")
    system_prompt = cfg.get("system_prompt", "You are a helpful deep agent.")
    mcp_servers   = cfg.get("mcp_servers", {})
    subagent_cfgs = cfg.get("subagents", [])

    tools = await _load_mcp_tools(mcp_servers)
    subagents = [
        {"name": s["name"], "description": s["description"], "system_prompt": s["system_prompt"],
         **({"model": s["model"]} if s.get("model") else {}),
         **({"tools": tools} if s.get("use_mcp_tools") else {})}     # bake config into subagent dicts
        for s in subagent_cfgs
    ]
    return create_deep_agent(
        model=model, tools=tools, system_prompt=system_prompt,       # param is system_prompt, NOT instructions
        subagents=subagents or None,
        interrupt_on={"multiply": True} if mcp_servers else None,    # HITL on a tool
    )   # NOTE: do not pass checkpointer/store — the runtime injects them
```

Key API facts (verified): `create_deep_agent`'s prompt param is **`system_prompt`**; the virtual-FS,
subagent `task()` tool, and summarization are added automatically via middleware (no flag); HITL is
`interrupt_on={tool: True | InterruptOnConfig}`; the main agent delegates to subagents via the built-in
`task()` tool. **Gotcha (deepagents #569):** subagent invocations may drop `runtime.config`, so
`runtime.context` can be `None` inside subagent tools — **bake config into the subagent dicts at build
time** (as above) rather than relying on `runtime.context`. Re-check on 0.6.10.

Two example assistants over the one `deep` graph (config snapshots — created via the Assistants API):

```jsonc
// "math-research" assistant
{ "graph_id": "deep",
  "config": {"configurable": {
    "model": "anthropic:claude-sonnet-4-6",
    "system_prompt": "You are a math research deep agent.",
    "mcp_servers": {"math": {"transport": "http", "url": "http://mcp:8000/mcp"}},
    "subagents": [{"name": "calc-agent", "description": "Delegate arithmetic",
                   "system_prompt": "You carefully compute using the math tools.",
                   "use_mcp_tools": true}]
  }}}

// "plain-planner" assistant — same graph, different snapshot, no tools
{ "graph_id": "deep",
  "config": {"configurable": {
    "system_prompt": "You are a planning-only deep agent. Use the virtual FS to draft plans.",
    "model": "anthropic:claude-sonnet-4-6"
  }}}
```

### (e) UI

**Primary console — `agent-chat-ui` (MIT, pnpm).** Env-driven, streams runs, renders tool calls, thread
history; documents a no-LangSmith local mode. `ui/agent-chat-ui.env`:

```bash
NEXT_PUBLIC_API_URL=http://localhost:2026     # Aegra port (NOT 2024)
NEXT_PUBLIC_ASSISTANT_ID=chat                 # or: agent / deep (any graph or assistant id)
NEXT_PUBLIC_AUTH_SCHEME=                       # LEAVE BLANK for self-hosted (do not set langsmith-api-key)
# run: pnpm install && pnpm dev  ->  http://localhost:3000
```

**`deep-agents-ui` (MIT, yarn)** — secondary view for the `deep` graph: renders planning/todos, subagents,
and the virtual-FS files **read from agent state**. Configured in the in-UI **Settings dialog** (not env):
Deployment URL `http://localhost:2026`, Assistant ID = your deep assistant, LangSmith key blank. The
deep agent must actually write files/todos into state for the panels to populate.

**`agent-inbox` (MIT, yarn)** — used for the **HITL milestone**: renders the `HumanInterrupt` schema and
lets a human Accept/Edit/Respond/Ignore, POSTing a `HumanResponse` to resume the run. Configured via
**Settings → Add Inbox** (Deployment URL `http://localhost:2026`, Assistant/Graph ID, name). Note: the
deepagents `interrupt_on={"multiply": True}` form pauses the run (and resumes fine over the SDK), but
`agent-inbox` only renders the Accept/Edit/Respond/Ignore controls when the pause emits the exact
`HumanInterrupt` `action_request`/`config`/`description` shape — so the inbox path uses a dedicated
`human_review` node, e.g.:

```python
from langgraph.types import interrupt
from langgraph.prebuilt.interrupt import HumanInterrupt

def human_review(state):
    req: HumanInterrupt = {
        "action_request": {"action": "approve_tool_call", "args": {"tool": "multiply"}},
        "config": {"allow_ignore": True, "allow_respond": True, "allow_edit": True, "allow_accept": True},
        "description": "Approve, edit, or reject before computing.",
    }
    human = interrupt([req])              # pauses run; agent-inbox renders the controls
    return {"decision": human[0]}         # HumanResponse: {"type": accept|edit|response|ignore, "args": ...}
```

> Each UI defaults to port 3000 — run one at a time, or set `PORT`. `deep-agents-ui`/`agent-inbox` store
> config in the browser (not env), so they are not fully env-reproducible for air-gap; document the manual
> settings entry.

### (f) Management functionality

All driven by the official **`langgraph-sdk`** against `http://localhost:2026` (no Aegra-specific client).

| Capability | Call |
|---|---|
| **Register / deploy a graph** | Add entry to `aegra.json` `graphs` map (`module:variable` or `module:factory`), restart the server |
| **Create / configure an assistant** (config snapshot) | `client.assistants.create(graph_id="deep", config={"configurable": {...}})` |
| **Version / update assistant** | `client.assistants.update(assistant_id, config={...})` → new version (pin/rollback = snapshots) |
| **List / search assistants** | `client.assistants.search()` |
| **Create thread** | `client.threads.create()` |
| **List threads / runs** | `client.threads.search()` ; `client.runs.list(thread_id)` |
| **Stream a run** | `client.runs.stream(thread_id, assistant_id, input={...}, stream_mode="messages")` |
| **Stateless one-shot run** | `client.runs.wait(None, assistant_id, input={...})` / `client.runs.stream(None, ...)` — no thread persisted; substrate-A-style one-shot (Agent Protocol `POST /runs`) |
| **Interrupt + resume (HITL)** | run pauses at `interrupt()`; resume via `client.runs.stream(thread_id, assistant_id, command={"resume": "approved"})` |
| **Basic observability** | thread checkpoint history / replay via `client.threads.get_history(thread_id)`; OpenAPI at `/docs`; server logs |

```python
# scripts/drive_run.py  (excerpt)
import asyncio
from langgraph_sdk import get_client

async def main():
    client = get_client(url="http://localhost:2026")        # port 2026
    a = await client.assistants.create(graph_id="deep", config={"configurable": {
        "system_prompt": "You are a math research deep agent.",
        "mcp_servers": {"math": {"transport": "http", "url": "http://mcp:8000/mcp"}},
    }})
    t = await client.threads.create()
    async for chunk in client.runs.stream(
        thread_id=t["thread_id"], assistant_id=a["assistant_id"],
        input={"messages": [{"type": "human", "content": "Multiply 6 and 7, then summarize."}]},
        stream_mode="messages",
    ):
        print(chunk.event, chunk.data)
    # after an interrupt:
    # await client.runs.stream(thread_id=t["thread_id"], assistant_id=a["assistant_id"],
    #                          command={"resume": "approved"}, stream_mode="messages")

asyncio.run(main())
```

> **Stateless one-shot** — pass `None` as the thread id (`await client.runs.wait(None, assistant_id, input={...})`); no thread is persisted. Stateless `POST /runs` is part of the Agent Protocol — confirm Aegra implements it at M3.

---

### (g) Deep-Agent Design Console (fleets-like, custom-built)

This is the piece with **no OSS equivalent** — LangSmith Fleet's "design a deep agent in the UI" is proprietary (see [`../registry_changes/architecture/05-runtime-build-options.md`](../registry_changes/architecture/05-runtime-build-options.md)). So the spike includes a **minimal-but-complete custom builder**: a small Next.js app using the JS `@langchain/langgraph-sdk` that authors the **entire** deep agent and persists it as an Assistant config snapshot over the `deep` graph — the OSS, self-hosted **seed of the Phase-3 fleet console**.

**The contract — `DeepAgentConfig`** is exactly the `config.configurable` shape the (d) factory consumes, so authoring in the UI produces the same snapshots as the SDK, just visually:

```ts
// ui/design-console/lib/deepAgentConfig.ts
export type SubagentConfig = {
  name: string;            // unique; the main agent delegates to it via the built-in task() tool
  description: string;     // when to delegate
  system_prompt: string;
  model?: string;          // optional per-subagent model
  use_mcp_tools?: boolean; // give this subagent the MCP tools
};
export type DeepAgentConfig = {
  model: string;                                                     // e.g. "anthropic:claude-sonnet-4-6"
  system_prompt: string;                                             // main deep-agent prompt
  mcp_servers: Record<string, { transport: "http"; url: string }>;  // MCP tool sources (URL must end in /mcp)
  subagents: SubagentConfig[];                                       // the full subagent pack
};
```

**The builder** (`app/page.tsx`) composes a `DeepAgentConfig` from form sections, shows a live JSON preview, then persists it:

```tsx
import { Client } from "@langchain/langgraph-sdk";
const client = new Client({ apiUrl: "http://localhost:2026" }); // self-hosted; no api key

async function saveAssistant(name: string, cfg: DeepAgentConfig, assistantId?: string) {
  const body = { graphId: "deep", name, config: { configurable: cfg } };
  return assistantId
    ? client.assistants.update(assistantId, body)   // new version (pin/rollback = snapshots)
    : client.assistants.create(body);               // new assistant
}
// "Run" -> open agent-chat-ui at /?assistantId=<id> (or deep-agents-ui) to execute + stream it
```

Form sections (minimal, but the **full pack**):
- **Identity** — assistant name.
- **Model** — base model id.
- **System prompt** — the main deep agent's prompt.
- **Tools** — MCP servers/URLs (`mcp_servers`); a checklist of the discovered tools.
- **Subagents** — a repeatable card list → `subagents[]`; each card = name, description, system_prompt, optional model, "give MCP tools" toggle.
- **Live preview** — the assembled `DeepAgentConfig` JSON (exactly what is persisted).
- **Save** → `assistants.create/update`; **Run** → hand the new `assistant_id` to `agent-chat-ui`.

Because this writes exactly the `config.configurable` the (d) factory reads, the **whole deep agent — prompt, model, MCP tools, and every subagent — is authored from the UI and immediately runnable.** (Validated by **M8**; the full Fleet UX is Phase 3 — see Risks.)

---

## langgraph.json + config

**`aegra.json`** (Option B — co-hosts all 3+1 graph ids in ONE runtime):

```json
{
  "dependencies": ["."],
  "graphs": {
    "chat":  "./graphs/chat_stategraph.py:graph",
    "agent": "./graphs/react_agent.py:graph",
    "deep":  "./graphs/configurable_deep_agent.py:make_graph"
  },
  "store": { "index": { "dims": 1536, "embed": "openai:text-embedding-3-small", "fields": ["$"] } },
  "env": ".env"
}
```

**`langgraph.json`** (Option D fallback / `langgraph dev` — same graph map, manifest the MIT CLI reads):

```json
{
  "dependencies": ["."],
  "graphs": {
    "chat":  "graphs.chat_stategraph:graph",
    "agent": "graphs.react_agent:graph",
    "deep":  "graphs.configurable_deep_agent:make_graph"
  },
  "env": ".env"
}
```

> The `deep` factory is **async** (`get_tools()` is async) — register it as a factory, not a precompiled
> variable. `store.index` (pgvector) backs deep-agent memory if used; the `openai:text-embedding-3-small`
> embed model is optional — for true air-gap either drop `store.index` or point the embed model at a local
> OpenAI-compatible endpoint (it would otherwise egress, breaking the zero-egress criterion). For air-gap,
> set `OPENAI_BASE_URL` in `.env` to a local OpenAI-compatible endpoint and leave `LANGSMITH_*` unset.

---

## docker-compose

```yaml
# experiment/docker-compose.yml  — all OSS images, self-hosted, no phone-home
services:
  postgres:
    image: pgvector/pgvector:pg16        # PostgreSQL + pgvector (PostgreSQL license)
    environment:
      POSTGRES_USER: orion
      POSTGRES_PASSWORD: orion
      POSTGRES_DB: aegra
    ports: ["5432:5432"]
    volumes: ["pgdata:/var/lib/postgresql/data"]

  redis:
    image: redis:7                       # Redis (RSALv2/SSPL — OSS for self-host use)
    ports: ["6379:6379"]

  mcp:
    build: { context: ., dockerfile: mcp_server/Dockerfile }   # python:3.11-slim + mcp/fastmcp
    command: ["python", "mcp_server/math_server.py"]           # serves :8000/mcp
    ports: ["8000:8000"]

  runtime:                               # Aegra (Apache-2.0) on the MIT langgraph engine
    build: { context: ., dockerfile: Dockerfile }   # python:3.11-slim + uv sync + aegra
    command: ["uv", "run", "aegra", "dev", "--host", "0.0.0.0", "--port", "2026"]
    environment:
      DATABASE_URL: postgresql://orion:orion@postgres:5432/aegra
      REDIS_URL: redis://redis:6379
      OPENAI_BASE_URL: ${OPENAI_BASE_URL:-}     # point at local endpoint for air-gap
      # NO LANGSMITH_API_KEY / NO LANGGRAPH_CLOUD_LICENSE_KEY
    depends_on: [postgres, redis, mcp]
    ports: ["2026:2026"]

  ui:                                    # agent-chat-ui (MIT, Next.js) — run/test/stream
    build: { context: ./ui/agent-chat-ui }
    environment:
      NEXT_PUBLIC_API_URL: http://localhost:2026
      NEXT_PUBLIC_ASSISTANT_ID: chat
      NEXT_PUBLIC_AUTH_SCHEME: ""        # blank = self-hosted, no LangSmith
    depends_on: [runtime]
    ports: ["3000:3000"]

volumes:
  pgdata:
```

> The canonical Aegra repo ships its own `docker-compose` that provisions Postgres + Redis + server; the
> above is the integrated spike topology adding the MCP server and UI. Pick one compose flow and document it.

---

## Dependencies

Python runtime env (one image; isolate if pip requirements conflict across builds):

| Package | Pin | License | Role |
|---|---|---|---|
| `langgraph` | latest 1.x | MIT | graph engine (all builds compile to `CompiledStateGraph`) |
| `langchain` | 1.x | MIT | `create_agent`, `init_chat_model`, middleware |
| `deepagents` | `==0.6.10` | MIT | `create_deep_agent` (subagents/planning/virtual FS) |
| `langchain-mcp-adapters` | `==0.3.0` | MIT | `MultiServerMCPClient.get_tools()` → `BaseTool` |
| `mcp` (+`fastmcp`) | latest | MIT | sample MCP server (`FastMCP`, `@mcp.tool()`) |
| `langgraph-checkpoint-postgres` | latest | MIT | Postgres checkpoint saver (durable state) |
| `psycopg[binary,pool]` | latest | LGPL-3.0 | Postgres driver for checkpointer/store |
| `redis` | latest | MIT | run queue + stream pub-sub client |
| `langgraph-sdk` | latest | MIT | client SDK for management calls |
| **Aegra** | latest (`aegra-cli` or git) | **Apache-2.0** | Agent-Protocol server (Option B) |
| `fastapi` + `uvicorn` | latest | MIT / BSD | Option D fallback server |
| `agent-chat-ui` | main | MIT | primary run/test/stream UI (pnpm) |
| `deep-agents-ui` | main | MIT | deep-agent plan/files/subagents view (yarn) |
| `agent-inbox` | main | MIT | HITL approve/edit/respond UI (yarn) |

Setup:

```bash
uv init experiment && cd experiment
uv add "deepagents==0.6.10" "langchain-mcp-adapters==0.3.0" langgraph langchain mcp fastmcp
uv add langgraph-checkpoint-postgres "psycopg[binary,pool]" redis langgraph-sdk
# verify the signature matches the verified research (system_prompt, NOT instructions):
uv run python -c "import deepagents,inspect; from deepagents import create_deep_agent; \
print(deepagents.__version__, inspect.signature(create_deep_agent))"
```

> All load-bearing pieces are MIT (engine/factories/SDK/UIs/MCP) or Apache-2.0 (Aegra). **No** Elastic-2.0
> `langgraph-api`, **no** license key, **no** mandatory callout. `psycopg` is LGPL (dynamically linked — fine).
> Air-gap models by pointing `OPENAI_BASE_URL` at a local OpenAI-compatible server (Ollama/vLLM) and
> leaving all `LANGSMITH_*` env unset.

---

## Build milestones

| # | Milestone | Acceptance check |
|---|---|---|
| **M0** | `uv` project + deps; verify `create_deep_agent` signature; start sample MCP server | `verify_signature.py` prints `0.6.10` and `system_prompt` in signature; `curl http://localhost:8000/mcp` responds |
| **M1** | MIT engine + `langgraph-checkpoint-postgres` against Postgres | A trivial graph run persists a checkpoint to Postgres; restart → state survives; **zero external egress** (verify with network monitor) |
| **M2** | Author all 3 graphs; co-host via one manifest | All three `graph_id`s (`chat`/`agent`/`deep`) resolve and run under `langgraph dev`; no dependency-conflict errors |
| **M3** | Stand up **Aegra**; drive with `langgraph-sdk` | `get_client(url=":2026")` lists graphs; create assistant + thread + run succeeds; a **stateless** `runs.wait(None, …)` returns a result; **no license key, no phone-home** |
| **M4** | MCP-connected **configurable** deep agent over Aegra | the graph **factory receives the assistant's `config.configurable`** (incl. `subagents`); `math-research` assistant runs the `deep` graph, calls the MCP `multiply` tool via a subagent; a second assistant (no tools) runs the same graph differently |
| **M5** | Point **agent-chat-ui** at the server | UI at `:3000` streams a run for each of `chat`/`agent`/`deep`; tool calls + thread history render; LangSmith blank |
| **M6** | Management functions exercised | `create_assistants.py` seeds 2 snapshots; threads + runs listed via SDK; `drive_run.py` streams; OpenAPI visible at `/docs` |
| **M7** | HITL interrupt + resume | `deep` run pauses on `interrupt_on={"multiply": True}` and resumes via `command={"resume": ...}` to completion (SDK path). For `agent-inbox` to render Accept/Edit/Respond/Ignore, the pause must emit the `HumanInterrupt` shape (the `human_review` node in §(e)) — `interrupt_on` alone may not conform |
| **M8** | **Author a full deep agent from the design console (UI)** | In the console, define name + model + system_prompt + MCP tools + **≥1 subagent** (name/description/prompt/tools); **Save** (`assistants.create`); the new assistant runs in `agent-chat-ui` and its subagent calls the MCP `multiply` tool — **with no SDK script** |

---

## Acceptance criteria

The spike **passes** when, in ONE self-hosted runtime:

1. **Durable state with zero egress** — graph checkpoints persist to Postgres and survive restart; a network
   monitor shows no outbound traffic to LangChain/LangSmith/any cloud (models point at a local endpoint).
2. **Three build styles co-hosted** — `chat` (raw `StateGraph`), `agent` (`create_agent` + tool), and `deep`
   (`create_deep_agent`) all run from one manifest in one server.
3. **Configurable deep agent calling an MCP tool** — a per-assistant config snapshot drives
   prompt/model/MCP-tools/subagents; the deep agent (via a subagent) successfully calls a FastMCP tool.
4. **Management visible end-to-end** — assistants created/configured (config snapshots + versioning),
   threads + runs listed and streamed in `agent-chat-ui`.
5. **HITL works** — a run interrupts and resumes via `Command(resume=...)` (driven from `agent-inbox` and/or SDK).
6. **License-clean** — no `LANGGRAPH_CLOUD_LICENSE_KEY`, no `LANGSMITH_API_KEY`, no phone-home; everything
   MIT/Apache-2.0.
7. **Full deep-agent authoring from the UI** — the design console defines the entire deep agent
   (name / model / system-prompt / MCP-tools / **subagents, each with its own prompt / model / tools**),
   persists it as an assistant config snapshot, and runs it — **with no SDK script**. (Seed of the Phase-3 fleet console.)
8. **Stateless runs** — a one-shot `runs.wait(None, …)` returns a result with no persisted thread, alongside the thread-bound path.

---

## Risks & fallbacks

- **Aegra endpoint parity (primary risk).** The UIs and SDK assume LangGraph-server-style routes
  (assistants search, threads, runs stream, interrupt/resume). If Aegra diverges on the **Assistants config
  snapshot**, **streaming**, **interrupt/resume**, or the **async factory** form → trigger the **Option D**
  fallback: a minimal FastAPI Agent-Protocol server (`server_d/`) on the same MIT engine. Verify parity
  endpoint-by-endpoint **early (M3)**, before building on it.
- **Per-assistant config must reach the graph factory.** The design console + configurable deep agent depend
  on Aegra passing each assistant's `config.configurable` into `make_graph(config)` (including `subagents`).
  Verify at **M3/M4**; if Aegra does not, the **Option-D** server injects config directly.
- **The design console is a bespoke build (no OSS equivalent).** Keep it minimal for the spike (form + live
  JSON + `assistants.create/update`); the **full LangSmith-Fleet feature set** (templates, model/tool catalogs,
  multi-agent fleet management, eval, polished versioning UI) is the **Phase-3 product**, not this spike.
- **Pre-1.0 Agent Protocol (0.1.6).** Endpoint names (`agents` vs `assistants`) may shift before 1.0. **Pin**
  the `openapi.json` / Aegra version used and treat the wire contract as frozen for the spike.
- **Dependency isolation across the 3 builds.** All graphs share one Python image; if `deepagents` and a
  custom graph have conflicting pins, **split into separate images/servers**. Validate co-resolution at M2.
- **deepagents #569 (subagent runtime.config).** Subagent tools may see `runtime.context == None`. Mitigation:
  bake config into subagent dicts at build time in the factory (done above); do not rely on `runtime.context`
  inside subagent tools. Re-check on 0.6.10.
- **Model egress.** Aegra itself does not phone home, but the model client will if pointed at a hosted API —
  set `OPENAI_BASE_URL` to a local endpoint for true air-gap.
- **MCP transport mismatch.** `streamable-http` (server) vs `http`/`streamable_http` (client) spellings, and
  the required `/mcp` path — codify in `.env`/config and smoke-test at M0.

---

## Related

- [`../registry_changes/architecture/05-runtime-build-options.md`](../registry_changes/architecture/05-runtime-build-options.md) — Option B definition this spike validates (and Options A/C/D/E).
- [`../registry_changes/ideate.md`](../registry_changes/ideate.md) — Orion phasing (runtime first, fleets-like UI in Phase 3).
- [`../registry_changes/architecture/DECISIONS.md`](../registry_changes/architecture/DECISIONS.md) — record the Option-B choice and the Aegra-vs-Option-D outcome of this spike.
- [`../registry_changes/structurd_onthology.md`](../registry_changes/structurd_onthology.md) — Assistant / Thread / Run / Graph entity model the server implements.

---

## Sources

- deepagents — GitHub: https://github.com/langchain-ai/deepagents
- deepagents 0.6.10 — PyPI: https://pypi.org/project/deepagents/
- create_deep_agent — API ref: https://reference.langchain.com/python/deepagents/graph/create_deep_agent
- deepagents Subagents docs: https://docs.langchain.com/oss/python/deepagents/subagents
- deepagents Context-engineering docs: https://docs.langchain.com/oss/python/deepagents/context-engineering
- deepagents Customization docs: https://docs.langchain.com/oss/python/deepagents/customization
- deepagents issue #569 (subagent runtime.config): https://github.com/langchain-ai/deepagents/issues/569
- Rebuild graph at runtime (graph factory): https://docs.langchain.com/langsmith/graph-rebuild
- dynamic_prompt middleware reference: https://reference.langchain.com/python/langchain/agents/middleware/types/dynamic_prompt
- langchain-mcp-adapters — GitHub: https://github.com/langchain-ai/langchain-mcp-adapters
- langchain-mcp-adapters 0.3.0 — PyPI: https://pypi.org/project/langchain-mcp-adapters/
- MCP Python SDK (FastMCP) — GitHub: https://github.com/modelcontextprotocol/python-sdk
- LangChain MCP docs: https://docs.langchain.com/oss/python/langchain/mcp
- Aegra — GitHub: https://github.com/aegra/aegra
- Aegra README (raw): https://raw.githubusercontent.com/aegra/aegra/main/README.md
- Aegra docs — Introduction: https://docs.aegra.dev/introduction
- Aegra docs — Configuration (aegra.json): https://docs.aegra.dev/reference/configuration
- Aegra docs — Feature support matrix (gaps): https://docs.aegra.dev/feature-support
- agent-chat-ui — GitHub (.env.example): https://github.com/langchain-ai/agent-chat-ui
- deep-agents-ui — GitHub: https://github.com/langchain-ai/deep-agents-ui
- agent-inbox — GitHub (HumanInterrupt schema): https://github.com/langchain-ai/agent-inbox
- HumanInterrupt reference: https://reference.langchain.com/python/langgraph.prebuilt/interrupt/HumanInterrupt
- LangGraph Interrupts docs (interrupt()/Command resume): https://docs.langchain.com/oss/python/langgraph/interrupts
- Self-host standalone server (LangSmith optional): https://docs.langchain.com/langsmith/deploy-standalone-server

# CR1 Specification — Self-Hosted Agent-Protocol Runtime (Option B spike)

**Status:** Draft
**Created:** 2026-06-18
**Last Updated:** 2026-06-19
**Implementation Type:** backend+frontend

> Companion design doc (full code sketches, diagrams, compose): [`experiment/README.md`](../../../README.md).
> Build-options analysis this CR realizes: [`05-runtime-build-options.md`](../../../../registry_changes/architecture/05-runtime-build-options.md) (Option B).

---

## 1. Overview

CR1 stands up a **runnable, fully self-hosted, OSS-only Agent-Protocol runtime** ("substrate B") on the MIT
`langgraph` engine, fronted by the Apache-2.0 **Aegra** server (a custom FastAPI server = **Option D** is the
fallback). In **one runtime** it must host three agent build styles, run a **configurable deep agent** wired to
a sample **MCP** server, and expose a custom **Deep-Agent Design Console** that lets a user author the *entire*
deep agent (prompt, model, tools, and subagents) from the UI and run it — the OSS, self-hosted seed of the
proprietary LangSmith Fleet experience.

**Why:** validate that Orion's substrate B can be built on-prem, license-clean (no `LANGSMITH_API_KEY`, no
`LANGGRAPH_CLOUD_LICENSE_KEY`, no phone-home), aligned with the existing Temporal/Postgres/MinIO/Redis stack,
and that "configure + execute a full deep agent from the UI" is achievable without the proprietary stack.

## 2. Scope

### In Scope
- A self-hosted Agent-Protocol server (Assistants / Threads / Runs / Store / streaming / interrupt-HITL) on
  Postgres + Redis, driven by the official `langgraph-sdk`.
- Three co-hosted graphs via one manifest: raw `StateGraph`, LangChain `create_agent`, deepagents
  `create_deep_agent`.
- A configurable deep agent (graph factory reading `config.configurable`, incl. subagents) + a sample
  FastMCP server wired to it.
- A custom **Deep-Agent Design Console** (Next.js) for full deep-agent authoring from the UI.
- Run/test/HITL UIs: `agent-chat-ui`, `deep-agents-ui`, `agent-inbox`.
- Management: create/configure/version assistants, list threads+runs, stream, stateless runs, HITL
  interrupt/resume, register/deploy a graph, basic observability.
- `docker-compose` (postgres, redis, runtime, mcp, ui) — all OSS images, air-gappable.

### Out of Scope (later phases)
Authentication, multi-tenancy, A2A federation, RemoteGraph, webhooks/rate-limiting, production hardening
(TLS, secrets, HA, backups), and the **full LangSmith-Fleet product** (templates, model/tool catalogs,
multi-agent fleet management, eval, polished versioning UI). The design console here is **minimal-but-complete**:
it proves full deep-agent authoring, not the full Fleet UX.

## 3. Architecture & Design

### 3.1 Runtime server
- **Primary — Aegra (Apache-2.0):** FastAPI + the LangGraph engine, Postgres (checkpoints + store via
  pgvector) + Redis (run/stream pub-sub), wire-compatible with `langgraph-sdk`, **no license key / no
  phone-home**. Listens on **:2026**; OpenAPI at `/docs`. Graphs registered in `aegra.json`
  (`module:variable` | `module:factory`).
- **Fallback — Option D (custom FastAPI):** triggered if Aegra fails the M3/M4 parity checks (see §7). A thin
  FastAPI app on the same MIT engine implementing `/assistants`, `/threads`, `/runs` (+ SSE + resume) backed by
  `langgraph-checkpoint-postgres`. Same graphs, same manifest semantics.
- Graph code MUST NOT embed `checkpointer`/`store`; the runtime injects them.

### 3.2 Hosted graphs (3 build styles → 1 runtime)
All three compile to a `CompiledStateGraph`, so one manifest hosts them together:
- `chat` — raw `StateGraph` (`graphs/chat_stategraph.py:graph`).
- `agent` — LangChain `create_agent` + a tool (`graphs/react_agent.py:graph`).
- `deep` — deepagents factory (`graphs/configurable_deep_agent.py:make_graph`).

### 3.3 Configurable deep agent + `DeepAgentConfig` contract
The `deep` graph is an async **factory** `make_graph(config)` that reads the per-assistant snapshot from
`config["configurable"]` and builds prompt/model/MCP-tools/**subagents** at build time. The config contract
(shared by the factory and the Design Console):

```ts
type SubagentConfig = { name: string; description: string; system_prompt: string; model?: string; use_mcp_tools?: boolean };
type DeepAgentConfig = {
  model: string;                                                    // e.g. "anthropic:claude-sonnet-4-6"
  system_prompt: string;
  mcp_servers: Record<string, { transport: "http"; url: string }>; // URL must end in /mcp
  subagents: SubagentConfig[];
};
```
- `create_deep_agent` prompt param is **`system_prompt`** (not `instructions`).
- Subagents are **baked into the subagent dicts at build time** (deepagents #569 mitigation — do not rely on
  `runtime.context` inside subagent tools).
- One `deep` graph backs **many assistants**, each a distinct `DeepAgentConfig` snapshot.

### 3.4 Sample MCP server + wiring
- `mcp_server/math_server.py` — FastMCP exposing `add` / `multiply`, served over `transport="streamable-http"`
  at `http://mcp:8000/mcp`.
- Wired via `langchain-mcp-adapters` `MultiServerMCPClient(...).get_tools()` (async); adapter config uses
  `"transport": "http"` (== `streamable_http`); URL MUST include `/mcp`.

### 3.5 Deep-Agent Design Console (fleets-like, custom) — the CR's headline capability
A small **Next.js** app (`ui/design-console/`) using the JS `@langchain/langgraph-sdk` that authors the
**entire** deep agent from the UI and persists it as an Assistant config snapshot over the `deep` graph.
Form sections: Identity (name), Model, System prompt, Tools (MCP servers/URLs + tool checklist), **Subagents**
(repeatable cards: name, description, prompt, optional model, "give MCP tools" toggle), and a **live JSON
preview** of the assembled `DeepAgentConfig`. **Save** → `assistants.create/update`; **Run** → open
`agent-chat-ui` at `/?assistantId=<id>`. Output config conforms exactly to `DeepAgentConfig` (§3.3). No OSS
equivalent exists (LangSmith Fleet is proprietary); this is the Phase-3 seed, scoped minimal.

### 3.6 Run/test/HITL UIs
- `agent-chat-ui` (MIT) — env-driven (`NEXT_PUBLIC_API_URL=http://localhost:2026`, `NEXT_PUBLIC_ASSISTANT_ID`,
  auth scheme **blank**); streams runs, renders tool calls + thread history; no LangSmith.
- `deep-agents-ui` (MIT) — deep-agent surface (todos/subagents/virtual-FS files from state); Settings-dialog config.
- `agent-inbox` (MIT) — HITL: renders the `HumanInterrupt` shape (Accept/Edit/Respond/Ignore), POSTs a
  `HumanResponse` to resume. Requires a dedicated `human_review` node emitting the `HumanInterrupt` schema.

### 3.7 Management & Agent-Protocol surface
Driven by `langgraph-sdk` against `:2026`: register/deploy graph (manifest + restart); create/configure
assistant (`assistants.create(graph_id, config={"configurable": …})`); version (`assistants.update`);
list/search assistants; create thread; list threads/runs; stream a run; **stateless one-shot run**
(`runs.wait(None, …)` / `runs.stream(None, …)` — Agent Protocol `POST /runs`); interrupt + resume; checkpoint
history (`threads.get_history`); OpenAPI at `/docs`.

### 3.8 Deployment
`docker-compose.yml`: postgres (pgvector), redis, runtime (Aegra), mcp (FastMCP), ui — all OSS images, no
license key, no phone-home. Manifests: `aegra.json` (Option B) / `langgraph.json` (Option D / `langgraph dev`).
Model egress controlled via `OPENAI_BASE_URL`; for true air-gap, drop/repoint the Store embedding model.

## 4. Requirements

### 4.1 Functional Requirements
- **FR-1** — Provide a self-hosted Agent-Protocol runtime (Assistants/Threads/Runs/Store/streaming/HITL) on
  Postgres + Redis at `:2026`, driven by `langgraph-sdk`, with no license key and no phone-home. (Spec 3.1)
- **FR-2** — Register graphs via a manifest mapping `graph_id` → import path (`module:variable | module:factory`). (Spec 3.1)
- **FR-3** — Co-host THREE build styles (`chat` raw `StateGraph`, `agent` `create_agent`, `deep`
  `create_deep_agent`) in one runtime via one manifest. (Spec 3.2)
- **FR-4** — Graph code must not embed checkpointer/store; the runtime injects them. (Spec 3.1)
- **FR-5** — Implement `deep` as a factory `make_graph(config)` that builds prompt/model/MCP-tools/subagents
  from `config["configurable"]` per `DeepAgentConfig`. (Spec 3.3)
- **FR-6** — Support fully config-driven **subagents** (name/description/system_prompt/model?/tools?), baked at
  build time. (Spec 3.3)
- **FR-7** — Support many assistants over one `deep` graph, each a distinct config snapshot. (Spec 3.3)
- **FR-8** — Provide a sample FastMCP server (`add`/`multiply`) at `:8000/mcp` over streamable-http. (Spec 3.4)
- **FR-9** — Load MCP tools into the deep agent via `MultiServerMCPClient.get_tools()`. (Spec 3.4)
- **FR-10** — Provide a Design Console that authors the entire deep agent (name/model/system_prompt/MCP-tools/
  subagents) from the UI with live JSON preview. (Spec 3.5)
- **FR-11** — Console **Save** persists/updates the assistant (`assistants.create/update`); **Run** opens
  `agent-chat-ui` with the new `assistant_id`. (Spec 3.5)
- **FR-12** — Console output conforms exactly to the `DeepAgentConfig` contract (§3.3) the factory consumes. (Spec 3.5)
- **FR-13** — Point `agent-chat-ui` at the server (no LangSmith) to run/stream `chat`/`agent`/`deep` with tool
  calls + thread history. (Spec 3.6)
- **FR-14** — Provide `deep-agents-ui` (deep surface) and `agent-inbox` (HITL) connectivity. (Spec 3.6)
- **FR-15** — Management ops via `langgraph-sdk`: create/configure/version/list assistants; create/list threads;
  list/stream runs; checkpoint history; register/deploy graph. (Spec 3.7)
- **FR-16** — Support **stateless one-shot runs** (`runs.wait(None,…)` / `runs.stream(None,…)`) alongside
  thread-bound runs. (Spec 3.7)
- **FR-17** — Support HITL: `deep` pauses via `interrupt_on` and resumes via `Command(resume=…)` (SDK path); a
  `human_review` node emits the `HumanInterrupt` shape for the `agent-inbox` path. (Spec 3.6)
- **FR-18** — Provide `docker-compose` bringing up postgres/redis/runtime/mcp/ui from OSS images. (Spec 3.8)

### 4.2 Non-Functional Requirements
- **NFR-1** — Air-gappable / self-hosted: no `LANGSMITH_API_KEY`, no `LANGGRAPH_CLOUD_LICENSE_KEY`, server does
  not phone home; model egress controlled by `OPENAI_BASE_URL`.
- **NFR-2** — OSS-only licensing: every component MIT or Apache-2.0 (see §6).
- **NFR-3** — Runs on the existing on-prem stack (Postgres/Redis; MinIO available).
- **NFR-4** — Durable state: graph checkpoints persist to Postgres and survive a restart.
- **NFR-5** — Reproducible bring-up via `docker-compose`.
- **NFR-6** — Agent Protocol pinned (currently 0.1.6, pre-1.0); the wire contract is frozen for the spike.

## 5. Acceptance Criteria

- [ ] **AC-1** Durable state with **zero external egress** — checkpoints persist to Postgres and survive
  restart; a network monitor shows no LangChain/LangSmith/cloud traffic. (FR-1, NFR-1, NFR-4)
- [ ] **AC-2** Three build styles (`chat`/`agent`/`deep`) run from one manifest in one server. (FR-3)
- [ ] **AC-3** A configurable deep agent (config snapshot) calls the MCP `multiply` tool via a subagent; a
  second assistant over the same graph behaves differently. (FR-5, FR-6, FR-7, FR-9)
- [ ] **AC-4** Assistants created/configured/versioned; threads + runs listed and streamed in `agent-chat-ui`. (FR-13, FR-15)
- [ ] **AC-5** **Full deep-agent authoring from the UI** — the Design Console defines name/model/system_prompt/
  MCP-tools/**subagents** and persists + runs the agent with **no SDK script**. (FR-10, FR-11, FR-12)
- [ ] **AC-6** HITL: a run interrupts and resumes via `Command(resume=…)` (SDK and/or `agent-inbox`). (FR-17)
- [ ] **AC-7** A **stateless** `runs.wait(None,…)` returns a result with no persisted thread. (FR-16)
- [ ] **AC-8** License-clean: no license key, no LangSmith key, no phone-home; all deps MIT/Apache-2.0. (NFR-1, NFR-2)
- [ ] **AC-9** `docker compose up` brings the full stack online from OSS images. (FR-18, NFR-5)

> Milestone mapping (see [`README.md`](../../../README.md)): M0–M2 → AC-2; M3 → AC-1/AC-7; M4 → AC-3;
> M5 → AC-4; M6 → AC-4; M7 → AC-6; M8 → AC-5; AC-8/AC-9 hold throughout.

## 6. Dependencies

| Dependency | Role | License |
|---|---|---|
| `langgraph` (engine) + `langgraph-checkpoint-postgres` | graph engine + Postgres checkpointer | MIT |
| `langchain` (`create_agent`) | the `agent` build | MIT |
| `deepagents` (`create_deep_agent`) | the `deep` build | MIT |
| `langchain-mcp-adapters` | MCP tools → LangChain tools | MIT |
| `mcp` (FastMCP) | sample MCP server | MIT |
| `langgraph-sdk` (Python) / `@langchain/langgraph-sdk` (JS) | clients (scripts + console) | MIT |
| **Aegra** | Agent-Protocol server (primary runtime) | Apache-2.0 |
| `agent-chat-ui` / `deep-agents-ui` / `agent-inbox` | run/test/HITL UIs | MIT |
| FastAPI + Uvicorn | Option-D fallback server | MIT |
| Postgres (pgvector) + Redis | state/store + stream | PostgreSQL / Redis (self-managed) |

**Ordering:** engine + Postgres → 3 graphs + manifest → Aegra server + SDK → MCP-connected configurable deep
agent → UIs → Design Console. (No prior CRs; greenfield.)

## 7. Risks & Fallbacks

- **Aegra endpoint parity (primary risk).** Verify endpoint-by-endpoint at **M3**: assistants config snapshot,
  runs streaming, interrupt/resume, stateless `/runs`, and the **factory form** (`make_graph` receiving
  `config.configurable` incl. `subagents`). If any fail → **Option D** custom FastAPI server.
- **Per-assistant config must reach the factory.** The Design Console + configurable deep agent depend on it;
  if Aegra doesn't pass it, Option D injects config directly.
- **deepagents #569.** Subagent tools may see `runtime.context == None`; bake config into subagent dicts at
  build (per §3.3). Re-check on 0.6.10.
- **Dependency isolation.** All graphs share one Python image; split images if `deepagents` and a custom graph
  conflict. Validate at M2.
- **Model egress.** Aegra doesn't phone home, but the model client will if pointed at a hosted API; set
  `OPENAI_BASE_URL` local for air-gap, and drop/repoint the Store embedding model.
- **MCP transport spellings.** `streamable-http` (server) vs `http`/`streamable_http` (client); `/mcp` path required.
- **Design console is bespoke + minimal.** Full Fleet UX (templates/catalogs/fleet-mgmt/eval/versioning UI) is
  Phase 3, not this CR.

## 8. Open Questions

- Aegra vs Option D outcome — record in [`DECISIONS.md`](../../../../registry_changes/architecture/DECISIONS.md)
  (relates to **D7/D8/D9**).
- Air-gapped licensing mechanics (only relevant if Option A/C ever in play) — confirm with LangChain sales.
- Store embedding model for air-gap (drop vs local endpoint).
- Agent Protocol endpoint naming may shift before 1.0 (pin the version).

## 9. References

- [`experiment/README.md`](../../../README.md) — full design, code sketches, diagrams, compose, milestones.
- [`registry_changes/architecture/05-runtime-build-options.md`](../../../../registry_changes/architecture/05-runtime-build-options.md) — Option B (and A/C/D/E) + OSS-vs-proprietary matrix.
- [`registry_changes/ideate.md`](../../../../registry_changes/ideate.md) — Orion phasing (runtime first; fleets-like UI Phase 3).
- [`registry_changes/architecture/DECISIONS.md`](../../../../registry_changes/architecture/DECISIONS.md) — open decisions register.
- [`registry_changes/structurd_onthology.md`](../../../../registry_changes/structurd_onthology.md) — Assistant/Thread/Run/Graph entity model.

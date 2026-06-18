# Implementation Plan: CR1 — Self-Hosted Agent-Protocol Runtime (Option B spike)

**Source Specification:** `development/cr1/spec/spec.md`
**Implementation Type:** backend+frontend
**Status:** Draft
**Created:** 2026-06-18
**Last Updated:** 2026-06-18

---

## Table of Contents

1. [Overview](#overview)
2. [Scope and Objectives](#scope-and-objectives)
3. [Implementation Units](#implementation-units)
4. [Dependency Graph](#dependency-graph)
5. [Test Strategy](#test-strategy)
6. [Assumptions and Risks](#assumptions-and-risks)
7. [Traceability Matrix](#traceability-matrix)
8. [Implementation Order](#implementation-order)
9. [Parallel Bundles](#parallel-bundles)

---

## Overview

CR1 stands up a runnable, fully self-hosted, OSS-only Agent-Protocol runtime ("substrate B") on the MIT
`langgraph` engine, fronted by the Apache-2.0 **Aegra** server, with a custom FastAPI server (**Option D**) as
the fallback. One runtime hosts three agent build styles, runs a configurable deep agent wired to a sample MCP
server, and exposes a custom **Deep-Agent Design Console** that authors the entire deep agent from the UI.
(Spec 1)

### Key Deliverables
- Self-hosted Agent-Protocol server on Postgres + Redis at `:2026`, no license key, no phone-home. (Spec 3.1)
- Three co-hosted graphs via one manifest: `chat` (raw StateGraph), `agent` (`create_agent`), `deep`
  (`create_deep_agent` factory). (Spec 3.2)
- Configurable deep-agent factory `make_graph(config)` consuming the `DeepAgentConfig` contract + a sample
  FastMCP server. (Spec 3.3, 3.4)
- Deep-Agent Design Console (Next.js) for full UI-driven authoring. (Spec 3.5)
- Run/test/HITL UIs (`agent-chat-ui`, `deep-agents-ui`, `agent-inbox`) + `docker-compose` bring-up. (Spec 3.6, 3.8)

### Technology Stack
- **Engine/server:** `langgraph` + `langgraph-checkpoint-postgres`, Aegra (Apache-2.0); FastAPI + Uvicorn for
  Option D. (Spec 6)
- **Agents:** `langchain` (`create_agent`), `deepagents` (`create_deep_agent`), `langchain-mcp-adapters`, `mcp`
  (FastMCP). (Spec 6)
- **Clients/UIs:** `langgraph-sdk` (Python), `@langchain/langgraph-sdk` (JS); `agent-chat-ui`,
  `deep-agents-ui`, `agent-inbox` (MIT). (Spec 6)
- **Infra:** Postgres (pgvector) + Redis; `docker-compose`. (Spec 3.8, 6)

### Milestone Mapping (from Spec §5 / README)
M0–M2 → AC-2; M3 → AC-1/AC-7; M4 → AC-3; M5 → AC-4; M6 → AC-4; M7 → AC-6; M8 → AC-5; AC-8/AC-9 hold throughout.

---

## Scope and Objectives

### In Scope
- Agent-Protocol surface: Assistants / Threads / Runs / Store / streaming / interrupt-HITL on Postgres + Redis.
  (Spec 2, 3.7)
- Three co-hosted build styles in one runtime via one manifest. (Spec 2, 3.2)
- Configurable deep agent (factory reading `config.configurable`, incl. subagents) + sample FastMCP server.
  (Spec 2, 3.3, 3.4)
- Deep-Agent Design Console for full UI authoring. (Spec 2, 3.5)
- Run/test/HITL UIs; management ops; stateless runs; HITL interrupt/resume; graph register/deploy; basic
  observability. (Spec 2, 3.6, 3.7)
- `docker-compose` (postgres, redis, runtime, mcp, ui), all OSS images, air-gappable. (Spec 2, 3.8)

### Out of Scope (later phases)
Authentication, multi-tenancy, A2A federation, RemoteGraph, webhooks/rate-limiting, production hardening
(TLS, secrets, HA, backups), and the full LangSmith-Fleet product (templates, catalogs, fleet management, eval,
polished versioning UI). The Design Console is minimal-but-complete. (Spec 2)

### Success Criteria
All nine acceptance criteria (AC-1 … AC-9, Spec §5) pass against the composed stack, verified by the
golden-path validation (U015). License-clean and air-gappable (AC-8) hold throughout.

---

## Implementation Units

## Unit: Project Scaffolding & Python Dependency Manifest (ID: U001)

**Status:** 🔵 Not Started
**Priority:** P0-Critical
**Type:** config
**Size Estimate:** Small

### Goal
Establish repository layout, Python tooling, and pinned dependency files that every subsequent unit builds on.

### Deliverables
- `pyproject.toml` (or `requirements.txt` + `requirements-dev.txt`) pinning `langgraph`,
  `langgraph-checkpoint-postgres`, `langchain`, `deepagents` (==0.6.10), `langchain-mcp-adapters`,
  `mcp[fastmcp]`, `langgraph-sdk`, `fastapi`, `uvicorn`
- `.env.example` (`OPENAI_BASE_URL`, `DATABASE_URL`, `REDIS_URL`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`)
- `graphs/__init__.py`, `mcp_server/__init__.py`, `scripts/__init__.py`, `ui/` stubs
- `AGENTS.md` update with directory map and concrete run/test/smoke commands

### Requirements
- Pin all dependencies from Spec 6; OSS-only (MIT/Apache-2.0). (Spec 6, NFR-2)
- Create directory stubs referenced by downstream units. (Spec 3.1, 3.2)
- `.env.example` must capture egress controls and model keys; `.env` git-ignored. (Spec 3.1, NFR-1)

### Dependencies
- **Depends On:** []
- **Enables:** [U002, U003, U004, U005, U006]
- **External Dependencies:** PyPI availability of all Spec 6 packages

### Acceptance Criteria
- [ ] `uv sync` (or `pip install -e ".[dev]"`) exits 0 with no dependency conflicts
- [ ] All directories (`graphs/`, `mcp_server/`, `scripts/`, `ui/`) exist after scaffold
- [ ] `.env.example` committed with all required keys; `.env` in `.gitignore`
- [ ] `AGENTS.md` lists concrete backend/frontend run + test commands

### Test Plan
**Test Types:** Static Analysis, Dependency Resolution Smoke Test
**Test Data:**
- Fixtures: minimal virtualenv; `.env.example` copied to `.env` with placeholders
- Mocks: none (pure config/filesystem test)
**Edge Cases:**
- Invalid TOML fails loudly; missing required dependency raises install error; `.env` keys match what runtime
  code reads

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** `deepagents` transitive deps conflict with FastMCP in a shared image (Spec §7 dependency isolation).
  - **Mitigation:** Run `pip check` against the combined set at M2; split images/venvs if conflicts surface.

### Rollback Plan
N/A

---

## Unit: Chat Raw StateGraph (ID: U002)

**Status:** 🔵 Not Started
**Priority:** P0-Critical
**Type:** component
**Size Estimate:** Small

### Goal
Implement the `chat` build style as a minimal raw `StateGraph` with no embedded checkpointer or store.

### Deliverables
- `graphs/chat_stategraph.py` (exports `graph`)

### Requirements
- `StateGraph` with a `messages` state key and a single LLM node. (Spec 3.2)
- Export compiled `graph` at module level — no `checkpointer`/`store` kwargs. (Spec 3.2, FR-4)
- Model client driven by `OPENAI_BASE_URL` for egress control. (NFR-1)

### Dependencies
- **Depends On:** [U001]
- **Enables:** [U005, U015]
- **External Dependencies:** `langgraph`

### Acceptance Criteria
- [ ] `from graphs.chat_stategraph import graph` succeeds
- [ ] `graph` is a `CompiledStateGraph`
- [ ] `graph.invoke({"messages":[HumanMessage("hi")]}, config={"configurable":{"thread_id":"t1"}})` returns
  `messages` containing an `AIMessage`

### Test Plan
**Test Types:** Unit (graph topology), Integration (single-turn invocation, mocked LLM)
**Test Data:**
- Fixtures: `{"messages":[HumanMessage("hello")]}`
- Mocks: `FakeListChatModel` (no egress); `InMemorySaver` for checkpointing
**Edge Cases:**
- Empty message list; pre-populated state extended not overwritten; missing model key raises clear error

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** Graph embeds a checkpointer, violating FR-4.
  - **Mitigation:** Assert in unit test that the module export takes no checkpointer/store.

### Rollback Plan
N/A

---

## Unit: React Agent (`create_agent` build style) (ID: U003)

**Status:** 🔵 Not Started
**Priority:** P0-Critical
**Type:** component
**Size Estimate:** Small

### Goal
Implement the `agent` build style using LangChain `create_agent` with a trivial tool, checkpointer-free.

### Deliverables
- `graphs/react_agent.py` (exports `graph`)

### Requirements
- `create_agent` with at least one tool. (Spec 3.2)
- Export compiled `graph`; runtime injects checkpointer. (Spec 3.2, FR-4)
- Model client uses `OPENAI_BASE_URL`. (NFR-1)

### Dependencies
- **Depends On:** [U001]
- **Enables:** [U005, U015]
- **External Dependencies:** `langchain`

### Acceptance Criteria
- [ ] `from graphs.react_agent import graph` succeeds
- [ ] Tool-requiring query produces a final `AIMessage` (not a trailing `ToolMessage`)
- [ ] Tool node executes exactly once for a single-tool query

### Test Plan
**Test Types:** Unit (agent/tool binding), Integration (tool-use cycle, mocked tool + LLM)
**Test Data:**
- Fixtures: minimal tool (e.g. `get_weather`); tool-requiring human message
- Mocks: `FakeListChatModel` emitting tool-call then final answer; `InMemorySaver`
**Edge Cases:**
- Direct-answer (no tool) path; tool returns empty; tool raises; malformed tool-call JSON

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** `create_agent` API surface differs from assumption.
  - **Mitigation:** Verify constructor signature at M0 before wiring.

### Rollback Plan
N/A

---

## Unit: FastMCP Math Server (ID: U004)

**Status:** 🔵 Not Started
**Priority:** P0-Critical
**Type:** service
**Size Estimate:** Small

### Goal
Implement the sample FastMCP server exposing `add`/`multiply` over `streamable-http` at `:8000/mcp`.

### Deliverables
- `mcp_server/math_server.py`

### Requirements
- `FastMCP` defining `add(a,b)` and `multiply(a,b)`. (Spec 3.4, FR-8)
- Mount with `transport="streamable-http"`; path suffix `/mcp`. (Spec 3.4, §7 transport-spelling risk)
- Listen on port `8000`; standalone-runnable. (Spec 3.4, FR-8)
- Centralize the transport identifier as a shared constant consumed by U006. (Spec §7)

### Dependencies
- **Depends On:** [U001]
- **Enables:** [U006, U008]
- **External Dependencies:** `mcp` (FastMCP)

### Acceptance Criteria
- [ ] `add(2,3)==5` and `multiply(4,5)==20`
- [ ] MCP `tools/list` at `/mcp` returns `add` + `multiply` with input schemas
- [ ] MCP tool-call for `add {"a":10,"b":7}` returns `17`
- [ ] Server binds `:8000` and responds within 2 s of startup

### Test Plan
**Test Types:** Unit (tool logic), Integration (server startup + HTTP transport), API Contract (MCP protocol)
**Test Data:**
- Fixtures: running FastMCP instance (pytest fixture); httpx client
- Mocks: none (real server for integration/contract)
**Edge Cases:**
- `add(0,0)`, negatives, large ints, `multiply(1,n)`; non-numeric input → MCP error (not 500); unreachable
  server → connection error

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** Server/client transport spelling mismatch (`streamable-http` vs `http`) → silent connection
  failure. (Spec §7)
  - **Mitigation:** Shared transport constant + a transport-handshake assertion exercised in U010.

### Rollback Plan
N/A

---

## Unit: Runtime Manifest & Aegra Server Wiring (ID: U005)

**Status:** 🔵 Not Started
**Priority:** P0-Critical
**Type:** service
**Size Estimate:** Medium

### Goal
Wire the Aegra server with `aegra.json` mapping all three graph IDs to import paths, starting at `:2026`
against live Postgres + Redis with no license key.

### Deliverables
- `aegra.json` (`chat → graphs.chat_stategraph:graph`, `agent → graphs.react_agent:graph`,
  `deep → graphs.configurable_deep_agent:make_graph`)
- `langgraph.json` (Option D / `langgraph dev` manifest)
- `server/option_d_app.py` (FastAPI stub — activated only if U007 parity fails)
- `server/start.sh` (Aegra launch wrapper with env passthrough)

### Requirements
- Manifest maps `graph_id → module:variable | module:factory`. (FR-2, FR-3)
- Aegra uses `langgraph-checkpoint-postgres` on `DATABASE_URL` + Redis pub-sub on `REDIS_URL`. (FR-1, NFR-3)
- No license key required to start; `/docs` OpenAPI reachable. (FR-1, NFR-1)
- Agent Protocol pinned at 0.1.6. (NFR-6)
- Isolate Aegra-facing adapter behind an internal interface so Option D is a one-module swap. (Spec §7)

### Dependencies
- **Depends On:** [U002, U003]
- **Enables:** [U007, U008]
- **External Dependencies:** Aegra (Apache-2.0), Postgres, Redis

### Acceptance Criteria
- [ ] `aegra.json` and `langgraph.json` parse as valid JSON
- [ ] Server starts on `:2026`; `GET /docs` returns 200
- [ ] All declared graph IDs appear as routes in the OpenAPI spec
- [ ] No license-key env var required to start
- [ ] Option-D stub route returns a non-500 placeholder (501)

### Test Plan
**Test Types:** Unit (manifest schema), Integration (server startup, route existence), API Contract (`/docs`)
**Test Data:**
- Fixtures: manifest files; httpx client at `http://localhost:2026`
- Mocks: mock LLM to prevent egress during startup smoke test
**Edge Cases:**
- Unknown manifest keys tolerated; port in use → actionable message; missing required key → clear startup failure

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** Aegra API surface diverges from assumed spec surface (primary CR risk). (Spec §7)
  - **Mitigation:** Write contract tests against Aegra during U005; define the Option-D interface contract
    before U007 runs, not after failure.

### Rollback Plan
<!-- service touching the wire surface; document the Option-D switch path -->
- **If this unit must be reverted / Aegra is abandoned:** Switch the manifest path to `langgraph.json` and
  activate `server/option_d_app.py` behind the same internal adapter interface; redeploy via `start.sh`. No
  data migration is required (checkpoints remain in Postgres under the same schema). Record the decision in
  `DECISIONS.md` (D7/D8/D9).

---

## Unit: Configurable Deep Agent Factory (ID: U006)

**Status:** 🔵 Not Started
**Priority:** P0-Critical
**Type:** component
**Size Estimate:** Medium

### Goal
Implement the `deep` graph as an async factory `make_graph(config)` reading `DeepAgentConfig` from
`config["configurable"]`, loading MCP tools, and baking subagents at build time.

### Deliverables
- `graphs/configurable_deep_agent.py` (exports `make_graph`)
- `graphs/schemas.py` (`DeepAgentConfig`, `SubagentConfig` Python types)

### Requirements
- `make_graph(config)` async factory returning a `CompiledStateGraph`. (FR-5)
- Parse `DeepAgentConfig` fields `model`, `system_prompt`, `mcp_servers`, `subagents`. (Spec 3.3, FR-12)
- `create_deep_agent` prompt param is `system_prompt` (NOT `instructions`). (Spec 3.3)
- Load MCP tools via `MultiServerMCPClient(...).get_tools()`, adapter `"transport":"http"`, URL ends `/mcp`.
  (FR-9, §7)
- Bake subagents into subagent dicts at build time; do NOT rely on `runtime.context` (deepagents #569). (FR-6, §7)
- Include a `human_review` node emitting the `HumanInterrupt` shape + `interrupt_on` config. (FR-17)
- No embedded checkpointer/store. (FR-4, FR-7)

### Dependencies
- **Depends On:** [U001, U004]
- **Enables:** [U007, U010, U011, U013]
- **External Dependencies:** `deepagents` (==0.6.10), `langchain-mcp-adapters`

### Acceptance Criteria
- [ ] `make_graph(config)` returns a `CompiledStateGraph`
- [ ] Graph node names include `human_review`
- [ ] Tool-requiring query executes the MCP tool exactly once
- [ ] Invalid `DeepAgentConfig` (missing required field) raises a validation error at construction
- [ ] Per-assistant config (model/prompt/tools/subagents) is forwarded as a first-class parameter

### Test Plan
**Test Types:** Unit (factory signature, config schema, node wiring), Integration (full invocation, mocked
MCP + LLM + baked subagent stubs)
**Test Data:**
- Fixtures: minimal + full `DeepAgentConfig`; stubbed MCP tool
- Mocks: `FakeListChatModel`; mock MCP client for unit level; `InMemorySaver`; subagent stub
**Edge Cases:**
- Config with no MCP tools still compiles; max subagents; MCP tool failure surfaces as error state

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** deepagents #569 — subagent tools see `runtime.context == None` → silent wrong results. (Spec §7)
  - **Mitigation:** Bake config at build; unit test inspects built subagent dicts; re-check on 0.6.10.
- **Risk:** `make_graph` is async but Aegra may only support sync factories.
  - **Mitigation:** M0 standalone check `asyncio.run(make_graph({}))` before wiring into Aegra.

### Rollback Plan
N/A

---

## Unit: M3 Aegra Parity Verification (ID: U007)

**Status:** 🔵 Not Started
**Priority:** P0-Critical
**Type:** test
**Size Estimate:** Medium

### Goal
Execute endpoint-by-endpoint parity checks against live Aegra to validate Option B or trigger the Option D
fallback decision — **the pivotal gate of the CR.**

### Deliverables
- `scripts/m3_parity_check.py` (automated parity script via `langgraph-sdk`)
- `scripts/m3_results.md` (outcome record: Aegra passes, or Option D activated)

### Requirements
- Verify: assistant config-snapshot round-trip (`assistants.create` with `configurable`, then `assistants.get`). (§7)
- Verify: run streaming (`runs.stream` returns SSE deltas). (Spec 3.7)
- Verify: interrupt/resume (`interrupt_on` pauses, `Command(resume=…)` continues). (FR-17, §7)
- Verify: stateless one-shot (`runs.wait(None,…)` returns result, no thread persisted). (FR-16, AC-7, §7)
- Verify: factory form — Aegra calls `make_graph` with `config.configurable` incl. `subagents`. (FR-5, §7)
- Verify: zero external egress during checks. (NFR-1, AC-1)
- On any critical failure: record decision in `DECISIONS.md` (D7/D8/D9) and activate Option D. (§7, §8)

### Dependencies
- **Depends On:** [U005, U006]
- **Enables:** [U009, U010, U011, U012, U013, U014, U015]
- **External Dependencies:** live Aegra instance, Postgres, Redis

### Acceptance Criteria
- [ ] Script produces machine-readable pass/fail per check
- [ ] Exits 0 only when all five parity checks pass against the live server
- [ ] Network monitor shows zero LangChain/LangSmith/cloud egress during the run
- [ ] On failure, `m3_results.md` records the Option-D activation decision

### Test Plan
**Test Types:** Unit (comparison logic), Integration (script vs live/mocked server)
**Test Data:**
- Fixtures: canned known-good response JSON; parameterized (non-default) config fixture
- Mocks: httpx mock transport for the unit-level dry-run; live server for the real check
**Edge Cases:**
- Partial match → non-zero with itemized diff; endpoint unreachable → clear error; malformed JSON → contextful
  error

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests
- [ ] Aegra-vs-Option-D outcome recorded in `DECISIONS.md`

### Risks and Mitigations
- **Risk:** Option-D fallback blast radius — failure here forces a wire-contract change inheriting across
  U008–U015 (10 of 15 units). (Spec §7)
  - **Mitigation:** Adapter isolation in U005; define Option-D interface contract before this gate runs.

### Rollback Plan
N/A (verification unit; its decision drives U005's rollback path)

---

## Unit: Docker Compose Infrastructure (ID: U008)

**Status:** 🔵 Not Started
**Priority:** P0-Critical
**Type:** config
**Size Estimate:** Medium

### Goal
Author `docker-compose.yml` bringing up postgres (pgvector), redis, runtime (Aegra), mcp, and ui from OSS
images with no license keys.

### Deliverables
- `docker-compose.yml`
- `docker/runtime.Dockerfile`, `docker/mcp.Dockerfile`
- `docker/init-pgvector.sql`
- `.env.example` (updated with all compose-level vars)

### Requirements
- Services: postgres (pgvector), redis, runtime (`:2026`), mcp (`:8000`), ui. (FR-18)
- All images OSS; no `LANGSMITH_API_KEY` / `LANGGRAPH_CLOUD_LICENSE_KEY`. (NFR-1, NFR-2)
- Postgres initialized with pgvector; runtime gated on postgres + redis healthchecks. (NFR-3, NFR-4)
- `OPENAI_BASE_URL` forwarded from `.env`; assert presence in a healthcheck. (NFR-1, §7)
- Single-command `docker compose up` cold bring-up. (NFR-5, AC-9)

### Dependencies
- **Depends On:** [U005, U004]
- **Enables:** [U009, U010, U011, U012, U013, U014, U015]
- **External Dependencies:** Docker, pgvector image, redis image

### Acceptance Criteria
- [ ] `docker compose up --wait` exits 0 with all healthchecks passing
- [ ] `SELECT 1 FROM pg_extension WHERE extname='vector'` returns a row
- [ ] Runtime logs show successful DB connection; no license-key env present
- [ ] `OPENAI_BASE_URL` presence asserted at startup

### Test Plan
**Test Types:** Integration (compose up, health checks), Unit (Dockerfile lint)
**Test Data:**
- Fixtures: `.env` with test credentials; `docker-compose.yml` under test
- Mocks: none (infra integration test)
**Edge Cases:**
- Idempotent re-`up`; pgvector init only on first volume; DB failure → dependent restart with clear log;
  missing `.env` → substitution error

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** Redis 7+ license (RSALv2/SSPL) may not satisfy a strict MIT/Apache-2.0 reading of NFR-2. (S1 assumption)
  - **Mitigation:** Confirm license acceptability with the project's license stakeholder; substitute Valkey if disqualified.
- **Risk:** `aegra.json` Store `embed` model egresses to OpenAI if `OPENAI_BASE_URL` unset → breaks AC-1. (S1 gap)
  - **Mitigation:** Drop `store.index` for the spike OR fail-fast startup assertion when an embed model is set
    without `OPENAI_BASE_URL`.

### Rollback Plan
N/A

---

## Unit: Management SDK Scripts (Assistants, Threads, Runs) (ID: U009)

**Status:** 🔵 Not Started
**Priority:** P1-High
**Type:** api
**Size Estimate:** Medium

### Goal
Implement `langgraph-sdk` scripts exercising the full management surface: create/configure/version/list
assistants; create/list threads + runs; stream; stateless runs; checkpoint history.

### Deliverables
- `scripts/manage_assistants.py`, `scripts/manage_threads_runs.py`, `scripts/stateless_run.py`,
  `scripts/checkpoint_history.py`

### Requirements
- `assistants.create(graph_id, config={"configurable":…})` + `assistants.update` (versioning) + search/list. (FR-15)
- `threads.create` / `threads.search`; `runs.create` + `runs.stream` on a thread. (FR-15)
- Stateless `runs.wait(None,…)` / `runs.stream(None,…)` — no persisted thread. (FR-16, AC-7)
- `threads.get_history` checkpoint retrieval. (FR-15)
- `LANGGRAPH_API_URL=http://localhost:2026`; no LangSmith key. (NFR-1)

### Dependencies
- **Depends On:** [U007, U008]
- **Enables:** [U011, U012, U013, U015]
- **External Dependencies:** `langgraph-sdk`, running runtime

### Acceptance Criteria
- [ ] Each script exits 0 against mocked + live responses
- [ ] Returned IDs are non-empty (UUID-shaped)
- [ ] Checkpoint history returns ordered entries with `checkpoint_id` + `metadata`
- [ ] Stateless run returns a result with no thread persisted in Postgres
- [ ] No API key printed to stdout

### Test Plan
**Test Types:** Unit (SDK call construction), Integration (live server / VCR cassette), API Contract
**Test Data:**
- Fixtures: VCR cassettes (`vcrpy`/`pytest-recording`) or `respx` mocks
- Mocks: mock server responses for unit; real server for smoke
**Edge Cases:**
- Duplicate-name assistant; single-step checkpoint history; empty-messages stateless; 404 on missing
  assistant; timeout handling; 422 on invalid config

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** SDK wire shapes differ between Aegra and Option D path.
  - **Mitigation:** Run scripts against whichever server U007 selected; keep calls SDK-only (no raw HTTP).

### Rollback Plan
<!-- api type -->
- **If this unit must be reverted:** Scripts are read/write SDK clients with no migrations; reverting is
  deleting the scripts. Assistants/threads created during testing are removed via `assistants.delete` /
  `threads.delete` cleanup helpers; no schema or data-restore step is required.

---

## Unit: MCP-Wired Deep Agent Integration Test (ID: U010)

**Status:** 🔵 Not Started
**Priority:** P1-High
**Type:** test
**Size Estimate:** Medium

### Goal
Create two assistants over the `deep` graph with distinct `DeepAgentConfig` snapshots; verify one invokes the
MCP `multiply` tool via a subagent and the two assistants behave differently.

### Deliverables
- `scripts/test_deep_agent_integration.py`
- `scripts/test_multi_assistant.py`

### Requirements
- Assistant A: `mcp_servers` → `http://mcp:8000/mcp`, one MCP-using subagent, prompt triggering `multiply`.
  (FR-5, FR-6, FR-9, AC-3)
- Assistant B: different `system_prompt`, no MCP subagent → different behavior. (FR-7, AC-3)
- Confirm `multiply` is called by inspecting run-stream events. (FR-9, AC-3)
- Confirm checkpoints persist in Postgres and survive a compose restart. (NFR-4, AC-1)

### Dependencies
- **Depends On:** [U006, U007, U008]
- **Enables:** [U015]
- **External Dependencies:** live runtime + FastMCP

### Acceptance Criteria
- [ ] Assistant A invoked with "multiply 6 by 7" returns final answer containing `42`
- [ ] Inner subagent node appears in the invocation trace
- [ ] Assistants A and B have distinct `assistant_id` and observably different behavior
- [ ] MCP `multiply` call appears in run steps for the subagent

### Test Plan
**Test Types:** Integration (two assistants vs real FastMCP + real server), API Contract (subagent delegation)
**Test Data:**
- Fixtures: running FastMCP (`:8000`) + runtime (`:2026`); two assistant configs
- Mocks: LLM via `FakeListChatModel` for deterministic tool-call chains; **real** FastMCP (not mocked)
**Edge Cases:**
- Shared thread → state isolation; subagent result not leaking internal tool messages; FastMCP down → error
  not loop

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** Transport spelling mismatch → silent empty toolset → AC-3 fails opaquely. (Spec §7)
  - **Mitigation:** Transport-handshake assertion; assert non-empty toolset before exercising the agent.

### Rollback Plan
N/A

---

## Unit: HITL Interrupt & Resume Flows (ID: U011)

**Status:** 🔵 Not Started
**Priority:** P1-High
**Type:** component
**Size Estimate:** Medium

### Goal
Implement and verify both HITL paths: SDK `interrupt_on` + `Command(resume=…)`, and the `human_review` node
emitting the `HumanInterrupt` shape for `agent-inbox`.

### Deliverables
- `graphs/configurable_deep_agent.py` `human_review` node (if not finalized in U006)
- `scripts/test_hitl_interrupt_resume.py`

### Requirements
- `deep` graph configured with `interrupt_on` so a run pauses at the review gate. (FR-17)
- Resume via SDK `Command(resume=…)`. (FR-17, AC-6)
- `human_review` node state emits the `HumanInterrupt` JSON shape `agent-inbox` expects. (FR-17, Spec 3.6)
- Script demonstrates interrupt → human edit → resume lifecycle. (AC-6)

### Dependencies
- **Depends On:** [U006, U007, U009]
- **Enables:** [U014, U015]
- **External Dependencies:** running runtime

### Acceptance Criteria
- [ ] First invoke returns state with `__interrupt__` present
- [ ] `Command(resume={"approved":True})` completes; `__interrupt__` absent in final state
- [ ] `approved=True` vs `approved=False` produce different final states
- [ ] `human_review` emits a schema-valid `HumanInterrupt` payload

### Test Plan
**Test Types:** Unit (interrupt logic), Integration (full interrupt-resume cycle)
**Test Data:**
- Fixtures: graph with `human_review` + `interrupt_on`; thread config with `thread_id`
- Mocks: `FakeListChatModel`; **real** `InMemorySaver` (needed to test checkpoint/resume)
**Edge Cases:**
- Resume with `approved=false` → rejection branch; interrupt mid-multi-step run; resume on non-interrupted
  thread → clear error

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** Mixing deepagents `interrupt_on` with a prebuilt `human_review` node enlarges #569 exposure. (S1)
  - **Mitigation:** Keep the `human_review` test node minimal; AC-6 needs only one working interrupt path.

### Rollback Plan
N/A

---

## Unit: agent-chat-ui Configuration & Connectivity (ID: U012)

**Status:** 🔵 Not Started
**Priority:** P1-High
**Type:** service
**Size Estimate:** Small

### Goal
Configure MIT `agent-chat-ui` to point at the local runtime with no LangSmith dependency; verify it streams
`chat`/`agent`/`deep` with tool calls + thread history.

### Deliverables
- `ui/agent-chat-ui/` (submodule or clone)
- `ui/agent-chat-ui/.env.local` (generated from compose env)
- `docker-compose.yml` updated with the `agent-chat-ui` service

### Requirements
- `NEXT_PUBLIC_API_URL=http://localhost:2026`, `NEXT_PUBLIC_ASSISTANT_ID`, auth scheme blank. (FR-13, Spec 3.6)
- Stream runs + render tool calls + thread history for all three graph IDs. (FR-13, AC-4)

### Dependencies
- **Depends On:** [U008, U009]
- **Enables:** [U014, U015]
- **External Dependencies:** `agent-chat-ui` (MIT) repo

### Acceptance Criteria
- [ ] `pnpm test` passes component tests
- [ ] Sending a message triggers a fetch to `NEXT_PUBLIC_API_URL`
- [ ] Mock SSE stream of 3 chunks renders 3 token increments
- [ ] E2E: user types "hello" → response appears within 5 s against live backend

### Test Plan
**Test Types:** Component (Next.js render), Integration (stream from 3 graphs), E2E (end-to-end stream)
**Test Data:**
- Fixtures: `.env.local`; Next.js test server; mock SSE server
- Mocks: `msw` for component/integration; real backend for E2E
**Edge Cases:**
- Wrong port → visible connection error; switching graph endpoints mid-session; backend 500 → error message;
  SSE closes mid-token → partial + indicator

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** UI hardcodes a LangSmith auth check at the JS layer. (S1 assumption)
  - **Mitigation:** Confirm `NEXT_PUBLIC_AUTH_SCHEME` blank works at M5; fork + patch if it enforces auth.

### Rollback Plan
N/A

---

## Unit: Deep-Agent Design Console (Next.js) (ID: U013)

**Status:** 🔵 Not Started
**Priority:** P1-High
**Type:** component
**Size Estimate:** Large

### Goal
Build the custom Next.js Design Console that authors an entire deep agent (name, model, system_prompt, MCP
servers, subagents) with live JSON preview, Save, and Run.

### Deliverables
- `ui/design-console/` (Next.js app)
- `src/types/deep_agent.ts` (`DeepAgentConfig`, `SubagentConfig` TS types)
- `src/components/DeepAgentForm.tsx`, `src/components/JsonPreview.tsx`, `src/app/page.tsx`
- `package.json` (pinned `@langchain/langgraph-sdk`)
- `docker-compose.yml` updated with the `design-console` service

### Requirements
- Form sections: Identity (name), Model, System prompt, Tools (MCP server URLs + tool checklist), Subagents
  (repeatable cards: name, description, prompt, optional model, "give MCP tools" toggle). (FR-10, Spec 3.5)
- Live JSON preview of the assembled `DeepAgentConfig`. (FR-10, FR-12)
- **Save** → `assistants.create`/`assistants.update` via `@langchain/langgraph-sdk` against `:2026`. (FR-11)
- **Run** → open `agent-chat-ui` at `/?assistantId=<id>`. (FR-11)
- Output conforms exactly to `DeepAgentConfig` / `SubagentConfig`. (FR-12, Spec 3.3)

### Dependencies
- **Depends On:** [U006, U008, U009]
- **Enables:** [U015]
- **External Dependencies:** `@langchain/langgraph-sdk` (JS)

### Acceptance Criteria
- [ ] `pnpm test` passes all component tests
- [ ] Editing any field updates a valid-JSON preview within one render cycle
- [ ] Save disabled when a required field is empty; Save posts a schema-valid `DeepAgentConfig`
- [ ] Run opens `agent-chat-ui` with the new `assistantId`
- [ ] `axe-core` scan returns 0 critical a11y violations

### Test Plan
**Test Types:** Component (form + reactive preview), Integration (Save/Run vs backend), Visual Regression, A11y
**Test Data:**
- Fixtures: default + partial `DeepAgentConfig`
- Mocks: `msw` for Save/Run; mock graph streaming for Run
**Edge Cases:**
- Empty required field → inline validation; preview stays valid JSON during editing; long input doesn't break
  layout; 422 on Save → field-level error; 500 on Run → error without crash

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** TS `DeepAgentConfig` drifts from the Python factory contract → factory rejects console output. (FR-12)
  - **Mitigation:** Single source-of-truth contract test asserting console JSON parses into the factory schema.

### Rollback Plan
N/A

---

## Unit: deep-agents-ui & agent-inbox Connectivity (ID: U014)

**Status:** 🔵 Not Started
**Priority:** P2-Medium
**Type:** service
**Size Estimate:** Small

### Goal
Configure `deep-agents-ui` (deep surface) and `agent-inbox` (HITL) against the local runtime; verify the
`HumanInterrupt` shape renders and is resumable from the inbox.

### Deliverables
- `ui/deep-agents-ui/` (submodule or clone)
- `ui/agent-inbox/` (submodule or clone)
- `docker-compose.yml` updated (or documented local-run config) for both UIs

### Requirements
- Both UIs env-driven via `NEXT_PUBLIC_API_URL`. (FR-14, Spec 3.6)
- `agent-inbox` renders `HumanInterrupt` (Accept/Edit/Respond/Ignore) and POSTs `HumanResponse` to resume.
  (FR-17, Spec 3.6)
- `deep-agents-ui` surfaces todos/subagents/virtual-FS files from state. (FR-14, Spec 3.6)

### Dependencies
- **Depends On:** [U008, U011, U012]
- **Enables:** [U015]
- **External Dependencies:** `deep-agents-ui`, `agent-inbox` (MIT) repos

### Acceptance Criteria
- [ ] `pnpm test` passes component tests in `agent-inbox`
- [ ] `HumanInterrupt` payload renders question text + Approve/Reject buttons
- [ ] Approve triggers a POST to the resume endpoint with the `HumanResponse` payload
- [ ] E2E HITL flow: interrupt card appears, user approves, card clears within 5 s

### Test Plan
**Test Types:** Component (interrupt banner render), Integration (resume submit), E2E (full HITL flow)
**Test Data:**
- Fixtures: mock `HumanInterrupt` payload; mock resume endpoint
- Mocks: `msw` for component/integration; real backend for E2E
**Edge Cases:**
- Multiple simultaneous interrupted runs as separate items; reject vs approve confirmations; resume 500 →
  retry option; expired interrupt state

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All tests implemented and passing
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** `deep-agents-ui`/`agent-inbox` containerization couples Node build caches to backend bring-up. (S1)
  - **Mitigation:** Run these UIs locally with manual Settings config; document in AGENTS.md; AC-9 "full stack"
    = runtime + mcp + agent-chat-ui.

### Rollback Plan
N/A

---

## Unit: Golden-Path End-to-End Validation (ID: U015)

**Status:** 🔵 Not Started
**Priority:** P1-High
**Type:** test
**Size Estimate:** Medium

### Goal
Execute the full AC-1…AC-9 checklist against the composed stack in a single reproducible run.

### Deliverables
- `scripts/e2e_golden_path.sh` (orchestrates checks, pass/fail per AC)
- `scripts/e2e_golden_path.py` (SDK calls for AC-1 … AC-7)
- `development/cr1/test_results/ac_checklist.md` (filled results table)

### Requirements
- AC-1 durable state + zero egress (restart survives; network monitor clean). (AC-1, NFR-1, NFR-4)
- AC-2 three build styles from one manifest. (AC-2, FR-3)
- AC-3 two `deep` assistants; one calls MCP `multiply` via subagent; differ. (AC-3)
- AC-4 assistants created/versioned; threads+runs listed + streamed in agent-chat-ui. (AC-4)
- AC-5 full UI authoring + Save + Run, no SDK script. (AC-5)
- AC-6 HITL interrupt + resume. (AC-6)
- AC-7 stateless `runs.wait(None,…)` returns result, no thread. (AC-7)
- AC-8 license-clean (grep confirms no keys). (AC-8, NFR-2)
- AC-9 `docker compose up` from scratch all-healthy. (AC-9, NFR-5)

### Dependencies
- **Depends On:** [U009, U010, U011, U012, U013, U014]
- **Enables:** []
- **External Dependencies:** full composed stack

### Acceptance Criteria
- [ ] `pytest tests/e2e/test_golden_path.py` passes all nine AC functions
- [ ] AC-6 `GET :2026/docs` returns 200 with all graph IDs
- [ ] AC-7 interrupted thread transitions to `done` after `Command(resume=…)`
- [ ] AC-8 grep finds no LangSmith/Cloud license keys in any env or image layer
- [ ] AC-9 cold `docker compose up` completes with all healthchecks green

### Test Plan
**Test Types:** E2E (full stack, all ACs), Performance (latency budgets)
**Test Data:**
- Fixtures: `conftest.py` starting all services; unique `thread_id` generator; canned prompts per AC
- Mocks: server-level `FAKE_LLM=true` for deterministic, egress-free runs; **real** FastMCP
**Edge Cases:**
- Cold-start ordering in CI; per-test isolation via unique thread IDs; pre-flight abort if any service down

### Definition of Done
- [ ] Acceptance criteria met
- [ ] All nine ACs pass and recorded in `ac_checklist.md`
- [ ] No skipped or flaky tests

### Risks and Mitigations
- **Risk:** A late-discovered AC failure (esp. AC-1 egress) blocks sign-off.
  - **Mitigation:** Run AC-1/AC-7 checks at M3 (within U007), not only at the terminal gate.

### Rollback Plan
N/A

---

## Dependency Graph

```
U001 (root) ──┬─► U002 ─┐
              ├─► U003 ─┴─► U005 ─┬─► U007 (PIVOTAL GATE) ─┬─► U009 ─┬─► U011 ─┐
              └─► U004 ─┬─► U006 ─┘                        │         ├─► U012 ─┼─► U014 ─┐
                       └────────► U008 ───────────────────┤         └─► U013 ─┘         │
                                  U006 ───────────────────┴─► U010 ──────────────────────┤
                                                                                          ▼
                                                                                        U015 (TERMINAL GATE)
```

- U001 → []
- U002 → [U001]; U003 → [U001]; U004 → [U001]
- U005 → [U002, U003]
- U006 → [U001, U004]
- U007 → [U005, U006]  ← **pivotal gate (Aegra parity; failure → Option D fallback)**
- U008 → [U005, U004]
- U009 → [U007, U008]
- U010 → [U006, U007, U008]
- U011 → [U006, U007, U009]
- U012 → [U008, U009]
- U013 → [U006, U008, U009]
- U014 → [U008, U011, U012]
- U015 → [U009, U010, U011, U012, U013, U014]  ← **terminal acceptance gate**

**Critical path:** U001 → U004/U002/U003 → U005/U006 → **U007** → U009 → U011/U013 → U014 → U015.

**Option-D blast radius:** if U007 fails its parity check, the wire-contract swap cascades through U008–U015
(10 of 15 units). Mitigated by isolating the Aegra adapter inside U005 (one-module swap) and pre-defining the
Option-D interface contract *before* U007 runs.

---

## Test Strategy

**Test types by IMPLEMENTATION_TYPE (backend+frontend):** backend → Unit, Integration, API Contract,
Performance; frontend → Component, Integration, E2E, Visual Regression, A11y.

> **Note:** `AGENTS.md` ships as a template with no concrete commands. The commands below are the recommended
> harness; populating `AGENTS.md` with them is an explicit deliverable of U001.

| Layer | Recommended command | Units |
|---|---|---|
| Python unit/integration | `pytest tests/` (with `pytest-asyncio`) | U001–U011 |
| MCP/server smoke | `python scripts/m3_parity_check.py`, `python -m mcp_server.math_server` | U004, U005, U007 |
| Infra | `docker compose up --wait`, `hadolint` | U008 |
| Frontend | `pnpm test`, `pnpm exec playwright test` (E2E + `--project=visual`), `axe-core` | U012–U014 |
| Golden path | `pytest tests/e2e/test_golden_path.py -v` | U015 |

**Cross-cutting mocking strategy:**
- **No egress in CI:** mock the model client (`FakeListChatModel`) or set server-level `FAKE_LLM=true`. (NFR-1)
- **Checkpoint/resume tests:** use a **real** `InMemorySaver` (not mocked) to exercise actual persist/resume.
- **MCP integration:** use the **real** FastMCP server (U004) — never mock the transport, since transport
  spelling is itself a tested risk. (Spec §7)
- **SDK management tests:** VCR cassettes / `respx` for unit; live server for smoke.
- **Frontend:** `msw` for component/integration; real backend for E2E only.

Per-unit happy-path / edge-case / error-case coverage, fixtures, and testable acceptance criteria are detailed
in each unit's **Test Plan** above.

---

## Assumptions and Risks

### Assumptions (Unavoidable)
- **Aegra exists & is wire-compatible:** Aegra (Apache-2.0) is installable and supports `/assistants`,
  `/threads`, `/runs` (SSE), per-assistant `config.configurable` passthrough, and async-factory registration.
  *Validate:* install + run U007 parity script before M4. *Risk if wrong:* entire primary path invalid →
  Option D from scratch (project-level risk).
- **`deepagents==0.6.10` exposes `system_prompt`:** the factory + `DeepAgentConfig` depend on the parameter
  being `system_prompt` not `instructions`. *Validate:* `scripts/verify_signature.py` at M0. *Risk:* AC-3/AC-5
  block; schema revision across factory + console TS + spec §3.3.
- **`langchain-mcp-adapters` accepts `{"transport":"http","url":…}` and `get_tools()` is async.** *Validate:*
  standalone smoke with `InMemorySaver` at M0/M1. *Risk:* MCP wiring silently returns empty tools; AC-3 fails.
- **The three MIT UIs run against a self-hosted endpoint with blank auth.** *Validate:* clone + connect at M5;
  fork + patch if any enforces LangSmith auth at the JS layer (highest risk: `agent-inbox`).
- **Redis 7 (RSALv2/SSPL) is acceptable under NFR-2** ("OSS-only MIT/Apache-2.0"). *Validate:* confirm with the
  license stakeholder. *Risk:* substitute Valkey/Dragonfly; changes compose + Aegra Redis config.

### Ambiguities (Recommended resolutions — no spec edit required for a draft spike)
- **Store in Option D:** scope Store (pgvector) **out** of Option D for the spike; FR-1's "Store" applies to
  Aegra. (S1)
- **Async factory support:** add an M0 standalone `asyncio.run(make_graph({}))` check before Aegra wiring. (S1)
- **UI containerization:** containerize only `agent-chat-ui`; run `deep-agents-ui` + `agent-inbox` locally with
  manual Settings; AC-9 "full stack" = runtime + mcp + agent-chat-ui. (S1)
- **`human_review` placement:** keep a minimal dedicated HITL test path; AC-6 needs only one working interrupt
  path, limiting #569 exposure. (S1)

### Spec Gaps (documented; not implementation-blocking for a draft spike)
These were flagged by gap analysis and are tracked as open items rather than spec edits, because the
Aegra-vs-Option-D outcome and Store-embedding choice are *intentional* Spec §8 open questions resolved at M3:
- `AGENTS.md` has no concrete test/build commands → resolved by U001 deliverable.
- Model-provider API-key env var unspecified → `.env.example` (U001) defines `ANTHROPIC_API_KEY`/`OPENAI_API_KEY`.
- `store.index` embed model can egress if `OPENAI_BASE_URL` unset → U008 drops `store.index` or fails fast.
- M0–M8 milestones live only in README → milestone mapping reproduced in this plan's Overview.
- `server_d/` fallback lacks table schema → define minimal `assistants/threads/runs` schema only if U007 fails.

### Top Risks (from Spec §7 + analysis)
| Risk | Units | Mitigation |
|---|---|---|
| Aegra endpoint parity (primary) | U005, U006, U007 | Early contract tests; adapter isolation; Option-D contract pre-defined |
| Option-D blast radius (10/15 units) | U005, U007–U015 | One-module adapter swap behind internal interface |
| Per-assistant config not reaching factory | U006, U007, U010, U013 | Parameterized config fixture in U007; config as first-class param in U006 |
| deepagents #569 (`runtime.context==None`) | U006, U010, U015 | Bake subagents at build; unit-inspect dicts; re-check 0.6.10 |
| Dependency isolation (shared image) | U001, U004, U006, U008 | `pip check` at M2; split images/venvs if needed |
| MCP transport spelling | U004, U006, U010 | Shared transport constant; handshake assertion |
| Model egress via `OPENAI_BASE_URL` | U006, U008, U010, U015 | Compose healthcheck asserts var; factory fails fast if unset |

---

## Traceability Matrix

### Spec Section → Units
| Spec | Units |
|---|---|
| 3.1 Runtime server | U001, U005, U007 |
| 3.2 Hosted graphs | U002, U003 |
| 3.3 Deep agent + DeepAgentConfig | U006, U010 |
| 3.4 MCP server | U001, U004, U006, U010 |
| 3.5 Design Console | U013 |
| 3.6 Run/test/HITL UIs | U011, U012, U014 |
| 3.7 Management surface | U007, U009 |
| 3.8 Deployment | U005, U008 |

### FR → Units
FR-1 [U005,U007] · FR-2 [U005] · FR-3 [U002,U003,U005] · FR-4 [U002,U003] · FR-5 [U006,U010] ·
FR-6 [U006,U010] · FR-7 [U006,U010] · FR-8 [U004] · FR-9 [U006,U010] · FR-10 [U013] · FR-11 [U013] ·
FR-12 [U013] · FR-13 [U012] · FR-14 [U014] · FR-15 [U009] · FR-16 [U009] · FR-17 [U006,U011,U014] · FR-18 [U008]

### NFR → Units
NFR-1 [U005,U007,U008] · NFR-2 [U008] · NFR-3 [U008] · NFR-4 [U007,U010] · NFR-5 [U008] · NFR-6 [U005]

### AC → Units
AC-1 [U005,U007,U010,U015] · AC-2 [U002,U003,U015] · AC-3 [U006,U010,U015] · AC-4 [U009,U012,U015] ·
AC-5 [U013,U015] · AC-6 [U011,U014,U015] · AC-7 [U007,U009,U015] · AC-8 [U008,U015] · AC-9 [U008,U015]

### Coverage Validation
- Spec sections (3.1–3.8): 8 / 8 mapped — **unmapped: None**
- FRs: 18 / 18 mapped — **unmapped: None**
- NFRs: 6 / 6 mapped — **unmapped: None**
- ACs: 9 / 9 mapped — **unmapped: None**
- **Coverage: 100%**

### Reverse Traceability (Unit → Spec → Test Types)
| Unit | Spec refs | Test types |
|---|---|---|
| U001 | 3.1, 3.4, 6 | Static analysis, dependency-resolution smoke |
| U002 | 3.2, FR-3/4 | Unit, compilation, invocation integration |
| U003 | 3.2, FR-3/4 | Unit, tool-call integration |
| U004 | 3.4, FR-8 | Unit, MCP protocol compliance, tool invocation |
| U005 | 3.1, 3.8, FR-1/2/3, NFR-1/6 | Integration, manifest schema, server health |
| U006 | 3.3, 3.4, FR-5/6/7/9/17 | Unit, factory instantiation, MCP integration |
| U007 | 3.1, 3.7, §7, AC-1/7, NFR-1/4 | Integration, protocol conformance, parity |
| U008 | 3.8, FR-18, NFR-1/2/3/5 | Infra, container health, compose smoke |
| U009 | 3.7, FR-15/16, AC-4 | Integration, SDK smoke, management round-trip |
| U010 | 3.3, 3.4, FR-5/6/7/9, AC-3 | E2E integration, MCP invocation, tool chain |
| U011 | 3.6, FR-17, AC-6 | Unit, interrupt/resume, state persistence |
| U012 | 3.6, FR-13, AC-4 | Component, chat interaction, E2E |
| U013 | 3.5, FR-10/11/12, AC-5 | Component, save/run integration, visual, a11y |
| U014 | 3.6, FR-14/17, AC-6 | Component, inbox routing, HITL flow E2E |
| U015 | §5, AC-1..AC-9 | E2E, golden-path acceptance suite |

---

## Implementation Order

1. **U001** — Root scaffolding/deps; nothing else can start. Validate Python dependency isolation here (M2 risk).
2. **U002** — Chat StateGraph; parallel with U003/U004. Unblocks U005.
3. **U003** — React Agent; parallel with U002. Unblocks U005.
4. **U004** — FastMCP Math Server; parallel with U002/U003. Centralize the transport constant. Unblocks U006/U008.
5. **U005** — Manifest & Aegra server; isolate the Aegra adapter behind an internal interface now; write early
   contract tests.
6. **U006** — Deep Agent Factory; can overlap U005. Validate per-assistant config threading + subagent baking (#569).
7. **U007** — **M3 Aegra Parity Verification — PIVOTAL GATE.** Do not start U009/U010/U011 until green. On
   failure, execute the Option-D adapter swap in U005 and record in `DECISIONS.md`.
8. **U008** — Docker Compose Infra; can run in parallel with U007. Assert `OPENAI_BASE_URL` forwarding + dep isolation.
9. **U009** — Management SDK Scripts; second-order gate; unblocks U011/U012/U013/U015.
10. **U010** — MCP Deep Agent Integration Test; parallel with U009; include transport-handshake assertion.
11. **U011** — HITL Interrupt/Resume; parallel with U012/U013 once U009 is done.
12. **U012** — agent-chat-ui config; parallel with U011/U013.
13. **U013** — Design Console; parallel with U011/U012.
14. **U014** — deep-agents-ui + agent-inbox; after U011 + U012.
15. **U015** — Golden-Path E2E; terminal gate; all predecessors complete.

---

## Parallel Bundles

### Layer 1 (no dependencies)
- U001

### Layer 2 (depends only on Layer 1)
- U002, U003, U004

### Layer 3 (depends on Layer 2)
- U005 (← U002, U003), U006 (← U001, U004)

### Layer 4 (depends on Layer 3)
- U007 (← U005, U006) — **pivotal gate**; U008 (← U005, U004) can run concurrently with U007

### Layer 5 (depends on Layer 4 — start only after U007 is green)
- U009 (← U007, U008), U010 (← U006, U007, U008)

### Layer 6 (depends on Layer 5)
- U011 (← U006, U007, U009), U012 (← U008, U009), U013 (← U006, U008, U009)

### Layer 7 (depends on Layer 6)
- U014 (← U008, U011, U012)

### Layer 8 (terminal)
- U015 (← U009, U010, U011, U012, U013, U014)

> Note: U008 belongs to Layer 4 by dependency but gates Layer 5 alongside U007; it may be built concurrently
> with the U007 parity work to avoid idle time.

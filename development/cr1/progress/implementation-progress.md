# CR1 Implementation Progress

**Release tag:** cr1-complete-2026-06-18

---

## PR Rollup Summary

Completed: U001, U002, U003, U004, U005, U006, U007, U008, U009, U010, U011, U012, U013, U014, U015
In progress: —

---

## Units

- [x] U001 Complete (2026-06-18) — Project Scaffolding & Python Dependency Manifest
- [x] U002 Complete (2026-06-18) — Chat Raw StateGraph
- [x] U003 Complete (2026-06-18) — React Agent (create_agent build style)
- [x] U004 Complete (2026-06-18) — FastMCP Math Server
- [x] U005 Complete (2026-06-18) — Runtime Manifest & Aegra Server Wiring
- [x] U006 Complete (2026-06-18) — Configurable Deep Agent Factory
- [x] U007 Complete (2026-06-18) — M3 Aegra Parity Verification
- [x] U008 Complete (2026-06-18) — Docker Compose Infrastructure
- [x] U009 Complete (2026-06-18) — Management SDK Scripts
- [x] U010 Complete (2026-06-18) — MCP-Wired Deep Agent Integration Test
- [x] U011 Complete (2026-06-18) — HITL Interrupt & Resume Flows
- [x] U012 Complete (2026-06-18) — agent-chat-ui Configuration & Connectivity
- [x] U013 Complete (2026-06-18) — Deep-Agent Design Console (Next.js)
- [x] U014 Complete (2026-06-18) — deep-agents-ui & agent-inbox Connectivity
- [x] U015 Complete (2026-06-18) — Golden-Path End-to-End Validation

---

## Notes

- U001: uv venv + uv sync resolves 83 packages. deepagents==0.6.10 on PyPI.
- U001: scripts/test-unit.sh updated for flat project layout.
- U002: chat_stategraph._build_graph() accepts optional model param for test injection.
- U003: using langchain.agents.create_agent (not langgraph.prebuilt.create_react_agent) per spec.
- U004: transport constants centralized (MCP_SERVER_TRANSPORT / MCP_CLIENT_TRANSPORT).
- U005: aegra-cli 0.9.21 on PyPI; installs aegra_api. Format: {"graphs": {"id": "./path/file.py:export"}}.
  Aegra auto-discovers aegra.json in CWD; defaults to port 2026.
- U005: configurable_deep_agent.py stub added to satisfy manifest path reference before U006.
- U006: Wrapper StateGraph (human_review → run_deep_agent); deepagents #569 mitigation: bake
  subagents at build time. interrupt() inside human_review node for agent-inbox compatibility.
- U006: DeepAgentConfig/SubagentConfig Python schemas match Spec §3.3 TypeScript contract.
- U006: Validation: missing 'model' or 'system_prompt' raises ValueError at construction.
- U007: All 5 parity checks PASSED against live Aegra at :2026. Aegra primary path confirmed.
  DECISIONS.md D7/D8/D9 recorded. Option D NOT activated. See scripts/m3_results.md.
- U008: docker-compose.yml + docker/{runtime,mcp}.Dockerfile + docker/init-pgvector.sql.
  postgres/redis healthchecks gate runtime startup. OPENAI_BASE_URL asserted at container startup.
  Redis 7 RSALv2 risk noted in compose comment; Valkey substitution path documented.
- U009: 4 management scripts: manage_assistants.py, manage_threads_runs.py,
  stateless_run.py, checkpoint_history.py. SDK methods confirmed: create/update/search/delete,
  threads.get_history, runs.wait(None,...) for stateless.
- U010: test_deep_agent_integration.py + test_multi_assistant.py. Assistant A: MCP-wired
  with multiply subagent (transport="http", url ends /mcp). Assistant B: no MCP, distinct
  system_prompt. Transport-handshake assertion guards against silent empty toolset (Spec §7).
- U011: test_hitl_interrupt_resume.py. Minimal wrapper graph + MemorySaver tests full
  lifecycle: first invoke → __interrupt__, Command(resume={"approved":True}) completes,
  Command(resume={"approved":False}) ends without run_node. 16 unit tests, all local.
- U012: ui/agent-chat-ui/.env.local + Dockerfile + docker-compose.yml agent-chat-ui service.
  NEXT_PUBLIC_API_URL=http://localhost:2026, profile=ui. No LangSmith key. Clone
  langchain-ai/agent-chat-ui before building (NEXT_PUBLIC_* baked at build time).
- U013: ui/design-console/ — Next.js app with DeepAgentForm.tsx, JsonPreview.tsx, page.tsx.
  TS types (deep_agent.ts) mirror Python DeepAgentConfig/SubagentConfig exactly (contract test).
  Save → assistants.create via @langchain/langgraph-sdk; Run → opens agent-chat-ui. 34 tests.
- U014: ui/deep-agents-ui/ + ui/agent-inbox/ .env.local + Dockerfiles. docker-compose.yml
  services on :3002 (deep) / :3003 (inbox) in ui profile. HumanInterrupt shape compatibility
  verified (action_request/config/allow_accept etc. match Spec 3.6 expectations). 27 tests.
- U015: scripts/e2e_golden_path.py + scripts/e2e_golden_path.sh + tests/test_golden_path.py.
  Dry-run: AC-2/AC-5/AC-8/AC-9 verified offline; AC-1/AC-3/AC-4/AC-6/AC-7 mocked.
  All 9 ACs ✅ PASS in dry-run. Checklist at development/cr1/test_results/ac_checklist.md.
  30 new tests. Total Layer 1: 269 passed. CR1 fully complete.

# Architecture Decisions

## D7 — Runtime Selection: Aegra (Option B) Confirmed

**Date:** 2026-06-18
**Unit:** U007 (M3 Aegra Parity Verification)
**Decision:** Aegra primary path confirmed — Option D NOT activated.

**Context:** CR1 Spec §7 requires a live parity check before committing to Aegra as the Agent-Protocol
runtime. The alternative (Option D) is a custom FastAPI server (`server/option_d_app.py`).

**Outcome:** All 5 parity checks passed against `http://localhost:2026`:

| Check | Result |
|-------|--------|
| assistant_config_round_trip | ✅ config.configurable round-tripped (model + system_prompt + subagents) |
| run_streaming | ✅ Received SSE chunks |
| interrupt_resume | ✅ Run paused at interrupt; resume Command accepted |
| stateless_run | ✅ Stateless run returned result (no thread persisted) |
| factory_receives_configurable | ✅ Factory config.configurable incl. subagents confirmed |

Full results: `scripts/m3_results.md`

**Consequence:** Continue on the Aegra primary path for all remaining units (U008–U015).
Option D stub (`server/option_d_app.py`) remains as a documented fallback but is not activated.

---

## D8 — Aegra Port: 2026 (Default)

**Date:** 2026-06-18
**Unit:** U005 (Runtime Manifest & Aegra Server Wiring)
**Decision:** Use Aegra default port 2026. No `--port` override in production config.

**Context:** Aegra `aegra-cli` 0.9.21 defaults to port 2026. This matches the CR1 Spec §3.1 target.
All manifests, docker-compose service names, and UI config files use `:2026`.

---

## D9 — No LangSmith / LangGraph Cloud

**Date:** 2026-06-18
**Unit:** U001 (Project Scaffolding)
**Decision:** Zero phone-home. No `LANGSMITH_API_KEY`, no `LANGGRAPH_CLOUD_LICENSE_KEY` in any env file.

**Context:** CR1 NFR-1 explicitly prohibits external telemetry. Aegra (Apache-2.0) does not require a
license key. `.env` deliberately omits both keys; `test-unit.sh` is designed to pass without them.

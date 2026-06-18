# CR1 Implementation Progress

**Release tag:** (pending — set when all units are [x])

---

## PR Rollup Summary

Completed: U001 (Project Scaffolding & Python Dependency Manifest)
In progress: —

---

## Units

- [x] U001 Complete (2026-06-18) — Project Scaffolding & Python Dependency Manifest
- [ ] U002 Not started — Chat Raw StateGraph
- [ ] U003 Not started — React Agent (create_agent build style)
- [ ] U004 Not started — FastMCP Math Server
- [ ] U005 Not started — Runtime Manifest & Aegra Server Wiring
- [ ] U006 Not started — Configurable Deep Agent Factory
- [ ] U007 Not started — M3 Aegra Parity Verification
- [ ] U008 Not started — Docker Compose Infrastructure
- [ ] U009 Not started — Management SDK Scripts
- [ ] U010 Not started — MCP-Wired Deep Agent Integration Test
- [ ] U011 Not started — HITL Interrupt & Resume Flows
- [ ] U012 Not started — agent-chat-ui Configuration & Connectivity
- [ ] U013 Not started — Deep-Agent Design Console (Next.js)
- [ ] U014 Not started — deep-agents-ui & agent-inbox Connectivity
- [ ] U015 Not started — Golden-Path End-to-End Validation

---

## Notes

- U001: uv venv + uv sync resolves 83 packages cleanly. `mcp[fastmcp]` and `langchain-mcp-adapters` installed
  successfully via PyPI. `deepagents==0.6.10` already available at exact spec-pinned version.
- U001: scripts/test-unit.sh updated to support flat project layout (no backend/frontend subdirs).
- U001: pytest-cov not installed; removed --no-cov flag from test-unit.sh (no-op without the plugin).

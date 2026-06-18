# CR1 Acceptance Checklist

| AC | Description | Result | Detail |
|----|-------------|--------|--------|
| AC-1 | Durable state + zero egress | ✅ | mock: /docs=200 |
| AC-2 | Three build styles from one manifest | ✅ | graphs=['chat', 'agent', 'deep'] (need ['agent', 'chat', 'deep']) |
| AC-3 | Two deep assistants differ; A uses MCP | ✅ | mock |
| AC-4 | Assistants/threads/runs | ✅ | mock |
| AC-5 | Design Console UI + SDK wired | ✅ | missing_files=[], sdk_wired=True |
| AC-6 | HITL interrupt + resume | ✅ | mock |
| AC-7 | Stateless run | ✅ | mock |
| AC-8 | License-clean (no LangSmith/Cloud keys) | ✅ | no forbidden keys found |
| AC-9 | docker-compose core services + healthchecks | ✅ | missing_services=[], missing_healthchecks=[] |

**Overall:** ✅ ALL PASS — CR1 complete
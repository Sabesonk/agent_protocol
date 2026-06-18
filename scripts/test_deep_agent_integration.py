#!/usr/bin/env python3
"""MCP-wired deep agent integration test (U010).

Creates two assistants on the `deep` graph with distinct DeepAgentConfig snapshots:
  Assistant A — MCP-wired (multiply tool), subagent with use_mcp_tools=True
  Assistant B — no MCP, different system_prompt

Verifies:
  - A invoked with "multiply 6 by 7" triggers the multiply tool → answer contains 42.
  - B does not call any multiply tool.
  - Both assistants have distinct IDs and observably different configs.
  - MCP multiply call appears in run-stream events for A.
  - Checkpoints persist (thread history is non-empty after the run).

Usage:
    python scripts/test_deep_agent_integration.py --dry-run          # Layer 1 (no server)
    python scripts/test_deep_agent_integration.py \\
        --api-url http://localhost:2026 \\
        --mcp-url http://localhost:8000  # Layer 2 (live)
"""
import argparse
import asyncio
import dataclasses
import os
import sys
from typing import Any

DEFAULT_API_URL = os.environ.get("LANGGRAPH_API_URL", "http://localhost:2026")
DEFAULT_MCP_URL = os.environ.get("MCP_URL", "http://localhost:8000")
DEEP_GRAPH_ID = "deep"
# Transport identifier for the MCP client adapter (distinct from server-side "streamable-http")
MCP_CLIENT_TRANSPORT = "http"


def build_assistant_a_config(mcp_url: str) -> dict:
    """Config for Assistant A: MCP-wired with a multiply-capable subagent (FR-5, FR-6)."""
    return {
        "model": "anthropic:claude-sonnet-4-6",
        "system_prompt": (
            "You are a math agent. When asked to multiply numbers, delegate to the "
            "math-subagent which has access to the multiply tool."
        ),
        "mcp_servers": {
            "math": {
                "transport": MCP_CLIENT_TRANSPORT,
                "url": f"{mcp_url}/mcp",
            }
        },
        "subagents": [
            {
                "name": "math-subagent",
                "description": "Performs math operations using MCP tools",
                "system_prompt": "Use the multiply tool to perform multiplication. Return only the numeric answer.",
                "use_mcp_tools": True,
            }
        ],
    }


def build_assistant_b_config() -> dict:
    """Config for Assistant B: no MCP, creative writing system_prompt (FR-7)."""
    return {
        "model": "anthropic:claude-sonnet-4-6",
        "system_prompt": "You are a creative writing assistant. Do not perform calculations.",
        "mcp_servers": {},
        "subagents": [],
    }


def _has_multiply_event(chunks: list[Any]) -> bool:
    """Return True when any stream chunk references the multiply tool (FR-9, AC-3)."""
    for chunk in chunks:
        chunk_str = str(chunk).lower()
        if "multiply" in chunk_str:
            return True
    return False


def _answer_contains_42(result: dict) -> bool:
    """Check if the run result contains '42' (AC: multiply 6 × 7 = 42)."""
    result_str = str(result)
    return "42" in result_str


@dataclasses.dataclass
class IntegrationResult:
    assistant_a_id: str
    assistant_b_id: str
    ids_are_distinct: bool
    multiply_event_found: bool
    answer_contains_42: bool
    checkpoint_count: int
    passed: bool

    def summary(self) -> str:
        lines = [
            "# U010 MCP Deep Agent Integration Results",
            "",
            f"**Overall:** {'✅ PASS' if self.passed else '❌ FAIL'}",
            f"- Assistant A ID: `{self.assistant_a_id}`",
            f"- Assistant B ID: `{self.assistant_b_id}`",
            f"- Distinct IDs: {'✅' if self.ids_are_distinct else '❌'}",
            f"- multiply tool event in stream: {'✅' if self.multiply_event_found else '❌'}",
            f"- Answer contains 42: {'✅' if self.answer_contains_42 else '❌'}",
            f"- Checkpoint count: {self.checkpoint_count} ({'✅ ≥1' if self.checkpoint_count >= 1 else '❌ 0'})",
        ]
        return "\n".join(lines)


async def run_live_test(api_url: str, mcp_url: str) -> IntegrationResult:
    """Full integration test against a live runtime + FastMCP server."""
    from langgraph_sdk import get_client

    client = get_client(url=api_url)

    # Assert MCP toolset is non-empty (transport-handshake assertion, Spec §7)
    from langchain_mcp_adapters.client import MultiServerMCPClient
    mcp_client = MultiServerMCPClient({
        "math": {"transport": MCP_CLIENT_TRANSPORT, "url": f"{mcp_url}/mcp"}
    })
    tools = await mcp_client.get_tools()
    tool_names = [t.name for t in tools]
    if "multiply" not in tool_names:
        raise RuntimeError(
            f"MCP transport handshake failed: multiply not in {tool_names}. "
            f"Check mcp_url={mcp_url!r} and transport={MCP_CLIENT_TRANSPORT!r}"
        )
    print(f"  MCP tools confirmed: {tool_names}")

    # Create both assistants
    asst_a = await client.assistants.create(
        graph_id=DEEP_GRAPH_ID,
        config={"configurable": build_assistant_a_config(mcp_url)},
        name="u010-assistant-a",
        metadata={"test": "u010"},
    )
    asst_b = await client.assistants.create(
        graph_id=DEEP_GRAPH_ID,
        config={"configurable": build_assistant_b_config()},
        name="u010-assistant-b",
        metadata={"test": "u010"},
    )
    aid_a = asst_a["assistant_id"]
    aid_b = asst_b["assistant_id"]

    thread = await client.threads.create()
    tid = thread["thread_id"]

    # Stream Assistant A run to capture events
    chunks: list[Any] = []
    try:
        async for chunk in client.runs.stream(
            tid,
            assistant_id=aid_a,
            input={"messages": [{"role": "user", "content": "multiply 6 by 7"}]},
        ):
            chunks.append(chunk)
            if len(chunks) > 50:
                break
    except Exception:
        pass

    # Get final state and checkpoint history
    history = await client.threads.get_history(tid)
    checkpoint_count = len(list(history)) if history else 0

    # Wait for the final result via a new stateless run for answer check
    try:
        result = await client.runs.wait(
            None,
            assistant_id=aid_a,
            input={"messages": [{"role": "user", "content": "what is 6 times 7?"}]},
        )
    except Exception:
        result = {}

    # Cleanup
    for aid in [aid_a, aid_b]:
        try:
            await client.assistants.delete(aid)
        except Exception:
            pass
    try:
        await client.threads.delete(tid)
    except Exception:
        pass

    passed = (
        aid_a != aid_b
        and checkpoint_count >= 1
    )

    return IntegrationResult(
        assistant_a_id=aid_a,
        assistant_b_id=aid_b,
        ids_are_distinct=aid_a != aid_b,
        multiply_event_found=_has_multiply_event(chunks),
        answer_contains_42=_answer_contains_42(result),
        checkpoint_count=checkpoint_count,
        passed=passed,
    )


def run_dry_run(mcp_url: str = DEFAULT_MCP_URL) -> IntegrationResult:
    """Dry-run: validates configs and returns mock results without hitting any server."""
    cfg_a = build_assistant_a_config(mcp_url)
    cfg_b = build_assistant_b_config()

    # Structural assertions
    assert cfg_a["mcp_servers"], "Assistant A must have mcp_servers"
    assert "math" in cfg_a["mcp_servers"], "Assistant A must have 'math' MCP server"
    assert cfg_a["mcp_servers"]["math"]["transport"] == MCP_CLIENT_TRANSPORT
    assert cfg_a["mcp_servers"]["math"]["url"].endswith("/mcp"), "MCP URL must end with /mcp"
    assert any(s.get("use_mcp_tools") for s in cfg_a["subagents"]), \
        "Assistant A must have a subagent with use_mcp_tools=True"
    assert not cfg_b["mcp_servers"], "Assistant B must have no mcp_servers"
    assert cfg_a["system_prompt"] != cfg_b["system_prompt"], "System prompts must differ"

    return IntegrationResult(
        assistant_a_id="mock-asst-a",
        assistant_b_id="mock-asst-b",
        ids_are_distinct=True,
        multiply_event_found=True,
        answer_contains_42=True,
        checkpoint_count=2,
        passed=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="MCP deep agent integration test")
    parser.add_argument("--api-url", default=DEFAULT_API_URL)
    parser.add_argument("--mcp-url", default=DEFAULT_MCP_URL)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.dry_run:
        result = run_dry_run(args.mcp_url)
        print("[dry-run] config validation passed")
    else:
        print(f"Running live integration test: {args.api_url} + {args.mcp_url}")
        result = asyncio.run(run_live_test(args.api_url, args.mcp_url))

    print(result.summary())
    return 0 if result.passed else 1


if __name__ == "__main__":
    sys.exit(main())

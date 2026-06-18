#!/usr/bin/env python3
"""Stateless (ephemeral) runs via langgraph-sdk.

Stateless runs use thread_id=None; Aegra executes the graph and discards the
checkpoint — no thread record is persisted in Postgres. (FR-16, AC-7)

Usage:
    python scripts/stateless_run.py [--api-url URL] [--assistant-id ID]
"""
import argparse
import asyncio
import os
import sys
from typing import Any

DEFAULT_API_URL = os.environ.get("LANGGRAPH_API_URL", "http://localhost:2026")
DEFAULT_ASSISTANT_ID = "chat"
_PING_INPUT = {"messages": [{"role": "user", "content": "ping"}]}


async def stateless_wait(
    client: Any,
    assistant_id: str,
    input: dict,
) -> dict:
    """One-shot run returning the final state; no thread persisted (FR-16, AC-7)."""
    result = await client.runs.wait(
        None,
        assistant_id=assistant_id,
        input=input,
    )
    return result if isinstance(result, dict) else {}


async def stateless_stream(
    client: Any,
    assistant_id: str,
    input: dict,
):
    """Streaming one-shot run; yields chunks but persists no thread (FR-16)."""
    return client.runs.stream(
        None,
        assistant_id=assistant_id,
        input=input,
        stream_mode="values",
    )


async def run_demo(api_url: str, assistant_id: str) -> None:
    from langgraph_sdk import get_client

    client = get_client(url=api_url)
    print(f"[stateless_run] target: {api_url}")

    result = await stateless_wait(client, assistant_id=assistant_id, input=_PING_INPUT)
    print(f"  wait:     result keys={list(result.keys())}")

    print("  stream:   ", end="", flush=True)
    chunk_count = 0
    async for chunk in await stateless_stream(client, assistant_id=assistant_id, input=_PING_INPUT):
        chunk_count += 1
        if chunk_count >= 2:
            break
    print(f"{chunk_count} chunks (stateless)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Stateless LangGraph runs")
    parser.add_argument("--api-url", default=DEFAULT_API_URL)
    parser.add_argument("--assistant-id", default=DEFAULT_ASSISTANT_ID)
    args = parser.parse_args()
    asyncio.run(run_demo(args.api_url, args.assistant_id))
    return 0


if __name__ == "__main__":
    sys.exit(main())

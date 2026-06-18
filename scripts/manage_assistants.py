#!/usr/bin/env python3
"""Manage LangGraph assistants via langgraph-sdk.

Operations: create, update (versioning), search/list, delete.
API URL defaults to LANGGRAPH_API_URL env var or http://localhost:2026.

Usage:
    python scripts/manage_assistants.py [--api-url URL] [--graph-id GRAPH_ID]
"""
import argparse
import asyncio
import os
import sys
from typing import Any

DEFAULT_API_URL = os.environ.get("LANGGRAPH_API_URL", "http://localhost:2026")
DEFAULT_GRAPH_ID = "chat"
_DEMO_ASSISTANT_NAME = "sdk-demo-assistant"


async def create_assistant(
    client: Any,
    graph_id: str,
    config: dict,
    name: str,
    metadata: dict | None = None,
) -> dict:
    """Create a new assistant with a configurable snapshot (FR-15)."""
    return await client.assistants.create(
        graph_id=graph_id,
        config={"configurable": config},
        name=name,
        metadata=metadata or {},
    )


async def update_assistant(client: Any, assistant_id: str, config: dict) -> dict:
    """Update an assistant config snapshot; Aegra auto-increments the version (FR-15)."""
    return await client.assistants.update(
        assistant_id,
        config={"configurable": config},
    )


async def search_assistants(client: Any, graph_id: str | None = None) -> list[dict]:
    """Search assistants, optionally filtering by graph_id (FR-15)."""
    kwargs: dict[str, Any] = {}
    if graph_id:
        kwargs["graph_id"] = graph_id
    result = await client.assistants.search(**kwargs)
    # SDK returns list[Assistant] or AssistantsSearchResponse (array mode)
    return list(result) if result else []


async def delete_assistant(client: Any, assistant_id: str) -> None:
    """Delete an assistant by ID."""
    await client.assistants.delete(assistant_id)


async def run_demo(api_url: str) -> None:
    from langgraph_sdk import get_client

    client = get_client(url=api_url)
    print(f"[manage_assistants] target: {api_url}")

    assistant = await create_assistant(
        client,
        graph_id=DEFAULT_GRAPH_ID,
        config={"model": "anthropic:claude-sonnet-4-6"},
        name=_DEMO_ASSISTANT_NAME,
    )
    aid = assistant["assistant_id"]
    print(f"  created:  {aid}")

    updated = await update_assistant(
        client,
        aid,
        config={"model": "anthropic:claude-sonnet-4-6", "note": "v2"},
    )
    version = updated.get("version", "?")
    print(f"  updated:  version={version}")

    found = await search_assistants(client, graph_id=DEFAULT_GRAPH_ID)
    print(f"  search:   {len(found)} assistants for graph_id={DEFAULT_GRAPH_ID!r}")

    await delete_assistant(client, aid)
    print(f"  deleted:  {aid}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage LangGraph assistants")
    parser.add_argument("--api-url", default=DEFAULT_API_URL, help="LangGraph API URL")
    parser.add_argument("--graph-id", default=DEFAULT_GRAPH_ID, help="Graph ID to demo with")
    args = parser.parse_args()
    asyncio.run(run_demo(args.api_url))
    return 0


if __name__ == "__main__":
    sys.exit(main())

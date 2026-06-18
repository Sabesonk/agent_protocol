#!/usr/bin/env python3
"""Manage threads and runs via langgraph-sdk.

Operations: create thread, create run, stream run, list threads, checkpoint history.
API URL defaults to LANGGRAPH_API_URL env var or http://localhost:2026.

Usage:
    python scripts/manage_threads_runs.py [--api-url URL] [--assistant-id ID]
"""
import argparse
import asyncio
import os
import sys
from typing import Any, AsyncIterator

DEFAULT_API_URL = os.environ.get("LANGGRAPH_API_URL", "http://localhost:2026")
DEFAULT_ASSISTANT_ID = "chat"


async def create_thread(client: Any) -> dict:
    """Create a new thread; returns the thread dict with thread_id (FR-15)."""
    return await client.threads.create()


async def search_threads(client: Any, limit: int = 10) -> list[dict]:
    """List/search threads (FR-15)."""
    result = await client.threads.search(limit=limit)
    return list(result) if result else []


async def create_run(
    client: Any,
    thread_id: str,
    assistant_id: str,
    input: dict,
) -> dict:
    """Create a run on a thread (non-streaming); returns run dict (FR-15)."""
    return await client.runs.create(
        thread_id,
        assistant_id=assistant_id,
        input=input,
    )


async def stream_run(
    client: Any,
    thread_id: str,
    assistant_id: str,
    input: dict,
) -> AsyncIterator[Any]:
    """Stream a run; yields StreamPart chunks (FR-15)."""
    return client.runs.stream(
        thread_id,
        assistant_id=assistant_id,
        input=input,
        stream_mode="values",
    )


async def get_thread_history(client: Any, thread_id: str, limit: int = 10) -> list[dict]:
    """Retrieve ordered checkpoint history for a thread (FR-15)."""
    result = await client.threads.get_history(thread_id, limit=limit)
    return list(result) if result else []


async def run_demo(api_url: str, assistant_id: str) -> None:
    from langgraph_sdk import get_client

    client = get_client(url=api_url)
    print(f"[manage_threads_runs] target: {api_url}")

    thread = await create_thread(client)
    tid = thread["thread_id"]
    print(f"  thread:   {tid}")

    threads = await search_threads(client)
    print(f"  search:   {len(threads)} threads")

    run = await create_run(
        client,
        thread_id=tid,
        assistant_id=assistant_id,
        input={"messages": [{"role": "user", "content": "hello"}]},
    )
    print(f"  run:      {run.get('run_id', '?')}")

    print("  stream:   ", end="", flush=True)
    chunk_count = 0
    async for chunk in await stream_run(
        client,
        thread_id=tid,
        assistant_id=assistant_id,
        input={"messages": [{"role": "user", "content": "hello again"}]},
    ):
        chunk_count += 1
        if chunk_count >= 2:
            break
    print(f"{chunk_count} chunks")

    history = await get_thread_history(client, tid)
    print(f"  history:  {len(history)} checkpoints")

    await client.threads.delete(tid)
    print(f"  deleted:  {tid}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage LangGraph threads and runs")
    parser.add_argument("--api-url", default=DEFAULT_API_URL)
    parser.add_argument("--assistant-id", default=DEFAULT_ASSISTANT_ID)
    args = parser.parse_args()
    asyncio.run(run_demo(args.api_url, args.assistant_id))
    return 0


if __name__ == "__main__":
    sys.exit(main())

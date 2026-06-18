#!/usr/bin/env python3
"""Retrieve and display checkpoint history for a thread via langgraph-sdk.

Each entry in the history has a checkpoint_id and metadata, ordered newest-first. (FR-15)

Usage:
    python scripts/checkpoint_history.py [--api-url URL] [--thread-id ID]
"""
import argparse
import asyncio
import os
import sys
from typing import Any

DEFAULT_API_URL = os.environ.get("LANGGRAPH_API_URL", "http://localhost:2026")


async def get_history(
    client: Any,
    thread_id: str,
    limit: int = 10,
) -> list[dict]:
    """Return ordered checkpoint history entries for a thread (FR-15).

    Each entry is a ThreadState dict with checkpoint_id and metadata.
    """
    result = await client.threads.get_history(thread_id, limit=limit)
    return list(result) if result else []


def _has_checkpoint_id(entry: dict) -> bool:
    """Return True when entry contains a non-empty checkpoint_id."""
    checkpoint = entry.get("checkpoint") or {}
    return bool(checkpoint.get("checkpoint_id") or entry.get("checkpoint_id"))


async def run_demo(api_url: str, thread_id: str | None) -> None:
    from langgraph_sdk import get_client

    client = get_client(url=api_url)
    print(f"[checkpoint_history] target: {api_url}")

    if thread_id is None:
        # Create a thread and run it so we have history to inspect
        thread = await client.threads.create()
        thread_id = thread["thread_id"]
        print(f"  thread:   {thread_id} (created for demo)")
        # Run a single step to generate a checkpoint
        await client.runs.wait(
            thread_id,
            assistant_id="chat",
            input={"messages": [{"role": "user", "content": "hi"}]},
        )

    history = await get_history(client, thread_id)
    print(f"  history:  {len(history)} checkpoints")
    for i, entry in enumerate(history):
        checkpoint = entry.get("checkpoint") or {}
        cid = checkpoint.get("checkpoint_id") or entry.get("checkpoint_id", "<none>")
        meta = entry.get("metadata", {})
        print(f"    [{i}] checkpoint_id={cid!r}  metadata_keys={list(meta.keys())}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Retrieve LangGraph checkpoint history")
    parser.add_argument("--api-url", default=DEFAULT_API_URL)
    parser.add_argument("--thread-id", default=None, help="Thread ID (creates a new one if omitted)")
    args = parser.parse_args()
    asyncio.run(run_demo(args.api_url, args.thread_id))
    return 0


if __name__ == "__main__":
    sys.exit(main())

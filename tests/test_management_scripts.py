"""U009 — Management SDK Scripts unit tests (Layer 1, no live server).

Tests script importability, function call-shape, response handling,
and UUID validation. Uses AsyncMock to avoid any network calls.
Integration (live) tests run the scripts directly against a running server.
"""
import importlib.util
import pathlib
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

SCRIPTS_DIR = pathlib.Path(__file__).parent.parent / "scripts"

# ── Helpers ───────────────────────────────────────────────────────────────────

def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_client(
    *,
    assistant: dict | None = None,
    thread: dict | None = None,
    run: dict | None = None,
    history: list | None = None,
    search_assistants: list | None = None,
    search_threads: list | None = None,
):
    """Build a mock langgraph-sdk client with configurable return values."""
    default_assistant = {
        "assistant_id": "asst-test-uuid-001",
        "graph_id": "chat",
        "name": "test",
        "config": {"configurable": {"model": "anthropic:claude-sonnet-4-6"}},
        "version": 2,
    }
    default_thread = {"thread_id": "thrd-test-uuid-001"}
    default_run = {"run_id": "run-test-uuid-001", "thread_id": "thrd-test-uuid-001"}
    default_history = [
        {
            "checkpoint": {"checkpoint_id": "ckpt-uuid-001"},
            "metadata": {"step": 1, "source": "loop"},
        }
    ]

    client = MagicMock()
    client.assistants.create = AsyncMock(return_value=assistant or default_assistant)
    client.assistants.update = AsyncMock(return_value=assistant or default_assistant)
    client.assistants.search = AsyncMock(return_value=search_assistants or [default_assistant])
    client.assistants.delete = AsyncMock(return_value=None)
    client.threads.create = AsyncMock(return_value=thread or default_thread)
    client.threads.search = AsyncMock(return_value=search_threads or [default_thread])
    client.threads.delete = AsyncMock(return_value=None)
    client.threads.get_history = AsyncMock(return_value=history or default_history)
    client.runs.create = AsyncMock(return_value=run or default_run)
    client.runs.wait = AsyncMock(return_value={"messages": [{"role": "ai", "content": "pong"}]})

    # runs.stream and threads.stream return an async generator
    async def _aiter(*a, **kw):
        yield MagicMock(event="values", data={})
        yield MagicMock(event="end", data={})

    client.runs.stream = MagicMock(return_value=_aiter())
    return client


# ── manage_assistants ─────────────────────────────────────────────────────────

def test_manage_assistants_importable():
    mod = _load("manage_assistants")
    assert hasattr(mod, "create_assistant")
    assert hasattr(mod, "update_assistant")
    assert hasattr(mod, "search_assistants")
    assert hasattr(mod, "delete_assistant")


@pytest.mark.asyncio
async def test_create_assistant_calls_sdk():
    mod = _load("manage_assistants")
    client = _make_client()
    result = await mod.create_assistant(
        client,
        graph_id="chat",
        config={"model": "anthropic:claude-sonnet-4-6"},
        name="test-assistant",
    )
    client.assistants.create.assert_called_once()
    call_kwargs = client.assistants.create.call_args
    assert call_kwargs.kwargs["graph_id"] == "chat"
    assert "configurable" in call_kwargs.kwargs["config"]
    assert result["assistant_id"] == "asst-test-uuid-001"


@pytest.mark.asyncio
async def test_create_assistant_returns_uuid_shaped_id():
    mod = _load("manage_assistants")
    client = _make_client()
    result = await mod.create_assistant(client, graph_id="chat", config={}, name="x")
    assert len(result["assistant_id"]) > 8


@pytest.mark.asyncio
async def test_update_assistant_passes_config():
    mod = _load("manage_assistants")
    client = _make_client()
    result = await mod.update_assistant(client, "asst-test-uuid-001", {"note": "v2"})
    client.assistants.update.assert_called_once()
    assert "configurable" in client.assistants.update.call_args.kwargs["config"]
    assert result["version"] == 2


@pytest.mark.asyncio
async def test_search_assistants_with_graph_id():
    mod = _load("manage_assistants")
    client = _make_client()
    result = await mod.search_assistants(client, graph_id="chat")
    client.assistants.search.assert_called_once_with(graph_id="chat")
    assert isinstance(result, list)


@pytest.mark.asyncio
async def test_search_assistants_without_graph_id():
    mod = _load("manage_assistants")
    client = _make_client()
    result = await mod.search_assistants(client)
    client.assistants.search.assert_called_once_with()
    assert isinstance(result, list)


@pytest.mark.asyncio
async def test_delete_assistant_calls_sdk():
    mod = _load("manage_assistants")
    client = _make_client()
    await mod.delete_assistant(client, "asst-test-uuid-001")
    client.assistants.delete.assert_called_once_with("asst-test-uuid-001")


# ── manage_threads_runs ───────────────────────────────────────────────────────

def test_manage_threads_runs_importable():
    mod = _load("manage_threads_runs")
    assert hasattr(mod, "create_thread")
    assert hasattr(mod, "create_run")
    assert hasattr(mod, "stream_run")
    assert hasattr(mod, "get_thread_history")
    assert hasattr(mod, "search_threads")


@pytest.mark.asyncio
async def test_create_thread_returns_thread_id():
    mod = _load("manage_threads_runs")
    client = _make_client()
    result = await mod.create_thread(client)
    client.threads.create.assert_called_once()
    assert "thread_id" in result


@pytest.mark.asyncio
async def test_create_run_passes_correct_args():
    mod = _load("manage_threads_runs")
    client = _make_client()
    input_data = {"messages": [{"role": "user", "content": "hi"}]}
    result = await mod.create_run(
        client,
        thread_id="thrd-test-uuid-001",
        assistant_id="chat",
        input=input_data,
    )
    client.runs.create.assert_called_once()
    args, kwargs = client.runs.create.call_args
    assert args[0] == "thrd-test-uuid-001"
    assert kwargs["assistant_id"] == "chat"
    assert result["run_id"] == "run-test-uuid-001"


@pytest.mark.asyncio
async def test_get_thread_history_returns_list():
    mod = _load("manage_threads_runs")
    client = _make_client()
    result = await mod.get_thread_history(client, "thrd-test-uuid-001")
    client.threads.get_history.assert_called_once_with("thrd-test-uuid-001", limit=10)
    assert isinstance(result, list)
    assert len(result) >= 1


@pytest.mark.asyncio
async def test_history_entries_have_checkpoint_id():
    mod = _load("manage_threads_runs")
    client = _make_client()
    history = await mod.get_thread_history(client, "thrd-test-uuid-001")
    for entry in history:
        ckpt = entry.get("checkpoint") or {}
        assert ckpt.get("checkpoint_id") or entry.get("checkpoint_id"), \
            f"History entry missing checkpoint_id: {entry}"


@pytest.mark.asyncio
async def test_search_threads_returns_list():
    mod = _load("manage_threads_runs")
    client = _make_client()
    result = await mod.search_threads(client)
    client.threads.search.assert_called_once()
    assert isinstance(result, list)


# ── stateless_run ─────────────────────────────────────────────────────────────

def test_stateless_run_importable():
    mod = _load("stateless_run")
    assert hasattr(mod, "stateless_wait")
    assert hasattr(mod, "stateless_stream")


@pytest.mark.asyncio
async def test_stateless_wait_calls_with_none_thread():
    mod = _load("stateless_run")
    client = _make_client()
    result = await mod.stateless_wait(
        client,
        assistant_id="chat",
        input={"messages": [{"role": "user", "content": "ping"}]},
    )
    client.runs.wait.assert_called_once()
    args, kwargs = client.runs.wait.call_args
    assert args[0] is None, "stateless_wait must pass thread_id=None"
    assert kwargs.get("assistant_id") == "chat"
    assert isinstance(result, dict)


@pytest.mark.asyncio
async def test_stateless_wait_returns_non_empty():
    mod = _load("stateless_run")
    client = _make_client()
    result = await mod.stateless_wait(client, assistant_id="chat", input={})
    assert result is not None


@pytest.mark.asyncio
async def test_stateless_stream_calls_with_none_thread():
    mod = _load("stateless_run")
    client = _make_client()
    gen = await mod.stateless_stream(client, assistant_id="chat", input={})
    chunks = []
    async for chunk in gen:
        chunks.append(chunk)
    # runs.stream was called with None as first positional arg
    call_args = client.runs.stream.call_args
    assert call_args is not None
    first_arg = call_args.args[0] if call_args.args else call_args.kwargs.get("thread_id")
    assert first_arg is None, "stateless_stream must pass thread_id=None"


# ── checkpoint_history ────────────────────────────────────────────────────────

def test_checkpoint_history_importable():
    mod = _load("checkpoint_history")
    assert hasattr(mod, "get_history")
    assert hasattr(mod, "_has_checkpoint_id")


@pytest.mark.asyncio
async def test_get_history_returns_list():
    mod = _load("checkpoint_history")
    client = _make_client()
    result = await mod.get_history(client, "thrd-test-uuid-001")
    client.threads.get_history.assert_called_once_with("thrd-test-uuid-001", limit=10)
    assert isinstance(result, list)


@pytest.mark.asyncio
async def test_get_history_accepts_limit():
    mod = _load("checkpoint_history")
    client = _make_client()
    await mod.get_history(client, "thrd-test-uuid-001", limit=5)
    client.threads.get_history.assert_called_once_with("thrd-test-uuid-001", limit=5)


def test_has_checkpoint_id_true_for_nested():
    mod = _load("checkpoint_history")
    entry = {"checkpoint": {"checkpoint_id": "ckpt-uuid-abc"}, "metadata": {}}
    assert mod._has_checkpoint_id(entry) is True


def test_has_checkpoint_id_true_for_top_level():
    mod = _load("checkpoint_history")
    entry = {"checkpoint_id": "ckpt-uuid-abc", "metadata": {}}
    assert mod._has_checkpoint_id(entry) is True


def test_has_checkpoint_id_false_for_empty():
    mod = _load("checkpoint_history")
    assert mod._has_checkpoint_id({}) is False
    assert mod._has_checkpoint_id({"checkpoint": {}}) is False


# ── No API keys in output ─────────────────────────────────────────────────────

def test_manage_assistants_does_not_print_api_key(capsys):
    """No API key string should appear in stdout/stderr."""
    mod = _load("manage_assistants")
    # The module-level code should not print keys on import
    captured = capsys.readouterr()
    assert "ANTHROPIC_API_KEY" not in captured.out
    assert "LANGSMITH_API_KEY" not in captured.out
    assert "LANGGRAPH_CLOUD_LICENSE_KEY" not in captured.out

"""U010 — MCP-Wired Deep Agent Integration Tests (Layer 1, no live server).

Tests config structure, dry-run modes, and isolation helpers.
Integration tests (live runtime + FastMCP) run the scripts directly (Layer 2).
"""
import importlib.util
import pathlib

import pytest

SCRIPTS_DIR = pathlib.Path(__file__).parent.parent / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── Script importability ──────────────────────────────────────────────────────

def test_deep_agent_integration_importable():
    mod = _load("test_deep_agent_integration")
    assert hasattr(mod, "build_assistant_a_config")
    assert hasattr(mod, "build_assistant_b_config")
    assert hasattr(mod, "run_dry_run")
    assert hasattr(mod, "run_live_test")


def test_multi_assistant_importable():
    mod = _load("test_multi_assistant")
    assert hasattr(mod, "run_dry_run")
    assert hasattr(mod, "run_live_test")
    assert hasattr(mod, "_configs_are_isolated")
    assert hasattr(mod, "_is_uuid_shaped")


# ── Assistant A config — MCP wired ────────────────────────────────────────────

def test_assistant_a_has_mcp_servers():
    mod = _load("test_deep_agent_integration")
    cfg = mod.build_assistant_a_config("http://localhost:8000")
    assert cfg["mcp_servers"], "Assistant A must have mcp_servers"
    assert "math" in cfg["mcp_servers"]


def test_assistant_a_mcp_url_ends_with_mcp_path():
    """Transport spelling risk: client URL must end with /mcp (Spec §7)."""
    mod = _load("test_deep_agent_integration")
    cfg = mod.build_assistant_a_config("http://localhost:8000")
    math_server = cfg["mcp_servers"]["math"]
    assert math_server["url"].endswith("/mcp"), \
        f"MCP URL must end with /mcp, got: {math_server['url']}"


def test_assistant_a_mcp_transport_is_http():
    """Client transport must be 'http' (not 'streamable-http'), Spec §7."""
    mod = _load("test_deep_agent_integration")
    cfg = mod.build_assistant_a_config("http://localhost:8000")
    transport = cfg["mcp_servers"]["math"]["transport"]
    assert transport == "http", f"Client transport must be 'http', got: {transport!r}"


def test_assistant_a_has_mcp_subagent():
    mod = _load("test_deep_agent_integration")
    cfg = mod.build_assistant_a_config("http://localhost:8000")
    assert cfg["subagents"], "Assistant A must have at least one subagent"
    assert any(s.get("use_mcp_tools") for s in cfg["subagents"]), \
        "At least one subagent must have use_mcp_tools=True"


def test_assistant_a_has_model_and_system_prompt():
    mod = _load("test_deep_agent_integration")
    cfg = mod.build_assistant_a_config("http://localhost:8000")
    assert cfg.get("model"), "model must be set"
    assert cfg.get("system_prompt"), "system_prompt must be set"


# ── Assistant B config — no MCP ───────────────────────────────────────────────

def test_assistant_b_has_no_mcp_servers():
    mod = _load("test_deep_agent_integration")
    cfg = mod.build_assistant_b_config()
    assert not cfg["mcp_servers"], "Assistant B must have no mcp_servers"


def test_assistant_b_has_no_subagents():
    mod = _load("test_deep_agent_integration")
    cfg = mod.build_assistant_b_config()
    assert not cfg["subagents"], "Assistant B must have no subagents"


def test_assistant_a_b_system_prompts_differ():
    """Assistants A and B must be observably different (FR-7, AC-3)."""
    mod = _load("test_deep_agent_integration")
    cfg_a = mod.build_assistant_a_config("http://localhost:8000")
    cfg_b = mod.build_assistant_b_config()
    assert cfg_a["system_prompt"] != cfg_b["system_prompt"]


# ── Transport constant ────────────────────────────────────────────────────────

def test_mcp_client_transport_constant_is_http():
    """FR-9: MCP_CLIENT_TRANSPORT must be 'http' for langchain-mcp-adapters."""
    mod = _load("test_deep_agent_integration")
    assert mod.MCP_CLIENT_TRANSPORT == "http"


# ── Event helpers ─────────────────────────────────────────────────────────────

def test_has_multiply_event_true():
    mod = _load("test_deep_agent_integration")
    chunks = [{"event": "values", "data": {"tool": "multiply"}}]
    assert mod._has_multiply_event(chunks) is True


def test_has_multiply_event_false():
    mod = _load("test_deep_agent_integration")
    chunks = [{"event": "values", "data": {"tool": "add"}}]
    assert mod._has_multiply_event(chunks) is False


def test_answer_contains_42_true():
    mod = _load("test_deep_agent_integration")
    result = {"messages": [{"role": "ai", "content": "6 times 7 is 42"}]}
    assert mod._answer_contains_42(result) is True


def test_answer_contains_42_false():
    mod = _load("test_deep_agent_integration")
    result = {"messages": [{"role": "ai", "content": "I cannot do math"}]}
    assert mod._answer_contains_42(result) is False


# ── Dry-run mode ──────────────────────────────────────────────────────────────

def test_dry_run_passes():
    mod = _load("test_deep_agent_integration")
    result = mod.run_dry_run()
    assert result.passed
    assert result.ids_are_distinct
    assert result.multiply_event_found
    assert result.answer_contains_42


def test_dry_run_mcp_url_propagated():
    """build_assistant_a_config uses the given mcp_url."""
    mod = _load("test_deep_agent_integration")
    cfg = mod.build_assistant_a_config("http://custom-mcp:9999")
    assert "custom-mcp:9999" in cfg["mcp_servers"]["math"]["url"]


# ── Multi-assistant ───────────────────────────────────────────────────────────

def test_configs_are_isolated_true():
    mod = _load("test_multi_assistant")
    got_a = {"config": {"configurable": {"system_prompt": "You are Alpha."}}}
    got_b = {"config": {"configurable": {"system_prompt": "You are Beta."}}}
    assert mod._configs_are_isolated(got_a, got_b) is True


def test_configs_are_isolated_false():
    mod = _load("test_multi_assistant")
    same = {"config": {"configurable": {"system_prompt": "same"}}}
    assert mod._configs_are_isolated(same, same) is False


def test_is_uuid_shaped_true():
    mod = _load("test_multi_assistant")
    assert mod._is_uuid_shaped("asst-abc12345") is True
    assert mod._is_uuid_shaped("a" * 36) is True


def test_is_uuid_shaped_false():
    mod = _load("test_multi_assistant")
    assert mod._is_uuid_shaped("") is False
    assert mod._is_uuid_shaped("short") is False


def test_multi_dry_run_passes():
    mod = _load("test_multi_assistant")
    result = mod.run_dry_run()
    assert result.passed
    assert result.ids_distinct
    assert result.configs_isolated
    assert result.version_a_after_update == 2

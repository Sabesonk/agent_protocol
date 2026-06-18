"""U004 — FastMCP Math Server tests.

Unit tests validate tool logic directly.
Integration/server tests are in tests/integration/ (require a running server).
"""
import pytest


def test_add_tool_logic():
    """Unit: add() tool logic correct without server overhead."""
    from mcp_server.math_server import add
    assert add(2, 3) == 5
    assert add(0, 0) == 0
    assert add(-1, 1) == 0
    assert add(10, 7) == 17


def test_multiply_tool_logic():
    """Unit: multiply() tool logic correct without server overhead."""
    from mcp_server.math_server import multiply
    assert multiply(4, 5) == 20
    assert multiply(1, 100) == 100
    assert multiply(0, 999) == 0
    assert multiply(-3, 4) == -12


def test_transport_constants():
    """Shared transport constants guard against spelling mismatch (Spec §7)."""
    from mcp_server.math_server import (
        MCP_CLIENT_TRANSPORT,
        MCP_DEFAULT_PORT,
        MCP_PATH,
        MCP_SERVER_TRANSPORT,
    )
    assert MCP_SERVER_TRANSPORT == "streamable-http"
    assert MCP_CLIENT_TRANSPORT == "http"
    assert MCP_DEFAULT_PORT == 8000
    assert MCP_PATH == "/mcp"
    assert MCP_PATH.startswith("/"), "MCP path must start with /"


def test_mcp_server_importable():
    """Server module must import cleanly."""
    from mcp_server.math_server import mcp  # noqa: F401


def test_mcp_server_has_tools():
    """FastMCP server must expose both tools."""
    from mcp_server.math_server import mcp
    tool_names = [t.name for t in mcp._tool_manager.list_tools()]
    assert "add" in tool_names
    assert "multiply" in tool_names


def test_add_large_integers():
    """Edge case: large integers handled correctly."""
    from mcp_server.math_server import add
    assert add(10**9, 10**9) == 2 * 10**9


def test_multiply_large_integers():
    """Edge case: large integer product."""
    from mcp_server.math_server import multiply
    assert multiply(10**6, 10**6) == 10**12

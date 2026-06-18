"""FastMCP math server — add/multiply tools over streamable-http at :8000/mcp.

Transport constant MCP_TRANSPORT is shared with the deep-agent client (U006)
to guard against the streamable-http vs http spelling trap (Spec §7).
"""
from mcp.server.fastmcp import FastMCP

# Canonical transport identifier for this server.
# Client adapter uses "http" (== streamable_http); server uses "streamable-http".
MCP_SERVER_TRANSPORT = "streamable-http"
MCP_CLIENT_TRANSPORT = "http"
MCP_DEFAULT_PORT = 8000
MCP_PATH = "/mcp"

mcp = FastMCP("math")


@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


@mcp.tool()
def multiply(a: int, b: int) -> int:
    """Multiply two integers."""
    return a * b


if __name__ == "__main__":
    mcp.run(transport=MCP_SERVER_TRANSPORT)

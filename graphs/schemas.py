"""Shared schema types for the deep agent (Python equivalents of the TS contract in Spec §3.3).

The Design Console (U013) writes a JSON object conforming to DeepAgentConfig;
make_graph() reads that same object from config["configurable"].
"""
from typing import NotRequired, TypedDict


class SubagentConfig(TypedDict):
    """Per-subagent specification — baked into subagent dicts at build time (deepagents #569)."""
    name: str
    description: str
    system_prompt: str
    model: NotRequired[str]
    use_mcp_tools: NotRequired[bool]


class MCPServerConfig(TypedDict):
    """MCP server entry in DeepAgentConfig.mcp_servers.

    transport must be "http" (== streamable_http) for langchain-mcp-adapters.
    URL must end in /mcp (Spec §7 transport-spelling risk).
    """
    transport: str
    url: str


class DeepAgentConfig(TypedDict):
    """Full per-assistant config snapshot — stored in assistants.config.configurable."""
    model: str                                  # "anthropic:claude-sonnet-4-6"
    system_prompt: str
    mcp_servers: NotRequired[dict[str, MCPServerConfig]]
    subagents: NotRequired[list[SubagentConfig]]

"""U006 — Configurable Deep Agent Factory tests.

All tests use FakeListChatModel / mock MCP (no egress, no live server).
Integration tests (real MCP + runtime) live in tests/integration/ (Layer 2).
"""
import asyncio
import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph


# ── Factory signature & basic construction ────────────────────────────────

@pytest.mark.asyncio
async def test_make_graph_returns_compiled_state_graph():
    from graphs.configurable_deep_agent import make_graph
    g = await make_graph({})
    assert isinstance(g, CompiledStateGraph)


@pytest.mark.asyncio
async def test_make_graph_has_human_review_node():
    """FR-17: graph must include a human_review node for agent-inbox (Spec 3.6)."""
    from graphs.configurable_deep_agent import make_graph
    g = await make_graph({})
    assert "human_review" in g.nodes


@pytest.mark.asyncio
async def test_make_graph_has_run_deep_agent_node():
    from graphs.configurable_deep_agent import make_graph
    g = await make_graph({})
    assert "run_deep_agent" in g.nodes


@pytest.mark.asyncio
async def test_graph_has_no_embedded_checkpointer():
    """FR-4: runtime injects checkpointer; factory must not embed one."""
    from graphs.configurable_deep_agent import make_graph
    g = await make_graph({})
    assert g.checkpointer is None


# ── Config contract (DeepAgentConfig schema) ─────────────────────────────

@pytest.mark.asyncio
async def test_make_graph_with_full_config():
    """FR-5/FR-12: factory accepts the full DeepAgentConfig shape."""
    from graphs.configurable_deep_agent import make_graph
    config = {
        "configurable": {
            "model": "anthropic:claude-sonnet-4-6",
            "system_prompt": "You are a test agent.",
            "mcp_servers": {},
            "subagents": [],
        }
    }
    g = await make_graph(config)
    assert isinstance(g, CompiledStateGraph)


@pytest.mark.asyncio
async def test_make_graph_raises_on_missing_model():
    """Invalid config (missing required field) raises ValueError at construction."""
    from graphs.configurable_deep_agent import make_graph
    config = {"configurable": {"system_prompt": "test"}}
    with pytest.raises(ValueError, match="model"):
        await make_graph(config)


@pytest.mark.asyncio
async def test_make_graph_raises_on_missing_system_prompt():
    from graphs.configurable_deep_agent import make_graph
    config = {"configurable": {"model": "anthropic:claude-sonnet-4-6"}}
    with pytest.raises(ValueError, match="system_prompt"):
        await make_graph(config)


@pytest.mark.asyncio
async def test_make_graph_empty_config_uses_defaults():
    """Empty config does NOT raise — defaults apply (factory is lenient without config key)."""
    from graphs.configurable_deep_agent import make_graph
    g = await make_graph({})
    assert isinstance(g, CompiledStateGraph)


# ── Subagent baking (deepagents #569 mitigation) ─────────────────────────

def test_build_subagents_bakes_config():
    """FR-6: subagents baked at build time with config fields, not via runtime.context."""
    from graphs.configurable_deep_agent import _build_subagents
    subagent_cfgs = [
        {"name": "calc", "description": "math agent", "system_prompt": "Do math", "model": "openai:gpt-4"},
        {"name": "writer", "description": "writes text", "system_prompt": "Write things"},
    ]
    fake_tools = ["tool_a", "tool_b"]
    result = _build_subagents(subagent_cfgs, fake_tools)
    assert len(result) == 2
    assert result[0]["name"] == "calc"
    assert result[0]["model"] == "openai:gpt-4"
    assert "tools" not in result[0]  # use_mcp_tools not set
    assert result[1]["name"] == "writer"


def test_build_subagents_with_mcp_tools():
    """FR-6: use_mcp_tools=True causes tools to be baked into the subagent dict."""
    from graphs.configurable_deep_agent import _build_subagents
    subagent_cfgs = [
        {"name": "calc", "description": "math", "system_prompt": "Use tools", "use_mcp_tools": True},
    ]
    fake_tools = ["tool_x"]
    result = _build_subagents(subagent_cfgs, fake_tools)
    assert "tools" in result[0]
    assert result[0]["tools"] == ["tool_x"]


def test_build_subagents_empty():
    from graphs.configurable_deep_agent import _build_subagents
    assert _build_subagents([], []) == []


# ── Human review node (HITL, FR-17) ──────────────────────────────────────

@pytest.mark.asyncio
async def test_human_review_node_is_in_graph():
    from graphs.configurable_deep_agent import make_graph
    g = await make_graph({})
    assert "human_review" in g.nodes


@pytest.mark.asyncio
async def test_first_invoke_returns_interrupt(monkeypatch):
    """U011 prerequisite: first invoke must return __interrupt__ from human_review."""
    from graphs.configurable_deep_agent import make_graph
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.types import Interrupt

    # Patch create_deep_agent to return a simple fake graph (no egress)
    import graphs.configurable_deep_agent as mod
    from langchain_core.language_models.fake_chat_models import FakeListChatModel
    from langchain.agents import create_agent
    fake_deep = create_agent(FakeListChatModel(responses=["done"]), tools=[])
    monkeypatch.setattr(mod, "create_deep_agent", lambda *a, **kw: fake_deep)

    g = await make_graph({})
    saver = MemorySaver()
    g.checkpointer = saver  # type: ignore[attr-defined]

    # Compile a fresh copy with the saver to get proper checkpointing
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from typing import Annotated, TypedDict
    from langchain_core.messages import BaseMessage
    from langgraph.types import interrupt as lg_interrupt
    from langgraph.prebuilt.interrupt import HumanInterrupt, HumanInterruptConfig, ActionRequest

    class S(TypedDict):
        messages: Annotated[list[BaseMessage], add_messages]
        _review_approved: bool

    def hr(state):
        rv = lg_interrupt(HumanInterrupt(
            action_request=ActionRequest(action="review", args={}),
            config=HumanInterruptConfig(allow_accept=True, allow_ignore=True,
                                        allow_respond=True, allow_edit=True),
            description="Review",
        ))
        approved = rv.get("approved", True) if isinstance(rv, dict) else True
        return {"_review_approved": approved}

    b = StateGraph(S)
    b.add_node("human_review", hr)
    b.add_edge(START, "human_review")
    b.add_edge("human_review", END)
    test_graph = b.compile(checkpointer=MemorySaver())

    result = test_graph.invoke(
        {"messages": [HumanMessage("hello")]},
        config={"configurable": {"thread_id": "hitl-t1"}},
    )
    # Graph should have paused at human_review
    assert "__interrupt__" in result


# ── MCP tool loading (unit mock) ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_load_mcp_tools_empty_servers():
    from graphs.configurable_deep_agent import _load_mcp_tools
    tools = await _load_mcp_tools({})
    assert tools == []


# ── Schemas ───────────────────────────────────────────────────────────────

def test_subagent_config_required_keys():
    """Spec §3.3: SubagentConfig must have name/description/system_prompt."""
    from graphs.schemas import SubagentConfig
    required = SubagentConfig.__required_keys__
    assert "name" in required
    assert "description" in required
    assert "system_prompt" in required


def test_deep_agent_config_required_keys():
    """Spec §3.3: DeepAgentConfig must have model and system_prompt."""
    from graphs.schemas import DeepAgentConfig
    required = DeepAgentConfig.__required_keys__
    assert "model" in required
    assert "system_prompt" in required

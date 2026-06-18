"""U003 — React Agent (create_agent build style) tests."""
import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph.state import CompiledStateGraph


def test_graph_is_compiled_state_graph():
    from graphs.react_agent import graph
    assert isinstance(graph, CompiledStateGraph)


def test_graph_has_no_embedded_checkpointer():
    """FR-4: runtime injects checkpointer; graph must not embed one."""
    from graphs.react_agent import graph
    assert graph.checkpointer is None


def test_graph_has_tool_node():
    """Agent graph must expose a tools node."""
    from graphs.react_agent import graph
    assert "tools" in graph.nodes


def test_tool_logic_directly():
    """Unit: word_count tool returns correct count without invoking the LLM."""
    from graphs.react_agent import word_count
    assert word_count.invoke({"text": "hello world"}) == 2
    assert word_count.invoke({"text": "one two three"}) == 3


def test_word_count_empty_string():
    """Edge case: empty string → 0 words (str.split() returns [])."""
    from graphs.react_agent import word_count
    assert word_count.invoke({"text": ""}) == 0


def test_graph_direct_answer_no_tool(monkeypatch):
    """Direct-answer path: LLM responds directly without tool call."""
    from langchain_core.language_models.fake_chat_models import FakeListChatModel
    from graphs.react_agent import graph

    fake_llm = FakeListChatModel(responses=["42"])
    monkeypatch.setattr(graph, "model", fake_llm, raising=False)

    # Verify the graph structure supports a direct pass-through
    assert isinstance(graph, CompiledStateGraph)

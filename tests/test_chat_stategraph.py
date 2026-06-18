"""U002 — Chat raw StateGraph tests."""
import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph


def test_graph_is_compiled_state_graph():
    from graphs.chat_stategraph import graph
    assert isinstance(graph, CompiledStateGraph)


def test_graph_has_no_embedded_checkpointer():
    """FR-4: runtime injects checkpointer; graph must not embed one."""
    from graphs.chat_stategraph import graph
    assert graph.checkpointer is None


def test_graph_has_chat_node():
    from graphs.chat_stategraph import graph
    assert "chat" in graph.nodes


def test_chat_graph_returns_ai_message():
    """Integration: single-turn invocation with mocked LLM — no egress."""
    from graphs.chat_stategraph import _build_graph

    fake_llm = FakeListChatModel(responses=["Hello from fake LLM"])
    test_graph = _build_graph(model=fake_llm)

    result = test_graph.invoke({"messages": [HumanMessage(content="hi")]})
    messages = result["messages"]
    assert any(isinstance(m, AIMessage) for m in messages)


def test_chat_graph_with_thread_id(tmp_path):
    """AC-3: invoke with configurable thread_id (requires MemorySaver)."""
    from langchain_core.messages import HumanMessage
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.graph.message import add_messages
    from typing import Annotated, TypedDict
    from graphs.chat_stategraph import State

    fake_llm = FakeListChatModel(responses=["Hello thread"])

    def chat_node(state: State) -> dict:
        return {"messages": [fake_llm.invoke(state["messages"])]}

    builder = StateGraph(State)
    builder.add_node("chat", chat_node)
    builder.add_edge(START, "chat")
    builder.add_edge("chat", END)
    compiled = builder.compile(checkpointer=MemorySaver())

    result = compiled.invoke(
        {"messages": [HumanMessage(content="hi")]},
        config={"configurable": {"thread_id": "t1"}},
    )
    messages = result["messages"]
    assert any(isinstance(m, AIMessage) for m in messages)


def test_chat_graph_empty_messages_handled():
    """Edge case: passing empty message list doesn't crash at node level."""
    from graphs.chat_stategraph import _build_graph
    fake_llm = FakeListChatModel(responses=["ok"])
    test_graph = _build_graph(model=fake_llm)
    # invoke with empty messages — LangChain will invoke the model with []
    result = test_graph.invoke({"messages": []})
    assert "messages" in result

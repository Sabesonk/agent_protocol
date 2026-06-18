"""chat build style — raw StateGraph with a single LLM node.

Runtime injects checkpointer/store; do NOT pass them here (FR-4).
Model client respects OPENAI_BASE_URL for egress control (NFR-1).
"""
from typing import Annotated, TypedDict

from langchain_core.language_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages


class State(TypedDict):
    messages: Annotated[list, add_messages]


def _build_graph(model: BaseChatModel | None = None) -> object:
    """Build and compile the chat StateGraph.

    Args:
        model: optional override for tests (avoids egress). Defaults to
               ``anthropic:claude-sonnet-4-6`` via ``init_chat_model``.
    """
    if model is None:
        from langchain.chat_models import init_chat_model
        model = init_chat_model("anthropic:claude-sonnet-4-6")

    def chat_node(state: State) -> dict:
        return {"messages": [model.invoke(state["messages"])]}

    builder = StateGraph(State)
    builder.add_node("chat", chat_node)
    builder.add_edge(START, "chat")
    builder.add_edge("chat", END)
    return builder.compile()


graph = _build_graph()

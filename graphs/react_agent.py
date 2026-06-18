"""agent build style — LangChain create_agent with a trivial tool.

Runtime injects checkpointer/store; do NOT pass them here (FR-4).
Model client respects OPENAI_BASE_URL for egress control (NFR-1).
"""
from langchain.agents import create_agent
from langchain_core.tools import tool


@tool
def word_count(text: str) -> int:
    """Count the number of words in a string."""
    return len(text.split())


graph = create_agent("anthropic:claude-sonnet-4-6", tools=[word_count])

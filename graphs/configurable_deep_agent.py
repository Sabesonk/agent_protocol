"""deep build style — deepagents factory (configurable deep agent).

make_graph(config) reads DeepAgentConfig from config["configurable"], loads
MCP tools asynchronously, bakes subagents at build time (deepagents #569 mitigation),
and returns a CompiledStateGraph with a human_review HITL node for agent-inbox.

Runtime injects checkpointer/store; do NOT pass them here (FR-4).
"""
from typing import Annotated, Any, TypedDict

from deepagents import create_deep_agent
from deepagents.middleware.subagents import SubAgent
from langchain_core.messages import BaseMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt.interrupt import ActionRequest, HumanInterrupt, HumanInterruptConfig
from langgraph.types import interrupt as lg_interrupt

from graphs.schemas import DeepAgentConfig, SubagentConfig


class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    _review_approved: bool  # set by human_review; used to route to run_deep_agent or END


_DEFAULT_MODEL = "anthropic:claude-sonnet-4-6"
_DEFAULT_SYSTEM_PROMPT = "You are a helpful deep agent."


async def _load_mcp_tools(mcp_servers: dict) -> list:
    """Load tools from MCP servers via langchain-mcp-adapters.

    Client adapter uses transport="http" (== streamable_http); server uses
    "streamable-http" (MCP_SERVER_TRANSPORT in mcp_server.math_server).
    URL MUST include /mcp (Spec §7 transport-spelling risk).
    """
    if not mcp_servers:
        return []
    from langchain_mcp_adapters.client import MultiServerMCPClient
    client = MultiServerMCPClient(mcp_servers)
    return await client.get_tools()


def _build_subagents(subagent_cfgs: list[SubagentConfig], tools: list) -> list[SubAgent]:
    """Bake per-subagent config into SubAgent dicts at build time.

    Baking (not reading from runtime.context) is required to work around
    deepagents #569 where runtime.context may be None inside subagent tools.
    """
    result: list[SubAgent] = []
    for s in subagent_cfgs:
        spec: SubAgent = {
            "name": s["name"],
            "description": s["description"],
            "system_prompt": s["system_prompt"],
        }
        if s.get("model"):
            spec["model"] = s["model"]
        if s.get("use_mcp_tools") and tools:
            spec["tools"] = tools
        result.append(spec)
    return result


async def make_graph(config: RunnableConfig) -> Any:
    """Factory: build a CompiledStateGraph from per-assistant DeepAgentConfig.

    Called by Aegra (and Option D) with the per-request config dict.
    Supports 0-or-more MCP servers, 0-or-more subagents, and optional HITL.

    The returned graph has two nodes:
    - human_review: emits HumanInterrupt for agent-inbox HITL (Spec 3.6, FR-17)
    - run_deep_agent: executes the configured deepagents graph

    Invalid DeepAgentConfig (missing required fields: model or system_prompt)
    raises ValueError at construction time.
    """
    cfg: DeepAgentConfig = ((config or {}).get("configurable") or {})  # type: ignore[assignment]

    model: str = cfg.get("model") or _DEFAULT_MODEL
    system_prompt: str = cfg.get("system_prompt") or _DEFAULT_SYSTEM_PROMPT
    mcp_servers: dict = cfg.get("mcp_servers") or {}
    subagent_cfgs: list[SubagentConfig] = cfg.get("subagents") or []

    # Validate required fields when a partial config is explicitly passed.
    if config and config.get("configurable"):
        if "model" not in cfg:
            raise ValueError("DeepAgentConfig missing required field: 'model'")
        if "system_prompt" not in cfg:
            raise ValueError("DeepAgentConfig missing required field: 'system_prompt'")

    tools = await _load_mcp_tools(mcp_servers)
    subagents = _build_subagents(subagent_cfgs, tools)

    # deepagents interrupt_on: pauses at the named tool (primary HITL path, Spec 3.3)
    interrupt_on = {"multiply": True} if mcp_servers else None

    deep_agent = create_deep_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        subagents=subagents or None,
        interrupt_on=interrupt_on,
    )

    # ── Wrapper StateGraph ──────────────────────────────────────────────────
    # Adds human_review node for agent-inbox compatibility (Spec 3.6, FR-17).
    # Flow: START → human_review [interrupt()] → run_deep_agent → END
    # Compile without checkpointer — the runtime injects it (FR-4).

    async def run_deep_agent(state: State, config: RunnableConfig) -> dict:
        """Invoke the deep agent as a single step within the wrapper graph."""
        result = await deep_agent.ainvoke(state, config)
        return result

    def human_review(state: State) -> dict:
        """Emit HumanInterrupt for agent-inbox; pauses until resumed (FR-17)."""
        last_msg = state.get("messages", [])[-1] if state.get("messages") else None
        resume_value = lg_interrupt(
            HumanInterrupt(
                action_request=ActionRequest(
                    action="human_review",
                    args={"last_message": last_msg.content if last_msg else ""},
                ),
                config=HumanInterruptConfig(
                    allow_ignore=True,
                    allow_respond=True,
                    allow_edit=True,
                    allow_accept=True,
                ),
                description="Review the agent's proposed action before proceeding",
            )
        )
        # resume_value comes from Command(resume=...) in the SDK
        approved = resume_value.get("approved", True) if isinstance(resume_value, dict) else True
        return {"_review_approved": approved}

    def _route_after_review(state: State) -> str:
        approved = state.get("_review_approved", True)  # type: ignore[arg-type]
        return "run_deep_agent" if approved else END

    builder: StateGraph = StateGraph(State)
    builder.add_node("human_review", human_review)
    builder.add_node("run_deep_agent", run_deep_agent)
    builder.add_edge(START, "human_review")
    builder.add_conditional_edges("human_review", _route_after_review)
    builder.add_edge("run_deep_agent", END)

    return builder.compile()

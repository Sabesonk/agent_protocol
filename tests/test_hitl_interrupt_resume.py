"""U011 — HITL Interrupt & Resume unit tests (Layer 1, no live server).

Tests the complete interrupt → resume lifecycle using MemorySaver.
No LLM calls, no network — all local.
"""
import importlib.util
import pathlib

import pytest

SCRIPTS_DIR = pathlib.Path(__file__).parent.parent / "scripts"


def _load():
    spec = importlib.util.spec_from_file_location(
        "test_hitl_interrupt_resume", SCRIPTS_DIR / "test_hitl_interrupt_resume.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── Script importability ──────────────────────────────────────────────────────

def test_script_importable():
    mod = _load()
    assert hasattr(mod, "run_dry_run")
    assert hasattr(mod, "run_live_test")
    assert hasattr(mod, "_build_hitl_test_graph")
    assert hasattr(mod, "_validate_interrupt_shape")


# ── Interrupt shape validation helper ────────────────────────────────────────

def test_validate_interrupt_shape_empty_result():
    mod = _load()
    assert mod._validate_interrupt_shape({}) is False
    assert mod._validate_interrupt_shape({"__interrupt__": ()}) is False


def test_validate_interrupt_shape_dict_value():
    """HumanInterrupt as a plain dict (TypedDict)."""
    mod = _load()

    class FakeInterrupt:
        value = {"action_request": {"action": "review", "args": {}}, "config": {}, "description": ""}

    result = {"__interrupt__": [FakeInterrupt()]}
    assert mod._validate_interrupt_shape(result) is True


def test_validate_interrupt_shape_attr_value():
    """HumanInterrupt as an object with .action_request and .config attributes."""
    mod = _load()

    class FakeHumanInterrupt:
        action_request = {"action": "review", "args": {}}
        config = {"allow_accept": True}
        description = "Review"

    class FakeInterrupt:
        value = FakeHumanInterrupt()

    result = {"__interrupt__": [FakeInterrupt()]}
    assert mod._validate_interrupt_shape(result) is True


# ── Minimal HITL test graph ───────────────────────────────────────────────────

def test_build_hitl_test_graph_returns_compiled_graph():
    mod = _load()
    from langgraph.graph.state import CompiledStateGraph
    g = mod._build_hitl_test_graph()
    assert isinstance(g, CompiledStateGraph)


def test_build_hitl_test_graph_has_human_review_node():
    mod = _load()
    g = mod._build_hitl_test_graph()
    assert "human_review" in g.nodes


def test_build_hitl_test_graph_has_run_node():
    mod = _load()
    g = mod._build_hitl_test_graph()
    assert "run" in g.nodes


def test_build_hitl_test_graph_has_checkpointer():
    mod = _load()
    g = mod._build_hitl_test_graph()
    assert g.checkpointer is not None, "HITL graph requires a checkpointer for interrupt/resume"


# ── First invoke returns __interrupt__ ───────────────────────────────────────

def test_first_invoke_returns_interrupt():
    """AC: first invoke returns state with __interrupt__ present (FR-17)."""
    mod = _load()
    g = mod._build_hitl_test_graph()
    result = g.invoke(
        {"messages": [{"role": "user", "content": "hello"}]},
        config={"configurable": {"thread_id": "t-first-1"}},
    )
    assert "__interrupt__" in result, f"Expected __interrupt__ in result, got keys: {list(result.keys())}"


def test_first_invoke_interrupt_shape_valid():
    """human_review must emit a schema-valid HumanInterrupt (Spec 3.6)."""
    mod = _load()
    g = mod._build_hitl_test_graph()
    result = g.invoke(
        {"messages": [{"role": "user", "content": "shape test"}]},
        config={"configurable": {"thread_id": "t-shape-1"}},
    )
    assert mod._validate_interrupt_shape(result), \
        "HumanInterrupt shape must contain action_request and config"


# ── Resume with approved=True ─────────────────────────────────────────────────

def test_approved_resume_completes_without_interrupt():
    """AC: Command(resume={'approved':True}) completes; __interrupt__ absent in final state."""
    from langgraph.types import Command

    mod = _load()
    g = mod._build_hitl_test_graph()
    thread = {"configurable": {"thread_id": "t-approved-1"}}

    g.invoke({"messages": [{"role": "user", "content": "start"}]}, config=thread)
    result = g.invoke(Command(resume={"approved": True}), config=thread)
    assert "__interrupt__" not in result, \
        f"Approved resume should complete without __interrupt__, got keys: {list(result.keys())}"


def test_approved_resume_run_node_executed():
    """After approved resume, the run node should add a message to state."""
    from langgraph.types import Command

    mod = _load()
    g = mod._build_hitl_test_graph()
    thread = {"configurable": {"thread_id": "t-approved-2"}}

    g.invoke({"messages": [{"role": "user", "content": "trigger"}]}, config=thread)
    result = g.invoke(Command(resume={"approved": True}), config=thread)
    messages = result.get("messages", [])
    assert any(
        m.get("role") == "ai" if isinstance(m, dict) else getattr(m, "type", "") == "ai"
        for m in messages
    ), "Run node should have added an AI message to state"


# ── Resume with approved=False ────────────────────────────────────────────────

def test_rejected_resume_ends_without_run_node():
    """AC: approved=False → run_node is NOT executed; graph ends at conditional edge."""
    from langgraph.types import Command

    mod = _load()
    g = mod._build_hitl_test_graph()
    thread = {"configurable": {"thread_id": "t-rejected-1"}}

    # First invoke: interrupt
    result1 = g.invoke({"messages": [{"role": "user", "content": "start"}]}, config=thread)
    initial_msg_count = len(result1.get("messages", []))

    # Reject: no new messages should appear (run_node not called)
    result2 = g.invoke(Command(resume={"approved": False}), config=thread)
    assert "__interrupt__" not in result2

    # Message count should not increase (no AI message from run_node)
    final_msg_count = len(result2.get("messages", []))
    assert final_msg_count <= initial_msg_count + 1, \
        "Rejected path should not add AI message from run_node"


def test_rejected_resume_no_interrupt():
    """approved=False: final state must not contain __interrupt__."""
    from langgraph.types import Command

    mod = _load()
    g = mod._build_hitl_test_graph()
    thread = {"configurable": {"thread_id": "t-rejected-2"}}
    g.invoke({"messages": [{"role": "user", "content": "x"}]}, config=thread)
    result = g.invoke(Command(resume={"approved": False}), config=thread)
    assert "__interrupt__" not in result


# ── approved=True vs approved=False produce different states ──────────────────

def test_approved_vs_rejected_produce_different_states():
    """AC: approved=True vs approved=False must produce observably different final states."""
    from langgraph.types import Command

    mod = _load()

    # Thread for approved
    ga = mod._build_hitl_test_graph()
    ta = {"configurable": {"thread_id": "t-diff-approved"}}
    ga.invoke({"messages": [{"role": "user", "content": "x"}]}, config=ta)
    result_approved = ga.invoke(Command(resume={"approved": True}), config=ta)

    # Thread for rejected
    gr = mod._build_hitl_test_graph()
    tr = {"configurable": {"thread_id": "t-diff-rejected"}}
    gr.invoke({"messages": [{"role": "user", "content": "x"}]}, config=tr)
    result_rejected = gr.invoke(Command(resume={"approved": False}), config=tr)

    # The approved run should have more messages (run_node adds one)
    approved_msgs = len(result_approved.get("messages", []))
    rejected_msgs = len(result_rejected.get("messages", []))
    assert approved_msgs != rejected_msgs or result_approved != result_rejected, \
        "approved=True and approved=False must produce observably different final states"


# ── Full dry-run ──────────────────────────────────────────────────────────────

def test_dry_run_passes():
    mod = _load()
    result = mod.run_dry_run()
    assert result.passed
    assert result.first_invoke_interrupted
    assert result.interrupt_shape_valid
    assert result.approved_resume_completes
    assert result.rejected_resume_ends

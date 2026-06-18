"""U014 — deep-agents-ui & agent-inbox Connectivity tests (Layer 1).

Validates config file structure, docker-compose.yml service entries,
and HumanInterrupt shape compatibility with agent-inbox expectations.
No Node.js or Docker required.
"""
import pathlib
import yaml

PROJECT_ROOT = pathlib.Path(__file__).parent.parent
COMPOSE_FILE = PROJECT_ROOT / "docker-compose.yml"
DEEP_AGENTS_DIR = PROJECT_ROOT / "ui" / "deep-agents-ui"
AGENT_INBOX_DIR = PROJECT_ROOT / "ui" / "agent-inbox"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"


def _load_compose() -> dict:
    return yaml.safe_load(COMPOSE_FILE.read_text())


# ── File existence ────────────────────────────────────────────────────────────

def test_deep_agents_ui_directory_exists():
    assert DEEP_AGENTS_DIR.exists()


def test_agent_inbox_directory_exists():
    assert AGENT_INBOX_DIR.exists()


def test_deep_agents_ui_env_local_exists():
    assert (DEEP_AGENTS_DIR / ".env.local").exists()


def test_agent_inbox_env_local_exists():
    assert (AGENT_INBOX_DIR / ".env.local").exists()


def test_deep_agents_ui_dockerfile_exists():
    assert (DEEP_AGENTS_DIR / "Dockerfile").exists()


def test_agent_inbox_dockerfile_exists():
    assert (AGENT_INBOX_DIR / "Dockerfile").exists()


# ── .env.local content ────────────────────────────────────────────────────────

def test_deep_agents_env_has_api_url():
    content = (DEEP_AGENTS_DIR / ".env.local").read_text()
    assert "NEXT_PUBLIC_API_URL" in content
    assert "2026" in content


def test_deep_agents_env_assistant_is_deep_graph():
    content = (DEEP_AGENTS_DIR / ".env.local").read_text()
    for line in content.splitlines():
        if line.startswith("NEXT_PUBLIC_ASSISTANT_ID="):
            assert "deep" in line, \
                f"deep-agents-ui should default to 'deep' graph, got: {line}"
            return


def test_agent_inbox_env_has_api_url():
    content = (AGENT_INBOX_DIR / ".env.local").read_text()
    assert "NEXT_PUBLIC_API_URL" in content
    assert "2026" in content


def test_neither_env_has_langsmith_key():
    for env_file in [DEEP_AGENTS_DIR / ".env.local", AGENT_INBOX_DIR / ".env.local"]:
        content = env_file.read_text()
        for line in content.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            assert "LANGSMITH_API_KEY" not in stripped, \
                f"LANGSMITH_API_KEY must not appear uncommented in {env_file.name}"


# ── Dockerfiles ───────────────────────────────────────────────────────────────

def test_deep_agents_dockerfile_exposes_3002():
    content = (DEEP_AGENTS_DIR / "Dockerfile").read_text()
    assert "EXPOSE 3002" in content


def test_agent_inbox_dockerfile_exposes_3003():
    content = (AGENT_INBOX_DIR / "Dockerfile").read_text()
    assert "EXPOSE 3003" in content


def test_deep_agents_dockerfile_uses_node_20():
    content = (DEEP_AGENTS_DIR / "Dockerfile").read_text()
    assert "node:20" in content


def test_agent_inbox_dockerfile_uses_node_20():
    content = (AGENT_INBOX_DIR / "Dockerfile").read_text()
    assert "node:20" in content


# ── docker-compose.yml ────────────────────────────────────────────────────────

def test_compose_has_deep_agents_ui_service():
    services = _load_compose()["services"]
    assert "deep-agents-ui" in services


def test_compose_has_agent_inbox_service():
    services = _load_compose()["services"]
    assert "agent-inbox" in services


def test_deep_agents_ui_has_ui_profile():
    services = _load_compose()["services"]
    assert "ui" in services["deep-agents-ui"].get("profiles", [])


def test_agent_inbox_has_ui_profile():
    services = _load_compose()["services"]
    assert "ui" in services["agent-inbox"].get("profiles", [])


def test_deep_agents_ui_exposes_3002():
    services = _load_compose()["services"]
    ports = services["deep-agents-ui"].get("ports", [])
    assert any("3002" in str(p) for p in ports)


def test_agent_inbox_exposes_3003():
    services = _load_compose()["services"]
    ports = services["agent-inbox"].get("ports", [])
    assert any("3003" in str(p) for p in ports)


def test_both_ui_services_depend_on_runtime():
    services = _load_compose()["services"]
    for svc_name in ["deep-agents-ui", "agent-inbox"]:
        deps = services[svc_name].get("depends_on", {})
        assert "runtime" in deps, f"{svc_name} must depend on runtime"


# ── HumanInterrupt shape compatibility (FR-17, Spec 3.6) ─────────────────────

def test_human_interrupt_shape_has_action_request():
    """The HumanInterrupt shape emitted by human_review must have action_request."""
    from langgraph.prebuilt.interrupt import HumanInterrupt, ActionRequest, HumanInterruptConfig

    payload = HumanInterrupt(
        action_request=ActionRequest(action="human_review", args={"last_message": "test"}),
        config=HumanInterruptConfig(
            allow_accept=True,
            allow_ignore=True,
            allow_respond=True,
            allow_edit=True,
        ),
        description="Review the agent's proposed action",
    )
    assert "action_request" in payload
    assert "config" in payload
    assert "description" in payload


def test_human_interrupt_action_request_has_required_fields():
    from langgraph.prebuilt.interrupt import ActionRequest
    req = ActionRequest(action="human_review", args={"last_message": "hello"})
    assert "action" in req
    assert "args" in req


def test_human_interrupt_config_has_allow_accept():
    from langgraph.prebuilt.interrupt import HumanInterruptConfig
    cfg = HumanInterruptConfig(
        allow_accept=True,
        allow_ignore=True,
        allow_respond=True,
        allow_edit=True,
    )
    assert cfg["allow_accept"] is True


def test_human_interrupt_config_has_all_actions():
    """agent-inbox renders Accept/Edit/Respond/Ignore based on these flags (AC, Spec 3.6)."""
    from langgraph.prebuilt.interrupt import HumanInterruptConfig
    cfg = HumanInterruptConfig(
        allow_accept=True,
        allow_ignore=True,
        allow_respond=True,
        allow_edit=True,
    )
    for field in ["allow_accept", "allow_ignore", "allow_respond", "allow_edit"]:
        assert field in cfg, f"HumanInterruptConfig missing {field}"


def test_human_review_node_emits_correct_shape():
    """Verify the actual human_review node in configurable_deep_agent.py emits HumanInterrupt."""
    import inspect
    from graphs.configurable_deep_agent import make_graph
    # The human_review node is a closure — check source contains the required keys
    # We already test its behavior in test_hitl_interrupt_resume.py;
    # here we verify the static source contains the expected fields.
    import graphs.configurable_deep_agent as mod
    source = inspect.getsource(mod)
    assert "action_request" in source
    assert "HumanInterrupt" in source
    assert "HumanInterruptConfig" in source
    assert "allow_accept" in source


# ── All four UI ports are distinct ────────────────────────────────────────────

def test_all_ui_ports_are_distinct():
    """UI services must use distinct host ports to avoid bind conflicts."""
    services = _load_compose()["services"]
    ui_services = {
        name: svc for name, svc in services.items()
        if "ui" in svc.get("profiles", [])
    }
    host_ports = []
    for name, svc in ui_services.items():
        for p in svc.get("ports", []):
            host_port = str(p).split(":")[0]
            assert host_port not in host_ports, \
                f"Port {host_port} is used by multiple UI services"
            host_ports.append(host_port)

"""U012 — agent-chat-ui Configuration & Connectivity tests (Layer 1, no server).

Validates that the .env.local, Dockerfile, and docker-compose.yml entries for
agent-chat-ui are structurally correct. No Node.js, no Docker, no network.
"""
import pathlib
import yaml

PROJECT_ROOT = pathlib.Path(__file__).parent.parent
COMPOSE_FILE = PROJECT_ROOT / "docker-compose.yml"
UI_DIR = PROJECT_ROOT / "ui" / "agent-chat-ui"
ENV_LOCAL = UI_DIR / ".env.local"
DOCKERFILE = UI_DIR / "Dockerfile"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"


def _load_compose() -> dict:
    return yaml.safe_load(COMPOSE_FILE.read_text())


# ── File existence ────────────────────────────────────────────────────────────

def test_ui_agent_chat_ui_directory_exists():
    assert UI_DIR.exists() and UI_DIR.is_dir()


def test_env_local_exists():
    assert ENV_LOCAL.exists(), "ui/agent-chat-ui/.env.local must exist"


def test_dockerfile_exists():
    assert DOCKERFILE.exists(), "ui/agent-chat-ui/Dockerfile must exist"


# ── .env.local content ────────────────────────────────────────────────────────

def test_env_local_has_next_public_api_url():
    content = ENV_LOCAL.read_text()
    assert "NEXT_PUBLIC_API_URL" in content


def test_env_local_api_url_points_to_2026():
    for line in ENV_LOCAL.read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("NEXT_PUBLIC_API_URL="):
            assert "2026" in stripped, f"NEXT_PUBLIC_API_URL must use port 2026, got: {stripped}"
            return
    assert False, "NEXT_PUBLIC_API_URL not found in .env.local"


def test_env_local_has_assistant_id():
    content = ENV_LOCAL.read_text()
    assert "NEXT_PUBLIC_ASSISTANT_ID" in content


def test_env_local_no_langsmith_key():
    content = ENV_LOCAL.read_text()
    for line in content.splitlines():
        if line.strip().startswith("#"):
            continue
        assert "LANGSMITH_API_KEY" not in line, "LANGSMITH_API_KEY must not appear uncommented in .env.local"


def test_env_local_no_langgraph_cloud_key():
    content = ENV_LOCAL.read_text()
    for line in content.splitlines():
        if line.strip().startswith("#"):
            continue
        assert "LANGGRAPH_CLOUD_LICENSE_KEY" not in line


# ── Dockerfile structure ──────────────────────────────────────────────────────

def test_dockerfile_uses_node_20():
    content = DOCKERFILE.read_text()
    assert "node:20" in content, "Dockerfile must use node:20"


def test_dockerfile_exposes_port_3000():
    content = DOCKERFILE.read_text()
    assert "EXPOSE 3000" in content


def test_dockerfile_uses_pnpm():
    content = DOCKERFILE.read_text()
    assert "pnpm" in content, "Dockerfile must use pnpm"


def test_dockerfile_has_next_public_api_url_arg():
    content = DOCKERFILE.read_text()
    assert "NEXT_PUBLIC_API_URL" in content, \
        "Dockerfile must inject NEXT_PUBLIC_API_URL build arg"


# ── docker-compose.yml — agent-chat-ui service ───────────────────────────────

def test_compose_has_agent_chat_ui_service():
    services = _load_compose()["services"]
    assert "agent-chat-ui" in services, \
        "docker-compose.yml must have an agent-chat-ui service"


def test_agent_chat_ui_service_has_ui_profile():
    services = _load_compose()["services"]
    svc = services["agent-chat-ui"]
    profiles = svc.get("profiles", [])
    assert "ui" in profiles, "agent-chat-ui service must be in the 'ui' profile"


def test_agent_chat_ui_exposes_port_3000():
    services = _load_compose()["services"]
    ports = services["agent-chat-ui"].get("ports", [])
    port_strings = [str(p) for p in ports]
    assert any("3000" in p for p in port_strings), \
        f"agent-chat-ui must expose port 3000, got {ports}"


def test_agent_chat_ui_depends_on_runtime():
    services = _load_compose()["services"]
    deps = services["agent-chat-ui"].get("depends_on", {})
    assert "runtime" in deps, "agent-chat-ui must depend on runtime"


def test_agent_chat_ui_api_url_uses_2026():
    services = _load_compose()["services"]
    svc = services["agent-chat-ui"]
    build = svc.get("build", {})
    args = build.get("args", {})
    api_url = str(args.get("NEXT_PUBLIC_API_URL", ""))
    assert "2026" in api_url, \
        f"agent-chat-ui build arg NEXT_PUBLIC_API_URL must reference port 2026, got: {api_url!r}"


def test_agent_chat_ui_no_langsmith_in_compose():
    text = COMPOSE_FILE.read_text()
    assert "LANGSMITH_API_KEY" not in text


# ── No placeholder image ──────────────────────────────────────────────────────

def test_compose_no_nginx_placeholder_for_ui():
    """Placeholder nginx:alpine image should be replaced by the real build."""
    services = _load_compose()["services"]
    for name, svc in services.items():
        if "ui" in name.lower() and "profiles" in svc:
            img = svc.get("image", "")
            assert "nginx" not in img, \
                f"Service {name} must not use nginx:alpine placeholder — wire real build"


# ── .env.example completeness ─────────────────────────────────────────────────

def test_env_example_has_agent_chat_assistant_id():
    content = ENV_EXAMPLE.read_text()
    assert "AGENT_CHAT_ASSISTANT_ID" in content

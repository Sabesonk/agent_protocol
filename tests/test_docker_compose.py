"""U008 — Docker Compose Infrastructure tests (Layer 1, no Docker daemon).

Validates that all compose and Dockerfile artifacts are present and structurally correct.
No network calls, no Docker daemon required.
"""
import pathlib
import yaml

PROJECT_ROOT = pathlib.Path(__file__).parent.parent
COMPOSE_FILE = PROJECT_ROOT / "docker-compose.yml"
DOCKER_DIR = PROJECT_ROOT / "docker"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"


# ── Compose file presence & YAML validity ────────────────────────────────────

def test_docker_compose_file_exists():
    assert COMPOSE_FILE.exists(), "docker-compose.yml must exist"


def _load_compose() -> dict:
    return yaml.safe_load(COMPOSE_FILE.read_text())


def test_docker_compose_is_valid_yaml():
    compose = _load_compose()
    assert isinstance(compose, dict)


def test_compose_has_services_key():
    compose = _load_compose()
    assert "services" in compose


# ── Required services ────────────────────────────────────────────────────────

def test_compose_has_postgres_service():
    services = _load_compose()["services"]
    assert "postgres" in services


def test_compose_has_redis_service():
    services = _load_compose()["services"]
    assert "redis" in services


def test_compose_has_runtime_service():
    services = _load_compose()["services"]
    assert "runtime" in services


def test_compose_has_mcp_service():
    services = _load_compose()["services"]
    assert "mcp" in services


# ── Port bindings match spec ──────────────────────────────────────────────────

def test_runtime_exposes_port_2026():
    services = _load_compose()["services"]
    ports = services["runtime"].get("ports", [])
    port_strings = [str(p) for p in ports]
    assert any("2026" in p for p in port_strings), f"runtime must expose :2026, got {ports}"


def test_mcp_exposes_port_8000():
    services = _load_compose()["services"]
    ports = services["mcp"].get("ports", [])
    port_strings = [str(p) for p in ports]
    assert any("8000" in p for p in port_strings), f"mcp must expose :8000, got {ports}"


# ── OSS / phone-home guardrails (NFR-1, NFR-2) ───────────────────────────────

def test_compose_has_no_langsmith_key():
    text = COMPOSE_FILE.read_text()
    assert "LANGSMITH_API_KEY" not in text, "LANGSMITH_API_KEY must not appear in docker-compose.yml"


def test_compose_has_no_langgraph_cloud_key():
    text = COMPOSE_FILE.read_text()
    assert "LANGGRAPH_CLOUD_LICENSE_KEY" not in text


def test_openai_base_url_forwarded_to_runtime():
    """OPENAI_BASE_URL must be passed into the runtime container (§7 assertion requirement)."""
    services = _load_compose()["services"]
    env = services["runtime"].get("environment", {})
    env_keys = list(env.keys()) if isinstance(env, dict) else env
    assert any("OPENAI_BASE_URL" in str(k) for k in env_keys), \
        "runtime service must forward OPENAI_BASE_URL"


# ── Runtime healthcheck & dependency ordering ────────────────────────────────

def test_runtime_depends_on_postgres_healthy():
    services = _load_compose()["services"]
    deps = services["runtime"].get("depends_on", {})
    assert "postgres" in deps, "runtime must depend on postgres"
    if isinstance(deps, dict):
        assert deps["postgres"].get("condition") == "service_healthy", \
            "runtime must wait for postgres service_healthy"


def test_runtime_depends_on_redis_healthy():
    services = _load_compose()["services"]
    deps = services["runtime"].get("depends_on", {})
    assert "redis" in deps, "runtime must depend on redis"
    if isinstance(deps, dict):
        assert deps["redis"].get("condition") == "service_healthy", \
            "runtime must wait for redis service_healthy"


def test_postgres_has_healthcheck():
    services = _load_compose()["services"]
    assert "healthcheck" in services["postgres"], "postgres must have a healthcheck"


def test_redis_has_healthcheck():
    services = _load_compose()["services"]
    assert "healthcheck" in services["redis"], "redis must have a healthcheck"


def test_runtime_has_healthcheck():
    services = _load_compose()["services"]
    assert "healthcheck" in services["runtime"], "runtime must have a healthcheck"


# ── pgvector SQL init ────────────────────────────────────────────────────────

def test_init_pgvector_sql_exists():
    assert (DOCKER_DIR / "init-pgvector.sql").exists()


def test_init_pgvector_sql_creates_extension():
    sql = (DOCKER_DIR / "init-pgvector.sql").read_text().lower()
    assert "create extension" in sql and "vector" in sql


def test_postgres_mounts_init_sql():
    """init-pgvector.sql must be mounted into /docker-entrypoint-initdb.d/."""
    services = _load_compose()["services"]
    volumes = services["postgres"].get("volumes", [])
    vol_strings = [str(v) for v in volumes]
    assert any("init-pgvector.sql" in v and "docker-entrypoint-initdb.d" in v for v in vol_strings), \
        "postgres must mount init-pgvector.sql into docker-entrypoint-initdb.d"


# ── Dockerfiles exist ────────────────────────────────────────────────────────

def test_runtime_dockerfile_exists():
    assert (DOCKER_DIR / "runtime.Dockerfile").exists()


def test_mcp_dockerfile_exists():
    assert (DOCKER_DIR / "mcp.Dockerfile").exists()


def test_runtime_dockerfile_references_aegra_json():
    content = (DOCKER_DIR / "runtime.Dockerfile").read_text()
    assert "aegra.json" in content, "runtime.Dockerfile must COPY aegra.json"


def test_mcp_dockerfile_references_mcp_server():
    content = (DOCKER_DIR / "mcp.Dockerfile").read_text()
    assert "mcp_server" in content, "mcp.Dockerfile must COPY mcp_server/"


def test_runtime_dockerfile_has_openai_base_url_assertion():
    content = (DOCKER_DIR / "runtime.Dockerfile").read_text()
    assert "OPENAI_BASE_URL" in content, \
        "runtime.Dockerfile CMD must assert OPENAI_BASE_URL is set"


# ── .env.example completeness ────────────────────────────────────────────────

REQUIRED_ENV_VARS = [
    "OPENAI_BASE_URL",
    "ANTHROPIC_API_KEY",
    "DATABASE_URL",
    "REDIS_URL",
    "REDIS_BROKER_ENABLED",
    "LANGGRAPH_API_URL",
]


def test_env_example_has_required_vars():
    content = ENV_EXAMPLE.read_text()
    for var in REQUIRED_ENV_VARS:
        assert var in content, f".env.example missing required var: {var}"


def test_env_example_excludes_forbidden_keys():
    content = ENV_EXAMPLE.read_text()
    # Must not be uncommented assignments (commented-out mentions are fine as warnings)
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        assert "LANGSMITH_API_KEY" not in stripped
        assert "LANGGRAPH_CLOUD_LICENSE_KEY" not in stripped


# ── Volumes ───────────────────────────────────────────────────────────────────

def test_compose_declares_postgres_data_volume():
    compose = _load_compose()
    volumes = compose.get("volumes", {})
    assert "postgres_data" in volumes, "docker-compose.yml must declare postgres_data volume"

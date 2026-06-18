"""U001 scaffold validation tests — static analysis + dependency manifest checks."""
import pathlib

ROOT = pathlib.Path(__file__).parent.parent


def test_required_directories_exist():
    dirs = ["graphs", "mcp_server", "scripts", "ui", "tests", "server"]
    for d in dirs:
        assert (ROOT / d).is_dir(), f"Required directory missing: {d}"


def test_graphs_package():
    assert (ROOT / "graphs" / "__init__.py").exists(), "graphs/__init__.py missing"


def test_mcp_server_package():
    assert (ROOT / "mcp_server" / "__init__.py").exists(), "mcp_server/__init__.py missing"


def test_server_package():
    assert (ROOT / "server" / "__init__.py").exists(), "server/__init__.py missing"


def test_env_example_exists_with_required_keys():
    env_path = ROOT / ".env.example"
    assert env_path.exists(), ".env.example not found"
    content = env_path.read_text()
    required_keys = [
        "OPENAI_BASE_URL",
        "DATABASE_URL",
        "REDIS_URL",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
    ]
    for key in required_keys:
        assert key in content, f"Required key missing from .env.example: {key}"


def test_env_gitignored():
    gitignore = ROOT / ".gitignore"
    assert gitignore.exists(), ".gitignore not found"
    content = gitignore.read_text()
    assert ".env" in content, ".env not listed in .gitignore"


def test_pyproject_declares_all_required_deps():
    pyproject = ROOT / "pyproject.toml"
    assert pyproject.exists(), "pyproject.toml not found"
    content = pyproject.read_text()
    required = [
        "langgraph",
        "langgraph-checkpoint-postgres",
        "langchain",
        "deepagents",
        "langchain-mcp-adapters",
        "mcp",
        "langgraph-sdk",
        "fastapi",
        "uvicorn",
    ]
    for dep in required:
        assert dep in content, f"Required dependency missing from pyproject.toml: {dep}"


def test_agents_md_has_concrete_commands():
    agents_md = ROOT / "AGENTS.md"
    assert agents_md.exists(), "AGENTS.md not found"
    content = agents_md.read_text()
    assert "pytest" in content, "AGENTS.md missing pytest command"
    assert "uv" in content, "AGENTS.md missing uv install command"
    assert "2026" in content, "AGENTS.md missing runtime port reference (2026)"

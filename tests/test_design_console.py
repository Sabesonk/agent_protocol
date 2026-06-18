"""U013 — Deep-Agent Design Console tests (Layer 1).

Tests TypeScript/Python contract equivalence, file structure,
package.json deps, and docker-compose.yml service configuration.
No Node.js or Docker required.
"""
import json
import pathlib
import re

import yaml

PROJECT_ROOT = pathlib.Path(__file__).parent.parent
COMPOSE_FILE = PROJECT_ROOT / "docker-compose.yml"
CONSOLE_DIR = PROJECT_ROOT / "ui" / "design-console"
TYPES_FILE = CONSOLE_DIR / "src" / "types" / "deep_agent.ts"
FORM_FILE = CONSOLE_DIR / "src" / "components" / "DeepAgentForm.tsx"
PREVIEW_FILE = CONSOLE_DIR / "src" / "components" / "JsonPreview.tsx"
PAGE_FILE = CONSOLE_DIR / "src" / "app" / "page.tsx"
PACKAGE_JSON = CONSOLE_DIR / "package.json"
DOCKERFILE = CONSOLE_DIR / "Dockerfile"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"


def _load_compose() -> dict:
    return yaml.safe_load(COMPOSE_FILE.read_text())


# ── File existence ────────────────────────────────────────────────────────────

def test_design_console_directory_exists():
    assert CONSOLE_DIR.exists()


def test_types_file_exists():
    assert TYPES_FILE.exists()


def test_deep_agent_form_exists():
    assert FORM_FILE.exists()


def test_json_preview_exists():
    assert PREVIEW_FILE.exists()


def test_page_exists():
    assert PAGE_FILE.exists()


def test_package_json_exists():
    assert PACKAGE_JSON.exists()


def test_dockerfile_exists():
    assert DOCKERFILE.exists()


# ── TypeScript / Python contract equivalence (FR-12, critical) ───────────────

def _ts_interface_fields(name: str) -> set[str]:
    """Extract field names from a TypeScript interface by name."""
    content = TYPES_FILE.read_text()
    # Find the interface block
    pattern = rf"interface\s+{re.escape(name)}\s*\{{([^}}]+)\}}"
    match = re.search(pattern, content, re.DOTALL)
    if not match:
        return set()
    block = match.group(1)
    # Extract field names (before optional marker ? or :)
    fields = set(re.findall(r"^\s*(\w+)\??:", block, re.MULTILINE))
    return fields


def test_deep_agent_config_required_fields_in_ts():
    """model and system_prompt must be non-optional required fields in the TS interface."""
    content = TYPES_FILE.read_text()
    # Find the DeepAgentConfig interface
    match = re.search(r"interface\s+DeepAgentConfig\s*\{([^}]+)\}", content, re.DOTALL)
    assert match, "DeepAgentConfig interface not found in deep_agent.ts"
    block = match.group(1)
    # model and system_prompt must be present without ? (required)
    lines = [line.strip() for line in block.splitlines()]
    required = [l for l in lines if ":" in l and "?" not in l.split(":")[0]]
    required_names = {l.split(":")[0].strip() for l in required if l}
    assert "model" in required_names, "model must be a required field in DeepAgentConfig"
    assert "system_prompt" in required_names, "system_prompt must be a required field"


def test_subagent_config_required_fields_in_ts():
    """name, description, system_prompt must be required fields in SubagentConfig."""
    content = TYPES_FILE.read_text()
    match = re.search(r"interface\s+SubagentConfig\s*\{([^}]+)\}", content, re.DOTALL)
    assert match, "SubagentConfig interface not found"
    block = match.group(1)
    lines = [line.strip() for line in block.splitlines()]
    required = [l for l in lines if ":" in l and "?" not in l.split(":")[0]]
    required_names = {l.split(":")[0].strip() for l in required if l}
    assert "name" in required_names
    assert "description" in required_names
    assert "system_prompt" in required_names


def test_ts_deep_agent_config_fields_match_python():
    """All DeepAgentConfig field names must match the Python TypedDict (FR-12)."""
    from graphs.schemas import DeepAgentConfig as PyDeepAgentConfig
    py_fields = set(PyDeepAgentConfig.__annotations__.keys())

    ts_fields = _ts_interface_fields("DeepAgentConfig")
    assert ts_fields, "Could not parse DeepAgentConfig interface from TypeScript"

    missing_in_ts = py_fields - ts_fields
    assert not missing_in_ts, \
        f"Fields in Python DeepAgentConfig missing from TS interface: {missing_in_ts}"


def test_ts_subagent_config_fields_match_python():
    """All SubagentConfig field names must match the Python TypedDict (FR-12)."""
    from graphs.schemas import SubagentConfig as PySubagentConfig
    py_fields = set(PySubagentConfig.__annotations__.keys())

    ts_fields = _ts_interface_fields("SubagentConfig")
    assert ts_fields, "Could not parse SubagentConfig interface from TypeScript"

    missing_in_ts = py_fields - ts_fields
    assert not missing_in_ts, \
        f"Fields in Python SubagentConfig missing from TS interface: {missing_in_ts}"


def test_is_config_valid_function_exists():
    """isConfigValid must be exported from the types file."""
    content = TYPES_FILE.read_text()
    assert "isConfigValid" in content


def test_required_fields_constant_exists():
    content = TYPES_FILE.read_text()
    assert "REQUIRED_FIELDS" in content


# ── package.json ──────────────────────────────────────────────────────────────

def test_package_json_has_langgraph_sdk():
    pkg = json.loads(PACKAGE_JSON.read_text())
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    assert "@langchain/langgraph-sdk" in deps, \
        "package.json must declare @langchain/langgraph-sdk as a dependency"


def test_package_json_has_next():
    pkg = json.loads(PACKAGE_JSON.read_text())
    assert "next" in pkg.get("dependencies", {})


def test_package_json_has_test_script():
    pkg = json.loads(PACKAGE_JSON.read_text())
    assert "test" in pkg.get("scripts", {}), "package.json must have a 'test' script"


def test_package_json_has_vitest():
    pkg = json.loads(PACKAGE_JSON.read_text())
    dev_deps = pkg.get("devDependencies", {})
    assert "vitest" in dev_deps


# ── Components contain required data-testid attributes ───────────────────────

def test_form_has_save_button_testid():
    content = FORM_FILE.read_text()
    assert 'data-testid="btn-save"' in content


def test_form_has_run_button_testid():
    content = FORM_FILE.read_text()
    assert 'data-testid="btn-run"' in content


def test_form_save_disabled_on_empty_fields():
    """Save button must be disabled when required fields are empty (AC)."""
    content = FORM_FILE.read_text()
    # Should reference canSave or similar guard
    assert "canSave" in content or "disabled" in content


def test_form_has_model_input():
    content = FORM_FILE.read_text()
    assert 'data-testid="input-model"' in content


def test_form_has_system_prompt_textarea():
    content = FORM_FILE.read_text()
    assert 'data-testid="input-system-prompt"' in content


def test_form_has_add_subagent_button():
    content = FORM_FILE.read_text()
    assert 'data-testid="add-subagent"' in content


def test_json_preview_has_testid():
    content = PREVIEW_FILE.read_text()
    assert 'data-testid="json-preview"' in content


def test_json_preview_uses_json_stringify():
    content = PREVIEW_FILE.read_text()
    assert "JSON.stringify" in content, "JsonPreview must stringify the config"


# ── page.tsx ──────────────────────────────────────────────────────────────────

def test_page_uses_langgraph_sdk():
    content = PAGE_FILE.read_text()
    assert "langgraph-sdk" in content


def test_page_calls_assistants_create():
    """Save must call assistants.create via the SDK (FR-11)."""
    content = PAGE_FILE.read_text()
    assert "assistants.create" in content


def test_page_opens_agent_chat_ui_on_run():
    """Run must open agent-chat-ui with assistantId (FR-11)."""
    content = PAGE_FILE.read_text()
    assert "assistantId" in content


# ── docker-compose.yml — design-console service ───────────────────────────────

def test_compose_has_design_console_service():
    services = _load_compose()["services"]
    assert "design-console" in services


def test_design_console_has_ui_profile():
    services = _load_compose()["services"]
    svc = services["design-console"]
    assert "ui" in svc.get("profiles", [])


def test_design_console_exposes_port_3001():
    services = _load_compose()["services"]
    ports = services["design-console"].get("ports", [])
    assert any("3001" in str(p) for p in ports)


def test_design_console_depends_on_runtime():
    services = _load_compose()["services"]
    deps = services["design-console"].get("depends_on", {})
    assert "runtime" in deps


def test_design_console_api_url_in_build_args():
    services = _load_compose()["services"]
    build = services["design-console"].get("build", {})
    args = build.get("args", {})
    assert "NEXT_PUBLIC_API_URL" in args


# ── No phone-home ─────────────────────────────────────────────────────────────

def test_types_file_has_no_langsmith_reference():
    content = TYPES_FILE.read_text()
    assert "LANGSMITH" not in content
    assert "langgraph_cloud" not in content.lower()

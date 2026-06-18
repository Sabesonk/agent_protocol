"""U015 — Golden-Path End-to-End Validation tests (Layer 1).

All tests run offline (no live Aegra server, no Docker required).
They validate the dry-run path of e2e_golden_path.py and the static ACs
that can be verified without a running stack:
  AC-2  aegra.json declares three build styles
  AC-5  Design Console files exist + SDK wired
  AC-8  License-clean (no forbidden keys in files or env)
  AC-9  docker-compose.yml core services + healthchecks
"""
import json
import os
import pathlib
import sys

import pytest

PROJECT_ROOT = pathlib.Path(__file__).parent.parent
SCRIPT_DIR = PROJECT_ROOT / "scripts"
RESULTS_DIR = PROJECT_ROOT / "development" / "cr1" / "test_results"

sys.path.insert(0, str(SCRIPT_DIR))


# ── Import check ─────────────────────────────────────────────────────────────

def test_e2e_module_importable():
    """The golden-path script must be importable without side effects."""
    import importlib
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, "run_dry_run")
    assert hasattr(mod, "check_ac2")
    assert hasattr(mod, "check_ac5")
    assert hasattr(mod, "check_ac8")
    assert hasattr(mod, "check_ac9")
    assert hasattr(mod, "write_checklist")


# ── AC-2: Three build styles ──────────────────────────────────────────────────

def test_ac2_aegra_json_exists():
    assert (PROJECT_ROOT / "aegra.json").exists()


def test_ac2_has_three_graphs():
    manifest = json.loads((PROJECT_ROOT / "aegra.json").read_text())
    graphs = manifest.get("graphs", {})
    assert "chat" in graphs
    assert "agent" in graphs
    assert "deep" in graphs


def test_ac2_graph_paths_are_strings():
    manifest = json.loads((PROJECT_ROOT / "aegra.json").read_text())
    for key, path in manifest["graphs"].items():
        assert isinstance(path, str), f"graph '{key}' path must be a string"
        assert ":" in path, f"graph '{key}' path must be 'file.py:export_name'"


def test_ac2_check_function_passes():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.check_ac2()
    assert result.passed, f"AC-2 failed: {result.detail or result.error}"


# ── AC-5: Design Console ──────────────────────────────────────────────────────

def test_ac5_types_file_exists():
    assert (PROJECT_ROOT / "ui" / "design-console" / "src" / "types" / "deep_agent.ts").exists()


def test_ac5_form_component_exists():
    assert (PROJECT_ROOT / "ui" / "design-console" / "src" / "components" / "DeepAgentForm.tsx").exists()


def test_ac5_json_preview_exists():
    assert (PROJECT_ROOT / "ui" / "design-console" / "src" / "components" / "JsonPreview.tsx").exists()


def test_ac5_page_exists():
    assert (PROJECT_ROOT / "ui" / "design-console" / "src" / "app" / "page.tsx").exists()


def test_ac5_page_references_langgraph_sdk():
    page = (PROJECT_ROOT / "ui" / "design-console" / "src" / "app" / "page.tsx").read_text()
    assert "langgraph-sdk" in page


def test_ac5_package_json_includes_sdk():
    pkg = json.loads((PROJECT_ROOT / "ui" / "design-console" / "package.json").read_text())
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    sdk_present = any("langgraph-sdk" in k for k in deps)
    assert sdk_present, "design-console package.json must depend on @langchain/langgraph-sdk"


def test_ac5_check_function_passes():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.check_ac5()
    assert result.passed, f"AC-5 failed: {result.detail or result.error}"


# ── AC-8: License-clean ───────────────────────────────────────────────────────

def test_ac8_no_langsmith_key_in_compose():
    compose = (PROJECT_ROOT / "docker-compose.yml").read_text()
    for line in compose.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        # A bare key name in an env block is fine; only a populated value is forbidden
        import re
        assert not re.search(r"LANGSMITH_API_KEY\s*=\s*\S+", stripped), \
            f"docker-compose.yml must not set LANGSMITH_API_KEY: {stripped}"


def test_ac8_no_cloud_key_in_compose():
    compose = (PROJECT_ROOT / "docker-compose.yml").read_text()
    import re
    for line in compose.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        assert not re.search(r"LANGGRAPH_CLOUD_LICENSE_KEY\s*=\s*\S+", stripped), \
            f"docker-compose.yml must not set LANGGRAPH_CLOUD_LICENSE_KEY: {stripped}"


def test_ac8_no_langsmith_in_runtime_env():
    assert not os.environ.get("LANGSMITH_API_KEY"), \
        "LANGSMITH_API_KEY must not be set (NFR-1)"


def test_ac8_no_cloud_license_in_env():
    assert not os.environ.get("LANGGRAPH_CLOUD_LICENSE_KEY"), \
        "LANGGRAPH_CLOUD_LICENSE_KEY must not be set (NFR-1)"


def test_ac8_check_function_passes():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.check_ac8()
    assert result.passed, f"AC-8 failed: {result.detail or result.error}"


# ── AC-9: docker-compose.yml ──────────────────────────────────────────────────

def test_ac9_compose_has_all_core_services():
    import yaml
    compose = yaml.safe_load((PROJECT_ROOT / "docker-compose.yml").read_text())
    services = compose["services"]
    for svc in ["postgres", "redis", "runtime", "mcp"]:
        assert svc in services, f"docker-compose.yml missing service: {svc}"


def test_ac9_all_core_services_have_healthcheck():
    import yaml
    compose = yaml.safe_load((PROJECT_ROOT / "docker-compose.yml").read_text())
    services = compose["services"]
    for svc in ["postgres", "redis", "runtime", "mcp"]:
        assert "healthcheck" in services[svc], f"service '{svc}' missing healthcheck"


def test_ac9_runtime_depends_on_postgres_healthy():
    import yaml
    compose = yaml.safe_load((PROJECT_ROOT / "docker-compose.yml").read_text())
    deps = compose["services"]["runtime"].get("depends_on", {})
    assert "postgres" in deps
    assert deps["postgres"].get("condition") == "service_healthy"


def test_ac9_runtime_depends_on_redis_healthy():
    import yaml
    compose = yaml.safe_load((PROJECT_ROOT / "docker-compose.yml").read_text())
    deps = compose["services"]["runtime"].get("depends_on", {})
    assert "redis" in deps
    assert deps["redis"].get("condition") == "service_healthy"


def test_ac9_check_function_passes():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.check_ac9()
    assert result.passed, f"AC-9 failed: {result.detail or result.error}"


# ── dry-run integration ───────────────────────────────────────────────────────

def test_dry_run_returns_nine_results():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    results = mod.run_dry_run()
    assert len(results) == 9, f"Expected 9 AC results, got {len(results)}"


def test_dry_run_offline_acs_all_pass():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    results = mod.run_dry_run()
    offline = {r.ac: r for r in results if r.ac in ("AC-2", "AC-5", "AC-8", "AC-9")}
    for ac, r in offline.items():
        assert r.passed, f"{ac} offline check failed: {r.detail or r.error}"


def test_dry_run_result_has_correct_ac_labels():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    results = mod.run_dry_run()
    labels = {r.ac for r in results}
    expected = {f"AC-{i}" for i in range(1, 10)}
    assert labels == expected, f"Missing AC labels: {expected - labels}"


def test_write_checklist_creates_file(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(mod, "CHECKLIST_FILE", tmp_path / "ac_checklist.md")
    results = mod.run_dry_run()
    mod.write_checklist(results)
    assert (tmp_path / "ac_checklist.md").exists()
    content = (tmp_path / "ac_checklist.md").read_text()
    assert "AC-1" in content
    assert "AC-9" in content
    assert "|" in content  # markdown table


def test_checklist_contains_overall_status(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2e_golden_path", SCRIPT_DIR / "e2e_golden_path.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(mod, "CHECKLIST_FILE", tmp_path / "ac_checklist.md")
    results = mod.run_dry_run()
    mod.write_checklist(results)
    content = (tmp_path / "ac_checklist.md").read_text()
    assert "Overall" in content


# ── Shell script exists and is executable ────────────────────────────────────

def test_shell_script_exists():
    assert (PROJECT_ROOT / "scripts" / "e2e_golden_path.sh").exists()


def test_shell_script_references_dry_run():
    content = (PROJECT_ROOT / "scripts" / "e2e_golden_path.sh").read_text()
    assert "--dry-run" in content


def test_results_dir_documented():
    """The results dir should be mentioned in the shell script output."""
    content = (PROJECT_ROOT / "scripts" / "e2e_golden_path.sh").read_text()
    assert "ac_checklist.md" in content

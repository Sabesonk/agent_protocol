"""U005 — Runtime manifest & Aegra server wiring unit tests.

Layer 1 (unit, no Docker): manifest schema, Option D stub.
Server startup / /docs tests live in tests/integration/ (Layer 2, needs Postgres + Redis).
"""
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).parent.parent
REQUIRED_GRAPH_IDS = {"chat", "agent", "deep"}


# ── Manifest schema ────────────────────────────────────────────────────────

def test_aegra_json_is_valid_json():
    content = (ROOT / "aegra.json").read_text()
    data = json.loads(content)
    assert isinstance(data, dict)


def test_langgraph_json_is_valid_json():
    content = (ROOT / "langgraph.json").read_text()
    data = json.loads(content)
    assert isinstance(data, dict)


def test_aegra_json_has_graphs_key():
    data = json.loads((ROOT / "aegra.json").read_text())
    assert "graphs" in data, "aegra.json must have a 'graphs' key"


def test_all_graph_ids_present_in_aegra():
    data = json.loads((ROOT / "aegra.json").read_text())
    declared = set(data.get("graphs", {}).keys())
    missing = REQUIRED_GRAPH_IDS - declared
    assert not missing, f"aegra.json missing graph IDs: {missing}"


def test_all_graph_ids_present_in_langgraph():
    data = json.loads((ROOT / "langgraph.json").read_text())
    declared = set(data.get("graphs", {}).keys())
    missing = REQUIRED_GRAPH_IDS - declared
    assert not missing, f"langgraph.json missing graph IDs: {missing}"


def test_aegra_manifest_paths_reference_existing_files():
    """Every graph path in aegra.json must point to an existing file."""
    data = json.loads((ROOT / "aegra.json").read_text())
    for graph_id, path_spec in data.get("graphs", {}).items():
        file_part = path_spec.split(":")[0]
        resolved = (ROOT / file_part).resolve()
        assert resolved.exists(), f"Graph '{graph_id}' path not found: {file_part}"


def test_aegra_manifest_paths_have_export_name():
    """Every path spec must include an export name (module:export)."""
    data = json.loads((ROOT / "aegra.json").read_text())
    for graph_id, path_spec in data.get("graphs", {}).items():
        assert ":" in path_spec, f"Graph '{graph_id}' path missing ':export_name': {path_spec}"


def test_manifests_are_equivalent():
    """aegra.json and langgraph.json must declare the same graphs (FR-2)."""
    aegra = json.loads((ROOT / "aegra.json").read_text())
    langgraph = json.loads((ROOT / "langgraph.json").read_text())
    assert set(aegra.get("graphs", {}).keys()) == set(
        langgraph.get("graphs", {}).keys()
    ), "aegra.json and langgraph.json must list the same graph IDs"


# ── Option D stub ──────────────────────────────────────────────────────────

def test_option_d_app_importable():
    from server.option_d_app import app  # noqa: F401


def test_option_d_app_has_health_route():
    from fastapi.testclient import TestClient
    from server.option_d_app import app

    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_option_d_stub_returns_501_for_unknown_routes():
    """Stub routes return 501 until Option D is fully implemented."""
    from fastapi.testclient import TestClient
    from server.option_d_app import app

    client = TestClient(app)
    resp = client.get("/assistants")
    assert resp.status_code == 501


def test_option_d_stub_post_returns_501():
    from fastapi.testclient import TestClient
    from server.option_d_app import app

    client = TestClient(app)
    resp = client.post("/threads", json={})
    assert resp.status_code == 501


# ── Agent Protocol pin ─────────────────────────────────────────────────────

def test_no_langsmith_key_in_env_example():
    """NFR-1: .env.example must NOT set LANGSMITH_API_KEY or LANGGRAPH_CLOUD_LICENSE_KEY."""
    content = (ROOT / ".env.example").read_text()
    for forbidden in ("LANGSMITH_API_KEY=", "LANGGRAPH_CLOUD_LICENSE_KEY="):
        # Allow commented-out references but not active assignments
        for line in content.splitlines():
            stripped = line.strip()
            if not stripped.startswith("#"):
                assert forbidden not in stripped, (
                    f".env.example must not set {forbidden} (NFR-1)"
                )

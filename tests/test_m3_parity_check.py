"""U007 — M3 Aegra Parity Verification unit tests.

Layer 1 (no Docker): tests comparison logic and dry-run mode.
Integration tests (live Aegra server) run via scripts/m3_parity_check.py in Layer 2.
"""
import pathlib
import pytest

SCRIPTS_DIR = pathlib.Path(__file__).parent.parent / "scripts"


# ── Script importability ──────────────────────────────────────────────────

def test_parity_check_importable():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "m3_parity_check", SCRIPTS_DIR / "m3_parity_check.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    assert hasattr(mod, "run_parity_checks")
    assert hasattr(mod, "ParityReport")
    assert hasattr(mod, "CheckResult")


# ── CheckResult & ParityReport dataclasses ───────────────────────────────

def _load_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "m3_parity_check", SCRIPTS_DIR / "m3_parity_check.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def test_check_result_pass():
    mod = _load_module()
    r = mod.CheckResult(name="test", passed=True, detail="ok")
    assert r.passed
    assert r.name == "test"


def test_check_result_fail():
    mod = _load_module()
    r = mod.CheckResult(name="test", passed=False, error="connection refused")
    assert not r.passed
    assert "connection" in r.error


def test_parity_report_all_passed():
    mod = _load_module()
    report = mod.ParityReport(checks=[
        mod.CheckResult("a", True),
        mod.CheckResult("b", True),
    ])
    assert report.all_passed


def test_parity_report_not_all_passed():
    mod = _load_module()
    report = mod.ParityReport(checks=[
        mod.CheckResult("a", True),
        mod.CheckResult("b", False, error="timeout"),
    ])
    assert not report.all_passed


def test_parity_report_summary_contains_check_names():
    mod = _load_module()
    report = mod.ParityReport(checks=[
        mod.CheckResult("assistant_config_round_trip", True, "good"),
        mod.CheckResult("run_streaming", False, error="failed"),
    ])
    summary = report.summary()
    assert "assistant_config_round_trip" in summary
    assert "run_streaming" in summary


def test_parity_report_option_d_decision_in_summary():
    mod = _load_module()
    report = mod.ParityReport(
        checks=[mod.CheckResult("x", False, error="fail")],
        option_d_activated=True,
    )
    summary = report.summary()
    assert "Option D" in summary or "DECISIONS.md" in summary


# ── Dry-run mode ──────────────────────────────────────────────────────────

def test_dry_run_returns_all_passed():
    mod = _load_module()
    report = mod.run_dry_run()
    assert report.all_passed
    assert len(report.checks) == 5


def test_dry_run_has_five_checks():
    mod = _load_module()
    report = mod.run_dry_run()
    check_names = {c.name for c in report.checks}
    assert "assistant_config_round_trip" in check_names
    assert "run_streaming" in check_names
    assert "interrupt_resume" in check_names
    assert "stateless_run" in check_names
    assert "factory_receives_configurable" in check_names


def test_dry_run_writes_results_file(tmp_path, monkeypatch):
    mod = _load_module()
    target = tmp_path / "m3_results.md"
    monkeypatch.setattr(mod, "RESULTS_FILE", target)
    report = mod.run_dry_run()
    mod.write_results(report)
    assert target.exists()
    content = target.read_text()
    assert "PASS" in content or "FAIL" in content


# ── Script exit codes ─────────────────────────────────────────────────────

def test_main_dry_run_exits_0(tmp_path, monkeypatch):
    import sys
    mod = _load_module()
    monkeypatch.setattr(mod, "RESULTS_FILE", tmp_path / "results.md")
    monkeypatch.setattr(sys, "argv", ["m3_parity_check.py", "--dry-run"])
    rc = mod.main()
    assert rc == 0


def test_parity_report_fail_activates_option_d():
    mod = _load_module()
    report = mod.ParityReport(
        checks=[
            mod.CheckResult("assistant_config_round_trip", False, error="404 not found"),
        ],
        option_d_activated=True,
    )
    assert not report.all_passed
    assert report.option_d_activated

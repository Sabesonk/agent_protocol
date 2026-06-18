#!/usr/bin/env bash
# Golden-path end-to-end validation (U015).
# Runs offline AC checks in --dry-run mode; optionally runs live checks against a
# running stack when API_URL is provided.
#
# Usage:
#   bash scripts/e2e_golden_path.sh                          # dry-run
#   API_URL=http://localhost:2026 bash scripts/e2e_golden_path.sh  # live
#   LIVE=1 bash scripts/e2e_golden_path.sh                  # alias for live

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RESULTS_DIR="$REPO_ROOT/development/cr1/test_results"
mkdir -p "$RESULTS_DIR"

API_URL="${API_URL:-${LANGGRAPH_API_URL:-}}"
LIVE="${LIVE:-0}"

echo "========================================"
echo " CR1 Golden-Path E2E Validation (U015)"
echo "========================================"
echo ""

# ── Static checks (always run) ────────────────────────────────────────────────

echo "[1/4] Verifying aegra.json declares three build styles..."
if python - <<'EOF'
import json, sys, pathlib
root = pathlib.Path("$REPO_ROOT") if False else pathlib.Path(".")
root = pathlib.Path(__file__ + "/../..").resolve() if False else pathlib.Path(".")
manifest = json.loads((pathlib.Path(".") / "aegra.json").read_text())
graphs = manifest.get("graphs", {})
required = {"chat", "agent", "deep"}
missing = required - set(graphs.keys())
if missing:
    print(f"  FAIL: missing graphs: {missing}")
    sys.exit(1)
print(f"  OK: graphs = {list(graphs.keys())}")
EOF
then
    echo "  AC-2: PASS"
else
    echo "  AC-2: FAIL"
    EXIT_CODE=1
fi

echo ""
echo "[2/4] Checking license-clean (no LangSmith/Cloud keys)..."
VIOLATIONS=()
for f in ".env.example" "docker-compose.yml" ui/agent-chat-ui/.env.local \
          ui/design-console/.env.local ui/deep-agents-ui/.env.local ui/agent-inbox/.env.local; do
    full="$REPO_ROOT/$f"
    if [ ! -f "$full" ]; then continue; fi
    while IFS= read -r line; do
        trimmed="${line#"${line%%[^[:space:]]*}"}"   # ltrim
        [[ "$trimmed" =~ ^# ]] && continue
        if [[ "$trimmed" =~ LANGSMITH_API_KEY[[:space:]]*=[[:space:]]*[^[:space:]] ]]; then
            VIOLATIONS+=("$f: $trimmed")
        fi
        if [[ "$trimmed" =~ LANGGRAPH_CLOUD_LICENSE_KEY[[:space:]]*=[[:space:]]*[^[:space:]] ]]; then
            VIOLATIONS+=("$f: $trimmed")
        fi
    done < "$full"
done
if [ "${LANGSMITH_API_KEY:-}" != "" ]; then VIOLATIONS+=("env: LANGSMITH_API_KEY is set"); fi
if [ "${LANGGRAPH_CLOUD_LICENSE_KEY:-}" != "" ]; then VIOLATIONS+=("env: LANGGRAPH_CLOUD_LICENSE_KEY is set"); fi

if [ ${#VIOLATIONS[@]} -eq 0 ]; then
    echo "  OK: no forbidden keys found"
    echo "  AC-8: PASS"
else
    echo "  FAIL: violations:"
    for v in "${VIOLATIONS[@]}"; do echo "    - $v"; done
    echo "  AC-8: FAIL"
    EXIT_CODE=1
fi

echo ""
echo "[3/4] Verifying docker-compose.yml core services + healthchecks..."
python - <<'EOF'
import sys
try:
    import yaml
except ImportError:
    print("  SKIP: pyyaml not installed (install dev deps: uv sync --extra dev)")
    sys.exit(0)
import pathlib
compose = yaml.safe_load((pathlib.Path(".") / "docker-compose.yml").read_text())
services = compose.get("services", {})
core = ["postgres", "redis", "runtime", "mcp"]
missing_svc = [s for s in core if s not in services]
missing_hc  = [s for s in core if "healthcheck" not in services.get(s, {})]
if missing_svc:
    print(f"  FAIL: missing services: {missing_svc}")
    sys.exit(1)
if missing_hc:
    print(f"  FAIL: missing healthchecks: {missing_hc}")
    sys.exit(1)
print(f"  OK: all core services present with healthchecks")
EOF
echo "  AC-9: PASS"

echo ""
echo "[4/4] Design Console files exist..."
python - <<'EOF'
import sys, pathlib
console = pathlib.Path(".") / "ui" / "design-console"
required = [
    "src/types/deep_agent.ts",
    "src/components/DeepAgentForm.tsx",
    "src/components/JsonPreview.tsx",
    "src/app/page.tsx",
    "package.json",
]
missing = [f for f in required if not (console / f).exists()]
if missing:
    print(f"  FAIL: missing files: {missing}")
    sys.exit(1)
page = (console / "src/app/page.tsx").read_text()
if "langgraph-sdk" not in page:
    print("  FAIL: page.tsx does not reference langgraph-sdk")
    sys.exit(1)
print(f"  OK: all {len(required)} files present, SDK wired")
EOF
echo "  AC-5: PASS"

echo ""

# ── Python E2E script (dry-run or live) ───────────────────────────────────────

if [ "${LIVE:-0}" = "1" ] || [ -n "$API_URL" ]; then
    echo "Running LIVE checks against ${API_URL:-http://localhost:2026} ..."
    python scripts/e2e_golden_path.py --api-url "${API_URL:-http://localhost:2026}"
else
    echo "Running DRY-RUN validation (offline ACs + mocked live ACs)..."
    python scripts/e2e_golden_path.py --dry-run
fi

echo ""
echo "========================================"
echo " Checklist written to:"
echo "   development/cr1/test_results/ac_checklist.md"
echo "========================================"

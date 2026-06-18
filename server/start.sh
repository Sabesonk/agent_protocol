#!/usr/bin/env bash
# Start the runtime server (Aegra primary, or Option D fallback).
# Usage:
#   ./server/start.sh              # Aegra (primary, port 2026)
#   ./server/start.sh --option-d   # Option D FastAPI fallback (port 2026)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

MODE="${1:-}"

if [[ "$MODE" == "--option-d" ]]; then
  echo "Starting Option D (custom FastAPI fallback) on :2026 ..."
  exec uvicorn server.option_d_app:app --host 0.0.0.0 --port 2026 "$@"
else
  echo "Starting Aegra on :2026 ..."
  exec aegra dev --host 0.0.0.0 --port 2026 --no-db-check "$@"
fi

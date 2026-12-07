#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

cleanup() {
  docker compose down -v >/dev/null 2>&1 || true
}
trap cleanup EXIT

mkdir -p results

docker compose up -d postgres mysql sqlserver

PYTHON_BIN="${PYTHON_BIN:-python3}"
if command -v py >/dev/null 2>&1 && py -3.12 --version >/dev/null 2>&1; then
  PYTHON_BIN="py -3.12"
fi

$PYTHON_BIN experiments/postgres_lab.py
$PYTHON_BIN experiments/mysql_lab.py
$PYTHON_BIN experiments/sqlserver_lab.py
$PYTHON_BIN scripts/build-evidence.py

echo "Lab results written to results/"

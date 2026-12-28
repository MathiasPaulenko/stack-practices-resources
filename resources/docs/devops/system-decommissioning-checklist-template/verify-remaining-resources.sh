#!/usr/bin/env bash
# Verify a normalized inventory for resources left behind by a retired service.
# Usage: SERVICE_NAME=legacy-auth-service INVENTORY=fixtures/decommission-inventory.json ./verify-remaining-resources.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_NAME="${SERVICE_NAME:-legacy-auth-service}"
INVENTORY="${INVENTORY:-$SCRIPT_DIR/fixtures/decommission-inventory.json}"

if [[ ! -f "$INVENTORY" ]]; then
  echo "error: inventory file not found: $INVENTORY" >&2
  exit 64
fi

PYTHON=""
if [[ -n "${PYTHON_BIN:-}" ]]; then
  candidates=("$PYTHON_BIN")
else
  candidates=(python3 python py)
fi

for candidate in "${candidates[@]}"; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" --version >/dev/null 2>&1; then
    PYTHON="$candidate"
    break
  fi
done

if [[ -z "$PYTHON" ]]; then
  echo "error: a working python3, python, or py executable is required" >&2
  exit 69
fi

# Cloud collection is intentionally outside this wrapper. Export the account,
# Kubernetes, DNS, CI/CD, and IaC inventory first; the tested scanner applies
# the residual-resource decision logic to that normalized evidence.
"$PYTHON" "$SCRIPT_DIR/scan_decommission.py" --service "$SERVICE_NAME" --inventory "$INVENTORY" "$@"

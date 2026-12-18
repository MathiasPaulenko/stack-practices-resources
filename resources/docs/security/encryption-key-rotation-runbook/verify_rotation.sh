#!/usr/bin/env bash
# Verify a local rotation_lab database after a drill.
#
# Usage:
#   ./verify_rotation.sh [drill.db] [drill-keyring.json] [sample-size]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python}"
DB="${1:-drill.db}"
KEYRING="${2:-drill-keyring.json}"
SAMPLE="${3:-5}"

if [ ! -f "$DB" ]; then
    echo "ERROR database not found: $DB" >&2
    exit 1
fi

if [ ! -f "$KEYRING" ]; then
    echo "ERROR keyring not found: $KEYRING" >&2
    exit 1
fi

echo "Row counts by key version:"
"$PYTHON_BIN" "$SCRIPT_DIR/rotation_lab.py" status --db "$DB"

echo "Decrypt sample:"
"$PYTHON_BIN" "$SCRIPT_DIR/rotation_lab.py" verify \
    --db "$DB" \
    --keyring "$KEYRING" \
    --sample "$SAMPLE"

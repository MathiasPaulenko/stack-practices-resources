#!/usr/bin/env bash
# Builds the demo image locally and loads it into the kind cluster.
# Usage: ./build-and-load.sh [kind-cluster-name]
set -euo pipefail
source "$(dirname "$0")/lib.sh"

CLUSTER_NAME="${1:-cm-secret-lab}"
log "building config-demo-app:1.0.0"
docker build -t config-demo-app:1.0.0 "$LAB_DIR/demo-app"
if command -v kind >/dev/null 2>&1; then
  KIND=kind
elif [ -n "${KIND_BIN:-}" ]; then
  KIND="$KIND_BIN"
else
  echo "ERROR: kind not found in PATH; set KIND_BIN" >&2
  exit 1
fi
log "loading image into kind cluster $CLUSTER_NAME"
"$KIND" load docker-image config-demo-app:1.0.0 --name "$CLUSTER_NAME"

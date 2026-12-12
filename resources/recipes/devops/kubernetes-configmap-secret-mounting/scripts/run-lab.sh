#!/usr/bin/env bash
# Runs the whole lab end to end against a kind cluster and writes evidence/.
#
# Prerequisites: docker, kubectl, kind, and a cluster created with:
#   kind create cluster --name cm-secret-lab
# Optional env vars:
#   KIND_BIN=/path/to/kind.exe   KUBE_CONTEXT=kind-cm-secret-lab
#
# Usage:
#   ./run-lab.sh              # full run: build image, capture everything
#   ./run-lab.sh --skip-build # reuse the image already loaded in the cluster
set -euo pipefail
source "$(dirname "$0")/lib.sh"

if [ "${1:-}" != "--skip-build" ]; then
  KIND_BIN="${KIND_BIN:-kind}" bash "$(dirname "$0")/build-and-load.sh"
fi

{
  echo "# lab environment"
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo
  echo "## kubectl client/server versions"
  kc version 2>&1
  echo
  echo "## node"
  kc get nodes -o wide 2>&1
  echo
  echo "## kind version"
  "${KIND_BIN:-kind}" version 2>&1 || true
} > "$EVIDENCE_DIR/cluster-info.txt"

ensure_tls_secret
bash "$(dirname "$0")/capture-layout.sh"
bash "$(dirname "$0")/measure-propagation.sh"
bash "$(dirname "$0")/capture-failures.sh"

log "full lab run complete — evidence in $EVIDENCE_DIR"
ls "$EVIDENCE_DIR"

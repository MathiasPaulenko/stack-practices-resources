#!/usr/bin/env bash
# Applies the base objects and the pattern deployments, then captures what
# the containers actually receive: env vars, file listings, symlinks,
# permissions, filesystem types. Everything lands in evidence/.
set -euo pipefail
source "$(dirname "$0")/lib.sh"

ensure_tls_secret
log "applying base objects"
kc apply -f "$KLAB/base/configmap.yaml" -f "$KLAB/base/secret.yaml" \
        -f "$KLAB/base/configmap-immutable.yaml" -f "$KLAB/base/tls-secret.yaml" >/dev/null

log "applying pattern deployments"
kc apply -f "$KLAB/patterns/env.yaml" \
        -f "$KLAB/patterns/volume-configmap.yaml" \
        -f "$KLAB/patterns/volume-secret.yaml" \
        -f "$KLAB/patterns/volume-projected.yaml" \
        -f "$KLAB/patterns/volume-tls.yaml" \
        -f "$KLAB/patterns/subpath.yaml" \
        -f "$KLAB/patterns/immutable.yaml" >/dev/null

for d in pattern-env pattern-volume-configmap pattern-volume-secret pattern-volume-projected pattern-volume-tls pattern-subpath pattern-immutable; do
  wait_deploy_ready "$d"
done

exec_in() {
  local deploy="$1"; shift
  local pod
  pod=$(kc get pods -l "lab-pattern=${deploy#pattern-}" -o jsonpath='{.items[0].metadata.name}')
  kc exec "$pod" -- "$@" 2>&1
}

{
  echo "# what the env pattern container sees"
  echo "## command: env | grep -E 'GREETING|LOG_LEVEL|DATABASE|API_KEY|greeting'"
  exec_in pattern-env sh -c "env | grep -E 'GREETING|LOG_LEVEL|DATABASE|API_KEY|greeting' | sort"
  echo
  echo "## note: config.yaml (multi-line key) is also an env var here — one long line"
  exec_in pattern-env sh -c "env | grep -c '^config.yaml=' || echo 0"
} > "$EVIDENCE_DIR/layout-env.txt"

{
  echo "# ConfigMap volume at /etc/probe/vol"
  echo "## ls -la"
  exec_in pattern-volume-configmap ls -la /etc/probe/vol
  echo
  echo "## readlink resolution chain"
  exec_in pattern-volume-configmap sh -c "ls -la /etc/probe/vol/..data 2>&1; readlink /etc/probe/vol/greeting; readlink /etc/probe/vol/..data"
  echo
  echo "## file contents"
  exec_in pattern-volume-configmap sh -c "cat /etc/probe/vol/greeting"
  echo
  echo "## what actually backs the mount (/proc/mounts)"
  exec_in pattern-volume-configmap sh -c "grep '/etc/probe/vol' /proc/mounts"
  echo
  echo "## NOTE: /dev/sdd ext4 — the node's disk, NOT tmpfs."
  echo "## ConfigMap volumes moved from tmpfs to local disk in kubernetes/kubernetes#25306"
  echo "## so they count as ephemeral storage instead of kubelet memory."
  echo
  echo "## stat without -L stats the SYMLINK (always 777 — meaningless)"
  exec_in pattern-volume-configmap sh -c "stat -c '%a %n' /etc/probe/vol/greeting"
  echo "## stat -L follows the chain to the real file"
  exec_in pattern-volume-configmap sh -c "stat -L -c '%a %U:%G %n' /etc/probe/vol/greeting /etc/probe/vol/config.yaml"
} > "$EVIDENCE_DIR/layout-volume-configmap.txt"

{
  echo "# Secret volume at /etc/app/secrets with defaultMode 0400"
  echo "## ls -la"
  exec_in pattern-volume-secret ls -la /etc/app/secrets
  echo
  echo "## stat without -L stats the SYMLINK — 777 regardless of defaultMode"
  exec_in pattern-volume-secret sh -c "stat -c '%a %n' /etc/app/secrets/DATABASE_PASSWORD"
  echo "## stat -L follows to the real file — the defaultMode 0400 actually applied"
  exec_in pattern-volume-secret sh -c "stat -L -c '%a %U:%G %n' /etc/app/secrets/DATABASE_PASSWORD /etc/app/secrets/API_KEY"
  echo
  echo "## what backs the mount — tmpfs, unlike a ConfigMap volume"
  exec_in pattern-volume-secret sh -c "grep '/etc/app/secrets' /proc/mounts"
} > "$EVIDENCE_DIR/layout-volume-secret.txt"

{
  echo "# Projected volume at /etc/probe/proj merging ConfigMap + Secret"
  echo "## ls -la — keys from BOTH sources share one directory"
  exec_in pattern-volume-projected ls -la /etc/probe/proj
  echo
  echo "## stat -L (follows the symlinks)"
  exec_in pattern-volume-projected sh -c "stat -L -c '%a %n' /etc/probe/proj/greeting /etc/probe/proj/DATABASE_PASSWORD"
  echo
  echo "## backing filesystem — projected volumes with a secret source are tmpfs too"
  exec_in pattern-volume-projected sh -c "grep '/etc/probe/proj' /proc/mounts"
} > "$EVIDENCE_DIR/layout-projected.txt"

{
  echo "# subPath single-file mount at /etc/probe/sub/greeting"
  echo "## ls -la — NOTE: a regular file, not a symlink chain"
  exec_in pattern-subpath ls -la /etc/probe/sub
  echo
  echo "## compare with a whole-volume mount, which is all symlinks"
  echo "(see layout-volume-configmap.txt)"
  echo
  echo "## stat"
  exec_in pattern-subpath sh -c "stat -c '%a %n' /etc/probe/sub/greeting"
} > "$EVIDENCE_DIR/layout-subpath.txt"

{
  echo "# TLS secret mounted at /etc/tls"
  echo "## ls -la"
  exec_in pattern-volume-tls ls -la /etc/tls
  echo
  echo "## file types and permissions (stat -L follows symlinks)"
  exec_in pattern-volume-tls sh -c "stat -L -c '%a %n' /etc/tls/tls.crt /etc/tls/tls.key"
  echo
  echo "## backing filesystem"
  exec_in pattern-volume-tls sh -c "grep '/etc/tls' /proc/mounts"
} > "$EVIDENCE_DIR/layout-tls.txt"

log "layout evidence written"
ls "$EVIDENCE_DIR"

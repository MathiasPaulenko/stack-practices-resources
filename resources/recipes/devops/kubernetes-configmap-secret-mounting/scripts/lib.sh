# Shared helpers for the lab scripts. Sourced, not executed.
set -euo pipefail

LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EVIDENCE_DIR="$LAB_DIR/evidence"
# kubectl is a Windows binary: file arguments must be Windows-style paths.
# Bash itself keeps using LAB_DIR (MSYS style) for reads/writes.
if command -v cygpath >/dev/null 2>&1; then
  KLAB="$(cygpath -m "$LAB_DIR")"
else
  KLAB="$LAB_DIR"
fi
CONTEXT="${KUBE_CONTEXT:-kind-cm-secret-lab}"
mkdir -p "$EVIDENCE_DIR"

kc() {
  # MSYS_NO_PATHCONV stops Git Bash on Windows from rewriting container
  # paths like /etc/app into C:/Program Files/Git/etc/app.
  MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' kubectl --context "$CONTEXT" "$@"
}

log() {
  echo "[lab] $*"
}

wait_pod_running() {
  local pod="$1" timeout="${2:-60}"
  log "waiting for pod/$pod to be Running"
  kc wait --for=condition=Ready "pod/$pod" --timeout="${timeout}s" >/dev/null 2>&1 || true
  local phase
  phase=$(kc get pod "$pod" -o jsonpath='{.status.phase}' 2>/dev/null || echo missing)
  if [ "$phase" != "Running" ]; then
    echo "ERROR: pod/$pod is $phase after ${timeout}s" >&2
    return 1
  fi
}

wait_deploy_ready() {
  local deploy="$1" timeout="${2:-90}"
  log "waiting for deploy/$deploy"
  kc rollout status "deploy/$deploy" --timeout="${timeout}s" >/dev/null
}

ensure_tls_secret() {
  # The repo does not ship a private key — even a throwaway one trips secret
  # scanning. Generate a self-signed cert locally on first run instead.
  if [ -f "$LAB_DIR/base/tls-secret.yaml" ]; then
    return 0
  fi
  log "generating self-signed demo cert for tls-secret (not committed)"
  local tmp wtmp
  tmp=$(mktemp -d)
  # openssl is a Windows binary here — give it Windows-style paths.
  if command -v cygpath >/dev/null 2>&1; then wtmp="$(cygpath -m "$tmp")"; else wtmp="$tmp"; fi
  MSYS_NO_PATHCONV=1 openssl req -x509 -nodes -days 3650 -newkey rsa:2048 \
    -keyout "$wtmp/tls.key" -out "$wtmp/tls.crt" -subj "/CN=demo.internal" >/dev/null 2>&1
  {
    echo "# GENERATED LOCALLY by scripts/lib.sh — do not commit."
    echo "# Regenerate any time; it is a throwaway self-signed cert for demo.internal."
    echo "apiVersion: v1"
    echo "kind: Secret"
    echo "metadata:"
    echo "  name: tls-secret"
    echo "type: kubernetes.io/tls"
    echo "data:"
    echo "  tls.crt: $(base64 -w0 "$tmp/tls.crt" 2>/dev/null || base64 "$tmp/tls.crt" | tr -d '\n')"
    echo "  tls.key: $(base64 -w0 "$tmp/tls.key" 2>/dev/null || base64 "$tmp/tls.key" | tr -d '\n')"
  } > "$LAB_DIR/base/tls-secret.yaml"
  rm -rf "$tmp"
}

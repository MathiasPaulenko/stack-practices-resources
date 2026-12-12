#!/usr/bin/env bash
# Measures how a ConfigMap edit propagates to running pods.
#
# One probe pod consumes the same key four ways (env, volume, subPath,
# projected). Five fleet pods mount it as a plain volume. The script patches
# the ConfigMap three times and records, per pod, the seconds from patch to
# the new value appearing in that pod's own log output.
#
# Outputs:
#   evidence/propagation.csv      — edit,pod,path,latency_seconds
#   evidence/propagation-probe.txt — probe log transitions + analysis
#   evidence/propagation-fleet.txt — per-pod latency table + analysis
set -euo pipefail
source "$(dirname "$0")/lib.sh"

WORKDIR=$(mktemp -d)
trap 'rm -rf "$WORKDIR"' EXIT

log "resetting configmap to v1 and (re)deploying probes"
kc apply -f "$KLAB/base/configmap.yaml" >/dev/null
kc delete pod probe --ignore-not-found >/dev/null 2>&1 || true
kc delete deploy probe-fleet --ignore-not-found >/dev/null 2>&1 || true
# deletion cascades asynchronously — a re-applied replicaset with the same
# pod-template hash can adopt still-terminating pods, and those carry stale
# log lines that would fake instant latencies. Wait until they are really gone.
for _ in $(seq 1 90); do
  left=$(kc get pods -l lab-pattern=probe-fleet --no-headers 2>/dev/null | wc -l || true)
  probe_left=$(kc get pod probe --no-headers 2>/dev/null | wc -l || true)
  [ "$left" -eq 0 ] && [ "$probe_left" -eq 0 ] && break
  sleep 1
done
kc apply -f "$KLAB/patterns/probe.yaml" -f "$KLAB/patterns/probe-replicas.yaml" >/dev/null
wait_pod_running probe 90
wait_deploy_ready probe-fleet 120
sleep 4

# Stream every pod's log to a local file in the background.
log "starting log capture"
kubectl_logs_pids=()
kc logs -f probe --timestamps=false > "$WORKDIR/probe.log" 2>/dev/null &
kubectl_logs_pids+=($!)
fleet_pods=$(kc get pods -l lab-pattern=probe-fleet -o jsonpath='{.items[*].metadata.name}')
for p in $fleet_pods; do
  kc logs -f "$p" > "$WORKDIR/$p.log" 2>/dev/null &
  kubectl_logs_pids+=($!)
done
sleep 2

echo "edit,pod,path,latency_seconds" > "$EVIDENCE_DIR/propagation.csv"

for v in 2 3 4; do
  t0=$(date -u +%s)
  t0h=$(date -u +%H:%M:%S)
  log "patching greeting=v$v at $t0h"
  echo "\$ kubectl patch configmap app-config --type merge -p '{\"data\":{\"greeting\":\"v$v\"}}'"
  kc patch configmap app-config --type merge -p "{\"data\":{\"greeting\":\"v$v\"}}" >/dev/null

  # wait until every pod shows vol=v$v, or 110s pass
  deadline=$((t0 + 110))
  declare -A seen=()
  while [ "$(date -u +%s)" -lt "$deadline" ]; do
    all=yes
    for target in probe $fleet_pods; do
      [ -n "${seen[$target]:-}" ] && continue
      if grep -q "vol=v$v " "$WORKDIR/$target.log" 2>/dev/null || grep -q "vol=v$v$" "$WORKDIR/$target.log" 2>/dev/null; then
        now=$(date -u +%s)
        seen[$target]=$((now - t0))
      else
        all=no
      fi
    done
    [ "$all" = "yes" ] && break
    sleep 1
  done

  log "edit v$v complete: probe latency ${seen[probe]:-n/a}"
  for target in probe $fleet_pods; do
    lat="${seen[$target]:-timeout}"
    echo "v$v,$target,volume,$lat" >> "$EVIDENCE_DIR/propagation.csv"
  done
  unset seen
  declare -A seen=()
done

# stop log capture
for pid in "${kubectl_logs_pids[@]}"; do kill "$pid" 2>/dev/null || true; done

# ---- probe analysis: the four paths side by side
{
  echo "# probe pod — one ConfigMap key consumed four ways, patched v1→v2→v3→v4"
  echo "# (container prints every second: env / volume / subPath / projected)"
  echo
  echo "## log lines where something changed (first occurrence of each distinct line)"
  awk '{rest=$0; sub(/^[^ ]+ /,"",rest); if(!seen[rest]++) print}' "$WORKDIR/probe.log" | grep -E 'vol=' | head -60
  echo
  echo "## reading: env= and sub= never leave v1; vol= and proj= jump together,"
  echo "## some seconds after each patch. Those seconds are the kubelet sync delay."
} > "$EVIDENCE_DIR/propagation-probe.txt"

# ---- fleet analysis: spread across pods
{
  echo "# five replicas mounting the same ConfigMap — per-edit propagation latency (seconds)"
  echo
  cat "$EVIDENCE_DIR/propagation.csv"
  echo
  echo "## summary per edit"
  for v in 2 3 4; do
    vals=$(grep "^v$v,probe-fleet" "$EVIDENCE_DIR/propagation.csv" | awk -F, '{print $4}' | grep -v timeout | sort -n)
    if [ -n "$vals" ]; then
      min=$(echo "$vals" | head -1); max=$(echo "$vals" | tail -1)
      echo "edit v$v: min=${min}s max=${max}s values=$(echo $vals | tr '\n' ' ')"
    fi
  done
} > "$EVIDENCE_DIR/propagation-fleet.txt"

log "propagation evidence written"

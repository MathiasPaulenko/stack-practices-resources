#!/usr/bin/env bash
# Captures the failure modes: missing keys/objects, immutable edits,
# read-only mounts, and mount shadowing. Evidence lands in evidence/.
set -euo pipefail
source "$(dirname "$0")/lib.sh"

log "applying failure-mode pods"
kc delete pod fail-missing-key fail-missing-key-optional fail-missing-object fail-shadowing baseline-no-mount --ignore-not-found >/dev/null 2>&1 || true
kc apply -f "$KLAB/failures/missing-key-required.yaml" \
        -f "$KLAB/failures/missing-key-optional.yaml" \
        -f "$KLAB/failures/missing-object.yaml" \
        -f "$KLAB/failures/shadowing.yaml" >/dev/null

log "giving the kubelet 15s to try (and fail) to start things"
sleep 15

{
  echo "# missing key, optional omitted (default false) — env reference"
  echo "## pod status"
  kc get pod fail-missing-key 2>&1
  echo
  echo "## events (kubectl describe pod)"
  kc describe pod fail-missing-key 2>&1 | sed -n '/Events:/,$p'
} > "$EVIDENCE_DIR/failure-missing-key.txt"

{
  echo "# missing key with optional: true — the pod starts and the var is simply unset"
  echo "## pod status"
  kc get pod fail-missing-key-optional 2>&1
  echo
  echo "## env output filtered — nothing named MISSING_MAYBE exists"
  kc exec fail-missing-key-optional -- sh -c 'env | grep MISSING_MAYBE || echo "(unset — no such variable)"' 2>&1
} > "$EVIDENCE_DIR/failure-optional.txt"

{
  echo "# missing ConfigMap object, volume reference, optional omitted"
  echo "## pod status"
  kc get pod fail-missing-object 2>&1
  echo
  echo "## events"
  kc describe pod fail-missing-object 2>&1 | sed -n '/Events:/,$p'
} > "$EVIDENCE_DIR/failure-missing-object.txt"

{
  echo "# trying to edit an immutable ConfigMap"
  echo "## command: kubectl patch configmap frozen-config -p '{\"data\":{\"greeting\":\"changed\"}}'"
  kc patch configmap frozen-config --type merge -p '{"data":{"greeting":"changed"}}' 2>&1 || true
  echo
  echo "## the object still says:"
  kc get configmap frozen-config -o jsonpath='{.data.greeting}'; echo
} > "$EVIDENCE_DIR/failure-immutable-edit.txt"

pod=$(kc get pods -l lab-pattern=volume-configmap -o jsonpath='{.items[0].metadata.name}')
{
  echo "# write attempt inside a readOnly ConfigMap mount"
  echo "## command: echo hijacked > /etc/probe/vol/greeting"
  kc exec "$pod" -- sh -c 'echo hijacked > /etc/probe/vol/greeting' 2>&1 || true
  echo
  echo "## file still contains:"
  kc exec "$pod" -- cat /etc/probe/vol/greeting 2>&1
} > "$EVIDENCE_DIR/failure-readonly-write.txt"

{
  echo "# mount shadowing — what happens to files baked into the image"
  echo "## baseline pod, no mount: ls /etc/app"
  kc exec baseline-no-mount -- ls -la /etc/app 2>&1
  echo
  echo "## shadowed pod, ConfigMap volume over /etc/app: ls /etc/app"
  kc exec fail-shadowing -- ls -la /etc/app 2>&1
  echo
  echo "## reading: app.conf and extra.conf (baked into the image) are gone —"
  echo "## the mount point now shows the ConfigMap keys instead."
} > "$EVIDENCE_DIR/failure-shadowing.txt"

log "failure evidence written"

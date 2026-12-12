#!/usr/bin/env bash
# Records the real propagation measurement as an animated terminal GIF.
#
# Runs INSIDE the capture container (see Dockerfile.capture). One consistent
# session produces every surface at once:
#   evidence/propagation.csv, propagation-probe.txt, propagation-fleet.txt
#     — written by scripts/measure-propagation.sh, running live in a tmux pane
#   evidence/layout-flip.txt — ls -la of the volume before/after the v2 flip
#   configmap-secret-propagation.cast / .gif — this recording (repo root)
#
# The recording is real time: no scripted output, no re-typed commands. The
# wait before the flip is compressed in post-production (trim-cast.py) and
# the page declares it.
#
# Host-side preparation:
#   kubectl config view --minify --flatten --context=kind-cm-secret-lab \
#     | sed 's|https://127.0.0.1:[0-9]*|https://172.22.0.2:6443|' > capture-kubeconfig.yaml
#   (172.22.0.2 is the control-plane container IP on the "kind" docker network —
#    check with: docker inspect cm-secret-lab-control-plane)
#   docker build -f Dockerfile.capture -t cm-secret-capture .
#   docker run --rm --network kind \
#     -v "$PWD:/lab" -v "$PWD/capture-kubeconfig.yaml:/root/.kube/config:ro" \
#     cm-secret-capture
set -euo pipefail

COLS=104
ROWS=30
WORK=/work
CAST=/lab/configmap-secret-propagation.cast
GIF=/lab/configmap-secret-propagation.gif
mkdir -p "$WORK"

cd /lab
export KUBE_CONTEXT="${KUBE_CONTEXT:-kind-cm-secret-lab}"

# quick connectivity check — fail fast with a readable error
if ! kubectl --context "$KUBE_CONTEXT" get nodes >/dev/null 2>&1; then
  echo "ERROR: cannot reach the cluster from inside the container." >&2
  echo "Check that the kubeconfig server is the control-plane container IP" >&2
  echo "on the kind network and that this container runs with --network kind." >&2
  exit 1
fi

tmux kill-session -t cap 2>/dev/null || true
tmux new-session -d -s cap -x "$COLS" -y "$ROWS"
tmux set -g status off
# pane 0 (top, large): probe log stream. The measurement deletes and recreates
# the probe pod, so a single logs -f would die with the old pod — re-attach in
# a loop until the measurement end makes the pod disappear for good.
tmux send-keys -t cap:0.0 -l 'while true; do kubectl logs -f probe 2>/dev/null; sleep 1; done'
tmux send-keys -t cap:0.0 Enter
# pane 1 (bottom): the measurement driver — the real script, unmodified
tmux split-window -v -t cap -l 8
tmux send-keys -t cap:0.1 -l 'cd /lab && bash ./scripts/measure-propagation.sh; echo "measure-exit=$?" > /work/measure.done; sleep 3600'
tmux send-keys -t cap:0.1 Enter

# watcher: records epoch timestamps of the v2 patch and the probe flip,
# stops the recording shortly after the flip, and captures the symlink
# before/after listing around the flip.
(
  # wait until the RECREATED probe's volume is listable — the measurement
  # deletes and recreates the pod, and exec-ing into the old one would capture
  # a stale layout. Tell them apart by pod uid.
  old_uid=$(kubectl get pod probe -o jsonpath='{.metadata.uid}' 2>/dev/null || true)
  while true; do
    uid=$(kubectl get pod probe -o jsonpath='{.metadata.uid}' 2>/dev/null || true)
    if [ -n "$uid" ] && [ "$uid" != "$old_uid" ] && kubectl exec probe -- ls /etc/probe/vol >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
  pre_ts=$(date -u +%H:%M:%S)
  kubectl exec probe -- ls -la /etc/probe/vol > "$WORK/flip-before.txt" 2>/dev/null
  echo "$pre_ts" > "$WORK/flip-before.ts"

  # detect the v2 patch (configmap content change) — poll cheaply, bounded
  # so a broken measurement cannot hang the recording forever
  tries=0
  until [ "$(kubectl get configmap app-config -o jsonpath='{.data.greeting}' 2>/dev/null)" = "v2" ] || [ "$tries" -ge 480 ]; do
    sleep 0.5
    tries=$((tries + 1))
  done
  date -u +%s > "$WORK/patch.epoch"

  # detect the flip in the probe's own output
  timeout 150 kubectl logs -f probe --since=10s 2>/dev/null | grep -m1 -q 'vol=v2' || true
  date -u +%s > "$WORK/flip.epoch"
  post_ts=$(date -u +%H:%M:%S)
  kubectl exec probe -- ls -la /etc/probe/vol > "$WORK/flip-after.txt" 2>/dev/null
  echo "$post_ts" > "$WORK/flip-after.ts"

  # let the flipped state tick a few more seconds on camera, then stop recording
  sleep 8
  tmux detach-client -s cap 2>/dev/null || true
) &
WATCHER=$!

# hard watchdog — the recording never runs longer than ~4 minutes,
# even if the flip detection fails entirely
(
  sleep 245
  tmux detach-client -s cap 2>/dev/null || true
) &

# small offset so the watcher can initialize before the clock starts
sleep 1
date -u +%s > "$WORK/recstart.epoch"
asciinema rec --overwrite --quiet --cols "$COLS" --rows "$ROWS" \
  -c "tmux attach -t cap" "$CAST" || true
wait "$WATCHER" 2>/dev/null || true

# the measurement keeps going off-camera (v3, v4); wait for it to finish
echo "[capture] recording stopped; waiting for the measurement to complete"
tries=0
while [ ! -f /work/measure.done ] && [ "$tries" -lt 400 ]; do
  sleep 1
  tries=$((tries + 1))
done
cat /work/measure.done 2>/dev/null || echo "WARNING: measurement did not finish in time"

# assemble the symlink-flip evidence file
{
  echo "# symlink swap on a ConfigMap edit — ls -la /etc/probe/vol in the probe pod"
  echo "# captured in the same session as propagation.csv and the recording"
  echo
  echo "## before the edit (greeting=v1) — $(cat "$WORK/flip-before.ts" 2>/dev/null || echo '?') UTC"
  cat "$WORK/flip-before.txt" 2>/dev/null
  echo
  echo "## after the edit propagated (greeting=v2) — $(cat "$WORK/flip-after.ts" 2>/dev/null || echo '?') UTC"
  cat "$WORK/flip-after.txt" 2>/dev/null
  echo
  echo "## reading: the keys still point to ..data, but ..data now resolves to a"
  echo "## NEW timestamped directory. The old directory is gone — the swap is atomic:"
  echo "## readers either see the whole old set or the whole new set, never a mix."
} > /lab/evidence/layout-flip.txt

# trim + render
python3 /lab/scripts/trim-cast.py "$CAST" "$WORK" || echo "WARNING: trim failed, using untrimmed cast"
agg --font-size 15 --speed 2.0 --theme monokai "$CAST" "$GIF"
ls -la "$CAST" "$GIF"
echo "[capture] done"

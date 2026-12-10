#!/usr/bin/env bash
# Deterministic flaky worker — behavior depends only on the task name,
# so every run reproduces the same evidence.
#
#   ok-NN     sleep 1, exit 0          normal case (urgent-NN behaves the same)
#   slow-NN   sleep 2, exit 0          slow but inside the timeout
#   fail-NN   sleep 1, exit 1          clean failure, every time
#   heal-NN   fails on the first attempt, succeeds from the second on
#   flaky-NN  fails attempts 1-2, succeeds on attempt 3
#   rl-NN     rate-limited: fails attempts 1-2 outright; attempt 3+ succeeds
#             only if >= RL_WINDOW seconds since the previous attempt,
#             otherwise exits 42 (the stand-in for HTTP 429)
#   hang-NN   sleeps forever — killed by --timeout
#   bang-NN   exits 255 (breaks xargs batching)
#   sig-NN    kills itself with SIGKILL
#
# Every successful task writes results/<task>.done, so "did this job
# actually run?" is a filesystem question — key for the resume experiments.
# Every attempt appends "epoch task attempt" to ATTEMPTS_LOG when set.

set -uo pipefail

task="${1:?usage: flaky-worker.sh <task>}"
STATE_DIR="${STATE_DIR:-./state}"
RESULTS_DIR="${RESULTS_DIR:-./results}"
RL_WINDOW="${RL_WINDOW:-4}"
mkdir -p "$STATE_DIR" "$RESULTS_DIR"

now=$(date +%s)
if [[ -n "${ATTEMPTS_LOG:-}" ]]; then
    echo -e "$now\t$task" >> "$ATTEMPTS_LOG"
fi

count_file="$STATE_DIR/$task.count"
count=$(( $(cat "$count_file" 2>/dev/null || echo 0) + 1 ))
echo "$count" > "$count_file"

succeed() {
    echo "done" > "$RESULTS_DIR/$task.done"
    exit 0
}

case "$task" in
    ok-*|urgent-*)
        sleep 1; succeed ;;
    slow-*)
        sleep 2; succeed ;;
    fail-*)
        sleep 1; exit 1 ;;
    heal-*)
        sleep 1
        if (( count < 2 )); then exit 1; fi
        succeed ;;
    flaky-*)
        sleep 1
        if (( count < 3 )); then exit 1; fi
        succeed ;;
    rl-*)
        sleep 1
        last_file="$STATE_DIR/$task.last"
        last=$(cat "$last_file" 2>/dev/null || echo 0)
        echo "$now" > "$last_file"
        if (( count < 3 )); then
            exit 1                      # transient outage, first two contacts
        fi
        if (( now - last < RL_WINDOW )); then
            exit 42                     # rate limited: retried too fast
        fi
        succeed ;;
    hang-*)
        exec sleep 600 ;;
    bang-*)
        sleep 1; exit 255 ;;
    sig-*)
        kill -9 $$ ;;
    *)
        echo "unknown task type: $task" >&2
        exit 2 ;;
esac

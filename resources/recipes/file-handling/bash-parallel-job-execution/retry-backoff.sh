#!/usr/bin/env bash
# Retry wrapper with exponential backoff, fanned out by GNU parallel.
# Usage: ./retry-backoff.sh [max_jobs] [input_file] [work_dir] [max_retries] [timeout_seconds]
#
# GNU parallel's own --retries requeues a failed job as soon as a slot is
# free — measured in exp4, that is typically 1-3 s. Against a rate-limited
# endpoint every requeue lands inside the cooldown window and burns the
# attempt. This wrapper spaces attempts 2/4/8 s instead, which is what lets
# the endpoint recover.
set -uo pipefail

MAX_JOBS="${1:-4}"
INPUT_FILE="$(realpath "${2:-jobs.txt}")"
WORK_DIR="$(realpath -m "${3:-./backoff-run}")"
MAX_RETRIES="${4:-3}"
TIMEOUT="${5:-60}"
WORKER="${WORKER:-$(realpath "$(dirname "$0")/flaky-worker.sh")}"

mkdir -p "$WORK_DIR/state" "$WORK_DIR/results"

export STATE_DIR="$WORK_DIR/state"
export RESULTS_DIR="$WORK_DIR/results"
export ATTEMPTS_LOG="$WORK_DIR/attempts.log"
: > "$ATTEMPTS_LOG"

run_with_retry() {
    local task="$1"
    local attempt=1

    while (( attempt <= MAX_RETRIES )); do
        if timeout "$TIMEOUT" "$WORKER" "$task"; then
            echo "SUCCESS: $task (attempt $attempt)"
            return 0
        fi
        echo "RETRY: $task (attempt $attempt failed)" >&2
        ((attempt++))
        (( attempt <= MAX_RETRIES )) && sleep "$((2 ** (attempt - 1)))"
    done

    echo "FAILED: $task after $MAX_RETRIES attempts"
    return 1
}
export -f run_with_retry
export MAX_RETRIES TIMEOUT WORKER

start=$(date +%s)
parallel --jobs "$MAX_JOBS" --joblog "$WORK_DIR/joblog.txt" \
    run_with_retry {} < "$INPUT_FILE"
parallel_rc=$?
end=$(date +%s)

echo "parallel exit status: $parallel_rc"
echo "wall time: $((end - start))s"

succeeded=$(find "$RESULTS_DIR" -name '*.done' | wc -l)
total=$(wc -l < "$INPUT_FILE")
echo "tasks succeeded: $succeeded/$total"

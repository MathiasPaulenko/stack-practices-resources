#!/usr/bin/env bash
# Production-shaped batch runner: GNU parallel + joblog + failure report.
# Usage: ./run-batch.sh [max_jobs] [input_file] [work_dir] [timeout_seconds]
#
# Every job's Seq, start time, runtime, exit value and signal land in the
# joblog. The awk passes turn that file into the two answers you need after
# a batch: how did it go, and what exactly do I rerun.
set -uo pipefail

MAX_JOBS="${1:-4}"
INPUT_FILE="$(realpath "${2:-jobs.txt}")"
WORK_DIR="$(realpath -m "${3:-./batch-run}")"
TIMEOUT="${4:-300}"
WORKER="${WORKER:-$(realpath "$(dirname "$0")/flaky-worker.sh")}"

mkdir -p "$WORK_DIR/state" "$WORK_DIR/results"

export STATE_DIR="$WORK_DIR/state"
export RESULTS_DIR="$WORK_DIR/results"
cd "$WORK_DIR"

parallel --jobs "$MAX_JOBS" \
    --joblog joblog.txt \
    --timeout "$TIMEOUT" \
    "$WORKER" {} \
    < "$INPUT_FILE"
parallel_rc=$?

echo "parallel exit status: $parallel_rc (= number of failed jobs, capped at 100)"

# How did the batch go: rows grouped by exit value
awk 'NR>1 {codes[$7]++} END {for (c in codes) printf "exit %s: %d jobs\n", c, codes[c]}' \
    joblog.txt

# Killed by the timeout or a signal: signal column != 0
awk 'NR>1 && $8!=0 {printf "signal %s: %s\n", $8, $NF}' joblog.txt

# What do I rerun: failed rows, one task per line
awk 'NR>1 && ($7!=0 || $8!=0) {print $NF}' joblog.txt > failed.txt
if [[ -s failed.txt ]]; then
    echo "failed tasks written to failed.txt ($(wc -l < failed.txt) rows)"
fi

exit $parallel_rc

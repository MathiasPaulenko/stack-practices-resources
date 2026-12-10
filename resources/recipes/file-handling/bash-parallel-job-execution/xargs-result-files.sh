#!/usr/bin/env bash
# Job control when GNU parallel is not installed: one result file per job.
# Usage: ./xargs-result-files.sh [max_jobs] [input_file] [work_dir]
#
# xargs -P collapses every child failure into exit code 123 — you learn
# THAT something failed, never WHAT. The fix is out of band: each job
# writes its own result file and the aggregation happens afterwards,
# when nothing is racing anymore.
set -uo pipefail

MAX_JOBS="${1:-4}"
INPUT_FILE="$(realpath "${2:-jobs.txt}")"
WORK_DIR="$(realpath -m "${3:-./xargs-run}")"
WORKER="${WORKER:-$(realpath "$(dirname "$0")/flaky-worker.sh")}"

mkdir -p "$WORK_DIR/state" "$WORK_DIR/results" "$WORK_DIR/status"

export STATE_DIR="$WORK_DIR/state"
export RESULTS_DIR="$WORK_DIR/results"

xargs -P "$MAX_JOBS" -I {} bash -c '
    task="$2"
    "$0" "$task"
    rc=$?
    # key on the percent-encoded task: path-like inputs (a/report.csv vs
    # b/report.csv) must never share one result file
    key=${task//%/%25}; key=${key//\//%2F}
    echo "$rc" > "$1/status/$key.result"
' "$WORKER" "$WORK_DIR" {} < "$INPUT_FILE"
xargs_rc=$?

total=$(wc -l < "$INPUT_FILE")
success=0
failed_list=""
for f in "$WORK_DIR/status"/*.result; do
    [ -e "$f" ] || continue
    if [ "$(cat "$f")" = "0" ]; then
        success=$((success + 1))
    else
        name=$(basename "$f" .result)
        name=${name//%2F/\/}; name=${name//%25/%}  # decode percent-encoding
        failed_list="$failed_list $name"
    fi
done
echo "xargs exit status: $xargs_rc (123 = at least one child failed — no idea which)"
echo "total: $total, success: $success, failed: $((total - success))"
echo "failed tasks:$failed_list"

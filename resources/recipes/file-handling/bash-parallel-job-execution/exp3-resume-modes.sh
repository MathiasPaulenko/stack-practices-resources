#!/usr/bin/env bash
# Experiment 3 — the three resume modes, and the reorder trap.
#
# A 10-job batch is interrupted by --halt soon,fail=1: the heal-* jobs fail
# their first attempt at seq 5-6, parallel stops queueing, seqs 7-10 never
# start. That frozen state is copied into four directories and each copy
# gets a different treatment:
#
#   resume/          --resume          (skips everything recorded, even failures)
#   resume-failed/   --resume-failed   (retries failures + runs the unrun)
#   retry-failed/    --retry-failed    (only re-runs the recorded failures)
#   corrupted/       input edited (urgent-99 inserted at the top), then --resume-failed
#
# heal-* succeeds on its second attempt, so the modes produce visibly
# different end states in results/*.done — deterministic evidence.
set -uo pipefail
cd "$(dirname "$0")"

EXP=evidence/exp3-resume-modes
rm -rf "$EXP"
mkdir -p "$EXP"

cat > "$EXP/jobs.txt" <<'EOF'
ok-r01
ok-r02
ok-r03
ok-r04
heal-r01
heal-r02
ok-r05
ok-r06
ok-r07
ok-r08
EOF

# --- the interrupted first run ---------------------------------------------
mkdir -p "$EXP/interrupted/state" "$EXP/interrupted/results"
(
    export STATE_DIR="$(realpath "$EXP/interrupted/state")"
    export RESULTS_DIR="$(realpath "$EXP/interrupted/results")"
    cd "$EXP/interrupted"
    parallel -j2 --joblog joblog.txt --halt soon,fail=1 \
        ../../../flaky-worker.sh {} < ../jobs.txt > stdout.txt 2> stderr.txt
    echo $? > rc.txt
)
echo "interrupted run rc: $(cat "$EXP/interrupted/rc.txt")"
echo "rows in joblog: $(( $(wc -l < "$EXP/interrupted/joblog.txt") - 1 ))"

clone_state() {
    # copy the frozen interrupted state into a fresh experiment dir
    local dst="$1"
    mkdir -p "$dst"
    cp -r "$EXP/interrupted/state" "$dst/state"
    cp -r "$EXP/interrupted/results" "$dst/results"
    cp "$EXP/interrupted/joblog.txt" "$dst/joblog.txt"
    cp "$EXP/jobs.txt" "$dst/jobs.txt"
}

run_mode() {
    local dst="$1" mode="$2"
    (
        export STATE_DIR="$(realpath "$dst/state")"
        export RESULTS_DIR="$(realpath "$dst/results")"
        cd "$dst"
        parallel -j2 --joblog joblog.txt "$mode" \
            ../../../flaky-worker.sh {} < jobs.txt > stdout.txt 2> stderr.txt
        echo $? > rc.txt
    )
}

# --- mode 1: --resume -------------------------------------------------------
clone_state "$EXP/resume"
run_mode "$EXP/resume" --resume

# --- mode 2: --resume-failed ------------------------------------------------
clone_state "$EXP/resume-failed"
run_mode "$EXP/resume-failed" --resume-failed

# --- mode 3: --retry-failed -------------------------------------------------
clone_state "$EXP/retry-failed"
run_mode "$EXP/retry-failed" --retry-failed

# --- the reorder trap -------------------------------------------------------
clone_state "$EXP/corrupted"
# realistic edit: an urgent job jumps the queue at the top of the input
{ echo "urgent-99"; cat "$EXP/jobs.txt"; } > "$EXP/corrupted/jobs.txt"
run_mode "$EXP/corrupted" --resume-failed

# --- summary ----------------------------------------------------------------
{
    for d in interrupted resume resume-failed retry-failed corrupted; do
        dir="$EXP/$d"
        done_list=$(ls "$dir/results" 2>/dev/null | sed 's/\.done$//' | sort | tr '\n' ' ')
        rows=$(( $(wc -l < "$dir/joblog.txt") - 1 ))
        echo "[$d] rc=$(cat "$dir/rc.txt" 2>/dev/null || echo '?') joblog_rows=$rows done: $done_list"
    done
    echo
    echo "urgent-99 in corrupted joblog: $(grep -c 'urgent-99' "$EXP/corrupted/joblog.txt" || true) rows"
    echo "urgent-99 done file exists: $(test -f "$EXP/corrupted/results/urgent-99.done" && echo yes || echo NO)"
} | tee "$EXP/summary.txt"

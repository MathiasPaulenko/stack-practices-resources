#!/usr/bin/env bash
# Experiment 4 -- fixed requeue vs exponential backoff, measured.
#
# Six rl-* jobs simulate a rate-limited endpoint: the first two contacts
# always fail (transient outage); from the third, the endpoint only accepts
# the call if at least RL_WINDOW seconds have passed since the previous
# attempt -- otherwise it exits 42, the stand-in for HTTP 429.
#
#   fixed/   parallel --retries 3    requeues as soon as a slot frees
#   backoff/ retry-backoff.sh        spaces attempts 2/4/8 s
#
# flaky-worker appends every attempt to attempts.log with an epoch
# timestamp, so the exact gap between retries is measured, not assumed.
set -uo pipefail
cd "$(dirname "$0")"

EXP=evidence/exp4-backoff-vs-retries
rm -rf "$EXP"
mkdir -p "$EXP"

printf 'rl-01\nrl-02\nrl-03\nrl-04\nrl-05\nrl-06\n' > "$EXP/jobs.txt"

# --- arm A: parallel --retries ----------------------------------------------
mkdir -p "$EXP/fixed/state" "$EXP/fixed/results"
(
    export STATE_DIR="$(realpath "$EXP/fixed/state")"
    export RESULTS_DIR="$(realpath "$EXP/fixed/results")"
    export ATTEMPTS_LOG="$(realpath "$EXP/fixed")/attempts.log"
    : > "$ATTEMPTS_LOG"
    cd "$EXP/fixed"
    start=$(date +%s)
    parallel -j4 --retries 3 --joblog joblog.txt \
        ../../../flaky-worker.sh {} < ../jobs.txt > stdout.txt 2> stderr.txt
    echo $? > rc.txt
    end=$(date +%s)
    echo $((end - start)) > walltime.txt
)

# --- arm B: backoff wrapper ---------------------------------------------------
start=$(date +%s)
RL_WINDOW="${RL_WINDOW:-4}" ./retry-backoff.sh 4 "$EXP/jobs.txt" "$EXP/backoff" 4 30 \
    > "$EXP/backoff-output.txt" 2>&1
end=$(date +%s)
echo $((end - start)) > "$EXP/backoff/walltime.txt"

# --- summary ------------------------------------------------------------------
{
    fixed_done=$(find "$EXP/fixed/results" -name '*.done' 2>/dev/null | wc -l)
    backoff_done=$(find "$EXP/backoff/results" -name '*.done' 2>/dev/null | wc -l)
    fixed_rc=$(cat "$EXP/fixed/rc.txt")
    backoff_rc=$(grep 'parallel exit status' "$EXP/backoff-output.txt" | awk '{print $4}')
    echo "fixed   arm: succeeded $fixed_done/6, parallel rc=$fixed_rc, wall $(cat "$EXP/fixed/walltime.txt")s"
    echo "backoff arm: succeeded $backoff_done/6, parallel rc=$backoff_rc, wall $(cat "$EXP/backoff/walltime.txt")s"
    echo
    echo "per-task attempt gaps, fixed arm (seconds between consecutive attempts):"
    awk '{ts[$2]=ts[$2]" "$1} END {for (t in ts) { split(ts[t],a," "); out=""; for(i=2;i<=length(a);i++) if(i>1) out=out" "(a[i]-a[i-1]); print t":"out }}' \
        "$EXP/fixed/attempts.log" | sort
    echo
    echo "per-task attempt gaps, backoff arm:"
    awk '{ts[$2]=ts[$2]" "$1} END {for (t in ts) { split(ts[t],a," "); out=""; for(i=2;i<=length(a);i++) if(i>1) out=out" "(a[i]-a[i-1]); print t":"out }}' \
        "$EXP/backoff/attempts.log" | sort
} | tee "$EXP/summary.txt"

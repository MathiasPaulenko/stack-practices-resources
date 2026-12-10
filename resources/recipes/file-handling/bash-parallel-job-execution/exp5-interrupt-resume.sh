#!/usr/bin/env bash
# Experiment 5 — Ctrl+C halfway through a batch, then recovery.
#
# 16 slow jobs at -j4: full batch would take ~8x2s. SIGINT goes to the
# parallel process after ~5s, mid-flight for the third wave of jobs.
# Then --resume-failed finishes the batch and the counts tell the story:
# how many rows the interrupted run recorded, how many jobs the resume
# skipped, and that all 16 .done files exist at the end.
set -uo pipefail
cd "$(dirname "$0")"

EXP=evidence/exp5-interrupt-resume
rm -rf "$EXP"
mkdir -p "$EXP"

for i in $(seq -w 1 16); do echo "slow-$i"; done > "$EXP/jobs.txt"

mkdir -p "$EXP/run/state" "$EXP/run/results"
export STATE_DIR="$(realpath "$EXP/run/state")"
export RESULTS_DIR="$(realpath "$EXP/run/results")"
cd "$EXP/run"

# --- interrupted run ----------------------------------------------------------
parallel -j4 --joblog joblog.txt ../../../flaky-worker.sh {} < ../jobs.txt \
    > stdout-run1.txt 2> stderr-run1.txt &
pid=$!
sleep 5
kill -INT "$pid"
wait "$pid"
echo $? > rc-run1.txt

rows_run1=$(( $(wc -l < joblog.txt) - 1 ))
done_run1=$(ls results 2>/dev/null | wc -l)

# --- recovery ------------------------------------------------------------------
parallel -j4 --joblog joblog.txt --resume-failed \
    ../../../flaky-worker.sh {} < ../jobs.txt > stdout-run2.txt 2> stderr-run2.txt
echo $? > rc-run2.txt

rows_final=$(( $(wc -l < joblog.txt) - 1 ))
done_final=$(ls results 2>/dev/null | wc -l)

cd - > /dev/null
{
    echo "interrupted: rows_in_joblog=$rows_run1 done_files=$done_run1 rc=$(cat "$EXP/run/rc-run1.txt")"
    echo "recovered:   rows_in_joblog=$rows_final done_files=$done_final rc=$(cat "$EXP/run/rc-run2.txt")"
    echo
    echo "stderr of the interrupted run:"
    cat "$EXP/run/stderr-run1.txt"
    echo
    echo "jobs that ran in the recovery pass (rows appended after the interrupt):"
    awk -v cutoff="$rows_run1" 'NR>1+cutoff {print $NF}' "$EXP/run/joblog.txt" | sort
} | tee "$EXP/summary.txt"

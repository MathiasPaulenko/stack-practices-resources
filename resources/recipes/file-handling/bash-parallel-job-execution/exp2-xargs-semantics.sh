#!/usr/bin/env bash
# Experiment 2 — measured xargs exit-status semantics.
# Each case runs a small batch through xargs -P and records $? plus how many
# jobs actually completed. The table this produces is the one the findutils
# manual only describes in prose.
set -uo pipefail
cd "$(dirname "$0")"

EXP=evidence/exp2-xargs-semantics
rm -rf "$EXP"
mkdir -p "$EXP"

run_case() {
    local name="$1"; shift
    local tasks=("$@")
    local dir="$EXP/$name"
    mkdir -p "$dir/state" "$dir/results"
    printf '%s\n' "${tasks[@]}" > "$dir/jobs.txt"

    (
        export STATE_DIR="$(realpath "$dir/state")" RESULTS_DIR="$(realpath "$dir/results")"
        cd "$dir"
        xargs -P 3 -n 1 ../../../flaky-worker.sh < jobs.txt > stdout.txt 2> stderr.txt
        echo $? > xargs-exit.txt
    )
    local rc
    rc=$(cat "$dir/xargs-exit.txt")
    local done_count
    done_count=$(find "$dir/results" -name '*.done' 2>/dev/null | wc -l)
    echo -e "$name\texit=$rc\tdone=$done_count/${#tasks[@]}"
}

{
    run_case all-ok        ok-01 ok-02 ok-03
    run_case one-exit-1    ok-01 fail-01 ok-02 ok-03 ok-04 ok-05
    run_case one-exit-255  ok-01 bang-01 ok-02 ok-03 ok-04 ok-05
    run_case one-sigkill   ok-01 sig-01 ok-02 ok-03 ok-04 ok-05
    run_case mixed-fails   ok-01 fail-01 fail-02 ok-02
} | tee "$EXP/summary.tsv"

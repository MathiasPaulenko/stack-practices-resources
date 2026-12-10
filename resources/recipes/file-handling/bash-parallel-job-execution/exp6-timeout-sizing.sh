#!/usr/bin/env bash
# Experiment 6 — measured runtime distribution for timeout sizing.
# 60 jobs with a realistic skewed shape: a fast bulk, a mid band, and a slow
# tail — deterministic, no randomness. The runtime percentiles come out of
# the joblog, which is exactly the data you would use to size --timeout on
# a real batch.
set -uo pipefail
cd "$(dirname "$0")"

EXP=evidence/exp6-timeout-sizing
rm -rf "$EXP"
mkdir -p "$EXP/run"

# deterministic durations, seconds:
#   jobs  1-34 : fast bulk  0.80-1.40  (jitter by modular arithmetic)
#   jobs 35-50 : mid band   1.80-2.60
#   jobs 51-57 : slow       3.00-4.00
#   jobs 58-60 : tail       5.00-6.50
for i in $(seq 1 60); do
    if [ "$i" -le 34 ]; then
        dur=$(awk -v x=$(( (i * 7) % 6 )) 'BEGIN{printf "%.2f", 0.8 + x * 0.1}')
    elif [ "$i" -le 50 ]; then
        dur=$(awk -v x=$(( (i * 5) % 9 )) 'BEGIN{printf "%.2f", 1.8 + x * 0.1}')
    elif [ "$i" -le 57 ]; then
        dur=$(awk -v x=$(( (i * 3) % 11 )) 'BEGIN{printf "%.2f", 3.0 + x * 0.1}')
    else
        dur=$(awk -v x=$(( i - 58 )) 'BEGIN{printf "%.2f", 5.0 + x * 0.75}')
    fi
    echo "$dur"
done > "$EXP/jobs.txt"

JOBS_REAL=$(realpath "$EXP/jobs.txt")
(
    cd "$EXP/run"
    parallel --jobs 4 --joblog joblog.txt sleep :::: "$JOBS_REAL"
    echo "parallel rc=$?" > rc.txt
)

awk 'NR>1 {print $4}' "$EXP/run/joblog.txt" | sort -n > "$EXP/runtimes.txt"
awk '
{ v[NR] = $1 }
END {
    n = NR
    p50 = v[int((n * 50 + 99) / 100)]
    p95 = v[int((n * 95 + 99) / 100)]
    p99 = v[int((n * 99 + 99) / 100)]
    printf "n=%d min=%.3f p50=%.3f p95=%.3f p99=%.3f max=%.3f\n", n, v[1], p50, p95, p99, v[n]
}' "$EXP/runtimes.txt" | tee "$EXP/summary.txt"

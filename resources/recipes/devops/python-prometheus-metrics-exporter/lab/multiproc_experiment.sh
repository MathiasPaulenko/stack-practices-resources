#!/usr/bin/env bash
# Reproduce the multi-worker split-brain behind gunicorn, then the fix.
#
# Phase 1 — plain registry, 3 gunicorn workers: 12 requests get spread across
# workers, and repeated scrapes of /metrics return whichever worker answered —
# the reported total jumps around and never reaches 12.
#
# Phase 2 — PROMETHEUS_MULTIPROC_DIR + MultiProcessCollector: the same 12
# requests, and every scrape returns the true aggregate.
#
# Writes lab/out/multiproc-plain.txt and lab/out/multiproc-aggregated.txt.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"
OUT="$HERE/out"
IMAGE=stackp-prom-multiproc
PORT=8020

mkdir -p "$OUT"
docker build -q -t "$IMAGE" -f "$HERE/Dockerfile" "$ROOT" >/dev/null

run_container() {
  docker rm -f lab-multi >/dev/null 2>&1 || true
  docker run -d --name lab-multi -p "$PORT":8000 "$@" >/dev/null
  for _ in $(seq 20); do
    curl -sf "http://localhost:$PORT/metrics" >/dev/null 2>&1 && return 0
    sleep 0.5
  done
  echo "container never came up" >&2
  return 1
}

hit_work() {  # $1 = hits, prints pids seen
  for _ in $(seq "$1"); do
    curl -s "http://localhost:$PORT/work" | grep -o '"worker_pid":[0-9]*' | cut -d: -f2
  done | sort | uniq -c
}

scrape_totals() {  # $1 = scrapes, prints each scrape's app_requests_total
  for _ in $(seq "$1"); do
    curl -s "http://localhost:$PORT/metrics" \
      | grep '^app_requests_total ' | awk '{print $2}'
    sleep 0.2
  done
}

echo "=== Phase 1: plain registry, 3 workers ===" | tee "$OUT/multiproc-plain.txt"
run_container "$IMAGE"
echo "hits  worker_pid" | tee -a "$OUT/multiproc-plain.txt"
hit_work 12 | tee -a "$OUT/multiproc-plain.txt"
echo "" | tee -a "$OUT/multiproc-plain.txt"
echo "app_requests_total reported by 6 consecutive scrapes:" | tee -a "$OUT/multiproc-plain.txt"
scrape_totals 6 | tee -a "$OUT/multiproc-plain.txt"

echo "=== Phase 2: multiprocess collector, 3 workers ===" | tee "$OUT/multiproc-aggregated.txt"
# MSYS_NO_PATHCONV is scoped to this call only: Git Bash on Windows rewrites
# /tmp/prom into a Windows path before it reaches the container, but exporting
# it globally would also break the /d/... build context path above.
MSYS_NO_PATHCONV=1 run_container -e PROMETHEUS_MULTIPROC_DIR=/tmp/prom \
  --entrypoint sh "$IMAGE" -c \
  'rm -rf /tmp/prom && mkdir -p /tmp/prom && exec gunicorn -b 0.0.0.0:8000 -c gunicorn.conf.py multiproc_metrics:app'
echo "hits  worker_pid" | tee -a "$OUT/multiproc-aggregated.txt"
hit_work 12 | tee -a "$OUT/multiproc-aggregated.txt"
echo "" | tee -a "$OUT/multiproc-aggregated.txt"
echo "app_requests_total reported by 6 consecutive scrapes:" | tee -a "$OUT/multiproc-aggregated.txt"
scrape_totals 6 | tee -a "$OUT/multiproc-aggregated.txt"

docker rm -f lab-multi >/dev/null 2>&1 || true
echo "done -> $OUT"

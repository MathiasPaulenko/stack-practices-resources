#!/bin/sh
# Runs the full measurement matrix and writes results to /results.
# Every scenario measures what the client actually observes, never what the
# server intended to send.
set -e
echo "== sse-go failure matrix — $(date -u +%F) =="

# --- streaming matrix: is the stream incremental? ---
sse-measure -label direct-correct        -url http://server:8080/events-no-xaccel       -duration 12s -out /results/matrix-direct.json
sse-measure -label nginx-buffered-no-hdr -url http://nginx-buffered/events-no-xaccel    -duration 12s -out /results/matrix-nginx-buffered.json
sse-measure -label nginx-buffered-xaccel -url http://nginx-buffered/events              -duration 12s -out /results/matrix-nginx-xaccel.json
sse-measure -label nginx-unbuffered      -url http://nginx-unbuffered/events-no-xaccel  -duration 12s -out /results/matrix-nginx-unbuffered.json
sse-measure -label nginx-gzip-on         -url http://nginx-gzip/events-no-xaccel         -duration 12s -encoding gzip -out /results/matrix-nginx-gzip.json
sse-measure -label nginx-legacy-h1.0     -url http://nginx-legacy/events-no-xaccel       -duration 12s -out /results/matrix-nginx-legacy.json
sse-measure -label gzip-naive            -url http://server:8080/gzip-naive/events      -duration 8s  -encoding gzip -out /results/matrix-gzip-naive.json
sse-measure -label gzip-aware            -url http://server:8080/gzip-aware/events      -duration 8s  -encoding gzip -out /results/matrix-gzip-aware.json
sse-measure -label nginx-legacy-h1.0-unbuffered -url http://nginx-legacy-unbuffered/events-no-xaccel -duration 12s -out /results/matrix-nginx-legacy-unbuffered.json
sse-measure -label write-timeout-5s      -url http://server-timeout:8080/events-no-xaccel -duration 10s -out /results/matrix-write-timeout.json
sse-measure -label write-timeout-naive   -url http://server-timeout:8080/events-naive     -duration 10s -out /results/matrix-write-timeout-naive.json

# --- connect/disconnect churn: does cleanup actually happen? ---
sse-churn -label churn-correct -url http://server:8080/events       -stats-url http://server:8080/debug/stats -cycles 30 -out /results/churn-correct.json
sse-churn -label churn-naive   -url http://server:8080/events-naive -stats-url http://server:8080/debug/stats -cycles 30 -out /results/churn-naive.json

# --- slow consumer: TCP backpressure meets the eviction policy ---
sse-slowclient -url http://server-flood:8080/events -stats-url http://server-flood:8080/debug/stats -duration 40s -out /results/slow-consumer.json

echo "== matrix complete =="

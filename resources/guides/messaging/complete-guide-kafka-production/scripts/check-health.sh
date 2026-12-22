#!/bin/bash
set -euo pipefail
export MSYS_NO_PATHCONV=1

BOOTSTRAP=kafka1:9092,kafka2:9092,kafka3:9092
BIN=/opt/kafka/bin

echo "== broker endpoints =="
docker exec kafka-prod-lab-1 "$BIN/kafka-cluster.sh" \
 api-versions --bootstrap-server "$BOOTSTRAP" | sed -n '1,8p'

echo "== controller quorum =="
docker exec kafka-prod-lab-1 "$BIN/kafka-metadata-quorum.sh" \
  --bootstrap-server "$BOOTSTRAP" describe --status || true

echo "== under-replicated partitions =="
docker exec kafka-prod-lab-1 "$BIN/kafka-topics.sh" \
  --describe --bootstrap-server "$BOOTSTRAP" --under-replicated-partitions || true

echo "== topic ISR and leaders =="
docker exec kafka-prod-lab-1 "$BIN/kafka-topics.sh" \
  --describe --bootstrap-server "$BOOTSTRAP" || true

echo "== log directories =="
docker exec kafka-prod-lab-1 "$BIN/kafka-log-dirs.sh" \
  --bootstrap-server "$BOOTSTRAP" --describe || true

echo "== consumer groups =="
docker exec kafka-prod-lab-1 "$BIN/kafka-consumer-groups.sh" \
  --describe --bootstrap-server "$BOOTSTRAP" --all-groups 2>&1 || true

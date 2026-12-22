#!/bin/bash
set -euo pipefail
export MSYS_NO_PATHCONV=1

docker exec kafka-prod-lab-1 /opt/kafka/bin/kafka-topics.sh --create \
  --if-not-exists \
  --bootstrap-server kafka1:9092,kafka2:9092,kafka3:9092 \
  --topic orders \
  --partitions 12 \
  --replication-factor 3 \
  --config min.insync.replicas=2 \
  --config retention.ms=604800000 \
  --config compression.type=lz4

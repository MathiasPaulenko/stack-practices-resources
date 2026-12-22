#!/usr/bin/env bash
# Health snapshot for a Redis primary or replica.
set -euo pipefail

TARGET="${1:-redis://127.0.0.1:6379}"

echo '== memory =='
redis-cli -u "$TARGET" INFO memory | grep -E 'used_memory_human|maxmemory_human|mem_fragmentation_ratio|mem_not_counted_for_evict' || true

echo '== pressure and errors =='
redis-cli -u "$TARGET" INFO stats | grep -E 'evicted_keys|rejected_connections|sync_full|sync_partial_err|unexpected_error_replies' || true

echo '== replication =='
redis-cli -u "$TARGET" INFO replication | grep -E 'role:|master_link_status|master_last_io_seconds_ago|connected_slaves|slave[0-9]+:' || true

echo '== slow commands =='
redis-cli -u "$TARGET" SLOWLOG GET 5 || true

echo '== diagnostics =='
redis-cli -u "$TARGET" LATENCY DOCTOR || true
redis-cli -u "$TARGET" MEMORY DOCTOR || true

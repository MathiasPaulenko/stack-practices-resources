#!/usr/bin/env bash
# Verified pattern: snapshot on a replica, copy the artifact locally, then archive it.
set -euo pipefail

REPLICA_HOST="${REPLICA_HOST:-replica-host}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
REDIS_DATA_DIR="${REDIS_DATA_DIR:-/var/lib/redis}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ARCHIVE_BUCKET="${ARCHIVE_BUCKET:-}"

mkdir -p "$BACKUP_DIR"

ssh "$REPLICA_HOST" redis-cli BGSAVE
ssh "$REPLICA_HOST" 'while redis-cli INFO persistence | grep -q "rdb_bgsave_in_progress:1"; do sleep 1; done'
scp "$REPLICA_HOST:$REDIS_DATA_DIR/dump.rdb" "$BACKUP_DIR/dump-$STAMP.rdb"
sha256sum "$BACKUP_DIR/dump-$STAMP.rdb" > "$BACKUP_DIR/dump-$STAMP.rdb.sha256"

if [ -n "$ARCHIVE_BUCKET" ]; then
  aws s3 cp "$BACKUP_DIR/dump-$STAMP.rdb" "s3://$ARCHIVE_BUCKET/redis/dump-$STAMP.rdb"
  aws s3 cp "$BACKUP_DIR/dump-$STAMP.rdb.sha256" "s3://$ARCHIVE_BUCKET/redis/dump-$STAMP.rdb.sha256"
fi

echo "backup written to $BACKUP_DIR/dump-$STAMP.rdb"

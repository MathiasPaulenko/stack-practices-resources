#!/usr/bin/env bash
# bench-validation.sh — measure what migration validation actually costs:
# row counts, an ordered per-row hash checksum, and semantic probes, at three scales.
#
# Companion to https://stackpractices.com/docs/data-migration-runbook-template/
#
# Requires: Docker. Everything runs inside a throwaway postgres:16 container;
# nothing is installed on the host and the container is removed at the end.
#
# Usage:
#   bash bench-validation.sh
#   SCALES="small:1000000" bash bench-validation.sh   # pilot run
#
# Output: validation-bench-results.csv in the current directory, plus the raw log.
#
# Methodology notes:
#   - The table mixes text, nullable text, numeric, status and timestamptz columns
#     so the probes and checksum do realistic work instead of scanning one integer.
#   - Autovacuum is disabled: freshly restored migration targets have no visibility
#     map yet, and COUNT(*) cannot take the index-only-scan shortcut people expect.
#   - Every measurement runs three times and all values are kept; the median is
#     the published figure. Use them as orders of magnitude, not as benchmarks
#     of your own hardware.

set -euo pipefail

CONTAINER=pg-validation-bench
WORKDIR="$(pwd)/validation-bench-out"

# Git Bash on Windows mangles container paths in docker arguments. Neutralize
# it and use a Windows-form host path for the volume mount.
VOL_SRC="$WORKDIR"
if [ -n "${MSYSTEM:-}" ]; then
  export MSYS_NO_PATHCONV=1
  VOL_SRC="$(mkdir -p "$WORKDIR" && cd "$WORKDIR" && pwd -W)"
fi
mkdir -p "$WORKDIR"

cat > "$WORKDIR/inner.sh" <<'INNER'
#!/usr/bin/env bash
set -euo pipefail
export PGOPTIONS="-c client_min_messages=warning"
OUT=/bench/validation-results.csv
echo "scale,rows,size_bytes,generation_s,count_ms_1,count_ms_2,count_ms_3,checksum_ms_1,checksum_ms_2,checksum_ms_3,probes_ms_1,probes_ms_2,probes_ms_3" > "$OUT"

cat > /bench/count.sql <<'SQL'
SELECT count(*) FROM validation_rows;
SQL

cat > /bench/checksum.sql <<'SQL'
SELECT md5(coalesce(string_agg(md5(
  id::text || '|' || email || '|' || full_name || '|' ||
  coalesce(notes, '<NULL>') || '|' || amount::text || '|' ||
  status || '|' || created_at::text || '|' || updated_at::text
), '' ORDER BY id), 'empty'))
FROM validation_rows;
SQL

cat > /bench/probes.sql <<'SQL'
SELECT
  count(*) FILTER (WHERE email IS NULL OR full_name IS NULL OR created_at IS NULL) AS required_nulls,
  max(length(full_name)) AS max_full_name_len,
  max(length(email)) AS max_email_len,
  min(created_at) AS min_created_at,
  max(created_at) AS max_created_at,
  min(amount) AS min_amount,
  max(amount) AS max_amount
FROM validation_rows;
SQL

ms_now() { date +%s%3N; }
elapsed() { awk "BEGIN{printf \"%.2f\", ($2-$1)/1000}"; }

measure_file() {
  local file="$1"
  local sql ms
  sql=$(cat "$file")
  psql -U postgres -d benchdb -qAt -v ON_ERROR_STOP=1 \
    -c "EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF) $sql" > /bench/explain.out
  ms=$(sed -n 's/.*Execution Time: \([0-9.][0-9.]*\) ms.*/\1/p' /bench/explain.out | tail -1)
  if [ -z "$ms" ]; then
    echo "failed to parse execution time for $file" >&2
    cat /bench/explain.out >&2
    exit 1
  fi
  printf '%s' "$ms"
}

measure_thrice() {
  local file="$1"
  local first second third
  first=$(measure_file "$file")
  second=$(measure_file "$file")
  third=$(measure_file "$file")
  printf '%s,%s,%s' "$first" "$second" "$third"
}

gen_data() {
  local n="$1"
  psql -U postgres -d benchdb -q -v ON_ERROR_STOP=1 <<SQL
CREATE TABLE validation_rows (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email text NOT NULL,
  full_name text NOT NULL,
  notes text,
  amount numeric(12,2) NOT NULL,
  status text NOT NULL,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);

INSERT INTO validation_rows (email, full_name, notes, amount, status, created_at, updated_at)
SELECT
  'user' || g || '@example.com',
  'Customer ' || g || ' ' || md5(g::text),
  CASE WHEN g % 3 = 0 THEN 'migration note ' || md5(g::text) ELSE NULL END,
  ((g % 5000) + (g % 100) / 100.0)::numeric(12,2),
  (ARRAY['pending','shipped','delivered','cancelled','refunded'])[1 + g % 5],
  '2024-01-01 00:00:00+00'::timestamptz + (g || ' seconds')::interval,
  '2025-01-01 00:00:00+00'::timestamptz + (g || ' seconds')::interval
FROM generate_series(1, $n) g;
SQL
}

run_scale() {
  local label="$1" n="$2"
  echo "=== scale $label: generating (rows=$n) ==="
  dropdb -U postgres --if-exists benchdb 2>/dev/null || true
  createdb -U postgres benchdb

  local t0 t1 generation_s size_bytes count_times checksum_times probe_times
  t0=$(ms_now)
  gen_data "$n"
  t1=$(ms_now)
  generation_s=$(elapsed $t0 $t1)

  size_bytes=$(psql -U postgres -d benchdb -tA -c "SELECT pg_total_relation_size('validation_rows');")
  echo "scale $label: size_bytes=$size_bytes generation=${generation_s}s"

  count_times=$(measure_thrice /bench/count.sql)
  echo "scale $label: count ms = $count_times"
  checksum_times=$(measure_thrice /bench/checksum.sql)
  echo "scale $label: checksum ms = $checksum_times"
  probe_times=$(measure_thrice /bench/probes.sql)
  echo "scale $label: probes ms = $probe_times"

  echo "$label,$n,$size_bytes,$generation_s,$count_times,$checksum_times,$probe_times" >> "$OUT"
}

for spec in ${SCALES:-small:1000000 medium:4000000 large:16000000}; do
  label=${spec%%:*}
  rows=${spec##*:}
  run_scale "$label" "$rows"
done

echo "=== validation benchmark complete ==="
cat "$OUT"
INNER

chmod +x "$WORKDIR/inner.sh"

docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
docker run -d --name "$CONTAINER" --shm-size=2g \
  -e POSTGRES_PASSWORD=bench \
  -v "$VOL_SRC:/bench" postgres:16 postgres -c autovacuum=off >/dev/null

echo "waiting for postgres..."
for i in $(seq 1 30); do
  docker exec "$CONTAINER" pg_isready -U postgres >/dev/null 2>&1 && break
  sleep 1
done

SCALES="${SCALES:-}"
if [ -n "$SCALES" ]; then
  docker exec -e SCALES="$SCALES" "$CONTAINER" bash /bench/inner.sh 2>&1 | tee "$WORKDIR/bench-validation.log"
else
  docker exec "$CONTAINER" bash /bench/inner.sh 2>&1 | tee "$WORKDIR/bench-validation.log"
fi

docker rm -f "$CONTAINER" >/dev/null 2>&1 || true

mv "$WORKDIR/validation-results.csv" ./validation-bench-results.csv 2>/dev/null || cp "$WORKDIR/validation-results.csv" ./validation-bench-results.csv
echo ""
echo "results written to validation-bench-results.csv"
cat ./validation-bench-results.csv

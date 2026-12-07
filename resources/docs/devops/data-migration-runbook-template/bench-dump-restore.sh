#!/usr/bin/env bash
# bench-dump-restore.sh — measure pg_dump/pg_restore timing at three scales
# with restore parallelism 1/2/4/8, plus parallel directory-format dump.
#
# Companion to https://stackpractices.com/docs/data-migration-runbook-template/
#
# Requires: Docker. Everything runs inside a throwaway postgres:16 container;
# nothing is installed on the host and the container is removed at the end.
#
# Usage:
#   bash bench-dump-restore.sh
#
# Output: bench-results.csv in the current directory, plus the raw log.
#
# Methodology notes:
#   - The schema is multi-table on purpose: pg_restore parallelizes per
#     table/index, and real schemas never have a single table.
#   - --shm-size=2g matters: PostgreSQL uses shared memory for parallel
#     workers and Docker's default 64 MB makes large inserts fail.
#   - Row width and compressibility shape the numbers. This dataset is
#      moderately compressible operational-like data; change gen_schema()
#      if you want to approximate your own data shape.

set -euo pipefail

CONTAINER=pgbench16-run
WORKDIR="$(pwd)/bench-out"

# Git Bash on Windows mangles container paths in docker arguments (MSYS path
# conversion turns /bench/... into C:/Program Files/Git/bench/...). Neutralize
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
OUT=/bench/results.csv
echo "scale,base_rows,size_bytes,dump_fc_s,dump_fc_bytes,dump_fd_j1_s,dump_fd_j4_s,dump_fd_j8_s,restore_j1_s,restore_j2_s,restore_j4_s,restore_j8_s" > "$OUT"

ms_now() { date +%s%3N; }
elapsed() { awk "BEGIN{printf \"%.2f\", ($2-$1)/1000}"; }

gen_schema() {
  local n="$1"
  psql -U postgres -d srcdb -q -v ON_ERROR_STOP=1 <<SQL
CREATE TABLE customers (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email text NOT NULL,
  full_name text NOT NULL,
  country text NOT NULL,
  created_at timestamptz NOT NULL
);
INSERT INTO customers (email, full_name, country, created_at)
SELECT 'user' || g || '@example.com',
       'Customer ' || g || ' ' || md5(random()::text),
       (ARRAY['US','ES','DE','BR','AR','FR'])[floor(random()*6+1)],
       now() - (random()*interval '3 years')
FROM generate_series(1, $n/10) g;
CREATE INDEX idx_customers_country ON customers(country);

CREATE TABLE orders (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  customer_id bigint NOT NULL,
  status text NOT NULL,
  amount numeric(10,2) NOT NULL,
  notes text NOT NULL,
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL
);
INSERT INTO orders (customer_id, status, amount, notes, created_at, updated_at)
SELECT 1 + (random()*($n/10))::bigint,
       (ARRAY['pending','shipped','delivered','cancelled','refunded'])[floor(random()*5+1)],
       (random()*500)::numeric(10,2),
       'order notes ' || md5(random()::text),
       now() - (random()*interval '2 years'),
       now() - (random()*interval '1 year')
FROM generate_series(1, $n);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_created ON orders(created_at);

CREATE TABLE order_items (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  order_id bigint NOT NULL,
  sku text NOT NULL,
  quantity integer NOT NULL,
  unit_price numeric(10,2) NOT NULL
);
INSERT INTO order_items (order_id, sku, quantity, unit_price)
SELECT 1 + (random()*($n))::bigint,
       'SKU-' || floor(random()*5000),
       1 + floor(random()*5)::int,
       (random()*200)::numeric(10,2)
FROM generate_series(1, $n*2);
CREATE INDEX idx_items_order ON order_items(order_id);

CREATE TABLE payments (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  order_id bigint NOT NULL,
  method text NOT NULL,
  amount numeric(10,2) NOT NULL,
  created_at timestamptz NOT NULL
);
INSERT INTO payments (order_id, method, amount, created_at)
SELECT 1 + (random()*($n))::bigint,
       (ARRAY['card','transfer','wallet'])[floor(random()*3+1)],
       (random()*500)::numeric(10,2),
       now() - (random()*interval '2 years')
FROM generate_series(1, $n);
CREATE INDEX idx_payments_order ON payments(order_id);
VACUUM ANALYZE;
SQL
}

run_scale() {
  local label="$1" n="$2"
  echo "=== scale $label: generating (base rows=$n) ==="
  dropdb -U postgres --if-exists srcdb 2>/dev/null || true
  createdb -U postgres srcdb
  gen_schema "$n"

  local size_bytes
  size_bytes=$(psql -U postgres -d srcdb -tA -c "SELECT sum(pg_total_relation_size(relid)) FROM pg_catalog.pg_statio_user_tables;")
  echo "scale $label: size_bytes=$size_bytes"

  # serial custom-format dump (the default migration path)
  local t0 t1 dump_fc_s dump_fc_bytes
  t0=$(ms_now)
  pg_dump -U postgres -Fc -f /bench/dump.fc srcdb
  t1=$(ms_now)
  dump_fc_s=$(elapsed $t0 $t1)
  dump_fc_bytes=$(stat -c%s /bench/dump.fc)
  echo "scale $label: dump -Fc = ${dump_fc_s}s"

  # directory-format dumps: only format that can parallelize
  local dump_fd_j1_s dump_fd_j4_s dump_fd_j8_s
  t0=$(ms_now)
  pg_dump -U postgres -Fd -j1 -f /bench/dumpdir srcdb
  t1=$(ms_now)
  dump_fd_j1_s=$(elapsed $t0 $t1)
  rm -rf /bench/dumpdir
  t0=$(ms_now)
  pg_dump -U postgres -Fd -j4 -f /bench/dumpdir srcdb
  t1=$(ms_now)
  dump_fd_j4_s=$(elapsed $t0 $t1)
  rm -rf /bench/dumpdir
  t0=$(ms_now)
  pg_dump -U postgres -Fd -j8 -f /bench/dumpdir srcdb
  t1=$(ms_now)
  dump_fd_j8_s=$(elapsed $t0 $t1)
  rm -rf /bench/dumpdir
  echo "scale $label: dump -Fd j1 = ${dump_fd_j1_s}s, j4 = ${dump_fd_j4_s}s, j8 = ${dump_fd_j8_s}s"

  # restores at parallelism 1/2/4/8 from the custom-format dump
  local times=""
  for j in 1 2 4 8; do
    dropdb -U postgres --if-exists tgtdb 2>/dev/null || true
    createdb -U postgres tgtdb
    t0=$(ms_now)
    pg_restore -U postgres -j "$j" -d tgtdb /bench/dump.fc 2>/dev/null
    t1=$(ms_now)
    local rj
    rj=$(elapsed $t0 $t1)
    times="$times,$rj"
    echo "scale $label: restore -j$j = ${rj}s"
    dropdb -U postgres --if-exists tgtdb 2>/dev/null || true
  done

  echo "$label,$n,$size_bytes,$dump_fc_s,$dump_fc_bytes,$dump_fd_j1_s,$dump_fd_j4_s,$dump_fd_j8_s$times" >> "$OUT"
  rm -f /bench/dump.fc
}

run_scale small 500000
run_scale medium 2000000
run_scale large 6000000

echo "=== benchmark complete ==="
cat "$OUT"
INNER

chmod +x "$WORKDIR/inner.sh"

docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
docker run -d --name "$CONTAINER" --shm-size=2g \
  -e POSTGRES_PASSWORD=bench \
  -v "$VOL_SRC:/bench" postgres:16 >/dev/null

echo "waiting for postgres..."
for i in $(seq 1 30); do
  docker exec "$CONTAINER" pg_isready -U postgres >/dev/null 2>&1 && break
  sleep 1
done

docker exec "$CONTAINER" bash /bench/inner.sh 2>&1 | tee "$WORKDIR/bench-run.log"

docker rm -f "$CONTAINER" >/dev/null 2>&1 || true

mv "$WORKDIR/results.csv" ./bench-results.csv 2>/dev/null || cp "$WORKDIR/results.csv" ./bench-results.csv
echo ""
echo "results written to bench-results.csv"
cat ./bench-results.csv

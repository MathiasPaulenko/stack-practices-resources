#!/usr/bin/env bash
# corruption-lab.sh — measured detection matrix: which validation layer catches
# which corruption. Companion to the validation section of
# https://stackpractices.com/docs/data-migration-runbook-template/
#
# Spins up a throwaway postgres:16 container, builds a realistic source table,
# copies it six times introducing one controlled corruption per copy, then runs
# the three validation layers (row count, ordered-hash checksum, semantic
# probes) against every copy and writes results/corruption-matrix.json.
#
# Requires: Docker. Runtime: ~2 minutes. Usage: bash corruption-lab.sh
set -euo pipefail

CONTAINER="pg-corruption-lab"
WORKDIR="$(pwd)/corruption-lab-out"
mkdir -p "$WORKDIR" results

VOL_SRC="$WORKDIR"
if [ -n "${MSYSTEM:-}" ]; then
  export MSYS_NO_PATHCONV=1
  VOL_SRC="$(mkdir -p "$WORKDIR" && cd "$WORKDIR" && pwd -W)"
fi

cat > "$WORKDIR/lab.sql" <<'SQL'
\set QUIET on
\pset tuples_only on
\pset format unaligned

DROP DATABASE IF EXISTS labdb;
CREATE DATABASE labdb;
\c labdb

CREATE TABLE customers_source (
  id          bigint PRIMARY KEY,
  name        varchar(50)  NOT NULL,
  email       varchar(120) NOT NULL,
  notes       text,
  created_at  timestamptz  NOT NULL,
  amount      numeric(12,2) NOT NULL,
  status      varchar(10)  NOT NULL
);

-- deterministic realistic data: multibyte UTF-8 in names/notes, cents in amount
INSERT INTO customers_source
SELECT g,
       (ARRAY['José García','María Fernández','John Smith','Ana Sofía López Hernández de la Cruz','Björk Guðmundsdóttir','Wei Chen','François Müller','Plain Name'])[1 + g % 8] || ' ' || g,
       'user' || g || '@' || (ARRAY['example.com','very-long-corporate-domain.example.com'])[1 + g % 2],
       CASE WHEN g % 3 = 0 THEN 'Reseña: café naïve ümlaut —  '
            WHEN g % 3 = 1 THEN 'plain ascii note ' || g
            ELSE NULL END,
       '2024-01-01 00:00:00+00'::timestamptz + (g || ' minutes')::interval,
       (g % 5000) + (g % 100) / 100.0,
       (ARRAY['active','trial','churned'])[1 + g % 3]
FROM generate_series(1, 500) g;

-- target copies: one controlled corruption each, plus pristine control
CREATE TABLE target_pristine   AS SELECT * FROM customers_source;
CREATE TABLE target_trunc      AS SELECT id, name::varchar(20)::varchar(50) AS name, email::varchar(24)::varchar(120) AS email, notes, created_at, amount, status FROM customers_source;
CREATE TABLE target_mojibake   AS SELECT id, name, email, CASE WHEN notes IS NULL THEN NULL ELSE convert_from(convert_to(notes, 'UTF8'), 'LATIN1') END AS notes, created_at, amount, status FROM customers_source;
CREATE TABLE target_tzshift    AS SELECT id, name, email, notes, (created_at AT TIME ZONE 'America/Argentina/Buenos_Aires')::timestamptz AS created_at, amount, status FROM customers_source;
CREATE TABLE target_precision  AS SELECT id, name, email, notes, created_at, amount::numeric(12,1)::numeric(12,2) AS amount, status FROM customers_source;
CREATE TABLE target_nulls      AS SELECT id, name, CASE WHEN id % 20 = 0 THEN NULL ELSE email END AS email, notes, created_at, amount, status FROM customers_source;
CREATE TABLE target_deleted    AS SELECT * FROM customers_source WHERE id % 20 <> 0;
SQL

cat > "$WORKDIR/measure.sql" <<'SQL'
\set QUIET on
\pset tuples_only on
\pset format unaligned
\c labdb

CREATE OR REPLACE FUNCTION rowhash(t text) RETURNS text LANGUAGE sql AS
$fn$ SELECT md5(coalesce(string_agg(md5(id::text || '|' || name || '|' || email || '|' || coalesce(notes,'<NULL>') || '|' || created_at::text || '|' || amount::text || '|' || status), '' ORDER BY id), 'empty')) FROM customers_source
$fn$;

CREATE OR REPLACE FUNCTION rowhash_target(t text) RETURNS text LANGUAGE plpgsql AS
$fn$
DECLARE h text;
BEGIN
  EXECUTE format($q$SELECT md5(coalesce(string_agg(md5(id::text || '|' || name || '|' || email || '|' || coalesce(notes,'<NULL>') || '|' || created_at::text || '|' || amount::text || '|' || status), '' ORDER BY id), 'empty')) FROM %I$q$, t) INTO h;
  RETURN h;
END
$fn$;
SQL

docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
docker run -d --name "$CONTAINER" --shm-size=512m \
  -e POSTGRES_PASSWORD=lab \
  -v "$VOL_SRC:/lab" postgres:16 >/dev/null

echo "waiting for postgres..."
for i in $(seq 1 30); do
  docker exec "$CONTAINER" pg_isready -U postgres >/dev/null 2>&1 && break
  sleep 1
done

docker exec -e PGPASSWORD=lab "$CONTAINER" psql -U postgres -q -f /lab/lab.sql >/dev/null 2>&1
docker exec -e PGPASSWORD=lab "$CONTAINER" psql -U postgres -q -f /lab/measure.sql >/dev/null 2>&1

q() {
  docker exec -e PGPASSWORD=lab "$CONTAINER" psql -U postgres -d labdb -tA -c "$1" 2>/dev/null | tr -d '\r'
}

src_count=$(q "SELECT count(*) FROM customers_source")
src_hash=$(q "SELECT rowhash('customers_source')")
src_nulls=$(q "SELECT count(*) FROM customers_source WHERE email IS NULL OR name IS NULL OR created_at IS NULL")
src_maxname=$(q "SELECT max(length(name)) FROM customers_source")
src_maxemail=$(q "SELECT max(length(email)) FROM customers_source")
src_min_ts=$(q "SELECT min(created_at) FROM customers_source")
src_max_ts=$(q "SELECT max(created_at) FROM customers_source")
src_multibyte_notes=$(q "SELECT count(*) FROM customers_source WHERE notes <> convert_from(convert_to(coalesce(notes,''),'UTF8'),'LATIN1') AND notes IS NOT NULL")

jsonout() {
echo '{'
echo '  "experiment": "validation-layer detection matrix",'
echo '  "measured": "'$(date -u +%Y-%m-%d)'",'
echo '  "environment": "postgres:16 docker, 500 rows, deterministic generation",'
echo '  "source_rows": '$src_count','
echo '  "cases": ['

first=1
for case in pristine trunc mojibake tzshift precision nulls deleted; do
  t="target_$case"
  cnt=$(q "SELECT count(*) FROM $t")
  h=$(q "SELECT rowhash_target('$t')")
  nulls=$(q "SELECT count(*) FROM $t WHERE email IS NULL OR name IS NULL OR created_at IS NULL")
  maxname=$(q "SELECT max(length(name)) FROM $t")
  maxemail=$(q "SELECT max(length(email)) FROM $t")
  min_ts=$(q "SELECT min(created_at) FROM $t")
  max_ts=$(q "SELECT max(created_at) FROM $t")

  [ "$cnt" != "$src_count" ] && rc=true || rc=false
  [ "$h" != "$src_hash" ] && cs=true || cs=false
  pn=false; [ "$nulls" != "$src_nulls" ] && pn=true
  pd=false; { [ "$maxname" != "$src_maxname" ] || [ "$maxemail" != "$src_maxemail" ]; } && pd=true
  pr=false; { [ "$min_ts" != "$src_min_ts" ] || [ "$max_ts" != "$src_max_ts" ]; } && pr=true
  probe=false; { $pn || $pd || $pr; } && probe=true

  [ $first -eq 0 ] && echo '    ,'
  first=0
  cat <<EOF
    {
      "case": "$case",
      "rows": $cnt,
      "layers": {
        "row_count": { "detected": $rc },
        "checksum":  { "detected": $cs },
        "probes":    { "detected": $probe, "null_probe": $pn, "domain_probe": $pd, "range_probe": $pr }
      },
      "detail": { "null_count": $nulls, "max_len_name": $maxname, "max_len_email": $maxemail }
    }
EOF
done

echo '  ],'
echo '  "notes": {'
echo '    "multibyte_notes_in_source": '$src_multibyte_notes','
echo '    "checksum_impl": "per-row md5 over concatenated columns (NULL notes coalesced to <NULL>, NULL emails propagate NULL -> row dropped from chain by string_agg), ordered by id, chained with md5(string_agg)"'
echo '  }'
echo '}'
}

jsonout | tee results/corruption-matrix.json

docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
echo "matrix written to results/corruption-matrix.json"

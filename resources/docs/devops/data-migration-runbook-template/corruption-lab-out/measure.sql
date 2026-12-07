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

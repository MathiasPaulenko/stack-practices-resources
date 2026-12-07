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

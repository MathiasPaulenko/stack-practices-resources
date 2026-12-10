-- Order status history is time-series data. The composite partition key keeps one
-- order/day bounded; the timestamp is a clustering column so range predicates are legal.
CREATE KEYSPACE IF NOT EXISTS nosql_modeling
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

CREATE TABLE IF NOT EXISTS nosql_modeling.order_status_events (
    order_id text,
    day date,
    event_ts timestamp,
    event_id timeuuid,
    from_status text,
    to_status text,
    actor text,
    PRIMARY KEY ((order_id, day), event_ts, event_id)
) WITH CLUSTERING ORDER BY (event_ts DESC, event_id DESC);

-- Correct bounded read for one day:
SELECT event_ts, event_id, from_status, to_status, actor
FROM nosql_modeling.order_status_events
WHERE order_id = 'order-1000'
  AND day = '2026-12-10'
  AND event_ts >= '2026-12-10T12:00:00Z';

-- For a multi-day window, query a bounded list of day partitions:
-- WHERE order_id = 'order-1000' AND day IN ('2026-12-09', '2026-12-10')
-- Do not write day >= '2026-12-09': range predicates are for clustering columns,
-- not partition-key columns.

CREATE KEYSPACE IF NOT EXISTS caplab
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 3
};

CREATE TABLE IF NOT EXISTS caplab.partition_register (
  id TEXT PRIMARY KEY,
  value TEXT
);

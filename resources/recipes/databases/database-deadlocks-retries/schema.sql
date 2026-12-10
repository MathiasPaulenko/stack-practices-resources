DROP TABLE IF EXISTS transfer_log;
DROP TABLE IF EXISTS accounts;

CREATE TABLE accounts (
    id integer PRIMARY KEY,
    balance numeric(12, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_log (
    operation_id text PRIMARY KEY,
    from_id integer NOT NULL,
    to_id integer NOT NULL,
    amount numeric(12, 2) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO accounts (id, balance) VALUES
    (1, 1000.00),
    (2, 1000.00),
    (3, 1000.00),
    (4, 1000.00);

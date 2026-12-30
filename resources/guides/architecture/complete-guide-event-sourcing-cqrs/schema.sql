CREATE TABLE IF NOT EXISTS bench_events (
    global_position BIGSERIAL PRIMARY KEY,
    event_id UUID NOT NULL,
    stream_id TEXT NOT NULL,
    stream_version INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    data JSONB NOT NULL,
    metadata JSONB NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (stream_id, stream_version),
    UNIQUE (stream_id, event_id)
);

CREATE INDEX IF NOT EXISTS bench_events_stream_idx
    ON bench_events (stream_id, stream_version);

CREATE TABLE IF NOT EXISTS bench_snapshots (
    stream_id TEXT NOT NULL,
    cadence INTEGER NOT NULL,
    stream_version INTEGER NOT NULL,
    state JSONB NOT NULL,
    payload_bytes INTEGER NOT NULL,
    PRIMARY KEY (stream_id, cadence)
);

CREATE TABLE IF NOT EXISTS projection_events (
    global_position BIGSERIAL PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    account_id TEXT NOT NULL,
    account_sequence INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    data JSONB NOT NULL,
    UNIQUE (account_id, account_sequence)
);

CREATE TABLE IF NOT EXISTS projection_checkpoint (
    projection_name TEXT PRIMARY KEY,
    position BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS account_read_model (
    account_id TEXT PRIMARY KEY,
    balance_cents INTEGER NOT NULL,
    event_count INTEGER NOT NULL,
    last_event_position BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS processed_events (
    projection_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (projection_name, event_id)
);

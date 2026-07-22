CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS markets (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    active INTEGER NOT NULL,
    discovered_at TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    body_json TEXT NOT NULL,
    PRIMARY KEY (exchange, symbol)
);

CREATE TABLE IF NOT EXISTS trades (
    trade_key TEXT PRIMARY KEY,
    exchange TEXT NOT NULL,
    market TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    protected_payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trades_scope_time ON trades(exchange, market, occurred_at);

CREATE TABLE IF NOT EXISTS orderbooks (
    exchange TEXT NOT NULL,
    market TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    protected_payload TEXT NOT NULL,
    PRIMARY KEY (exchange, market, captured_at)
);
CREATE INDEX IF NOT EXISTS idx_orderbooks_scope_time ON orderbooks(exchange, market, captured_at);

CREATE TABLE IF NOT EXISTS tickers (
    exchange TEXT NOT NULL,
    market TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    protected_payload TEXT NOT NULL,
    PRIMARY KEY (exchange, market, captured_at)
);
CREATE INDEX IF NOT EXISTS idx_tickers_scope_time ON tickers(exchange, market, captured_at);

CREATE TABLE IF NOT EXISTS candles (
    exchange TEXT NOT NULL,
    market TEXT NOT NULL,
    interval_seconds INTEGER NOT NULL,
    opened_at TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    protected_payload TEXT NOT NULL,
    PRIMARY KEY (exchange, market, interval_seconds, opened_at)
);
CREATE INDEX IF NOT EXISTS idx_candles_scope_time ON candles(exchange, market, opened_at);

CREATE TABLE IF NOT EXISTS data_quality_events (
    quality_event_id TEXT PRIMARY KEY,
    exchange TEXT NOT NULL,
    market TEXT NOT NULL,
    data_type TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    reason TEXT NOT NULL,
    record_hash TEXT NOT NULL,
    correlation_id TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_quality_scope_time
    ON data_quality_events(exchange, market, occurred_at);

CREATE TABLE IF NOT EXISTS feature_vectors (
    feature_vector_id TEXT PRIMARY KEY,
    exchange TEXT NOT NULL,
    market TEXT NOT NULL,
    evaluation_at TEXT NOT NULL,
    algorithm_version TEXT NOT NULL,
    policy_hash TEXT NOT NULL,
    protected_payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_features_scope_time
    ON feature_vectors(exchange, market, evaluation_at);

CREATE TABLE IF NOT EXISTS anomaly_events (
    event_id TEXT PRIMARY KEY,
    feature_vector_id TEXT NOT NULL UNIQUE REFERENCES feature_vectors(feature_vector_id),
    exchange TEXT NOT NULL,
    market TEXT NOT NULL,
    evaluation_at TEXT NOT NULL,
    score TEXT NOT NULL,
    status TEXT NOT NULL,
    protected_payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_status_time ON anomaly_events(status, evaluation_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_scope_time
    ON anomaly_events(exchange, market, evaluation_at DESC);

CREATE TABLE IF NOT EXISTS judgements (
    judgement_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES anomaly_events(event_id),
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    attempt_index INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    protected_payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_judgements_event_attempt
    ON judgements(event_id, attempt_index);

CREATE TABLE IF NOT EXISTS evidence (
    evidence_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES anomaly_events(event_id),
    source_class TEXT NOT NULL,
    url_hash TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    protected_payload TEXT NOT NULL,
    UNIQUE(event_id, url_hash, content_hash)
);
CREATE INDEX IF NOT EXISTS idx_evidence_event ON evidence(event_id, retrieved_at);

CREATE TABLE IF NOT EXISTS reports (
    version_id TEXT PRIMARY KEY,
    report_id TEXT NOT NULL,
    event_id TEXT NOT NULL REFERENCES anomaly_events(event_id),
    version INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    protected_payload TEXT NOT NULL,
    UNIQUE(event_id, version),
    UNIQUE(event_id, report_id, version_id)
);
CREATE INDEX IF NOT EXISTS idx_reports_event_version ON reports(event_id, version DESC);
CREATE INDEX IF NOT EXISTS idx_reports_status_time ON reports(status, created_at DESC);

CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    idempotency_hash TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    maximum_attempts INTEGER NOT NULL,
    next_attempt_at TEXT,
    lease_owner TEXT,
    lease_until TEXT,
    command_payload TEXT NOT NULL,
    result_payload TEXT,
    correlation_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_runnable
    ON jobs(status, next_attempt_at, created_at);
CREATE INDEX IF NOT EXISTS idx_jobs_lease ON jobs(status, lease_until);

CREATE TABLE IF NOT EXISTS provider_attempts (
    attempt_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(job_id),
    provider TEXT NOT NULL,
    model TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    outcome TEXT NOT NULL,
    retry_after_seconds REAL,
    redacted_detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_provider_attempts_job ON provider_attempts(job_id, started_at);
CREATE INDEX IF NOT EXISTS idx_provider_attempts_provider
    ON provider_attempts(provider, model, finished_at DESC);

CREATE TABLE IF NOT EXISTS collection_status (
    exchange TEXT NOT NULL,
    market TEXT NOT NULL,
    state TEXT NOT NULL,
    last_attempt_at TEXT NOT NULL,
    last_success_at TEXT,
    consecutive_failures INTEGER NOT NULL,
    last_error_category TEXT,
    next_run_at TEXT NOT NULL,
    PRIMARY KEY (exchange, market)
);
CREATE INDEX IF NOT EXISTS idx_collection_status_state
    ON collection_status(state, next_run_at);

CREATE TABLE IF NOT EXISTS worker_heartbeat (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    worker_id TEXT NOT NULL,
    heartbeat_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS configuration_snapshots (
    version INTEGER PRIMARY KEY,
    effective_at TEXT NOT NULL,
    changed_by TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    public_values_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    audit_id TEXT NOT NULL UNIQUE,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    resource TEXT NOT NULL,
    before_hash TEXT,
    after_hash TEXT,
    result TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    correlation_id TEXT NOT NULL,
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    detail_payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_events(occurred_at);

INSERT OR IGNORE INTO schema_migrations(version, applied_at)
VALUES (1, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));

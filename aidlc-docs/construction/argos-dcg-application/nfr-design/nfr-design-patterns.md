# U-01 NFR Design Patterns

## Resilience Patterns

### Deadline and Typed Failure

- Every provider operation has a total deadline and per-attempt timeout.
- Failure categories are timeout, rate_limited, transient_provider, permanent_provider, authentication, invalid_response, storage and cancelled.
- Unknown failure is permanent by default and is redacted before leaving the adapter.

### Bounded Retry with Full Jitter

- Maximum attempts default to 3 including the initial call.
- Backoff grows exponentially within a configured cap and uses full jitter.
- A valid `Retry-After` lower than the cap takes precedence.
- Validation, authentication, authorization and domain-integrity failures are never retried.
- Retry state is observable and cancellation-aware.

### Circuit Breaker and Provider Bulkhead

- Each exchange, LLM and evidence provider has an independent breaker state.
- A threshold of consecutive transient failures opens the breaker for a bounded cooldown.
- One half-open probe decides recovery; other requests fail fast or use fallback.
- Per-provider semaphore limits prevent one slow provider from consuming all four worker slots.

### Ordered Fallback

- LLM attempts follow an immutable provider-model snapshot with no duplicates.
- Evidence falls back from official notices to Tavily to Null degraded behavior.
- Fallback never converts invalid input or authorization failure into success.
- The terminal result contains every safe attempt category.

## Consistency and Recovery Patterns

### Unit of Work and Transactional Outbox-Like Audit

- One business mutation and its audit event commit in the same SQLite transaction where both share the database.
- Provider I/O occurs outside a long-running write transaction.
- Candidate commits before LLM calls and report versions append after validation.
- Rollback leaves no partial business entity.

### Idempotency and Natural-Key Guard

- Enqueue uses a unique idempotency-key hash.
- Market writes use documented natural keys and compare normalized content on conflict.
- Equal conflict is a duplicate; unequal conflict is data-integrity failure.
- Reanalysis with a new key appends a new report version.

### Lease and Heartbeat

- Job claim atomically assigns worker ID and lease expiry.
- Heartbeat extends only the current worker lease.
- Expired non-terminal lease may recover to pending after checking no terminal result.
- Terminal states are immutable.

### Backup and Migration

- Backup uses a consistent SQLite backup operation and encrypts the resulting artifact or stores it only on encrypted managed storage.
- Backup verification checks file integrity, schema version, audit chain and representative decrypt.
- Migrations are monotonic and recorded in a schema table.
- A destructive migration requires verified backup and explicit maintenance command.

## Scalability and Performance Patterns

### Bounded Async Concurrency and Backpressure

- One worker runs at most four external I/O tasks concurrently by default.
- Queue depth and active watch count are bounded.
- When capacity is exceeded, low-priority scheduled work is deferred rather than spawning unbounded tasks.
- Future horizontal seam is exchange-market shard ownership, but multi-worker sharding is not enabled initially.

### Batch and Single-Writer Optimization

- Provider records normalize outside a write transaction and persist in bounded batches.
- SQLite uses WAL mode, foreign keys, busy timeout and short write transactions.
- One application writer path coordinates migrations and write workload.
- Dashboard reads use separate short-lived read connections.

### Indexed and Bounded Query

- Index prefixes match exchange, market, time; event status and time; report event and version; job status and next attempt.
- Every UI query has maximum time range, page size and allowed sort.
- Query-plan and p95 benchmarks run against generated target-size fixtures.

### Version-Keyed Read Cache

- Only safe read projections may use a short TTL cache.
- Cache key includes query, authorization scope and a data-version token.
- Mutation increments or changes the relevant version token.
- Secrets, raw evidence and decrypted report bodies are not shared across authorization scope.
- Cache miss or invalidation falls through to the repository and cannot block correctness.

## Security Patterns

### Envelope Encryption

- AES-GCM uses a unique random nonce per encrypted value.
- Associated data contains schema version, record type, stable record ID and field name.
- Envelope stores algorithm version, non-secret key ID, nonce and ciphertext.
- Key material comes from environment or deployment secret injection and never persistence.
- Decryption authentication failure is a security and integrity error, not empty data.

### Authentication and Authorization

- Trusted proxy terminates TLS and sends requests to Streamlit on a private or loopback path.
- Streamlit OIDC establishes identity; application policy maps subject, email and groups to actions.
- Every command and protected query rechecks authorization server-side.
- Production readiness is false without OIDC and trusted-boundary configuration.

### Validation and Untrusted Content

- Pydantic validates settings, HTTP responses, commands and LLM results with extra-field policy and bounds.
- Market, URL, model and provider values use allowlists.
- Evidence and LLM text is data-only, length-bounded and excluded from system instruction authority.
- SQLite operations use parameter binding only.

### Secret Redaction and Safe Error

- A central redactor recognizes configured secret keys, authorization headers, cookies and key-like values.
- Structured logs store typed category and correlation ID, not raw body or stack trace for user display.
- Top-level entry points catch unhandled exceptions, emit redacted logs and exit or render safely.

## Observability Patterns

### Correlation Context

- Web command, scheduled job, provider attempt, report and audit event share a correlation ID.
- Correlation context is explicit across async tasks and not accepted from untrusted users without validation.

### Health and Readiness

- Liveness proves process event-loop progress only.
- Readiness checks settings, schema, encryption probe, database write capability, worker heartbeat for worker-dependent functions and trusted web boundary.
- Provider outage degrades provider status but does not make stored read-only dashboard unavailable.

### Metrics and Alerts

- Metrics are low-cardinality and exclude secrets and market payload values.
- Alerts cover worker stale, audit failure, backup failure, capacity, repeated access denial and sustained provider failure.
- JSON logs and audit records have distinct retention and access policies.

## Testability Patterns

- Clock, random nonce source where safely injectable for tests, provider, repository and identity are ports.
- HTTP adapters use MockTransport fixtures.
- Domain algorithms remain pure and are covered by example and Hypothesis tests.
- Stateful Job and configuration models compare repository behavior to simple models.
- CI logs Hypothesis seed and never disables shrinking.

## NFR Traceability

| Pattern group | NFR ranges |
|---|---|
| resilience and recovery | NFR-U01-012 through NFR-U01-023 |
| capacity and performance | NFR-U01-001 through NFR-U01-011 |
| security | NFR-U01-024 through NFR-U01-033 |
| observability | NFR-U01-034 through NFR-U01-038 |
| maintainability and testing | NFR-U01-039 through NFR-U01-047 |
| usability | NFR-U01-048 through NFR-U01-053 |
| portability and cost | NFR-U01-054 through NFR-U01-058 |


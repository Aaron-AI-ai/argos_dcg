# U-01 Non-Functional Requirements

## 1. Load and Capacity Profile

- **NFR-U01-001**: One deployment supports one active worker process and up to 10 concurrent authenticated Streamlit sessions.
- **NFR-U01-002**: One worker supports up to 20 enabled exchange-market pairs with a minimum 10-second configured interval and 60-second default.
- **NFR-U01-003**: The default local persistence profile supports 10 million Trade rows, 2 million combined snapshot and candle rows, and a 20GB encrypted SQLite database.
- **NFR-U01-004**: Default raw-data retention is 90 days and must be configurable without changing code.
- **NFR-U01-005**: Capacity limit crossing at 80 percent produces a visible warning; crossing a hard configured limit stops new non-critical collection safely without deleting protected reports or audit data.

## 2. Performance

- **NFR-U01-006**: A normal collection cycle for 20 markets completes within 30 seconds at p95 when provider latency is within documented timeout.
- **NFR-U01-007**: Core dashboard and event-list queries render within 2 seconds at p95 for the target capacity on the reference host.
- **NFR-U01-008**: Event detail and report history render within 3 seconds at p95 with bounded page and time ranges.
- **NFR-U01-009**: One LLM or evidence provider attempt has a default 30-second timeout and a configurable maximum no greater than 60 seconds.
- **NFR-U01-010**: A normal analysis job completes within 120 seconds excluding configured retry delay; it emits a running heartbeat at least every 30 seconds.
- **NFR-U01-011**: Database indexes and query plans are benchmarked against the target-capacity synthetic fixture before release.

## 3. Availability and Recovery

- **NFR-U01-012**: The internal-service availability objective is 99.0 percent per calendar month excluding planned maintenance and upstream-provider outages.
- **NFR-U01-013**: A web or worker process restart has an RTO of 5 minutes on the reference single host.
- **NFR-U01-014**: Normal process crash RPO is at most one collection cycle because committed jobs and data survive process restart.
- **NFR-U01-015**: Daily consistent encrypted backups retain the most recent seven daily versions; disaster RPO is 24 hours.
- **NFR-U01-016**: Backup restore is automatically or manually verified at least monthly against schema version, audit chain and representative encrypted records.
- **NFR-U01-017**: Worker lease recovery resumes abandoned non-terminal jobs without duplicating terminal results.

## 4. Reliability and Data Quality

- **NFR-U01-018**: Every network, database and file operation has an explicit deadline or bounded operation and typed error classification.
- **NFR-U01-019**: Retry is bounded, jittered and limited to transient categories; invalid data and authentication errors are non-retryable by default.
- **NFR-U01-020**: Exchange and provider failures are isolated so one provider cannot stop other providers or persisted dashboard queries.
- **NFR-U01-021**: Domain data rejects NaN, infinity, negative price, naive time and inconsistent orderbook or candle values.
- **NFR-U01-022**: Collection, job enqueue, report version and retention operations meet the documented idempotency behavior.
- **NFR-U01-023**: Every AnomalyEvent and Report stores algorithm version, policy hash, input interval and provider attribution for reproduction.

## 5. Security and Privacy

- **NFR-U01-024**: External non-loopback traffic uses certificate-verified TLS 1.2 or newer.
- **NFR-U01-025**: Sensitive market payloads, evidence excerpts, analysis bodies, reports and job commands use authenticated encryption at rest with a key supplied outside persistent storage.
- **NFR-U01-026**: Production startup fails readiness when encryption, OIDC or trusted HTTPS boundary requirements are missing.
- **NFR-U01-027**: Production Streamlit access requires OIDC and server-side action authorization; development bypass is explicit and loopback-only.
- **NFR-U01-028**: A trusted production reverse proxy applies CSP, HSTS, `nosniff`, frame denial and strict referrer policy, enforces HTTPS and records access logs.
- **NFR-U01-029**: Secret values never appear in source, lock files, database, reports, logs, UI or audit content.
- **NFR-U01-030**: All user, provider, LLM and evidence inputs have schema, length, collection-size, enum, URL and time bounds before use.
- **NFR-U01-031**: Exchange integration remains public and read-only with no private or trading method in the port.
- **NFR-U01-032**: Audit events are append-only, hash-linked, redacted and retained at least 90 days; application roles cannot delete them.
- **NFR-U01-033**: Untrusted LLM and evidence text cannot supply system instructions, tool authorization or executable commands.

## 6. Observability and Operations

- **NFR-U01-034**: Web, worker and CLI entry points emit JSON structured logs with timestamp, level, message, service, correlation ID and optional safe actor or job ID.
- **NFR-U01-035**: Production stdout logs are collected centrally with a minimum 90-day retention and access controls separate from application write access.
- **NFR-U01-036**: Health exposes liveness, readiness, schema version, worker heartbeat and non-secret provider state.
- **NFR-U01-037**: Alerts or visible alarms cover stale worker heartbeat, repeated authorization failure, audit-chain failure, storage capacity, backup failure and sustained provider failure.
- **NFR-U01-038**: Metrics include collection latency, accepted and rejected records, provider attempts, job state, report status and dashboard query latency without market payload or secret labels.

## 7. Maintainability and Testability

- **NFR-U01-039**: CPython 3.13 and a workspace-local `.venv` are reproducible with `uv sync --frozen` and committed `uv.lock`.
- **NFR-U01-040**: Domain and application layers remain independent of Streamlit, HTTP and concrete SQLite adapters.
- **NFR-U01-041**: Every external system is replaceable with a Protocol-compatible fake or HTTP mock transport.
- **NFR-U01-042**: Core domain and application line coverage is at least 90 percent and overall project line coverage at least 85 percent.
- **NFR-U01-043**: pytest unit, contract, integration and Streamlit AppTest suites run without live exchange, LLM, OIDC, Tavily or internet access.
- **NFR-U01-044**: Hypothesis tests cover the PBT-01 property inventory with reusable domain strategies, shrinking and reproducible failure seeds.
- **NFR-U01-045**: Ruff format and lint, mypy strict, dependency vulnerability scan, secret scan and SBOM generation are release gates.
- **NFR-U01-046**: README documents install, configuration, provider setup, web, worker, maintenance, tests, security, backup and troubleshooting.
- **NFR-U01-047**: Database schema migrations are versioned, forward-tested and restore-tested; destructive migration requires an explicit backup check.

## 8. Usability and Accessibility

- **NFR-U01-048**: Korean is the default UI and report language; provider names, code identifiers and schema keys remain stable English identifiers.
- **NFR-U01-049**: Status is conveyed with text and icon or table in addition to color.
- **NFR-U01-050**: Every chart has a bounded tabular alternative and clear timestamp and unit labels.
- **NFR-U01-051**: Native keyboard-usable Streamlit controls, explicit labels and predictable page navigation are used for primary workflows.
- **NFR-U01-052**: Empty, stale, partial, degraded, unauthorized, not-ready and failed states have distinct actionable Korean messages.
- **NFR-U01-053**: UI never blocks for a long analysis call; it submits a job and displays progress or terminal state.

## 9. Portability and Cost Controls

- **NFR-U01-054**: Local development runs on macOS or Linux with Python 3.13, `uv`, Streamlit and writable encrypted-storage configuration.
- **NFR-U01-055**: Ollama and vLLM loopback endpoints are allowed only by explicit local-endpoint policy; other provider and search endpoints require HTTPS.
- **NFR-U01-056**: Model name, maximum output, timeout, provider order and evidence result count are configurable to control cost and latency.
- **NFR-U01-057**: Default Tavily use requests bounded results, excludes generated answer and raw full content, and can be disabled without breaking report generation.
- **NFR-U01-058**: No paid provider is required for deterministic detection, stored dashboard views or degraded reports.

## 10. Quality Acceptance Matrix

| Area | Evidence |
|---|---|
| Capacity | target-size generated DB and collection benchmark |
| Latency | repeatable p95 benchmark report on reference host |
| Recovery | worker crash, lease recovery and database restore tests |
| Encryption | round-trip, associated-context failure and plaintext search tests |
| Authentication | AppTest and policy tests for unauthenticated, unauthorized and allowed users |
| Providers | all-provider request and response fixture contract matrix |
| Evidence | canonical URL, untrusted-content and citation integrity tests |
| Reliability | 429, timeout, invalid schema, DB rollback and exhausted fallback injection |
| Maintainability | coverage, Ruff, mypy, pip-audit and SBOM gate output |
| Accessibility | AppTest labels, status text and table alternative assertions |

## 11. Security Compliance

| Rule | 상태 | NFR evidence |
|---|---|---|
| SECURITY-01 | Compliant | NFR-U01-024 and NFR-U01-025 |
| SECURITY-02 | Compliant | NFR-U01-028 and NFR-U01-035 |
| SECURITY-03 | Compliant | NFR-U01-029, NFR-U01-034 and NFR-U01-035 |
| SECURITY-04 | Compliant | NFR-U01-028 |
| SECURITY-05 | Compliant | NFR-U01-030 and layered validation tests |
| SECURITY-06 | Compliant | NFR-U01-027, NFR-U01-031 and separate roles |
| SECURITY-07 | N/A | concrete network rules are mapped in Infrastructure Design |
| SECURITY-08 | Compliant | NFR-U01-027 and authorization tests |
| SECURITY-09 | Compliant | NFR-U01-026, NFR-U01-029 and safe error requirements |
| SECURITY-10 | Compliant | NFR-U01-039, NFR-U01-045 and committed lock requirement |
| SECURITY-11 | Compliant | capacity bounds, provider controls and untrusted-content boundary |
| SECURITY-12 | Compliant | OIDC, no local password store and NFR-U01-029 |
| SECURITY-13 | Compliant | authenticated encryption, validation, audit chain and migration gates |
| SECURITY-14 | Compliant | NFR-U01-032 through NFR-U01-038 |
| SECURITY-15 | Compliant | NFR-U01-018 through NFR-U01-023 and fail-ready behavior |

No blocking security finding exists. SECURITY-07 is N/A until the next applicable Infrastructure Design work.

## 12. PBT Compliance

- **PBT-09**: Compliant. Hypothesis is selected for Python and must integrate with pytest, custom strategies, shrinking and seed reproduction.
- **PBT-01 through PBT-08 and PBT-10**: N/A for the NFR Requirements enforcement row except that their Functional Design inventory and future Code requirements remain binding.

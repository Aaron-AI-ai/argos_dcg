# Application Services and Orchestration

## Service Catalog

| Service | Primary responsibility | Main collaborators | Transaction boundary |
|---|---|---|---|
| IngestionService | discover and collect public market data | ExchangeGateway, repositories, Audit | one provider batch per market and data type |
| AnalysisService | feature, candidate, judgement, evidence and report flow | repositories, FeatureEngine, Detector, LLM, Evidence, Report | candidate save and each report version append |
| ReportService | authorized report read, export and compare | ReportRepository, AuthorizationPolicy | read-only or one immutable export audit |
| QueryService | bounded read models for Streamlit | repositories, AuthorizationPolicy | read-only snapshot |
| ConfigurationService | effective settings and safe updates | SettingsLoader, ConfigRepository, Audit, AuthorizationPolicy | one versioned update |
| JobCoordinator | durable jobs, leases and retry state | JobRepository, application services, Audit | one claim and one terminal transition |
| HealthService | safe liveness and readiness projection | schema, worker heartbeat, configured providers | read-only probe |

## Ingestion Orchestration

1. JobCoordinator claims a collection job using a worker lease.
2. IngestionService validates exchange, market count, schedule and deadline.
3. ExchangeGateway applies provider timeout, rate-limit and retry policy.
4. Adapter validates raw schema and constructs common immutable models.
5. A unit of work persists deduplicated encrypted records and data quality events.
6. Audit and structured operational events record counts, latency and redacted error category.
7. JobCoordinator commits succeeded, degraded or retryable status and releases the lease.

### Ingestion Idempotency

- Trade natural key prefers provider trade ID and otherwise uses a documented stable synthetic key.
- Snapshot key uses exchange, market, data type and captured timestamp.
- Candle key uses exchange, market, interval and opened timestamp.
- Repeating the same batch changes neither stored logical row count nor audit meaning; the WriteSummary reports duplicates.

## Analysis Orchestration

1. AnalysisService takes an immutable input window and effective policy snapshot.
2. FeatureEngine calculates values and quality flags without I/O.
3. AnomalyDetector either returns no candidate or an explainable candidate.
4. A candidate is stored with algorithm and policy version before any LLM call.
5. ProviderRouter calls the primary LLM and bounded fallback sequence.
6. Validated evidence queries go to official notice and configured search adapters.
7. Evidence candidates pass URL, length, content hash and untrusted-text policy.
8. ReportPolicy composes fact, hypothesis, counter-evidence and disclaimer.
9. ReportService validates citations and appends immutable Markdown and JSON.
10. Failure at LLM or evidence stages produces an explicit degraded or inconclusive report rather than deleting the candidate.

### LLM Routing Rules

- A provider is callable only when its model and required secret or local endpoint validate at startup.
- Fallback attempts follow an ordered immutable snapshot and never loop.
- Timeout, 429, provider 5xx and invalid structured output are distinct result categories.
- Raw provider output is not shown to end users and is stored only when explicitly permitted and encrypted.
- The LLM may add judgement and hypotheses but cannot modify deterministic feature values or candidate score.

## Report Orchestration

- Each analysis job has a stable event ID and each generated report has a new immutable version ID.
- Citation validation occurs before persistence; every fact reference resolves to evidence stored for the event.
- Markdown and canonical JSON are rendered from the same ReportDraft.
- Export never regenerates content through an LLM; it returns the stored version.
- Compare operates on structured reports and reports differences in model, policy, judgement, evidence and limitations.

## Configuration Orchestration

1. SettingsLoader reads secret-bearing deployment configuration outside the database.
2. ConfigurationService returns only redacted status to the UI.
3. An admin submits a typed non-secret update with expected current version.
4. Authorization and validation run before a transaction begins.
5. Optimistic version check prevents lost updates.
6. The new snapshot and hash-linked audit event commit together.
7. Worker loads the new effective settings on its next safe cycle boundary.

## Query Orchestration

- QueryService enforces authorization, maximum time range, page size and allowed sort fields.
- Repository results become presentation-specific immutable view models.
- Streamlit formats Asia/Seoul timestamps and charts but does not calculate anomaly features.
- Empty, stale and partial data states remain distinct view states.
- Chart data always has a tabular text alternative.

## Job State Model

| Current state | Allowed transition | Trigger |
|---|---|---|
| pending | running | valid worker claims lease |
| running | succeeded | complete result committed |
| running | degraded | useful result with external dependency failure |
| running | retry_wait | retryable typed failure within attempt limit |
| running | failed | non-retryable failure or exhausted attempts |
| retry_wait | running | next attempt time reached and lease claimed |
| running | pending | expired lease recovery when no terminal commit exists |

Terminal states are succeeded, degraded and failed. Invalid transitions fail closed and create an audit event.

## Analysis Status Model

| Status | Meaning | Report requirement |
|---|---|---|
| normal | deterministic or contextual evidence does not support suspicion | score and rationale |
| suspicious | candidate and validated judgement support concern | evidence, counter-evidence and limitations |
| inconclusive | evidence or confidence is insufficient | unresolved questions and no causal claim |
| analysis_failed | LLM or processing failed after deterministic candidate | deterministic details and degraded reason |

## Failure Matrix

| Failure | Service behavior | User-visible state |
|---|---|---|
| Exchange 429 | honor Retry-After, bounded retry, isolate provider | rate-limited with next attempt |
| Exchange invalid schema | quarantine record, no partial domain object | data quality warning |
| Database write failure | rollback unit of work, keep job retryable if safe | storage degraded |
| Missing encryption key in production | fail startup readiness | configuration blocked |
| LLM timeout or invalid output | try next configured provider | fallback attempt history |
| All LLM providers fail | preserve deterministic candidate | analysis_failed report |
| Evidence search unavailable | use official or empty evidence set | degraded or inconclusive report |
| Citation mismatch | reject report commit | report validation failed |
| Worker lease expires | recover only if no terminal commit | recovered job status |

## Correlation and Audit

- Entry points create a correlation ID unless a validated one is provided by a trusted proxy.
- The same ID is attached to job, provider attempt, report version and structured log.
- User commands additionally carry OIDC subject as actor; scheduled jobs carry a service actor.
- Sensitive request fields are redacted before logging and audit hashing.
- Application components cannot delete audit events or operational logs.


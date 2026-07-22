# U-01 Domain Entities

## Modeling Conventions

- Entity identity is immutable.
- Domain timestamps are UTC-aware.
- Prices, quantities, ratios and confidence values use exact decimal semantics.
- Enumerations reject unknown values unless an explicit `unknown` member is documented.
- Provider raw payloads are not domain entities.
- Sensitive fields are marked for encrypted persistence but remain typed domain values in authorized memory.

## Identity and Configuration

### UserIdentity

| Field | Type and constraint |
|---|---|
| subject | non-empty bounded opaque string |
| email | validated normalized email when supplied by OIDC |
| groups | bounded immutable set of validated group names |
| authenticated_at | aware UTC time |
| provider | bounded OIDC provider identifier |

`UserIdentity` is session-derived and is not a local user account. Authorization maps identity attributes to actions.

### EffectiveSettings

| Field group | Contents |
|---|---|
| security | mode, auth requirement, allowed roles, encryption key identifier only |
| collection | watch policy, intervals, limits and retention |
| detection | window, weight, severity and candidate policies |
| providers | safe provider IDs, models, base URLs, timeout and fallback order |
| reporting | language, evidence interval and retention |

Secret values are composition inputs and are never fields of a persisted settings snapshot.

### ConfigurationSnapshot

| Field | Type and constraint |
|---|---|
| version | strictly increasing positive integer |
| effective_at | aware UTC time |
| changed_by | UserIdentity subject or service actor |
| public_values | validated non-secret settings map |
| content_hash | canonical content digest |

## Market Data Entities

### Market

| Field | Type and constraint |
|---|---|
| exchange | Upbit or Bithumb exchange identity |
| symbol | normalized uppercase quote-base symbol |
| quote_asset | validated asset token |
| base_asset | validated asset token |
| active | boolean |
| discovered_at | aware UTC time |
| provider_metadata | bounded non-secret metadata |

Identity is exchange plus symbol.

### Trade

| Field | Type and constraint |
|---|---|
| trade_key | stable natural key |
| exchange and market | must resolve to Market identity |
| provider_trade_id | optional bounded provider ID |
| occurred_at | aware UTC time |
| price | positive Decimal |
| quantity | positive Decimal |
| side | buy, sell or unknown with quality flag |
| source_precision | provider time precision |

Price, quantity and any raw normalized payload are encrypted at persistence.

### OrderBookLevel

| Field | Type and constraint |
|---|---|
| ask_price | positive Decimal |
| ask_quantity | non-negative Decimal |
| bid_price | positive Decimal |
| bid_quantity | non-negative Decimal |

### OrderBookSnapshot

| Field | Type and constraint |
|---|---|
| exchange and market | Market identity |
| captured_at | aware UTC time |
| levels | non-empty bounded ordered list of OrderBookLevel |
| total_ask and total_bid | non-negative Decimal when provided |
| quality | immutable quality flag set |

Identity is exchange, market and captured time.

### TickerSnapshot

| Field | Type and constraint |
|---|---|
| exchange and market | Market identity |
| captured_at | aware UTC time |
| last_price | positive Decimal |
| accumulated_volume | optional non-negative Decimal |
| change_rate | optional finite Decimal |
| quality | immutable quality flag set |

### Candle

| Field | Type and constraint |
|---|---|
| exchange and market | Market identity |
| interval | supported bounded duration |
| opened_at | aware UTC time aligned to interval |
| open, high, low, close | positive coherent Decimal values |
| volume | non-negative Decimal |

Identity is exchange, market, interval and opened time.

## Analysis Entities

### MarketWindow

| Field | Type and constraint |
|---|---|
| market identity | exchange and symbol |
| evaluation_at | aware UTC time |
| current interval | closed bounded time interval |
| baseline interval | preceding non-overlapping interval |
| observations | immutable validated collections |
| quality | freshness, missing and quarantine summaries |

### FeatureValue

| Field | Type and constraint |
|---|---|
| name | defined feature identifier |
| raw_value | optional finite Decimal |
| severity | optional Decimal from 0 through 1 |
| available | boolean |
| quality_flags | immutable bounded set |
| contribution | optional Decimal from 0 through 1 |

### FeatureVector

| Field | Type and constraint |
|---|---|
| feature_vector_id | immutable identifier |
| market and intervals | MarketWindow identity |
| features | exactly one entry per configured feature |
| available_weight | Decimal from 0 through 1 |
| algorithm_version | immutable version string |
| policy_hash | detection policy digest |

### AnomalyEvent

| Field | Type and constraint |
|---|---|
| event_id | immutable identifier |
| market and evaluation time | source identity |
| feature_vector_id | required relationship |
| score | Decimal from 0 through 1 |
| threshold | Decimal from 0 through 1 |
| candidate_severity | candidate or high |
| status | pending_analysis, normal, suspicious, inconclusive or analysis_failed |
| created_at | aware UTC time |

Anomaly status can append analysis outcomes but never mutates score or feature identity.

### Judgement

| Field | Type and constraint |
|---|---|
| judgement_id | immutable identifier |
| event_id | required relationship |
| proposed_status | normal, suspicious or inconclusive |
| confidence | Decimal from 0 through 1 |
| rationale | bounded text |
| hypotheses | bounded immutable list |
| counter_signals | bounded immutable list |
| evidence_queries | bounded immutable list |
| provider and model | configured identifiers |
| attempt_index | positive bounded integer |
| created_at | aware UTC time |

### Evidence

| Field | Type and constraint |
|---|---|
| evidence_id | immutable identifier |
| event_id | required relationship |
| source_class | exchange, issuer, regulator, primary, media or other |
| source_name and title | bounded text |
| canonical_url | validated HTTPS URL |
| published_at | optional aware UTC time |
| retrieved_at | aware UTC time |
| excerpt | bounded untrusted text, encrypted at persistence |
| content_hash | digest of normalized retrieved content |
| supports | support, counter or context |

### ReportDraft and AnalysisReport

| Field | Type and constraint |
|---|---|
| report_id and version_id | immutable identifiers |
| event_id | required relationship |
| status and confidence | final decision with optional confidence |
| facts | bounded statements with non-empty evidence ID sets |
| hypotheses | bounded explicitly unconfirmed statements |
| counter_evidence | bounded evidence references |
| limitations | non-empty bounded list |
| attribution | algorithm, policy, LLM provider, model and attempts |
| markdown and canonical JSON | equivalent encrypted persisted projections |
| created_at and actor | lineage fields |

## Operational Entities

### Job

| Field | Type and constraint |
|---|---|
| job_id | immutable identifier |
| idempotency_key | unique validated key |
| kind | discovery, collection, scan, analysis, reanalysis or retention |
| status | pending, running, retry_wait, succeeded, degraded or failed |
| attempt and maximum_attempts | bounded non-negative and positive integers |
| next_attempt_at | optional aware UTC time |
| lease_owner and lease_until | both present only for running job |
| command | validated encrypted command payload |
| result | optional encrypted terminal summary |
| correlation_id | bounded opaque ID |
| created_at and updated_at | aware UTC times |

### ProviderAttempt

| Field | Type and constraint |
|---|---|
| attempt_id and job_id | immutable relationship |
| provider and model | configured identifiers |
| started_at and finished_at | ordered aware UTC times |
| outcome | success, timeout, rate_limited, provider_error, invalid_response or disabled |
| retry_after | optional non-negative duration |
| redacted_detail | bounded safe diagnostic |

### DataQualityEvent

| Field | Type and constraint |
|---|---|
| quality_event_id | immutable identifier |
| exchange, market and data type | affected scope |
| occurred_at | aware UTC time |
| reason | known validation category |
| record_hash | digest, not raw invalid payload |
| correlation_id | collection lineage |

### AuditEvent

| Field | Type and constraint |
|---|---|
| audit_id | monotonically appended identity |
| actor, action and resource | bounded redacted context |
| before_hash and after_hash | optional state digests |
| result | succeeded or failed category |
| occurred_at | aware UTC time |
| correlation_id | operation lineage |
| previous_hash and event_hash | hash-chain fields |

## Relationships

| Parent | Relationship | Child |
|---|---|---|
| Market | one to many | Trade, OrderBookSnapshot, TickerSnapshot and Candle |
| MarketWindow | one to one | FeatureVector |
| FeatureVector | zero or one | AnomalyEvent candidate |
| AnomalyEvent | one to many | Judgement attempts |
| AnomalyEvent | one to many | Evidence |
| AnomalyEvent | one to many | AnalysisReport versions |
| Job | one to many | ProviderAttempt |
| ConfigurationSnapshot | one to many | jobs and reports through policy hash |
| AuditEvent | one predecessor | next AuditEvent through hash |

## Entity Lifecycle Constraints

- Market may become inactive but historical child records remain.
- Market data records are immutable except idempotent equal upsert semantics for candles.
- FeatureVector and AnomalyEvent deterministic values are immutable.
- Judgement, Evidence, AnalysisReport, ProviderAttempt and AuditEvent are append-only.
- Job alone has an explicit mutable state machine with optimistic or lease-based guards.
- Retention deletes eligible raw market records but not reports or audit records under their separate policy.

## Serialization and Persistence Classification

| Data class | Plain index fields | Encrypted fields |
|---|---|---|
| market data | exchange, symbol, time and natural-key hash | numeric payload and normalized detail |
| analysis | event ID, status, time and version | feature values, rationale and hypotheses |
| evidence | source class, URL hash and time | title where required, excerpt and content detail |
| report | report ID, event ID, version, status and time | Markdown and structured body |
| job | job ID, key hash, kind, status and timing | command and result payload |
| audit | identity, time, actor class and chain hashes | redacted before and after detail if persisted |

Encryption key material is never an entity field.

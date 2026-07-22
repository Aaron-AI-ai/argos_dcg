# Argos DCG Consolidated Application Design

## 1. Design Outcome

Argos DCG is a ports-and-adapters modular monolith with two process entry points: a Streamlit web process and an independent worker. Domain calculations are synchronous and side-effect free. Network I/O and multi-step application orchestration are asynchronous. Explicit composition roots bind protocols to production adapters or test fakes.

The design keeps all exchange access public and read-only. It separates deterministic anomaly scoring from LLM judgement and treats LLM and web evidence as untrusted data until strict validation succeeds.

## 2. Architectural Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Deployment shape | one codebase, web and worker processes | avoids Streamlit scheduler duplication while preserving local simplicity |
| Architecture | ports and adapters modular monolith | isolates changing providers and enables deterministic tests |
| Concurrency | sync domain and async I/O application layer | preserves pure calculations and meets multi-market collection target |
| Dependency injection | Protocol plus explicit composition root | visible, typed and lightweight |
| Durable work | SQLite job repository and lease | survives process restart without an external broker |
| Persistence security | context-bound encrypted payloads | satisfies at-rest protection with testable plaintext-leak controls |
| Provider handling | strict adapters and typed failures | prevents raw schema leakage and supports bounded fallback |
| Reporting | immutable Markdown and canonical JSON versions | supports review, export, comparison and reproduction |

## 3. Component Summary

- **Domain**: market models, Feature Engine, Anomaly Detector and Report Policy
- **Application**: Ingestion, Analysis, Report, Query, Configuration, Job and Health services
- **Ports**: Exchange, LLM, Evidence Search, repositories, Crypto, Audit and Logging
- **Adapters**: Upbit, Bithumb, seven LLM providers, official notice and web search, encrypted SQLite, Streamlit, worker and CLI
- **Entry points**: Streamlit web, worker and maintenance CLI, each with top-level safe error handling

Detailed component definitions are in `components.md`. High-level signatures are in `component-methods.md`.

## 4. Service Boundaries

### Ingestion Boundary

IngestionService owns public data discovery and one bounded collection cycle. Exchange adapters own endpoint schema and rate-limit interpretation. Repository adapters own encryption, natural-key deduplication and transaction persistence. A repeated provider batch is idempotent.

### Analysis Boundary

AnalysisService snapshots input and policy, invokes pure feature and detector components, stores the deterministic candidate, routes LLM judgement through bounded fallback, researches evidence and requests an immutable report version. Provider failures never erase deterministic analysis.

### Presentation Boundary

QueryService returns bounded immutable view models. Streamlit performs only authentication adaptation, command submission, formatting and rendering. It does not access provider clients or calculate business features.

### Security Boundary

OIDC identity becomes a typed UserIdentity and server-side AuthorizationPolicy evaluates actions. Secrets enter only at composition. External responses, model output and evidence are untrusted until schema and policy validation. Sensitive persisted fields cross the Crypto port inside the storage adapter.

## 5. Primary Methods

- ExchangeGateway provides public market, trade, orderbook, ticker, candle and notice retrieval.
- IngestionService provides discover, collect once and retention prune operations.
- FeatureEngine calculates a FeatureVector; AnomalyDetector returns an optional candidate.
- LLMGateway returns a validated JudgementResult; EvidenceSearchGateway returns bounded candidates.
- AnalysisService scans and analyzes; ReportService creates, reads, exports and compares immutable versions.
- QueryService produces dashboard, event and operations views.
- JobCoordinator enqueues, leases, heartbeats and finalizes durable jobs.
- ConfigurationService applies authorized versioned non-secret updates.
- AuditRepository appends and verifies a hash chain; no delete method exists.

All method signatures and input or output contracts are listed in `component-methods.md`.

## 6. Data and Control Flow

The normal path is public fetch, normalization, encrypted persistence, feature calculation, deterministic detection, LLM judgement, evidence research, report composition, immutable save and Streamlit review. LLM or evidence failure branches to a degraded report with explicit status.

The component graph, dependency matrix, forbidden dependencies, Mermaid diagrams and text alternatives are in `component-dependency.md`.

## 7. State and Transaction Boundaries

- Ingestion commits one validated provider batch per market and data type.
- A candidate commits before external AI analysis begins.
- Evidence and each report version append in explicit units of work.
- Configuration snapshot and its audit event commit together.
- Durable job claim and terminal transition are atomic and protected by worker lease.
- Report versions and audit events are immutable.
- Invalid state transitions, missing security settings and citation mismatches fail closed.

Detailed normal, degraded and failure orchestration is in `services.md`.

## 8. Confirmed Unit and Module Allocation

The architecture is one Unit of Work named **Argos DCG Application**. The following are logical Modules inside that Unit, not independently deployed services.

| Module | Components | Dependency |
|---|---|---|
| Foundation and Storage | C-01, C-04, C-09, C-11, C-15, C-16, C-17, C-21, bootstrap primitives | none |
| Market Ingestion | C-05, C-10 ingestion path, C-12, C-18, worker collection path | Foundation and Storage |
| Analysis Agent | C-02, C-03, C-06, C-07, C-13, C-14, C-19, C-20 | Foundation and Market Ingestion contracts |
| Web and Operations | C-08, C-09 UI path, C-10 command path, C-11, C-22, C-23 | all prior Modules |

The construction per-unit loop executes once and its designs cover all four Modules.

## 9. Requirements and Story Traceability

| Capability | Requirements | Stories | Components |
|---|---|---|---|
| Public market ingestion | FR-001 through FR-011 | US-03 through US-06 | C-01, C-05, C-10, C-12, C-15, C-18, C-21 |
| Explainable detection | FR-012 through FR-014 | US-09, US-10 | C-02, C-03, C-06 |
| Seven LLM providers | FR-015 through FR-017 | US-02, US-11 | C-06, C-13, C-19 |
| Evidence research | FR-018, FR-019 | US-12 | C-06, C-14, C-20 |
| Final report | FR-020 through FR-022 | US-13 through US-16 | C-04, C-06, C-07, C-15 |
| Streamlit and operations | FR-023 through FR-028 | US-01, US-07, US-08, US-17, US-18 | C-08 through C-11, C-17, C-22, C-23 |

## 10. Security Compliance

| Rule | 상태 | Application design evidence |
|---|---|---|
| SECURITY-01 | Compliant | Crypto port, encrypted repository boundary and TLS-only provider adapters |
| SECURITY-02 | Compliant | Web security boundary delegates access logs to required production intermediary |
| SECURITY-03 | Compliant | Audit and Logging port, correlation context and entry-point logging |
| SECURITY-04 | Compliant | Web composition requires the production TLS and security-header boundary |
| SECURITY-05 | Compliant | typed commands, bounded query, strict adapter schemas and parameterized repositories |
| SECURITY-06 | Compliant | public read-only Exchange port and role-scoped commands |
| SECURITY-07 | N/A | concrete network topology is deferred to selective Infrastructure Design |
| SECURITY-08 | Compliant | OIDC UserIdentity and server-side AuthorizationPolicy before commands |
| SECURITY-09 | Compliant | StartupValidator, safe error boundary and no sample or private exchange component |
| SECURITY-10 | Compliant | explicit quality automation boundary remains required in Code and Build stages |
| SECURITY-11 | Compliant | isolated security components, provider rate controls and prompt injection misuse boundary |
| SECURITY-12 | Compliant | external OIDC, no local password store and secret-only composition inputs |
| SECURITY-13 | Compliant | strict deserialization, context-bound encryption and hash-linked audit records |
| SECURITY-14 | Compliant | HealthService, append-only audit and structured operational events |
| SECURITY-15 | Compliant | typed external failures, rollback, degraded path and top-level safe exception handling |

There are no blocking security findings. SECURITY-07 is N/A until Infrastructure Design chooses a concrete local and production network topology.

## 11. PBT Compliance

Application Design is not an enforcement stage in the PBT extension table, so PBT-01 through PBT-10 are N/A for this stage. The design exposes pure FeatureEngine, Detector, ReportPolicy, encryption round-trip, repository idempotency, job state and audit-chain contracts so Functional Design can identify and classify properties under PBT-01.

## 12. Completeness Check

- Components have purpose, responsibility, interfaces and trust boundaries.
- High-level methods define input and output without prematurely fixing detailed business algorithms.
- Services define normal, retry, degraded and fail-closed orchestration.
- Dependencies flow inward and concrete provider adapters remain replaceable.
- Data flow diagrams have validated Mermaid syntax and text alternatives.
- All requirements and story capability groups map to at least one component.
- Security and testability constraints are represented as architecture boundaries rather than deferred notes.

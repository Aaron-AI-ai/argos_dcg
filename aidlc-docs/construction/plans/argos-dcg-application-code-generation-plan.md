# U-01 Argos DCG Application Code Generation Plan

This document is the single source of truth for Code Generation. Application code, tests, configuration and deployment examples are created in the workspace root. Only Markdown implementation summaries are created under `aidlc-docs/`.

## Part 1 Planning Checklist

- [x] Unit design, Functional Design, NFR Requirements, NFR Design and Infrastructure Design loaded
- [x] Unit story map and dependency direction loaded
- [x] Workspace root and greenfield single-unit layout confirmed
- [x] Owned entities, interfaces and service boundaries identified
- [x] Exact target paths and sequential implementation order defined
- [x] Security Baseline and PBT generation obligations mapped
- [x] Plan content validated
- [x] Plan approved through delegated AI-DLC decision authority

## Unit Context

- **Unit**: U-01 Argos DCG Application
- **Type**: greenfield single-unit modular monolith
- **Workspace root**: `/Users/koscom/workspace/argos_dcg`
- **Processes**: Streamlit web, independent worker and maintenance CLI
- **Internal order**: M-01 Foundation and Storage, M-02 Market Ingestion, M-03 Analysis Agent, M-04 Web and Operations
- **Project-unit dependencies**: none
- **External systems**: Upbit, Bithumb, OpenAI, OpenRouter, Ollama, vLLM, Anthropic, xAI, Gemini, optional Tavily and OIDC

## Owned Data

The Unit owns Market, Trade, TickerSnapshot, OrderBookSnapshot, Candle, FeatureVector, AnomalyEvent, Judgement, Evidence, AnalysisReport, Job, ProviderAttempt, ConfigurationSnapshot, DataQualityEvent and AuditEvent persistence. Protected payload fields are AES-GCM encrypted; query identity, time, status, hashes and lineage remain indexable.

## Interface Contracts

- `ports/exchanges.py`: public read-only discovery, trades, ticker, orderbook, candles and notices only.
- `ports/llm.py`: bounded `JudgementRequest` to strict common `Judgement`.
- `ports/evidence.py`: bounded search query to untrusted evidence candidates.
- `ports/repositories.py`: storage, job lease, immutable report and audit contracts.
- Domain has no Streamlit, HTTP, SQLite, environment or filesystem import.
- UI calls application services and does not access provider or SQLite adapters.

## Sequential Generation Plan

- [x] **Step 1 - Project structure and reproducible environment**
  - Create `.python-version`, `pyproject.toml`, `.gitignore`, `.env.example`, package initializers and public `config/default.toml`.
  - Configure Python 3.13, Hatchling, runtime dependencies, test tooling, Ruff, strict mypy, pytest, coverage and Hypothesis.
  - Target paths: workspace root, `src/argos_dcg/`, `tests/`, `config/`.

- [x] **Step 2 - Domain models and validation primitives**
  - Create immutable Pydantic domain schemas, enums, aware-UTC and Decimal validators, identifiers, query bounds and typed error categories.
  - Target paths: `src/argos_dcg/domain/models.py`, `src/argos_dcg/domain/errors.py`, `src/argos_dcg/domain/validation.py`.
  - Covers BR-003 through BR-019 and model foundations for all stories.

- [x] **Step 3 - Pure business logic and report rendering**
  - Implement time windows, robust statistics, seven features, severity mapping, available-weight normalization, candidate threshold, final decision policy, URL canonicalization, citation validation and common Markdown/canonical JSON rendering.
  - Target paths: `src/argos_dcg/domain/analytics.py`, `src/argos_dcg/domain/reporting.py`.
  - Primary stories: US-09, US-10, US-13 and US-14.

- [x] **Step 4 - Ports, resilience and application contracts**
  - Define repository, exchange, LLM, evidence, clock and audit Protocols plus bounded retry, full-jitter, circuit-breaker and provider bulkhead utilities.
  - Target paths: `src/argos_dcg/ports/`, `src/argos_dcg/application/contracts.py`, `src/argos_dcg/application/resilience.py`.

- [x] **Step 5 - Settings, authorization, encryption and observability**
  - Implement pydantic-settings loading, explicit development/production startup assessment, provider endpoint allowlist, AES-GCM envelope, deny-by-default roles, structural redaction, correlation IDs and JSON logging.
  - Target paths: `src/argos_dcg/settings.py`, `src/argos_dcg/security/`, `src/argos_dcg/observability/`.
  - Primary stories: US-01, US-02, US-06, US-17 and US-18.

- [x] **Step 6 - SQLite schema, migration and repository adapter**
  - Create monotonic schema migration, WAL configuration, parameterized bounded queries, encrypted payload codec, idempotent market writes, immutable event/report writes, job lease transitions, configuration versions, hash-linked audit and backup operation.
  - Target paths: `src/argos_dcg/adapters/storage/migrations.py`, `sqlite.py`, `schema/001_initial.sql`.
  - Primary stories: US-06 and US-17.

- [x] **Step 7 - Foundation unit and property tests**
  - Add examples and Hypothesis properties for model/cipher round trips, validation bounds, authorization denial, audit induction, repository deduplication, job state machine and configuration optimistic versioning.
  - Target paths: `tests/unit/test_models.py`, `test_security.py`, `tests/property/test_foundation_properties.py`, `tests/integration/test_sqlite_repository.py`.

- [x] **Step 8 - Upbit and Bithumb adapters and ingestion service**
  - Implement verified public REST endpoints, strict response normalization, rate metadata, discovery, trades, ticker, orderbook, candles and official notice fallback where supported.
  - Implement bounded collection, data-quality isolation, idempotent persist and retention commands.
  - Target paths: `src/argos_dcg/adapters/exchanges/`, `src/argos_dcg/application/ingestion.py`.
  - Primary stories: US-03, US-04 and US-05.

- [x] **Step 9 - Exchange contract and ingestion tests**
  - Add offline MockTransport fixtures for both exchanges, invalid-schema and 429 cases, public-only interface assertions, normalization invariants and repeated-batch idempotency.
  - Target paths: `tests/fixtures/exchanges/`, `tests/contract/test_exchange_adapters.py`, `tests/unit/test_ingestion.py`, `tests/property/test_ingestion_properties.py`.

- [x] **Step 10 - Seven LLM adapters and fallback router**
  - Implement OpenAI Responses, OpenRouter Chat Completions, Ollama chat, vLLM Chat Completions, Anthropic Messages, xAI Responses and Gemini generateContent wire mappings.
  - Enforce model and endpoint policy, bounded prompts, strict judgement parsing, safe usage metadata, typed failure and finite ordered fallback.
  - Target paths: `src/argos_dcg/adapters/llm/`, `src/argos_dcg/application/provider_router.py`.
  - Primary story: US-11.

- [x] **Step 11 - Evidence adapters and trust boundary**
  - Implement official-notice composition, optional Tavily REST and Null degraded adapters with canonical HTTPS URLs, result and excerpt bounds, deduplication and untrusted-content marking.
  - Target paths: `src/argos_dcg/adapters/evidence/`, `src/argos_dcg/application/evidence.py`.
  - Primary story: US-12.

- [x] **Step 12 - Analysis and report application services**
  - Implement deterministic scan, candidate persistence, LLM judgement, evidence research, final status, degraded path, report version append, authorized get/list/export/compare and no-regeneration export.
  - Target paths: `src/argos_dcg/application/analysis.py`, `reporting.py`.
  - Primary stories: US-09, US-10, US-13 and US-14.

- [x] **Step 13 - LLM, evidence, analysis and report tests**
  - Add seven-provider request/response fixtures, fallback failure matrix, prompt-injection regression, scoring oracle/monotonicity properties, URL idempotence, report round-trip, citation integrity and normal/degraded pipeline integration tests.
  - Target paths: `tests/fixtures/providers/`, `tests/contract/test_llm_adapters.py`, `test_evidence_adapters.py`, `tests/unit/test_analytics.py`, `test_reporting.py`, `tests/property/test_analysis_properties.py`, `tests/integration/test_analysis_pipeline.py`.

- [x] **Step 14 - Configuration, jobs, queries and health services**
  - Implement authorized non-secret configuration updates, durable enqueue and lease coordinator, bounded dashboard/event/report/operations projections and safe readiness/provider status.
  - Target paths: `src/argos_dcg/application/configuration.py`, `jobs.py`, `queries.py`, `health.py`.
  - Primary stories: US-02, US-07, US-08, US-15, US-16 and US-18.

- [x] **Step 15 - Composition roots, worker and maintenance CLI**
  - Wire real adapters from validated settings, implement independent monotonic worker loop, due-job scheduling, heartbeat, safe top-level error handling, migration, audit verify, backup and health commands.
  - Target paths: `src/argos_dcg/bootstrap/`, `src/argos_dcg/worker/`, `src/argos_dcg/cli/`.
  - Primary stories: US-04, US-05, US-16, US-17 and US-18.

- [x] **Step 16 - Streamlit frontend**
  - Build Korean Dashboard, Events, Reports, Operations and Settings views with OIDC gate, role policy, safe status, bounded filters, chart table alternatives, immutable report export and job-based reanalysis.
  - Stable widget keys serve as Streamlit automation identifiers because Streamlit does not expose arbitrary `data-testid` attributes for native widgets.
  - Target paths: `src/argos_dcg/ui/app.py`, `src/argos_dcg/ui/views.py`, root `streamlit_app.py`, `.streamlit/config.toml`.
  - Primary stories: US-01, US-02, US-07, US-08, US-15, US-16 and US-18.

- [x] **Step 17 - Web, worker and operations tests**
  - Add AppTest navigation and safe-render tests, auth policy service tests, configuration conflict, reanalysis idempotency, worker recovery, readiness and secret-canary log/UI tests.
  - Target paths: `tests/ui/test_app.py`, `tests/unit/test_application_services.py`, `tests/integration/test_worker.py`.

- [x] **Step 18 - Deployment and operations artifacts**
  - Create secret-free Caddy, systemd web/worker/backup examples and deployment environment template matching the approved Infrastructure Design.
  - Target paths: `deploy/Caddyfile.example`, `deploy/systemd/`, `config/production.toml.example`.

- [x] **Step 19 - Documentation and layer summaries**
  - Create `README.md` with install, providers, web, worker, security, backup, maintenance and troubleshooting.
  - Create business logic, API/provider adapter, repository, frontend and generation summaries as Markdown only under `aidlc-docs/construction/argos-dcg-application/code/`.

- [x] **Step 20 - Generation completeness and traceability verification**
  - Resolve and commit `uv.lock`, check that every planned file exists, no application code is under `aidlc-docs/`, all 18 stories are marked complete, no private exchange method exists and no plan checkbox remains open.
  - Defer full suite execution, coverage, lint, typing, vulnerability scan and SBOM evidence to Build and Test.
  - [x] Renew long-running job and worker heartbeat; verify production OIDC secret-file presence.
  - [x] Persist collection and LLM attempt status and expose safe operations projections.
  - [x] Apply configured provider fallback order and record reanalysis configuration snapshot.
  - [x] Add dashboard market metrics and event raw-data/quality drill-down.
  - [x] Add bounded report search and complete report-version comparison.
  - [x] Extend automated tests for the remediated acceptance paths.
  - [x] Complete lock, file, layer, public-only API and story traceability checks.

## Story Completion Tracking

- [x] US-01 authenticated access and role enforcement
- [x] US-02 provider configuration and fallback status
- [x] US-03 watched markets and schedule policy
- [x] US-04 independent periodic public collection
- [x] US-05 isolated failures and data quality
- [x] US-06 encrypted persistence and retention
- [x] US-07 comparative dashboard and table alternative
- [x] US-08 health, freshness and provider operations
- [x] US-09 explainable anomaly scoring
- [x] US-10 event detail and data quality lineage
- [x] US-11 seven LLM providers and fallback
- [x] US-12 evidence research and trust boundary
- [x] US-13 reproducible citation-bound report
- [x] US-14 degraded and inconclusive report
- [x] US-15 report history, comparison and export
- [x] US-16 idempotent reanalysis
- [x] US-17 tamper-evident audit
- [x] US-18 startup validation and safe health

## PBT Generation Mapping

| Rule | Planned evidence |
|---|---|
| PBT-01 | approved Functional Design inventory |
| PBT-02 | model, cipher and report round-trip tests |
| PBT-03 | numeric, ordering and window invariants |
| PBT-04 | symbol/URL and persistence idempotency properties |
| PBT-05 | detector weighted-reference oracle |
| PBT-06 | job lease and configuration-version state-machine models |
| PBT-07 | reusable bounded strategies under `tests/property/strategies.py` |
| PBT-08 | normal Hypothesis shrinking and documented seed reproduction |
| PBT-09 | Hypothesis integrated with pytest |
| PBT-10 | example tests paired with critical properties |

## Security Generation Mapping

Security work is embedded in Steps 2, 4 through 7, 9 through 18. Blocking acceptance includes AES-GCM context binding, verified TLS, endpoint allowlists, public-only exchange ports, OIDC authorization, fail-closed production readiness, secret redaction, hash-linked audit, resource bounds, locked dependencies and safe top-level failure behavior.

## Approval

- **Plan Status**: Approved through delegated AI-DLC decision authority
- **Total Generation Steps**: 20
- **Story Scope**: US-01 through US-18
- **Next Action**: Code Generation completion review, then Build and Test

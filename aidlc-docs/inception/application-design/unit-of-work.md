# Unit of Work Definition

## U-01 Argos DCG Application

- **Type**: Greenfield single-unit modular monolith
- **Deployment Model**: One versioned Python package with separate Streamlit web and worker processes
- **Primary Goal**: Collect and visualize public digital-asset market data, detect explainable anomalies, investigate supporting evidence through selectable AI providers, and persist reviewable Korean reports
- **Story Coverage**: US-01 through US-18
- **Component Coverage**: C-01 through C-23
- **Construction Loop**: Functional Design, NFR Requirements, NFR Design, Infrastructure Design and Code Generation execute once for U-01

## Unit Responsibilities

1. Load and validate secret and non-secret configuration without persisting secret material.
2. Model, encrypt, store, query and retain market, analysis, evidence, report, job and audit data.
3. Collect only public read-only Upbit and Bithumb market data with rate and failure controls.
4. Calculate deterministic features and explainable anomaly candidates.
5. Route structured judgement across OpenRouter, Ollama, vLLM, OpenAI, Anthropic, xAI and Gemini.
6. Research official notices and configured web sources through an untrusted evidence boundary.
7. Generate immutable Markdown and JSON reports with citation integrity and degraded modes.
8. Provide protected Streamlit dashboards, configuration, health, report review and audit views.
9. Run a durable independent worker with idempotent collection and reanalysis jobs.
10. Provide complete automated unit, property, contract, integration and Streamlit UI tests.

## Unit Exclusions

- Private exchange account, asset, order, deposit and withdrawal APIs
- Automatic order creation, cancellation or trading
- Public sign-up, billing or multi-tenant data isolation
- Independently deployed microservices or mandatory external message broker
- Production deployment execution in the placeholder Operations phase

## Logical Modules

### M-01 Foundation and Storage

- **Purpose**: Stable domain and security base for all other Modules
- **Responsibilities**: settings, identity and authorization types, domain models, repository protocols, encryption, SQLite migrations, structured logging, audit chain, health primitives
- **Source Areas**: `domain/`, `ports/repositories.py`, `adapters/storage/`, `security/`, `observability/`, shared bootstrap
- **Primary Stories**: US-06, US-17
- **Exports**: immutable models, repository Protocols, UnitOfWork, Cipher, Audit, clock and settings contracts

### M-02 Market Ingestion

- **Purpose**: Reliable normalization and periodic persistence of public market data
- **Responsibilities**: exchange Protocol, Upbit and Bithumb adapters, provider metadata, rate limit and retry, data quality, discovery, collection, retention and worker ingestion jobs
- **Source Areas**: `ports/exchanges.py`, `adapters/exchanges/`, `application/ingestion/`, `worker/`
- **Primary Stories**: US-03, US-04, US-05
- **Exports**: normalized stored market data, CollectionResult and provider health

### M-03 Analysis Agent

- **Purpose**: Explainable detection, AI judgement, evidence research and reporting
- **Responsibilities**: feature engine, detector, LLM Protocol and seven provider adapters, evidence Protocol and adapters, fallback routing, report policy, rendering and immutable versions
- **Source Areas**: `domain/analytics/`, `ports/llm.py`, `ports/evidence.py`, `adapters/llm/`, `adapters/evidence/`, `application/analysis/`, `application/reporting/`
- **Primary Stories**: US-09, US-10, US-11, US-12, US-13, US-14
- **Exports**: event detail, judgement, evidence and versioned report contracts

### M-04 Web and Operations

- **Purpose**: Protected user experience and safe process operation
- **Responsibilities**: Streamlit OIDC adapter, role checks, dashboard, configuration status, manual job command, report history and export, health, startup validation, composition roots and CLI
- **Source Areas**: `ui/`, `application/query/`, `application/configuration/`, `application/jobs/`, `bootstrap/`, `cli/`
- **Primary Stories**: US-01, US-02, US-07, US-08, US-15, US-16, US-18
- **Exports**: web and worker entry points, safe view models and operational commands

## Entry Points

| Entry point | Process | Allowed responsibility |
|---|---|---|
| Streamlit app | Web | OIDC adaptation, query, command submission and rendering; no scheduler |
| Worker CLI | Worker | schedule, job lease, ingestion, analysis, heartbeat and retention |
| Maintenance CLI | Administrative local process | migration, audit verification, configuration check and safe maintenance |

## Greenfield Code Organization

Application code and project configuration live at the workspace root, never under `aidlc-docs/`.

| Root path | Purpose |
|---|---|
| `pyproject.toml` | Python 3.13 metadata, exact direct dependency policy, scripts and tool configuration |
| `uv.lock` | fully resolved dependency lock |
| `.python-version` | Python 3.13 selection |
| `src/argos_dcg/` | installable application package |
| `src/argos_dcg/domain/` | immutable domain models and pure policies |
| `src/argos_dcg/application/` | use cases and orchestration |
| `src/argos_dcg/ports/` | provider and repository Protocols |
| `src/argos_dcg/adapters/` | SQLite, exchange, LLM and evidence adapters |
| `src/argos_dcg/security/` | authorization, encryption boundary and redaction |
| `src/argos_dcg/observability/` | structured logging, correlation and health primitives |
| `src/argos_dcg/ui/` | Streamlit entry and pages |
| `src/argos_dcg/worker/` | worker entry and scheduling loop |
| `src/argos_dcg/bootstrap/` | explicit composition roots |
| `src/argos_dcg/cli/` | maintenance command entry |
| `tests/unit/` | domain and service example tests |
| `tests/property/` | Hypothesis properties and reusable strategies |
| `tests/contract/` | exchange, LLM and evidence adapter contracts |
| `tests/integration/` | encrypted repository and application pipeline |
| `tests/ui/` | Streamlit AppTest |
| `config/` | public policy templates and deployment examples without secrets |
| `README.md` | install, run, provider, security, test and troubleshooting guide |

## Unit Readiness Criteria

- All four Module boundaries and allowed dependencies are documented.
- Every story has exactly one primary Module and remains assigned to U-01.
- Interfaces needed by downstream Modules are defined before implementation.
- Infrastructure Design can map storage, process, TLS, OIDC and logging requirements without changing Unit boundaries.
- Code Generation can produce all application code under workspace-root `src/`, `tests/` and `config/`.

## Extension Compliance

- **Security Baseline**: Compliant. The Unit includes explicit security, storage, web boundary, logging, auditing and fail-safe ownership; no applicable rule is omitted.
- **PBT**: Compliant for planning. Pure and stateful property targets are allocated to Modules and will be classified in Functional Design.


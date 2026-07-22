# Unit of Work Story Map

## Assignment Rule

Every story is assigned to U-01 Argos DCG Application. Each story also has exactly one primary logical Module for implementation ownership and may list secondary collaborators for cross-cutting contracts.

## Story Assignment

| Story | Primary Module | Secondary Collaborators | User outcome |
|---|---|---|---|
| US-01 | M-04 Web and Operations | M-01 security identity | OIDC login and role enforcement |
| US-02 | M-04 Web and Operations | M-03 LLM provider contracts, M-01 secret status | safe provider and fallback management |
| US-03 | M-02 Market Ingestion | M-04 configuration UI, M-01 validation | watchlist and collection policy |
| US-04 | M-02 Market Ingestion | M-01 repository and job contracts | independent periodic public collection |
| US-05 | M-02 Market Ingestion | M-01 audit and health, M-04 status view | failure and data quality isolation |
| US-06 | M-01 Foundation and Storage | M-02 retention command | encrypted persistence and retention |
| US-07 | M-04 Web and Operations | M-01 query storage, M-02 data | comparative time-series dashboard |
| US-08 | M-04 Web and Operations | M-01 health, M-02 and M-03 provider status | operations and freshness state |
| US-09 | M-03 Analysis Agent | M-01 domain and time-series repository | explainable anomaly contributions |
| US-10 | M-03 Analysis Agent | M-04 event detail view, M-02 quality data | raw data and quality drill-down |
| US-11 | M-03 Analysis Agent | M-01 settings and audit | seven LLM providers and fallback |
| US-12 | M-03 Analysis Agent | M-02 official notices, M-01 repository | evidence research and trust boundary |
| US-13 | M-03 Analysis Agent | M-01 report repository, M-04 report view | reproducible final report |
| US-14 | M-03 Analysis Agent | M-04 degraded status view | degraded and inconclusive report |
| US-15 | M-04 Web and Operations | M-03 report service, M-01 authorization | report history, compare and export |
| US-16 | M-04 Web and Operations | M-03 analysis command, M-01 job and audit | safe idempotent reanalysis |
| US-17 | M-01 Foundation and Storage | M-04 audit view, all command services | tamper-evident audit trail |
| US-18 | M-04 Web and Operations | M-01 startup and health, all quality gates | startup validation and safe health |

## Coverage Count

| Module | Primary story count | Story IDs |
|---|---:|---|
| M-01 Foundation and Storage | 2 | US-06, US-17 |
| M-02 Market Ingestion | 3 | US-03, US-04, US-05 |
| M-03 Analysis Agent | 6 | US-09, US-10, US-11, US-12, US-13, US-14 |
| M-04 Web and Operations | 7 | US-01, US-02, US-07, US-08, US-15, US-16, US-18 |
| U-01 total | 18 | US-01 through US-18 |

## User Journey to Module Map

| Journey | Primary Modules | Integration emphasis |
|---|---|---|
| Access and Configuration | M-04, M-01 | OIDC identity, server-side role, safe settings |
| Collection and Retention | M-02, M-01 | public adapter, encryption, idempotency and quality |
| Monitoring Dashboard | M-04, M-02 | bounded view model, freshness and accessible chart alternative |
| Detection and Investigation | M-03, M-02, M-01 | normalized lineage, pure features, provider contracts |
| Reporting and Review | M-03, M-04, M-01 | citation integrity, immutable versions and authorization |
| Security and Operations | M-01, M-04 | fail-closed startup, audit chain and quality gates |

## Requirements Coverage by Module

- **M-01**: FR-008 through FR-011 and security, storage, time, audit, testing NFRs
- **M-02**: FR-001 through FR-009 plus collection performance and reliability NFRs
- **M-03**: FR-012 through FR-022 plus reproducibility, provider, evidence and report NFRs
- **M-04**: FR-023 through FR-028 plus authentication, web security, usability, health and operations NFRs

## Coverage Validation

- US-01 through US-18 each appear exactly once as a primary assignment.
- All stories remain within U-01, matching the modular-monolith Unit definition.
- Cross-cutting dependencies are explicit secondary collaborators, not duplicate ownership.
- Every persona has a primary path through at least two Modules.
- Normal, degraded, security, data quality and audit stories remain represented.

## Extension Compliance

- **Security Baseline**: Compliant. Security ownership is primarily M-01 and M-04, with provider boundary responsibilities in M-02 and M-03. No rule is left without a Module owner.
- **PBT**: Compliant for planning. Round-trip and state properties map to M-01, ingestion invariants to M-02, scoring and report properties to M-03, configuration and job-command properties to M-04.

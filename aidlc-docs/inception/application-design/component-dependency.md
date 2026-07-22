# Component Dependencies and Data Flow

## Dependency Principles

1. Domain components have no dependencies on application, adapters, frameworks or persistence.
2. Application components depend on domain types and port protocols.
3. Adapters depend inward on ports and domain types; inward layers never import concrete adapters.
4. Streamlit and worker entry points resolve dependencies only through the composition root.
5. Provider-to-provider communication is forbidden; orchestration occurs in application services.
6. Encryption occurs at the persistence boundary and authorization occurs before application commands.

## Dependency Diagram

```mermaid
flowchart LR
    UI["Streamlit UI"]
    BOOT["Composition Root"]
    QUERY["Query Service"]
    CONFIG["Configuration Service"]
    JOB["Job Coordinator"]
    INGEST["Ingestion Service"]
    ANALYZE["Analysis Service"]
    REPORT["Report Service"]
    EXCHANGE["Exchange Port"]
    LLM["LLM Port"]
    SEARCH["Evidence Search Port"]
    REPO["Repository Ports"]
    CRYPTO["Crypto Port"]
    AUDIT["Audit and Logging"]
    EXTEX["Upbit and Bithumb"]
    EXTLLM["LLM Providers"]
    EXTWEB["Notice and Web Sources"]
    BOOT --> UI
    BOOT --> JOB
    UI --> QUERY
    UI --> CONFIG
    UI --> JOB
    QUERY --> REPO
    CONFIG --> REPO
    CONFIG --> AUDIT
    JOB --> INGEST
    JOB --> ANALYZE
    INGEST --> EXCHANGE
    INGEST --> REPO
    INGEST --> AUDIT
    ANALYZE --> REPO
    ANALYZE --> LLM
    ANALYZE --> SEARCH
    ANALYZE --> REPORT
    ANALYZE --> AUDIT
    REPORT --> REPO
    REPO --> CRYPTO
    EXCHANGE --> EXTEX
    LLM --> EXTLLM
    SEARCH --> EXTWEB

    style UI fill:#BBDEFB,stroke:#1565C0,color:#000
    style BOOT fill:#BBDEFB,stroke:#1565C0,color:#000
    style INGEST fill:#C8E6C9,stroke:#2E7D32,color:#000
    style ANALYZE fill:#C8E6C9,stroke:#2E7D32,color:#000
    style REPORT fill:#C8E6C9,stroke:#2E7D32,color:#000
    style EXTEX fill:#FFF59D,stroke:#F57F17,color:#000
    style EXTLLM fill:#FFF59D,stroke:#F57F17,color:#000
    style EXTWEB fill:#FFF59D,stroke:#F57F17,color:#000
    linkStyle default stroke:#333,stroke-width:2px
```

### Dependency Diagram Text Alternative

- Composition Root builds Streamlit UI and Job Coordinator.
- Streamlit calls Query, Configuration and Job services only.
- Job Coordinator runs Ingestion and Analysis services.
- Ingestion calls Exchange, Repository and Audit ports.
- Analysis calls Repository, LLM, Evidence Search, Report and Audit ports.
- Repository adapters call the Crypto port before sensitive persistence.
- Exchange, LLM and Search ports connect to their respective external systems through adapters.

## End-to-End Data Flow

```mermaid
flowchart LR
    FETCH["Fetch Public Market Data"]
    NORMALIZE["Normalize and Validate"]
    STORE["Encrypt and Store"]
    FEATURE["Calculate Features"]
    DETECT["Detect Candidate"]
    JUDGE["LLM Judgement"]
    RESEARCH["Evidence Research"]
    BUILD["Build Report"]
    SAVE["Save Immutable Version"]
    VIEW["Review in Streamlit"]
    FETCH --> NORMALIZE
    NORMALIZE --> STORE
    STORE --> FEATURE
    FEATURE --> DETECT
    DETECT --> JUDGE
    JUDGE --> RESEARCH
    RESEARCH --> BUILD
    BUILD --> SAVE
    SAVE --> VIEW

    style FETCH fill:#FFF59D,stroke:#F57F17,color:#000
    style NORMALIZE fill:#C8E6C9,stroke:#2E7D32,color:#000
    style STORE fill:#C8E6C9,stroke:#2E7D32,color:#000
    style FEATURE fill:#C8E6C9,stroke:#2E7D32,color:#000
    style DETECT fill:#C8E6C9,stroke:#2E7D32,color:#000
    style JUDGE fill:#FFF59D,stroke:#F57F17,color:#000
    style RESEARCH fill:#FFF59D,stroke:#F57F17,color:#000
    style BUILD fill:#C8E6C9,stroke:#2E7D32,color:#000
    style SAVE fill:#C8E6C9,stroke:#2E7D32,color:#000
    style VIEW fill:#BBDEFB,stroke:#1565C0,color:#000
    linkStyle default stroke:#333,stroke-width:2px
```

### Data Flow Text Alternative

Public market data is fetched, normalized and validated, encrypted and stored, converted to features, scored for a candidate, judged by the configured LLM, enriched with evidence, composed into a report, stored as an immutable version and reviewed in Streamlit. At the LLM or evidence stages, failure takes an explicit degraded branch to report composition instead of dropping the event.

## Direct Dependency Matrix

| Consumer | Domain | Repository | Exchange | LLM | Search | Crypto | Audit |
|---|---|---|---|---|---|---|---|
| Streamlit UI | View models | No | No | No | No | No | No |
| Query Service | Yes | Yes | No | No | No | No | No |
| Configuration Service | Yes | Yes | No | No | No | No | Yes |
| Job Coordinator | Yes | Yes | No | No | No | No | Yes |
| Ingestion Service | Yes | Yes | Yes | No | No | No | Yes |
| Analysis Service | Yes | Yes | No | Yes | Yes | No | Yes |
| Report Service | Yes | Yes | No | No | No | No | Yes |
| SQLite Adapter | Yes | Port implementation | No | No | No | Yes | No |

## Forbidden Dependencies

- Domain to `streamlit`, `httpx`, `sqlite3`, environment or filesystem
- Application services to Upbit, Bithumb or specific LLM adapter classes
- Streamlit UI directly to SQLite, exchange HTTP or LLM HTTP
- Provider adapters to Streamlit session state or application repositories
- Evidence content to system instruction or executable command
- Repository adapter to logging secrets or returning raw ciphertext keys
- Any component to private exchange order, account, deposit or withdrawal endpoints

## Composition Root Variants

### Production-like Web Process

- Builds SettingsLoader, AuthorizationPolicy, read-only repositories, QueryService, ConfigurationService, Job command service and Streamlit adapter.
- Does not start a scheduler or collection loop.

### Worker Process

- Builds SettingsLoader, repositories, cipher, exchange adapters, LLM adapters, evidence adapters, application services and JobCoordinator.
- Holds worker lease identity and emits heartbeat.

### Test Composition

- Replaces clock, provider ports, repository and cipher with deterministic fakes or in-memory implementations.
- Uses HTTP mock transports for adapter contract tests.
- Keeps the same application services and domain components used in production composition.


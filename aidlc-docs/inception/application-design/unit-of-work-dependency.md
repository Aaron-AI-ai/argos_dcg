# Unit of Work Dependencies

## Unit-Level Dependency

U-01 Argos DCG Application is the only Unit of Work. It has no external project Unit dependency. All provider systems are adapters behind ports rather than peer Units.

## Module Dependency Diagram

```mermaid
flowchart LR
    FOUNDATION["Foundation and Storage"]
    INGESTION["Market Ingestion"]
    ANALYSIS["Analysis Agent"]
    WEBOPS["Web and Operations"]
    FOUNDATION --> INGESTION
    FOUNDATION --> ANALYSIS
    INGESTION --> ANALYSIS
    FOUNDATION --> WEBOPS
    INGESTION --> WEBOPS
    ANALYSIS --> WEBOPS

    style FOUNDATION fill:#BBDEFB,stroke:#1565C0,color:#000
    style INGESTION fill:#C8E6C9,stroke:#2E7D32,color:#000
    style ANALYSIS fill:#FFF59D,stroke:#F57F17,color:#000
    style WEBOPS fill:#CE93D8,stroke:#6A1B9A,color:#000
    linkStyle default stroke:#333,stroke-width:2px
```

### Text Alternative

Foundation and Storage is the base Module. Market Ingestion depends on Foundation. Analysis Agent depends on Foundation and normalized data from Market Ingestion. Web and Operations depends on the public application contracts of all three preceding Modules. Dependencies never point back from Foundation or provider adapters toward the UI.

## Module Dependency Matrix

| Consumer Module | Foundation and Storage | Market Ingestion | Analysis Agent | Web and Operations |
|---|---|---|---|---|
| Foundation and Storage | self | No | No | No |
| Market Ingestion | models, repositories, security, audit | self | No | No |
| Analysis Agent | models, repositories, jobs, security | normalized time-series contract | self | No |
| Web and Operations | identity, repositories, health | status and market views | event, evidence and report services | self |

## Contract Dependencies

| Contract | Owner | Consumers | Stability requirement |
|---|---|---|---|
| Market and time-series domain models | M-01 | M-02, M-03, M-04 | versioned and backward-compatible within DB migration |
| Repository Protocols and UnitOfWork | M-01 | M-02, M-03, M-04 | parameterized, bounded and transaction-safe |
| Encryption envelope and audit event | M-01 | all Modules | fail closed and immutable |
| CollectionResult and provider health | M-02 | M-03, M-04 | typed partial and degraded status |
| FeatureVector and AnomalyEvent | M-03 | M-04 | algorithm and policy version required |
| Judgement, Evidence and Report schemas | M-03 | M-04 | strict schema and citation identity |
| UserIdentity and authorization action | M-01 | M-04 and actor-bearing commands | deny by default |

## Implementation Critical Path

1. M-01 domain and port contracts
2. M-01 encrypted repository, migration, audit and test fakes
3. M-02 exchange adapters and ingestion application service
4. M-03 pure analytics, provider adapters and report pipeline
5. M-04 query, command, Streamlit, worker and bootstrap integration
6. Full Unit build, integration, UI, security and performance verification

## Integration Checkpoints

- **Checkpoint A**: M-01 model serialization, encryption, repository, job state and audit property tests
- **Checkpoint B**: Upbit and Bithumb fixture contracts plus ingestion idempotency
- **Checkpoint C**: feature and detector properties plus all LLM adapter response contracts
- **Checkpoint D**: evidence and report citation end-to-end normal and degraded paths
- **Checkpoint E**: Streamlit AppTest, worker lease, OIDC policy, startup readiness and full smoke

## Boundary Validation

- No dependency cycle exists in the Module graph.
- M-02 and M-03 use M-01 ports rather than concrete SQLite classes.
- M-03 consumes normalized domain data rather than exchange raw dictionaries.
- M-04 uses application services and view models rather than provider adapters.
- U-01 uses external exchanges, LLMs, OIDC and search as systems, not internal Units.

## Infrastructure Stage Applicability

- M-01 requires storage encryption, migration and local persistent volume mapping.
- M-04 requires process, loopback or TLS proxy, OIDC, security headers, access log and health mapping.
- M-02 requires outbound TLS and rate-limit mapping but no independent infrastructure.
- M-03 requires outbound provider access and timeout policy but no independent infrastructure.


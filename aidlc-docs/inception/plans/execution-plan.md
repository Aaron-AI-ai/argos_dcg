# Argos DCG Execution Plan

## Detailed Analysis Summary

### Project Scope

- **Project Type**: Greenfield
- **Transformation Scope**: N/A; no existing application code
- **Primary Goal**: 공개 디지털 자산 시장 데이터를 수집, 저장, 시각화하고 설명 가능한 탐지와 AI 에이전트 조사를 통해 출처가 있는 최종 보고서를 생성하는 Streamlit 서비스
- **Complexity**: Complex
- **Risk Level**: High
- **Rollback Complexity**: Moderate; greenfield code is easy to replace, but persisted schema and report lineage require migrations
- **Testing Complexity**: Complex; multiple changing external contracts, time-series algorithms, seven LLM providers, encrypted persistence and Streamlit UI

### Change Impact Assessment

- **User-facing changes**: Yes. 인증, 설정, 대시보드, 이벤트 drill-down, 보고서 조회 및 내보내기를 새로 만든다.
- **Structural changes**: Yes. Streamlit UI와 독립 worker, ports and adapters, domain services, encrypted repository가 필요하다.
- **Data model changes**: Yes. 시장, 체결, 호가, 캔들, 특징, 이벤트, 근거, 보고서, 감사 schema를 새로 정의한다.
- **API changes**: Yes. Upbit와 Bithumb 공개 API 및 seven LLM provider와 검색 provider contract를 통합한다.
- **NFR impact**: Yes. 성능, 속도 제한, 복원력, 저장 및 전송 암호화, OIDC, 감사, 공급망 보안, 관찰성, 접근성 및 재현성이 핵심이다.

### Affected Components

1. Configuration and security policy
2. Domain models and encrypted persistence
3. Upbit and Bithumb adapters
4. Periodic collection worker
5. Feature calculation and anomaly scoring
6. LLM provider adapters and fallback orchestration
7. Evidence research and report generation
8. Streamlit authentication, dashboard and reports
9. Structured logging, audit chain, health and quality automation

### Risk Assessment

| Risk | Level | Planned Control |
|---|---|---|
| 거래소 schema와 rate-limit 변경 | High | adapter contract, strict validation, retries, fixture tests |
| LLM 환각 또는 provider 장애 | High | deterministic score, strict output schema, evidence citation, degraded mode |
| 암호화 키 또는 secret 노출 | High | injected secrets, encryption boundary, redaction tests, fail closed startup |
| 시간과 Decimal 정밀도 오류 | High | aware UTC, Decimal, round-trip and invariant PBT |
| Streamlit rerun에 의한 worker 중복 | Medium | separate CLI process, lease and idempotency |
| 외부 근거의 prompt injection | High | untrusted-content boundary, allowlist, schema and regression tests |
| local database migration 및 lineage 손상 | Medium | versioned schema, immutable report versions, migration tests |

## Workflow Visualization

### Mermaid Diagram

```mermaid
flowchart TD
    Start(["User Request"])
    End(["Complete"])
    subgraph INCEPTION["INCEPTION PHASE"]
        WD["Workspace Detection - COMPLETED"]
        RE["Reverse Engineering - SKIPPED"]
        RA["Requirements Analysis - COMPLETED"]
        US["User Stories - COMPLETED"]
        WP["Workflow Planning - COMPLETED"]
        AD["Application Design - EXECUTE"]
        UG["Units Generation - EXECUTE"]
    end
    subgraph CONSTRUCTION["CONSTRUCTION PHASE"]
        FD["Functional Design - EXECUTE PER UNIT"]
        NFRA["NFR Requirements - EXECUTE PER UNIT"]
        NFRD["NFR Design - EXECUTE PER UNIT"]
        ID["Infrastructure Design - SELECTIVE EXECUTE"]
        CG["Code Generation - EXECUTE PER UNIT"]
        BT["Build and Test - EXECUTE"]
    end
    subgraph OPERATIONS["OPERATIONS PHASE"]
        OPS["Operations - PLACEHOLDER"]
    end
    Start --> WD
    WD --> RE
    RE --> RA
    RA --> US
    US --> WP
    WP --> AD
    AD --> UG
    UG --> FD
    FD --> NFRA
    NFRA --> NFRD
    NFRD --> ID
    ID --> CG
    CG --> BT
    BT --> OPS
    OPS --> End

    style WD fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style RA fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style US fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style WP fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style RE fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray:5 5,color:#000
    style AD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray:5 5,color:#000
    style UG fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray:5 5,color:#000
    style FD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray:5 5,color:#000
    style NFRA fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray:5 5,color:#000
    style NFRD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray:5 5,color:#000
    style ID fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray:5 5,color:#000
    style CG fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style BT fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style OPS fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray:5 5,color:#000
    style Start fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000
    style End fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000
    style INCEPTION fill:#BBDEFB,stroke:#1565C0,stroke-width:3px,color:#000
    style CONSTRUCTION fill:#C8E6C9,stroke:#2E7D32,stroke-width:3px,color:#000
    style OPERATIONS fill:#FFF59D,stroke:#F57F17,stroke-width:3px,color:#000
    linkStyle default stroke:#333,stroke-width:2px
```

### Text Alternative

1. INCEPTION: Workspace Detection completed.
2. INCEPTION: Reverse Engineering skipped because the workspace is greenfield.
3. INCEPTION: Requirements Analysis, User Stories and Workflow Planning completed.
4. INCEPTION: Application Design and Units Generation execute next.
5. CONSTRUCTION: Each unit runs Functional Design, NFR Requirements, NFR Design, selective Infrastructure Design and Code Generation.
6. CONSTRUCTION: Build and Test integrates and verifies all units.
7. OPERATIONS: Placeholder only; no production deployment action is implied.

## Phases to Execute

### INCEPTION PHASE

- [x] Workspace Detection - COMPLETED
- [x] Reverse Engineering - SKIPPED
  - **Rationale**: Application source and build files do not exist.
- [x] Requirements Analysis - COMPLETED
- [x] User Stories - COMPLETED
- [x] Workflow Planning - COMPLETED
- [x] Application Design - COMPLETED
  - **Rationale**: New services, adapters, methods, security boundaries and orchestration contracts require definition.
- [x] Units Generation - COMPLETED
  - **Rationale**: The system contains separable persistence, ingestion, analysis agent and web operation concerns with dependency ordering.

### CONSTRUCTION PHASE

- [x] Functional Design - COMPLETED for U-01
  - **Rationale**: New domain schemas, anomaly algorithms, state transitions, report rules and testable properties must be designed.
- [x] NFR Requirements - COMPLETED for U-01
  - **Rationale**: Security, performance, reliability, testability and provider constraints apply to every unit.
- [x] NFR Design - COMPLETED for U-01
  - **Rationale**: Encryption, validation, retries, audit, observability and deterministic testing patterns must be incorporated.
- [x] Infrastructure Design - COMPLETED for U-01
  - **Rationale**: Persistent storage and Web Operations require local process topology, TLS and OIDC boundary mapping. Pure domain units can mark infrastructure N/A.
- [ ] Code Generation - EXECUTE per unit
  - **Rationale**: Each approved unit needs implementation, example tests, property tests and documentation.
- [ ] Build and Test - EXECUTE
  - **Rationale**: All providers, adapters, pipeline, UI and security quality gates require integrated verification.

### OPERATIONS PHASE

- [ ] Operations - PLACEHOLDER
  - **Rationale**: Deployment execution and monitoring operations are outside the current AI-DLC implementation stage.

## Confirmed Unit and Module Sequence

Units Generation confirmed one deployable Unit of Work named **Argos DCG Application**. The construction per-unit loop runs once for this Unit. Internal implementation follows four logical Modules:

1. **Foundation and Storage Module**
   - Domain models, settings, crypto boundary, SQLite repository, migrations, structured logging and audit chain.
   - Provides shared contracts to all other Modules.
2. **Market Ingestion Module**
   - Upbit and Bithumb adapters, normalization, rate limits, periodic worker and data quality.
   - Depends on Foundation and Storage.
3. **Analysis Agent Module**
   - Feature calculation, anomaly scoring, LLM adapters, evidence search and report generation.
   - Depends on Foundation contracts and normalized Market Ingestion data.
4. **Web and Operations Module**
   - Streamlit OIDC boundary, dashboard, settings, health, report review and startup validation.
   - Depends on all prior Module contracts.

## Coordination Strategy

- **Update Approach**: One per-unit construction loop with sequential, contract-first Module implementation.
- **Critical Path**: Foundation and Storage Module, then Market Ingestion, then Analysis Agent, then Web and Operations.
- **Coordination Points**: Domain schemas, repository protocols, provider result schema, report IDs, configuration and health projections.
- **Testing Checkpoints**: Module unit and property tests, adapter contract tests after Market Ingestion, pipeline integration after Analysis Agent, AppTest and full smoke after Web and Operations.
- **Rollback Strategy**: Preserve immutable DB migration versions and reports; fail a new migration or provider configuration without modifying prior versions.

## Adaptive Detail

- Application Design, Units Generation and Functional Design use comprehensive depth because boundaries and business rules are new and high risk.
- NFR Requirements and NFR Design use comprehensive depth for the single Unit and distinguish Module-specific constraints.
- Infrastructure Design uses standard depth for the Unit, with concrete mappings for Foundation and Web Operations and N/A findings for pure algorithms.
- Code Generation and Build and Test use comprehensive verification because all code must be tested and external systems must be mocked.

## Estimated Effort

- **Stage Types Remaining**: 8 executable stage types plus the per-unit loop
- **Confirmed Units**: 1 modular-monolith Unit with 4 logical Modules
- **Engineering Size**: Large
- **Calendar Estimate**: Not committed in this autonomous workflow; completion is controlled by artifact approval and test evidence rather than an unsupported date promise.

## Success Criteria

- Python 3.13 `.venv` and `uv.lock` reproduce the environment.
- Streamlit UI and independent worker run from documented commands.
- Upbit and Bithumb public adapters normalize and store fixtures and live data without private endpoint access.
- Deterministic anomaly features, LLM judgment, evidence research and final report pipeline work in normal and degraded modes.
- All seven requested LLM provider configurations are supported and contract-tested.
- Encryption, OIDC boundary, input validation, redaction, audit integrity and fail-safe startup pass automated security tests.
- pytest, Hypothesis, Streamlit AppTest, coverage, Ruff, mypy, vulnerability scanning and SBOM gates are documented and pass.

## Security Compliance

| Rule | 상태 | Workflow planning rationale |
|---|---|---|
| SECURITY-01 | Compliant | Foundation and Infrastructure stages cover encryption at rest and TLS |
| SECURITY-02 | Compliant | Web Operations Infrastructure stage covers intermediary access logging |
| SECURITY-03 | Compliant | Foundation and all entry points include structured logging work |
| SECURITY-04 | Compliant | Web Operations includes proxy security headers |
| SECURITY-05 | Compliant | Application and Functional Design include validation boundaries |
| SECURITY-06 | Compliant | Read-only provider access and least privilege are explicit gates |
| SECURITY-07 | Compliant | Infrastructure Design will enforce deny-by-default and mark local-only items N/A with rationale |
| SECURITY-08 | Compliant | Application Design and Web Operations cover OIDC and roles |
| SECURITY-09 | Compliant | NFR and Code stages include startup hardening and safe errors |
| SECURITY-10 | Compliant | Code and Build stages include lock, scan and SBOM |
| SECURITY-11 | Compliant | Component separation, rate limiting and misuse cases are planned |
| SECURITY-12 | Compliant | OIDC and injected secrets are planned |
| SECURITY-13 | Compliant | Strict deserialization and audit integrity are planned |
| SECURITY-14 | Compliant | Health, audit, retention and monitoring are planned |
| SECURITY-15 | Compliant | External call and top-level fail-safe handling are planned |

No blocking security findings exist in the execution plan.

## PBT Compliance

| Rule group | 상태 | Planned stage |
|---|---|---|
| PBT-01 | Compliant | Functional Design identifies properties per component |
| PBT-02 through PBT-07 | Compliant | Code Generation implements round-trip, invariant, idempotence, oracle, state and generator tests as applicable |
| PBT-08 | Compliant | Code Generation and Build and Test preserve shrinking and reproducible seeds |
| PBT-09 | Compliant | NFR Requirements selects Hypothesis for Python 3.13 |
| PBT-10 | Compliant | Code Generation pairs property and example tests for critical paths |

No blocking PBT findings exist in the execution plan.

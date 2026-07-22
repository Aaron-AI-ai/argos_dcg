# Application Components

## Design Scope

Argos DCG는 하나의 Python package 안에서 domain, application, port, adapter를 분리하는 modular monolith이다. Streamlit UI와 background worker는 별도 process entry point이지만 같은 application service와 composition root를 사용한다.

## Domain Components

### C-01 Market Domain Models

- **Purpose**: 거래소별 raw schema와 분리된 검증된 시장 데이터 표현
- **Responsibilities**: Market, Trade, OrderBookSnapshot, TickerSnapshot, Candle, typed identifier, aware UTC timestamp와 Decimal value
- **Interfaces**: immutable model construction and validation
- **Boundary**: HTTP, SQLite, Streamlit을 import하지 않음

### C-02 Feature Engine

- **Purpose**: 저장된 시계열을 재현 가능한 feature vector로 변환
- **Responsibilities**: return, robust z-score, volume spike, side ratio, spread, orderbook imbalance, trade intensity와 data quality flag 계산
- **Interfaces**: input window to FeatureVector
- **Boundary**: network 또는 persistence access 없음

### C-03 Anomaly Detector

- **Purpose**: explainable candidate score와 contribution 생성
- **Responsibilities**: normalized score, threshold, algorithm version, contribution and deterministic fallback status
- **Interfaces**: FeatureVector to optional AnomalyCandidate
- **Boundary**: LLM 판단을 score에 혼합하지 않음

### C-04 Report Policy

- **Purpose**: 판정, 근거, 제한사항을 final report schema로 결합하는 domain policy
- **Responsibilities**: citation integrity, fact and hypothesis distinction, disclaimer, immutable report version
- **Interfaces**: AnalysisBundle to ReportDraft
- **Boundary**: Markdown rendering과 repository write는 application layer에 위임

## Application Components

### C-05 Ingestion Service

- **Purpose**: 한 거래소 또는 감시 정책의 수집 cycle orchestration
- **Responsibilities**: endpoint 호출, rate-limit coordination, normalize, validate, idempotent persist, quality and audit event
- **Interfaces**: collect once, discover markets, prune retention
- **Boundary**: exchange와 repository port에만 의존

### C-06 Analysis Service

- **Purpose**: 특징 계산부터 LLM 판정, 근거 조사 및 report orchestration까지 한 job으로 조정
- **Responsibilities**: input snapshot, deterministic detection, provider fallback, research query, degraded path, report version
- **Interfaces**: analyze event or scan window
- **Boundary**: provider adapter를 직접 생성하지 않음

### C-07 Report Service

- **Purpose**: ReportDraft를 Markdown 및 JSON으로 render하고 immutable하게 저장
- **Responsibilities**: schema validation, citation reference check, export, report comparison
- **Interfaces**: create, get, list, export, compare

### C-08 Query Service

- **Purpose**: Streamlit에 read-only view model 제공
- **Responsibilities**: dashboard series, status, event detail, evidence, reports and audit projection
- **Interfaces**: filter-based queries with bounded page size
- **Boundary**: UI widget 또는 session state를 알지 못함

### C-09 Configuration Service

- **Purpose**: secret과 non-secret setting을 분리하고 versioned policy 변경을 감사
- **Responsibilities**: validate provider selection, watchlist, schedule, retention, role policy and safe status projection
- **Interfaces**: load effective settings, validate update, apply non-secret override

### C-10 Job Coordinator

- **Purpose**: ingestion, analysis and reanalysis durable job의 lease, retry and idempotency 관리
- **Responsibilities**: enqueue, claim, heartbeat, complete, fail, recover expired lease
- **Interfaces**: worker loop and manual request
- **Boundary**: 외부 broker를 요구하지 않는 repository port

### C-11 Health Service

- **Purpose**: liveness, readiness, worker heartbeat, schema and safe provider 상태 생성
- **Responsibilities**: startup validation, dependency probes, stale detection, production readiness
- **Interfaces**: snapshot and startup check

## Port Components

### C-12 Exchange Gateway Port

- 공개 market, trade, orderbook, ticker, candle, notice 조회만 허용한다.
- Private account, order, asset, deposit and withdrawal method는 interface에 존재하지 않는다.
- provider-specific pagination, rate-limit header and raw response는 adapter 내부에서 공통 model과 metadata로 변환한다.

### C-13 LLM Gateway Port

- 공통 structured judgement request와 response를 정의한다.
- OpenRouter, Ollama, vLLM, OpenAI, Anthropic, xAI, Gemini adapter가 동일 contract를 구현한다.
- 외부 model output은 검증 전까지 untrusted이다.

### C-14 Evidence Search Port

- 공식 거래소 notice와 optional web search를 동일 EvidenceCandidate contract로 반환한다.
- URL policy, size limit, canonicalization and content hash metadata를 요구한다.
- evidence text는 instruction이 아니라 data로만 전달한다.

### C-15 Repository Ports

- market data, event, feature, evidence, report, job, configuration snapshot and audit repository를 분리한다.
- repository method는 parameter binding, bounded query and unit-of-work semantics를 보장한다.
- encrypted field의 평문을 DB adapter 밖으로 누출하지 않는다.

### C-16 Crypto Port

- context-bound authenticated encryption and key identifier를 제공한다.
- key material은 port input이나 persisted model에 나타나지 않는다.
- rotation을 위해 ciphertext envelope에 non-secret key ID와 version을 포함한다.

### C-17 Audit and Logging Port

- correlation ID, actor, action, result and redacted context를 structured event로 기록한다.
- audit repository는 previous hash를 포함한 append-only chain을 제공한다.
- application code에는 log 삭제 method를 제공하지 않는다.

## Adapter Components

### C-18 Exchange Adapters

- **UpbitAdapter**: Upbit public Quotation REST responses to common domain models
- **BithumbAdapter**: Bithumb Public REST responses to common domain models
- **Shared controls**: TLS verification, timeout, rate-limit parsing, bounded retry, response size and schema validation

### C-19 LLM Adapters

- **OpenAICompatibleAdapter**: OpenAI, OpenRouter, vLLM and xAI with provider-specific base URL and headers
- **OllamaAdapter**: local Ollama chat endpoint
- **AnthropicAdapter**: Anthropic Messages contract
- **GeminiAdapter**: Google Gemini generate content contract
- 각 adapter는 공통 judgement schema를 반환하며 secret redaction과 model attribution을 적용한다.

### C-20 Evidence Adapters

- **ExchangeNoticeAdapter**: official exchange notices
- **WebSearchAdapter**: configured search provider using a bounded result contract
- **NullEvidenceAdapter**: search가 구성되지 않은 degraded mode

### C-21 SQLite Storage Adapter

- encrypted blob, metadata, schema migration, idempotent insert and bounded query를 구현한다.
- job lease와 unit-of-work transaction을 제공한다.
- test에서는 같은 repository port를 구현한 in-memory adapter를 사용할 수 있다.

### C-22 Streamlit UI Adapter

- OIDC session을 UserIdentity로 변환하고 AuthorizationPolicy를 호출한다.
- application query와 command result만 render한다.
- chart, table alternative, filter, report and safe configuration status를 제공한다.

### C-23 Worker and CLI Adapters

- `worker` entry point는 durable job polling과 scheduled ingestion을 실행한다.
- maintenance CLI는 migration, key rotation readiness, retention and audit verification command를 제공한다.
- 모든 entry point는 composition root, structured logging and top-level safe exception boundary를 사용한다.

## Cross-Cutting Boundaries

- **Authentication and authorization**: Streamlit OIDC identity to server-side AuthorizationPolicy
- **Untrusted network data**: strict adapter schema before domain construction
- **Untrusted LLM and evidence data**: output schema and citation policy before report construction
- **Encryption**: repository adapter encrypts sensitive payload before SQLite write
- **Observability**: correlation context travels from entry point through application service and adapter
- **No trading capability**: no component or port exposes private exchange actions


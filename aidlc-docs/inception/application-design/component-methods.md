# Component Methods

## Signature Conventions

- `async` is used for network I/O and application orchestration that awaits ports.
- Pure calculation and local validation remain synchronous.
- `ResultPage[T]` is bounded and contains items plus a continuation token.
- `UnitOfWork` defines commit and rollback semantics; detailed transaction rules are deferred to Functional Design.
- Every external call receives an explicit timeout policy through adapter configuration rather than a method argument.

## Configuration, Security and Crypto

| Component | High-level signature | Purpose |
|---|---|---|
| SettingsLoader | `load() -> EffectiveSettings` | Merge environment secrets, Streamlit secrets and validated non-secret snapshot |
| ConfigurationService | `get_safe_status(actor: UserIdentity) -> ConfigurationStatus` | Return non-sensitive provider and policy state |
| ConfigurationService | `apply_update(actor: UserIdentity, command: ConfigurationUpdate) -> ConfigurationVersion` | Authorize, validate, persist and audit a non-secret update |
| AuthorizationPolicy | `require(identity: UserIdentity, action: Action) -> None` | Fail closed unless the identity has server-side permission |
| Cipher | `encrypt(plaintext: bytes, context: str) -> EncryptedEnvelope` | Authenticated encryption bound to record context |
| Cipher | `decrypt(envelope: EncryptedEnvelope, context: str) -> bytes` | Verify and decrypt with matching context |
| StartupValidator | `validate(settings: EffectiveSettings) -> StartupAssessment` | Block production readiness when security configuration is missing |

## Repository Ports

| Component | High-level signature | Purpose |
|---|---|---|
| UnitOfWorkFactory | `begin() -> UnitOfWork` | Open an explicit transaction boundary |
| MarketRepository | `upsert_many(markets: Sequence[Market], uow: UnitOfWork) -> WriteSummary` | Idempotently persist market metadata |
| TradeRepository | `add_many(trades: Sequence[Trade], uow: UnitOfWork) -> WriteSummary` | Deduplicate trade natural keys and encrypt payload |
| SnapshotRepository | `add_orderbooks(items: Sequence[OrderBookSnapshot], uow: UnitOfWork) -> WriteSummary` | Persist validated orderbook snapshots |
| SnapshotRepository | `add_tickers(items: Sequence[TickerSnapshot], uow: UnitOfWork) -> WriteSummary` | Persist validated ticker snapshots |
| CandleRepository | `upsert_many(candles: Sequence[Candle], uow: UnitOfWork) -> WriteSummary` | Upsert candle key by exchange, market, interval and opening time |
| TimeSeriesRepository | `load_window(query: WindowQuery) -> MarketWindow` | Return bounded, decrypted domain data for feature calculation |
| EventRepository | `save_candidate(candidate: AnomalyCandidate, uow: UnitOfWork) -> EventId` | Save deterministic event and version metadata |
| EventRepository | `get(event_id: EventId) -> Optional[AnomalyEvent]` | Load one event with lineage |
| EvidenceRepository | `add_many(items: Sequence[Evidence], uow: UnitOfWork) -> WriteSummary` | Canonicalize key and persist evidence metadata and encrypted excerpt |
| ReportRepository | `add_version(report: AnalysisReport, uow: UnitOfWork) -> ReportVersionId` | Append immutable report version |
| ReportRepository | `list(query: ReportQuery) -> ResultPage[ReportSummary]` | Return bounded report summaries |
| JobRepository | `enqueue(spec: JobSpec, idempotency_key: str) -> JobHandle` | Create once or return existing job |
| JobRepository | `claim_next(worker_id: str, lease_until: AwareDateTime) -> Optional[Job]` | Atomically claim next runnable job |
| JobRepository | `heartbeat(job_id: JobId, worker_id: str, lease_until: AwareDateTime) -> None` | Extend a valid lease |
| JobRepository | `finish(job_id: JobId, worker_id: str, result: JobResult) -> None` | Transition running job to terminal state |
| AuditRepository | `append(event: AuditEvent, uow: UnitOfWork) -> AuditHash` | Append hash-linked redacted event |
| AuditRepository | `verify() -> AuditVerification` | Verify entire chain and return first mismatch |

## External Provider Ports

| Component | High-level signature | Purpose |
|---|---|---|
| ExchangeGateway | `async list_markets() -> Sequence[Market]` | Retrieve active public trading pairs |
| ExchangeGateway | `async fetch_trades(request: TradeRequest) -> ProviderBatch[Trade]` | Retrieve bounded recent public trades |
| ExchangeGateway | `async fetch_orderbooks(request: OrderBookRequest) -> ProviderBatch[OrderBookSnapshot]` | Retrieve public orderbooks |
| ExchangeGateway | `async fetch_tickers(request: TickerRequest) -> ProviderBatch[TickerSnapshot]` | Retrieve public ticker snapshots |
| ExchangeGateway | `async fetch_candles(request: CandleRequest) -> ProviderBatch[Candle]` | Retrieve bounded public candles |
| ExchangeGateway | `async search_notices(query: EvidenceQuery) -> Sequence[EvidenceCandidate]` | Retrieve official exchange notices |
| LLMGateway | `async judge(request: JudgementRequest) -> JudgementResult` | Return validated structured judgement with provider attribution |
| EvidenceSearchGateway | `async search(query: EvidenceQuery) -> Sequence[EvidenceCandidate]` | Retrieve bounded untrusted evidence candidates |

## Domain Components

| Component | High-level signature | Purpose |
|---|---|---|
| FeatureEngine | `calculate(window: MarketWindow, policy: FeaturePolicy) -> FeatureVector` | Calculate values, quality and version without I/O |
| AnomalyDetector | `detect(features: FeatureVector, policy: DetectionPolicy) -> Optional[AnomalyCandidate]` | Produce explainable deterministic candidate |
| ReportPolicy | `compose(bundle: AnalysisBundle) -> ReportDraft` | Enforce fact, hypothesis, citation and disclaimer rules |
| ReportRenderer | `render_markdown(draft: ReportDraft) -> str` | Render stable human-readable Korean Markdown |
| ReportRenderer | `render_json(draft: ReportDraft) -> bytes` | Render canonical structured JSON bytes |

## Application Services

| Component | High-level signature | Purpose |
|---|---|---|
| IngestionService | `async discover(exchange: ExchangeId) -> DiscoveryResult` | Discover and persist active markets |
| IngestionService | `async collect_once(command: CollectionCommand) -> CollectionResult` | Collect, validate and atomically persist one bounded cycle |
| IngestionService | `prune(command: RetentionCommand) -> RetentionResult` | Apply retention and audit deleted counts |
| AnalysisService | `async scan(command: ScanCommand) -> ScanResult` | Calculate features and enqueue or create anomaly events |
| AnalysisService | `async analyze(command: AnalyzeCommand) -> AnalysisResult` | Judge, research and create normal or degraded report version |
| ReportService | `get(report_id: ReportVersionId, actor: UserIdentity) -> AnalysisReport` | Authorize and load one report |
| ReportService | `export(report_id: ReportVersionId, format: ReportFormat, actor: UserIdentity) -> ExportedReport` | Export Markdown or JSON with stable identity |
| ReportService | `compare(left: ReportVersionId, right: ReportVersionId, actor: UserIdentity) -> ReportDiff` | Compare immutable report versions |
| QueryService | `dashboard(query: DashboardQuery, actor: UserIdentity) -> DashboardView` | Provide bounded chart and table data |
| QueryService | `event_detail(event_id: EventId, actor: UserIdentity) -> EventDetailView` | Provide lineage, features, evidence and report references |
| QueryService | `operations(actor: UserIdentity) -> OperationsView` | Provide safe worker and provider status |
| JobCoordinator | `async run_once(worker: WorkerIdentity) -> Optional[JobExecution]` | Claim, execute, heartbeat and finalize one job |
| JobCoordinator | `request_reanalysis(command: ReanalysisCommand, actor: UserIdentity) -> JobHandle` | Authorize and enqueue idempotent reanalysis |
| HealthService | `snapshot() -> HealthSnapshot` | Return liveness, readiness, schema, heartbeat and safe provider state |

## Method-Level Security Rules

- All actor-bearing commands call `AuthorizationPolicy.require` before repository or provider access.
- Provider adapters never accept secret values through domain commands; they receive credentials only at composition.
- Repository query inputs are typed, length-bounded and parameterized.
- External exceptions are converted to typed categories and redacted before crossing the adapter boundary.
- No public method returns raw provider response, encryption key, API key, token or unredacted prompt.


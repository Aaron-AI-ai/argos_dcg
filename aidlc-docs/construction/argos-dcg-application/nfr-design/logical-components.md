# U-01 NFR Logical Components

## Runtime Components

| Logical component | Responsibility | State | Failure isolation |
|---|---|---|---|
| Trusted Web Boundary | TLS, security headers, request limit and access log | proxy configuration | rejects before Streamlit |
| OIDC Identity Provider | authenticate users and issue identity claims | external identity state | login unavailable; business UI denied |
| Streamlit Web Process | auth adaptation, view queries and command submission | short session filters only | restart independent of worker |
| Worker Process | schedules, claims and executes collection and analysis jobs | lease and heartbeat in DB | restart recovers durable jobs |
| SQLite Repository | indexed business, job and audit persistence | encrypted payloads and schema | short transaction rollback |
| Backup Target | seven encrypted daily consistent backups | versioned backup artifacts | separate credentials and path |
| Log Collector | central JSON log retention and alerts | append-only operational logs | application cannot delete retained logs |
| Upbit and Bithumb Adapters | bounded public market I/O | breaker and rate state | isolated by provider |
| LLM Adapter Set | seven provider wire contracts and fallback | breaker and attempt state | isolated by provider-model |
| Evidence Adapter Set | official notices, Tavily and Null fallback | breaker and retrieval metadata | failure produces degraded evidence |

## Application NFR Components

| Component | Key behavior |
|---|---|
| ResiliencePolicy | deadline, retry, jitter, breaker transition and retry classification |
| ConcurrencyLimiter | global and provider-specific bounded semaphores |
| JobLeaseManager | atomic claim, heartbeat, recovery and terminal guard |
| DataVersionRegistry | mutation version for cache invalidation |
| ReadProjectionCache | short TTL authorization-scoped view cache |
| EncryptionService | AES-GCM envelope and associated context |
| RedactionFilter | structural secret removal before logs and audit detail |
| AuthorizationPolicy | deny-by-default action decision from OIDC identity |
| StartupValidator | production fail-closed readiness assessment |
| HealthAggregator | liveness, readiness, provider and heartbeat projection |
| MetricsRecorder | bounded low-cardinality counters and timings |
| BackupService | consistent backup, retention and restore verification |

## Interaction Rules

1. Trusted Web Boundary is the only supported production ingress.
2. Streamlit uses application services; it never calls SQLite or providers directly.
3. Worker claims durable jobs before calling Ingestion or Analysis services.
4. ResiliencePolicy and ConcurrencyLimiter wrap each external adapter independently.
5. Repository encrypts protected payloads through EncryptionService inside a short transaction.
6. Mutations update DataVersionRegistry after commit and invalidate safe read projections.
7. Every entry point passes correlation context to MetricsRecorder, logs and audit.
8. BackupService reads a consistent database snapshot and writes outside the live DB path.

## Scaling Boundaries

- Initial topology has one Web process and one Worker process on one host.
- Streamlit may create multiple sessions but all persistent work is command or query service based.
- Worker concurrency defaults to four with one SQLite writer coordination path.
- A future implementation may assign exchange-market shards to multiple workers only after lease ownership and SQLite writer limits are replaced or proven; this is not current behavior.
- No Redis, broker, distributed cache or Kubernetes component is required for the current load profile.

## Security Zones

| Zone | Components | Allowed communication |
|---|---|---|
| External user | browser | HTTPS to Trusted Web Boundary only |
| Trusted ingress | proxy and Streamlit callback | OIDC and private Streamlit path |
| Application host | web, worker, SQLite and backup client | local protected paths and outbound provider TLS |
| External providers | exchanges, LLMs, Tavily and OIDC | outbound allowlisted endpoints and OIDC callback |
| Operations | log collector and backup target | append or write-only where practical, separate admin read |

## Readiness Decision

| Condition | Web readiness | Worker readiness |
|---|---|---|
| DB schema and encryption valid | required | required |
| OIDC and trusted boundary valid in production | required | not required |
| writable job repository | command features required | required |
| provider configured | provider shown degraded if absent | deterministic worker may remain ready |
| worker heartbeat fresh | stored read views remain ready | worker instance reports itself |
| audit-chain validation failed | not ready for privileged mutations | not ready for mutations |

## Security Compliance

| Rule | 상태 | Logical component evidence |
|---|---|---|
| SECURITY-01 | Compliant | EncryptionService, SQLite Repository and TLS provider boundaries |
| SECURITY-02 | Compliant | Trusted Web Boundary and Log Collector |
| SECURITY-03 | Compliant | RedactionFilter, correlation and Log Collector |
| SECURITY-04 | Compliant | Trusted Web Boundary security headers |
| SECURITY-05 | Compliant | Pydantic validation and bounded services |
| SECURITY-06 | Compliant | AuthorizationPolicy and public-only adapter set |
| SECURITY-07 | N/A | concrete firewall and route resources are next-stage mappings |
| SECURITY-08 | Compliant | OIDC, trusted ingress and server-side policy |
| SECURITY-09 | Compliant | StartupValidator and safe error boundary |
| SECURITY-10 | Compliant | locked minimal stack and quality components remain release gates |
| SECURITY-11 | Compliant | concurrency, breaker, bounds and untrusted content pattern |
| SECURITY-12 | Compliant | external IdP and secret injection |
| SECURITY-13 | Compliant | authenticated encryption, strict parse and audit chain |
| SECURITY-14 | Compliant | MetricsRecorder, HealthAggregator, Log Collector and alerts |
| SECURITY-15 | Compliant | typed failures, transactions, fallback and readiness |

No blocking security finding exists. SECURITY-07 is N/A until Infrastructure Design.

## PBT Compliance

NFR Design is not an enforcement row in the PBT extension table. PBT-01 through PBT-10 are N/A for this stage; the logical design preserves all required pure, round-trip and stateful seams for Code Generation.

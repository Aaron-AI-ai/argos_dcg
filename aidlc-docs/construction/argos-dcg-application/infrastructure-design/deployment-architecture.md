# U-01 Deployment Architecture

## Topology

| Source | Destination | Protocol or path | Purpose and boundary |
|---|---|---|---|
| Authorized browser | Caddy | HTTPS TCP 443 | only production user ingress |
| Caddy | Streamlit web | HTTP loopback TCP 8501 | trusted private proxy hop |
| Streamlit web | OIDC IdP | verified HTTPS TCP 443 | login and identity metadata |
| Streamlit web | SQLite | protected local filesystem | bounded queries and durable commands |
| Worker | SQLite | protected local filesystem | leases, market writes, analysis and reports |
| Worker | Upbit and Bithumb | verified HTTPS TCP 443 | public read-only market data |
| Worker | configured LLMs | verified HTTPS TCP 443 or approved loopback | structured judgement attempts |
| Worker | official evidence and Tavily | verified HTTPS TCP 443 | bounded research results |
| Backup job | backup target | target-specific encrypted channel | versioned daily snapshot |
| Caddy, web and worker | journald and forwarder | local logging interface | redacted operational and access records |
| Forwarder | central logs | organization-approved encrypted channel | restricted 90-day retention |

Text alternative: a browser reaches only Caddy over HTTPS. Caddy proxies to loopback Streamlit. Web and worker share a protected local repository through application services, while only the worker calls market, LLM and evidence providers. Backups and logs leave through separate restricted write paths.

## Host Filesystem Layout

| Path | Owner and access | Content |
|---|---|---|
| `/opt/argos-dcg/releases/<release-id>` | deployment administrator, read-only to app | immutable source, lock and virtual environment |
| `/opt/argos-dcg/current` | deployment-managed release pointer | active immutable release |
| `/etc/argos-dcg` | root or deployment administrator | non-secret validated configuration |
| system credential path | system manager and service | API, OIDC and encryption secrets |
| `/var/lib/argos-dcg` | dedicated app account only | SQLite database, WAL and controlled runtime state |
| `/run/argos-dcg` | dedicated app account, ephemeral | PID, temporary socket or bounded runtime files |
| journald | logging subsystem | JSON service logs with bounded local retention |

The backup staging file uses a uniquely created restricted temporary path outside the live database directory and is removed after verified transfer. Deletion never targets a broad or unresolved directory.

## Service Lifecycle

### `caddy.service`

- Starts after the network and uses a validated fixed-version configuration.
- Owns TLS and access logging but has no application data or provider secret access.
- Proxies only to `127.0.0.1:8501` and returns a safe unavailable response when web readiness fails.

### `argos-web.service`

- Starts after the encrypted data mount and schema preflight.
- Binds only to `127.0.0.1:8501` in production.
- Reads OIDC and encryption credentials through restricted injection.
- Runs the Streamlit entry point and never starts worker scheduling.

### `argos-worker.service`

- Starts after the encrypted data mount and successful migration preflight.
- Runs the durable scheduler and job executor with concurrency four.
- Emits heartbeat even when no provider is configured and degrades provider-specific work safely.

### Maintenance Units

- A daily backup timer invokes a lock-aware backup command.
- A scheduled audit verification command reports the first broken link.
- Retention and re-encryption are explicit audited maintenance jobs, not implicit startup side effects.

## Deployment Sequence

1. Build and test the release from the committed `uv.lock`; produce test results, dependency audit and SBOM.
2. Install a new immutable release directory without changing the active release pointer.
3. Verify directory ownership, injected secret presence, proxy trust and endpoint allowlists without printing secret values.
4. Create and verify a pre-migration backup when the schema changes.
5. Stop the worker from claiming new jobs, wait for or safely expire current leases and stop the web process.
6. Run the forward migration under the maintenance lease and validate schema, encryption probe and audit chain.
7. Move the active release pointer, start the worker and web services, then validate readiness on loopback.
8. Reload Caddy only after configuration validation and run external HTTPS, OIDC and security-header smoke checks.
9. Resume scheduling and observe heartbeat, provider state, queue depth and error rate during the release window.

## Rollback and Recovery

- Application rollback changes the active pointer to the previous immutable release only when its schema compatibility check passes.
- A backward-incompatible schema change uses the verified pre-migration backup and documented restore procedure instead of an unsafe binary-only rollback.
- Worker crash leaves committed records and jobs intact. After lease expiry, only non-terminal jobs are claimable again.
- Web crash does not affect collection or analysis jobs; systemd restarts web independently.
- Provider outage opens only that provider breaker and produces a typed degraded or exhausted result.
- Live-database loss restores the latest verified backup, checks SQLite integrity, schema, audit chain and representative AES-GCM records, then restarts services in worker-before-web readiness order.

## Environment Promotion Contract

| Gate | Development | Production |
|---|---|---|
| environment recreation | `uv sync --frozen` | `uv sync --frozen --no-dev` plus artifact identity |
| authentication | explicit loopback bypass allowed | OIDC required |
| ingress | loopback direct access | Caddy HTTPS only |
| encryption | required for persisted protected data | required plus encrypted host volume |
| external calls | optional and explicit | endpoint allowlist and verified TLS |
| logging | local JSON | protected central retention |
| database | disposable or fixture | migration, backup and restore gates |
| release | local commands | immutable release and supervised services |

## Capacity and Scaling Decision

Initial scale is vertical and bounded: one reference host, one web process, one worker process and one SQLite writer profile. Web concurrency is limited by 10 intended authenticated sessions; worker external I/O is limited to four; active markets are limited to 20.

Horizontal scaling is deliberately unavailable. Before adding a second worker host, the design must replace or prove the shared lease repository, define exchange-market shard ownership, move away from host-local SQLite or provide a supported shared persistence design, and repeat consistency, recovery and capacity tests.

## Verification Checklist

- HTTPS endpoint and OIDC callback succeed; plaintext and direct port 8501 access fail remotely.
- Expected headers are present and access logs contain safe request metadata.
- Web and worker run as non-root with only documented writable paths.
- Database, WAL and shared-memory files remain on the encrypted application volume.
- Provider calls honor allowlists, timeouts, retry limits and loopback policy.
- Kill-and-restart tests recover web and worker independently.
- Backup restore and audit verification complete on a clean test host.
- Central logs contain correlation IDs and contain no test canary secrets.
- Target-size benchmarks meet NFR limits on the declared reference sizing.

## Extension Compliance

- **Security Baseline**: Compliant. Deployment architecture supplies the previously pending SECURITY-07 network mapping and preserves SECURITY-01 through SECURITY-15 controls.
- **Property-Based Testing**: N/A for this stage. Infrastructure has deterministic integration and recovery checks; property-test enforcement resumes in Code Generation.

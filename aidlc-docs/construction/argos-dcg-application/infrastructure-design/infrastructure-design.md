# U-01 Infrastructure Design

## Scope and Assumptions

This stage maps the approved logical components to a vendor-neutral Linux single-host production reference and a macOS or Linux development profile. It specifies deployable boundaries without creating cloud resources or performing production deployment.

- One instance serves one organization and one security boundary.
- The capacity target is 20 watched exchange-market pairs, 10 authenticated web sessions and a database up to 20 GB.
- External dependencies are OIDC, Upbit, Bithumb, configured LLM providers, optional Tavily, a central log destination and a backup target.
- A cloud provider is intentionally not fixed. Equivalent managed compute, encrypted block storage, object storage and logging services may implement the stated contracts.

## Environment Mapping

| Concern | Local development | Production reference |
|---|---|---|
| Host | macOS or Linux developer workstation | supported Linux host with security updates |
| Runtime | Python 3.13 workspace `.venv` from locked `uv` environment | Python 3.13 workspace `.venv` installed with `uv sync --frozen --no-dev` |
| Web | Streamlit on loopback with explicit development authentication bypass | Streamlit on loopback behind trusted Caddy 2 ingress and OIDC |
| Worker | separate foreground CLI process | separate non-root systemd service |
| Persistence | workspace-local development SQLite file | encrypted host volume plus application AES-GCM SQLite payloads |
| Backup | optional manual test target | separate versioned encrypted target, daily with seven retained versions |
| Logs | JSON stdout | JSON stdout to journald and restricted central log forwarder, 90-day minimum retention |
| Secrets | untracked local environment or restricted local secret file | deployment secret injection or systemd credential files, never image or repository |
| Local models | explicit loopback Ollama or vLLM URL | disabled unless an approved host-local service and resource limit exist |

Development authentication bypass is invalid when the bind address is not loopback or the environment is production. Production readiness fails when the proxy trust, OIDC or encryption probe is invalid.

## Concrete Resource Mapping

| Logical component | Infrastructure mapping | Initial allocation and limit |
|---|---|---|
| Trusted Web Boundary | Caddy 2 service with pinned package version or verified artifact | inbound HTTPS 443, request size limit, connection and header timeouts |
| Streamlit Web Process | `argos-web.service` under dedicated `argos` account | one process, loopback port 8501, restart on failure, bounded memory and files |
| Worker Process | `argos-worker.service` under dedicated `argos` account | one process, four external I/O slots, restart on failure, no public listener |
| SQLite Repository | `/var/lib/argos-dcg/argos.db` on encrypted volume | WAL, foreign keys, busy timeout, 20 GB logical DB alert profile |
| Backup Target | separately credentialed encrypted filesystem or versioned object prefix | daily consistent backup, seven daily versions, no application delete credential |
| Log Collector | journald plus restricted log-forwarding agent | structured JSON, local bounded spool, central 90-day retention |
| OIDC Identity Provider | external standards-compliant IdP | HTTPS authorization, token and metadata endpoints plus one callback URI |
| Provider Adapters | outbound httpx TLS clients | per-provider timeout, bulkhead, breaker and endpoint allowlist |
| Durable Job Queue | SQLite job, lease and heartbeat tables | bounded pending depth; no Redis, Kafka or broker |

The reference sizing starts at 4 CPU cores, 8 GB RAM and at least 50 GB of encrypted application storage. This is an acceptance-test starting point, not an unconditional capacity claim. Release requires the target-size fixture and p95 benchmark to satisfy NFR-U01-006 through NFR-U01-011; otherwise resources or retention are adjusted before deployment.

## Compute and Process Isolation

- Caddy, web and worker are separate supervised services.
- Web and worker run as the same dedicated application account initially because both require repository access; Caddy and log-forwarder accounts remain separate.
- The application account has no interactive login, package-management privilege or access to other application instances.
- Service working directory is read-only application content. Writable paths are limited to the data directory, explicit temporary runtime directory and required Unix credential locations.
- `NoNewPrivileges`, private temporary storage, protected system paths, a restrictive umask, file descriptor limit and memory limit are configured for systemd services.
- Web restart does not interrupt worker leases. Worker restart recovers expired jobs from durable state.
- Streamlit never starts the scheduling loop. The independent worker is the only scheduling owner.

## Storage and Backup Infrastructure

### Live Storage

- The SQLite file, WAL and shared-memory files reside on the same encrypted filesystem or volume.
- Application AES-GCM remains mandatory for protected columns, so filesystem encryption is defense in depth rather than its replacement.
- `/var/lib/argos-dcg` is writable only by the dedicated application account and deployment administrator.
- Schema migrations take an exclusive maintenance lease and record the schema version.
- Disk warnings occur at 80 percent of the configured capacity; the hard limit defers non-critical collection without deleting reports or audit records.

### Backup Target

- A consistent SQLite backup API snapshot is created outside the live database path.
- The snapshot is encrypted before transfer unless the destination supplies independently verified client-side encryption with controlled keys.
- The writer credential can create a new version but cannot alter application audit data; delete and retention authority is separate where the target supports it.
- The seven most recent daily versions are retained. Monthly restore verification checks SQLite integrity, schema version, audit chain and a representative authenticated decryption.
- Recovery objectives are process-crash RPO of one collection cycle, disaster RPO of 24 hours and service RTO of five minutes on an available reference host.

## Messaging Decision

The durable SQLite JobRepository is the only current queue. Enqueue is a transaction with a unique idempotency-key hash; claim is an atomic lease transition; heartbeat and completion require lease ownership. Queue depth is bounded and low-priority scheduled work is deferred under pressure.

Redis, Kafka, RabbitMQ and cloud queues are excluded because the approved deployment has one worker and a single-writer SQLite profile. A broker becomes an architecture decision only if multiple hosts, independent scaling or a measured queue bottleneck is approved later.

## Network Infrastructure

### Ingress

- Default-deny host and perimeter policy exposes application HTTPS on TCP 443 only.
- Caddy terminates verified TLS, redirects are not required from an open plaintext port, applies request limits, records access logs and proxies only to loopback Streamlit port 8501.
- Direct remote access to port 8501 is denied. SQLite, worker and health CLI expose no network listener.
- Administrative host access is outside the application listener set and must use the organization's restricted management plane and source policy.

### Required Security Headers

Caddy applies HSTS, a restrictive Content Security Policy tested with Streamlit, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and an explicit permissions policy. A header change is tested before promotion because Streamlit assets and OIDC redirects must remain functional.

### Egress

- Remote egress is certificate-verified HTTPS on TCP 443 to configured OIDC, Upbit, Bithumb, LLM and optional Tavily host allowlists.
- DNS and time synchronization use the platform's approved resolvers and NTP service.
- Ollama and vLLM are allowed only on explicit loopback addresses by default.
- Redirects are revalidated against the endpoint policy; arbitrary evidence URLs are fetched only by the bounded evidence adapter and never become application commands.
- No exchange private or trading endpoint credential exists in the deployment.

## Identity, Secrets and Encryption Keys

- OIDC is the production identity source. Subject, verified email and bounded groups map to server-side application actions.
- Callback URI, issuer and client identifier are non-secret deployment settings. Client secret, API keys and the AES-GCM key use the deployment secret channel.
- Secret files are owned by the service account or system manager, permission-restricted and mounted or materialized outside versioned application content.
- Logs expose only configured or missing status, key identifier and provider name.
- AES-GCM key rotation decrypts with the previous key identifier and writes with the active key. Re-encryption is a bounded maintenance job with backup and audit gates.
- A missing key, failed encryption probe, invalid OIDC configuration or untrusted production proxy makes privileged readiness false.

## Monitoring and Alerts

| Signal | Collection | Alert condition |
|---|---|---|
| web and worker process | systemd and liveness command | repeated restart or liveness failure |
| worker heartbeat | SQLite health projection | older than configured freshness threshold |
| provider health | typed attempt counters and last-success projection | sustained breaker-open or repeated authentication failure |
| job state | bounded low-cardinality metric events | queue capacity, retry exhaustion or stuck lease |
| storage | filesystem and repository capacity checks | 80 percent warning or configured hard limit |
| audit chain | scheduled verification | first mismatch or append failure |
| backup | backup and restore-verification audit | missed daily backup or failed verification |
| authorization | redacted access decision events | repeated denied actions by safe actor category |

Application JSON records go to stdout; journald limits local disk and the forwarder sends records to a central destination the application account cannot modify. Secrets, prompts, evidence excerpts and market payload values are forbidden as metric labels or log fields.

## Shared Infrastructure Assessment

No `shared-infrastructure.md` is generated because no runtime resource is shared across Argos DCG instances. Each instance has its own runtime account, data directory, database, encryption-key namespace, backup prefix, OIDC policy and service definitions. A central IdP or log platform may serve the organization, but Argos receives an isolated client registration and restricted stream or index.

## Infrastructure Acceptance Criteria

- Only HTTPS 443 is reachable from the intended user network; loopback Streamlit is not remotely reachable.
- Production readiness rejects missing OIDC, proxy trust and encryption configuration.
- Web and worker survive independent restart and abandoned jobs recover without duplicate terminal results.
- Target-size query and collection benchmarks meet the approved p95 limits.
- Daily backup and monthly representative restore pass.
- Application and proxy logs reach the central destination with secrets absent.
- Security headers pass automated response checks without breaking OIDC or Streamlit.
- Egress policy permits every configured provider and denies an unapproved host.

## Security Baseline Compliance

| Rule | Status | Infrastructure evidence |
|---|---|---|
| SECURITY-01 | Compliant | verified TLS, encrypted filesystem and AES-GCM payload boundary |
| SECURITY-02 | Compliant | Caddy access log and centrally retained intermediary records |
| SECURITY-03 | Compliant | JSON stdout, journald, redaction and protected central retention |
| SECURITY-04 | Compliant | concrete proxy security headers and HTTPS-only ingress |
| SECURITY-05 | Compliant | request, endpoint, storage and service resource bounds |
| SECURITY-06 | Compliant | non-root accounts, public-only exchange access and separated credentials |
| SECURITY-07 | Compliant | default-deny ingress, only TCP 443, loopback internal service and allowlisted egress |
| SECURITY-08 | Compliant | production OIDC and server-side authorization boundary |
| SECURITY-09 | Compliant | hardened services, restrictive paths, fail-closed readiness and safe logs |
| SECURITY-10 | Compliant | locked Python environment and pinned verified proxy artifact policy |
| SECURITY-11 | Compliant | request limits, bounded worker, breaker and single-tenant isolation |
| SECURITY-12 | Compliant | external IdP and restricted deployment secret channel |
| SECURITY-13 | Compliant | authenticated encryption, controlled migration and restore verification |
| SECURITY-14 | Compliant | central logs, health, audit, backup and explicit alerts |
| SECURITY-15 | Compliant | supervised restart, durable jobs, rollback and degraded-provider isolation |

No applicable Security Baseline finding is open. PBT-01 through PBT-10 are N/A for Infrastructure Design under the extension enforcement table; Code Generation remains bound to the approved property inventory.

## Infrastructure References

- Caddy Automatic HTTPS: <https://caddyserver.com/docs/automatic-https>
- Caddy `reverse_proxy`: <https://caddyserver.com/docs/caddyfile/directives/reverse_proxy>
- Caddy `header`: <https://caddyserver.com/docs/caddyfile/directives/header>
- Caddy access `log`: <https://caddyserver.com/docs/caddyfile/directives/log>

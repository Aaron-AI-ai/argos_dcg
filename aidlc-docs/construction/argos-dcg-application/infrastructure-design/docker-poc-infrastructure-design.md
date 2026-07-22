# Docker PoC Infrastructure Design

## Scope

This design maps the completed Argos DCG modular monolith to a local, single-workstation Docker Compose environment. It supplements, and does not replace, the production Caddy/systemd design. The PoC proxy uses Nginx after container scanning identified fixable High findings in the initially evaluated Caddy image.

## Service Mapping

| Service | Image and command | Writable state | Network |
|---|---|---|---|
| `migrate` | Argos image, `argos migrate` | `argos_data` | none |
| `web` | Argos image, Streamlit | `argos_data`, temporary `/tmp` | private frontend |
| `worker` | Argos image, `argos-worker` | `argos_data`, temporary `/tmp` | worker egress |
| `proxy` | pinned Nginx image | temporary `/tmp` | private frontend plus host ingress bridge |

The three application services use one immutable image. Different commands preserve the existing process boundary and prevent Streamlit reruns from starting a scheduler.

## Startup and Dependency Mapping

1. Compose creates the named data volume and private networks.
2. `migrate` initializes and verifies the SQLite schema, then exits successfully.
3. `web` and `worker` start only after migration completion.
4. `web` becomes healthy when Streamlit's internal health endpoint responds.
5. `proxy` starts after web health and exposes only `127.0.0.1:8501` by default.
6. Worker liveness combines Docker process supervision with a database healthcheck; application heartbeat is visible on the Operations page.

## Persistence

- The SQLite database, WAL and shared-memory files live under `/var/lib/argos` in `argos_data`.
- Migration, web and worker use the same non-root numeric identity and volume path.
- Normal `docker compose down` retains the volume. Volume deletion is never part of the default runbook.
- The developer host must use an encrypted filesystem. Existing AES-256-GCM field protection remains active inside SQLite.
- Backup, restore rehearsal and off-host encrypted retention remain production responsibilities.

## Network Boundaries

- Nginx is the only service with a published port, bound to host loopback.
- Web and Nginx share an internal Docker network; Streamlit is not published directly. Nginx also joins a dedicated bridge required for Docker Desktop host port forwarding.
- Migration has no network.
- Worker has outbound network access because it must call public exchanges and configured providers. The Nginx ingress bridge also has a default gateway, but its configuration has only the internal web upstream. These are documented SECURITY-07 PoC exceptions; validated adapter URLs, HTTPS enforcement and read-only exchange ports remain the application controls.
- Ollama and vLLM containers are not included. Cloud providers work when their keys are configured; otherwise analysis follows the existing explicit degraded path.

## Runtime Hardening

- Application image uses a pinned Python 3.13 official-image digest and pinned uv version.
- Application processes run as a dedicated non-root UID/GID.
- Root filesystems are read-only; only named data and bounded tmpfs mounts are writable.
- All Linux capabilities are dropped and `no-new-privileges` is enabled.
- Secrets come from an ignored `.env` file and are neither copied into the image nor written in Compose.
- Nginx adds request throttling plus CSP, HSTS, `nosniff`, frame denial, referrer and permissions headers. Streamlit's documented inline/eval compatibility exception remains confined to framework assets.

## Logging and Health

- Existing web and worker JSON logs go to stdout/stderr and are collected by Docker's configured local log driver with bounded rotation.
- Nginx access logs are JSON and record normalized path without query values even though the default PoC uses development authentication.
- Web and proxy use HTTP health endpoints. Worker uses the safe database probe plus Docker process state.
- Logs must not include environment values, API keys, protected payloads or raw prompt/evidence text.

## Capacity

The existing bounded scale remains unchanged: one web process, one worker process, one SQLite writer profile and at most 20 watched markets. This PoC is not a horizontal-scaling design.

## Security Compliance

| Rule | 상태 | 설계 근거 |
|---|---|---|
| SECURITY-01 | Compliant | encrypted host prerequisite, AES-GCM protected fields and TLS provider calls |
| SECURITY-02 | Compliant | Caddy JSON access logs through Docker logging |
| SECURITY-03 | Compliant | structured web/worker logs and bounded Docker collection |
| SECURITY-04 | Compliant | Caddy header policy; CSP compatibility exception documented |
| SECURITY-05 | Compliant | no new API input; existing validation and parameter binding retained |
| SECURITY-06 | N/A | no IAM resource is created |
| SECURITY-07 | Compliant | loopback ingress and isolated networks; bounded worker egress exception documented |
| SECURITY-08 | Compliant | development-only local auth; production OIDC design unchanged |
| SECURITY-09 | Compliant | minimal pinned images, read-only root and non-root processes |
| SECURITY-10 | Compliant | image/tool pinning plus documented dependency and image scanning |
| SECURITY-11 | Compliant | proxy/web/worker/migration separation and loopback throttle boundary |
| SECURITY-12 | Compliant | ignored environment file injection and no embedded credentials |
| SECURITY-13 | Compliant | digest-pinned images and existing audit chain |
| SECURITY-14 | Compliant | health, rotated local logs and Operations status; production retention remains separate |
| SECURITY-15 | Compliant | migration gate, healthchecks, restart policy and safe process exits |

Blocking security finding은 없다.

## PBT Compliance

PBT-01 through PBT-10 are N/A for this Infrastructure Design because no business transformation or domain state machine is added. Existing property tests remain mandatory in Build and Test.

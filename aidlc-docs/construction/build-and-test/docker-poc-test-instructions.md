# Docker PoC Test Instructions

## Prerequisites

- Docker Engine 28 or compatible
- Docker Compose v2
- A local `.env` copied from `.env.example` with a newly generated 32-byte base64 `ARGOS_ENCRYPTION_KEY`
- Host loopback port 8501 or the selected `ARGOS_WEB_PORT` available

## Static and Build Gates

```bash
docker compose config --quiet
.venv/bin/pytest tests/contract/test_docker_artifacts.py
docker compose build
docker compose run --rm --no-deps proxy -t -c /etc/nginx/nginx.conf
```

Compose validation must not print resolved secret values. The application and proxy images must build from exact image digests and the application build must keep `uv.lock` unchanged.

## Runtime Smoke

```bash
docker compose up -d --wait --wait-timeout 120
docker compose ps --all
curl --fail --dump-header - --output /dev/null \
  http://127.0.0.1:8501/_stcore/health
docker compose exec worker /app/.venv/bin/argos health
```

Expected results:

- Migration exits with code 0.
- Web, worker and proxy report healthy.
- Health returns HTTP 200 through the loopback-only proxy.
- CSP, HSTS, `nosniff`, frame denial and strict referrer headers are present.
- Web/worker run as UID/GID 10001 and proxy as 101; root filesystems are read-only and all capabilities are dropped.
- The worker health command reports schema version 1, database integrity `ok` and readiness true.

## Container Vulnerability Gate

The following digest-pinned Trivy scanner version was selected after Docker Scout required an authenticated Docker account.

```bash
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v argos_trivy_cache:/root/.cache/ \
  aquasec/trivy:0.72.0@sha256:cffe3f5161a47a6823fbd23d985795b3ed72a4c806da4c4df16266c02accdd6f \
  image --scanners vuln --severity CRITICAL,HIGH --ignore-unfixed --exit-code 1 \
  argos-dcg-poc:0.1.0

docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v argos_trivy_cache:/root/.cache/ \
  aquasec/trivy:0.72.0@sha256:cffe3f5161a47a6823fbd23d985795b3ed72a4c806da4c4df16266c02accdd6f \
  image --scanners vuln --severity CRITICAL,HIGH --ignore-unfixed --exit-code 1 \
  argos-dcg-proxy:1.31.3-poc
```

Both images must report zero fixable Critical/High findings. If a finding appears, update the pinned base/tool or dependency and rebuild; do not suppress it without a reviewed exception.

## Shutdown and Data Boundary

```bash
docker compose down
```

Normal shutdown preserves `argos_data`. Do not use `down -v` unless deletion of all PoC SQLite data is explicitly intended and authorized.

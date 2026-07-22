# Docker PoC Deployment Architecture

## Topology

The host browser connects to `127.0.0.1:8501`. Docker publishes that loopback socket through a dedicated ingress bridge to Nginx on container port 8080. Nginx forwards over the separate internal frontend network to Streamlit on port 8501. Streamlit, worker and the one-shot migration service mount the same local named volume at `/var/lib/argos`. Worker joins its own egress-capable network for provider calls.

## Trust Boundaries

| Boundary | Allowed flow | Denied or excluded flow |
|---|---|---|
| host to proxy | loopback HTTP on configured PoC port | non-loopback host publication |
| proxy to web | private Docker DNS and port 8501 | direct public Streamlit port |
| web to storage | named-volume SQLite access | provider credentials and external provider calls |
| worker to storage | named-volume SQLite access | host filesystem access outside the volume |
| worker to internet | validated public exchange and configured provider URLs | private exchange/order API interfaces |
| migration | named-volume SQLite access | all network access |

## Failure and Recovery

- Migration failure prevents web and worker startup.
- Web failure does not terminate worker; Docker restarts web and proxy health reflects the failure.
- Worker failure leaves durable jobs in SQLite. Lease expiry permits safe retry after restart.
- Proxy failure removes browser access without stopping collection.
- Normal Compose recreation reuses the named volume. Recovery from volume loss requires a verified backup and is outside the PoC automation.

## Verification

- Validate Compose rendering without printing resolved secret values.
- Build the application image from `uv.lock` without lock mutation.
- Confirm all containers use non-root identities and read-only root filesystems.
- Confirm only proxy publishes a loopback port.
- Check proxy security headers and Streamlit health.
- Check migration exit status, worker health and Operations heartbeat.
- Restart the stack and confirm SQLite state persists.
- Run dependency audit, image scan and the existing Python quality suite.

## Production Boundary

The PoC is not approved for public ingress. Production still requires the existing HTTPS/OIDC Caddy design, dedicated secret delivery, encrypted host storage, central 90-day logs, backup shipping, alerting, target-host performance testing and deployment approval.

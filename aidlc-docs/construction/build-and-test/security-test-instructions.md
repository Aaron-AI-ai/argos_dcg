# Security Test Instructions

## Dependency and Supply-Chain Gates

```bash
uv lock --check
.venv/bin/pip-audit --skip-editable --progress-spinner off
uv build
.venv/bin/cyclonedx-py environment .venv/bin/python \
  --pyproject pyproject.toml \
  --mc-type application \
  --output-reproducible \
  --spec-version 1.6 \
  --output-format JSON \
  --output-file dist/argos-dcg-0.1.0.cdx.json \
  --validate
```

`pip-audit` reports the local editable `argos-dcg` distribution as skipped because it is not a PyPI dependency; every resolved third-party distribution must be audited. The release result after upgrading `cryptography` to 48.0.1 was zero known vulnerabilities.

For Docker PoC image scanning, execute the digest-pinned Trivy commands in `docker-poc-test-instructions.md`. Both the application and proxy image must contain zero fixable Critical/High findings. Docker Scout is optional because it requires a Docker account login in some installations.

## Static Security and Secret Gates

```bash
.venv/bin/ruff check .
.venv/bin/mypy src/argos_dcg
.venv/bin/pytest tests/unit/test_security.py tests/contract \
  -W error::ResourceWarning
```

Search the repository, excluding `.git`, `.venv`, generated `dist` and coverage output, for private-key headers and known provider token prefixes. Review every result; only explicit non-secret placeholders such as `replace-through-secret-management` are allowed.

## Deployment Boundary Review

- Confirm Caddy binds external HTTPS while Streamlit remains on loopback.
- Confirm HSTS, CSP, `nosniff`, frame denial and strict referrer headers remain enabled.
- The CSP `unsafe-inline` and `unsafe-eval` allowances are documented Streamlit bundle compatibility exceptions; no external script origin is permitted.
- Confirm access-log OIDC query filtering and IP masking remain present.
- Validate Caddy syntax on the production Caddy binary.
- Validate every systemd unit with `systemd-analyze verify` on the target Linux host.
- Confirm web, worker and storage environment files are owned by the intended service accounts and are not world-readable.
- Confirm the production OIDC secrets file exists with no permissions for other users.
- For the local Docker PoC, confirm Nginx alone publishes a loopback port, web remains on the internal frontend network, migration has no network and only named SQLite state is writable.

## Authentication and Abuse Tests

OIDC signature, issuer, audience, MFA, brute-force controls and session lifetime belong to the selected identity provider. Before production, verify those IdP policies and exercise unauthenticated, viewer, operator, administrator, expired-session and unauthorized-object flows. The application-side role and fail-closed cases are automated under `tests/unit/test_security.py` and `tests/ui/test_app.py`.

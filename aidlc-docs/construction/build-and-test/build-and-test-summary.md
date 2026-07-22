# Build and Test Summary

## Build Status

- **Runtime**: CPython 3.13.11
- **Build tool**: uv 0.9.5 with Hatchling
- **Lock status**: current; 107 packages resolved
- **Build**: success
- **Wheel**: `dist/argos_dcg-0.1.0-py3-none-any.whl`
- **Source distribution**: `dist/argos_dcg-0.1.0.tar.gz`
- **CycloneDX SBOM**: `dist/argos-dcg-0.1.0.cdx.json`, specification 1.6, validation passed
- **Wheel content**: 66 files; migration SQL and both console entry points included
- **Docker application image**: `argos-dcg-poc:0.1.0`, build success from pinned Python 3.13.14 digest
- **Docker proxy image**: `argos-dcg-proxy:1.31.3-poc`, build success from pinned Nginx 1.31.3 digest

## Test Execution Summary

| Suite | Result | Evidence |
|---|---:|---|
| Unit | 42 passed | domain, application, security, settings and CLI |
| Contract | 22 passed | two exchanges, seven LLM providers, evidence and Docker artifacts |
| Integration | 14 passed | encrypted SQLite, analysis pipeline and worker lifecycle |
| Property-based | 10 passed | fixed seed 20260721, shrinking enabled, stateful model included |
| Streamlit AppTest | 5 passed | startup, navigation and populated end-to-end workflows |
| Performance smoke | 1 passed | 500 rows, 20 samples, dashboard p95 0.003759 seconds |
| **Total** | **94 passed** | no warning with `ResourceWarning` promoted to error |

- **Overall branch-aware coverage**: 85.27 percent; required minimum 85 percent
- **Ruff format/lint**: pass
- **mypy strict**: pass for 61 source files
- **Dependency audit**: zero known third-party vulnerabilities
- **Resolved finding**: `cryptography` 47.0.0 was affected by `GHSA-537c-gmf6-5ccf`; upgraded and locked to 48.0.1, then re-audited
- **Secret-pattern review**: no private key or provider token found; only explicit secret-management placeholders remain
- **Compose rendering**: pass with secret-safe `config --quiet`
- **Proxy configuration**: Nginx parser pass under read-only, non-root runtime
- **Docker runtime**: migration exit 0; web, worker and proxy healthy; loopback HTTP 200 with required headers
- **Container hardening**: non-root, read-only root filesystem, all capabilities dropped for all long-running services
- **Container vulnerability scan**: digest-pinned Trivy 0.72.0 reports zero fixable Critical/High findings for application and final Nginx proxy images
- **Resolved container finding**: initial Caddy evaluation exposed nine fixable High findings; Caddy was removed from the PoC topology and the final pinned Nginx proxy re-scanned clean

## Performance Status

The scalable performance test and CI smoke pass. The 2-million-row reference-host profile and 20-market staging provider-latency benchmark were not executed in this development workspace. They remain mandatory production-release gates and are defined in `performance-test-instructions.md`.

## Security Compliance

| Rule | Status | Build/Test evidence |
|---|---|---|
| SECURITY-01 | Compliant | AES-GCM protected payloads, HTTPS-only remote providers and TLS ingress example |
| SECURITY-02 | Compliant | persistent filtered production Caddy logs and query-free Docker PoC Nginx JSON access logs |
| SECURITY-03 | Compliant | structured redacted JSON application logs and correlation IDs |
| SECURITY-04 | Compliant | all required headers; Streamlit CSP exceptions documented and origin-bounded |
| SECURITY-05 | Compliant | bounded Pydantic schemas, parameterized values and static security lint |
| SECURITY-06 | N/A | no cloud IAM policy is defined; process roles and secret files are separated |
| SECURITY-07 | N/A | host firewall and subnet policy belong to the target Operations environment; app upstream is loopback-only |
| SECURITY-08 | Compliant | fail-closed OIDC identity and server-side viewer/operator/admin authorization tests |
| SECURITY-09 | Compliant | production startup validation, generic UI errors and supported locked runtime |
| SECURITY-10 | Compliant | lock, zero Python audit, wheel/sdist, validated CycloneDX SBOM and zero fixable Critical/High findings in both final container images |
| SECURITY-11 | Compliant | dedicated security modules, authenticated web boundary and bounded provider workloads |
| SECURITY-12 | Compliant | no local passwords, environment/secret-file credentials and delegated OIDC controls |
| SECURITY-13 | Compliant | schema-safe deserialization, authenticated encryption, lock integrity and hash-linked audit |
| SECURITY-14 | N/A | app exposes tamper-evident audit and visible alarms; external alert routing is an Operations responsibility |
| SECURITY-15 | Compliant | typed external failures, transaction cleanup, top-level handlers and safe user messages |

No blocking Security Baseline finding remains in Build and Test.

## PBT Compliance

| Rule | Status | Build/Test evidence |
|---|---|---|
| PBT-01 | N/A | enforced in Functional Design; property inventory remains traceable |
| PBT-02 | N/A | enforced in Code Generation; model and cipher round trips pass |
| PBT-03 | N/A | enforced in Code Generation; numeric and ordering invariants pass |
| PBT-04 | N/A | enforced in Code Generation; normalization and persistence idempotency pass |
| PBT-05 | N/A | enforced in Code Generation; weighted-score oracle passes |
| PBT-06 | N/A | enforced in Code Generation; job/configuration state machine now passes |
| PBT-07 | N/A | enforced in Code Generation; reusable bounded domain strategies are present |
| PBT-08 | Compliant | fixed release seed logged, shrinking enabled, no PBT excluded or silently retried |
| PBT-09 | N/A | framework selection was enforced in NFR Requirements; Hypothesis is locked and integrated with pytest |
| PBT-10 | N/A | enforced in Code Generation; critical paths retain example-based tests beside properties |

No blocking PBT finding remains in Build and Test.

## Generated Instructions

- `build-instructions.md`
- `unit-test-instructions.md`
- `integration-test-instructions.md`
- `performance-test-instructions.md`
- `security-test-instructions.md`
- `docker-poc-test-instructions.md`
- `build-and-test-summary.md`

## Overall Status

- **Build**: success
- **Automated tests**: pass
- **Static and supply-chain gates**: pass
- **Ready for Operations-stage configuration**: yes
- **Ready for local Docker PoC**: yes; runtime smoke and persistence checks passed
- **Ready for production release**: conditional on the documented reference-host performance run, staging provider-latency run and target-host Caddy/systemd validation

# Argos DCG Docker PoC Code Generation Plan

This plan is the single source of truth for the Docker PoC follow-up. Application and deployment artifacts are written in the workspace root or `deploy/`; Markdown summaries remain under `aidlc-docs/`.

## Part 1 Planning Checklist

- [x] Existing unit, NFR and infrastructure artifacts loaded
- [x] Workspace root and existing project layout confirmed
- [x] Docker PoC requirements and infrastructure addenda loaded
- [x] Existing web, worker, CLI, settings and startup boundaries inspected
- [x] Exact target paths and implementation order defined
- [x] Security Baseline and PBT applicability mapped
- [x] Plan content validated
- [x] Plan approved through delegated AI-DLC decision authority

## Unit Context

- **Unit**: U-01 Argos DCG Application, Docker PoC follow-up
- **Existing processes**: Streamlit web, durable worker, maintenance CLI
- **New deployment services**: one-shot migration and local hardened proxy using existing process entry points
- **Persistence**: existing AES-GCM SQLite repository on a Docker named volume
- **External systems**: worker-only public exchanges and optional configured LLM/search providers

## Sequential Generation Plan

- [x] **Step 1 - Reproducible application image and build context**
  - Create a digest-pinned Python 3.13 Dockerfile with pinned uv, frozen lock installation and non-root runtime.
  - Create `.dockerignore` that excludes secrets, local data, VCS, tests and AI-DLC documentation from the runtime build context.

- [x] **Step 2 - Hardened local proxy and Compose orchestration**
  - Create a digest-pinned proxy image/configuration and root `compose.yaml`.
  - Define migration, web, worker and proxy startup order, named volume, private frontend network, worker egress, healthchecks and runtime hardening.

- [x] **Step 3 - Docker artifact contract tests**
  - Create offline tests for digest/version pinning, non-root image, frozen lock, loopback-only publication, migration gate, volume sharing, proxy headers and secret exclusion.

- [x] **Step 4 - Docker PoC runbook and environment guidance**
  - Extend `.env.example`, `.gitignore` and `README.md` with safe key setup, build/start/status/log/stop commands, data persistence, provider limits and production boundary.

- [x] **Step 5 - Implementation summary and completeness review**
  - Create a Markdown-only Docker PoC generation summary.
  - Verify target files, no secret values, no application code under `aidlc-docs/`, no open generation checkbox and no unrelated source behavior change.

- [x] **Step 6 - Build and Test handoff**
  - Validate Compose rendering, Caddy formatting, Docker artifact tests and existing Python quality gates.
  - Attempt image build, image scan and runtime smoke when Docker daemon access is available; record any environment blocker without weakening static gates.

## Security Generation Mapping

- SECURITY-01 through SECURITY-05: encrypted storage contract, proxy logs/headers and unchanged input validation.
- SECURITY-06: N/A because no IAM policy is generated.
- SECURITY-07: loopback-only ingress, internal frontend and documented worker egress.
- SECURITY-08 through SECURITY-09: local development auth boundary, non-root/read-only/minimal containers.
- SECURITY-10: exact image/tool versions, digests, frozen lock and vulnerability scan instructions.
- SECURITY-11 through SECURITY-15: service separation, environment-only credentials, artifact integrity, health/logging and fail-safe startup ordering.

## PBT Generation Mapping

No new business logic, inverse transformation, invariant, idempotent domain operation, oracle or mutable state model is introduced. PBT-02 through PBT-07 and PBT-10 are N/A for the new artifact tests. PBT-08 and PBT-09 remain enforced by the unchanged seeded Hypothesis/pytest Build and Test gate.

## Approval

- **Plan status**: Approved through delegated AI-DLC decision authority
- **Generation steps**: 6
- **Next action**: execute Step 1 and update its checkbox immediately

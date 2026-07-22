# Integration, Contract and UI Test Instructions

## Purpose

These suites verify module interactions without live exchanges, LLMs, Tavily, OIDC or internet access. HTTP integrations use `httpx.MockTransport`; storage and worker tests use temporary encrypted SQLite databases; UI tests use Streamlit AppTest.

## Scenarios

### Public exchange and provider contracts

- Upbit and Bithumb public market schema normalization
- 429, invalid schema and official notice behavior
- OpenAI, OpenRouter, Ollama, vLLM, Anthropic, xAI and Gemini wire mappings
- Tavily bounded evidence and untrusted-content handling
- Explicit assertion that no private trading or account method is exposed

```bash
.venv/bin/pytest tests/contract -W error::ResourceWarning
```

Expected: 18 tests pass.

### Storage, analysis and worker integration

- Encryption, idempotent persistence, audit tamper detection and backup integrity
- Deterministic event to LLM judgement to evidence to immutable report lineage
- Degraded report path when every LLM attempt fails
- Job lease recovery, heartbeat renewal, scheduler idempotency and all worker handlers

```bash
.venv/bin/pytest tests/integration -W error::ResourceWarning
```

Expected: 14 tests pass.

### Streamlit end-to-end application flow

- Fail-closed startup and secret-canary rendering
- Authorized Korean navigation for all five pages
- Populated dashboard chart/table, event raw-data drill-down and quality state
- Job-based reanalysis, report history/export/comparison and safe setting update

```bash
.venv/bin/pytest tests/ui -W error::ResourceWarning
```

Expected: 5 tests pass.

## Setup and Cleanup

No service process is required. Pytest creates storage beneath its temporary directory and closes every SQLite connection. Provider fixtures are under `tests/fixtures/`. A failure must leave the live `.data/` database untouched.

## Verification

The three commands must report 37 passes in total, no live network requests, no `ResourceWarning`, no secret value in UI/log output and no modified fixture or lock file.

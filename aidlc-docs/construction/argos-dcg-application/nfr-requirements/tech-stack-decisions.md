# U-01 Technology Stack Decisions

## Decision Principles

- Honor the required Python 3.13, local virtual environment, `uv` and Streamlit stack.
- Prefer a minimal direct dependency set and standard library capabilities where they remain clear and testable.
- Keep provider contracts behind application-owned ports rather than adopting a heavy agent framework.
- Resolve exact Python 3.13-compatible versions into committed `uv.lock`; do not use production `latest` tags.

## Core Stack

| Concern | Decision | Rationale |
|---|---|---|
| Runtime | CPython 3.13 | user-required current runtime and modern typing support |
| Environment and packages | `uv`, project `.venv`, `pyproject.toml`, `uv.lock` | fast reproducible install and exact transitive lock |
| Package layout | `src/argos_dcg` with root `tests` and `config` | Greenfield single-unit rule and import isolation |
| Build backend | Hatchling | small standards-based Python build backend |
| Web UI | Streamlit | user requirement, native charts, multipage UI and AppTest |
| Authentication | Streamlit OIDC with Authlib dependency | native `st.login`, `st.user`, `st.logout` flow |
| Validation and settings | Pydantic and pydantic-settings | strict typed external schemas and environment configuration |
| Async HTTP | httpx | one client abstraction, async support, TLS verification and MockTransport testing |
| Persistence | Python `sqlite3` with application repository adapter | zero-service local deployment, parameter binding and explicit transaction control |
| At-rest crypto | `cryptography` AES-GCM | authenticated encryption with record context as associated data |
| Data frame projection | pandas | Streamlit-compatible bounded chart and table projections |
| Scheduling and CLI | standard library monotonic loop and argparse | avoids scheduler duplication and unnecessary runtime dependencies |
| Logging | standard library logging with application JSON formatter | structured logs without framework lock-in |

Exact compatible versions are selected by `uv lock` during Code Generation and verified by Python 3.13 tests. Direct dependency constraints may bound supported major versions, while the lock file supplies exact builds.

## Exchange Integration

| Provider | Transport decision | Official contract |
|---|---|---|
| Upbit | public REST adapter for markets, trades, orderbook, ticker and candles | <https://global-docs.upbit.com/reference/api-overview> |
| Bithumb | public REST adapter for markets, trades, orderbook, ticker, candles and notices where available | <https://apidocs.bithumb.com/reference/api-%EB%A0%88%ED%8D%BC%EB%9F%B0%EC%8A%A4> |

No exchange SDK is required. Direct httpx adapters keep the endpoint allowlist visible and contract-testable. WebSocket is an extension point, not an initial requirement.

## LLM Provider Matrix

| Requested provider | Adapter mode | Contract decision |
|---|---|---|
| OpenAI | Responses REST | preferred current response endpoint with application-side Pydantic validation |
| OpenRouter | Chat Completions REST | stable normalized OpenAI-like schema and structured output where model supports it |
| Ollama | native `/api/chat` REST | local endpoint with non-streaming JSON schema format |
| vLLM | OpenAI-compatible Chat Completions REST | broadly supported server contract with configurable loopback base URL |
| Anthropic | Messages REST | native request, response and version headers with application-side schema validation |
| xAI Grok | Responses REST | current recommended interface; Chat Completions remains an optional compatibility mode |
| Google Gemini | `generateContent` REST | standard single-turn content generation with response schema where supported |

Official references:

- OpenAI Responses: <https://developers.openai.com/api/reference/resources/responses/methods/create>
- OpenRouter API: <https://openrouter.ai/docs/api/reference/overview>
- Ollama chat: <https://docs.ollama.com/api/chat>
- vLLM OpenAI-compatible server: <https://docs.vllm.ai/en/latest/serving/online_serving/openai_compatible_server/>
- Anthropic Messages: <https://platform.claude.com/docs/en/api/messages>
- xAI Responses guidance: <https://docs.x.ai/developers/model-capabilities/text/comparison>
- Gemini API: <https://ai.google.dev/api>

### Provider Design Constraints

- Shared request contains bounded system policy, normalized market context and required Judgement schema.
- Adapter translates provider-specific wire shape and returns a common raw text or structured object plus safe usage metadata.
- Pydantic validation remains mandatory even when a provider promises structured output.
- `store` is disabled where a provider supports retention control and the feature does not require provider-side state.
- Model IDs are configuration, not code constants.
- Provider secrets are environment-only and redacted.

## Evidence Search

| Source | Decision | Behavior |
|---|---|---|
| Official exchange notices | first-party notice adapter | always attempted when the exchange exposes a public notice source |
| Tavily Search | optional direct REST adapter | bounded finance or news search, no generated answer, no raw full content |
| Null evidence | built-in adapter | produces explicit disabled or degraded state without failing deterministic reporting |

Tavily official search contract: <https://docs.tavily.com/documentation/api-reference/endpoint/search>

The project does not add Tavily, LangChain or other provider SDK packages; direct httpx calls minimize dependency and keep response validation consistent.

## Testing and Quality Stack

| Concern | Decision | Gate |
|---|---|---|
| Test runner | pytest | all suites pass |
| Async tests | pytest-asyncio | strict async mode and no leaked tasks |
| Property tests | Hypothesis | PBT inventory covered, shrinking enabled, seed reported |
| Coverage | pytest-cov | core 90 percent, overall 85 percent |
| HTTP contracts | httpx MockTransport and recorded JSON fixtures | zero live network in normal tests |
| UI tests | Streamlit AppTest | auth, page, filter, state and secret-redaction behavior |
| Lint and format | Ruff | format check and lint pass |
| Type checking | mypy strict | source package has no errors |
| Vulnerability scan | pip-audit against locked environment | no unresolved applicable known vulnerability |
| SBOM | CycloneDX Python tooling | versioned JSON SBOM generated |

Hypothesis satisfies PBT-09 because it supports reusable strategies, shrinking, seed reproduction and pytest integration.

## Rejected Alternatives

| Alternative | Decision | Reason |
|---|---|---|
| LangChain, CrewAI or AutoGen as core | rejected initially | adds abstraction and dependency cost without replacing strict domain and provider validation |
| LiteLLM as the only provider layer | rejected initially | convenient but hides wire-contract differences needed for all-provider contract tests |
| SQLAlchemy ORM | rejected initially | built-in SQLite and explicit repositories are sufficient for one local Unit and reduce dependencies |
| APScheduler inside Streamlit | rejected | Streamlit rerun and multiple sessions can duplicate scheduled work |
| Celery and external broker | rejected initially | exceeds single-host load profile; JobRepository is sufficient |
| scikit-learn anomaly model | rejected initially | deterministic weighted features are explainable and avoid training or model artifact lifecycle |
| SQLCipher native dependency | rejected initially | Python 3.13 native build portability risk; application AES-GCM protects sensitive payloads |
| custom password authentication | rejected | Streamlit OIDC avoids local password storage and password-policy burden |

## Supply Chain Policy

- Dependencies come only from PyPI or an explicitly configured verified internal mirror.
- `uv.lock` is committed and `uv sync --frozen` is the build path.
- Direct dependencies must be used in production or quality tooling; unused packages are removed.
- Tool and workflow versions are pinned; a production container, if later added, uses a digest or fixed version and never `latest`.
- Vulnerability findings are evaluated before release and exceptions include owner, rationale and expiry.
- SBOM is generated from the locked environment.

## Security Compliance

| Rule group | 상태 | Decision evidence |
|---|---|---|
| SECURITY-01 through SECURITY-05 | Compliant | AES-GCM, verified httpx TLS, proxy boundary, Pydantic and parameterized sqlite3 |
| SECURITY-06 through SECURITY-09 | Compliant | public-only adapters, OIDC policy, loopback development and startup checks |
| SECURITY-10 | Compliant | uv lock, official registry, pip-audit, minimal dependencies and SBOM |
| SECURITY-11 through SECURITY-15 | Compliant | separated ports, untrusted-content validation, audit logging and typed failures |

No blocking security finding exists in the technology selection.

## PBT Compliance

- **PBT-09**: Compliant. Hypothesis is selected and included in the test dependency group.
- Other PBT rules are carried to Code Generation and Build and Test according to the enforcement table.

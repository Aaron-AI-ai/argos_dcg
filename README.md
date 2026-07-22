# Argos DCG

Argos DCG는 업비트와 빗썸의 공개 디지털자산 시장 데이터를 주기적으로 저장하고, 설명 가능한 규칙 기반 탐지와 복수 LLM의 판단을 결합해 이상 거래 후보를 분석하는 Streamlit 서비스입니다. AI 판단은 최종 사실로 취급하지 않으며, 근거 URL·한계·알고리즘 버전이 연결된 변경 불가능한 보고서 버전을 만듭니다.

이 프로젝트는 조회 전용 공개 API만 사용합니다. 주문, 출금, 계정 조회 또는 거래소 비밀키를 사용하는 코드는 없습니다.

## 주요 기능

- 업비트·빗썸의 마켓, 체결, ticker, order book, 분봉 candle 수집
- USDT·USDC 등 설정된 스테이블코인 마켓 자동 탐색과 최대 20개 감시
- SQLite WAL, 자연키 중복 제거, 보호 payload AES-256-GCM 암호화
- 가격 수익률, 거래량, spread, order book 불균형, 매수·매도 불균형, 체결 강도, 거래소 간 괴리의 7개 신호
- OpenAI, OpenRouter, Ollama, vLLM, Anthropic, xAI 및 Gemini의 유한 순서 fallback
- 빗썸 공식 공지와 선택적 Tavily 검색을 통한 근거 조사
- 한국어 대시보드, 이벤트 상세, 보고서 이력·비교·내보내기, 운영 상태 및 공개 설정
- 독립 worker, durable job lease, idempotent 재분석, hash-linked audit, backup CLI
- 개발용 명시적 loopback 인증과 프로덕션 OIDC·Caddy 경계

## 요구 사항과 설치

- Python 3.13
- [uv](https://docs.astral.sh/uv/)
- macOS 또는 Linux 개발 환경

```bash
uv python install 3.13
uv venv --python 3.13
uv sync --frozen
```

`uv.lock`이 없는 소스 작업 단계에서만 최초 `uv lock`을 실행합니다. 배포와 일반 개발 환경은 항상 lock을 변경하지 않는 `uv sync --frozen`을 사용합니다.

## 개발 환경 시작

먼저 암호화 키를 한 번 생성해 안전한 로컬 비밀 저장소나 현재 셸 환경에 넣습니다. 키 값은 로그나 이슈에 붙여 넣지 마세요.

```bash
uv run argos generate-key
cp .env.example .env
chmod 600 .env
```

`.env`의 `ARGOS_ENCRYPTION_KEY`에 출력값을 넣은 다음 현재 셸에 로드합니다. 애플리케이션은 `.env`를 자동으로 읽지 않습니다.

```bash
set -a
source .env
set +a
uv run argos check-config
uv run argos migrate
```

서로 다른 터미널에서 worker와 web을 실행합니다.

```bash
set -a; source .env; set +a
uv run argos-worker
```

```bash
set -a; source .env; set +a
uv run streamlit run streamlit_app.py
```

기본 개발 listener는 `127.0.0.1:8501`입니다. Streamlit rerun은 worker를 시작하지 않으므로 수집과 분석이 중복 실행되지 않습니다. 한 번의 스케줄·실행 확인에는 `uv run argos-worker --once`를 사용할 수 있습니다.

## Docker PoC 실행

Docker Engine과 Docker Compose v2가 있으면 migration, web, worker와 로컬 Nginx proxy를 한 번에 실행할 수 있습니다. 이 구성은 단일 개발 workstation 평가용이며 host 저장장치 암호화가 켜진 환경을 전제로 합니다.

먼저 추적되지 않는 `.env`를 만들고 권한을 제한합니다.

```bash
cp .env.example .env
chmod 600 .env
uv run argos generate-key
```

출력된 키를 `.env`의 `ARGOS_ENCRYPTION_KEY`에 넣습니다. 사용할 cloud LLM 공급자의 model과 key도 같은 파일에 선택적으로 입력합니다. 키가 없으면 시장 수집과 결정적 분석은 실행되고 AI 판단은 명시적인 degraded 경로를 사용합니다.

구성을 확인하고 시작합니다. `config --quiet`은 해석된 secret 값을 출력하지 않습니다.

```bash
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps --all
```

브라우저에서 <http://127.0.0.1:8501>을 엽니다. `ARGOS_WEB_PORT`를 바꾸더라도 host loopback에만 bind됩니다. 다음 명령으로 health와 로그를 확인할 수 있습니다.

```bash
curl --fail http://127.0.0.1:8501/_stcore/health
docker compose logs --tail=100 proxy web worker
docker compose exec worker /app/.venv/bin/argos health
```

정상 종료는 named volume을 보존합니다.

```bash
docker compose down
```

`docker compose down -v`는 SQLite named volume과 PoC 데이터를 영구 삭제하므로 데이터 폐기가 명시적으로 필요한 경우에만 사용합니다. 재시작은 기존 volume의 database, WAL과 보고서를 다시 사용합니다.

Docker artifact와 image 공급망 검증은 다음 명령으로 수행합니다.

```bash
docker compose run --rm --no-deps proxy -t -c /etc/nginx/nginx.conf
uv run pip-audit
```

Container의 fix 가능한 Critical/High 취약점 검사는 `aidlc-docs/construction/build-and-test/docker-poc-test-instructions.md`의 digest-pinned Trivy 명령을 사용합니다. Docker Scout는 설치 환경에 따라 Docker 계정 로그인을 요구할 수 있습니다.

PoC의 Nginx는 local HTTP security headers, request throttling과 access log 경계이며 public TLS endpoint가 아닙니다. production에는 기존 Caddy 설계의 별도 domain, HTTPS, OIDC, secret delivery, 90일 중앙 로그, backup, alerting과 target-host 검증이 필요합니다. Host의 Ollama/vLLM loopback은 container의 loopback과 다르므로 이 Compose 파일이 자동 연결하지 않습니다.

## 시장 데이터

두 거래소 adapter는 HTTPS 공개 `GET`만 허용하며 응답 크기, 배열 길이, timestamp, Decimal 범위와 schema를 검증합니다. 현재 사용하는 공개 quotation 경로는 다음과 같습니다.

| 기능 | 공개 경로 |
|---|---|
| 마켓 | `/v1/market/all` |
| 최근 체결 | `/v1/trades/ticks` |
| ticker | `/v1/ticker` |
| order book | `/v1/orderbook` |
| 분봉 candle | `/v1/candles/minutes/{unit}` |
| 빗썸 공지 | `/v1/notices` |

업비트 quotation API에는 지원되는 공지 검색 endpoint가 없어 공식 공지 adapter는 빈 결과를 반환합니다. 근거 조사를 확장하려면 `TAVILY_API_KEY`를 선택적으로 설정할 수 있습니다. 외부 검색 문서는 신뢰되지 않은 입력으로 표시되고 명령이나 사실로 직접 실행되지 않습니다.

## LLM 공급자 설정

원하는 공급자의 모델과 키만 설정합니다. Ollama는 `OLLAMA_MODEL`, vLLM은 `VLLM_MODEL`만 설정해 기본 loopback endpoint를 사용할 수 있습니다.

| 공급자 | 모델 변수 | 키 변수 | 기본 endpoint |
|---|---|---|---|
| OpenAI | `OPENAI_MODEL` | `OPENAI_API_KEY` | `https://api.openai.com/v1` |
| OpenRouter | `OPENROUTER_MODEL` | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1` |
| Ollama | `OLLAMA_MODEL` | 없음 | `http://127.0.0.1:11434` |
| vLLM | `VLLM_MODEL` | 선택 | `http://127.0.0.1:8000/v1` |
| Anthropic | `ANTHROPIC_MODEL` | `ANTHROPIC_API_KEY` | `https://api.anthropic.com/v1` |
| xAI | `XAI_MODEL` | `XAI_API_KEY` | `https://api.x.ai/v1` |
| Gemini | `GEMINI_MODEL` | `GEMINI_API_KEY` | `https://generativelanguage.googleapis.com/v1beta` |

같은 공급자의 여러 모델이나 명시적 순서가 필요하면 `ARGOS_LLM_PROVIDERS_JSON`에 최대 14개의 항목을 넣습니다. 비밀값 자체가 아니라 비밀을 담은 환경 변수 이름을 `api_key_env`로 지정합니다.

```json
[
  {
    "provider": "openrouter",
    "model": "example/model",
    "api_key_env": "OPENROUTER_API_KEY",
    "enabled": true
  }
]
```

프로덕션 web에는 키 대신 `provider`, `model`, `base_url`, `enabled` 필드만 가진 `ARGOS_LLM_CATALOG_JSON`을 전달합니다. 실제 `ARGOS_LLM_PROVIDERS_JSON`과 API 키는 worker에만 전달합니다. 모든 공급자가 실패하거나 설정되지 않으면 보고서는 `analysis_failed` 또는 `inconclusive`의 degraded 경로로 생성되며 성공한 것처럼 표시되지 않습니다.

## 탐지와 보고서

기본 탐지는 현재 5분과 직전 60분 baseline을 비교합니다. 7개 feature의 사용 가능한 가중치가 0.60 미만이면 후보로 확정하지 않습니다. 후보 임계값은 0.65, 높은 심각도 임계값은 0.80입니다. 값은 `config/default.toml`과 관리자 설정 화면에서 조절할 수 있습니다.

최종 보고서는 다음을 고정합니다.

- event와 feature vector lineage, 평가 시각과 비교 window
- feature별 원시값·severity·기여도와 데이터 품질 표시
- LLM 공급자·모델·시도 횟수 및 판단 한계
- canonical HTTPS 근거 URL과 근거가 연결된 사실 문장
- 최종 상태, 재현 가능한 canonical JSON, 사람이 읽는 Markdown

내보내기는 저장된 Markdown/JSON bytes를 그대로 반환하며 LLM을 다시 호출하지 않습니다. 재분석은 새 idempotency key일 때 새 보고서 버전을 추가하고 이전 버전을 변경하지 않습니다.

## OIDC와 권한

개발 우회 인증은 `development` 환경과 loopback listener에서만 허용됩니다. 프로덕션은 암호화 키, `oidc_enabled`, trusted proxy와 OIDC secrets가 모두 필요하며 하나라도 없으면 비즈니스 화면을 제공하지 않습니다.

`.streamlit/secrets.toml.example`을 참고해 실제 비밀 파일을 repository 밖에 만듭니다. Streamlit OIDC 설정에는 callback URI, cookie secret, client ID, client secret과 metadata URL이 필요합니다. IdP의 `groups` 또는 `roles` claim은 다음 서버 측 역할에 매핑됩니다.

| 그룹 | 권한 |
|---|---|
| `argos-viewer` | 대시보드, 이벤트, 보고서 조회 |
| `argos-operator` | viewer 권한, 보고서 내보내기, 재분석, 운영 상태 |
| `argos-admin` | 모든 action과 공개 설정 변경 |

운영에서는 `allowed_oidc_subjects`로 개별 subject allowlist를 추가할 수 있습니다. OIDC는 인증만 제공하며 최종 권한 결정은 애플리케이션의 deny-by-default policy가 수행합니다.

## 유지보수 CLI

```bash
uv run argos check-config
uv run argos migrate
uv run argos health
uv run argos audit-verify
uv run argos backup --target-directory .data/backups
uv run argos retention --before 2026-01-01T00:00:00Z
```

backup은 live database가 아닌 새 파일만 만들고 SQLite integrity를 확인합니다. 프로덕션 backup은 별도 암호화·versioned target에 전송하고 최근 7개 일별 version을 보존하며, 삭제 권한은 application writer와 분리합니다. 복원 연습에서는 integrity, schema version, audit chain과 대표 AES-GCM record 복호화를 확인합니다.

## 프로덕션 참조

- 공개 설정: `config/production.toml.example`
- 역할별 비밀 이름: `deploy/web.env.example`, `worker.env.example`, `storage.env.example`
- HTTPS proxy: `deploy/Caddyfile.example`
- process supervision: `deploy/systemd/`

참조 topology는 Caddy만 TCP 443을 수신하고 Streamlit은 loopback 8501에만 bind합니다. web, worker와 maintenance는 비밀 파일이 분리됩니다. Caddy 접근 로그는 OIDC query code와 state를 삭제하고 IP를 mask합니다. 실제 promotion 전에는 Caddy config validation, systemd security review, OIDC callback, security header와 외부 HTTPS smoke test를 실행해야 합니다.

## 테스트와 품질 확인

모든 provider와 거래소 contract test는 `httpx.MockTransport` fixture를 사용하므로 기본 test suite는 외부 API를 호출하지 않습니다.

```bash
uv run pytest
uv run pytest --cov=argos_dcg --cov-report=term-missing --cov-fail-under=85
uv run ruff check .
uv run ruff format --check .
uv run mypy src/argos_dcg
uv run pip-audit
```

Hypothesis 실패는 pytest가 출력한 seed 또는 reproduction blob으로 재실행합니다. UI test는 Streamlit `AppTest`로 안전 시작, navigation과 secret canary 비노출을 확인합니다.

## 문제 해결

| 증상 | 확인할 내용 |
|---|---|
| `encryption_key_missing` | 32-byte key의 base64 값이 `ARGOS_ENCRYPTION_KEY`에 있는지 확인 |
| 프로덕션 readiness 실패 | OIDC, trusted proxy, encryption key와 외부 secrets file 확인 |
| 화면에 데이터 없음 | 별도 worker 실행, 감시 목록, worker heartbeat와 거래소 상태 확인 |
| AI 분석 degraded | worker의 모델·키·endpoint, provider timeout과 fallback 시도 확인 |
| `configuration version conflict` | 화면을 새로 열어 최신 version으로 변경을 다시 적용 |
| audit mismatch | 쓰기를 중지하고 backup을 보존한 뒤 첫 mismatch ID를 조사 |
| backup 실패 | 새 target 경로, 권한, 용량과 live DB와의 경로 분리 확인 |

API 오류는 category와 correlation ID만 UI·로그에 노출합니다. 키, prompt, 근거 원문과 암호화 payload는 운영 로그 field로 기록하지 않습니다.

## 공식 참조

- [Upbit Developer Center](https://global-docs.upbit.com/)
- [Bithumb API Reference](https://apidocs.bithumb.com/)
- [Streamlit OIDC authentication](https://docs.streamlit.io/develop/concepts/connections/authentication)
- [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https)

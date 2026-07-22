# Argos DCG 요구사항

## 1. 의도 분석

- **요청 유형**: New Project
- **요청 명확성**: 핵심 목표와 기술 스택은 명확하고 운영 경계는 AI 위임 결정으로 보완됨
- **초기 범위**: System-wide, multiple components
- **초기 복잡도**: Complex
- **분석 깊이**: Comprehensive
- **제품 목표**: 국내 거래소의 스테이블코인 및 디지털 자산 공개 시장 데이터를 주기적으로 수집하고 시각화하며, 설명 가능한 이상 탐지와 AI 에이전트의 맥락 판단 및 근거 조사를 결합해 검토 가능한 최종 분석 보고서를 제공하는 한국어 웹서비스

## 2. 성공 기준

1. 사용자가 로컬 Python 3.13 가상환경에서 `uv`로 설치하고 Streamlit UI와 독립 워커를 실행할 수 있다.
2. Upbit와 Bithumb의 공개 API에서 선택한 시장의 체결, 호가, 시세 또는 캔들을 정규화하여 중복 없이 주기 저장한다.
3. 저장 데이터의 가격, 거래량, 스프레드, 호가 불균형, 체결 빈도 변화를 그래프로 조회할 수 있다.
4. 설명 가능한 통계 탐지가 이상 후보와 수치 근거를 만들고, 선택한 LLM이 정상, 의심, 판단 불충분 중 하나로 판정한다.
5. 에이전트가 공식 거래소 공지 및 구성된 검색 공급자에서 원인 후보와 근거 URL을 수집하여 출처가 연결된 보고서를 저장한다.
6. OpenRouter, Ollama, vLLM, OpenAI, Anthropic Claude, xAI Grok, Google Gemini 중 어느 하나를 설정으로 선택할 수 있고 순서화된 fallback을 구성할 수 있다.
7. 네트워크와 LLM을 모킹한 테스트, Streamlit UI 테스트, 통합 테스트, 속성 기반 테스트가 반복 가능하게 통과한다.

## 3. 사용자와 주요 시나리오

### 3.1 사용자

- **시장 분석가**: 감시 시장과 기간을 선택하고 차트, 이상 이벤트, 보고서 및 출처를 검토한다.
- **운영 관리자**: 거래소와 LLM 설정, 수집 주기, 보존 기간, 인증 및 암호화 키를 관리하고 상태와 실패 로그를 확인한다.

### 3.2 정상 흐름

1. 워커가 설정된 거래소와 시장 목록을 확인한다.
2. 워커가 공개 체결, 호가, 시세 및 캔들 데이터를 호출 제한 안에서 가져온다.
3. 어댑터가 공급자 응답을 공통 도메인 모델로 검증 및 정규화한다.
4. 저장소가 자연키를 이용해 중복을 제거하고 암호화하여 저장한다.
5. 특징 계산기가 기준 창과 현재 창의 통계 특징 및 데이터 품질을 계산한다.
6. 결정적 탐지기가 임계값을 넘는 후보와 설명 가능한 점수 기여도를 생성한다.
7. AI 에이전트가 후보를 판단하고 필요한 근거를 검색하며 출처가 있는 최종 보고서를 만든다.
8. Streamlit UI가 시장 차트, 탐지 상태, 공급자 상태, 근거 및 저장 보고서를 표시한다.

### 3.3 실패 및 경계 흐름

- 거래소의 429 또는 일시 장애에는 `Retry-After`를 존중하는 제한된 지수 백오프를 적용하고 다른 시장의 수집은 계속한다.
- 스키마 불일치, 음수 가격, 잘못된 시각, 역전된 호가 등은 격리하고 데이터 품질 이벤트로 기록한다.
- 동일 체결 또는 동일 스냅샷 재수집은 idempotent upsert로 중복 저장하지 않는다.
- LLM 또는 검색 공급자 실패 시 결정적 탐지 결과와 실패 상태를 포함한 축소 보고서를 생성한다.
- 근거가 부족하면 원인을 확정하지 않고 `판단 불충분`으로 표시한다.
- 구성되지 않은 LLM 공급자는 UI에서 사용할 수 없음으로 표시하고 비밀값을 노출하지 않는다.
- 모든 거래소 접근은 공개 읽기 전용이며 주문, 출금, 입금, 개인 자산 및 개인 주문 API는 호출하지 않는다.

## 4. 기능 요구사항

### 데이터 수집 및 저장

- **FR-001 거래소 추상화**: 시스템은 거래 페어 조회, 최근 체결, 호가, 티커, 캔들 및 공지 조회를 표현하는 거래소 포트를 제공해야 한다.
- **FR-002 Upbit 지원**: 시스템은 Upbit 공개 Quotation API의 시장 목록, 체결, 호가, 티커 및 캔들 데이터를 수집해야 한다.
- **FR-003 Bithumb 지원**: 시스템은 Bithumb Public API의 시장 목록, 체결, 호가, 티커 및 캔들 데이터를 수집해야 한다.
- **FR-004 읽기 전용 제한**: 코드와 구성은 주문, 계정, 입출금 및 Private API 호출을 제공하지 않아야 한다.
- **FR-005 시장 선택**: 시스템은 KRW 기반 스테이블코인 페어를 동적으로 발견하고 사용자가 허용 목록에 다른 페어를 추가할 수 있어야 한다.
- **FR-006 주기 실행**: 독립 워커는 기본 60초 간격으로 최대 20개 시장을 수집하며 주기는 10초부터 24시간까지 설정 가능해야 한다.
- **FR-007 호출 제어**: 거래소별 속도 제한, timeout, retry, backoff, circuit-break 상태를 적용해야 한다.
- **FR-008 공통 모델**: 모든 외부 응답은 UTC aware timestamp, Decimal 기반 가격과 수량, 거래소, 시장, 방향 및 공급자 식별자를 포함하는 검증된 공통 모델로 정규화되어야 한다.
- **FR-009 중복 제거**: 거래소 거래 ID 또는 안정적인 합성 자연키로 체결을 중복 제거하고 스냅샷 저장을 idempotent하게 처리해야 한다.
- **FR-010 암호화 저장**: 시장 수치 payload, 이상 이벤트, 근거 및 보고서 본문은 환경에서 주입된 키로 애플리케이션 수준 암호화 후 SQLite에 저장해야 한다. 테스트는 메모리 저장소를 사용할 수 있다.
- **FR-011 보존 정책**: 기본 90일보다 오래된 원시 스냅샷과 체결을 정리하고 이상 이벤트와 보고서는 별도 보존 설정을 따라야 한다.

### 분석 및 에이전트

- **FR-012 특징 계산**: 가격 수익률, robust z-score, 거래량 급증, 매수/매도 비율, 스프레드, 호가 불균형, 체결 빈도 및 데이터 신선도를 계산해야 한다.
- **FR-013 설명 가능한 후보 탐지**: 탐지기는 특징별 점수 기여, 전체 점수, 사용 임계값, 기준 창, 현재 창 및 데이터 품질 상태를 저장해야 한다.
- **FR-014 판정 상태**: 각 이상 후보는 `normal`, `suspicious`, `inconclusive`, `analysis_failed` 중 하나와 0부터 1 사이의 신뢰도를 가져야 한다.
- **FR-015 LLM 공급자 추상화**: 공통 채팅 포트는 OpenRouter, Ollama, vLLM, OpenAI, Anthropic, xAI, Gemini 어댑터를 동일한 입력 및 구조화 출력 계약으로 호출해야 한다.
- **FR-016 공급자 선택과 fallback**: 운영자는 기본 공급자, 모델, base URL, timeout 및 fallback 순서를 설정할 수 있어야 하며 요청별 공급자와 모델을 감사 기록에 남겨야 한다.
- **FR-017 안전한 구조화 출력**: LLM 출력은 엄격한 스키마로 검증하고 프롬프트 텍스트가 판정 필드나 출처 URL을 임의로 주입하지 못하게 해야 한다.
- **FR-018 근거 조사**: 에이전트는 거래소 공식 공지와 구성된 검색 포트에서 탐지 시각 주변의 사건을 조회하고 제목, URL, 게시 시각, 출처, 짧은 발췌문 및 조회 시각을 저장해야 한다.
- **FR-019 출처 검증**: 보고서의 외부 사실 주장은 저장된 근거 ID를 참조해야 하며 확인되지 않은 주장은 가설로 명시해야 한다.
- **FR-020 축소 모드**: LLM 또는 검색 기능이 없거나 실패해도 결정적 특징과 탐지 근거로 보고서를 완성하고 degraded 이유를 표시해야 한다.

### 보고서 및 Streamlit UI

- **FR-021 최종 보고서**: 보고서는 요약, 시장과 시간 범위, 데이터 품질, 이상 점수, 판정, 원인 가설, 반대 근거, 출처, 제한사항, 생성 공급자 및 모델을 포함해야 한다.
- **FR-022 보고서 형식**: 저장 보고서는 Markdown과 JSON으로 조회 및 내려받을 수 있어야 한다.
- **FR-023 대시보드**: Streamlit은 거래소, 시장, 기간 필터와 가격, 거래량, 스프레드, 호가 불균형 차트 및 최근 수집 상태를 제공해야 한다.
- **FR-024 이상 이벤트 화면**: 이벤트 목록에서 상태, 점수, 신뢰도, 특징 기여도, LLM 판정, 근거 및 보고서로 drill-down할 수 있어야 한다.
- **FR-025 설정 상태**: UI는 LLM 및 검색 공급자의 사용 가능 여부와 안전한 비민감 설정만 표시해야 하며 API 키 자체는 절대 표시하지 않아야 한다.
- **FR-026 수동 실행**: 권한이 있는 사용자는 선택한 이벤트의 분석 또는 보고서 생성을 재시도할 수 있어야 하며 중복 요청은 동일 작업키로 제어해야 한다.
- **FR-027 운영 상태**: 수집 성공 시각, 지연, 실패 횟수, rate-limit 상태, 대기 작업, 마지막 분석 결과 및 저장소 상태를 표시해야 한다.
- **FR-028 한국어 기본값**: UI와 보고서는 한국어를 기본으로 사용하고 코드, 구성 키 및 도메인 스키마는 영어로 유지해야 한다.

## 5. 비기능 요구사항

### 기술 및 구조

- **NFR-001 런타임**: CPython 3.13과 프로젝트 로컬 `.venv`를 사용해야 한다.
- **NFR-002 패키지 관리**: `uv`와 `pyproject.toml`을 사용하고 모든 직접 및 전이 의존성을 `uv.lock`에 고정해야 한다.
- **NFR-003 프런트엔드**: Streamlit multipage 또는 명확히 분리된 page module 구조를 사용해야 한다.
- **NFR-004 분리 실행**: UI 프로세스와 주기 워커를 분리하고 UI rerun이 워커를 중복 시작하지 않아야 한다.
- **NFR-005 포트와 어댑터**: 거래소, LLM, 검색, 시계, 저장소를 프로토콜로 분리하여 fake와 mock으로 교체 가능해야 한다.

### 성능, 신뢰성 및 데이터 품질

- **NFR-006 수집 성능**: 정상 API 지연에서 20개 시장의 한 수집 주기를 30초 안에 완료해야 한다.
- **NFR-007 UI 성능**: 로컬 기본 데이터셋에서 핵심 대시보드 조회의 p95 렌더링 시간을 2초 이하로 유지해야 한다.
- **NFR-008 신뢰성**: 외부 호출은 명시적 timeout, 제한된 retry, backoff 및 오류 분류를 사용하고 오류가 다른 거래소 또는 시장으로 전파되지 않아야 한다.
- **NFR-009 정밀도**: 가격과 수량은 부동소수점 누적 오차를 피하도록 Decimal로 파싱하고 직렬화 왕복 정밀도를 테스트해야 한다.
- **NFR-010 시간**: 내부 시각은 UTC aware datetime으로 저장하고 UI에서 명시적으로 Asia/Seoul로 변환해야 한다.
- **NFR-011 재현성**: 각 탐지는 알고리즘 버전, 설정 snapshot, 입력 시간 범위, LLM 공급자와 모델 및 근거 ID를 저장해야 한다.

### 보안 및 개인정보

- **NFR-012 전송 암호화**: 모든 외부 HTTP 연결은 인증서 검증이 활성화된 TLS 1.2 이상을 사용해야 한다.
- **NFR-013 저장 암호화**: 저장 payload와 보고서는 환경 또는 비밀 관리 시스템에서 주입된 회전 가능한 암호화 키로 암호화해야 하며 키가 소스, 로그, DB에 저장되면 안 된다.
- **NFR-014 비밀 관리**: API 키, OIDC secret, cookie secret 및 암호화 키는 환경변수 또는 배포 비밀 저장소에서만 주입하고 마스킹 및 로그 redaction을 적용해야 한다.
- **NFR-015 인증**: 로컬 개발은 loopback으로 제한할 수 있고 운영 배포는 Streamlit OIDC를 통해 인증된 사용자만 접근해야 한다. 역할 및 허용 이메일 또는 그룹은 서버 측에서 검사해야 한다.
- **NFR-016 웹 경계**: 운영 reverse proxy는 HTTPS 강제, 접근 로그, request limit, rate limit과 CSP, HSTS, `nosniff`, frame denial, strict referrer policy 헤더를 적용해야 한다.
- **NFR-017 입력 검증**: 시장 코드, 공급자, 모델, URL, 시간 범위 및 사용자 텍스트는 Pydantic 스키마, allowlist 및 길이 제한으로 검증하고 SQL은 parameter binding만 사용해야 한다.
- **NFR-018 감사 무결성**: 설정 변경과 수동 분석 작업은 actor, 시각, 이전값, 이후값을 hash-chain append-only 감사 이벤트로 남기며 운영 로그는 최소 90일 보존해야 한다.
- **NFR-019 최소 권한**: 서비스는 읽기 전용 공개 거래소 API만 사용하고 검색 및 LLM 키에는 필요한 최소 권한만 부여해야 한다.
- **NFR-020 안전한 실패**: 외부 호출, DB 및 파일 I/O 예외는 최상위 경계에서 처리하고 내부 경로, stack trace, secret을 사용자에게 표시하지 않아야 한다.
- **NFR-021 공급망**: 취약점 검사, SBOM 생성, 고정된 도구 및 이미지 버전, 사용하지 않는 의존성 검사를 빌드 지침에 포함해야 한다.

### 테스트 및 유지보수

- **NFR-022 테스트 러너**: pytest를 기본으로 사용하고 단위, 계약, 통합, Streamlit AppTest 및 end-to-end smoke 테스트를 구분해야 한다.
- **NFR-023 속성 기반 테스트**: Hypothesis를 사용하여 Decimal 직렬화 왕복, 정규화 범위, 중복 제거 idempotence, 점수 범위, 시각 변환 및 상태 전이 불변식을 검증해야 한다.
- **NFR-024 격리성**: 자동 테스트는 실제 거래소, LLM 또는 검색 API 호출 없이 recorded fixture 또는 mock transport로 실행되어야 한다.
- **NFR-025 커버리지**: 핵심 도메인과 애플리케이션 모듈의 line coverage 90% 이상, 전체 프로젝트 85% 이상을 유지해야 한다.
- **NFR-026 정적 품질**: Ruff format과 lint, mypy strict 검사를 CI와 로컬 검증에 포함해야 한다.
- **NFR-027 접근성**: 핵심 화면은 색만으로 상태를 전달하지 않고 label, 표 대안 및 키보드 사용 가능한 기본 Streamlit widget을 사용해야 한다.
- **NFR-028 문서화**: README는 설치, 구성, 보안, 공급자별 설정, 워커 및 UI 실행, 테스트, 장애 해결을 포함해야 한다.

## 6. 데이터 개체

| 개체 | 핵심 필드 | 보존 및 무결성 |
|---|---|---|
| Market | exchange, symbol, base, quote, active | 거래소와 symbol 유일성 |
| Trade | exchange, market, trade_id, occurred_at, price, quantity, side | 자연키 중복 제거, 암호화 payload |
| OrderBookSnapshot | exchange, market, captured_at, bids, asks | 시장과 시각 유일성, 암호화 payload |
| TickerSnapshot | exchange, market, captured_at, price, volume | 시장과 시각 유일성, 암호화 payload |
| Candle | exchange, market, interval, opened_at, OHLCV | 간격과 시작 시각 유일성 |
| FeatureVector | market, window, values, quality | 알고리즘 및 설정 버전 포함 |
| AnomalyEvent | event_id, score, contributions, status, confidence | 입력 범위와 작업키 유일성 |
| Evidence | source, url, title, published_at, excerpt, retrieved_at | URL 정규화 및 content hash |
| AnalysisReport | event_id, markdown, structured_json, provider, model | 암호화, immutable version |
| AuditEvent | actor, action, before, after, occurred_at, hash | append-only hash chain |

## 7. 이상 탐지 및 보고서 판정 원칙

- 탐지 점수는 0부터 1 범위로 정규화하며 각 특징의 기여도가 전체 점수로 추적 가능해야 한다.
- robust z-score는 기준 표본이 부족하거나 MAD가 0일 때 명시된 fallback을 사용하고 이를 품질 플래그로 기록해야 한다.
- LLM은 통계 점수를 변경하지 않고 별도의 판정, 신뢰도, 가설 및 필요한 근거 질의만 생성해야 한다.
- 최종 `suspicious` 판정은 결정적 후보가 존재하고 유효한 LLM 구조화 출력 또는 명시적 규칙 fallback이 있을 때만 가능하다.
- 출처가 없는 외부 사건, 인과관계 또는 시장조작 주장은 확정적으로 표현하지 않는다.
- 서비스 출력은 투자 자문이나 불법행위의 법적 확정 판단이 아니며 분석 보조 자료라는 제한사항을 포함한다.

## 8. 외부 연동 기준

- Upbit는 공개 Quotation API를 사용한다. 공식 개요는 거래 페어, 체결, 티커, 캔들, 호가를 인증 없이 읽기 전용으로 제공한다고 명시한다: <https://global-docs.upbit.com/reference/api-overview>
- Bithumb는 공개 REST API를 사용한다. 공식 개요는 시장, 체결, 티커, 캔들, 호가 및 공지 조회를 인증 없이 제공한다고 명시한다: <https://apidocs.bithumb.com/reference/api-%EB%A0%88%ED%8D%BC%EB%9F%B0%EC%8A%A4>
- 운영 인증은 Streamlit의 OIDC 지원인 `st.login`, `st.user`, `st.logout`을 사용한다: <https://docs.streamlit.io/develop/concepts/connections/authentication>
- LLM과 검색 공급자의 base URL, 모델명 및 자격 증명은 코드에 고정하지 않고 설정 스키마로 검증한다.

## 9. 범위 제외

- 자동 매매, 주문 생성 또는 취소
- 개인 거래소 자산, 개인 주문, 입출금 및 Travel Rule 데이터 접근
- 이상 거래의 법적 확정, 제재 또는 계정 차단 자동화
- 공개 회원가입, 결제, 다중 테넌트 과금
- 초저지연 HFT, 전체 거래소 order-by-order 장기 보관
- 외부 이메일, Slack, SMS 알림의 초기 구현
- 운영 클라우드 인프라의 특정 공급자 확정

## 10. 인수 기준 및 추적성

| 인수 기준 | 관련 요구사항 | 검증 증거 |
|---|---|---|
| 두 거래소 fixture가 동일 도메인 모델로 변환됨 | FR-001, FR-002, FR-003, FR-008 | 어댑터 계약 테스트 |
| private 및 order API 호출 경로가 없음 | FR-004 | 정적 검색과 허용 endpoint 테스트 |
| 반복 수집이 행 수를 중복 증가시키지 않음 | FR-009 | 예제 및 Hypothesis idempotence 테스트 |
| 저장 파일에 원문 가격 payload와 보고서 문구가 평문으로 나타나지 않음 | FR-010, NFR-013 | 암호화 통합 테스트 |
| 이상 점수, 특징 기여, 판정 및 근거가 report로 연결됨 | FR-012부터 FR-021 | end-to-end pipeline 테스트 |
| 요청된 7개 LLM 선택지가 구성 및 factory에서 모두 해석됨 | FR-015, FR-016 | provider matrix 단위 테스트 |
| LLM과 검색이 실패해도 degraded 보고서가 저장됨 | FR-020 | fault injection 통합 테스트 |
| Streamlit에서 차트, 상태, 이벤트, 보고서가 렌더링됨 | FR-023부터 FR-027 | Streamlit AppTest |
| 전체 품질 게이트가 충족됨 | NFR-022부터 NFR-026 | pytest, coverage, Hypothesis, Ruff, mypy 결과 |

## 11. Security Compliance

| Rule | 상태 | 요구사항 단계 근거 |
|---|---|---|
| SECURITY-01 | Compliant | NFR-012와 NFR-013에 전송 및 저장 암호화 정의 |
| SECURITY-02 | Compliant | NFR-016에 운영 reverse proxy 접근 로그 정의 |
| SECURITY-03 | Compliant | FR-027, NFR-018, NFR-020에 구조화 운영 및 감사 로그 정의 |
| SECURITY-04 | Compliant | NFR-016에 필수 보안 헤더 정의 |
| SECURITY-05 | Compliant | NFR-017에 스키마, allowlist, 길이, parameter binding 정의 |
| SECURITY-06 | Compliant | NFR-019에 공개 읽기 전용 및 최소 권한 정의 |
| SECURITY-07 | N/A | 특정 인프라는 아직 선택하지 않았고 deny-by-default 제약은 Infrastructure Design에서 평가 |
| SECURITY-08 | Compliant | NFR-015에 OIDC와 서버 측 역할 및 허용 목록 검사 정의 |
| SECURITY-09 | Compliant | NFR-020, NFR-021에 안전한 오류 및 지원 버전, 고정 의존성 정의 |
| SECURITY-10 | Compliant | NFR-002와 NFR-021에 lock, 취약점 검사, SBOM 정의 |
| SECURITY-11 | Compliant | NFR-004, NFR-005, NFR-016과 실패 시나리오에 분리, 제한, 오용 방지 정의 |
| SECURITY-12 | Compliant | NFR-014와 NFR-015에 비밀 관리와 OIDC 정의; 자체 비밀번호는 저장하지 않음 |
| SECURITY-13 | Compliant | FR-008, FR-017, NFR-018, NFR-021에 검증, 무결성, 감사 정의 |
| SECURITY-14 | Compliant | FR-027과 NFR-018에 운영 상태, 보안 감사, 90일 보존 정의 |
| SECURITY-15 | Compliant | FR-007, FR-020, NFR-008, NFR-020에 예외 처리와 fail-safe 정의 |

차단 보안 finding은 없습니다. SECURITY-07은 특정 배포 인프라가 아직 정의되지 않아 이 단계에서는 적용 대상이 아닙니다.

## 12. PBT Compliance

Requirements Analysis는 PBT 확장의 적용 단계가 아닙니다. PBT-01은 Functional Design, PBT-09는 NFR Requirements, 나머지는 Code Generation과 Build and Test에서 평가합니다. 이 단계의 PBT-01부터 PBT-10은 모두 N/A이며, NFR-023에 전체 적용 의무를 선행 요구사항으로 기록했습니다.

## 13. 핵심 결정 요약

- 공개 읽기 전용 시장 데이터만 사용하며 거래 기능은 제공하지 않는다.
- Upbit와 Bithumb를 함께 지원하고 공통 포트로 추가 거래소를 확장할 수 있게 한다.
- Streamlit UI와 독립 워커를 분리하고 암호화 SQLite를 로컬 기본 저장소로 사용한다.
- 설명 가능한 통계 탐지와 선택 가능한 LLM 판정 및 근거 조사를 결합한다.
- 외부 공급자 실패 시에도 재현 가능한 축소 보고서를 생성한다.
- 전 기능을 mock 가능한 포트로 설계하고 Hypothesis를 포함한 자동 품질 게이트를 적용한다.

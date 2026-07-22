# Argos DCG User Stories

## Story Structure

- **Organization**: 사용자 여정 순서와 기능 Epic grouping
- **Personas**: P-01 시장 분석가, P-02 운영 관리자, P-03 보고서 검토 책임자
- **Acceptance Format**: Given, When, Then
- **Traceability**: 각 스토리는 요구사항 ID와 자동 검증 유형을 포함

## Journey 1: Access and Configuration

### Epic A: 보호된 서비스 접근

#### US-01 운영 환경 로그인과 역할 검사

**As a** 운영 관리자 또는 승인된 분석 사용자  
**I want** OIDC로 로그인하고 허용된 역할에 맞는 기능만 사용하기를 원한다  
**So that** 시장 데이터, 분석 설정 및 보고서가 무단 사용자에게 노출되지 않는다.

**Requirements**: NFR-014, NFR-015, NFR-016, SECURITY-04, SECURITY-08, SECURITY-12

**Acceptance Criteria**:

1. **Given** 운영 인증이 활성화되고 인증되지 않은 세션일 때, **When** 사용자가 앱에 접근하면, **Then** 로그인 동작만 표시되고 시장 및 보고서 데이터는 렌더링되지 않는다.
2. **Given** OIDC 인증은 성공했지만 허용 이메일 또는 그룹에 속하지 않을 때, **When** 세션이 시작되면, **Then** 접근은 서버 측에서 거부되고 일반적인 오류만 표시된다.
3. **Given** 허용된 역할로 로그인했을 때, **When** 설정 변경 기능에 접근하면, **Then** 관리자 역할만 변경할 수 있고 분석가와 검토자는 읽기 전용이다.

**Automated Verification**: Streamlit AppTest, authentication policy unit test, negative authorization test

#### US-02 LLM 공급자와 fallback 상태 관리

**As a** 운영 관리자  
**I want** 요청된 모든 LLM 공급자의 구성 상태와 fallback 순서를 안전하게 관리하기를 원한다  
**So that** 비용, 지연 및 공급자 장애에 맞게 분석 경로를 바꿀 수 있다.

**Requirements**: FR-015, FR-016, FR-025, NFR-014, NFR-017

**Acceptance Criteria**:

1. **Given** OpenRouter, Ollama, vLLM, OpenAI, Anthropic, xAI, Gemini 구성 조합이 있을 때, **When** 설정 화면을 열면, **Then** 각 공급자의 사용 가능 여부, model, 안전한 base URL만 표시되고 secret 원문은 표시되지 않는다.
2. **Given** 관리자가 기본 공급자와 fallback 순서를 저장할 때, **When** 값이 허용된 provider와 URL 형식을 만족하면, **Then** 검증된 설정 snapshot과 감사 이벤트가 생성된다.
3. **Given** 잘못된 provider, 과도하게 긴 model 또는 허용되지 않은 URL scheme일 때, **When** 저장을 시도하면, **Then** 변경은 거부되고 secret이나 내부 stack trace가 없는 오류가 표시된다.

**Automated Verification**: provider matrix unit test, validation property test, AppTest secret-redaction test

### Epic B: 감시 범위 설정

#### US-03 시장과 수집 정책 설정

**As a** 시장 분석가  
**I want** 발견된 KRW 스테이블코인 페어와 추가 디지털 자산 시장을 선택하기를 원한다  
**So that** 중요한 시장을 호출 제한 안에서 지속적으로 감시할 수 있다.

**Requirements**: FR-005, FR-006, FR-007, FR-028, NFR-017

**Acceptance Criteria**:

1. **Given** 거래소 시장 목록이 정상 수집되었을 때, **When** 감시 설정을 열면, **Then** 활성 KRW 스테이블코인 페어가 기본 후보로 표시된다.
2. **Given** 사용자가 허용된 시장 코드, 10초부터 24시간 사이의 주기, 최대 20개 시장을 선택할 때, **When** 저장하면, **Then** 검증된 정책이 다음 워커 주기부터 적용된다.
3. **Given** 잘못된 market code, 범위 밖 주기 또는 20개 초과 시장일 때, **When** 저장하면, **Then** 값은 거부되고 기존 정책이 유지된다.

**Automated Verification**: configuration unit test, boundary property test, Streamlit AppTest

## Journey 2: Collection and Retention

### Epic C: 신뢰 가능한 읽기 전용 수집

#### US-04 독립 워커의 주기 수집

**As a** 운영 관리자  
**I want** UI 세션과 독립된 단일 워커가 공개 시장 데이터를 주기 수집하기를 원한다  
**So that** Streamlit rerun이나 사용자 수에 따라 수집이 중복되지 않는다.

**Requirements**: FR-001부터 FR-009, NFR-004, NFR-006, NFR-008

**Acceptance Criteria**:

1. **Given** Upbit와 Bithumb fixture 및 기본 감시 정책이 있을 때, **When** 한 수집 주기가 실행되면, **Then** 공개 시장, 체결, 호가, 티커 및 캔들이 공통 모델로 검증되어 저장된다.
2. **Given** 동일 fixture로 같은 주기를 다시 실행할 때, **When** 저장이 완료되면, **Then** 체결과 snapshot의 자연키가 중복 행을 만들지 않는다.
3. **Given** 애플리케이션 endpoint allowlist를 검사할 때, **When** 거래소 호출을 기록하면, **Then** private, account, order, deposit, withdrawal endpoint는 한 번도 호출되지 않는다.

**Automated Verification**: exchange contract tests, idempotence property test, endpoint allowlist integration test

#### US-05 외부 장애와 데이터 품질 격리

**As a** 운영 관리자  
**I want** 거래소 장애와 잘못된 응답이 시장별로 격리되기를 원한다  
**So that** 일부 실패가 전체 감시 공백이나 잘못된 분석으로 이어지지 않는다.

**Requirements**: FR-007, FR-008, FR-027, NFR-008, NFR-020, SECURITY-15

**Acceptance Criteria**:

1. **Given** 한 거래소가 429와 `Retry-After`를 반환할 때, **When** 수집 주기가 실행되면, **Then** 제한된 backoff가 적용되고 다른 거래소 수집은 계속된다.
2. **Given** 음수 가격, naive timestamp 또는 역전 호가가 포함된 응답일 때, **When** 정규화하면, **Then** 해당 record는 저장되지 않고 데이터 품질 이벤트와 redacted 오류가 남는다.
3. **Given** timeout과 재시도가 모두 실패했을 때, **When** 주기가 끝나면, **Then** 실패 시장, 다음 재시도 가능 시각 및 마지막 성공 시각이 상태 화면에 표시된다.

**Automated Verification**: HTTP fault injection, schema property tests, worker integration test

#### US-06 암호화 저장과 보존 정책

**As a** 운영 관리자  
**I want** 저장 payload와 보고서가 암호화되고 만료 데이터가 정리되기를 원한다  
**So that** 로컬 파일 노출과 무제한 저장 증가 위험을 줄일 수 있다.

**Requirements**: FR-010, FR-011, NFR-013, NFR-018, SECURITY-01, SECURITY-13

**Acceptance Criteria**:

1. **Given** 유효한 암호화 키와 시장 record가 있을 때, **When** SQLite에 저장하면, **Then** DB 파일에서 원문 가격 payload와 보고서 문구를 검색할 수 없고 읽기 API는 원래 값을 복원한다.
2. **Given** 잘못되거나 누락된 운영 암호화 키일 때, **When** 저장소를 시작하면, **Then** 서비스는 fail closed하고 임시 평문 저장소로 전환하지 않는다.
3. **Given** 보존 기간보다 오래된 원시 데이터와 보존 대상 보고서가 있을 때, **When** 정리 작업을 실행하면, **Then** 원시 데이터만 삭제되고 삭제 수량을 포함한 감사 이벤트가 append-only로 기록된다.

**Automated Verification**: encryption round-trip property test, plaintext leakage integration test, retention boundary test

## Journey 3: Monitoring Dashboard

### Epic D: 시장 상태 시각화

#### US-07 거래소 및 시장 시계열 비교

**As a** 시장 분석가  
**I want** 선택한 거래소와 시장의 가격, 거래량, 스프레드 및 호가 불균형을 같은 기간에서 보기를 원한다  
**So that** 이상 변화와 거래소 간 차이를 빠르게 식별할 수 있다.

**Requirements**: FR-023, FR-028, NFR-007, NFR-010, NFR-027

**Acceptance Criteria**:

1. **Given** 저장된 시계열 데이터가 있을 때, **When** 거래소, 시장, 기간을 선택하면, **Then** 가격, 거래량, 스프레드 및 호가 불균형 chart가 Asia/Seoul 시각과 단위 label을 포함해 표시된다.
2. **Given** 동일 기간에 두 거래소 데이터가 있을 때, **When** 비교를 선택하면, **Then** 같은 metric과 시간축으로 구분 가능한 series 및 표 대안이 표시된다.
3. **Given** 선택 기간에 데이터가 없거나 stale할 때, **When** 화면을 렌더링하면, **Then** 빈 차트 대신 이유, 마지막 성공 시각 및 조정 가능한 필터가 표시된다.

**Automated Verification**: Streamlit AppTest, timezone property test, dashboard query performance test

#### US-08 운영 및 데이터 신선도 상태 확인

**As a** 운영 관리자 또는 시장 분석가  
**I want** 마지막 수집, 지연, 오류와 공급자 상태를 한눈에 확인하기를 원한다  
**So that** 데이터 공백을 실제 시장 이상으로 오인하지 않는다.

**Requirements**: FR-027, NFR-008, NFR-011, SECURITY-03, SECURITY-14

**Acceptance Criteria**:

1. **Given** 수집 이력이 있을 때, **When** 상태 화면을 열면, **Then** 거래소 및 시장별 마지막 성공 시각, 지연, 연속 실패, rate-limit과 다음 실행 시각이 표시된다.
2. **Given** LLM 또는 검색 공급자가 구성되지 않았거나 실패 중일 때, **When** 상태를 확인하면, **Then** disabled, healthy, degraded, unavailable 상태 중 하나가 secret 없이 표시된다.
3. **Given** 데이터가 설정된 신선도 기준을 넘었을 때, **When** 대시보드를 열면, **Then** stale 경고가 색 외의 label과 설명으로 표시된다.

**Automated Verification**: status projection unit test, AppTest accessibility assertion, failure-state integration test

## Journey 4: Detection and Investigation

### Epic E: 설명 가능한 이상 후보

#### US-09 이상 점수와 특징 기여 확인

**As a** 시장 분석가 또는 보고서 검토 책임자  
**I want** 이상 후보의 점수와 특징별 기여를 확인하기를 원한다  
**So that** 모델의 결론 이전에 재현 가능한 수치 근거를 검토할 수 있다.

**Requirements**: FR-012, FR-013, NFR-009, NFR-011

**Acceptance Criteria**:

1. **Given** 충분한 기준 창과 현재 창 데이터가 있을 때, **When** 탐지가 실행되면, **Then** 0부터 1 사이 점수, 임계값, 특징 기여, 알고리즘 버전과 입력 시간 범위가 저장된다.
2. **Given** 가격, 거래량, 매수매도 비율, 스프레드 및 호가 불균형 변화가 있을 때, **When** 상세 화면을 열면, **Then** 각 기여도의 방향과 크기를 숫자 및 text로 확인할 수 있다.
3. **Given** 표본 부족 또는 MAD 0인 기준 창일 때, **When** 특징을 계산하면, **Then** 명시적 fallback과 품질 flag가 적용되고 NaN 또는 무한 점수는 저장되지 않는다.

**Automated Verification**: scoring example tests, invariant property tests, edge-case regression tests

#### US-10 원 데이터와 데이터 품질 drill-down

**As a** 시장 분석가 또는 보고서 검토 책임자  
**I want** 이상 이벤트의 원 체결과 호가 및 데이터 품질을 drill-down하기를 원한다  
**So that** 수집 오류와 실제 시장 변화를 구분할 수 있다.

**Requirements**: FR-008, FR-013, FR-024, NFR-011

**Acceptance Criteria**:

1. **Given** 이상 이벤트를 선택했을 때, **When** 상세 화면을 열면, **Then** 이벤트 시간 전후의 관련 체결, 호가, 티커, 특징과 quality flag가 같은 시간축으로 표시된다.
2. **Given** 일부 record가 격리되었을 때, **When** 상세를 검토하면, **Then** 격리 수량과 사유가 표시되며 잘못된 값 자체는 정상 데이터로 합산되지 않는다.
3. **Given** 다른 알고리즘 또는 설정으로 생성된 이벤트일 때, **When** 두 이벤트를 비교하면, **Then** 버전과 설정 snapshot 차이가 표시된다.

**Automated Verification**: repository projection test, Streamlit AppTest, lineage integration test

### Epic F: LLM 판정과 근거 조사

#### US-11 선택 가능한 LLM 판정과 fallback

**As a** 시장 분석가  
**I want** 선택된 LLM이 구조화된 시장 맥락을 판정하고 실패 시 다음 공급자로 전환하기를 원한다  
**So that** 공급자 선택권과 분석 연속성을 확보할 수 있다.

**Requirements**: FR-014부터 FR-017, NFR-008, NFR-011

**Acceptance Criteria**:

1. **Given** 요청된 7개 provider 중 하나가 정상 구성되었을 때, **When** 후보 분석을 실행하면, **Then** 공통 schema의 status, confidence, rationale, hypotheses와 evidence query가 반환되고 검증된다.
2. **Given** 기본 provider가 timeout, 429 또는 invalid schema를 반환할 때, **When** fallback이 구성되어 있으면, **Then** 허용된 다음 provider를 제한된 횟수로 호출하고 시도 이력을 저장한다.
3. **Given** 모델 출력에 알 수 없는 status, 범위 밖 confidence 또는 임의 URL이 있을 때, **When** 검증하면, **Then** 출력은 거부되고 raw prompt나 secret 없이 분석 실패가 기록된다.

**Automated Verification**: all-provider adapter tests, fallback state test, structured-output property test

#### US-12 원인 후보와 출처 조사

**As a** 시장 분석가 또는 보고서 검토 책임자  
**I want** 탐지 시각 주변의 공식 공지와 웹 근거를 확인하기를 원한다  
**So that** 원인 가설을 검증 가능한 사건과 연결할 수 있다.

**Requirements**: FR-018, FR-019, NFR-017

**Acceptance Criteria**:

1. **Given** 이상 후보와 evidence query가 있을 때, **When** 조사를 실행하면, **Then** 거래소 공식 공지와 구성된 검색 포트에서 제목, URL, 게시 시각, 출처, 발췌문, 조회 시각을 수집한다.
2. **Given** 중복 또는 추적 parameter가 다른 동일 URL 결과가 있을 때, **When** 저장하면, **Then** canonical URL과 content hash로 중복을 제거한다.
3. **Given** 허용되지 않은 URL scheme, 과도한 응답 또는 prompt injection 문구가 포함된 근거일 때, **When** 처리하면, **Then** 내용은 비신뢰 데이터로 격리되고 agent instruction으로 실행되지 않는다.

**Automated Verification**: evidence adapter contract tests, URL normalization property test, prompt-injection regression test

## Journey 5: Reporting and Review

### Epic G: 출처가 있는 최종 보고서

#### US-13 재현 가능한 최종 분석 보고서 생성

**As a** 시장 분석가  
**I want** 수치 근거, 판정, 원인 가설과 출처가 결합된 최종 보고서를 생성하기를 원한다  
**So that** 사건을 일관된 형식으로 공유하고 후속 검토할 수 있다.

**Requirements**: FR-019, FR-021, FR-022, NFR-011

**Acceptance Criteria**:

1. **Given** 이벤트, 특징, 판정 및 근거가 있을 때, **When** 보고서를 생성하면, **Then** 요약, 시장, 기간, 데이터 품질, 점수, 판정, 가설, 반대 근거, 출처, 제한사항, 공급자와 모델을 포함한다.
2. **Given** 보고서에 외부 사실 주장이 있을 때, **When** structured report를 검증하면, **Then** 각 주장은 저장된 evidence ID를 참조하고 출처가 없는 내용은 hypothesis로 표시된다.
3. **Given** 보고서가 완료되었을 때, **When** 저장하면, **Then** Markdown과 JSON은 같은 report ID와 immutable version을 가지며 투자 자문 및 법적 확정이 아니라는 제한 문구를 포함한다.

**Automated Verification**: report schema test, citation integrity property test, end-to-end pipeline test

#### US-14 degraded 및 판단 불충분 보고서

**As a** 시장 분석가 또는 보고서 검토 책임자  
**I want** LLM, 검색 또는 근거가 부족해도 제한사항이 분명한 보고서를 받기를 원한다  
**So that** 감시 공백 없이 불확실성을 정확히 판단할 수 있다.

**Requirements**: FR-014, FR-020, FR-021, NFR-020

**Acceptance Criteria**:

1. **Given** 모든 LLM 호출이 실패했을 때, **When** pipeline이 완료되면, **Then** 결정적 점수와 특징만 포함한 `analysis_failed` degraded 보고서가 저장된다.
2. **Given** 유효한 LLM 판정은 있지만 신뢰할 근거가 없을 때, **When** 보고서를 생성하면, **Then** 상태는 `inconclusive`이고 원인은 확정적으로 표현되지 않는다.
3. **Given** 일부 출처만 실패했을 때, **When** 보고서를 읽으면, **Then** 성공한 근거, 실패 공급자, 검색 범위 및 제한사항이 분리되어 표시된다.

**Automated Verification**: fault-injection integration test, report status state-table test, AppTest

#### US-15 보고서 이력, 비교와 내보내기

**As a** 보고서 검토 책임자  
**I want** 보고서 버전을 검색하고 비교하며 Markdown과 JSON으로 내보내기를 원한다  
**So that** 판정 변화와 사용 근거를 독립적으로 보관하고 검토할 수 있다.

**Requirements**: FR-022, FR-024, NFR-011, NFR-018

**Acceptance Criteria**:

1. **Given** 여러 보고서 버전이 있을 때, **When** 거래소, 시장, 기간, 상태로 검색하면, **Then** immutable version, 생성 시각, 공급자와 모델이 포함된 결과가 표시된다.
2. **Given** 같은 이벤트의 두 보고서를 선택할 때, **When** 비교하면, **Then** 알고리즘, 설정, 판정, 근거와 제한사항의 차이가 표시된다.
3. **Given** 사용자가 Markdown 또는 JSON 내보내기를 요청할 때, **When** 권한 검사가 통과하면, **Then** 화면과 동일한 report ID 및 citation reference가 포함된 파일을 받는다.

**Automated Verification**: report repository test, export round-trip property test, Streamlit AppTest

#### US-16 안전한 수동 재분석

**As a** 시장 분석가  
**I want** 선택한 이벤트를 최신 모델 또는 근거로 재분석하기를 원한다  
**So that** 기존 보고서를 보존하면서 새로운 정보를 반영할 수 있다.

**Requirements**: FR-026, NFR-011, NFR-017, NFR-018

**Acceptance Criteria**:

1. **Given** 권한 있는 분석가와 이벤트가 있을 때, **When** 재분석을 요청하면, **Then** actor, event ID, 설정 snapshot 및 idempotency key가 기록되고 새 작업이 생성된다.
2. **Given** 동일 idempotency key가 처리 중이거나 완료되었을 때, **When** 다시 요청하면, **Then** 중복 작업을 만들지 않고 기존 작업 상태를 반환한다.
3. **Given** 의도적으로 새 설정과 새 key로 재분석할 때, **When** 완료되면, **Then** 이전 보고서는 변경되지 않고 새 immutable version이 연결된다.

**Automated Verification**: authorization test, stateful idempotency property test, reanalysis integration test

## Journey 6: Security and Operations

### Epic H: 감사 가능한 안전한 운영

#### US-17 변경 및 분석 감사 추적

**As a** 운영 관리자 또는 보고서 검토 책임자  
**I want** 설정 변경과 수동 분석의 변경 이력을 변조 탐지 가능한 형태로 조회하기를 원한다  
**So that** 누가 무엇을 언제 변경했는지 검증할 수 있다.

**Requirements**: NFR-014, NFR-018, NFR-019, SECURITY-03, SECURITY-06, SECURITY-13, SECURITY-14

**Acceptance Criteria**:

1. **Given** 설정 변경, 재분석 또는 보존 정리가 수행될 때, **When** 작업이 완료되거나 실패하면, **Then** actor, action, 시각, redacted before 및 after, 결과와 이전 hash를 포함한 감사 이벤트가 추가된다.
2. **Given** 저장된 감사 chain이 있을 때, **When** 무결성을 검증하면, **Then** 정상 chain은 통과하고 하나의 record라도 수정되면 최초 불일치 위치가 탐지된다.
3. **Given** 감사 및 운영 로그를 조회할 때, **When** secret-like 값이 포함된 입력이 있었어도, **Then** API key, token, cookie secret, encryption key는 출력되지 않는다.

**Automated Verification**: audit chain property test, tamper test, secret-redaction regression test

#### US-18 시작 검증과 안전한 health 상태

**As a** 운영 관리자  
**I want** 서비스 시작 시 필수 보안 설정을 검증하고 안전한 health 상태를 확인하기를 원한다  
**So that** 잘못된 구성으로 평문 저장하거나 외부에 무단 노출하지 않는다.

**Requirements**: FR-027, NFR-012부터 NFR-016, NFR-020부터 NFR-026, SECURITY-09, SECURITY-10, SECURITY-15

**Acceptance Criteria**:

1. **Given** 운영 mode인데 암호화 키, OIDC 또는 HTTPS 경계 확인이 누락되었을 때, **When** 서비스가 시작되면, **Then** readiness는 실패하고 안전한 오류만 기록되며 분석 UI는 제공되지 않는다.
2. **Given** 모든 필수 설정과 저장소가 정상일 때, **When** health를 조회하면, **Then** liveness, readiness, schema version, worker heartbeat와 non-secret provider 상태가 표시된다.
3. **Given** 품질 게이트를 실행할 때, **When** pytest, coverage, Hypothesis, Ruff, mypy, 취약점 검사 또는 SBOM 단계가 실패하면, **Then** production-ready 결과는 실패로 표시되고 실패 단계가 명확히 보고된다.

**Automated Verification**: startup validation table test, health projection test, build pipeline smoke test

## Requirements Coverage

| Requirement Area | Stories |
|---|---|
| Exchange collection and normalization | US-03, US-04, US-05 |
| Encrypted storage and retention | US-06, US-17, US-18 |
| Dashboard and operational state | US-07, US-08, US-10 |
| Explainable anomaly detection | US-09, US-10 |
| All LLM providers and fallback | US-02, US-11, US-14 |
| Evidence research and citation | US-12, US-13, US-14 |
| Report review and export | US-13, US-15, US-16 |
| Authentication, authorization and audit | US-01, US-16, US-17, US-18 |
| Automated and property-based testing | 모든 스토리의 Automated Verification과 US-18 |

## Persona Mapping Verification

| Persona | Primary Stories | Coverage Result |
|---|---|---|
| P-01 시장 분석가 | US-03, US-07부터 US-16 | 감시, 분석, 조사, 보고 여정 covered |
| P-02 운영 관리자 | US-01부터 US-06, US-08, US-11, US-16부터 US-18 | 구성, 수집, 장애, 보안 운영 covered |
| P-03 검토 책임자 | US-09, US-10, US-12부터 US-17 | 재현성, 출처, 이력, 감사 covered |

## INVEST Verification

| Criterion | Verification |
|---|---|
| Independent | 각 스토리는 하나의 사용자 결과를 가지며 다른 스토리 구현 세부사항을 인수 조건으로 요구하지 않음 |
| Negotiable | 결과와 경계는 고정하지만 UI layout과 내부 알고리즘 선택은 협상 가능 |
| Valuable | 모든 스토리가 명시된 persona의 목표 또는 위험 완화에 연결됨 |
| Estimable | 입력, 행동, 결과, 요구사항 ID 및 테스트 유형이 정의됨 |
| Small | 로그인, 설정, 수집, 시각화, 탐지, 조사, 보고, 감사 결과로 분리됨 |
| Testable | 모든 스토리에 최소 세 개의 Given, When, Then 기준과 자동 검증 유형이 있음 |

## Scenario Coverage Verification

- **Normal**: 수집, 시각화, 탐지, LLM 판정, 근거 조사, 보고서 생성 및 내보내기 covered
- **Degraded**: 거래소 429 및 timeout, LLM failure, 검색 failure, stale data covered
- **Data Quality**: invalid schema, negative values, timestamp, crossed orderbook, insufficient baseline covered
- **Security**: OIDC, server-side role check, input validation, encryption, secret redaction, read-only API, audit chain covered
- **Auditability**: algorithm and config version, actor, report immutability, citation references covered

## Security Compliance

| Rule | 상태 | Story-stage rationale |
|---|---|---|
| SECURITY-01 | Compliant | US-06 저장 암호화와 TLS 요구 |
| SECURITY-02 | Compliant | US-18 운영 경계 readiness 및 요구사항의 access logging 유지 |
| SECURITY-03 | Compliant | US-08과 US-17 구조화 상태 및 감사 로그 |
| SECURITY-04 | Compliant | US-01 운영 웹 경계 보안 |
| SECURITY-05 | Compliant | US-02, US-03, US-11, US-12, US-16 입력 및 출력 검증 |
| SECURITY-06 | Compliant | US-04 공개 읽기 전용과 US-17 최소 권한 |
| SECURITY-07 | N/A | 구체 network topology는 아직 정의되지 않음 |
| SECURITY-08 | Compliant | US-01 서버 측 역할 검사와 US-16 권한 검사 |
| SECURITY-09 | Compliant | US-18 안전한 시작과 오류 |
| SECURITY-10 | Compliant | US-18 lock, scan, SBOM 품질 게이트 |
| SECURITY-11 | Compliant | US-04 단일 worker, US-05 장애 격리, US-12 비신뢰 근거 처리 |
| SECURITY-12 | Compliant | US-01 OIDC와 US-02 secret 비노출 |
| SECURITY-13 | Compliant | US-06 암호화, US-11 schema 검증, US-17 chain integrity |
| SECURITY-14 | Compliant | US-08 상태와 US-17 감사 추적 |
| SECURITY-15 | Compliant | US-05, US-14, US-18 fail-safe 흐름 |

차단 보안 finding은 없습니다. SECURITY-07은 Infrastructure Design 전까지 N/A입니다.

## PBT Compliance

User Stories는 PBT enforcement table의 적용 단계가 아니므로 PBT-01부터 PBT-10은 모두 N/A입니다. 다만 각 business invariant와 round-trip, idempotence, state transition에 필요한 property test 유형을 story 인수 검증에 연결하여 후속 Functional Design 및 Code Generation 입력으로 준비했습니다.

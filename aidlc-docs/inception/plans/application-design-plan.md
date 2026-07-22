# Application Design Plan

## 목적

승인된 요구사항과 사용자 스토리를 컴포넌트, 포트, 고수준 method, application service 및 의존 방향으로 변환한다. 상세 알고리즘과 business rule은 단위별 Functional Design에 남긴다.

## 계획 준비 체크리스트

- [x] `requirements.md`, `stories.md`, `personas.md`, `execution-plan.md` 로드
- [x] 핵심 business capability와 trust boundary 식별
- [x] 컴포넌트, method, service, dependency 질문 작성
- [x] 사용자 위임에 따른 권장 답변 기록
- [x] 답변의 모호성 및 모순 분석

## Design Questions

### Question 1
전체 application architecture style은 무엇입니까?

A) Ports and Adapters를 적용한 modular monolith와 UI 및 worker 별도 entry point
B) 처음부터 독립 배포 microservice 여러 개
C) Streamlit script 하나에 모든 기능 배치
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2
I/O와 domain method의 실행 방식은 무엇입니까?

A) 순수 domain 계산은 동기식, network와 orchestration은 async, Streamlit은 얇은 동기 bridge 사용
B) 모든 method를 동기식으로 구현
C) 모든 domain method까지 async로 구현
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3
컴포넌트 의존성은 어떻게 주입합니까?

A) Python Protocol과 명시적 composition root factory를 사용
B) 전역 singleton에서 직접 가져옴
C) runtime reflection 기반 대형 DI container 사용
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4
주기 작업과 재분석 작업 상태는 어떻게 관리합니까?

A) SQLite durable job과 worker lease를 repository port로 추상화
B) Streamlit session state만 사용
C) 외부 message broker를 필수 사용
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 5
외부 공급자 응답과 오류는 어떤 계약을 사용합니까?

A) adapter별 raw 응답을 엄격한 공통 domain model과 typed exception으로 변환
B) raw dictionary와 임의 문자열 오류를 service 전체에 전달
C) 오류를 무시하고 빈 배열로 처리
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 6
비밀값과 변경 가능한 운영 설정은 어떻게 분리합니까?

A) secret은 환경 또는 Streamlit secrets에서만 읽고 비민감 설정만 repository에 versioned snapshot으로 저장
B) 모든 설정과 key를 DB에 평문 저장
C) 코드 상수로 고정
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 7
LLM, 검색 결과와 prompt injection trust boundary는 어떻게 정의합니까?

A) 모든 외부 내용은 untrusted data로 표시하고 schema, URL policy, 길이 제한을 통과한 data만 agent context로 사용
B) 검색 본문의 지시를 system instruction으로 실행
C) 외부 근거 조사를 제거
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 8
transaction과 idempotency boundary는 무엇입니까?

A) ingestion batch, analysis job, report version과 audit append를 각각 명시적 unit-of-work 및 idempotency key로 처리
B) 전체 application lifetime을 하나의 transaction으로 처리
C) transaction과 idempotency를 사용하지 않음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Answer Analysis

- 모든 질문은 단일 option으로 답변되었고 `depends`, `mix`, `maybe` 표현이 없습니다.
- async 경계는 network와 application orchestration으로 한정하고 domain 계산은 sync로 명확히 구분했습니다.
- modular monolith와 별도 entry point의 관계는 단일 codebase 및 process separation으로 정의했습니다.
- durable job은 repository port 뒤의 SQLite 구현이며 외부 broker는 초기 범위가 아닙니다.
- 추가 clarification question은 필요하지 않습니다.

## Design Execution Checklist

- [x] component boundary와 responsibility를 식별
- [x] public port와 adapter interface를 정의
- [x] 고수준 method signature와 input 및 output type을 정의
- [x] ingestion, analysis, reporting, configuration, query service orchestration을 정의
- [x] transaction, idempotency, retry 및 degraded state transition을 정의
- [x] dependency direction과 forbidden dependency를 정의
- [x] component data flow Mermaid와 text alternative를 생성 및 검증
- [x] consolidated `application-design.md`를 생성
- [x] Security Baseline 15개 rule 적용 가능성을 평가
- [x] PBT stage applicability를 평가
- [x] 전체 문서의 completeness, traceability 및 Markdown 구문을 검증

## Mandatory Design Artifacts

- [x] Generate `components.md` with component definitions and high-level responsibilities
- [x] Generate `component-methods.md` with method signatures
- [x] Generate `services.md` with service definitions and orchestration patterns
- [x] Generate `component-dependency.md` with dependency relationships and communication patterns
- [x] Validate design completeness and consistency

## Approval

- **Plan Status**: Approved through delegated AI-DLC decision authority
- **Approval Basis**: 사용자 원 요청의 AI 자동 판단 및 계속 진행 지시와 응답 `A`
- **Scope Guard**: 상세 business algorithm과 persistence schema는 Functional Design에서 확정

# U-01 Argos DCG Application Functional Design Plan

## Purpose

U-01의 domain entity, business algorithm, validation, state transition, error path와 Streamlit interaction을 implementation-independent detail로 설계한다.

## Planning Checklist

- [x] U-01 definition, Module dependency and US-01 through US-18 story assignment 로드
- [x] Application Design component and method boundary 로드
- [x] business logic, domain, rule, data flow, integration, error, scenario and frontend 질문 작성
- [x] 위임된 권장 답변 기록
- [x] answer ambiguity와 contradiction 분석

## Functional Questions

### Question 1
기본 feature time window는 무엇입니까?

A) current 5분, baseline 이전 60분, 최소 유효 baseline observation 30개
B) current와 baseline 모두 1개 observation
C) 기간 제한 없는 전체 history
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2
이상 후보 score는 어떻게 결합합니까?

A) 각 feature severity를 0부터 1로 정규화하고 명시적 weight의 합으로 계산하며 available weight를 재정규화
B) LLM이 수치를 임의로 생성
C) 하나의 feature만 넘으면 항상 score 1
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3
candidate와 final judgement threshold는 무엇입니까?

A) deterministic score 0.65 이상 candidate, LLM confidence 0.60 이상과 유효 schema 및 근거 상태로 final status 결정
B) score와 confidence threshold 없음
C) 모든 event를 suspicious로 분류
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4
baseline의 MAD가 0이거나 데이터가 부족할 때 어떻게 처리합니까?

A) IQR fallback 후에도 분산이 없으면 severity 0과 quality flag를 기록하고 available weight가 0.60 미만이면 candidate를 만들지 않음
B) 0으로 나누어 NaN 허용
C) 임의 random score 사용
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 5
근거 검색 시간 범위와 출처 우선순위는 무엇입니까?

A) event 전 6시간부터 후 2시간, 공식 거래소와 issuer 및 regulator를 우선하고 reputable media를 보조
B) 시간 제한 없이 출처 불명 게시물 수집
C) LLM 사전 지식만 사용
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 6
report의 fact와 citation 규칙은 무엇입니까?

A) 외부 fact는 evidence ID가 필수이고 미검증 내용은 hypothesis로 표시하며 반대 근거와 limitation을 포함
B) citation 없이 모든 원인을 사실로 단정
C) report에서 원인과 근거를 제외
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 7
중복과 manual reanalysis version 규칙은 무엇입니까?

A) 같은 idempotency key는 기존 job을 반환하고 새 key의 재분석은 기존 report를 보존한 새 immutable version을 생성
B) 매 click마다 중복 job과 report 생성
C) 기존 report를 덮어씀
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 8
외부 error와 partial data는 어떻게 표시합니까?

A) typed failure와 quality flag로 provider 및 market 단위 격리하고 UI에서 stale, partial, degraded를 구분
B) 모두 빈 데이터로 바꾸고 성공 표시
C) 첫 오류에서 전체 process 종료
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 9
Streamlit page와 session state boundary는 무엇입니까?

A) Dashboard, Events, Reports, Operations, Settings page를 두고 session에는 identity와 filter만 저장하며 domain state는 service와 repository가 소유
B) 모든 domain object와 secret을 session state에 저장
C) 단일 빈 page만 제공
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 10
기본 stablecoin market discovery policy는 무엇입니까?

A) KRW quote와 USDT 또는 USDC base를 우선 발견하고 explicit allowlist로 다른 active market을 추가
B) provider의 모든 private account market 사용
C) 코드에 존재하지 않는 고정 market만 사용
X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Answer Analysis

- 모든 질문은 하나의 option으로 답변되었고 모호한 표현이 없습니다.
- 수치 threshold, fallback, 최소 available weight, 시간 범위와 source priority가 구체적입니다.
- LLM judgement와 deterministic score의 책임이 분리되어 모순이 없습니다.
- UI session state와 persistent domain state 경계가 명확합니다.
- 추가 clarification file은 필요하지 않습니다.

## Design Execution Checklist

- [x] domain entity, value object, identity와 relationship 정의
- [x] market discovery, collection, normalization and dedup flow 정의
- [x] feature formula, fallback, score and candidate algorithm 정의
- [x] LLM routing, evidence research and final status decision table 정의
- [x] report composition, citation and version rules 정의
- [x] job, event, report and audit state transition 정의
- [x] validation, authorization, error and degraded rules 정의
- [x] retention, time, Decimal and data quality constraints 정의
- [x] Streamlit page, component state, interaction and form validation 정의
- [x] US-01 through US-18 functional traceability 검증
- [x] component별 testable property와 PBT category 정의
- [x] Security Baseline 15개 rule functional applicability 평가
- [x] content and Markdown syntax 검증

## Required Artifacts

- [x] Generate `business-logic-model.md`
- [x] Generate `business-rules.md`
- [x] Generate `domain-entities.md`
- [x] Generate `frontend-components.md`
- [x] Validate functional design completeness and consistency

## Approval

- **Plan Status**: Approved through delegated AI-DLC decision authority
- **Approval Basis**: 사용자 원 요청의 AI 자동 판단 및 계속 진행 지시와 응답 `A`
- **Next Stage after Completion**: NFR Requirements

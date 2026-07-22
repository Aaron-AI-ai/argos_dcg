# U-01 NFR Requirements Plan

## Planning Checklist

- [x] Functional Design and all U-01 artifacts loaded
- [x] scalability, performance, availability, security, stack, reliability, maintainability and usability gaps assessed
- [x] official provider and framework documentation checked for current integration contracts
- [x] delegated answers recorded
- [x] ambiguity and contradiction analysis completed

## NFR Questions

### Question 1
초기 운영 load profile은 무엇입니까?

A) 단일 host, worker 1개, 동시 내부 사용자 10명, 최대 20개 market
B) 전 세계 공개 사용자 백만 명
C) load target 없음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2
로컬 저장 capacity target은 무엇입니까?

A) 최대 1천만 trade, 2백만 snapshot, 20GB encrypted SQLite file에서 90일 기본 보존
B) 무제한 data
C) 100 record만 저장
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3
latency target은 무엇입니까?

A) 20 market collection 30초, UI p95 2초, provider attempt 30초, analysis job 120초
B) 모든 요청 1 millisecond
C) latency target 없음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4
availability와 recovery target은 무엇입니까?

A) 월 99.0 percent best-effort internal SLO, process RTO 5분, normal crash RPO 한 collection cycle
B) zero downtime global active-active
C) recovery target 없음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 5
backup과 disaster recovery policy는 무엇입니까?

A) 매일 encrypted consistent backup, 7개 daily version, disaster RPO 24시간, restore verification
B) backup 없음
C) 평문 DB copy를 public storage에 보관
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 6
production web security boundary는 무엇입니까?

A) OIDC와 TLS reverse proxy 필수, development는 explicit loopback-only mode
B) internet에 인증 없이 Streamlit 직접 공개
C) source code에 shared password 저장
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 7
LLM integration 기술 전략은 무엇입니까?

A) httpx 기반 direct adapter와 Pydantic schema를 사용하고 heavy agent framework는 사용하지 않음
B) 단일 vendor SDK에 전체 domain 결합
C) LLM 호출을 구현하지 않음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 8
web evidence provider는 무엇입니까?

A) 거래소 공식 notice를 기본으로 하고 optional Tavily Search REST adapter와 Null degraded adapter 제공
B) 출처 없는 임의 blog crawler만 사용
C) evidence 기능 제거
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 9
observability와 retention은 무엇입니까?

A) JSON structured stdout, correlation ID, append-only audit, production collector와 최소 90일 log retention
B) print와 secret 포함 raw payload logging
C) log 없음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 10
quality gate는 무엇입니까?

A) pytest, Hypothesis, AppTest, core 90 percent and overall 85 percent coverage, Ruff, mypy strict, pip-audit, SBOM
B) manual click test만 수행
C) test 없음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 11
usability와 accessibility target은 무엇입니까?

A) 한국어 기본, color-independent status, label과 table alternative, keyboard-usable native widgets
B) 색으로만 상태 표시
C) 오류와 empty state를 표시하지 않음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 12
dependency와 version policy는 무엇입니까?

A) 최소 dependency set, official registry, Python 3.13 compatible versions, uv.lock exact resolution and automated scan
B) unpinned latest tag와 arbitrary source
C) dependency inventory 없음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Answer Analysis

- 모든 answer는 단일 option이고 수치 target이 명확합니다.
- process RPO와 disaster backup RPO는 각각 한 cycle과 24시간으로 구분했습니다.
- local development와 production security boundary가 분리되어 모순이 없습니다.
- direct adapter는 모든 요청 provider를 지원하면서 framework lock-in을 피합니다.
- 추가 clarification question은 필요하지 않습니다.

## Execution Checklist

- [x] measurable scalability and capacity requirements 정의
- [x] performance, availability, recovery and backup SLO 정의
- [x] security, privacy, integrity and supply-chain requirements 정의
- [x] reliability, observability and operational requirements 정의
- [x] maintainability, testability and documentation requirements 정의
- [x] usability and accessibility requirements 정의
- [x] Python 3.13 and uv tech stack decisions 정의
- [x] Streamlit, Pydantic, httpx, SQLite and cryptography decisions 정의
- [x] all seven LLM adapter and evidence provider decisions 정의
- [x] Hypothesis framework and PBT-09 compliance 정의
- [x] alternative and rejected technology rationale 기록
- [x] Security Baseline 15-rule compliance 평가
- [x] Markdown and source link validation

## Required Artifacts

- [x] Generate `nfr-requirements.md`
- [x] Generate `tech-stack-decisions.md`
- [x] Validate NFR completeness and consistency

## Approval

- **Plan Status**: Approved through delegated AI-DLC decision authority
- **Approval Basis**: 사용자 원 요청의 AI 자동 판단 및 계속 진행 지시와 응답 `A`
- **Next Stage**: NFR Design

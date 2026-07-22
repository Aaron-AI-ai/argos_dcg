# Unit of Work Plan

## Purpose

Argos DCG modular monolith를 AI-DLC construction loop가 적용될 배포 단위와 내부 logical module로 분해하고 모든 story, component 및 dependency를 누락 없이 매핑한다.

## Planning Checklist

- [x] Requirements, stories, application design and execution plan 로드
- [x] monolith unit definition과 code-generation structure rule 확인
- [x] story affinity, dependency, team, technical, domain and code organization 질문 작성
- [x] 위임된 권장 답변 기록
- [x] 모호성, 결합 선택과 모순 분석

## Decomposition Questions

### Question 1
사용자 스토리는 어떤 Unit 전략으로 그룹화합니까?

A) 하나의 배포 Unit에 모든 story를 할당하고 내부 business capability Module로 그룹화
B) logical module마다 독립 배포 microservice Unit 생성
C) story마다 별도 Unit 생성
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2
Module 간 dependency와 통신 방식은 무엇입니까?

A) typed in-process port와 application service를 사용하고 concrete adapter는 composition root에서 연결
B) Module 간 HTTP API를 필수 사용
C) 공유 전역 변수로 직접 통신
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3
team alignment와 ownership 가정은 무엇입니까?

A) 하나의 product team이 전체 Unit을 소유하고 module별 code ownership 및 review 책임을 구분
B) module별 독립 조직과 release train을 운영
C) ownership을 정의하지 않음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4
web과 worker의 기술적 배포 관계는 무엇입니까?

A) 동일 package와 version을 사용하되 별도 process entry point로 실행
B) 서로 다른 repository와 version을 가진 microservice
C) 하나의 Streamlit process 안에서 모두 실행
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 5
business capability Module 경계는 무엇입니까?

A) Foundation and Storage, Market Ingestion, Analysis Agent, Web and Operations
B) 파일 확장자별 Module
C) 외부 provider마다 전체 application 복제
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 6
Greenfield code organization은 무엇입니까?

A) workspace root의 `src/argos_dcg/`, `tests/`, `config/`와 root-level project files
B) `aidlc-docs/` 아래에 application source 배치
C) module마다 중첩된 독립 Python project 생성
X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Answer Analysis

- 모든 답변은 하나의 option을 선택했고 모호한 조건 표현이 없습니다.
- Unit은 독립 개발 microservice가 아니라 하나의 versioned modular monolith로 명시했습니다.
- web과 worker의 별도 process는 별도 Unit이 아니라 같은 Unit의 entry point라는 규칙을 확정했습니다.
- 네 Module은 capability와 dependency 순서를 기준으로 하며 파일 유형 grouping이 아닙니다.
- code location은 `aidlc-docs/`와 분리되어 Greenfield single-unit rule에 부합합니다.
- 추가 clarification question은 필요하지 않습니다.

## Generation Checklist

- [x] complete plan과 approved answers를 generation context로 다시 로드
- [x] 하나의 Unit purpose, scope, responsibility and entry point 정의
- [x] 네 logical Module의 boundary와 responsibility 정의
- [x] Greenfield code organization strategy와 exact root paths 정의
- [x] Module dependency direction, critical path and integration contract 정의
- [x] 각 US-01부터 US-18을 primary Module과 Unit에 할당
- [x] cross-cutting story의 secondary collaborator를 기록
- [x] Unit readiness, dependency and story coverage 검증
- [x] Security Baseline과 PBT 적용 가능성 요약
- [x] Markdown, table and optional Mermaid syntax 검증

## Mandatory Unit Artifacts

- [x] Generate `aidlc-docs/inception/application-design/unit-of-work.md` with unit definitions and responsibilities
- [x] Generate `aidlc-docs/inception/application-design/unit-of-work-dependency.md` with dependency matrix
- [x] Generate `aidlc-docs/inception/application-design/unit-of-work-story-map.md` mapping stories to units
- [x] Document Greenfield code organization strategy in `unit-of-work.md`
- [x] Validate unit boundaries and dependencies
- [x] Ensure all stories are assigned to units

## Approval

- **Plan Status**: Approved through delegated AI-DLC decision authority
- **Approval Basis**: 사용자 원 요청의 AI 자동 판단 및 계속 진행 지시와 응답 `A`
- **Unit Count**: One Unit of Work with four logical Modules

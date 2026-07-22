# 요구사항 검증 질문

이 파일은 사용자가 AI-DLC 질의에 대해 AI가 적합한 답을 판단하여 계속 진행하도록 위임한 지시에 따라 AI가 작성하고 답변했습니다. 모든 선택은 보안, 테스트 가능성, 운영 단순성, 읽기 전용 원칙을 우선했습니다.

## Question 1
보안 확장 규칙을 이 프로젝트의 차단 조건으로 적용해야 합니까?

A) 예 — 모든 SECURITY 규칙을 차단 조건으로 적용
B) 아니요 — PoC 수준으로 보안 확장을 적용하지 않음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 외부 거래소, 검색 서비스, 다수 LLM 공급자의 자격 증명을 다루고 금융시장 분석 결과를 저장하므로 전체 보안 기준이 필요합니다.

## Question 2
속성 기반 테스트 확장을 적용해야 합니까?

A) 예 — 모든 PBT 규칙을 적용
B) 부분 적용 — 순수 함수와 직렬화 왕복에만 적용
C) 아니요 — 예제 기반 테스트만 사용
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 시계열 정규화, 이상치 점수, 직렬화, 중복 제거에 명확한 불변식이 존재합니다.

## Question 3
서비스의 초기 사용자와 접근 제어 범위는 무엇입니까?

A) 로컬의 신뢰된 단일 분석가만 사용하며 인증하지 않음
B) 내부 분석팀이 사용하며 운영 배포에서는 OIDC 인증을 필수로 함
C) 공개 다중 테넌트 서비스와 자체 회원가입을 제공
X) Other (please describe after [Answer]: tag below)

[Answer]: B

결정 근거: 초기 구현 복잡도를 제한하면서 운영 배포의 무단 접근을 차단할 수 있습니다.

## Question 4
거래소 데이터 접근 범위는 무엇입니까?

A) 인증이 필요 없는 공개 체결, 호가, 시세, 캔들 데이터만 읽기
B) 사용자의 개인 주문 및 자산 원장도 읽기
C) 주문 생성과 취소를 포함한 자동 거래 수행
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 이상 거래 탐지 목적에 공개 시장 원장이 충분하며 개인 자산 및 주문 실행 위험을 제거합니다.

## Question 5
국내 거래소 지원 범위는 무엇입니까?

A) Upbit를 기본 어댑터로 제공하고 Bithumb 어댑터도 함께 제공
B) Upbit만 지원
C) Bithumb만 지원
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 두 유명 국내 거래소를 공통 모델로 비교할 수 있고 단일 거래소 장애에도 분석을 유지할 수 있습니다.

## Question 6
시장 데이터 수집 방식은 무엇입니까?

A) 독립 워커가 REST API를 기본 60초 간격으로 폴링
B) WebSocket 실시간 스트리밍만 사용
C) REST와 WebSocket을 항상 동시에 사용
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 주기 저장 요구를 직접 충족하며 결정적 테스트, 재시도, 속도 제한 제어가 쉽습니다. 향후 WebSocket 어댑터를 추가할 수 있는 경계는 유지합니다.

## Question 7
기본 감시 시장은 어떻게 선택합니까?

A) 거래소에서 KRW 스테이블코인 페어를 동적으로 발견하고 사용자가 다른 디지털 자산 페어를 추가
B) 거래소의 모든 페어를 자동 감시
C) 코드에 고정한 단일 페어만 감시
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 신규 상장과 상장 폐지에 적응하면서 호출량을 제어합니다.

## Question 8
수집 주기와 범위는 무엇입니까?

A) 기본 60초, 설정 가능 범위 10초부터 24시간, 기본 최대 20개 시장
B) 고정 1초, 전체 시장
C) 고정 1시간, 단일 시장
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 거래소 호출 제한을 존중하면서 개발 및 운영 목적에 맞게 조정할 수 있습니다.

## Question 9
데이터 보존 정책은 무엇입니까?

A) 기본 90일 보존 후 배치 삭제하며 설정으로 연장 가능
B) 무기한 보존
C) 최근 24시간만 보존
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 추세 분석에 충분한 기간과 로컬 저장소 크기의 균형을 맞춥니다.

## Question 10
이상 거래 탐지는 어떤 방식으로 수행합니까?

A) 설명 가능한 통계 규칙이 후보를 만들고 LLM이 맥락을 판정하는 하이브리드 방식
B) LLM 판단만 사용
C) 고정 임계값 규칙만 사용
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: LLM 장애나 환각이 있어도 재현 가능한 점수와 근거를 남길 수 있습니다.

## Question 11
LLM 공급자가 실패하거나 구성되지 않은 경우의 동작은 무엇입니까?

A) 결정적 탐지 결과로 축소 보고서를 생성하고 degraded 상태를 명시
B) 전체 수집과 분석을 중단
C) 이상 거래를 무조건 정상으로 판정
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 외부 공급자 장애가 시장 데이터 수집과 기본 분석을 막지 않게 합니다.

## Question 12
원인 및 근거 조사의 범위는 무엇입니까?

A) 거래소 공지와 구성된 웹 검색 공급자를 조사하고 URL, 제목, 시각, 발췌문을 인용
B) LLM의 사전 지식만 사용
C) 근거 조사 없이 점수만 표시
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 원인 주장과 최종 보고서를 검증 가능한 출처에 연결합니다.

## Question 13
요청된 LLM들은 어떻게 선택합니까?

A) 공통 인터페이스로 모두 지원하고 실행 시 기본 공급자와 순서화된 fallback을 설정
B) 매 분석마다 모든 공급자를 동시에 호출
C) 단일 공급자만 코드에 고정
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 비용과 지연을 제어하면서 OpenRouter, Ollama, vLLM, OpenAI, Anthropic, xAI Grok, Google Gemini를 모두 선택 가능하게 합니다.

## Question 14
최종 분석 결과 형식은 무엇입니까?

A) Streamlit 대시보드와 저장된 Markdown 보고서 및 기계 판독 가능한 JSON
B) 화면 알림만 제공
C) PDF만 생성
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 사람이 검토하고 자동 테스트 및 후속 처리도 할 수 있습니다.

## Question 15
초기 알림 범위는 무엇입니까?

A) 대시보드 상태와 보고서 목록만 제공하고 외부 알림은 확장 지점으로 둠
B) 이메일, Slack, SMS를 모두 필수 구현
C) 알림을 제공하지 않음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 핵심 분석 흐름에 집중하면서 이후 알림 채널을 추가할 수 있습니다.

## Question 16
저장 및 실행 토폴로지는 무엇입니까?

A) Streamlit UI와 독립 수집 워커, 암호화 SQLite 저장소를 기본으로 사용
B) Streamlit 세션 내부에서만 수집하고 메모리에 저장
C) Kubernetes와 분산 데이터베이스를 필수로 사용
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 로컬 `uv` 환경에서 즉시 실행 가능하면서 Streamlit 재실행에 의해 스케줄러가 중복되지 않습니다.

## Question 17
초기 성능 목표는 무엇입니까?

A) 20개 시장 수집 주기를 30초 이내 완료하고 대시보드 핵심 조회를 2초 이내 렌더링
B) 마이크로초 단위 초저지연 거래 시스템
C) 성능 목표를 정의하지 않음
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 주기 분석 서비스에 측정 가능한 목표를 부여하며 과도한 실시간 요구를 피합니다.

## Question 18
사용자 인터페이스와 보고서의 기본 언어는 무엇입니까?

A) 한국어를 기본으로 하고 내부 코드와 스키마 명칭은 영어 사용
B) 영어만 사용
C) 런타임 다국어 번역을 필수 제공
X) Other (please describe after [Answer]: tag below)

[Answer]: A

결정 근거: 요청 언어와 국내 거래소 운영 맥락에 맞습니다.

## 답변 검증 결과

- 모든 `[Answer]:` 태그가 유효한 선택지로 채워졌습니다.
- 답변 간 범위, 위험, 일정, 영향의 모순이 없습니다.
- 공개 읽기 전용 데이터, 로컬 우선 실행, 운영 보안 요구를 명확히 분리했습니다.
- 추가 모호점은 요구사항의 명시적 기본값과 설정 가능 범위로 해소했습니다.


# Docker PoC 요구사항

## 의도 분석

- **사용자 요청**: 기존 Argos DCG 서비스를 PoC 형태로 Docker에서 실행
- **요청 유형**: 기존 서비스의 배포 방식 확장
- **범위**: 애플리케이션 로직 변경 없이 빌드, 시작 순서, 저장소와 로컬 ingress 구성 추가
- **복잡도**: Simple to Moderate
- **요구사항 깊이**: Minimal
- **질문 판단**: `PoC`와 `Docker 기반`이라는 경계가 명확하며 기존 위임 결정으로 단일 호스트 로컬 구성을 선택했으므로 별도 질문 파일은 만들지 않음

## 기능 요구사항

- **DP-FR-01**: 동일한 애플리케이션 이미지에서 migration, Streamlit web, worker 명령을 실행할 수 있어야 한다.
- **DP-FR-02**: Docker Compose 한 명령으로 migration 완료 후 web과 worker가 시작되어야 한다.
- **DP-FR-03**: web과 worker는 같은 Docker named volume의 SQLite database를 사용해야 한다.
- **DP-FR-04**: 브라우저 진입점은 host loopback에만 공개하고 hardened reverse proxy가 Streamlit으로 전달해야 한다.
- **DP-FR-05**: 암호화 키와 선택적 LLM/search key는 image나 Compose 파일에 포함하지 않고 로컬 `.env`에서 주입해야 한다.
- **DP-FR-06**: healthcheck, container 상태, 로그, 시작과 종료 방법을 README에서 확인할 수 있어야 한다.
- **DP-FR-07**: 기존 systemd/Caddy production 예제와 비 Docker 개발 명령은 그대로 유지되어야 한다.

## 비기능 요구사항

- Python 3.13 official image, uv 고정 버전과 기존 `uv.lock`을 사용한다.
- application image와 proxy image는 명시적 버전과 digest로 고정한다.
- application container는 non-root, read-only root filesystem, dropped capabilities와 `no-new-privileges`로 실행한다.
- browser port는 기본 `127.0.0.1:8501`에만 bind한다.
- Reverse proxy는 필수 security headers를 추가하고 access log를 stdout에 JSON으로 기록한다.
- SQLite named volume은 host의 암호화된 filesystem에서만 사용하며 보호 payload는 기존 AES-256-GCM 암호화를 유지한다.
- worker는 공개 거래소와 구성된 AI/search provider에 egress한다. Nginx는 Docker Desktop loopback port 전달을 위해 별도 ingress bridge에도 참여하지만 upstream은 web 하나로 고정한다. PoC에서 network-level egress allowlist는 제공하지 않고 application endpoint validation을 유지한다.
- Docker PoC는 로컬 평가용이며 production OIDC, public TLS, backup shipping, central log retention과 orchestration을 대체하지 않는다.

## 인수 기준

1. `docker compose config --quiet`가 성공한다.
2. image build가 기존 lock을 변경하지 않고 완료된다.
3. migration container가 성공한 뒤 web, worker와 proxy가 시작된다.
4. `http://127.0.0.1:8501/_stcore/health`가 성공하고 외부 interface에는 port가 공개되지 않는다.
5. web과 worker가 `/var/lib/argos/argos.db`를 공유하며 재시작 뒤 데이터가 보존된다.
6. Docker artifact contract test와 기존 전체 test suite가 통과한다.
7. dependency 및 container vulnerability scan 실행 방법과 결과 경계를 문서화한다.

## 범위 제외

- production 배포, cloud orchestration, Kubernetes 또는 다중 host scaling
- public domain, ACME certificate 또는 production OIDC 구성
- Ollama/vLLM container 자동 설치와 model 다운로드
- Docker named volume 자동 삭제
- network-level provider domain allowlist

## Security Compliance

| Rule | 상태 | 요구사항 근거 |
|---|---|---|
| SECURITY-01 | Compliant | AES-GCM 보호 payload와 암호화된 host filesystem 전제, provider TLS 유지 |
| SECURITY-02 | Compliant | Caddy JSON access log 요구 |
| SECURITY-03 | Compliant | 기존 구조화 stdout log와 Docker log 수집 경계 유지 |
| SECURITY-04 | Compliant | Caddy 필수 header 요구 |
| SECURITY-05 | Compliant | 새로운 사용자 입력/API 없음; 기존 검증 유지 |
| SECURITY-06 | N/A | cloud IAM policy를 생성하지 않음 |
| SECURITY-07 | Compliant | host ingress loopback 제한; worker egress 예외와 application allowlist 문서화 |
| SECURITY-08 | Compliant | local development auth만 허용하고 production auth 경계를 대체하지 않음 |
| SECURITY-09 | Compliant | non-root, read-only, minimal image와 고정 runtime 요구 |
| SECURITY-10 | Compliant | lock, image digest와 scan 검증 요구 |
| SECURITY-11 | Compliant | proxy, web, worker와 migration 관심사 분리 |
| SECURITY-12 | Compliant | secret은 `.env`로만 주입하고 source/image에 저장하지 않음 |
| SECURITY-13 | Compliant | digest pin과 기존 audit chain 유지 |
| SECURITY-14 | Compliant | healthcheck와 stdout log 제공; 90일 central retention은 production 범위 |
| SECURITY-15 | Compliant | migration ordering, healthcheck와 restart policy 요구 |

Blocking security finding은 없다.

## PBT Compliance

Docker deployment artifact는 business logic, serialization 또는 mutable domain state를 추가하지 않는다. PBT-01부터 PBT-10은 이 요구사항 단계에서 N/A이며 기존 Hypothesis suite와 고정 seed Build and Test gate는 유지한다.

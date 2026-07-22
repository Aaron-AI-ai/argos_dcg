# U-01 Infrastructure Design Plan

## Planning Checklist

- [x] Functional Design, NFR Requirements and NFR Design loaded
- [x] infrastructure-bearing logical components identified
- [x] all mandatory question categories evaluated
- [x] delegated answers recorded
- [x] ambiguity and contradiction analysis completed

## Infrastructure Questions

### Question 1
Deployment Environment의 기준 target은 무엇입니까?

A) macOS/Linux local development와 Linux single-host production reference를 함께 정의하고 cloud vendor는 고정하지 않는다
B) AWS managed services만 사용한다
C) Kubernetes multi-node cluster를 필수로 한다
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2
Compute Infrastructure 구성은 무엇입니까?

A) 한 Linux host에서 별도 systemd service인 Streamlit web과 worker를 non-root 계정으로 실행하고 각각 명시적 CPU, memory, file 및 restart limit을 둔다
B) Streamlit 내부 thread 하나에서 web과 worker를 같이 실행한다
C) serverless function으로만 실행한다
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3
Storage Infrastructure 구성은 무엇입니까?

A) host-local SQLite WAL과 application AES-GCM, encrypted filesystem 또는 volume, 별도 versioned encrypted backup target과 7일 보존을 사용한다
B) browser session state만 저장한다
C) 필수 multi-region database cluster를 사용한다
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4
Messaging Infrastructure 선택은 무엇입니까?

A) SQLite durable job table과 lease를 사용하고 external broker는 현재 load profile에서 제외한다
B) Redis와 Kafka를 모두 필수로 사용한다
C) durable queue 없이 in-memory task만 사용한다
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 5
Networking Infrastructure와 ingress boundary는 무엇입니까?

A) production은 Caddy fixed-major configuration으로 HTTPS, security headers, access log와 request limits를 제공하고 Streamlit은 loopback에만 bind하며 outbound TLS endpoint allowlist와 default-deny inbound를 적용한다
B) Streamlit을 모든 interface의 HTTP로 직접 공개한다
C) 모든 inbound와 outbound port를 허용한다
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 6
Monitoring Infrastructure는 무엇입니까?

A) JSON stdout을 journald에 수집하고 log forwarder로 중앙 보존할 수 있게 하며, CLI health check, worker heartbeat, backup verification과 명시적 alert conditions를 제공한다
B) application print log만 사용한다
C) 모든 payload와 secret을 debug log로 남긴다
X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 7
Shared Infrastructure와 isolation strategy는 무엇입니까?

A) 현재 single-tenant instance마다 runtime account, database, encryption key, backup prefix와 OIDC policy를 분리하고 shared database 또는 shared worker는 사용하지 않는다
B) 모든 tenant가 database와 encryption key를 공유한다
C) 인증과 resource isolation을 두지 않는다
X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Answer Analysis

- 사용자가 cloud provider를 지정하지 않았으므로 vendor-neutral Linux single-host reference가 portability와 현재 capacity profile에 가장 잘 맞습니다.
- web과 worker 분리는 Streamlit rerun에 의한 duplicate scheduler를 차단합니다.
- SQLite durable jobs와 single-writer profile은 external broker가 필요 없는 현재 규모와 일치합니다.
- Caddy는 concrete production ingress reference이며, 다른 equivalent trusted proxy로 대체할 수 있는 contract를 별도로 명시합니다.
- shared infrastructure는 없습니다. instance별 분리가 single-tenant security boundary를 보존합니다.
- 모든 answer는 상호 모순 없이 Functional/NFR Design을 구체화하므로 follow-up question은 필요하지 않습니다.

## Execution Checklist

- [x] development and production reference environment mapping
- [x] compute process, account, sizing and restart mapping
- [x] SQLite, encrypted volume, backup and retention mapping
- [x] durable job and no-broker rationale mapping
- [x] ingress, TLS, OIDC, network and egress mapping
- [x] log, health, metrics and alert mapping
- [x] secret injection and key rotation mapping
- [x] instance isolation and shared-resource assessment
- [x] deployment sequence, restore and rollback procedure
- [x] Security Baseline and PBT compliance assessment
- [x] Markdown and diagram content validation

## Required Artifacts

- [x] Generate `infrastructure-design.md`
- [x] Generate `deployment-architecture.md`
- [x] Evaluate `shared-infrastructure.md` applicability
- [x] Validate infrastructure completeness and consistency

## Approval

- **Plan Status**: Approved through delegated AI-DLC decision authority
- **Selected Answer Pattern**: A for all seven categories
- **Next Action**: Generate Infrastructure Design artifacts

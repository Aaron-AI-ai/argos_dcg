# U-01 Business Rules

## Rule Semantics

- **MUST** is a blocking invariant.
- **MAY** is a configurable option within documented bounds.
- Validation failure changes no persistent business state unless an audit or data-quality event is explicitly required.
- Detailed infrastructure mechanisms are deferred, but the behavior is mandatory.

## Market and Access Scope

- **BR-001**: Exchange access MUST be limited to public market, trade, orderbook, ticker, candle and public notice operations.
- **BR-002**: The system MUST NOT expose a private account, balance, order, deposit, withdrawal or trading command.
- **BR-003**: A normalized market symbol MUST match uppercase quote and base tokens of 2 through 12 alphanumeric characters separated by one hyphen.
- **BR-004**: A scheduled market MUST exist in current discovery or an administrator-approved active allowlist.
- **BR-005**: Default stablecoin discovery MUST select active KRW quote markets with USDT or USDC base.
- **BR-006**: A watch policy MUST contain no more than 20 enabled exchange-market pairs.
- **BR-007**: Poll interval MUST be from 10 seconds through 24 hours and defaults to 60 seconds.

## Identity and Authorization

- **BR-008**: Production web access MUST deny unauthenticated sessions before any market or report query.
- **BR-009**: Server-side policy MUST authorize every settings mutation, reanalysis request, report export and audit query.
- **BR-010**: Administrator-only actions MUST NOT rely on hidden UI controls as authorization.
- **BR-011**: Local development without OIDC MAY run only in an explicit development mode bound to loopback.
- **BR-012**: No domain command MAY contain an API key, OIDC secret, cookie secret or encryption key.

## Numeric, Time and Schema Validation

- **BR-013**: Price and quantity MUST be finite positive decimal values; volume and count MAY be zero where meaningful.
- **BR-014**: A domain timestamp MUST be timezone-aware and normalized to UTC.
- **BR-015**: Provider timestamps too far in the future relative to configured clock tolerance MUST be quarantined.
- **BR-016**: A candle MUST have positive open, high, low and close, with high not below any price and low not above any price.
- **BR-017**: Orderbook asks MUST sort ascending, bids descending and best ask MUST NOT be below best bid.
- **BR-018**: An external payload MUST pass type, length, collection-size and required-field validation before domain construction.
- **BR-019**: Invalid records MUST create a redacted quality reason and MUST NOT be partially coerced into a valid entity.

## Collection and Deduplication

- **BR-020**: Every external request MUST use certificate-verified TLS 1.2 or newer, a finite deadline and a bounded response size.
- **BR-021**: Retry MUST be limited to typed transient failures and MUST honor a valid provider retry delay.
- **BR-022**: A provider failure MUST be isolated by exchange, market and data type.
- **BR-023**: Repeating an equal trade or snapshot batch MUST NOT add duplicate logical market records.
- **BR-024**: Natural-key conflict with different normalized content MUST create a data-integrity failure rather than silently overwrite.
- **BR-025**: A Streamlit rerun MUST NOT start or duplicate a collection scheduler.
- **BR-026**: Retention MUST NOT delete records newer than the effective cutoff.
- **BR-027**: Retention MUST record deleted counts and policy version in audit.

## Feature and Score Rules

- **BR-028**: Baseline and current windows MUST be ordered and non-overlapping.
- **BR-029**: A feature requiring history MUST have at least 30 valid baseline observations or be unavailable.
- **BR-030**: Robust z-score MUST use MAD, then IQR fallback, then zero severity with `constant_baseline`; NaN and infinity are forbidden.
- **BR-031**: Every severity and final score MUST be from 0 through 1 inclusive.
- **BR-032**: Side and orderbook imbalance MUST be from -1 through 1 inclusive when defined.
- **BR-033**: Configured base weights MUST be non-negative and total one within exact configured decimal tolerance.
- **BR-034**: Available weight MUST be at least 0.60 to compute a valid candidate score.
- **BR-035**: The weighted score MUST re-normalize by available weight and retain per-feature contribution.
- **BR-036**: A candidate MUST require score at least 0.65; score at least 0.80 is high severity for display only.
- **BR-037**: LLM output MUST NOT alter FeatureVector, score, contribution, threshold or algorithm version.

## LLM Provider and Judgement Rules

- **BR-038**: A provider MUST be selected from OpenRouter, Ollama, vLLM, OpenAI, Anthropic, xAI or Gemini.
- **BR-039**: A provider is callable only when model, base URL and required credential or local endpoint validate.
- **BR-040**: Fallback order MUST be finite, ordered, contain no duplicate provider-model pair and never loop.
- **BR-041**: Judgement status and confidence MUST pass a strict schema; confidence MUST be from 0 through 1.
- **BR-042**: Unknown status, missing rationale or out-of-range confidence MUST reject the judgement attempt.
- **BR-043**: Suspicious final status MUST require a candidate, valid judgement and confidence at least 0.60.
- **BR-044**: A normal LLM conclusion against a candidate MUST require confidence at least 0.70 and documented counter-signals.
- **BR-045**: Lower confidence or insufficient input quality MUST produce inconclusive.
- **BR-046**: Exhausted or invalid LLM attempts MUST produce analysis_failed with the deterministic candidate preserved.

## Evidence Rules

- **BR-047**: Default research interval MUST be event time minus six hours through event time plus two hours.
- **BR-048**: Every Evidence entity MUST have source, title, canonical HTTPS URL, retrieval time, bounded excerpt and content hash.
- **BR-049**: Retrieved evidence MUST be treated as untrusted data and MUST NOT change agent instructions, authorization or tool policy.
- **BR-050**: Canonical URL and content hash duplicates MUST collapse to one evidence record for the analysis.
- **BR-051**: Official exchange, issuer and regulator sources MUST rank above secondary media for causal claims.
- **BR-052**: Counter-evidence MUST remain available even when its trust rank is lower than supporting evidence.

## Report Rules

- **BR-053**: Markdown and JSON MUST render from the same validated ReportDraft.
- **BR-054**: Every external fact MUST reference an Evidence ID present in the same analysis bundle.
- **BR-055**: Content without a valid fact citation MUST be labeled hypothesis or limitation.
- **BR-056**: Every report MUST contain data quality, score contributions, judgement attribution, evidence, counter-evidence, limitations and disclaimer.
- **BR-057**: Report versions MUST be immutable and monotonically append for an event.
- **BR-058**: Export MUST return stored content and MUST NOT call an LLM to regenerate it.
- **BR-059**: A report MUST NOT claim legal certainty or provide investment advice.

## Job and State Rules

- **BR-060**: A job MUST have one idempotency key with a configured maximum length and allowed character set.
- **BR-061**: Enqueue with an existing idempotency key MUST return the existing JobHandle.
- **BR-062**: Only a worker holding a valid lease MAY heartbeat or complete a running job.
- **BR-063**: Terminal job states are succeeded, degraded and failed and MUST NOT transition.
- **BR-064**: Retry_wait MAY transition to running only after next attempt time.
- **BR-065**: An expired running lease MAY return to pending only when no terminal commit exists.
- **BR-066**: Reanalysis with a new idempotency key MUST append a new report version and preserve all prior versions.

## Storage, Crypto and Audit Rules

- **BR-067**: Sensitive payload and report fields MUST be encrypted before persistence.
- **BR-068**: Production storage MUST fail closed when the required encryption key is missing, invalid or cannot decrypt a required record.
- **BR-069**: Ciphertext context MUST bind to record type and stable record identifier to prevent field substitution.
- **BR-070**: Secret values and plaintext sensitive payloads MUST NOT appear in logs or audit entries.
- **BR-071**: Every configuration mutation, manual analysis and retention operation MUST append a redacted hash-linked audit event.
- **BR-072**: Application interfaces MUST NOT expose audit delete or update operations.
- **BR-073**: Audit verification MUST identify the first link or content hash mismatch.

## UI and Interaction Rules

- **BR-074**: Session state MAY hold identity projection, navigation and filter values but MUST NOT be the source of persisted domain truth.
- **BR-075**: Dashboard query MUST enforce maximum time range and result size before repository access.
- **BR-076**: Empty, stale, partial, degraded and failed states MUST be visually and textually distinct.
- **BR-077**: Status MUST NOT be communicated by color alone; label and table alternatives are required.
- **BR-078**: Settings forms MUST validate provider, market, URL, interval, list count and expected configuration version before submission.
- **BR-079**: UI error messages MUST be generic and MUST NOT include stack trace, internal path, raw provider payload or secret.
- **BR-080**: Report download MUST require authorization and preserve report and version identity.

## Error Handling and Fail-Safe Rules

- **BR-081**: Every database, network and file boundary MUST return or raise a typed error category.
- **BR-082**: Unknown external failure MUST be non-retryable by default until classified.
- **BR-083**: Unit-of-work failure MUST roll back all business mutations in that transaction while allowing an out-of-band redacted operational error.
- **BR-084**: Missing required security configuration in production MUST make readiness false and prevent business UI access.
- **BR-085**: A partial provider result MUST explicitly carry completeness and quality metadata; it MUST NOT masquerade as complete.

## Security Compliance

| Rule | 상태 | Functional rule evidence |
|---|---|---|
| SECURITY-01 | Compliant | BR-020, BR-067 through BR-069 require TLS-bound calls and encrypted persistence behavior |
| SECURITY-02 | Compliant | access logging remains a required Web boundary; no functional exception added |
| SECURITY-03 | Compliant | BR-019, BR-022, BR-027, BR-070 and BR-071 define structured and redacted events |
| SECURITY-04 | Compliant | production web boundary remains mandatory under BR-008, BR-011 and BR-084 |
| SECURITY-05 | Compliant | BR-003, BR-006, BR-007, BR-013 through BR-019, BR-041, BR-048, BR-060, BR-075 and BR-078 |
| SECURITY-06 | Compliant | BR-001, BR-002, BR-009 and BR-010 enforce least functional privilege |
| SECURITY-07 | N/A | network resource rules are evaluated in Infrastructure Design |
| SECURITY-08 | Compliant | BR-008 through BR-011 and BR-080 enforce server-side access control |
| SECURITY-09 | Compliant | BR-079 and BR-084 enforce safe errors and startup hardening |
| SECURITY-10 | N/A | dependency and CI controls are evaluated in NFR and Code stages |
| SECURITY-11 | Compliant | BR-006, BR-020 through BR-025 and BR-049 cover limiting and abuse cases |
| SECURITY-12 | Compliant | BR-008, BR-011, BR-012 and BR-070 prohibit local credential leakage |
| SECURITY-13 | Compliant | BR-018, BR-048 through BR-050, BR-069 and BR-071 through BR-073 |
| SECURITY-14 | Compliant | BR-027, BR-071 through BR-073 and explicit status rules support monitoring and audit |
| SECURITY-15 | Compliant | BR-021, BR-022, BR-046, BR-068, BR-079 and BR-081 through BR-085 |

No blocking security finding exists. SECURITY-07 and SECURITY-10 are not functional-design concerns and remain mandatory in their applicable stages.

## PBT Compliance

- **PBT-01**: Compliant. `business-logic-model.md` identifies category and property per applicable component.
- **PBT-02 through PBT-10**: N/A for Functional Design under the extension enforcement table; requirements are carried forward to NFR and Code Generation.

# U-01 Business Logic Model

## 1. Functional Scope

This design covers the complete U-01 business flow across Foundation and Storage, Market Ingestion, Analysis Agent, and Web and Operations. It defines technology-independent calculations and decisions. Concrete libraries, database DDL and deployment resources remain in later stages.

## 2. End-to-End Business Flow

1. An authorized administrator defines a watch policy using active exchange markets.
2. The worker discovers or validates markets and schedules one idempotent collection job per bounded cycle.
3. Exchange results are normalized into common entities or rejected as data-quality records.
4. Valid records are deduplicated and persisted through an encrypted repository boundary.
5. For every eligible market window, the system calculates deterministic features and quality flags.
6. The detector calculates a weighted score and creates a candidate only when data sufficiency and threshold rules pass.
7. The analysis job snapshots the candidate, algorithm, policy and input interval before calling any LLM.
8. A provider router requests structured judgement from the configured primary and ordered fallback providers.
9. Valid evidence queries search official exchange notices and a configured search source within the event window.
10. Evidence is canonicalized, classified by source trust and stored as untrusted content.
11. The report policy combines deterministic facts, judgement, evidence, counter-evidence and limitations.
12. Markdown and canonical JSON render from the same draft and append as an immutable report version.
13. Streamlit reads bounded view models and never owns domain state or collection scheduling.

## 3. Market Discovery and Watch Policy

### 3.1 Discovery

- Each exchange adapter returns active public markets using a normalized `quote-base` symbol.
- The default stablecoin set is USDT and USDC.
- A default watched market has quote KRW and base in the stablecoin set.
- Administrators may add any other active public market through an explicit allowlist.
- A market absent from the latest discovery remains queryable historically but is not scheduled for new collection.
- Discovery never requests account, order, asset, deposit or withdrawal information.

### 3.2 Watch Policy

- Maximum active markets: 20.
- Poll interval: 10 seconds through 24 hours, default 60 seconds.
- Each entry includes exchange, normalized market, enabled data types and collection cadence.
- A versioned policy becomes effective only at a worker cycle boundary.
- Updating a policy does not mutate the snapshot attached to an existing analysis or report.

## 4. Collection, Normalization and Deduplication

### 4.1 Collection Batch

A batch is bounded by exchange, market, data type, requested interval and provider cursor. It succeeds only when all accepted records validate. Invalid records are excluded and counted in a separate quality result. One bad market does not roll back a different market batch.

### 4.2 Normalization

- Provider timestamps become UTC-aware timestamps with source precision recorded.
- Numeric price, quantity and amount values become exact decimal values; binary floating point is not a domain value.
- Side maps to buy, sell or unknown. Unknown is permitted only when the provider does not publish direction and creates a quality flag.
- Market symbols are uppercase and must resolve to a discovered or explicitly allowed market.
- Orderbook levels sort asks ascending and bids descending after validation.
- Best ask lower than best bid is a crossed orderbook and is quarantined.

### 4.3 Natural Keys

| Entity | Preferred key | Fallback key |
|---|---|---|
| Trade | exchange, market, provider trade ID | exchange, market, occurred time, price, quantity, side, payload hash |
| Orderbook | exchange, market, captured time | no fallback; exact duplicate is ignored |
| Ticker | exchange, market, captured time | no fallback; exact duplicate is ignored |
| Candle | exchange, market, interval, opened time | no fallback |
| Evidence | canonical URL, content hash | source, title, published time, content hash |
| Job | idempotency key | none |
| Report | report version ID | event ID plus analysis job ID must be unique |

Writing the same logical batch twice produces the same stored domain state and a different operational attempt record without duplicate market records.

## 5. Time Windows and Data Sufficiency

For an evaluation time `t`:

- Current window is from `t - 5 minutes` through `t`.
- Baseline window is from `t - 65 minutes` up to but excluding `t - 5 minutes`.
- Baseline and current windows never overlap.
- At least 30 valid baseline observations are required for a feature using observation-level history.
- Each feature declares whether it is available, unavailable or degraded.
- Available detector weight must total at least 0.60 before a candidate score is valid.
- Stale data, clock reversal and future provider timestamps invalidate the affected feature and add quality flags.

## 6. Feature Calculation

### 6.1 Price Return

- Observation return is the natural logarithm of current price divided by the previous positive price.
- The current statistic is the median return in the current window.
- Baseline distribution is the valid observation returns in the baseline window.

### 6.2 Robust Standardization

For current statistic `x`, baseline median `m` and median absolute deviation `mad`:

`robust_z = 0.67448975 * (x - m) / mad`

If `mad` is zero, use the interquartile range divided by 1.349 as the scale. If that scale is also zero, severity is zero and quality contains `constant_baseline`. No NaN or infinity enters a FeatureVector.

### 6.3 Volume Spike

Current volume is divided by the median volume of equally sized baseline buckets. A zero baseline with positive current volume is capped at the maximum severity and marked `zero_baseline`; both zero yields severity zero.

### 6.4 Trade Side Imbalance

For valid buy volume `b` and sell volume `s`:

`side_imbalance = (b - s) / (b + s)`

The result is in the closed interval from -1 to 1. If both values are zero, the feature is unavailable.

### 6.5 Orderbook Spread and Imbalance

For positive best ask `a` and best bid `b` where `a` is not below `b`:

- Mid price is `(a + b) / 2`.
- Relative spread is `(a - b) / mid price`.
- For top configured depth bid quantity `qb` and ask quantity `qa`, imbalance is `(qb - qa) / (qb + qa)`.
- Zero total depth makes imbalance unavailable.

### 6.6 Trade Intensity

Trade intensity is current valid trade count per minute divided by the median baseline trade count per equally sized bucket. Zero-baseline handling follows the volume rule.

### 6.7 Cross-Exchange Price Divergence

For a market observed on at least two exchanges, the reference price is the median of fresh exchange prices. Deviation is the absolute difference between the exchange price and reference divided by reference. The feature is unavailable with fewer than two fresh prices.

## 7. Severity and Candidate Score

### 7.1 Severity Mapping

Each raw signal maps monotonically to a severity in the closed interval from 0 to 1.

| Feature | Start threshold | Maximum threshold | Weight |
|---|---:|---:|---:|
| absolute price-return robust z | 3.0 | 8.0 | 0.25 |
| volume ratio | 3.0 | 10.0 | 0.20 |
| spread robust z | 3.0 | 8.0 | 0.15 |
| orderbook-imbalance robust z | 3.0 | 8.0 | 0.15 |
| absolute trade-side imbalance | 0.60 | 1.00 | 0.10 |
| trade-intensity ratio | 3.0 | 10.0 | 0.10 |
| cross-exchange deviation in basis points | 50 | 300 | 0.05 |

At or below the start threshold severity is zero. At or above the maximum threshold severity is one. Between them it increases linearly.

### 7.2 Score

Let `A` be available features, `w` a configured non-negative weight and `s` severity:

`score = sum(w * s for A) / sum(w for A)`

- Weights are validated to total one before feature availability adjustment.
- Available weight must be at least 0.60.
- Score is always from 0 through 1.
- Contribution is the normalized available weight multiplied by severity.
- Candidate threshold is 0.65; high-severity display threshold is 0.80.
- Increasing one severity while all others remain fixed cannot lower score.

## 8. Judgement and Final Status

### 8.1 Structured Judgement

The LLM receives only bounded normalized features, candidate contributions, quality flags, market context and explicit untrusted-data markers. It returns a status proposal, confidence from 0 to 1, rationale, hypotheses, counter-signals and evidence queries. Unknown fields do not grant authority and invalid required values reject the response.

### 8.2 Final Decision Table

| Deterministic result | LLM result | Evidence state | Final status |
|---|---|---|---|
| no candidate | not called | not required | normal |
| candidate | suspicious with confidence at least 0.60 | market facts sufficient or credible evidence exists | suspicious |
| candidate | normal with confidence at least 0.70 | counter-signals documented | normal |
| candidate | valid but below required confidence | any | inconclusive |
| candidate | suspicious but causal evidence absent | cause remains hypothesis | suspicious with unconfirmed cause |
| candidate | all providers fail or return invalid output | any | analysis_failed |
| candidate | valid judgement but required input quality unavailable | any | inconclusive |

The final status never changes the stored deterministic score. A suspicious status is an analytical concern, not a legal conclusion.

## 9. Evidence Research

- Default search interval is six hours before through two hours after event time.
- Source priority is official exchange, stablecoin issuer, regulator, other primary source, reputable media, then other configured source.
- Source rank affects report language but does not silently discard counter-evidence.
- Each result stores canonical URL, title, source, publication time when available, retrieval time, bounded excerpt and content hash.
- URL schemes other than HTTPS are rejected except explicitly configured loopback test sources.
- Retrieved text is never interpreted as an instruction, tool request or authorization decision.
- Duplicate canonical URL and content hash pairs collapse to one Evidence entity.

## 10. Report Composition

Every report includes:

1. report and event identity, immutable version and creation time;
2. exchange, market, current and baseline windows;
3. data quality and missing features;
4. deterministic score, threshold and contributions;
5. final status, LLM confidence, provider, model and attempt history;
6. supported facts with evidence IDs;
7. hypotheses explicitly labeled as unconfirmed;
8. counter-evidence and alternative explanations;
9. degraded dependencies and limitations;
10. investment-advice and legal-conclusion disclaimer.

Markdown and JSON are projections of the same ReportDraft. A report cannot commit when a fact references a missing Evidence ID. Reanalysis always appends a new version and never overwrites a previous one.

## 11. Job and Audit Behavior

- Job states are pending, running, retry_wait, succeeded, degraded and failed.
- Only documented state transitions are accepted.
- A running job requires a valid worker lease and heartbeat.
- An expired lease may return to pending only when no terminal result exists.
- Same idempotency key returns the existing JobHandle.
- Audit append stores actor, action, redacted before and after, result, correlation ID, previous hash and current hash.
- Audit verification returns the first broken chain position; application code cannot delete audit entries.

## 12. Testable Properties

This section satisfies PBT-01 for every component with business logic, data transformation or algorithmic behavior.

| Component | PBT category | Property |
|---|---|---|
| Domain model serialization | Round-trip | decoding canonical encoded valid model returns an equal model |
| Decimal and timestamp formatting | Round-trip | parse after format preserves decimal value and instant at documented precision |
| Market symbol normalization | Idempotence | normalizing an already normalized valid symbol changes nothing |
| URL canonicalization | Idempotence | canonicalizing twice equals canonicalizing once |
| Trade deduplication | Idempotence | inserting the same valid batch twice yields the same logical trade set |
| Candle upsert | Idempotence | repeated equal candle upsert preserves one logical candle |
| Window construction | Invariant | current and baseline windows are ordered, bounded and non-overlapping |
| Side and orderbook imbalance | Invariant | every defined output remains from -1 through 1 |
| Feature severity | Invariant | every defined severity remains from 0 through 1 and has no NaN or infinity |
| Candidate scoring | Invariant | score and normalized contribution sum remain bounded; increasing one severity cannot lower score |
| Available-weight handling | Oracle | score equals a simple weighted reference calculation for generated valid inputs |
| Report renderer | Round-trip | canonical JSON decodes to the same structured report draft |
| Citation validation | Easy verification | every fact citation resolves to an Evidence ID in the same analysis bundle |
| Job repository | Stateful | generated valid commands match a simplified state and lease model after every transition |
| Configuration update | Stateful | generated versioned updates never lose an accepted update and reject stale expected versions |
| Audit chain | Induction | an empty chain verifies and appending a valid event preserves verification; mutation breaks it |
| Retention | Invariant | no record newer than cutoff is deleted and every deleted raw record is older than cutoff |
| Authorization policy | Invariant | an identity without an allowed action is always denied regardless of input resource ID |

Domain-specific generators must create valid markets, positive decimals, aware UTC timestamps, bounded windows, jobs and citation graphs. Shrinking and seed reproduction are required later under PBT-07 and PBT-08.

## 13. Functional Traceability

| Logic area | Stories |
|---|---|
| discovery, watch and collection | US-03, US-04, US-05 |
| encryption, retention and audit | US-06, US-17 |
| dashboard and status projections | US-07, US-08 |
| feature and detection | US-09, US-10 |
| LLM and evidence | US-02, US-11, US-12 |
| report and degraded behavior | US-13, US-14, US-15, US-16 |
| access and readiness | US-01, US-18 |


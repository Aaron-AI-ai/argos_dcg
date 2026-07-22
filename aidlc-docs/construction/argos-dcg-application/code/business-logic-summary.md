# Business Logic Summary

## Detection Pipeline

`domain/analytics.py` implements deterministic market-window construction, robust median and median absolute deviation statistics, seven bounded feature severities, available-weight normalization and candidate classification. Decimal arithmetic and aware UTC timestamps are preserved through domain and repository boundaries. Missing or invalid signals remain explicitly unavailable and never silently contribute zero weight.

The default feature set is price-return z-score, volume ratio, spread z-score, order-book imbalance z-score, trade-side imbalance, trade-intensity ratio and cross-exchange deviation in basis points. The default candidate and high thresholds are 0.65 and 0.80. The algorithm version and policy hash are persisted with every feature vector and report.

## Analysis and Evidence

`application/analysis.py` persists a deterministic candidate before optional AI work. The provider router executes a finite ordered fallback with timeout, retry, circuit breaker and per-provider bulkhead. A common strict judgement schema prevents provider wire formats from leaking into business rules.

Evidence research uses official exchange notices and optional Tavily results. Evidence text is marked as untrusted, bounded, canonicalized and deduplicated. Final status policy requires valid judgement and citation lineage; exhausted providers produce a transparent degraded report rather than a fabricated conclusion.

## Report and State Invariants

- A report version is immutable and linked to one event and feature vector.
- Factual statements require stored evidence identifiers.
- Markdown and canonical JSON are generated from the same validated draft.
- Export returns stored bytes and performs no model or search call.
- Reanalysis with the same idempotency key returns the existing job.
- A new reanalysis key appends a new report version and preserves prior versions.

## Story Traceability

This layer primarily implements US-09 through US-14 and the analysis portion of US-16. Example tests, scoring oracle properties, URL idempotence, report round trips and normal/degraded pipeline integrations provide the planned automated evidence.

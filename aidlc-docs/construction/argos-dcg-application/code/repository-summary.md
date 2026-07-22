# Repository Summary

## Storage Model

`SQLiteRepository` owns migration, WAL setup, parameterized queries and all persistence contracts. Schema migration `001_initial.sql` creates market data, feature, event, judgement, evidence, report, durable job, provider attempt, configuration, worker heartbeat, quality and audit records.

Protected market payloads, job commands and results, judgements, evidence and reports use AES-256-GCM envelopes. Associated-data context binds schema version, record type, record identifier and field so ciphertext substitution fails authentication. Query identity, bounded timestamps, status, hashes and lineage remain indexable.

## Consistency and Idempotency

- Trade, ticker and order-book natural keys prevent duplicate inserts.
- Candle and market upserts compare canonical content hashes.
- Job enqueue hashes a bounded idempotency key and returns the existing job on conflict.
- Claim is an atomic pending-to-running lease transition.
- Heartbeat and finish require the current lease owner; terminal jobs cannot be finished twice.
- Expired leases return to pending for replacement-worker recovery.
- Configuration snapshot and its audit event commit in one transaction with optimistic version control.
- Report insert and event final status update commit in one transaction.

## Audit and Maintenance

Audit entries form a SHA-256 chain from a fixed genesis hash. Structural redaction runs before detail persistence. Verification returns the first mismatching audit identifier. The backup API requires a new path, uses SQLite's consistent backup operation and validates integrity before success. Raw-data retention never deletes reports or audit history.

Repository example and property tests cover encryption round trips, context substitution rejection, market and trade idempotency, job state, optimistic configuration, audit induction, backup integrity and lease recovery.

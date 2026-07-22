# Performance Test Instructions

## Requirements

- Dashboard and event-list queries: less than 2 seconds at p95.
- Event detail and report history: less than 3 seconds at p95.
- Normal 20-market collection cycle: less than 30 seconds at p95 when upstream latency is within its configured bound.
- Release capacity profile: 2 million combined ticker, orderbook and candle rows and up to 10 million trade rows on the reference host.

## CI Performance Smoke

The default test writes 500 ticker snapshots across 20 markets, warms the query, samples 20 dashboard reads and asserts a p95 below 2 seconds.

```bash
.venv/bin/pytest tests/performance/test_query_performance.py \
  -W error::ResourceWarning \
  -q -s
```

Verified development-host result on 2026-07-21:

- Rows: 500
- Samples: 20
- Dashboard query p95: 0.003759 seconds
- Status: pass

## Reference-Host Target Profile

Run this resource-intensive profile on an isolated copy of the production filesystem and Python build. It generates 100,000 snapshots per market, or 2 million ticker rows total.

```bash
ARGOS_PERF_POINTS_PER_MARKET=100000 \
ARGOS_PERF_SAMPLES=30 \
.venv/bin/pytest tests/performance/test_query_performance.py \
  -W error::ResourceWarning \
  -q -s
```

Record CPU, memory, filesystem type, SQLite file size, Python version, uv lock hash, row count and reported p95. Do not run the target profile against live production storage.

## Staging Collection and End-to-End Latency

The following targets depend on real provider latency and must run in staging with public read-only credentials and no production database:

1. Enable exactly 20 markets using the deployment watchlist format.
2. Run 30 normal collection cycles and record each complete cycle duration.
3. Confirm p95 below 30 seconds and no missing worker heartbeat.
4. Generate representative event/report history and sample dashboard, event-detail and report-history reads 30 times each.
5. Confirm p95 below 2 seconds for dashboard/event list and below 3 seconds for detail/report history.

## Release Interpretation

The CI smoke protects against gross query regressions. The 2-million-row reference profile and staging provider-latency run are mandatory before production release because they are intentionally too resource-intensive and environment-dependent for the normal offline suite.

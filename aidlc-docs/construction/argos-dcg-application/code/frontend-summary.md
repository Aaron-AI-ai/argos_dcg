# Frontend Summary

## Streamlit Boundary

`ui/app.py` performs safe startup assessment, authentication and server-side authorization before rendering business data. Development authentication is available only under the explicit development setting. Production uses Streamlit OIDC, rejects expired sessions and converts only subject, email and bounded group claims into `UserIdentity`; raw claims and tokens are not displayed or logged.

The UI calls application services through `WebContainer`. It does not import SQLite, exchange, LLM or evidence adapters. Stable widget keys provide automation identifiers for Streamlit AppTest.

## Views

- Dashboard: bounded exchange, market and lookback filters, price chart, full table alternative, freshness and recent events.
- Events: event lineage, feature contribution, AI judgement, evidence links and authorized idempotent reanalysis.
- Reports: immutable version selection, safe Markdown, canonical export and version comparison.
- Operations: readiness, schema, worker heartbeat, audit verification and non-secret provider status.
- Settings: public watchlist, retention and thresholds with optimistic version update; secret-bearing keys are rejected.

Navigation is generated from deny-by-default actions. Viewer, operator and admin users therefore receive only permitted controls. Report Markdown disables unsafe HTML. No upload widget or browser-side secret store exists.

## Deployment Controls

Streamlit binds to loopback and enables XSRF and CORS protections. Production OIDC secrets can be loaded from an external file through Streamlit `secrets.files`. Caddy terminates HTTPS, applies security headers and filters OIDC query credentials from access logs.

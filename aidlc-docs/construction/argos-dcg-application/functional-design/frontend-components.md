# U-01 Frontend Components

## Frontend Boundary

Streamlit is a presentation adapter. It receives `UserIdentity`, calls authorized application services and renders immutable view models. It does not create exchange clients, open database connections directly, calculate features, run a scheduler or store secrets and domain entities in session state.

## Application Shell

### AuthGate

- **Inputs**: authentication mode, `st.user` identity projection and safe startup status
- **Local state**: none beyond Streamlit identity cookie managed by OIDC
- **Behavior**: show login action to unauthenticated users, construct UserIdentity after login and stop rendering on unauthorized or not-ready state
- **Validation**: provider subject, email and groups must satisfy server-side AuthorizationPolicy
- **Service integration**: StartupValidator and authorization projection only

### Navigation

- **Inputs**: authorized action set and current route
- **Local state**: selected page name
- **Behavior**: show Dashboard, Events, Reports and Operations; show Settings only to administrator
- **Security**: hidden page links do not replace server-side authorization on page service calls

### StatusBanner

- **Inputs**: HealthSnapshot and current data freshness
- **Behavior**: distinguish healthy, stale, partial, degraded, unavailable and not-ready with icon, text and details
- **Accessibility**: state is never communicated by color alone

## Dashboard Page

### MarketFilterForm

- **Inputs**: active exchange list, market list, permitted time range and defaults
- **Session state**: selected exchanges, markets, metric and time interval only
- **Validation**: at least one exchange and market, maximum 20 selections, bounded interval and allowed metric
- **Service integration**: `QueryService.dashboard`

### MarketMetricChart

- **Inputs**: time-series view containing timezone-aware points, unit and completeness
- **Behavior**: price, volume, spread, orderbook imbalance and trade intensity series with exchange distinction
- **Alternative**: bounded table with timestamp, exchange, market and value
- **Empty state**: explicit no data, stale or filtered-out explanation

### RecentEventsPanel

- **Inputs**: bounded event summaries ordered by evaluation time and score
- **Behavior**: status, score, quality and report availability with link to Event Detail
- **Validation**: page size and allowed sort fields are fixed by query model

## Events Page

### EventSearchForm

- **Inputs**: exchange, market, status, score interval and time interval
- **Session state**: filter values and page token
- **Validation**: score from 0 through 1, start not after end, bounded interval and result size
- **Service integration**: event summary query

### EventDetailPanel

- **Inputs**: EventDetailView
- **Sections**: identity, current and baseline interval, quality, score, contribution table, raw market slices, judgements, evidence and report versions
- **Behavior**: feature contribution is shown numerically and in accessible labels; raw data remains bounded
- **Service integration**: `QueryService.event_detail`

### ReanalysisForm

- **Inputs**: event ID, available provider-model choices and effective policy version
- **Session state**: provider selection and confirmation only
- **Validation**: authorized action, valid provider-model, bounded optional reason and generated idempotency key
- **Behavior**: one submission disables repeat until JobHandle returns; later duplicate submission displays existing job
- **Service integration**: `JobCoordinator.request_reanalysis`

## Reports Page

### ReportSearchForm

- **Inputs**: exchange, market, final status, provider and created interval
- **Session state**: filter and pagination only
- **Validation**: bounded interval, enum values and page size
- **Service integration**: `ReportService.list` through QueryService projection

### ReportViewer

- **Inputs**: authorized stored report view
- **Sections**: summary, data quality, deterministic analysis, judgement, facts, hypotheses, counter-evidence, sources, limitations and disclaimer
- **Behavior**: Evidence IDs link to evidence cards; unconfirmed hypotheses have an explicit label
- **Security**: Markdown is rendered without enabling unsafe HTML

### EvidenceCard

- **Inputs**: title, safe canonical URL, source class, publication and retrieval time, bounded excerpt and relation to claim
- **Behavior**: external link is visually identified and excerpt is displayed as quoted untrusted data
- **Validation**: only previously validated HTTPS URLs are rendered as links

### ReportCompareView

- **Inputs**: two report version IDs and ReportDiff
- **Behavior**: show algorithm, policy, provider, judgement, evidence and limitation differences without rewriting either version
- **Service integration**: `ReportService.compare`

### ReportExportActions

- **Inputs**: report ID and allowed Markdown or JSON format
- **Behavior**: authorized download preserves report and version identity
- **Service integration**: `ReportService.export`

## Operations Page

### WorkerStatusPanel

- **Inputs**: OperationsView worker heartbeat, current lease counts, next run and queue state
- **Behavior**: display stale heartbeat and failed jobs separately from provider failure

### ProviderStatusTable

- **Inputs**: safe provider status for exchanges, LLMs and evidence sources
- **Columns**: provider, configured state, health, last success, error category and retry time
- **Security**: no API key, token, prompt body or unredacted endpoint query

### DataQualityPanel

- **Inputs**: bounded quality summaries by exchange, market and reason
- **Behavior**: distinguish rejected count from valid count and link to affected event context

### AuditVerificationPanel

- **Inputs**: authorized AuditVerification summary
- **Behavior**: show verified count or first mismatch identity, never raw sensitive before and after data

## Settings Page

### WatchPolicyForm

- **Inputs**: active markets, current version, limits and schedule bounds
- **Fields**: exchange-market selections, enabled data types, poll interval and retention days
- **Validation**: active allowlist, maximum 20, 10 seconds through 24 hours, positive bounded retention and expected version
- **Service integration**: `ConfigurationService.apply_update`

### DetectionPolicyForm

- **Inputs**: current and baseline windows, thresholds and feature weights
- **Validation**: non-overlapping positive windows, minimum observations, weights non-negative and total one, candidate threshold from 0 through 1 and available weight at least 0.60
- **Service integration**: versioned configuration update

### ProviderPolicyForm

- **Inputs**: safe configured providers and allowed models
- **Fields**: primary provider-model, ordered fallback provider-model list, timeout and non-secret base URL where editable
- **Validation**: provider enum, unique pairs, HTTPS or approved loopback URL, bounded model name, finite timeout and expected version
- **Security**: secret values are configured outside this form; only configured or missing state is shown

### RolePolicyView

- **Inputs**: safe role and group mapping
- **Behavior**: administrator may change allowed non-secret identifiers if deployment policy permits; otherwise read-only
- **Validation**: bounded allowlist and explicit confirmation

## UI Interaction Flows

### Login to Dashboard

1. AuthGate checks readiness before rendering business data.
2. Unauthenticated user triggers OIDC login.
3. Authenticated identity is converted and authorized.
4. Dashboard loads bounded default filters and safe status.
5. Query failure displays a generic state and correlation ID, not exception detail.

### Event Investigation

1. User filters events and selects one summary.
2. Event Detail loads lineage, features, quality, attempts, evidence and report links.
3. User opens one report or requests authorized reanalysis.
4. Reanalysis immediately displays JobHandle and later status without blocking the Streamlit session.
5. Completion creates a new immutable report version available in the same event view.

### Settings Update

1. Administrator loads current version and safe values.
2. Client form performs basic feedback; server service repeats all validation.
3. Update includes expected version.
4. Conflict leaves the current settings unchanged and asks the user to reload.
5. Success shows the new version and correlation ID; worker applies it at a cycle boundary.

## Session State Rules

Allowed session state:

- current route;
- validated filter selections;
- pagination token scoped to a query;
- non-secret draft form values;
- current JobHandle reference;
- presentation preferences such as timezone fixed to Asia/Seoul.

Forbidden session state:

- exchange, LLM, OIDC or encryption secrets;
- database connection or transaction;
- scheduler or worker instance;
- authoritative domain entity or mutable report body;
- raw untrusted provider or evidence payload.

## Error and Empty States

| State | Required UI behavior |
|---|---|
| unauthorized | show safe denial and no protected component |
| not ready | show missing non-secret requirement category and no business UI |
| no data | explain that filters or collection history produced no records |
| stale | show last success and threshold exceeded |
| partial | show included and rejected scope plus quality summary |
| degraded | show dependency category and available fallback result |
| failed | show generic message, correlation ID and safe next action |
| version conflict | keep user draft, show current version and reload action |

## Frontend Test Mapping

| Component area | Automated behavior |
|---|---|
| AuthGate and Navigation | unauthenticated stop, unauthorized denial and role-specific page visibility |
| Dashboard | filter submission, charts, table alternative, no-data and stale states |
| Events | filter, detail contribution, quality and reanalysis idempotency |
| Reports | citation links, hypothesis labels, compare and export identity |
| Operations | health, worker, provider redaction and audit summary |
| Settings | boundary validation, version conflict and secret non-rendering |

Streamlit AppTest verifies widget interaction and rendering. Authorization, validation and query bounds also require service-level tests because UI visibility is not a security boundary.

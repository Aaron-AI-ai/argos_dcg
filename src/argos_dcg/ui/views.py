"""Korean Streamlit views backed only by authorized application services."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pandas as pd
import streamlit as st

from argos_dcg.application.configuration import PublicConfiguration
from argos_dcg.application.contracts import (
    ConfigurationUpdate,
    DashboardQuery,
    ReanalysisCommand,
)
from argos_dcg.application.reporting import ReportFormat
from argos_dcg.bootstrap.container import WebContainer
from argos_dcg.domain.models import (
    Action,
    AnalysisStatus,
    ExchangeId,
    ProviderId,
    UserIdentity,
)
from argos_dcg.observability.correlation import new_correlation_id


def _as_table(rows: list[dict[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def _event_rows(events: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [
        {
            "이벤트 ID": event.event_id,
            "거래소": event.exchange.value,
            "마켓": event.market,
            "평가 시각": event.evaluated_at,
            "점수": float(event.score),
            "상태": event.status.value,
            "보고서 수": event.report_count,
        }
        for event in events
    ]


def render_dashboard(container: WebContainer, actor: UserIdentity) -> None:
    st.header("시장 대시보드")
    st.caption("공개 시장 데이터의 거래소별 가격 흐름과 최근 이상 이벤트를 비교합니다.")
    left, right = st.columns(2)
    exchanges = left.multiselect(
        "거래소",
        options=[item.value for item in ExchangeId],
        default=[item.value for item in ExchangeId],
        key="dashboard-exchanges",
    )
    market_text = right.text_input(
        "마켓 (쉼표 구분, 최대 20개)",
        value="KRW-USDT,KRW-USDC",
        key="dashboard-markets",
    )
    lookback_hours = st.slider("조회 기간 (시간)", 1, 168, 24, key="dashboard-lookback-hours")
    metric_options = {
        "가격": ("price", "가격", False),
        "누적 거래량": ("volume", "거래량", False),
        "변동률": ("change_rate", "변동률", False),
        "Spread (bps)": ("spread_bps", "bps", True),
        "호가 불균형": ("orderbook_imbalance", "불균형", True),
    }
    selected_metric = st.selectbox(
        "표시 지표",
        options=list(metric_options),
        key="dashboard-metric",
    )
    markets = tuple(
        dict.fromkeys(value.strip().upper() for value in market_text.split(",") if value.strip())
    )[:20]
    if not exchanges or not markets:
        st.info("거래소와 마켓을 한 개 이상 선택하세요.")
        return
    end = datetime.now(UTC)
    view = container.queries.dashboard(
        DashboardQuery(
            exchanges=tuple(ExchangeId(value) for value in exchanges),
            markets=markets,
            start=end - timedelta(hours=lookback_hours),
            end=end,
        ),
        actor,
    )
    st.metric("데이터 신선도", view.freshness)
    if view.partial:
        st.warning("데이터가 오래되었거나 일부 시각이 비정상입니다. 표의 시각을 확인하세요.")
    metric_name, unit_label, use_orderbook = metric_options[str(selected_metric)]
    rows = [dict(item) for item in (view.orderbook_rows if use_orderbook else view.rows)]
    if rows:
        chart = _as_table(rows)
        chart["timestamp"] = pd.to_datetime(chart["timestamp"], utc=True).dt.tz_convert(
            "Asia/Seoul"
        )
        # Altair treats a colon in a field name as a type-code delimiter.
        chart["series"] = chart["exchange"] + " / " + chart["market"]
        chart[metric_name] = pd.to_numeric(chart[metric_name], errors="coerce")
        chart = chart.dropna(subset=[metric_name])
        pivot = chart.pivot_table(index="timestamp", columns="series", values=metric_name)
        st.line_chart(pivot, x_label="Asia/Seoul 시각", y_label=unit_label)
        st.subheader(f"{selected_metric} 데이터 표")
        table = chart[["timestamp", "exchange", "market", metric_name]].rename(
            columns={
                "timestamp": "Asia/Seoul 시각",
                "exchange": "거래소",
                "market": "마켓",
                metric_name: str(selected_metric),
            }
        )
        st.dataframe(table, use_container_width=True, hide_index=True)
    else:
        st.info("선택한 조건에 저장된 시세가 없습니다. 워커 상태와 수집 설정을 확인하세요.")
    st.subheader("최근 이상 이벤트")
    event_table = _as_table(_event_rows(view.events))
    if event_table.empty:
        st.caption("감지된 이벤트가 없습니다.")
    else:
        st.dataframe(event_table, use_container_width=True, hide_index=True)


def render_events(container: WebContainer, actor: UserIdentity) -> None:
    st.header("이상 이벤트")
    events = container.queries.events(actor, limit=100)
    if not events:
        st.info("감지된 이상 이벤트가 없습니다.")
        return
    st.dataframe(_as_table(_event_rows(events)), use_container_width=True, hide_index=True)
    selected = st.selectbox(
        "상세 이벤트",
        options=[item.event_id for item in events],
        format_func=lambda value: next(
            f"{item.market} · {item.status.value} · {float(item.score):.3f}"
            for item in events
            if item.event_id == value
        ),
        key="events-selected-id",
    )
    detail = container.queries.event_detail(str(selected), actor)
    event = detail.event
    columns = st.columns(4)
    columns[0].metric("거래소", event.exchange.value)
    columns[1].metric("마켓", event.market)
    columns[2].metric("이상 점수", f"{float(event.score):.3f}")
    columns[3].metric("분석 상태", event.status.value)

    st.subheader("특성 기여도")
    feature_rows = [
        {
            "특성": feature.name.value,
            "원시값": str(feature.raw_value) if feature.raw_value is not None else None,
            "심각도": str(feature.severity) if feature.severity is not None else None,
            "기여도": str(feature.contribution) if feature.contribution is not None else None,
            "사용 가능": feature.available,
            "품질 표시": ", ".join(sorted(item.value for item in feature.quality_flags)),
        }
        for feature in detail.features.features
    ]
    st.dataframe(_as_table(feature_rows), use_container_width=True, hide_index=True)
    _render_market_window(detail)

    st.subheader("AI 판단 이력")
    judgement_rows = [
        {
            "공급자": item.provider.value,
            "모델": item.model,
            "제안 상태": item.proposed_status.value,
            "신뢰도": str(item.confidence),
            "근거": item.rationale,
            "생성 시각": item.created_at,
        }
        for item in detail.judgements
    ]
    if judgement_rows:
        st.dataframe(_as_table(judgement_rows), use_container_width=True, hide_index=True)
    else:
        st.caption("AI 판단 이력이 없습니다.")

    st.subheader("수집 근거")
    for item in detail.evidence:
        st.markdown(f"- [{item.title}]({item.canonical_url}) · {item.source_name}")
        st.caption(item.excerpt)
    if not detail.evidence:
        st.caption("연결된 외부 근거가 없습니다.")

    actions = container.authorization.actions_for(actor)
    if Action.REQUEST_REANALYSIS in actions:
        _render_reanalysis(container, actor, event.event_id)


def _render_reanalysis(container: WebContainer, actor: UserIdentity, event_id: str) -> None:
    st.subheader("재분석 요청")
    choices = [
        f"{provider.value}:{model}" for provider, model in container.settings.provider_choices()
    ]
    with st.form("reanalysis-form"):
        selected = st.selectbox(
            "우선 공급자·모델",
            options=["자동 폴백", *choices],
            key="reanalysis-provider",
        )
        reason = st.text_input(
            "재분석 사유",
            max_chars=500,
            key="reanalysis-reason",
        )
        submitted = st.form_submit_button("재분석 작업 등록")
    if not submitted:
        return
    provider: ProviderId | None = None
    model: str | None = None
    if selected != "자동 폴백":
        provider_value, model = str(selected).split(":", 1)
        provider = ProviderId(provider_value)
    minute = datetime.now(UTC).replace(second=0, microsecond=0).isoformat()
    digest = hashlib.sha256(
        f"{event_id}|{provider}|{model}|{reason}|{minute}".encode()
    ).hexdigest()[:24]
    handle = container.jobs.request_reanalysis(
        ReanalysisCommand(
            event_id=event_id,
            provider=provider,
            model=model,
            reason=reason,
            idempotency_key=f"ui-reanalysis:{digest}",
            correlation_id=new_correlation_id(),
        ),
        actor,
    )
    st.success(f"재분석 작업이 등록되었습니다: {handle.job_id}")


def _render_market_window(detail: Any) -> None:
    window = detail.market_window
    st.subheader("관련 원자료와 데이터 품질")
    st.caption(
        f"baseline {window.baseline.start.isoformat()} ~ {window.baseline.end.isoformat()} · "
        f"current {window.current.start.isoformat()} ~ {window.current.end.isoformat()}"
    )
    quality_rows = [item.model_dump(mode="json") for item in detail.quality_events]
    if quality_rows:
        st.warning(f"격리된 품질 이벤트 {len(quality_rows)}건")
        st.dataframe(_as_table(quality_rows), use_container_width=True, hide_index=True)
    else:
        st.caption("해당 구간에 격리된 품질 이벤트가 없습니다.")

    tabs = st.tabs(["체결", "Ticker", "호가", "Candle"])
    trade_rows = [
        {
            "시각": item.occurred_at,
            "가격": str(item.price),
            "수량": str(item.quantity),
            "방향": item.side.value,
        }
        for item in window.trades[-1000:]
    ]
    ticker_rows = [
        {
            "시각": item.captured_at,
            "가격": str(item.last_price),
            "누적 거래량": (
                str(item.accumulated_volume) if item.accumulated_volume is not None else None
            ),
            "변동률": str(item.change_rate) if item.change_rate is not None else None,
        }
        for item in window.tickers[-1000:]
    ]
    orderbook_rows = [
        {
            "시각": item.captured_at,
            "최우선 매도": str(item.levels[0].ask_price),
            "최우선 매수": str(item.levels[0].bid_price),
            "매도 잔량": str(item.levels[0].ask_quantity),
            "매수 잔량": str(item.levels[0].bid_quantity),
            "품질 표시": ", ".join(sorted(flag.value for flag in item.quality_flags)),
        }
        for item in window.orderbooks[-1000:]
    ]
    candle_rows = [
        {
            "시각": item.opened_at,
            "주기(초)": item.interval_seconds,
            "시가": str(item.open),
            "고가": str(item.high),
            "저가": str(item.low),
            "종가": str(item.close),
            "거래량": str(item.volume),
        }
        for item in window.candles[-1000:]
    ]
    for tab, rows, total in (
        (tabs[0], trade_rows, len(window.trades)),
        (tabs[1], ticker_rows, len(window.tickers)),
        (tabs[2], orderbook_rows, len(window.orderbooks)),
        (tabs[3], candle_rows, len(window.candles)),
    ):
        with tab:
            st.caption(f"전체 {total}건 중 최근 {len(rows)}건 표시")
            if rows:
                st.dataframe(_as_table(rows), use_container_width=True, hide_index=True)
            else:
                st.caption("해당 구간에 데이터가 없습니다.")


def render_reports(container: WebContainer, actor: UserIdentity) -> None:
    st.header("분석 보고서")
    filter_columns = st.columns(4)
    exchange_value = filter_columns[0].selectbox(
        "거래소",
        ["전체", *[item.value for item in ExchangeId]],
        key="reports-filter-exchange",
    )
    market_value = filter_columns[1].text_input(
        "마켓",
        value="",
        key="reports-filter-market",
    )
    status_value = filter_columns[2].selectbox(
        "상태",
        ["전체", *[item.value for item in AnalysisStatus]],
        key="reports-filter-status",
    )
    provider_value = filter_columns[3].selectbox(
        "공급자",
        ["전체", *[item.value for item in ProviderId]],
        key="reports-filter-provider",
    )
    lookback_days = st.slider(
        "생성 기간 (최근 일수)",
        1,
        3650,
        365,
        key="reports-filter-lookback-days",
    )
    now = datetime.now(UTC)
    reports = container.reports.list(
        actor,
        exchange=(ExchangeId(exchange_value) if exchange_value != "전체" else None),
        market=(market_value.strip().upper() or None),
        status=(AnalysisStatus(status_value) if status_value != "전체" else None),
        provider=(ProviderId(provider_value) if provider_value != "전체" else None),
        created_from=now - timedelta(days=lookback_days),
        created_to=now + timedelta(seconds=1),
        limit=100,
    )
    if not reports:
        st.info("선택한 조건에 생성된 분석 보고서가 없습니다.")
        return
    report_rows = [
        {
            "보고서 ID": item.report_id,
            "버전": item.version,
            "거래소": item.draft.exchange.value,
            "마켓": item.draft.market,
            "상태": item.draft.status.value,
            "공급자": (
                item.draft.attribution.llm_provider.value
                if item.draft.attribution.llm_provider
                else None
            ),
            "모델": item.draft.attribution.llm_model,
            "생성 시각": item.created_at,
        }
        for item in reports
    ]
    st.dataframe(_as_table(report_rows), use_container_width=True, hide_index=True)
    selected = st.selectbox(
        "보고서 버전",
        options=[item.version_id for item in reports],
        format_func=lambda value: next(
            f"{item.draft.market} · v{item.version} · {item.draft.status.value}"
            for item in reports
            if item.version_id == value
        ),
        key="reports-selected-version",
    )
    report = container.reports.get(str(selected), actor)
    st.caption(
        f"보고서 {report.report_id} · 버전 {report.version} · 생성 {report.created_at.isoformat()}"
    )
    st.markdown(report.markdown, unsafe_allow_html=False)
    actions = container.authorization.actions_for(actor)
    if Action.EXPORT_REPORT in actions:
        left, right = st.columns(2)
        markdown = container.reports.export(report.version_id, ReportFormat.MARKDOWN, actor)
        canonical = container.reports.export(report.version_id, ReportFormat.JSON, actor)
        left.download_button(
            "Markdown 내보내기",
            data=markdown.content,
            file_name=markdown.filename,
            mime=markdown.media_type,
            key="reports-download-markdown",
        )
        right.download_button(
            "JSON 내보내기",
            data=canonical.content,
            file_name=canonical.filename,
            mime=canonical.media_type,
            key="reports-download-json",
        )
    related = tuple(item for item in reports if item.report_id == report.report_id)
    if len(related) >= 2:
        _render_report_comparison(container, actor, related)


def _render_report_comparison(
    container: WebContainer, actor: UserIdentity, reports: tuple[Any, ...]
) -> None:
    st.subheader("버전 비교")
    version_ids = [item.version_id for item in reports]
    left_id = st.selectbox("왼쪽 버전", version_ids, key="reports-compare-left")
    right_id = st.selectbox(
        "오른쪽 버전",
        version_ids,
        index=1,
        key="reports-compare-right",
    )
    if left_id == right_id:
        st.caption("서로 다른 버전을 선택하면 변경 내용을 볼 수 있습니다.")
        return
    diff = container.reports.compare(str(left_id), str(right_id), actor)
    st.json(diff.model_dump(mode="json"), expanded=False)


def render_operations(container: WebContainer, actor: UserIdentity) -> None:
    st.header("운영 상태")
    health = container.health.snapshot()
    first, second, third = st.columns(3)
    first.metric("Liveness", "정상" if health.live else "실패")
    second.metric("Readiness", "준비됨" if health.ready else "준비 안 됨")
    third.metric("스키마 버전", health.schema_version)
    if health.reasons:
        st.warning("준비 상태 사유: " + ", ".join(health.reasons))
    operations = container.queries.operations(actor)
    st.subheader("데이터베이스와 워커")
    st.json(
        {
            "database": operations.database,
            "worker_id": operations.worker_id,
            "worker_heartbeat_at": (
                operations.worker_heartbeat_at.isoformat()
                if operations.worker_heartbeat_at
                else None
            ),
            "worker_state": operations.worker_state,
            "audit_verified": operations.audit_verified,
            "audit_first_mismatch": operations.audit_first_mismatch,
        },
        expanded=False,
    )
    st.subheader("LLM 공급자 설정 상태")
    provider_rows = [item.model_dump(mode="json") for item in health.provider_states]
    if provider_rows:
        st.dataframe(_as_table(provider_rows), use_container_width=True, hide_index=True)
    else:
        st.caption("설정된 LLM 공급자가 없습니다. 분석은 결론 불충분 경로를 사용합니다.")
    st.subheader("시장별 수집 상태")
    collection_rows = [item.model_dump(mode="json") for item in operations.collection_statuses]
    if collection_rows:
        st.dataframe(_as_table(collection_rows), use_container_width=True, hide_index=True)
    else:
        st.caption("아직 완료된 수집 주기가 없습니다.")


def render_settings(container: WebContainer, actor: UserIdentity) -> None:
    st.header("공개 설정")
    st.caption("API 키와 암호화 키는 환경 변수로만 관리되며 이 화면에 표시되지 않습니다.")
    status = container.configuration.get_safe_status(actor)
    current = status.public_values
    markets = container.queries.markets(actor)
    candidates = [
        {
            "거래소": item.exchange.value,
            "마켓": item.symbol,
            "기준 자산": item.quote_asset,
            "대상 자산": item.base_asset,
        }
        for item in markets
        if item.quote_asset == "KRW"
        and item.base_asset in container.settings.collection.stablecoins
    ]
    if candidates:
        st.subheader("발견된 KRW 스테이블코인 후보")
        st.dataframe(_as_table(candidates), use_container_width=True, hide_index=True)
    st.json(
        {
            "version": status.version,
            "encryption_configured": status.encryption_configured,
            "tavily_configured": status.tavily_configured,
            "providers": status.providers,
        },
        expanded=False,
    )
    watch_text = "\n".join(
        f"{item.exchange.value},{item.market},{item.poll_interval_seconds}"
        for item in current.watchlist
    )
    provider_order_text = "\n".join(
        f"{item.provider.value},{item.model}" for item in current.provider_order
    )
    with st.form("settings-form"):
        discover = st.checkbox(
            "스테이블코인 마켓 자동 탐색",
            value=current.auto_discover_stablecoins,
            key="settings-auto-discover",
        )
        retention = st.number_input(
            "원시 데이터 보존 일수",
            min_value=1,
            max_value=3650,
            value=current.raw_retention_days,
            key="settings-retention-days",
        )
        watchlist = st.text_area(
            "감시 목록 (거래소,마켓,초; 줄당 한 개, 최대 20개)",
            value=watch_text,
            height=160,
            key="settings-watchlist",
        )
        provider_order = st.text_area(
            "LLM fallback 순서 (공급자,모델; 줄당 한 개)",
            value=provider_order_text,
            height=120,
            key="settings-provider-order",
        )
        candidate = st.number_input(
            "후보 임계값",
            min_value=0.0,
            max_value=1.0,
            value=float(current.detection.candidate_threshold),
            step=0.01,
            key="settings-candidate-threshold",
        )
        high = st.number_input(
            "높음 임계값",
            min_value=0.0,
            max_value=1.0,
            value=float(current.detection.high_threshold),
            step=0.01,
            key="settings-high-threshold",
        )
        submitted = st.form_submit_button("설정 적용")
    if not submitted:
        return
    watch_items = _parse_watchlist(watchlist)
    provider_items = _parse_provider_order(
        provider_order,
        allowed=set(container.settings.provider_choices()),
    )
    values = current.model_dump(mode="json")
    values.update(
        {
            "auto_discover_stablecoins": discover,
            "watchlist": watch_items,
            "provider_order": provider_items,
            "raw_retention_days": int(retention),
            "detection": {
                **values["detection"],
                "candidate_threshold": str(Decimal(str(candidate))),
                "high_threshold": str(Decimal(str(high))),
            },
        }
    )
    PublicConfiguration.model_validate(values)
    snapshot = container.configuration.apply_update(
        actor,
        ConfigurationUpdate(
            expected_version=status.version,
            public_values=values,
            correlation_id=new_correlation_id(),
        ),
    )
    st.success(f"설정 버전 {snapshot.version}이 적용되었습니다.")


def _parse_watchlist(value: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for line_number, raw_line in enumerate(value.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 3:
            raise ValueError(f"감시 목록 {line_number}행은 거래소,마켓,초 형식이어야 합니다.")
        exchange, market, interval = parts
        items.append(
            {
                "exchange": ExchangeId(exchange.lower()).value,
                "market": market.upper(),
                "poll_interval_seconds": int(interval),
                "data_types": ["trade", "orderbook", "ticker", "candle"],
            }
        )
    if len(items) > 20:
        raise ValueError("감시 목록은 최대 20개입니다.")
    return items


def _parse_provider_order(
    value: str, *, allowed: set[tuple[ProviderId, str]]
) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    seen: set[tuple[ProviderId, str]] = set()
    for line_number, raw_line in enumerate(value.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split(",", 1)]
        if len(parts) != 2:
            raise ValueError(f"LLM 순서 {line_number}행은 공급자,모델 형식이어야 합니다.")
        pair = (ProviderId(parts[0].lower()), parts[1])
        if pair not in allowed:
            raise ValueError(f"LLM 순서 {line_number}행은 구성된 공급자가 아닙니다.")
        if pair in seen:
            raise ValueError("LLM fallback 순서에 중복 공급자·모델이 있습니다.")
        seen.add(pair)
        items.append({"provider": pair[0].value, "model": pair[1]})
    if len(items) > 14:
        raise ValueError("LLM fallback 순서는 최대 14개입니다.")
    return items

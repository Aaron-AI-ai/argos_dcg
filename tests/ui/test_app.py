from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.domain.models import (
    AnalysisReport,
    AnalysisStatus,
    Candle,
    DataQualityEvent,
    DataType,
    Evidence,
    EvidenceSourceClass,
    ExchangeId,
    Judgement,
    Market,
    OrderBookLevel,
    OrderBookSnapshot,
    ProviderId,
    Side,
    TickerSnapshot,
    Trade,
)
from argos_dcg.domain.reporting import (
    AnalysisBundle,
    ReportPolicy,
    ReportRenderer,
    normalized_content_hash,
)
from argos_dcg.security.crypto import AesGcmCipher
from argos_dcg.ui.views import _parse_provider_order, _parse_watchlist
from tests.integration.test_analysis_pipeline import _seed_candidate

ROOT = Path(__file__).resolve().parents[2]


def _configure_ready_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    key = base64.b64encode(bytes(range(32))).decode()
    monkeypatch.setenv("ARGOS_ENVIRONMENT", "development")
    monkeypatch.setenv("ARGOS_ALLOW_DEVELOPMENT_AUTH", "true")
    monkeypatch.setenv("ARGOS_ENCRYPTION_KEY", key)
    monkeypatch.setenv("ARGOS_DATABASE_PATH", str(tmp_path / "ui.db"))
    monkeypatch.delenv("ARGOS_LLM_PROVIDERS_JSON", raising=False)


@pytest.mark.ui
def test_app_renders_dashboard_and_authorized_navigation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure_ready_environment(monkeypatch, tmp_path)
    app = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=30).run()
    assert not app.exception
    assert app.header[0].value == "시장 대시보드"
    navigation = app.radio(key="main-navigation")
    assert navigation.options == ["대시보드", "이벤트", "보고서", "운영", "설정"]
    for page, header in (
        ("이벤트", "이상 이벤트"),
        ("보고서", "분석 보고서"),
        ("운영", "운영 상태"),
        ("설정", "공개 설정"),
    ):
        app.radio(key="main-navigation").set_value(page).run()
        assert not app.exception
        assert app.header[0].value == header
    assert app.checkbox(key="settings-auto-discover")


@pytest.mark.ui
def test_app_fails_closed_without_encryption_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARGOS_ENVIRONMENT", "development")
    monkeypatch.delenv("ARGOS_ENCRYPTION_KEY", raising=False)
    app = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=30).run()
    assert not app.exception
    assert app.error
    assert "준비되지 않았습니다" in app.error[0].value
    assert app.code[0].value == "argos generate-key"
    assert not app.radio


@pytest.mark.ui
def test_invalid_secret_canary_is_never_rendered_or_logged(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    canary = "canary-secret-value-not-base64"
    monkeypatch.setenv("ARGOS_ENVIRONMENT", "development")
    monkeypatch.setenv("ARGOS_ENCRYPTION_KEY", canary)
    app = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=30).run()
    captured = capsys.readouterr()
    assert not app.exception
    assert app.error
    assert canary not in str(app)
    assert canary not in captured.out
    assert canary not in captured.err


def test_settings_text_parsers_are_bounded_and_validate_catalog() -> None:
    assert _parse_watchlist("upbit,krw-usdt,60\n\nbithumb,KRW-USDC,120") == [
        {
            "exchange": "upbit",
            "market": "KRW-USDT",
            "poll_interval_seconds": 60,
            "data_types": ["trade", "orderbook", "ticker", "candle"],
        },
        {
            "exchange": "bithumb",
            "market": "KRW-USDC",
            "poll_interval_seconds": 120,
            "data_types": ["trade", "orderbook", "ticker", "candle"],
        },
    ]
    with pytest.raises(ValueError, match="형식"):
        _parse_watchlist("upbit,KRW-USDT")
    with pytest.raises(ValueError, match="최대 20개"):
        _parse_watchlist("\n".join(f"upbit,KRW-USDT,{index + 10}" for index in range(21)))

    allowed = {(ProviderId.OPENAI, "safe-model")}
    assert _parse_provider_order("openai,safe-model", allowed=allowed) == [
        {"provider": "openai", "model": "safe-model"}
    ]
    with pytest.raises(ValueError, match="형식"):
        _parse_provider_order("openai", allowed=allowed)
    with pytest.raises(ValueError, match="구성된 공급자"):
        _parse_provider_order("openai,unknown", allowed=allowed)
    with pytest.raises(ValueError, match="중복"):
        _parse_provider_order("openai,safe-model\nopenai,safe-model", allowed=allowed)


def _seed_ui_database(path: Path) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    repository = SQLiteRepository(path, AesGcmCipher(bytes(range(32)), key_id="local-v1"))
    repository.initialize()
    repository.upsert_markets(
        (
            Market(
                exchange=ExchangeId.UPBIT,
                symbol="KRW-USDT",
                quote_asset="KRW",
                base_asset="USDT",
                discovered_at=now,
            ),
        )
    )
    event = _seed_candidate(repository, now)
    vector = repository.get_feature_vector(event.feature_vector_id)
    assert vector is not None
    trade = Trade(
        trade_key="trade:ui",
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        occurred_at=now - timedelta(minutes=2),
        price=Decimal("1400"),
        quantity=Decimal("10"),
        side=Side.BUY,
    )
    ticker = TickerSnapshot(
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        captured_at=now - timedelta(minutes=1),
        last_price=Decimal("1400"),
        accumulated_volume=Decimal("100"),
        change_rate=Decimal("0.02"),
    )
    book = OrderBookSnapshot(
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        captured_at=now - timedelta(seconds=30),
        levels=(
            OrderBookLevel(
                ask_price=Decimal("1401"),
                ask_quantity=Decimal("2"),
                bid_price=Decimal("1399"),
                bid_quantity=Decimal("5"),
            ),
        ),
    )
    candle = Candle(
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        interval_seconds=60,
        opened_at=now - timedelta(minutes=3),
        open=Decimal("1390"),
        high=Decimal("1410"),
        low=Decimal("1380"),
        close=Decimal("1400"),
        volume=Decimal("20"),
    )
    repository.add_trades((trade,))
    repository.add_tickers((ticker,))
    repository.add_orderbooks((book,))
    repository.upsert_candles((candle,))
    repository.add_quality_events(
        (
            DataQualityEvent(
                quality_event_id="quality:ui",
                exchange=ExchangeId.UPBIT,
                market="KRW-USDT",
                data_type=DataType.TRADE,
                occurred_at=now - timedelta(minutes=1),
                reason="test quarantine",
                record_hash="a" * 64,
                correlation_id="corr:ui-quality",
            ),
        )
    )
    judgement = Judgement(
        judgement_id="judgement:ui",
        event_id=event.event_id,
        proposed_status=AnalysisStatus.SUSPICIOUS,
        confidence=Decimal("0.9"),
        rationale="테스트 이상 신호",
        hypotheses=("공지 영향 가능성",),
        provider=ProviderId.OPENAI,
        model="ui-model",
        attempt_index=1,
        created_at=now,
    )
    evidence = Evidence(
        evidence_id="evidence:ui",
        event_id=event.event_id,
        source_class=EvidenceSourceClass.EXCHANGE,
        source_name="거래소 공지",
        title="USDT 공지",
        canonical_url="https://example.com/notices/ui",
        retrieved_at=now,
        excerpt="[UNTRUSTED] 공개 공지 내용",
        content_hash=normalized_content_hash("공개 공지 내용"),
    )
    repository.add_judgement(judgement)
    repository.add_evidence((evidence,))
    draft = ReportPolicy().compose(
        AnalysisBundle(
            event=event,
            features=vector,
            judgement=judgement,
            evidence=(evidence,),
        )
    )
    renderer = ReportRenderer()
    for version in (1, 2):
        report: AnalysisReport = renderer.make_report(
            draft,
            report_id="report:ui",
            version_id=f"report-version:ui-{version}",
            version=version,
            created_at=now + timedelta(seconds=version),
            actor="worker",
        )
        repository.add_report(report)
    repository.set_worker_heartbeat("worker:ui", now)


@pytest.mark.ui
def test_populated_app_supports_drilldown_reanalysis_reports_and_settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _configure_ready_environment(monkeypatch, tmp_path)
    _seed_ui_database(tmp_path / "ui.db")
    app = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=30).run()
    assert not app.exception
    assert not app.error, [item.value for item in app.error]
    assert any(frame.value is not None for frame in app.dataframe)

    app.radio(key="main-navigation").set_value("이벤트").run()
    assert not app.exception
    assert app.selectbox(key="events-selected-id").value == "event:pipeline"
    submit_reanalysis = next(button for button in app.button if button.label == "재분석 작업 등록")
    submit_reanalysis.click().run()
    assert app.success and "등록되었습니다" in app.success[0].value

    app.radio(key="main-navigation").set_value("보고서").run()
    assert not app.exception
    assert app.selectbox(key="reports-selected-version")
    assert len(app.download_button) == 2
    assert app.json

    app.radio(key="main-navigation").set_value("설정").run()
    assert not app.exception
    submit_settings = next(button for button in app.button if button.label == "설정 적용")
    submit_settings.click().run()
    assert app.success and "설정 버전" in app.success[0].value

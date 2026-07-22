"""Encrypted, parameterized SQLite repository implementation."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from argos_dcg.adapters.storage.migrations import LATEST_SCHEMA_VERSION, apply_migrations
from argos_dcg.domain.errors import DataIntegrityError, StorageError
from argos_dcg.domain.models import (
    AnalysisReport,
    AnalysisStatus,
    AnomalyEvent,
    AuditEvent,
    AuditResult,
    Candle,
    CollectionStatus,
    ConfigurationSnapshot,
    DataQualityEvent,
    Evidence,
    ExchangeId,
    FeatureVector,
    Job,
    JobKind,
    JobStatus,
    Judgement,
    Market,
    MarketWindow,
    OrderBookSnapshot,
    ProviderAttempt,
    TickerSnapshot,
    TimeInterval,
    Trade,
    WriteSummary,
)
from argos_dcg.security.crypto import AesGcmCipher, EncryptedEnvelope
from argos_dcg.security.redaction import redact

ModelT = TypeVar("ModelT", bound=BaseModel)
GENESIS_HASH = "0" * 64


def _canonical_json(value: Any) -> str:
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _content_hash(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode()).hexdigest()


def _iso(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("repository timestamp must be timezone-aware")
    return value.astimezone(UTC).isoformat()


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(UTC)


class SQLiteRepository:
    """One concrete adapter implementing all repository ports for the single Unit."""

    def __init__(self, path: Path, cipher: AesGcmCipher, *, busy_timeout_ms: int = 5000) -> None:
        if busy_timeout_ms < 1 or busy_timeout_ms > 60000:
            raise ValueError("SQLite busy timeout must be bounded")
        self.path = path.resolve()
        self.cipher = cipher
        self.busy_timeout_ms = busy_timeout_ms

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=self.busy_timeout_ms / 1000)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms:d}")
        return connection

    @contextmanager
    def _transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            connection.commit()
        except sqlite3.Error as error:
            connection.rollback()
            raise StorageError("SQLite operation failed", retryable=True) from error
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")
            apply_migrations(connection)
        except sqlite3.Error as error:
            raise StorageError("database migration failed") from error
        finally:
            connection.close()

    def schema_version(self) -> int:
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT MAX(version) AS version FROM schema_migrations"
            ).fetchone()
        return int(row["version"]) if row and row["version"] is not None else 0

    def _encrypt(self, value: Any, *, record_type: str, record_id: str, field: str) -> str:
        context = f"v1:{record_type}:{record_id}:{field}"
        envelope = self.cipher.encrypt(_canonical_json(value).encode(), context)
        return envelope.model_dump_json()

    def _decrypt(
        self,
        payload: str,
        model: type[ModelT],
        *,
        record_type: str,
        record_id: str,
        field: str,
    ) -> ModelT:
        envelope = EncryptedEnvelope.model_validate_json(payload)
        context = f"v1:{record_type}:{record_id}:{field}"
        plaintext = self.cipher.decrypt(envelope, context)
        return model.model_validate_json(plaintext)

    def _decrypt_json(
        self, payload: str, *, record_type: str, record_id: str, field: str
    ) -> dict[str, Any]:
        envelope = EncryptedEnvelope.model_validate_json(payload)
        context = f"v1:{record_type}:{record_id}:{field}"
        plaintext = self.cipher.decrypt(envelope, context)
        decoded = json.loads(plaintext)
        if not isinstance(decoded, dict):
            raise DataIntegrityError("protected repository payload must be an object")
        return decoded

    def upsert_markets(self, markets: Sequence[Market]) -> WriteSummary:
        accepted = duplicates = 0
        with self._transaction(write=True) as connection:
            for market in markets:
                digest = _content_hash(market)
                row = connection.execute(
                    "SELECT content_hash FROM markets WHERE exchange = ? AND symbol = ?",
                    (market.exchange.value, market.symbol),
                ).fetchone()
                if row and row["content_hash"] == digest:
                    duplicates += 1
                    continue
                connection.execute(
                    """
                    INSERT INTO markets(
                        exchange, symbol, active, discovered_at, content_hash, body_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(exchange, symbol) DO UPDATE SET
                        active = excluded.active,
                        discovered_at = excluded.discovered_at,
                        content_hash = excluded.content_hash,
                        body_json = excluded.body_json
                    """,
                    (
                        market.exchange.value,
                        market.symbol,
                        int(market.active),
                        _iso(market.discovered_at),
                        digest,
                        _canonical_json(market),
                    ),
                )
                accepted += 1
        return WriteSummary(accepted=accepted, duplicates=duplicates, rejected=0)

    def list_markets(self, *, active_only: bool = True) -> tuple[Market, ...]:
        query = "SELECT body_json FROM markets"
        params: tuple[int, ...] = ()
        if active_only:
            query += " WHERE active = ?"
            params = (1,)
        query += " ORDER BY exchange, symbol LIMIT 1000"
        with self._transaction() as connection:
            rows = connection.execute(query, params).fetchall()
        return tuple(Market.model_validate_json(row["body_json"]) for row in rows)

    def _insert_protected_many(
        self,
        *,
        table: str,
        columns: tuple[str, ...],
        records: Sequence[tuple[tuple[Any, ...], str, BaseModel]],
        record_type: str,
    ) -> WriteSummary:
        if table not in {"trades", "orderbooks", "tickers", "candles"}:
            raise ValueError("unsupported protected table")
        placeholders = ", ".join("?" for _ in (*columns, "content_hash", "protected_payload"))
        sql = (
            f"INSERT OR IGNORE INTO {table} "
            f"({', '.join((*columns, 'content_hash', 'protected_payload'))}) "
            f"VALUES ({placeholders})"
        )
        where = (
            " AND ".join(f"{column} = ?" for column in columns[: len(records[0][0])])
            if records
            else ""
        )
        accepted = duplicates = 0
        with self._transaction(write=True) as connection:
            for key_values, record_id, model in records:
                digest = _content_hash(model)
                payload = self._encrypt(
                    model, record_type=record_type, record_id=record_id, field="payload"
                )
                values = (*key_values, digest, payload)
                cursor = connection.execute(sql, values)
                if cursor.rowcount == 1:
                    accepted += 1
                    continue
                row = connection.execute(
                    f"SELECT content_hash FROM {table} WHERE {where}", key_values
                ).fetchone()
                if row is None or row["content_hash"] != digest:
                    raise DataIntegrityError(f"{record_type} natural key has different content")
                duplicates += 1
        return WriteSummary(accepted=accepted, duplicates=duplicates, rejected=0)

    def add_trades(self, trades: Sequence[Trade]) -> WriteSummary:
        records = [
            (
                (
                    item.trade_key,
                    item.exchange.value,
                    item.market,
                    _iso(item.occurred_at),
                ),
                item.trade_key,
                item,
            )
            for item in trades
        ]
        return self._insert_protected_many(
            table="trades",
            columns=("trade_key", "exchange", "market", "occurred_at"),
            records=records,
            record_type="trade",
        )

    def add_orderbooks(self, snapshots: Sequence[OrderBookSnapshot]) -> WriteSummary:
        records = [
            (
                (item.exchange.value, item.market, _iso(item.captured_at)),
                f"{item.exchange.value}:{item.market}:{_iso(item.captured_at)}",
                item,
            )
            for item in snapshots
        ]
        return self._insert_protected_many(
            table="orderbooks",
            columns=("exchange", "market", "captured_at"),
            records=records,
            record_type="orderbook",
        )

    def add_tickers(self, snapshots: Sequence[TickerSnapshot]) -> WriteSummary:
        records = [
            (
                (item.exchange.value, item.market, _iso(item.captured_at)),
                f"{item.exchange.value}:{item.market}:{_iso(item.captured_at)}",
                item,
            )
            for item in snapshots
        ]
        return self._insert_protected_many(
            table="tickers",
            columns=("exchange", "market", "captured_at"),
            records=records,
            record_type="ticker",
        )

    def upsert_candles(self, candles: Sequence[Candle]) -> WriteSummary:
        records = [
            (
                (
                    item.exchange.value,
                    item.market,
                    item.interval_seconds,
                    _iso(item.opened_at),
                ),
                (
                    f"{item.exchange.value}:{item.market}:{item.interval_seconds}:"
                    f"{_iso(item.opened_at)}"
                ),
                item,
            )
            for item in candles
        ]
        return self._insert_protected_many(
            table="candles",
            columns=("exchange", "market", "interval_seconds", "opened_at"),
            records=records,
            record_type="candle",
        )

    def add_quality_events(self, events: Sequence[DataQualityEvent]) -> WriteSummary:
        accepted = duplicates = 0
        with self._transaction(write=True) as connection:
            for item in events:
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO data_quality_events(
                        quality_event_id, exchange, market, data_type, occurred_at,
                        reason, record_hash, correlation_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.quality_event_id,
                        item.exchange.value,
                        item.market,
                        item.data_type.value,
                        _iso(item.occurred_at),
                        item.reason,
                        item.record_hash,
                        item.correlation_id,
                    ),
                )
                if cursor.rowcount == 1:
                    accepted += 1
                else:
                    duplicates += 1
        return WriteSummary(accepted=accepted, duplicates=duplicates, rejected=0)

    def _load_protected_range(
        self,
        *,
        table: str,
        time_column: str,
        exchange: ExchangeId,
        market: str,
        start: datetime,
        end: datetime,
        model: type[ModelT],
        record_type: str,
        id_columns: tuple[str, ...],
        limit: int,
    ) -> tuple[ModelT, ...]:
        if table not in {"trades", "orderbooks", "tickers", "candles"}:
            raise ValueError("unsupported protected table")
        with self._transaction() as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM {table}
                WHERE exchange = ? AND market = ? AND {time_column} >= ? AND {time_column} < ?
                ORDER BY {time_column} ASC LIMIT ?
                """,
                (exchange.value, market, _iso(start), _iso(end), limit),
            ).fetchall()
        result: list[ModelT] = []
        for row in rows:
            record_id = ":".join(str(row[column]) for column in id_columns)
            result.append(
                self._decrypt(
                    row["protected_payload"],
                    model,
                    record_type=record_type,
                    record_id=record_id,
                    field="payload",
                )
            )
        return tuple(result)

    def load_window(
        self,
        exchange: ExchangeId,
        market: str,
        baseline_start: datetime,
        current_end: datetime,
        *,
        current_window_minutes: int = 5,
    ) -> MarketWindow:
        if not 1 <= current_window_minutes <= 60:
            raise ValueError("current window length is out of bounds")
        current_start = current_end - timedelta(minutes=current_window_minutes)
        if baseline_start >= current_start:
            raise ValueError("baseline must precede current window")
        trades = self._load_protected_range(
            table="trades",
            time_column="occurred_at",
            exchange=exchange,
            market=market,
            start=baseline_start,
            end=current_end,
            model=Trade,
            record_type="trade",
            id_columns=("trade_key",),
            limit=10000,
        )
        orderbooks = self._load_protected_range(
            table="orderbooks",
            time_column="captured_at",
            exchange=exchange,
            market=market,
            start=baseline_start,
            end=current_end,
            model=OrderBookSnapshot,
            record_type="orderbook",
            id_columns=("exchange", "market", "captured_at"),
            limit=2000,
        )
        tickers = self._load_protected_range(
            table="tickers",
            time_column="captured_at",
            exchange=exchange,
            market=market,
            start=baseline_start,
            end=current_end,
            model=TickerSnapshot,
            record_type="ticker",
            id_columns=("exchange", "market", "captured_at"),
            limit=10000,
        )
        candles = self._load_protected_range(
            table="candles",
            time_column="opened_at",
            exchange=exchange,
            market=market,
            start=baseline_start,
            end=current_end,
            model=Candle,
            record_type="candle",
            id_columns=("exchange", "market", "interval_seconds", "opened_at"),
            limit=2000,
        )
        return MarketWindow(
            exchange=exchange,
            market=market,
            evaluation_at=current_end,
            current=TimeInterval(start=current_start, end=current_end),
            baseline=TimeInterval(start=baseline_start, end=current_start),
            trades=trades,
            orderbooks=orderbooks,
            tickers=tickers,
            candles=candles,
        )

    def save_feature_vector(self, vector: FeatureVector) -> None:
        payload = self._encrypt(
            vector,
            record_type="feature_vector",
            record_id=vector.feature_vector_id,
            field="payload",
        )
        with self._transaction(write=True) as connection:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO feature_vectors(
                    feature_vector_id, exchange, market, evaluation_at,
                    algorithm_version, policy_hash, protected_payload
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    vector.feature_vector_id,
                    vector.exchange.value,
                    vector.market,
                    _iso(vector.evaluation_at),
                    vector.algorithm_version,
                    vector.policy_hash,
                    payload,
                ),
            )
            if cursor.rowcount == 0:
                row = connection.execute(
                    "SELECT protected_payload FROM feature_vectors WHERE feature_vector_id = ?",
                    (vector.feature_vector_id,),
                ).fetchone()
                existing = self._decrypt(
                    row["protected_payload"],
                    FeatureVector,
                    record_type="feature_vector",
                    record_id=vector.feature_vector_id,
                    field="payload",
                )
                if existing != vector:
                    raise DataIntegrityError("feature vector identity conflict")

    def get_feature_vector(self, feature_vector_id: str) -> FeatureVector | None:
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT protected_payload FROM feature_vectors WHERE feature_vector_id = ?",
                (feature_vector_id,),
            ).fetchone()
        if row is None:
            return None
        return self._decrypt(
            row["protected_payload"],
            FeatureVector,
            record_type="feature_vector",
            record_id=feature_vector_id,
            field="payload",
        )

    def save_event(self, event: AnomalyEvent) -> None:
        payload = self._encrypt(
            event, record_type="anomaly_event", record_id=event.event_id, field="payload"
        )
        with self._transaction(write=True) as connection:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO anomaly_events(
                    event_id, feature_vector_id, exchange, market, evaluation_at,
                    score, status, protected_payload
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.feature_vector_id,
                    event.exchange.value,
                    event.market,
                    _iso(event.evaluation_at),
                    str(event.score),
                    event.status.value,
                    payload,
                ),
            )
            if cursor.rowcount == 0:
                row = connection.execute(
                    "SELECT protected_payload FROM anomaly_events WHERE event_id = ?",
                    (event.event_id,),
                ).fetchone()
                existing = self._decrypt(
                    row["protected_payload"],
                    AnomalyEvent,
                    record_type="anomaly_event",
                    record_id=event.event_id,
                    field="payload",
                )
                if existing != event:
                    raise DataIntegrityError("anomaly event identity conflict")

    def update_event_status(self, event_id: str, status: str) -> None:
        target = AnalysisStatus(status)
        with self._transaction(write=True) as connection:
            row = connection.execute(
                "SELECT protected_payload, status FROM anomaly_events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            if row is None:
                raise DataIntegrityError("anomaly event does not exist")
            event = self._decrypt(
                row["protected_payload"],
                AnomalyEvent,
                record_type="anomaly_event",
                record_id=event_id,
                field="payload",
            )
            if event.status is not AnalysisStatus.PENDING_ANALYSIS and event.status is not target:
                raise DataIntegrityError("terminal anomaly status cannot transition")
            updated = event.model_copy(update={"status": target})
            connection.execute(
                "UPDATE anomaly_events SET status = ?, protected_payload = ? WHERE event_id = ?",
                (
                    target.value,
                    self._encrypt(
                        updated,
                        record_type="anomaly_event",
                        record_id=event_id,
                        field="payload",
                    ),
                    event_id,
                ),
            )

    def get_event(self, event_id: str) -> AnomalyEvent | None:
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT protected_payload FROM anomaly_events WHERE event_id = ?", (event_id,)
            ).fetchone()
        if row is None:
            return None
        return self._decrypt(
            row["protected_payload"],
            AnomalyEvent,
            record_type="anomaly_event",
            record_id=event_id,
            field="payload",
        )

    def list_events(self, *, limit: int = 100) -> tuple[AnomalyEvent, ...]:
        if not 1 <= limit <= 1000:
            raise ValueError("event query limit is out of bounds")
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT event_id, protected_payload FROM anomaly_events "
                "ORDER BY evaluation_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return tuple(
            self._decrypt(
                row["protected_payload"],
                AnomalyEvent,
                record_type="anomaly_event",
                record_id=row["event_id"],
                field="payload",
            )
            for row in rows
        )

    def add_judgement(self, judgement: Judgement) -> None:
        payload = self._encrypt(
            judgement,
            record_type="judgement",
            record_id=judgement.judgement_id,
            field="payload",
        )
        with self._transaction(write=True) as connection:
            try:
                connection.execute(
                    """
                    INSERT INTO judgements(
                        judgement_id, event_id, provider, model, attempt_index,
                        created_at, protected_payload
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        judgement.judgement_id,
                        judgement.event_id,
                        judgement.provider.value,
                        judgement.model,
                        judgement.attempt_index,
                        _iso(judgement.created_at),
                        payload,
                    ),
                )
            except sqlite3.IntegrityError as error:
                raise DataIntegrityError("judgement identity must be append-only") from error

    def list_judgements(self, event_id: str) -> tuple[Judgement, ...]:
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT judgement_id, protected_payload FROM judgements "
                "WHERE event_id = ? ORDER BY created_at, attempt_index LIMIT 100",
                (event_id,),
            ).fetchall()
        return tuple(
            self._decrypt(
                row["protected_payload"],
                Judgement,
                record_type="judgement",
                record_id=row["judgement_id"],
                field="payload",
            )
            for row in rows
        )

    def add_evidence(self, evidence: Sequence[Evidence]) -> WriteSummary:
        accepted = duplicates = 0
        with self._transaction(write=True) as connection:
            for item in evidence:
                url_hash = hashlib.sha256(str(item.canonical_url).encode()).hexdigest()
                payload = self._encrypt(
                    item, record_type="evidence", record_id=item.evidence_id, field="payload"
                )
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO evidence(
                        evidence_id, event_id, source_class, url_hash, retrieved_at,
                        content_hash, protected_payload
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.evidence_id,
                        item.event_id,
                        item.source_class.value,
                        url_hash,
                        _iso(item.retrieved_at),
                        item.content_hash,
                        payload,
                    ),
                )
                if cursor.rowcount == 1:
                    accepted += 1
                else:
                    duplicates += 1
        return WriteSummary(accepted=accepted, duplicates=duplicates, rejected=0)

    def list_evidence(self, event_id: str) -> tuple[Evidence, ...]:
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT evidence_id, protected_payload FROM evidence "
                "WHERE event_id = ? ORDER BY retrieved_at LIMIT 100",
                (event_id,),
            ).fetchall()
        return tuple(
            self._decrypt(
                row["protected_payload"],
                Evidence,
                record_type="evidence",
                record_id=row["evidence_id"],
                field="payload",
            )
            for row in rows
        )

    def add_report(self, report: AnalysisReport) -> None:
        payload = self._encrypt(
            report, record_type="report", record_id=report.version_id, field="payload"
        )
        with self._transaction(write=True) as connection:
            try:
                connection.execute(
                    """
                    INSERT INTO reports(
                        version_id, report_id, event_id, version, status,
                        created_at, protected_payload
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        report.version_id,
                        report.report_id,
                        report.draft.event_id,
                        report.version,
                        report.draft.status.value,
                        _iso(report.created_at),
                        payload,
                    ),
                )
                event_row = connection.execute(
                    "SELECT protected_payload FROM anomaly_events WHERE event_id = ?",
                    (report.draft.event_id,),
                ).fetchone()
                if event_row is None:
                    raise DataIntegrityError("report event does not exist")
                event = self._decrypt(
                    event_row["protected_payload"],
                    AnomalyEvent,
                    record_type="anomaly_event",
                    record_id=report.draft.event_id,
                    field="payload",
                )
                updated = event.model_copy(update={"status": report.draft.status})
                connection.execute(
                    "UPDATE anomaly_events SET status = ?, protected_payload = ? "
                    "WHERE event_id = ?",
                    (
                        report.draft.status.value,
                        self._encrypt(
                            updated,
                            record_type="anomaly_event",
                            record_id=report.draft.event_id,
                            field="payload",
                        ),
                        report.draft.event_id,
                    ),
                )
            except sqlite3.IntegrityError as error:
                raise DataIntegrityError("report versions are immutable and unique") from error

    def next_report_version(self, event_id: str) -> int:
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM reports WHERE event_id = ?",
                (event_id,),
            ).fetchone()
        return int(row["version"]) + 1

    def get_report(self, version_id: str) -> AnalysisReport | None:
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT protected_payload FROM reports WHERE version_id = ?", (version_id,)
            ).fetchone()
        if row is None:
            return None
        return self._decrypt(
            row["protected_payload"],
            AnalysisReport,
            record_type="report",
            record_id=version_id,
            field="payload",
        )

    def list_reports(
        self, *, event_id: str | None = None, limit: int = 100
    ) -> tuple[AnalysisReport, ...]:
        if not 1 <= limit <= 1000:
            raise ValueError("report query limit is out of bounds")
        query = "SELECT version_id, protected_payload FROM reports"
        params: tuple[Any, ...]
        if event_id is None:
            query += " ORDER BY created_at DESC LIMIT ?"
            params = (limit,)
        else:
            query += " WHERE event_id = ? ORDER BY version DESC LIMIT ?"
            params = (event_id, limit)
        with self._transaction() as connection:
            rows = connection.execute(query, params).fetchall()
        return tuple(
            self._decrypt(
                row["protected_payload"],
                AnalysisReport,
                record_type="report",
                record_id=row["version_id"],
                field="payload",
            )
            for row in rows
        )

    def dashboard_tickers(
        self,
        *,
        exchanges: Sequence[ExchangeId],
        markets: Sequence[str],
        start: datetime,
        end: datetime,
        limit: int,
    ) -> tuple[TickerSnapshot, ...]:
        if not exchanges or len(exchanges) > 2 or not markets or len(markets) > 20:
            raise ValueError("dashboard exchange or market scope is out of bounds")
        if not 1 <= limit <= 10000 or start >= end:
            raise ValueError("dashboard query bounds are invalid")
        exchange_marks = ",".join("?" for _ in exchanges)
        market_marks = ",".join("?" for _ in markets)
        params = (
            *(item.value for item in exchanges),
            *markets,
            _iso(start),
            _iso(end),
            limit,
        )
        with self._transaction() as connection:
            rows = connection.execute(
                f"""
                SELECT exchange, market, captured_at, protected_payload FROM tickers
                WHERE exchange IN ({exchange_marks}) AND market IN ({market_marks})
                  AND captured_at >= ? AND captured_at < ?
                ORDER BY captured_at ASC LIMIT ?
                """,
                params,
            ).fetchall()
        return tuple(
            self._decrypt(
                row["protected_payload"],
                TickerSnapshot,
                record_type="ticker",
                record_id=f"{row['exchange']}:{row['market']}:{row['captured_at']}",
                field="payload",
            )
            for row in rows
        )

    def dashboard_orderbooks(
        self,
        *,
        exchanges: Sequence[ExchangeId],
        markets: Sequence[str],
        start: datetime,
        end: datetime,
        limit: int,
    ) -> tuple[OrderBookSnapshot, ...]:
        if not exchanges or len(exchanges) > 2 or not markets or len(markets) > 20:
            raise ValueError("dashboard exchange or market scope is out of bounds")
        if not 1 <= limit <= 10000 or start >= end:
            raise ValueError("dashboard query bounds are invalid")
        exchange_marks = ",".join("?" for _ in exchanges)
        market_marks = ",".join("?" for _ in markets)
        params = (
            *(item.value for item in exchanges),
            *markets,
            _iso(start),
            _iso(end),
            limit,
        )
        with self._transaction() as connection:
            rows = connection.execute(
                f"""
                SELECT exchange, market, captured_at, protected_payload FROM orderbooks
                WHERE exchange IN ({exchange_marks}) AND market IN ({market_marks})
                  AND captured_at >= ? AND captured_at < ?
                ORDER BY captured_at ASC LIMIT ?
                """,
                params,
            ).fetchall()
        return tuple(
            self._decrypt(
                row["protected_payload"],
                OrderBookSnapshot,
                record_type="orderbook",
                record_id=f"{row['exchange']}:{row['market']}:{row['captured_at']}",
                field="payload",
            )
            for row in rows
        )

    def list_quality_events(
        self,
        *,
        exchange: ExchangeId,
        market: str,
        start: datetime,
        end: datetime,
        limit: int = 100,
    ) -> tuple[DataQualityEvent, ...]:
        if start >= end or not 1 <= limit <= 1000:
            raise ValueError("quality event query bounds are invalid")
        with self._transaction() as connection:
            rows = connection.execute(
                """
                SELECT * FROM data_quality_events
                WHERE exchange = ? AND market = ?
                  AND occurred_at >= ? AND occurred_at < ?
                ORDER BY occurred_at ASC LIMIT ?
                """,
                (exchange.value, market, _iso(start), _iso(end), limit),
            ).fetchall()
        return tuple(
            DataQualityEvent(
                quality_event_id=row["quality_event_id"],
                exchange=row["exchange"],
                market=row["market"],
                data_type=row["data_type"],
                occurred_at=_parse_time(row["occurred_at"]),
                reason=row["reason"],
                record_hash=row["record_hash"],
                correlation_id=row["correlation_id"],
            )
            for row in rows
        )

    def enqueue_job(
        self,
        *,
        kind: JobKind,
        command: dict[str, Any],
        idempotency_key: str,
        correlation_id: str,
        maximum_attempts: int,
        now: datetime,
    ) -> Job:
        if not 8 <= len(idempotency_key) <= 200:
            raise ValueError("idempotency key length is out of bounds")
        key_hash = hashlib.sha256(idempotency_key.encode()).hexdigest()
        with self._transaction(write=True) as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE idempotency_hash = ?", (key_hash,)
            ).fetchone()
            if row is not None:
                return self._job_from_row(row)
            job_id = f"job:{uuid.uuid4().hex}"
            payload = self._encrypt(
                {"idempotency_key": idempotency_key, "command": command},
                record_type="job",
                record_id=job_id,
                field="command",
            )
            connection.execute(
                """
                INSERT INTO jobs(
                    job_id, idempotency_hash, kind, status, attempt, maximum_attempts,
                    command_payload, correlation_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    key_hash,
                    kind.value,
                    JobStatus.PENDING.value,
                    maximum_attempts,
                    payload,
                    correlation_id,
                    _iso(now),
                    _iso(now),
                ),
            )
            row = connection.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            return self._job_from_row(row)

    def _job_from_row(self, row: sqlite3.Row) -> Job:
        protected = self._decrypt_json(
            row["command_payload"],
            record_type="job",
            record_id=row["job_id"],
            field="command",
        )
        result = None
        if row["result_payload"]:
            result = self._decrypt_json(
                row["result_payload"],
                record_type="job",
                record_id=row["job_id"],
                field="result",
            )
        return Job(
            job_id=row["job_id"],
            idempotency_key=protected["idempotency_key"],
            kind=JobKind(row["kind"]),
            status=JobStatus(row["status"]),
            attempt=row["attempt"],
            maximum_attempts=row["maximum_attempts"],
            next_attempt_at=_parse_time(row["next_attempt_at"]) if row["next_attempt_at"] else None,
            lease_owner=row["lease_owner"],
            lease_until=_parse_time(row["lease_until"]) if row["lease_until"] else None,
            command=protected["command"],
            result=result,
            correlation_id=row["correlation_id"],
            created_at=_parse_time(row["created_at"]),
            updated_at=_parse_time(row["updated_at"]),
        )

    def claim_job(self, *, worker_id: str, now: datetime, lease_until: datetime) -> Job | None:
        if lease_until <= now:
            raise ValueError("job lease must end after claim time")
        with self._transaction(write=True) as connection:
            row = connection.execute(
                """
                SELECT * FROM jobs
                WHERE status = ? OR (status = ? AND next_attempt_at <= ?)
                ORDER BY created_at ASC LIMIT 1
                """,
                (JobStatus.PENDING.value, JobStatus.RETRY_WAIT.value, _iso(now)),
            ).fetchone()
            if row is None:
                return None
            cursor = connection.execute(
                """
                UPDATE jobs SET status = ?, attempt = attempt + 1, lease_owner = ?,
                    lease_until = ?, next_attempt_at = NULL, updated_at = ?
                WHERE job_id = ? AND status = ?
                """,
                (
                    JobStatus.RUNNING.value,
                    worker_id,
                    _iso(lease_until),
                    _iso(now),
                    row["job_id"],
                    row["status"],
                ),
            )
            if cursor.rowcount != 1:
                return None
            claimed = connection.execute(
                "SELECT * FROM jobs WHERE job_id = ?", (row["job_id"],)
            ).fetchone()
            return self._job_from_row(claimed)

    def heartbeat_job(
        self, *, job_id: str, worker_id: str, now: datetime, lease_until: datetime
    ) -> None:
        if lease_until <= now:
            raise ValueError("heartbeat lease must end in the future")
        with self._transaction(write=True) as connection:
            cursor = connection.execute(
                """
                UPDATE jobs SET lease_until = ?, updated_at = ?
                WHERE job_id = ? AND status = ? AND lease_owner = ? AND lease_until >= ?
                """,
                (
                    _iso(lease_until),
                    _iso(now),
                    job_id,
                    JobStatus.RUNNING.value,
                    worker_id,
                    _iso(now),
                ),
            )
            if cursor.rowcount != 1:
                raise DataIntegrityError("worker does not hold a valid job lease")

    def finish_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        status: JobStatus,
        result: dict[str, Any],
        now: datetime,
        next_attempt_at: datetime | None = None,
    ) -> None:
        if status not in {
            JobStatus.SUCCEEDED,
            JobStatus.DEGRADED,
            JobStatus.FAILED,
            JobStatus.RETRY_WAIT,
        }:
            raise ValueError("job finish status is invalid")
        if (status is JobStatus.RETRY_WAIT) != (next_attempt_at is not None):
            raise ValueError("retry_wait requires exactly one next attempt time")
        payload = self._encrypt(result, record_type="job", record_id=job_id, field="result")
        with self._transaction(write=True) as connection:
            cursor = connection.execute(
                """
                UPDATE jobs SET status = ?, result_payload = ?, lease_owner = NULL,
                    lease_until = NULL, next_attempt_at = ?, updated_at = ?
                WHERE job_id = ? AND status = ? AND lease_owner = ?
                """,
                (
                    status.value,
                    payload,
                    _iso(next_attempt_at) if next_attempt_at else None,
                    _iso(now),
                    job_id,
                    JobStatus.RUNNING.value,
                    worker_id,
                ),
            )
            if cursor.rowcount != 1:
                raise DataIntegrityError("job terminal transition requires a valid lease")

    def recover_expired_jobs(self, *, now: datetime) -> int:
        with self._transaction(write=True) as connection:
            cursor = connection.execute(
                """
                UPDATE jobs SET status = ?, lease_owner = NULL, lease_until = NULL, updated_at = ?
                WHERE status = ? AND lease_until < ?
                """,
                (JobStatus.PENDING.value, _iso(now), JobStatus.RUNNING.value, _iso(now)),
            )
            return cursor.rowcount

    def save_provider_attempt(self, attempt: ProviderAttempt) -> None:
        with self._transaction(write=True) as connection:
            connection.execute(
                """
                INSERT INTO provider_attempts(
                    attempt_id, job_id, provider, model, started_at, finished_at,
                    outcome, retry_after_seconds, redacted_detail
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    attempt.attempt_id,
                    attempt.job_id,
                    attempt.provider,
                    attempt.model,
                    _iso(attempt.started_at),
                    _iso(attempt.finished_at),
                    attempt.outcome.value,
                    attempt.retry_after_seconds,
                    attempt.redacted_detail,
                ),
            )

    def list_provider_attempts(self, *, limit: int = 200) -> tuple[ProviderAttempt, ...]:
        if not 1 <= limit <= 1000:
            raise ValueError("provider attempt limit is out of bounds")
        with self._transaction() as connection:
            rows = connection.execute(
                """
                SELECT * FROM provider_attempts
                ORDER BY finished_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return tuple(
            ProviderAttempt(
                attempt_id=row["attempt_id"],
                job_id=row["job_id"],
                provider=row["provider"],
                model=row["model"],
                started_at=_parse_time(row["started_at"]),
                finished_at=_parse_time(row["finished_at"]),
                outcome=row["outcome"],
                retry_after_seconds=row["retry_after_seconds"],
                redacted_detail=row["redacted_detail"],
            )
            for row in rows
        )

    def record_collection_result(
        self,
        *,
        exchange: ExchangeId,
        market: str,
        succeeded: bool,
        error_category: str | None,
        attempted_at: datetime,
        next_run_at: datetime,
    ) -> CollectionStatus:
        if next_run_at <= attempted_at:
            raise ValueError("next collection run must follow the attempt")
        bounded_error = error_category[:200] if error_category else None
        with self._transaction(write=True) as connection:
            previous = connection.execute(
                """
                SELECT last_success_at, consecutive_failures
                FROM collection_status WHERE exchange = ? AND market = ?
                """,
                (exchange.value, market),
            ).fetchone()
            failures = (
                0 if succeeded else int(previous["consecutive_failures"] if previous else 0) + 1
            )
            last_success = (
                attempted_at
                if succeeded
                else (
                    _parse_time(previous["last_success_at"])
                    if previous and previous["last_success_at"]
                    else None
                )
            )
            state = "healthy" if succeeded else "degraded"
            connection.execute(
                """
                INSERT INTO collection_status(
                    exchange, market, state, last_attempt_at, last_success_at,
                    consecutive_failures, last_error_category, next_run_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(exchange, market) DO UPDATE SET
                    state = excluded.state,
                    last_attempt_at = excluded.last_attempt_at,
                    last_success_at = excluded.last_success_at,
                    consecutive_failures = excluded.consecutive_failures,
                    last_error_category = excluded.last_error_category,
                    next_run_at = excluded.next_run_at
                """,
                (
                    exchange.value,
                    market,
                    state,
                    _iso(attempted_at),
                    _iso(last_success) if last_success else None,
                    failures,
                    bounded_error,
                    _iso(next_run_at),
                ),
            )
        return CollectionStatus(
            exchange=exchange,
            market=market,
            state=state,
            last_attempt_at=attempted_at,
            last_success_at=last_success,
            consecutive_failures=failures,
            last_error_category=bounded_error,
            next_run_at=next_run_at,
        )

    def list_collection_statuses(self, *, limit: int = 100) -> tuple[CollectionStatus, ...]:
        if not 1 <= limit <= 1000:
            raise ValueError("collection status limit is out of bounds")
        with self._transaction() as connection:
            rows = connection.execute(
                """
                SELECT * FROM collection_status
                ORDER BY state DESC, last_attempt_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return tuple(
            CollectionStatus(
                exchange=row["exchange"],
                market=row["market"],
                state=row["state"],
                last_attempt_at=_parse_time(row["last_attempt_at"]),
                last_success_at=(
                    _parse_time(row["last_success_at"]) if row["last_success_at"] else None
                ),
                consecutive_failures=row["consecutive_failures"],
                last_error_category=row["last_error_category"],
                next_run_at=_parse_time(row["next_run_at"]),
            )
            for row in rows
        )

    def set_worker_heartbeat(self, worker_id: str, now: datetime) -> None:
        with self._transaction(write=True) as connection:
            connection.execute(
                """
                INSERT INTO worker_heartbeat(singleton, worker_id, heartbeat_at) VALUES (1, ?, ?)
                ON CONFLICT(singleton) DO UPDATE SET
                    worker_id = excluded.worker_id, heartbeat_at = excluded.heartbeat_at
                """,
                (worker_id, _iso(now)),
            )

    def get_worker_heartbeat(self) -> tuple[str, datetime] | None:
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT worker_id, heartbeat_at FROM worker_heartbeat WHERE singleton = 1"
            ).fetchone()
        return (row["worker_id"], _parse_time(row["heartbeat_at"])) if row else None

    def append_audit(
        self,
        *,
        actor: str,
        action: str,
        resource: str,
        result: str,
        correlation_id: str,
        occurred_at: datetime,
        before_hash: str | None = None,
        after_hash: str | None = None,
        detail: dict[str, Any] | None = None,
    ) -> AuditEvent:
        safe_detail = redact(detail or {})
        with self._transaction(write=True) as connection:
            return self._append_audit_tx(
                connection,
                actor=actor,
                action=action,
                resource=resource,
                result=result,
                correlation_id=correlation_id,
                occurred_at=occurred_at,
                before_hash=before_hash,
                after_hash=after_hash,
                detail=safe_detail,
            )

    def _append_audit_tx(
        self,
        connection: sqlite3.Connection,
        *,
        actor: str,
        action: str,
        resource: str,
        result: str,
        correlation_id: str,
        occurred_at: datetime,
        before_hash: str | None = None,
        after_hash: str | None = None,
        detail: dict[str, Any] | None = None,
    ) -> AuditEvent:
        safe_detail = redact(detail or {})
        previous = connection.execute(
            "SELECT event_hash FROM audit_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        previous_hash = previous["event_hash"] if previous else GENESIS_HASH
        audit_id = f"audit:{uuid.uuid4().hex}"
        base = {
            "audit_id": audit_id,
            "actor": actor,
            "action": action,
            "resource": resource,
            "before_hash": before_hash,
            "after_hash": after_hash,
            "result": AuditResult(result).value,
            "occurred_at": _iso(occurred_at),
            "correlation_id": correlation_id,
            "previous_hash": previous_hash,
            "detail": safe_detail,
        }
        event_hash = hashlib.sha256((previous_hash + _canonical_json(base)).encode()).hexdigest()
        event = AuditEvent(**base, event_hash=event_hash)
        detail_payload = self._encrypt(
            safe_detail, record_type="audit", record_id=audit_id, field="detail"
        )
        connection.execute(
            """
            INSERT INTO audit_events(
                audit_id, actor, action, resource, before_hash, after_hash, result,
                occurred_at, correlation_id, previous_hash, event_hash, detail_payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                audit_id,
                actor,
                action,
                resource,
                before_hash,
                after_hash,
                result,
                _iso(occurred_at),
                correlation_id,
                previous_hash,
                event_hash,
                detail_payload,
            ),
        )
        return event

    def verify_audit(self) -> tuple[bool, str | None]:
        with self._transaction() as connection:
            rows = connection.execute("SELECT * FROM audit_events ORDER BY sequence").fetchall()
        previous_hash = GENESIS_HASH
        for row in rows:
            detail = self._decrypt_json(
                row["detail_payload"],
                record_type="audit",
                record_id=row["audit_id"],
                field="detail",
            )
            base = {
                "audit_id": row["audit_id"],
                "actor": row["actor"],
                "action": row["action"],
                "resource": row["resource"],
                "before_hash": row["before_hash"],
                "after_hash": row["after_hash"],
                "result": row["result"],
                "occurred_at": row["occurred_at"],
                "correlation_id": row["correlation_id"],
                "previous_hash": row["previous_hash"],
                "detail": detail,
            }
            expected = hashlib.sha256((previous_hash + _canonical_json(base)).encode()).hexdigest()
            if row["previous_hash"] != previous_hash or row["event_hash"] != expected:
                return False, row["audit_id"]
            previous_hash = row["event_hash"]
        return True, None

    def get_configuration(self) -> ConfigurationSnapshot | None:
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT * FROM configuration_snapshots ORDER BY version DESC LIMIT 1"
            ).fetchone()
        if row is None:
            return None
        return ConfigurationSnapshot(
            version=row["version"],
            effective_at=_parse_time(row["effective_at"]),
            changed_by=row["changed_by"],
            public_values=json.loads(row["public_values_json"]),
            content_hash=row["content_hash"],
        )

    def save_configuration(
        self,
        *,
        expected_version: int,
        values: dict[str, Any],
        actor: str,
        correlation_id: str,
        now: datetime,
    ) -> ConfigurationSnapshot:
        safe_values = redact(values)
        encoded = _canonical_json(safe_values)
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        with self._transaction(write=True) as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM configuration_snapshots"
            ).fetchone()
            current = int(row["version"])
            if current != expected_version:
                raise DataIntegrityError("configuration version conflict")
            snapshot = ConfigurationSnapshot(
                version=current + 1,
                effective_at=now,
                changed_by=actor,
                public_values=safe_values,
                content_hash=digest,
            )
            connection.execute(
                """
                INSERT INTO configuration_snapshots(
                    version, effective_at, changed_by, content_hash, public_values_json
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (snapshot.version, _iso(now), actor, digest, encoded),
            )
            self._append_audit_tx(
                connection,
                actor=actor,
                action="configuration.update",
                resource=f"configuration:{snapshot.version}",
                result=AuditResult.SUCCEEDED.value,
                correlation_id=correlation_id,
                occurred_at=now,
                before_hash=None,
                after_hash=digest,
                detail={"version": snapshot.version},
            )
            return snapshot

    def prune_raw(self, *, cutoff: datetime) -> dict[str, int]:
        counts: dict[str, int] = {}
        with self._transaction(write=True) as connection:
            for table, column in (
                ("trades", "occurred_at"),
                ("orderbooks", "captured_at"),
                ("tickers", "captured_at"),
                ("candles", "opened_at"),
                ("data_quality_events", "occurred_at"),
            ):
                cursor = connection.execute(
                    f"DELETE FROM {table} WHERE {column} < ?", (_iso(cutoff),)
                )
                counts[table] = cursor.rowcount
        return counts

    def backup(self, target: Path) -> Path:
        resolved = target.resolve()
        if resolved == self.path or resolved.exists():
            raise ValueError("backup target must be a new file outside the live database")
        resolved.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        source = self._connect()
        destination = sqlite3.connect(resolved)
        try:
            source.backup(destination)
            row = destination.execute("PRAGMA integrity_check").fetchone()
            if row is None or row[0] != "ok":
                raise StorageError("backup integrity check failed")
        except sqlite3.Error as error:
            raise StorageError("database backup failed") from error
        finally:
            destination.close()
            source.close()
        return resolved

    def health_probe(self) -> dict[str, Any]:
        with self._transaction() as connection:
            integrity = connection.execute("PRAGMA quick_check").fetchone()
            version = connection.execute(
                "SELECT COALESCE(MAX(version), 0) FROM schema_migrations"
            ).fetchone()
        actual = int(version[0]) if version else 0
        return {
            "ready": bool(integrity and integrity[0] == "ok" and actual == LATEST_SCHEMA_VERSION),
            "schema_version": actual,
            "integrity": "ok" if integrity and integrity[0] == "ok" else "failed",
        }

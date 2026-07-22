"""Citation-safe final decision and report rendering policies."""

from __future__ import annotations

import hashlib
import html
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from argos_dcg.domain.errors import DomainValidationError
from argos_dcg.domain.models import (
    AnalysisReport,
    AnalysisStatus,
    AnomalyEvent,
    Evidence,
    FactStatement,
    FeatureVector,
    Judgement,
    ReportAttribution,
    ReportDraft,
)

DISCLAIMER_KO = (
    "이 보고서는 공개 시장 데이터에 대한 자동 분석이며 투자 자문, 법률 판단 또는 "
    "위법 행위의 확정적 결론이 아닙니다."
)


def canonicalize_url(value: str) -> str:
    """Canonicalize an HTTPS URL without making a network request."""
    parts = urlsplit(value.strip())
    if parts.scheme.lower() != "https" or not parts.hostname:
        raise DomainValidationError("evidence URL must be absolute HTTPS")
    host = parts.hostname.lower()
    port = parts.port
    netloc = host if port in (None, 443) else f"{host}:{port}"
    path = parts.path or "/"
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    return urlunsplit(("https", netloc, path, query, ""))


def normalized_content_hash(value: str) -> str:
    normalized = " ".join(value.split())
    return hashlib.sha256(normalized.encode()).hexdigest()


def validate_citations(facts: Iterable[FactStatement], evidence: Iterable[Evidence]) -> None:
    known = {item.evidence_id for item in evidence}
    for fact in facts:
        missing = fact.evidence_ids - known
        if missing:
            raise DomainValidationError(
                f"fact contains missing evidence identifiers: {', '.join(sorted(missing))}"
            )


def decide_final_status(
    event: AnomalyEvent,
    judgement: Judgement | None,
    *,
    required_input_quality_available: bool = True,
) -> AnalysisStatus:
    """Apply the deterministic decision table without changing the anomaly score."""
    if judgement is None:
        return AnalysisStatus.ANALYSIS_FAILED
    if judgement.event_id != event.event_id or not required_input_quality_available:
        return AnalysisStatus.INCONCLUSIVE
    if judgement.proposed_status is AnalysisStatus.SUSPICIOUS and judgement.confidence >= Decimal(
        "0.60"
    ):
        return AnalysisStatus.SUSPICIOUS
    if (
        judgement.proposed_status is AnalysisStatus.NORMAL
        and judgement.confidence >= Decimal("0.70")
        and judgement.counter_signals
    ):
        return AnalysisStatus.NORMAL
    return AnalysisStatus.INCONCLUSIVE


@dataclass(frozen=True, slots=True)
class AnalysisBundle:
    event: AnomalyEvent
    features: FeatureVector
    judgement: Judgement | None
    evidence: tuple[Evidence, ...]
    facts: tuple[FactStatement, ...] = ()
    limitations: tuple[str, ...] = ()
    required_input_quality_available: bool = True


class ReportPolicy:
    def compose(self, bundle: AnalysisBundle) -> ReportDraft:
        if bundle.event.feature_vector_id != bundle.features.feature_vector_id:
            raise DomainValidationError("event and feature vector lineage does not match")
        validate_citations(bundle.facts, bundle.evidence)
        status = decide_final_status(
            bundle.event,
            bundle.judgement,
            required_input_quality_available=bundle.required_input_quality_available,
        )
        judgement = bundle.judgement
        limitations = list(bundle.limitations)
        if not bundle.evidence:
            limitations.append("확인 가능한 외부 근거가 없어 원인 설명은 가설로 제한됩니다.")
        if judgement is None:
            limitations.append(
                "구성된 LLM 공급자가 모두 실패했거나 유효한 응답을 반환하지 않았습니다."
            )
        limitations = list(dict.fromkeys(item.strip() for item in limitations if item.strip()))
        if not limitations:
            limitations.append("공개 시장 데이터만 사용하여 계정 단위 의도는 확인할 수 없습니다.")
        quality_flags = frozenset(
            flag for feature in bundle.features.features for flag in feature.quality_flags
        )
        hypotheses = judgement.hypotheses if judgement is not None else ()
        counter_ids = tuple(
            item.evidence_id for item in bundle.evidence if item.supports.value == "counter"
        )
        rationale = (
            judgement.rationale
            if judgement is not None
            else "결정적 이상 점수는 보존되었으나 AI 판정은 완료되지 않았습니다."
        )
        return ReportDraft(
            event_id=bundle.event.event_id,
            exchange=bundle.event.exchange,
            market=bundle.event.market,
            evaluation_at=bundle.event.evaluation_at,
            current=bundle.features.current,
            baseline=bundle.features.baseline,
            status=status,
            score=bundle.event.score,
            confidence=judgement.confidence if judgement is not None else None,
            quality_flags=quality_flags,
            contributions=tuple(
                item for item in bundle.features.features if item.contribution is not None
            ),
            facts=bundle.facts,
            hypotheses=hypotheses,
            counter_evidence_ids=counter_ids,
            evidence=bundle.evidence,
            limitations=tuple(limitations),
            rationale=rationale,
            attribution=ReportAttribution(
                algorithm_version=bundle.features.algorithm_version,
                policy_hash=bundle.features.policy_hash,
                llm_provider=judgement.provider if judgement is not None else None,
                llm_model=judgement.model if judgement is not None else None,
                attempt_count=judgement.attempt_index if judgement is not None else 0,
            ),
            disclaimer=DISCLAIMER_KO,
        )


def _safe_markdown(value: str) -> str:
    escaped = html.escape(value, quote=False)
    for marker in ("\\", "`", "*", "_", "{", "}", "[", "]", "(", ")", "#", "+", "-", "!"):
        escaped = escaped.replace(marker, f"\\{marker}")
    return escaped


class ReportRenderer:
    def render_markdown(self, draft: ReportDraft) -> str:
        lines = [
            f"# Argos DCG 분석 보고서: {_safe_markdown(draft.market)}",
            "",
            f"- 상태: `{draft.status.value}`",
            f"- 거래소: `{draft.exchange.value}`",
            f"- 평가 시각 (UTC): `{draft.evaluation_at.isoformat()}`",
            f"- 결정적 점수: `{draft.score}`",
            f"- AI 신뢰도: `{draft.confidence if draft.confidence is not None else 'N/A'}`",
            "",
            "## 결정적 분석",
            "",
        ]
        for feature in draft.contributions:
            lines.append(
                f"- `{feature.name.value}`: 값 `{feature.raw_value}`, "
                f"심각도 `{feature.severity}`, 기여도 `{feature.contribution}`"
            )
        if not draft.contributions:
            lines.append("- 계산 가능한 기여도가 충분하지 않습니다.")
        lines.extend(("", "## 판정 근거", "", _safe_markdown(draft.rationale)))
        lines.extend(("", "## 확인된 사실", ""))
        if draft.facts:
            for fact in draft.facts:
                citations = ", ".join(f"[{item}]" for item in sorted(fact.evidence_ids))
                lines.append(f"- {_safe_markdown(fact.text)} {citations}")
        else:
            lines.append("- 외부 근거로 확인된 사실이 없습니다.")
        lines.extend(("", "## 미확인 가설", ""))
        if draft.hypotheses:
            lines.extend(f"- [미확인] {_safe_markdown(item)}" for item in draft.hypotheses)
        else:
            lines.append("- 제시된 가설이 없습니다.")
        lines.extend(("", "## 근거 자료", ""))
        if draft.evidence:
            for item in draft.evidence:
                lines.append(
                    f"- [{item.evidence_id}] {_safe_markdown(item.title)} "
                    f"(<{item.canonical_url}>) - `{item.source_class.value}`, "
                    f"`{item.supports.value}`"
                )
                lines.append(f"  - 인용문: {_safe_markdown(item.excerpt)}")
        else:
            lines.append("- 수집된 근거가 없습니다.")
        lines.extend(("", "## 반대 근거", ""))
        if draft.counter_evidence_ids:
            lines.extend(f"- [{item}]" for item in draft.counter_evidence_ids)
        else:
            lines.append("- 명시적으로 분류된 반대 근거가 없습니다.")
        lines.extend(("", "## 한계", ""))
        lines.extend(f"- {_safe_markdown(item)}" for item in draft.limitations)
        lines.extend(("", "## 고지", "", _safe_markdown(draft.disclaimer), ""))
        return "\n".join(lines)

    def render_json(self, draft: ReportDraft) -> str:
        return json.dumps(
            draft.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

    def make_report(
        self,
        draft: ReportDraft,
        *,
        report_id: str,
        version_id: str,
        version: int,
        created_at: datetime,
        actor: str,
    ) -> AnalysisReport:
        return AnalysisReport(
            report_id=report_id,
            version_id=version_id,
            version=version,
            draft=draft,
            markdown=self.render_markdown(draft),
            canonical_json=self.render_json(draft),
            created_at=created_at,
            actor=actor,
        )


def unique_evidence(items: Sequence[Evidence]) -> tuple[Evidence, ...]:
    seen: set[tuple[str, str]] = set()
    result: list[Evidence] = []
    for item in items:
        key = (canonicalize_url(str(item.canonical_url)), item.content_hash)
        if key not in seen:
            seen.add(key)
            result.append(item)
    return tuple(result)

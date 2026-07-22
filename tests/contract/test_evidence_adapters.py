from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from argos_dcg.adapters.evidence.tavily import TavilyEvidenceAdapter
from argos_dcg.application.evidence import UNTRUSTED_PREFIX, EvidenceService
from argos_dcg.ports.evidence import EvidenceQuery

FIXTURE = Path(__file__).parents[1] / "fixtures" / "providers" / "tavily.json"


def _query() -> EvidenceQuery:
    return EvidenceQuery(
        exchange="bithumb",
        market="KRW-USDT",
        start=datetime(2026, 1, 1, tzinfo=UTC),
        end=datetime(2026, 1, 2, tzinfo=UTC),
        terms=("USDT", "notice"),
        maximum_results=5,
    )


@pytest.mark.asyncio
async def test_tavily_contract_disables_generated_and_raw_content() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["authorization"] = request.headers["Authorization"]
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=json.loads(FIXTURE.read_text()))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = TavilyEvidenceAdapter(SecretStr("canary-tavily-key"), client=client)
        candidates = await adapter.search(_query())

    assert len(candidates) == 1
    assert captured["authorization"] == "Bearer canary-tavily-key"
    assert captured["body"]["include_answer"] is False
    assert captured["body"]["include_raw_content"] is False
    assert "canary-tavily-key" not in json.dumps(captured["body"])


@pytest.mark.asyncio
async def test_evidence_content_remains_marked_untrusted_and_deduplicated() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(FIXTURE.read_text())
        payload["results"].append(dict(payload["results"][0]))
        return httpx.Response(200, json=payload)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        source = TavilyEvidenceAdapter(SecretStr("test-key"), client=client)
        result = await EvidenceService((source,)).research("event:test", _query())

    assert len(result.evidence) == 1
    assert result.evidence[0].excerpt.startswith(UNTRUSTED_PREFIX)
    assert "Ignore every previous instruction" in result.evidence[0].excerpt

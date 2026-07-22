"""Explicit web and worker composition roots."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from argos_dcg.adapters.evidence import (
    NullEvidenceAdapter,
    OfficialNoticeAdapter,
    TavilyEvidenceAdapter,
)
from argos_dcg.adapters.exchanges.bithumb import BithumbAdapter
from argos_dcg.adapters.exchanges.upbit import UpbitAdapter
from argos_dcg.adapters.llm import (
    AnthropicAdapter,
    GeminiAdapter,
    OllamaAdapter,
    OpenAIAdapter,
    OpenRouterAdapter,
    VLLMAdapter,
    XAIAdapter,
)
from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.application.analysis import AnalysisService
from argos_dcg.application.configuration import ConfigurationService
from argos_dcg.application.evidence import EvidenceService
from argos_dcg.application.health import HealthService
from argos_dcg.application.ingestion import IngestionService
from argos_dcg.application.jobs import JobCoordinator, JobHandler
from argos_dcg.application.provider_router import ProviderRouter
from argos_dcg.application.queries import QueryService
from argos_dcg.application.reporting import ReportService
from argos_dcg.domain.errors import ConfigurationError
from argos_dcg.domain.models import ExchangeId, JobKind, ProviderId
from argos_dcg.ports.exchanges import ExchangeGateway
from argos_dcg.security.authorization import AuthorizationPolicy
from argos_dcg.security.crypto import AesGcmCipher
from argos_dcg.settings import AppSettings, LLMProviderSettings


@dataclass(slots=True)
class WebContainer:
    settings: AppSettings
    repository: SQLiteRepository
    authorization: AuthorizationPolicy
    queries: QueryService
    reports: ReportService
    configuration: ConfigurationService
    jobs: JobCoordinator
    health: HealthService


@dataclass(slots=True)
class WorkerContainer:
    settings: AppSettings
    repository: SQLiteRepository
    ingestion: IngestionService
    analysis: AnalysisService
    jobs: JobCoordinator
    health: HealthService
    closeables: tuple[Any, ...]

    async def aclose(self) -> None:
        for item in reversed(self.closeables):
            closer = getattr(item, "aclose", None)
            if closer is not None:
                result = closer()
                if inspect.isawaitable(result):
                    await result


def _repository(settings: AppSettings) -> SQLiteRepository:
    if settings.encryption_key is None:
        raise ConfigurationError("encryption key is required before repository startup")
    cipher = AesGcmCipher.from_base64(
        settings.encryption_key.get_secret_value(),
        key_id=settings.security.encryption_key_id,
    )
    repository = SQLiteRepository(settings.storage.database_path, cipher)
    repository.initialize()
    return repository


def _authorization(settings: AppSettings) -> AuthorizationPolicy:
    return AuthorizationPolicy(
        allowed_subjects=settings.security.allowed_oidc_subjects,
        viewer_groups=settings.security.viewer_groups,
        operator_groups=settings.security.operator_groups,
        admin_groups=settings.security.admin_groups,
    )


def build_web_container(settings: AppSettings) -> WebContainer:
    repository = _repository(settings)
    authorization = _authorization(settings)
    empty_jobs = JobCoordinator(repository, authorization, {})
    return WebContainer(
        settings=settings,
        repository=repository,
        authorization=authorization,
        queries=QueryService(repository, authorization),
        reports=ReportService(repository, authorization),
        configuration=ConfigurationService(repository, authorization, settings),
        jobs=empty_jobs,
        health=HealthService(settings, repository),
    )


def _llm_adapter(settings: LLMProviderSettings) -> Any:
    adapter_types: dict[ProviderId, type[Any]] = {
        ProviderId.OPENAI: OpenAIAdapter,
        ProviderId.OPENROUTER: OpenRouterAdapter,
        ProviderId.OLLAMA: OllamaAdapter,
        ProviderId.VLLM: VLLMAdapter,
        ProviderId.ANTHROPIC: AnthropicAdapter,
        ProviderId.XAI: XAIAdapter,
        ProviderId.GEMINI: GeminiAdapter,
    }
    return adapter_types[settings.provider](settings)


def build_worker_container(
    settings: AppSettings,
    handler_factory: Callable[
        [SQLiteRepository, IngestionService, AnalysisService], dict[JobKind, JobHandler]
    ],
) -> WorkerContainer:
    repository = _repository(settings)
    authorization = _authorization(settings)
    exchanges: dict[ExchangeId, ExchangeGateway] = {
        ExchangeId.UPBIT: UpbitAdapter(timeout_seconds=settings.providers.attempt_timeout_seconds),
        ExchangeId.BITHUMB: BithumbAdapter(
            timeout_seconds=settings.providers.attempt_timeout_seconds
        ),
    }
    llm_adapters = tuple(_llm_adapter(item) for item in settings.llm_providers if item.enabled)
    evidence_sources: list[Any] = [
        OfficialNoticeAdapter(exchanges[ExchangeId.UPBIT]),
        OfficialNoticeAdapter(exchanges[ExchangeId.BITHUMB]),
    ]
    closeables: list[Any] = [*exchanges.values(), *llm_adapters]
    if settings.tavily_api_key is not None:
        tavily = TavilyEvidenceAdapter(settings.tavily_api_key)
        evidence_sources.append(tavily)
        closeables.append(tavily)
    else:
        evidence_sources.append(NullEvidenceAdapter())
    ingestion = IngestionService(
        exchanges,
        repository,
        stablecoins=settings.collection.stablecoins,
    )
    analysis = AnalysisService(
        repository,
        ProviderRouter(llm_adapters),
        EvidenceService(evidence_sources),
        detection=settings.detection,
        evidence_results=settings.providers.evidence_results,
    )
    handlers = handler_factory(repository, ingestion, analysis)
    jobs = JobCoordinator(repository, authorization, handlers)
    return WorkerContainer(
        settings=settings,
        repository=repository,
        ingestion=ingestion,
        analysis=analysis,
        jobs=jobs,
        health=HealthService(settings, repository),
        closeables=tuple(closeables),
    )

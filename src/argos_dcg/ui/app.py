"""Fail-closed Streamlit application entry point."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

import streamlit as st
from pydantic import ValidationError

from argos_dcg.bootstrap.container import WebContainer, build_web_container
from argos_dcg.domain.errors import ArgosError, AuthorizationError
from argos_dcg.domain.models import Action, UserIdentity
from argos_dcg.observability.correlation import new_correlation_id
from argos_dcg.observability.logging import configure_logging
from argos_dcg.security.startup import StartupValidator
from argos_dcg.settings import AppSettings, load_settings
from argos_dcg.ui.views import (
    render_dashboard,
    render_events,
    render_operations,
    render_reports,
    render_settings,
)

logger = logging.getLogger(__name__)


def _claim_groups(value: Any) -> frozenset[str]:
    if isinstance(value, str):
        return frozenset(item for item in value.replace(",", " ").split() if item)
    if isinstance(value, (list, tuple)):
        return frozenset(str(item) for item in value if isinstance(item, str) and item)
    return frozenset()


def _oidc_identity() -> UserIdentity:
    claims = st.user.to_dict()
    expires = claims.get("exp")
    if isinstance(expires, (int, float)) and expires <= datetime.now(UTC).timestamp():
        st.logout()
        st.stop()
    subject = claims.get("sub") or claims.get("oid")
    if not isinstance(subject, str) or not subject:
        raise AuthorizationError("OIDC 사용자 식별자가 없습니다.")
    email = claims.get("email") or claims.get("preferred_username")
    issuer = claims.get("iss")
    return UserIdentity(
        subject=subject,
        email=email if isinstance(email, str) else None,
        groups=_claim_groups(claims.get("groups") or claims.get("roles")),
        authenticated_at=datetime.now(UTC),
        provider=issuer[:100] if isinstance(issuer, str) and issuer else "oidc",
    )


def resolve_identity(settings: AppSettings) -> UserIdentity:
    if settings.runtime.environment == "development":
        if not settings.security.allow_development_auth:
            raise AuthorizationError("개발 인증이 비활성화되었습니다.")
        return UserIdentity(
            subject="development-user",
            email=None,
            groups=frozenset(settings.security.admin_groups),
            authenticated_at=datetime.now(UTC),
            provider="development",
        )
    if not getattr(st.user, "is_logged_in", False):
        st.title("Argos DCG")
        st.info("서비스를 이용하려면 조직 계정으로 로그인하세요.")
        st.button("OIDC 로그인", on_click=st.login, key="auth-login")
        st.stop()
    return _oidc_identity()


def _navigation(container: WebContainer, actor: UserIdentity) -> str:
    actions = container.authorization.actions_for(actor)
    options: list[str] = []
    if Action.VIEW_DASHBOARD in actions:
        options.append("대시보드")
    if Action.VIEW_EVENTS in actions:
        options.append("이벤트")
    if Action.VIEW_REPORTS in actions:
        options.append("보고서")
    if Action.VIEW_OPERATIONS in actions:
        options.append("운영")
    if Action.MANAGE_SETTINGS in actions:
        options.append("설정")
    if not options:
        raise AuthorizationError("할당된 Argos DCG 역할이 없습니다.")
    return st.sidebar.radio("메뉴", options, key="main-navigation")


def render_application(container: WebContainer, actor: UserIdentity) -> None:
    st.sidebar.title("Argos DCG")
    st.sidebar.caption(actor.email or actor.subject)
    if actor.provider != "development":
        st.sidebar.button("로그아웃", on_click=st.logout, key="auth-logout")
    page = _navigation(container, actor)
    views = {
        "대시보드": render_dashboard,
        "이벤트": render_events,
        "보고서": render_reports,
        "운영": render_operations,
        "설정": render_settings,
    }
    views[page](container, actor)


def _render_startup_failure(reasons: tuple[str, ...]) -> None:
    st.title("Argos DCG")
    st.error("안전한 시작 조건을 충족하지 못해 서비스가 준비되지 않았습니다.")
    st.code("argos generate-key", language="text")
    st.caption("환경 변수와 OIDC 설정을 확인한 뒤 다시 시작하세요.")
    if reasons:
        st.caption("상태 코드: " + ", ".join(reasons))


def run_app() -> None:
    st.set_page_config(page_title="Argos DCG", page_icon="🔎", layout="wide")
    configure_logging(service="web")
    correlation_id = new_correlation_id()
    try:
        settings = load_settings()
        startup = StartupValidator().validate(settings)
        if not startup.ready:
            _render_startup_failure(startup.reasons)
            return
        actor = resolve_identity(settings)
        container = build_web_container(settings)
        render_application(container, actor)
    except ArgosError as error:
        logger.warning(
            error.safe_message,
            extra={
                "safe_context": {
                    "correlation_id": correlation_id,
                    "error_category": error.category.value,
                }
            },
        )
        st.error(f"요청을 처리하지 못했습니다. 참조 ID: {correlation_id}")
    except (OSError, ValueError, ValidationError) as error:
        logger.warning(
            "web request validation failed",
            extra={
                "safe_context": {
                    "correlation_id": correlation_id,
                    "error_type": type(error).__name__,
                }
            },
        )
        st.error(f"설정 또는 입력을 확인하세요. 참조 ID: {correlation_id}")
    except Exception:
        logger.exception(
            "web request failed",
            extra={"safe_context": {"correlation_id": correlation_id}},
        )
        st.error(f"안전하게 처리되지 않은 오류가 발생했습니다. 참조 ID: {correlation_id}")

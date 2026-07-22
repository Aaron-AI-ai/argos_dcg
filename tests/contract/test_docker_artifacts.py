from pathlib import Path

ROOT = Path(__file__).parents[2]


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_application_image_is_pinned_frozen_and_non_root() -> None:
    dockerfile = _read("Dockerfile")

    assert "FROM python:3.13.14-slim-bookworm@sha256:" in dockerfile
    assert "uv==0.9.5" in dockerfile
    assert dockerfile.count("uv sync --frozen --no-dev") == 2
    assert "USER 10001:10001" in dockerfile
    assert ":latest" not in dockerfile
    assert "COPY .env" not in dockerfile


def test_build_context_excludes_secrets_state_and_internal_docs() -> None:
    excluded = set(_read(".dockerignore").splitlines())

    assert {".env", ".env.*", ".data", ".git", "aidlc-docs", "tests"} <= excluded


def test_compose_preserves_process_and_storage_boundaries() -> None:
    compose = _read("compose.yaml")

    assert "127.0.0.1:${ARGOS_WEB_PORT:-8501}:8080" in compose
    assert "ARGOS_ENCRYPTION_KEY: ${ARGOS_ENCRYPTION_KEY:?" in compose
    assert compose.count("dockerfile: Dockerfile") == 1
    assert "condition: service_completed_successfully" in compose
    assert compose.count("argos_data:/var/lib/argos") >= 1
    assert "network_mode: none" in compose
    assert "internal: true" in compose
    assert "- ingress" in compose
    assert "cap_drop:" in compose
    assert "no-new-privileges:true" in compose
    assert compose.count("read_only: true") >= 2
    assert ":latest" not in compose


def test_proxy_is_digest_pinned_and_sets_required_headers() -> None:
    compose = _read("compose.yaml")
    proxy_dockerfile = _read("deploy/docker/Nginx.Dockerfile")
    proxy_config = _read("deploy/docker/nginx.conf")

    assert "argos-dcg-proxy:1.31.3-poc" in compose
    assert "FROM nginx:1.31.3-alpine3.24@sha256:" in proxy_dockerfile
    assert "USER 101:101" in proxy_dockerfile
    assert ":latest" not in proxy_dockerfile
    for header in (
        "Content-Security-Policy",
        "Strict-Transport-Security",
        "X-Content-Type-Options",
        "X-Frame-Options",
        "Referrer-Policy",
    ):
        assert header in proxy_config
    assert "access_log /dev/stdout safe_json" in proxy_config
    assert "proxy_pass http://web:8501" in proxy_config
    assert "limit_req zone=local_poc" in proxy_config

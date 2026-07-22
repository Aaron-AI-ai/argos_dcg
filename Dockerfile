# syntax=docker/dockerfile:1.7
FROM python:3.13.14-slim-bookworm@sha256:fcbd8dfc2605ba7c2eca646846c5e892b2931e41f6227985154a596f26ab8ed7

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_CACHE_DIR=/tmp/uv-cache \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    HOME=/tmp/argos-home \
    PATH=/app/.venv/bin:$PATH

RUN groupadd --gid 10001 argos \
    && useradd --uid 10001 --gid 10001 --no-log-init --shell /usr/sbin/nologin argos \
    && python -m pip install --no-cache-dir --disable-pip-version-check uv==0.9.5 \
    && install -d -m 0750 -o argos -g argos /var/lib/argos

WORKDIR /app

COPY pyproject.toml uv.lock README.md .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY config ./config
COPY .streamlit ./.streamlit
COPY streamlit_app.py ./streamlit_app.py

RUN uv sync --frozen --no-dev \
    && rm -rf /root/.cache /tmp/uv-cache \
    && chown -R root:root /app \
    && chmod -R a-w /app \
    && chmod -R a+rX /app

USER 10001:10001

EXPOSE 8501

CMD ["/app/.venv/bin/streamlit", "run", "streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501"]

# Tag must match the playwright version pinned in pyproject.toml.
FROM mcr.microsoft.com/playwright/python:v1.65.3-noble

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    KD_ASSETS_DIR=/app/assets \
    PATH=/app/.venv/bin:$PATH

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY kitchen_display ./kitchen_display
RUN uv sync --frozen --no-dev && kd-fetch-assets

USER pwuser
EXPOSE 8000
CMD ["uvicorn", "kitchen_display.app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]

FROM ghcr.io/astral-sh/uv:python3.13-trixie@sha256:9c7b4de164e050fb3a4c49f2984123f68ef20b0c87dcffb30b53221466f0e885 AS builder

RUN --mount=type=cache,target=/var/cache/apt --mount=type=cache,target=/var/lib/apt/lists apt-get update && apt-get install -y --no-install-recommends libpq-dev gcc

ENV UV_NO_DEV=1
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy

WORKDIR /app

COPY pyproject.toml uv.lock ./

RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-install-project

COPY . .

RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked

FROM python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS runtime

RUN --mount=type=cache,target=/var/cache/apt --mount=type=cache,target=/var/lib/apt/lists apt-get update && apt-get install -y --no-install-recommends libpq5

RUN groupadd --gid 1000 appuser && useradd --uid 1000 --gid appuser --create-home appuser

WORKDIR /app

COPY --from=builder --chown=appuser:appuser /app/.venv /app/.venv
COPY --chown=appuser:appuser ./src ./src
COPY --chown=appuser:appuser ./scripts ./scripts

ENV FASTEMBED_CACHE_PATH=/app/.cache/fastembed
RUN mkdir -p /app/.cache/fastembed && chown -R appuser:appuser /app/.cache

USER appuser

ENV PATH="/app/.venv/bin:$PATH"

CMD ["python","-c","print('environment started')"]
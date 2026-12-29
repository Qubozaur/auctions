FROM ghcr.io/astral-sh/uv:0.9.18-python3.12-bookworm-slim AS build

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY . .
RUN DJANGO_PRODUCTION=1 \
    DJANGO_SECRET_KEY=tylko-do-collectstatic \
    REDIS_URL=redis://localhost \
    .venv/bin/python manage.py collectstatic --noinput


FROM python:3.12-slim-bookworm

RUN useradd --create-home --uid 10001 app

WORKDIR /app
COPY --from=build --chown=app:app /app /app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    DJANGO_PRODUCTION=1 \
    PORT=8080

USER app
EXPOSE 8080

CMD ["sh", "-c", "exec daphne --bind 0.0.0.0 --port \"$PORT\" --proxy-headers config.asgi:application"]

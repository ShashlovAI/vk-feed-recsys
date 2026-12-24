FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.11.24 /uv /usr/local/bin/uv

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PYTHON_DOWNLOADS=never

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache \
    && useradd --create-home --uid 10001 app

COPY alembic.ini ./
COPY alembic/ alembic/
COPY service/ service/
COPY src/ src/
COPY demo/ demo/

USER app
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python -m service.seed && exec uvicorn service.main:app --host 0.0.0.0 --port 8000"]

FROM python:3.12-slim

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock coach_guide.md ./
COPY fitness_coach ./fitness_coach

RUN uv sync --frozen --no-dev

ENV PORT=8080
EXPOSE 8080

CMD ["uv", "run", "--no-dev", "uvicorn", "fitness_coach.api:app", "--host", "0.0.0.0", "--port", "8080"]

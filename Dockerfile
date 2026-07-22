FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY . .
RUN uv sync --frozen

FROM base AS api
EXPOSE 8000
CMD ["uv", "run", "--package", "sentinel-web-api", "uvicorn", "sentinel_web_api.app:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS worker
CMD ["uv", "run", "--package", "sentinel-web-workers", "python", "-m", "sentinel_web_workers"]

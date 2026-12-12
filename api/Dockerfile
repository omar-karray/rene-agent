# syntax=docker/dockerfile:1
FROM python:3.12.16-slim

# uv from PyPI (pinned): no dependency on a second registry's credentials
RUN pip install --no-cache-dir uv==0.13.12

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Dependencies first (cached layer), then the code.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project
COPY app ./app

# mount points of the embedding-model and local-storage volumes, owned by the runtime user
RUN useradd --system --uid 10001 copilot \
 && mkdir -p /app/var/models /data/storage && chown -R copilot /app/var /data/storage
USER copilot
# Hugging Face hub state (locks, metadata) next to the model files, in the volume; no telemetry.
ENV HF_HOME=/app/var/models/huggingface \
    HF_HUB_DISABLE_TELEMETRY=1

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)"

# X-Forwarded-For (the client's address, the sign-in's throttle) is trusted from Traefik only: uvicorn reads the
# sources from FORWARDED_ALLOW_IPS (docker-compose.yml sets it; this default: Docker's default bridge pools).
ENV FORWARDED_ALLOW_IPS=172.16.0.0/12,192.168.0.0/16

# Traefik strips /api before forwarding; root-path keeps /api/docs and OpenAPI links correct.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--root-path", "/api", "--proxy-headers"]

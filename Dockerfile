# CPU image: CPU int8 transcription with the premium web UI.
# Override with `--entrypoint nexsub` to use the CLI.
FROM node:22-alpine AS frontend
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    NEXSUB_OUTPUT_DIR=/data \
    HF_HOME=/data/.cache/huggingface

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md LICENSE CHANGELOG.md ./
COPY src ./src
COPY --from=frontend /src/nexsub/web/static ./src/nexsub/web/static
RUN pip install ".[web]"

RUN useradd --create-home --uid 1000 nexsub \
    && mkdir -p /data \
    && chown -R nexsub:nexsub /data /app
USER nexsub

VOLUME ["/data"]
EXPOSE 8000

ENTRYPOINT ["nexsub-web", "--host", "0.0.0.0", "--port", "8000", "--no-browser"]
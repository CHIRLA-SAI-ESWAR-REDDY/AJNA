FROM node:22-bookworm-slim AS build
WORKDIR /src
ENV ELECTRON_SKIP_BINARY_DOWNLOAD=1
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
RUN npm run build

FROM caddy:2-alpine AS web
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /src/dist /srv

FROM python:3.11-slim AS api
WORKDIR /app
ENV HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 PYTHONDONTWRITEBYTECODE=1
COPY backend/pyproject.toml ./
COPY backend/src ./src
RUN pip install --no-cache-dir . && useradd -m ajna
USER ajna
CMD ["python","-m","uvicorn","eval_engine.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]

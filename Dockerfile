# --- Stage 1: Build 3D assets with Node.js ---
FROM node:20-slim AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY app/static/ app/static/
RUN npm run build:3d

# --- Stage 2: Python production image ---
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    build-essential \
    libgl1 \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy built 3D bundle from builder stage
COPY --from=builder /app/app/static/vendor/three/hero.bundle.min.js app/static/vendor/three/hero.bundle.min.js

COPY . .

RUN mkdir -p instance storage logs \
    && useradd -u 1000 appuser \
    && chown -R appuser:appuser /app

COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -f http://localhost:5000/healthz || exit 1

USER appuser

ENTRYPOINT ["/docker-entrypoint.sh"]

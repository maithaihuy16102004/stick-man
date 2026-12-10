# Multi-runtime production image for VEBAY Studio (FastAPI + React + Cesium/Chromium + FFmpeg)
FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/vebay \
    VEBAY_HOST=0.0.0.0 \
    VEBAY_PORT=8788 \
    VEBAY_CHROMIUM_NO_SANDBOX=0 \
    VEBAY_NO_BROWSER=1 \
    CHROME_EXECUTABLE=/usr/bin/chromium

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    ffmpeg \
    gnupg \
    chromium \
    fonts-noto-core \
    fonts-dejavu-core \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main" > /etc/apt/sources.list.d/nodesource.list \
    && apt-get update && apt-get install -y --no-install-recommends nodejs \
    && groupadd -r -g 10001 vebay \
    && useradd -r -u 10001 -g vebay -m -d /home/vebay vebay \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY package.json package-lock.json ./
RUN npm ci

COPY frontend/package.json frontend/package-lock.json ./frontend/
RUN cd frontend && npm ci
COPY frontend ./frontend
RUN cd frontend && npm run build && rm -rf node_modules

COPY . .
RUN mkdir -p /app/episodes /app/.vebay /app/cache /app/output \
    && chown -R vebay:vebay /app /home/vebay

USER vebay

EXPOSE 8788

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import os, sys, urllib.request\np = os.environ.get('VEBAY_PORT', '8788')\nwith urllib.request.urlopen(f'http://127.0.0.1:{p}/api/v1/system/health', timeout=3) as r:\n    sys.exit(0 if r.status == 200 else 1)\n"]

# Non-loopback host binding requires VEBAY_STUDIO_TOKEN (>= 16 chars) at container startup.
CMD ["python", "-u", "-m", "backend.local_studio_api"]

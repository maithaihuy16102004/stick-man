# VEBAY Studio — Deployment & Public Setup Guide

## 1. System Requirements
- **Python**: 3.12.x (`python3 --version`)
- **Node.js**: 20+ / 22+ LTS (`npm`)
- **Media tools**: `ffmpeg` and `ffprobe` on `PATH`
- **Browser engine** (for CesiumJS 3D Earth capture): Google Chrome, Chromium, or Microsoft Edge

## 2. Environment Configuration & Authentication
Copy `.env.example` to `.env` and adjust values before launch:
```bash
cp .env.example .env
```
Key security & runtime variables:
- `VEBAY_STUDIO_TOKEN`: **Mandatory (`>= 16` chars)** whenever `VEBAY_HOST` is bound beyond loopback (`127.0.0.1` / `localhost` / `::1`). Protects API, file uploads, WebSockets, and Studio UI via Bearer / HTTP Basic Auth (`HttpOnly` `SameSite=Lax` session cookie). Generate securely with `openssl rand -hex 32`.
- `VEBAY_HOST` / `VEBAY_PORT` (or cloud `HOST` / `PORT`, defaults `127.0.0.1:8788`)
- `OPENROUTER_API_KEY`: Optional OpenRouter free-tier API key (`openrouter/free`)
- `CHROME_EXECUTABLE`: Explicit browser binary path (auto-detected on `PATH` and standard Windows/Linux/macOS paths if unset)
- `VEBAY_CHROMIUM_NO_SANDBOX=0`: Keep `0` (sandbox ON) by default; prefer kernel user namespaces or a targeted Chromium seccomp profile over `--cap-add=SYS_ADMIN` or disabling sandbox.
- `VEBAY_EPISODES_DIR`, `VEBAY_STATE_DIR`, `VEBAY_STUDIO_DB_PATH`: Persistent storage paths (mount onto persistent storage in production).
- `VEBAY_CORS_ORIGINS`, `VEBAY_PUBLIC_URL`: Split-origin / public HTTPS origin settings.
- `VEBAY_TRUSTED_PROXIES=127.0.0.1,::1`: Comma-separated reverse proxy client IPs trusted to supply `X-Forwarded-Proto` / `X-Forwarded-For` headers (prevents untrusted cookie `Secure` flag spoofing; set empty string to disable).

## 3. Local Setup (Windows / macOS / Linux)
```bash
# 1. Python virtual environment
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS:       source .venv/bin/activate
pip install -r requirements.txt

# Optional (needed only for faster-whisper transcription/caption alignment tools):
# pip install faster-whisper

# 2. Root runtime + Frontend bundle
npm ci
cd frontend && npm ci && npm run build && cd ..

# 3. Launch backend + Studio UI (loopback only)
python -u -m backend.local_studio_api --host 127.0.0.1 --port 8788
# Or via launcher:
python -m backend.launch_studio
```
Verify readiness:
- Health endpoint (unauthenticated for healthprobes): `GET /api/v1/system/health` -> `{"ok": true, ...}`
- Dependencies check: `GET /api/v1/system/status` (pass Bearer/Basic token if `VEBAY_STUDIO_TOKEN` is set)

## 4. Production Docker Deployment (Non-Root + Auth + TLS Proxy)
The container runs as non-root `USER vebay` (`10001:10001`), keeps Chromium sandbox enabled (`VEBAY_CHROMIUM_NO_SANDBOX=0`), and binds `0.0.0.0:8788` inside the container (`VEBAY_STUDIO_TOKEN` mandatory).

Bind the host port **strictly to loopback** (`-p 127.0.0.1:8788:8788`) behind a TLS-terminating reverse proxy — **never expose plain HTTP `:8788` directly to the public internet**:
```bash
docker build -t vebay-studio:latest .
docker run -d \
  --name vebay-studio \
  -p 127.0.0.1:8788:8788 \
  --shm-size=1g \
  -e VEBAY_STUDIO_TOKEN="$(openssl rand -hex 32)" \
  -e VEBAY_PUBLIC_URL="https://studio.example.com" \
  -e OPENROUTER_API_KEY="your_key_if_needed" \
  -v $(pwd)/episodes:/app/episodes \
  -v $(pwd)/.vebay:/app/.vebay \
  -v $(pwd)/cache:/app/cache \
  vebay-studio:latest
```
> **Notes**:
> - `--shm-size=1g` prevents Chromium `/dev/shm` crashes during 60fps Cesium frame capture.
> - Prefer unprivileged kernel user namespaces or a targeted Chromium seccomp profile instead of `--cap-add=SYS_ADMIN`. Add `--cap-add=SYS_ADMIN` (or `-e VEBAY_CHROMIUM_NO_SANDBOX=1` only as last resort) strictly on hosts that block unprivileged user namespaces.

## 5. HTTPS Reverse Proxy (Nginx / Caddy)
Terminate TLS on port `443`, enforce upload body cap (`260m`), and forward WebSocket upgrades on `/ws/jobs/{job_id}`:
```nginx
server {
    listen 443 ssl http2;
    server_name studio.example.com;

    ssl_certificate     /etc/letsencrypt/live/studio.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/studio.example.com/privkey.pem;

    client_max_body_size 260m;

    location / {
        proxy_pass http://127.0.0.1:8788;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```
Access control layers:
- Built-in `VEBAY_STUDIO_TOKEN` prompts users automatically over HTTPS Basic Auth (storing an HMAC-signed `HttpOnly; Secure; SameSite=Lax` cookie) or accepts `Authorization: Bearer <token>` headers for automation clients.
- Add IP allowlisting / OIDC / Cloudflare Access in front of Nginx for multi-user deployments.

## 6. Verification Suite
```bash
python -W error::ResourceWarning -m unittest backend.test_local_studio_api backend.test_launch_studio tests.test_openrouter_client tests.test_studio_preset_api tests.test_overlay_engine tests.test_map_only_pipeline_contract tests.test_codex_fallback tests.test_motion_canvas_runner_contract tests.test_script_country_flags tests.test_crawl_authorized_media tests.test_disk_guard engine.test_script_media_resolver -v
node --check scripts/render_cinematic_earth.mjs && node --check scripts/motion_canvas_render_runner.mjs && node --check scripts/rasterize_flag.mjs
node --test tests/render_cinematic_earth.test.mjs tests/motion_canvas_render_runner.test.mjs tests/route_motion.test.mjs
```

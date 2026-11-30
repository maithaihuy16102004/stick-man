"""VEBAY Studio local FastAPI service.

One localhost service owns projects, persistent render jobs, uploads, engine
subprocesses, realtime progress and the compiled React application. Browser
clients never receive shell access and files stay inside ``episodes/<ID>``.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

def _load_env_file() -> None:
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not env_file.is_file():
        return
    try:
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip("'\"")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


_load_env_file()

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from engine.vieneu_provider import (
    DEFAULT_MODE as VIENEU_DEFAULT_MODE,
    DEFAULT_VOICE as VIENEU_DEFAULT_VOICE,
    SUPPORTED_MODES as VIENEU_MODES,
    VieNeuError,
    list_voices as vieneu_voices,
    load_config as load_voice_config,
    package_status as vieneu_status,
    save_config as save_voice_config,
    synthesize as vieneu_synthesize,
)
from engine.media_warehouse import (
    WAREHOUSE,
    asset_path as warehouse_asset_path,
    generate_starter_pack,
    get_item as get_warehouse_item,
    import_asset as import_warehouse_asset,
    initialize as initialize_warehouse,
    list_items as list_warehouse_items,
    sources as warehouse_sources,
    stage_for_episode,
)
from engine.universal_script_parser import normalize_script_markdown, parse_script
from engine.gemini_asset_generator import _api_key as gemini_api_key

ROOT = Path(__file__).resolve().parents[1]
EPISODES = ROOT / "episodes"
STATE = ROOT / ".vebay"
DB_PATH = STATE / "studio.sqlite3"
FRONTEND_DIST = ROOT / "frontend" / "dist"
PROJECT_ID = re.compile(r"EP_[A-Z0-9_]{2,80}")
ALLOWED_UPLOADS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".json", ".md", ".zip", ".wav", ".mp3", ".glb", ".gltf", ".blend"}
MAX_UPLOAD = 250 * 1024 * 1024
PROCESSES: dict[str, subprocess.Popen] = {}
PROCESS_LOCK = threading.Lock()

@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize()
    yield


app = FastAPI(title="VEBAY Studio API", version="1.0.0", docs_url="/api/docs",
              redoc_url=None, lifespan=lifespan)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def db():
    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def initialize() -> None:
    STATE.mkdir(exist_ok=True)
    EPISODES.mkdir(exist_ok=True)
    initialize_warehouse()
    with db() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS projects(
          id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL,
          aspect TEXT NOT NULL, quality TEXT NOT NULL, render_engine TEXT NOT NULL,
          voice_language TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS jobs(
          id TEXT PRIMARY KEY, project_id TEXT NOT NULL, kind TEXT NOT NULL,
          status TEXT NOT NULL, stage TEXT NOT NULL, message TEXT NOT NULL,
          progress_current INTEGER, progress_total INTEGER, output_path TEXT,
          log_path TEXT NOT NULL, returncode INTEGER, cancel_requested INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
          FOREIGN KEY(project_id) REFERENCES projects(id)
        );
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        connection.execute(
            "UPDATE jobs SET status='FAILED',stage='INTERRUPTED',message='Backend restarted while subprocess was running',updated_at=? WHERE status IN ('PENDING','RUNNING')",
            (now(),),
        )
        for folder in sorted(EPISODES.glob("EP_*")):
            if not folder.is_dir() or not PROJECT_ID.fullmatch(folder.name.upper()):
                continue
            stamp = now()
            connection.execute(
                "INSERT OR IGNORE INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",
                (folder.name, folder.name.replace("_", " "), "IMPORTED", "9:16", "Fast Preview", "Satellite Intelligence", "Vietnamese", 0, stamp, stamp),
            )
        connection.execute("UPDATE projects SET render_engine='Satellite Intelligence' WHERE render_engine LIKE 'Blender%' OR render_engine='NASA Map 2D'")


def project_folder(project_id: str) -> Path:
    if not PROJECT_ID.fullmatch(project_id):
        raise HTTPException(400, "Project ID không hợp lệ")
    target = (EPISODES / project_id).resolve()
    if not target.is_relative_to(EPISODES.resolve()):
        raise HTTPException(400, "Project path không an toàn")
    return target


def count_assets(folder: Path) -> int:
    return sum(1 for base in (folder / "characters", folder / "assets") if base.is_dir() for path in base.rglob("*") if path.is_file())


def latest_output(project_id: str) -> str | None:
    folder = project_folder(project_id)
    videos = sorted(folder.glob("renders/**/*.mp4"), key=lambda item: item.stat().st_mtime, reverse=True)
    return f"/api/v1/projects/{project_id}/media/{videos[0].relative_to(folder).as_posix()}" if videos else None


def fetch_project(project_id: str) -> dict[str, Any]:
    with db() as connection:
        row = connection.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy project")
    result = dict(row)
    result["archived"] = bool(result["archived"])
    result["has_script"] = (project_folder(project_id) / "script.md").is_file()
    result["assets"] = count_assets(project_folder(project_id))
    result["latest_output"] = latest_output(project_id)
    return result


def dependency_status() -> dict[str, Any]:
    motion_canvas = (ROOT / "node_modules" / "@motion-canvas").is_dir()
    playwright_core = (ROOT / "node_modules" / "playwright-core").is_dir()
    browser_candidates = [
        Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    browser = next((path for path in browser_candidates if path.is_file()), None)
    tts = vieneu_status()
    return {
        "backend": {"ready": True, "detail": f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"},
        "map_renderer": {"ready": True, "detail": "Satellite Intelligence 8.3 · provider resolver + dynamic LOD + tile readiness barrier"},
        "satellite_provider": {
            "ready": bool(os.environ.get("MAPTILER_API_KEY")),
            "detail": ("MapTiler Satellite API configured" if os.environ.get("MAPTILER_API_KEY")
                       else "Global/globe only; local detail requires MAPTILER_API_KEY"),
        },
        "ffmpeg": {"ready": bool(shutil.which("ffmpeg")), "detail": shutil.which("ffmpeg") or "Không tìm thấy"},
        "ffprobe": {"ready": bool(shutil.which("ffprobe")), "detail": shutil.which("ffprobe") or "Không tìm thấy"},
        "motion_canvas": {"ready": motion_canvas, "detail": "node_modules/@motion-canvas" if motion_canvas else "Chưa cài dependency"},
        "gemini_director": {"ready": bool(gemini_api_key()),
                             "detail": "API key configured · strict JSON · no silent fallback" if gemini_api_key() else "Thiếu GEMINI_API_KEY"},
        "playwright_research": {"ready": bool(playwright_core and browser),
                                "detail": f"playwright-core · {browser.name}" if playwright_core and browser else "Cần playwright-core và Chrome/Edge local"},
        "tts": {"ready": bool(tts["ready"]), "detail": tts["detail"]},
    }


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    aspect: Literal["9:16", "16:9"] = "9:16"
    quality: str = "Fast Preview"
    render_engine: str = "Satellite Intelligence"
    voice_language: str = "Vietnamese"


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    aspect: Literal["9:16", "16:9"] | None = None
    quality: str | None = None
    render_engine: str | None = None
    voice_language: str | None = None
    archived: bool | None = None


class ScriptUpdate(BaseModel):
    markdown: str = Field(min_length=1, max_length=2_000_000)


class JobCreate(BaseModel):
    project_id: str
    kind: Literal["ANALYZE", "AI_DIRECT", "AI_PRODUCTION", "AI_PRODUCTION_PREVIEW",
                  "VOICE_GENERATE", "ART_CHECK", "RIG_CHECK", "MOTION_CHECK",
                  "SHOT_PREVIEW", "DRAFT", "PRODUCTION"] = "ANALYZE"


class VoiceConfigUpdate(BaseModel):
    provider: Literal["vieneu"] = "vieneu"
    mode: Literal["v3nano", "v3turbo"] = VIENEU_DEFAULT_MODE
    voice_id: str = Field(default=VIENEU_DEFAULT_VOICE, min_length=1, max_length=100)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


class VoicePreview(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    mode: Literal["v3nano", "v3turbo"] = VIENEU_DEFAULT_MODE
    voice_id: str = Field(default=VIENEU_DEFAULT_VOICE, min_length=1, max_length=100)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


class GeminiKeyUpdate(BaseModel):
    api_key: str = Field(min_length=20, max_length=500)


class MapTilerKeyUpdate(BaseModel):
    api_key: str = Field(min_length=10, max_length=500)


class WarehouseStage(BaseModel):
    asset_id: str = Field(min_length=3, max_length=100)
    target_name: str = Field(default="", max_length=150)


@app.get("/api/health")
@app.get("/api/v1/system/health")
def health():
    return {"ok": True, "service": "vebay-studio", "version": app.version}


@app.get("/api/v1/system/status")
def system_status():
    usage = shutil.disk_usage(ROOT)
    with db() as connection:
        projects = connection.execute("SELECT count(*) FROM projects WHERE archived=0").fetchone()[0]
        running = connection.execute("SELECT count(*) FROM jobs WHERE status IN ('PENDING','RUNNING')").fetchone()[0]
        failed = connection.execute("SELECT count(*) FROM jobs WHERE status='FAILED'").fetchone()[0]
        completed = connection.execute("SELECT count(*) FROM jobs WHERE status='SUCCESS'").fetchone()[0]
    return {"dependencies": dependency_status(), "metrics": {"projects": projects, "running_jobs": running, "failed_jobs": failed, "completed_jobs": completed, "storage_used": usage.total - usage.free, "storage_total": usage.total}}


@app.get("/api/v1/system/gemini-key")
def gemini_key_status():
    return {"configured": bool(gemini_api_key()), "storage": "process_session_only"}


@app.put("/api/v1/system/gemini-key")
def update_gemini_key(payload: GeminiKeyUpdate):
    key = payload.api_key.strip()
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
        headers={"x-goog-api-key": key},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        raise HTTPException(400, f"Gemini rejected this API key (HTTP {exc.code})") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise HTTPException(503, f"Cannot validate Gemini API key: {exc}") from exc
    if not data.get("models"):
        raise HTTPException(400, "Gemini API key returned no usable models")
    os.environ["GEMINI_API_KEY"] = key
    return {"configured": True, "validated": True, "storage": "process_session_only"}


@app.get("/api/v1/system/imagery-key")
def imagery_key_status():
    return {"provider": "maptiler_satellite_v2",
            "configured": bool(os.environ.get("MAPTILER_API_KEY")),
            "storage": "process_session_only"}


@app.put("/api/v1/system/imagery-key")
def update_imagery_key(payload: MapTilerKeyUpdate):
    key = payload.api_key.strip()
    request = urllib.request.Request(
        "https://api.maptiler.com/tiles/satellite-v2/tiles.json?key="
        + urllib.parse.quote(key, safe=""),
        headers={"User-Agent": "VEBAY-Satellite-Engine/8.3"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        raise HTTPException(400, f"MapTiler rejected this API key (HTTP {exc.code})") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise HTTPException(503, f"Cannot validate MapTiler API key: {exc}") from exc
    if not data.get("tiles") or data.get("maxzoom") is None:
        raise HTTPException(400, "MapTiler key returned no usable satellite tileset")
    os.environ["MAPTILER_API_KEY"] = key
    env_file = ROOT / ".env"
    try:
        if env_file.is_file():
            text = env_file.read_text(encoding="utf-8")
            if re.search(r"^MAPTILER_API_KEY=.*$", text, flags=re.MULTILINE):
                text = re.sub(r"^MAPTILER_API_KEY=.*$", f"MAPTILER_API_KEY={key}", text, flags=re.MULTILINE)
            else:
                text += f"\nMAPTILER_API_KEY={key}\n"
            env_file.write_text(text, encoding="utf-8")
        else:
            env_file.write_text(f"MAPTILER_API_KEY={key}\n", encoding="utf-8")
    except Exception:
        pass
    return {"provider": "maptiler_satellite_v2", "configured": True,
            "validated": True, "maxzoom": data.get("maxzoom"),
            "storage": "persistent_env"}


@app.get("/api/v1/audio/providers")
def audio_providers():
    status = vieneu_status()
    return {"items": [{**status, "modes": list(VIENEU_MODES)}]}


@app.get("/api/v1/audio/voices")
def audio_voices(mode: Literal["v3nano", "v3turbo"] = VIENEU_DEFAULT_MODE):
    try:
        return {"provider": "vieneu", "mode": mode, "items": vieneu_voices(mode)}
    except VieNeuError as exc:
        raise HTTPException(424, str(exc)) from exc


@app.get("/api/v1/warehouse/sources")
def get_warehouse_sources():
    return {"items": warehouse_sources()}


@app.get("/api/v1/warehouse/items")
def get_warehouse_items(search: str = "", media_type: Literal["meme", "sfx"] | None = None,
                        rights_status: str | None = None):
    return {"items": list_warehouse_items(search, media_type, rights_status)}


@app.post("/api/v1/warehouse/starter-pack", status_code=201)
def create_warehouse_starter_pack():
    items = generate_starter_pack()
    return {"items": items, "created_or_existing": len(items)}


@app.post("/api/v1/warehouse/assets", status_code=201)
async def upload_warehouse_asset(
    request: Request, filename: str = Query(...), title: str = Query(...),
    media_type: Literal["meme", "sfx"] = "sfx", category: str = "uncategorized",
    tags: str = "", rights_status: Literal["ORIGINAL", "USER_OWNED", "CLEARED", "CC0", "NEEDS_CLEARANCE"] = "NEEDS_CLEARANCE",
    source_url: str = "", license_name: str = "", creator: str = "",
):
    safe_name = Path(filename).name
    body = await request.body()
    if not body or len(body) > 50 * 1024 * 1024:
        raise HTTPException(413, "File rỗng hoặc vượt quá 50 MB")
    upload_dir = WAREHOUSE / ".uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    temporary = upload_dir / f"{uuid.uuid4().hex}_{safe_name}"
    temporary.write_bytes(body)
    try:
        item = import_warehouse_asset(
            temporary, title=title, media_type=media_type, category=category,
            tags=tags.split(","), rights_status=rights_status, source_url=source_url,
            license_name=license_name, creator=creator,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        temporary.unlink(missing_ok=True)
    return item


@app.get("/api/v1/warehouse/media/{asset_id}")
def get_warehouse_media(asset_id: str):
    try:
        item = get_warehouse_item(asset_id)
        return FileResponse(warehouse_asset_path(item))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/api/v1/projects/{project_id}/warehouse", status_code=201)
def add_warehouse_asset_to_project(project_id: str, payload: WarehouseStage):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    try:
        target = stage_for_episode(payload.asset_id, folder, payload.target_name)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"asset_id": payload.asset_id, "relative_path": target.relative_to(folder).as_posix()}


@app.get("/api/v1/projects")
def list_projects(search: str = "", archived: bool = False):
    with db() as connection:
        rows = connection.execute(
            "SELECT id FROM projects WHERE archived=? AND (name LIKE ? OR id LIKE ?) ORDER BY updated_at DESC",
            (int(archived), f"%{search}%", f"%{search}%"),
        ).fetchall()
    return {"items": [fetch_project(row["id"]) for row in rows]}


@app.post("/api/v1/projects", status_code=201)
def create_project(payload: ProjectCreate):
    slug = re.sub(r"[^A-Z0-9]+", "_", payload.name.upper()).strip("_")[:40] or "PROJECT"
    if slug.startswith("EP_"):
        slug = slug[3:]
    project_id = f"EP_{slug}_{datetime.now().strftime('%y%m%d_%H%M%S')}"
    folder = project_folder(project_id)
    folder.mkdir(parents=True)
    for name in ("characters", "assets", "audio", "renders", "logs", "reports"):
        (folder / name).mkdir()
    template = (
        f"EPISODE_ID: {project_id}\nFORMAT: {payload.aspect}\nFPS: 60\n\n"
        "## SHOT 01 — 00:00–00:05\nVOICE: Nhập lời kể tiếng Việt tại đây.\n"
        "HÌNH ẢNH: Mô tả nhân vật, hành động, môi trường và đạo cụ.\n"
        "CAMERA RULE: purposeful_tracking\nMOTION RULE: acting_keyposes\nSFX: none\n"
    )
    (folder / "script.md").write_text(template, encoding="utf-8")
    (folder / "production_manifest.json").write_text(json.dumps({"mode": "SMOKE_TEST"}, indent=2), encoding="utf-8")
    (folder / "episode_config.json").write_text(json.dumps({
        "auto_generate_assets": True,
        "character_render_mode": "DISABLED",
        "render_pipeline": "SATELLITE_MAP_ONLY",
        "content_style": {
            "tone": "comedy", "distribution": "viral_short", "pacing": "fast",
            "reaction_emphasis": True, "meme_timing": True,
        },
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    save_voice_config(folder, {"provider": "vieneu", "mode": VIENEU_DEFAULT_MODE, "voice_id": VIENEU_DEFAULT_VOICE, "speed": 1.0})
    stamp = now()
    with db() as connection:
        connection.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)", (project_id, payload.name, "DRAFT", payload.aspect, payload.quality, payload.render_engine, payload.voice_language, 0, stamp, stamp))
    return fetch_project(project_id)


@app.get("/api/v1/projects/{project_id}")
def get_project(project_id: str):
    return fetch_project(project_id)


@app.patch("/api/v1/projects/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate):
    fetch_project(project_id)
    values = payload.model_dump(exclude_none=True)
    if values:
        fields = ",".join(f"{key}=?" for key in values)
        prepared = [int(value) if isinstance(value, bool) else value for value in values.values()]
        with db() as connection:
            connection.execute(f"UPDATE projects SET {fields},updated_at=? WHERE id=?", (*prepared, now(), project_id))
    return fetch_project(project_id)


@app.get("/api/v1/projects/{project_id}/script")
def get_script(project_id: str):
    path = project_folder(project_id) / "script.md"
    return {"markdown": path.read_text(encoding="utf-8") if path.is_file() else "", "updated_at": datetime.fromtimestamp(path.stat().st_mtime).isoformat() if path.is_file() else None}


@app.get("/api/v1/projects/{project_id}/ai-plan")
def get_ai_plan(project_id: str):
    folder = project_folder(project_id)
    director = folder / "ai/director_plan.json"
    research = folder / "ai/research_report.json"
    if not director.is_file():
        raise HTTPException(404, "Project chưa có Gemini director plan thật")
    payload = {"director": json.loads(director.read_text(encoding="utf-8")), "research": None}
    if research.is_file():
        payload["research"] = json.loads(research.read_text(encoding="utf-8"))
    return payload


@app.get("/api/v1/projects/{project_id}/timeline")
def get_project_timeline(project_id: str):
    folder = project_folder(project_id)
    path = folder / "episode_timeline.json"
    if not path.is_file():
        raise HTTPException(404, "Chưa có episode_timeline.json; chạy Analyze Project trước")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        "episode_id": data.get("episode_id", project_id),
        "fps": data.get("fps", 60),
        "total_frames": data.get("total_frames", 0),
        "width": data.get("width"),
        "height": data.get("height"),
        "shots": [
            {
                "id": shot.get("id"), "start_frame": shot.get("start_frame", 0),
                "end_frame": shot.get("end_frame", 0), "voice": shot.get("voice", ""),
                "visual": shot.get("visual", ""), "scene_type": shot.get("scene_type", ""),
                "camera": shot.get("camera", {}), "characters": shot.get("characters", []),
                "overlays": shot.get("overlays", []),
            }
            for shot in data.get("shots", [])
        ],
    }


@app.put("/api/v1/projects/{project_id}/script")
def save_script(project_id: str, payload: ScriptUpdate):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    markdown = normalize_script_markdown(payload.markdown)
    episode_line = f"EPISODE_ID: {project_id}"
    if re.search(r"(?im)^\s*EPISODE_ID\s*:", markdown):
        markdown = re.sub(r"(?im)^\s*EPISODE_ID\s*:.*$", episode_line, markdown, count=1)
    else:
        markdown = episode_line + "\n" + markdown
    temp = folder / "script.md.tmp"
    temp.write_text(markdown, encoding="utf-8")
    temp.replace(folder / "script.md")
    config_path = folder / "episode_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
    config.setdefault("auto_generate_assets", True)
    config["character_render_mode"] = "DISABLED"
    config["render_pipeline"] = "SATELLITE_MAP_ONLY"
    config.setdefault("content_style", {
        "tone": "comedy", "distribution": "viral_short", "pacing": "fast",
        "reaction_emphasis": True, "meme_timing": True,
    })
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    auto_media: dict[str, Any]
    try:
        parse_script(folder)
        plan_path = folder / "reports" / "auto_media_plan.json"
        plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.is_file() else {"shots": []}
        auto_media = {
            "status": plan.get("status", "READY"),
            "labels": sum(len(shot.get("labels", [])) for shot in plan.get("shots", [])),
            "assets": sum(len(shot.get("assets", [])) for shot in plan.get("shots", [])),
        }
    except Exception as exc:
        auto_media = {"status": "PENDING_SCRIPT_VALIDATION", "detail": str(exc), "labels": 0, "assets": 0}
    with db() as connection:
        connection.execute("UPDATE projects SET status='SCRIPT_READY',updated_at=? WHERE id=?", (now(), project_id))
    return {"saved": True, "bytes": len(markdown.encode("utf-8")), "auto_media": auto_media,
            "episode_id_normalized": project_id}


@app.get("/api/v1/projects/{project_id}/media-plan")
def get_project_media_plan(project_id: str):
    folder = project_folder(project_id)
    path = folder / "reports" / "auto_media_plan.json"
    if not path.is_file():
        return {"status": "NOT_ANALYZED", "episode_id": project_id, "shots": [], "missing_labels": []}
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/v1/projects/{project_id}/audio/config")
def get_audio_config(project_id: str):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    return load_voice_config(folder)


@app.put("/api/v1/projects/{project_id}/audio/config")
def put_audio_config(project_id: str, payload: VoiceConfigUpdate):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    try:
        available = {item["id"] for item in vieneu_voices(payload.mode)}
        if payload.voice_id not in available:
            raise VieNeuError(f"Voice '{payload.voice_id}' không tồn tại trong VieNeu-TTS {payload.mode}")
        config = save_voice_config(folder, payload.model_dump())
    except VieNeuError as exc:
        raise HTTPException(422, str(exc)) from exc
    with db() as connection:
        connection.execute("UPDATE projects SET voice_language='VieNeu-TTS',updated_at=? WHERE id=?", (now(), project_id))
    return config


@app.post("/api/v1/projects/{project_id}/audio/preview", status_code=201)
async def create_audio_preview(project_id: str, payload: VoicePreview):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    preview = folder / "audio" / "previews" / "vieneu_preview.wav"
    try:
        result = await asyncio.to_thread(
            vieneu_synthesize, payload.text, preview,
            mode=payload.mode, voice=payload.voice_id, speed=payload.speed,
        )
    except VieNeuError as exc:
        raise HTTPException(424, str(exc)) from exc
    result["url"] = f"/api/v1/projects/{project_id}/media/audio/previews/{preview.name}"
    result["path"] = preview.relative_to(folder).as_posix()
    return result


@app.post("/api/v1/projects/{project_id}/assets", status_code=201)
async def upload_asset(project_id: str, request: Request, filename: str = Query(...), category: Literal["character", "asset", "audio"] = "asset"):
    folder = project_folder(project_id)
    if not folder.is_dir():
        raise HTTPException(404, "Không tìm thấy project")
    safe_name = Path(filename).name
    suffix = Path(safe_name).suffix.lower()
    if suffix not in ALLOWED_UPLOADS:
        raise HTTPException(415, f"Định dạng {suffix or '(trống)'} không được hỗ trợ")
    body = await request.body()
    if not body or len(body) > MAX_UPLOAD:
        raise HTTPException(413, "File rỗng hoặc vượt quá 250 MB")
    directory = {"character": "characters", "asset": "assets", "audio": "audio"}[category]
    target = (folder / directory / safe_name).resolve()
    if not target.is_relative_to(folder.resolve()):
        raise HTTPException(400, "Tên file không an toàn")
    temp = target.with_suffix(target.suffix + ".upload")
    temp.write_bytes(body); temp.replace(target)
    with db() as connection:
        connection.execute("UPDATE projects SET status='ASSETS_READY',updated_at=? WHERE id=?", (now(), project_id))
    return {"name": safe_name, "category": category, "size": len(body), "relative_path": target.relative_to(folder).as_posix(), "verification": "NEEDS_REVIEW"}


@app.get("/api/v1/projects/{project_id}/assets")
def list_assets(project_id: str):
    folder = project_folder(project_id)
    items = []
    for directory, category in (("characters", "character"), ("assets", "asset"), ("audio", "audio")):
        base = folder / directory
        if not base.is_dir(): continue
        for path in base.rglob("*"):
            if path.is_file():
                items.append({"name": path.name, "category": category, "size": path.stat().st_size, "relative_path": path.relative_to(folder).as_posix()})
    return {"items": items}


def update_job(job_id: str, **values: Any) -> None:
    values["updated_at"] = now()
    with db() as connection:
        fields = ",".join(f"{key}=?" for key in values)
        connection.execute(f"UPDATE jobs SET {fields} WHERE id=?", (*values.values(), job_id))


def engine_progress(line: str) -> dict[str, Any] | None:
    """Translate stable engine progress records into UI job fields."""
    match = re.search(r"AI_STAGE\s+([A-Z_]+)\s+([A-Z_]+)", line)
    if match:
        stage, _status = match.groups()
        labels = {
            "SCRIPT_INPUT": "Đang kiểm tra kịch bản",
            "GEMINI_ANALYSIS": "Gemini đang phân tích và đạo diễn",
            "RESEARCH": "Đang nghiên cứu và xác minh thông tin",
            "ASSET_CRAWL": "Đang tìm tài nguyên có nguồn",
            "ASSET_VERIFICATION": "Đang xác minh license và chất lượng asset",
            "VOICEOVER": "VieNeu-TTS đang tạo và khóa voiceover",
            "CREATIVE_DIRECTION": "Đang khóa creative direction",
            "EDITING_PLAN": "Đang lập kế hoạch edit",
            "ANIMATION_COMPILER": "Đang biên dịch animation events",
            "MAP_RENDERING": "Đang dựng raster vệ tinh có provenance",
            "MOTION_GRAPHICS": "Đang dựng motion graphics và typography",
            "SOUND_DESIGN": "Đang thiết kế và đồng bộ âm thanh",
            "PREVIEW_RENDER": "Đang render preview AI",
            "AI_REVIEW": "Gemini Vision đang review MP4 thật",
            "FINAL_EXPORT": "Đang xuất video cuối",
        }
        return {"stage": stage, "message": labels.get(stage, stage.replace("_", " ").title())}
    match = re.search(r"MAP_FRAME\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        return {
            "stage": "MAP_RENDER", "progress_current": current, "progress_total": total,
            "message": f"Đang render satellite map: {current}/{total} khung hình",
        }
    match = re.search(r"EDIT_FRAME\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        return {
            "stage": "EDITORIAL", "progress_current": current, "progress_total": total,
            "message": f"Đang dựng chuyển cảnh: {current}/{total} khung hình",
        }
    match = re.search(r"ENCODE_START\s+(\d+)", line)
    if match:
        total = int(match.group(1))
        return {
            "stage": "VIDEO_ENCODE", "progress_current": 0, "progress_total": total,
            "message": "Đang mã hóa H.264 + AAC",
        }
    match = re.fullmatch(r"frame=(\d+)\s*", line)
    if match:
        current = int(match.group(1))
        return {
            "stage": "VIDEO_ENCODE", "progress_current": current,
            "message": f"Đang mã hóa video: frame {current}",
        }
    match = re.search(r"TTS_SHOT(?:_START)?\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        done = not line.startswith("TTS_SHOT_START")
        return {
            "stage": "VOICE_SYNTHESIS", "progress_current": current - (0 if done else 1),
            "progress_total": total,
            "message": f"VieNeu-TTS: {'đã tạo' if done else 'đang tạo'} shot {current}/{total}",
        }
    # Compatibility for jobs started by an older Blender renderer. New map
    # jobs never emit this record, but the queue can still display old logs.
    match = re.search(r"FRAME\s+(\d+)/(\d+)", line)
    if match:
        current, total = int(match.group(1)), int(match.group(2))
        return {
            "stage": "LEGACY_RENDER", "progress_current": current, "progress_total": total,
            "message": f"Legacy render: {current}/{total} khung hình",
        }
    return None


def run_job(job_id: str, project_id: str, kind: str) -> None:
    folder = project_folder(project_id)
    project = fetch_project(project_id)
    log_path = folder / "logs" / f"studio_job_{job_id}.log"
    audit_only = kind == "ANALYZE"
    ai_direct = kind == "AI_DIRECT"
    # All video-producing job aliases share the same production orchestrator.
    # DRAFT/PRODUCTION remain accepted for older clients, but may not fall back
    # to build_episode.py (the obsolete zoom + TTS render path).
    ai_production = kind in {
        "AI_PRODUCTION", "AI_PRODUCTION_PREVIEW", "SHOT_PREVIEW",
        "DRAFT", "PRODUCTION",
    }
    ai_preview = kind in {"AI_PRODUCTION_PREVIEW", "SHOT_PREVIEW", "DRAFT"}
    voice_only = kind == "VOICE_GENERATE"
    if ai_direct:
        commands = [
            [sys.executable, "-u", "-m", "engine.intelligent_director", "--episode", str(folder), "--force"],
            [sys.executable, "-u", "-m", "engine.research_agent", "--episode", str(folder)],
        ]
        command = commands[0]
    elif ai_production:
        command = [sys.executable, "-u", "-m", "engine.ai_production_orchestrator",
                   "--episode", str(folder), "--quality-mode",
                   ({"Fast Preview": "FAST", "Balanced": "BALANCED", "Max Quality": "MAX_QUALITY",
                     "High Quality": "MAX_QUALITY", "Cinematic Production": "MAX_QUALITY"}
                    .get(str(project.get("quality")), "BALANCED"))]
        if ai_preview:
            command.append("--preview")
    elif voice_only:
        command = [sys.executable, "-u", "-m", "engine.vieneu_provider", str(folder)]
    else:
        command = [sys.executable, "-u", str(ROOT / "build_episode.py"), "--episode", project_id]
        if audit_only: command.append("--audit")
    env = os.environ.copy()
    portable = ROOT / "tools" / "blender-portable" / "blender-5.3.0-windows-x64" / "blender.exe"
    if portable.is_file() and not env.get("BLENDER_PATH"): env["BLENDER_PATH"] = str(portable)
    update_job(
        job_id, status="RUNNING",
        stage="AI_DIRECTOR" if ai_direct else ("SCRIPT_INPUT" if ai_production else ("VOICE_SYNTHESIS" if voice_only else "SCRIPT_VALIDATION")),
        message="Gemini đang nghiên cứu và đạo diễn theo schema khóa" if ai_direct else ("Khởi động AI Production thống nhất" if ai_production else ("VieNeu-TTS đang tạo WAV thật cho từng shot" if voice_only else "Đang biên dịch và kiểm tra script")),
    )
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        with log_path.open("w", encoding="utf-8") as log:
            returncode = 0
            for command_index, active_command in enumerate(commands if ai_direct else [command]):
                process = subprocess.Popen(active_command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=creationflags)
                with PROCESS_LOCK: PROCESSES[job_id] = process
                if ai_direct and command_index == 1:
                    update_job(job_id, stage="LICENSED_RESEARCH", message="Đang tìm ảnh có provenance và license")
                else:
                    update_job(job_id, stage="AI_DIRECTOR" if ai_direct else ("SCRIPT_INPUT" if ai_production else ("VOICE_SYNTHESIS" if voice_only else "ENGINE_RUNNING")), message="Gemini đang lập shot plan thật" if ai_direct else ("AI Production đang xử lý" if ai_production else ("VieNeu-TTS đang xử lý" if voice_only else "Universal Engine đang xử lý; xem log realtime")))
                assert process.stdout
                for line in process.stdout:
                    log.write(line); log.flush()
                    progress = engine_progress(line)
                    if progress:
                        update_job(job_id, **progress)
                    elif line.startswith("GEMINI_DIRECTOR_COMPLETE"):
                        update_job(job_id, stage="GEMINI_COMPLETE", message="Gemini plan đã qua schema; bắt đầu research")
                    elif line.startswith("RESEARCH_COMPLETE"):
                        update_job(job_id, stage="RESEARCH_COMPLETE", message="Research report và assets đã được khóa")
                    elif line.startswith("VOICE_SYNTHESIS"):
                        update_job(job_id, stage="VOICE_SYNTHESIS", message="VieNeu-TTS đang tạo giọng thật")
                    elif line.startswith("Rendered:"):
                        update_job(job_id, stage="ENCODE_COMPLETE", message="Đã mã hóa video và âm thanh")
                returncode = process.wait()
                if returncode != 0:
                    break
        output = latest_output(project_id)
        if returncode == 0:
            message = "Gemini direction và licensed research hoàn tất" if ai_direct else ("AI Production đã hoàn tất và review MP4 thật" if ai_production else ("Đã tạo WAV VieNeu-TTS thật" if voice_only else ("Kiểm tra engine hoàn tất" if audit_only else "Render hoàn tất")))
            update_job(job_id, status="SUCCESS", stage="COMPLETE", message=message, output_path=output, returncode=0)
            with db() as connection:
                status = "AI_DIRECTED" if ai_direct else ("RENDERED" if ai_production else ("VOICE_READY" if voice_only else ("ANALYZED" if audit_only else "RENDERED")))
                connection.execute("UPDATE projects SET status=?,updated_at=? WHERE id=?", (status, now(), project_id))
        else:
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:]
            update_job(job_id, status="FAILED", stage="BLOCKED", message=tail or f"Engine thoát với mã {returncode}", returncode=returncode)
    except Exception as exc:
        update_job(job_id, status="FAILED", stage="ERROR", message=str(exc), returncode=-1)
    finally:
        with PROCESS_LOCK: PROCESSES.pop(job_id, None)


@app.post("/api/v1/jobs", status_code=202)
def create_job(payload: JobCreate):
    fetch_project(payload.project_id)
    with db() as connection:
        busy = connection.execute("SELECT id FROM jobs WHERE project_id=? AND status IN ('PENDING','RUNNING')", (payload.project_id,)).fetchone()
        if busy: raise HTTPException(409, f"Project đang có job {busy['id']}")
        job_id = uuid.uuid4().hex[:12]
        log_path = project_folder(payload.project_id) / "logs" / f"studio_job_{job_id}.log"
        stamp = now()
        connection.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (job_id, payload.project_id, payload.kind, "PENDING", "QUEUED", "Đã đưa vào hàng đợi", None, None, None, str(log_path), None, 0, stamp, stamp))
    threading.Thread(target=run_job, args=(job_id, payload.project_id, payload.kind), daemon=True).start()
    return get_job(job_id)


@app.get("/api/v1/jobs")
def list_jobs(project_id: str | None = None, limit: int = Query(50, ge=1, le=200)):
    query, params = "SELECT * FROM jobs", []
    if project_id: query += " WHERE project_id=?"; params.append(project_id)
    query += " ORDER BY created_at DESC LIMIT ?"; params.append(limit)
    with db() as connection: rows = connection.execute(query, params).fetchall()
    return {"items": [dict(row) for row in rows]}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: str):
    with db() as connection: row = connection.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not row: raise HTTPException(404, "Không tìm thấy job")
    result = dict(row); path = Path(result["log_path"])
    result["log_tail"] = path.read_text(encoding="utf-8", errors="replace")[-5000:] if path.is_file() else ""
    result["output_url"] = result.pop("output_path")
    return result


@app.post("/api/v1/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    job = get_job(job_id)
    if job["status"] not in {"PENDING", "RUNNING"}: raise HTTPException(409, "Job không còn chạy")
    update_job(job_id, cancel_requested=1, status="CANCELLED", stage="CANCELLED", message="Đã yêu cầu dừng job")
    with PROCESS_LOCK:
        process = PROCESSES.get(job_id)
        if process and process.poll() is None: process.terminate()
    return get_job(job_id)


@app.websocket("/ws/jobs/{job_id}")
async def job_socket(websocket: WebSocket, job_id: str):
    await websocket.accept(); previous = None
    try:
        while True:
            try: current = get_job(job_id)
            except HTTPException: await websocket.send_json({"error": "job not found"}); return
            encoded = json.dumps(current, ensure_ascii=False, default=str)
            if encoded != previous: await websocket.send_json(current); previous = encoded
            if current["status"] in {"SUCCESS", "FAILED", "CANCELLED", "BLOCKED"}: return
            await asyncio.sleep(.5)
    except WebSocketDisconnect: return


@app.get("/api/v1/projects/{project_id}/media/{relative_path:path}")
def project_media(project_id: str, relative_path: str):
    folder = project_folder(project_id); target = (folder / relative_path).resolve()
    if not target.is_relative_to(folder.resolve()) or not target.is_file(): raise HTTPException(404, "Không tìm thấy media")
    if target.suffix.lower() not in {".mp4", ".png", ".jpg", ".jpeg", ".webp", ".wav", ".json", ".blend", ".zip"}: raise HTTPException(415, "Không cho phép truy cập loại file này")
    return FileResponse(target)


@app.post("/api/v1/projects/{project_id}/open-folder")
def open_project_folder(project_id: str):
    folder = project_folder(project_id)
    if os.name != "nt": raise HTTPException(501, "Chỉ hỗ trợ Windows")
    os.startfile(folder)  # type: ignore[attr-defined]
    return {"opened": True}


if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="studio-ui")
else:
    @app.get("/")
    def frontend_missing():
        return JSONResponse({"error": "Frontend chưa build", "command": "cd frontend && npm install && npm run build"}, status_code=503)


def main() -> None:
    parser = argparse.ArgumentParser(); parser.add_argument("--port", type=int, default=8788); args = parser.parse_args()
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="info")


if __name__ == "__main__": main()

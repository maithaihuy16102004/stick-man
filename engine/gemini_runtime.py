"""Live Gemini capability discovery, model routing and bounded quality modes.

This module is global engine policy.  It contains no episode, country or story
names.  The API key is never persisted; only public model metadata and chosen
routing decisions are cached/reported.
"""
from __future__ import annotations

import json
import time
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from engine.gemini_asset_generator import _api_key


QualityMode = Literal["FAST", "BALANCED", "MAX_QUALITY"]
TaskRole = Literal["fast", "reasoning", "multimodal", "image"]


@dataclass(frozen=True)
class QualityBudget:
    mode: QualityMode
    director_candidates: int
    repair_passes: int
    review_fps: float
    max_gemini_requests: int
    max_elapsed_minutes: int


QUALITY_BUDGETS = {
    "FAST": QualityBudget("FAST", 1, 0, 1.0, 4, 8),
    "BALANCED": QualityBudget("BALANCED", 2, 1, 2.0, 8, 18),
    "MAX_QUALITY": QualityBudget("MAX_QUALITY", 3, 2, 4.0, 14, 35),
}


def normalize_quality_mode(value: str | None) -> QualityMode:
    text = str(value or "").strip().upper().replace(" ", "_")
    aliases = {
        "FAST_PREVIEW": "FAST", "FAST": "FAST",
        "BALANCED": "BALANCED", "HIGH_QUALITY": "MAX_QUALITY",
        "CINEMATIC_PRODUCTION": "MAX_QUALITY", "MAX_QUALITY": "MAX_QUALITY",
    }
    return aliases.get(text, "BALANCED")  # type: ignore[return-value]


class GeminiRuntime:
    def __init__(self, root: Path, *, cache_hours: int = 24):
        self.root = Path(root).resolve()
        self.cache_path = self.root / "cache" / "gemini_models.json"
        self.cache_hours = max(1, int(cache_hours))

    def discover_models(self, *, force: bool = False) -> list[dict]:
        if self.cache_path.is_file() and not force:
            age = time.time() - self.cache_path.stat().st_mtime
            if age < self.cache_hours * 3600:
                payload = json.loads(self.cache_path.read_text(encoding="utf-8"))
                if isinstance(payload.get("models"), list):
                    return payload["models"]
        key = _api_key()
        if not key:
            raise FileNotFoundError("GEMINI_API_KEY missing: capability discovery requires a real API key")
        request = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",
            headers={"x-goog-api-key": key},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
        models = []
        for item in payload.get("models", []):
            name = str(item.get("name", "")).removeprefix("models/")
            methods = list(item.get("supportedGenerationMethods") or [])
            if not name:
                continue
            models.append({
                "name": name,
                "display_name": item.get("displayName"),
                "description": item.get("description", ""),
                "methods": methods,
                "input_token_limit": item.get("inputTokenLimit"),
                "output_token_limit": item.get("outputTokenLimit"),
            })
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps({"schema": "vebay.gemini-model-cache.v1",
                                               "models": models}, ensure_ascii=False, indent=2),
                                   encoding="utf-8")
        return models

    @staticmethod
    def _eligible(models: list[dict]) -> list[dict]:
        return [item for item in models if "generateContent" in item.get("methods", [])
                and not any(tag in item["name"] for tag in
                            ("tts", "transcribe", "embedding", "robotics", "computer-use", "live"))]

    def route(self, role: TaskRole, mode: QualityMode, models: list[dict] | None = None) -> str:
        return self.route_candidates(role, mode, models)[0]

    def route_candidates(self, role: TaskRole, mode: QualityMode,
                         models: list[dict] | None = None) -> list[str]:
        """Return an ordered, capability-verified model failover chain.

        The Models endpoint proves availability, not latency.  Keeping a short
        explicit chain lets a production job escape an unresponsive alias
        without ever falling back to a fabricated/local director plan.
        """
        available = self._eligible(models or self.discover_models())
        if role == "image":
            compatible = [item for item in available if "image" in item["name"] or "imagen" in item["name"]]
        else:
            compatible = [item for item in available if "image" not in item["name"] and "imagen" not in item["name"]]
        available = compatible or available
        by_name = {item["name"]: item for item in available}
        if role == "image":
            preferences = ["gemini-3.1-flash-image", "gemini-3-pro-image",
                           "gemini-2.5-flash-image"]
        elif role == "fast":
            preferences = ["gemini-3.5-flash-lite", "gemini-flash-lite-latest",
                           "gemini-3.5-flash", "gemini-flash-latest"]
        elif mode == "MAX_QUALITY":
            preferences = ["gemini-pro-latest", "gemini-4-carbon",
                           "gemini-4-neon", "gemini-3.1-pro-preview", "gemini-3.8-flash"]
        else:
            preferences = ["gemini-3.5-flash-lite", "gemini-3.5-flash",
                           "gemini-flash-latest", "gemini-3.8-flash",
                           "gemini-2.5-flash"]
        routed = [name for name in preferences if name in by_name]
        routed.extend(item["name"] for item in available if item["name"] not in routed)
        if routed:
            return routed
        if not available:
            raise RuntimeError("Gemini API exposes no generateContent model usable by VEBAY")
        return [max(available, key=lambda item: int(item.get("output_token_limit") or 0))["name"]]

    def audit(self, episode: Path, mode: QualityMode) -> dict:
        models = self.discover_models()
        budget = QUALITY_BUDGETS[mode]
        routing = {role: self.route(role, mode, models)
                   for role in ("fast", "reasoning", "multimodal", "image")}
        routing_candidates = {role: self.route_candidates(role, mode, models)
                              for role in ("fast", "reasoning", "multimodal", "image")}
        record = {
            "schema": "vebay.gemini-capability-audit.v1",
            "quality_mode": mode,
            "budget": asdict(budget),
            "available_model_count": len(models),
            "routing": routing,
            "routing_candidates": routing_candidates,
            "verified_from_models_endpoint": ["model_availability", "generateContent", "token_limits"],
            "documented_not_key_verified": ["function_calling", "structured_output", "video_understanding",
                                             "youtube_url_input", "custom_video_fps", "implicit_caching"],
            "unverified": ["billing_tier", "remaining_quota", "per-tool-rate-limits",
                           "image_generation_entitlement"],
            "no_silent_downgrade": True,
        }
        target = Path(episode) / "ai" / "gemini_capability_audit.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        return record

"""Free-only OpenRouter capability routing for VEBAY's production path."""
from __future__ import annotations

import json
import time
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from engine.openrouter_client import MODELS_URL, api_key_ring

QualityMode = Literal["FAST", "BALANCED", "MAX_QUALITY"]
TaskRole = Literal["fast", "reasoning", "multimodal", "image"]


@dataclass(frozen=True)
class QualityBudget:
    mode: QualityMode
    director_candidates: int
    repair_passes: int
    review_fps: float
    max_gemini_requests: int  # Existing manifest field; provider is OpenRouter.
    max_elapsed_minutes: int


QUALITY_BUDGETS = {
    "FAST": QualityBudget("FAST", 1, 0, 1.0, 4, 8),
    "BALANCED": QualityBudget("BALANCED", 2, 1, 2.0, 8, 18),
    "MAX_QUALITY": QualityBudget("MAX_QUALITY", 3, 2, 4.0, 14, 35),
}


def normalize_quality_mode(value: str | None) -> QualityMode:
    text = str(value or "").strip().upper().replace(" ", "_")
    return {"FAST_PREVIEW": "FAST", "FAST": "FAST", "BALANCED": "BALANCED",
            "HIGH_QUALITY": "MAX_QUALITY", "CINEMATIC_PRODUCTION": "MAX_QUALITY",
            "MAX_QUALITY": "MAX_QUALITY"}.get(text, "BALANCED")  # type: ignore[return-value]


class GeminiRuntime:
    """Compatibility name; discoveries and inference use OpenRouter only."""

    def __init__(self, root: Path, *, cache_hours: int = 24):
        self.root = Path(root).resolve()
        self.cache_path = self.root / "cache" / "openrouter_free_models.json"
        self.cache_hours = max(1, int(cache_hours))

    def discover_models(self, *, force: bool = False) -> list[dict]:
        if self.cache_path.is_file() and not force:
            if time.time() - self.cache_path.stat().st_mtime < self.cache_hours * 3600:
                cached = json.loads(self.cache_path.read_text(encoding="utf-8"))
                if isinstance(cached.get("models"), list):
                    return cached["models"]
        keys = api_key_ring()
        if not keys:
            raise FileNotFoundError("OPENROUTER_KEY_REQUIRED: configure OPENROUTER_API_KEY")
        req = urllib.request.Request(MODELS_URL, headers={"Authorization": f"Bearer {keys[0]}"})
        with urllib.request.urlopen(req, timeout=30) as response:
            payload = json.load(response)
        models = []
        for item in payload.get("data", []):
            name = str(item.get("id") or "")
            pricing = item.get("pricing") or {}
            try:
                zero_cost = float(pricing.get("prompt", 1)) == 0 and float(pricing.get("completion", 1)) == 0
            except (TypeError, ValueError):
                zero_cost = False
            if not name.endswith(":free") or not zero_cost:
                continue
            architecture = item.get("architecture") or {}
            models.append({"name": name, "display_name": item.get("name") or name,
                           "description": item.get("description") or "",
                           "methods": ["chat_completions"],
                           "input_modalities": architecture.get("input_modalities") or ["text"],
                           "context_length": item.get("context_length") or 0})
        if not models:
            raise RuntimeError("OPENROUTER_KEY_REQUIRED: no verified zero-cost :free model available")
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps({"schema": "vebay.openrouter-free-model-cache.v1",
                                               "models": models}, ensure_ascii=False, indent=2),
                                   encoding="utf-8")
        return models

    def route(self, role: TaskRole, mode: QualityMode, models: list[dict] | None = None) -> str:
        return self.route_candidates(role, mode, models)[0]

    def route_candidates(self, role: TaskRole, mode: QualityMode,
                         models: list[dict] | None = None) -> list[str]:
        available = models if models is not None else self.discover_models()
        if role in ("multimodal", "image"):
            available = [item for item in available if "image" in item.get("input_modalities", [])]
            if not available:
                raise RuntimeError("OPENROUTER_KEY_REQUIRED: no free vision model available")
        available = sorted(available, key=lambda item: int(item.get("context_length") or 0), reverse=True)
        return ["openrouter/free"] + [item["name"] for item in available[:4]]

    def audit(self, episode: Path, mode: QualityMode) -> dict:
        models = self.discover_models()
        budget = QUALITY_BUDGETS[mode]
        candidates = {role: self.route_candidates(role, mode, models)
                      for role in ("fast", "reasoning", "multimodal", "image")}
        record = {"schema": "vebay.openrouter-capability-audit.v1", "provider": "openrouter",
                  "quality_mode": mode, "budget": asdict(budget),
                  "available_model_count": len(models),
                  "routing": {role: values[0] for role, values in candidates.items()},
                  "routing_candidates": candidates,
                  "verified_from_models_endpoint": ["model_availability", "zero_pricing", "input_modalities"],
                  "unverified": ["remaining_free_quota", "per-model-tool-support"],
                  "no_silent_downgrade": True}
        target = Path(episode) / "ai" / "openrouter_capability_audit.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        return record

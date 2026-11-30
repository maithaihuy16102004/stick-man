"""Allow-listed, read-only local tools exposed to Gemini Director.

No tool accepts a path from the model, runs arbitrary code or returns a fake
SUCCESS.  Results are measured from the repository/episode and recorded in the
Director trace.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Callable


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class DirectorToolRegistry:
    def __init__(self, root: Path, episode: Path, capabilities: set[str]):
        self.root = Path(root).resolve()
        self.episode = Path(episode).resolve()
        if not self.episode.is_relative_to((self.root / "episodes").resolve()):
            raise ValueError("Gemini tools are confined to an episode inside repository/episodes")
        self.capabilities = sorted(capabilities)
        self.calls: list[dict[str, Any]] = []

    @property
    def declarations(self) -> list[dict[str, Any]]:
        return [{
            "name": "inspect_production_context",
            "description": ("Inspect real VEBAY engine capabilities, local Vary benchmark evidence, "
                            "or current episode assets before designing the edit."),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "focus": {"type": "STRING", "enum": ["engine", "reference", "assets"]},
                },
                "required": ["focus"],
            },
        }]

    def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
            "inspect_production_context": self._inspect_production_context,
        }
        if name not in handlers:
            raise ValueError(f"Gemini requested unregistered tool: {name}")
        result = handlers[name](arguments)
        self.calls.append({"name": name, "arguments": arguments, "result": result})
        return result

    def _inspect_production_context(self, arguments: dict[str, Any]) -> dict[str, Any]:
        focus = str(arguments.get("focus", ""))
        if focus == "engine":
            return {
                "camera": [item for item in self.capabilities if item in
                           {"earth_reveal", "fly_to", "pan", "push_in", "pull_back", "hold", "match_cut"}],
                "graphics": [item for item in self.capabilities if item not in
                             {"earth_reveal", "fly_to", "pan", "push_in", "pull_back", "hold", "match_cut"}],
                "renderer": "NASA satellite/globe + 2D/2.5D editorial graphics",
                "unsupported_policy": "never replace an unsupported capability with generic zoom/fade",
            }
        if focus == "reference":
            folder = self.root / "output" / "reference_research" / "varykhampha"
            rows = []
            for path in sorted(folder.glob("*")):
                if path.is_file() and path.suffix.lower() in {".mp4", ".jpg", ".png"}:
                    rows.append({"name": path.name, "bytes": path.stat().st_size,
                                 "sha256": _sha(path)})
            return {"benchmark": "Vary Kham Pha", "local_evidence": rows,
                    "copyright_policy": "learn motion grammar only; do not copy frames/audio/branding"}
        if focus == "assets":
            folder = self.episode / "assets"
            rows = []
            for path in sorted(folder.rglob("*")) if folder.is_dir() else []:
                if path.is_file():
                    rows.append({"path": path.relative_to(self.episode).as_posix(),
                                 "bytes": path.stat().st_size, "sha256": _sha(path)})
            return {"episode_assets": rows[:200], "truncated": len(rows) > 200}
        raise ValueError("inspect_production_context.focus must be engine, reference, or assets")

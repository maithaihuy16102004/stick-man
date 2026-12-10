"""@editornhieuchuyen visual style, licensed media crawler, and documentary video engine."""
from __future__ import annotations

__all__ = ["build_editor_nhieuchuyen_episode"]


def __getattr__(name: str):
    if name == "build_editor_nhieuchuyen_episode":
        from .renderer import build_editor_nhieuchuyen_episode

        return build_editor_nhieuchuyen_episode
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

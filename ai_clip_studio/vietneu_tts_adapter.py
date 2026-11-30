"""Compatibility import for the production VieNeu-TTS provider.

The former tone-based demo was removed: callers now receive actual spoken WAV
or an exact dependency/model error.
"""
from engine.vieneu_provider import (  # noqa: F401
    DEFAULT_MODE,
    DEFAULT_VOICE,
    VieNeuError,
    list_voices,
    package_status,
    synthesize,
    synthesize_episode,
)

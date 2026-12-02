"""Voice synthesis system for All in One Film.

Provides offline text-to-speech via Kokoro-82M ONNX (primary quality) and
Windows SAPI (fallback), with voice registry, style presets, caching, and
sentence-level timing for scene synchronization.
"""

from .providers.kokoro import KokoroTTSProvider
from .providers.sapi import SapiTTSProvider
from .registry import VoiceRegistry
from .synthesizer import TTSSynthesizer
from .types import (
    DEFAULT_NARRATOR_VOICE_ID,
    SpeakingStyle,
    SynthesisRequest,
    SynthesisResult,
    VoiceEntry,
    VoiceStylePreset,
    VOICE_STYLE_PRESETS,
)

__all__ = [
    "KokoroTTSProvider",
    "SapiTTSProvider",
    "VoiceRegistry",
    "TTSSynthesizer",
    "VoiceEntry",
    "VoiceStylePreset",
    "SynthesisRequest",
    "SynthesisResult",
    "DEFAULT_NARRATOR_VOICE_ID",
    "VOICE_STYLE_PRESETS",
    "SpeakingStyle",
]

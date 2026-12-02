"""Voice registry for AIOF TTS system.

Manages the catalog of available voices, provider instantiation, voice
selection, and automatic compatible voice selection.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .providers.kokoro import KokoroTTSProvider
from .providers.sapi import SapiTTSProvider
from .types import DEFAULT_VOICES, DEFAULT_NARRATOR_VOICE_ID, VoiceEntry

PROVIDER_CLASSES = {
    "kokoro": KokoroTTSProvider,
    "sapi": SapiTTSProvider,
}


class VoiceRegistry:
    """Registry of available TTS voices and their providers."""

    def __init__(self, voices: list[VoiceEntry] | None = None) -> None:
        self._voices: dict[str, VoiceEntry] = {}
        self._providers: dict[str, Any] = {}
        self._default_narrator = DEFAULT_NARRATOR_VOICE_ID
        for voice in voices or DEFAULT_VOICES:
            self._voices[voice.voice_id] = voice

    # -- queries ----------------------------------------------------------

    def __len__(self) -> int:
        return len(self._voices)

    def __iter__(self):
        return iter(self._voices.values())

    def get(self, voice_id: str) -> VoiceEntry:
        """Get a voice entry by ID."""
        if voice_id not in self._voices:
            raise KeyError(f"Unknown voice {voice_id!r}. Use `aiof voice list` to see available voices.")
        return self._voices[voice_id]

    def get_provider(self, voice_id: str) -> Any:
        """Get (or create) a TTS provider for the given voice ID."""
        voice = self.get(voice_id)
        if voice_id in self._providers:
            return self._providers[voice_id]
        provider_cls = PROVIDER_CLASSES.get(voice.engine)
        if provider_cls is None:
            raise ValueError(f"No provider class for engine {voice.engine}")
        provider = provider_cls(voice)
        self._providers[voice_id] = provider
        return provider

    def available_voices(self) -> list[VoiceEntry]:
        """Return voices whose providers are available right now."""
        return [v for v in self._voices.values() if v.available]

    def voices_by_engine(self, engine: str) -> list[VoiceEntry]:
        """Return all voices for a given engine."""
        return [v for v in self._voices.values() if v.engine == engine]

    def voices_by_type(self, voice_type: str) -> list[VoiceEntry]:
        """Return all voices of a given type (male/female/neutral)."""
        return [v for v in self._voices.values() if v.voice_type == voice_type]

    def default_narrator(self) -> VoiceEntry:
        """Return the default narrator voice."""
        return self.get(self._default_narrator)

    def set_default_narrator(self, voice_id: str) -> None:
        """Set the default narrator voice."""
        self.get(voice_id)  # validate
        self._default_narrator = voice_id

    def auto_select(
        self,
        *,
        voice_type: str | None = None,
        engine: str | None = None,
        language: str = "en-us",
        style: str | None = None,
    ) -> VoiceEntry:
        """Automatically select a compatible available voice.

        Selection criteria:
        1. Must be available right now
        2. Match voice_type if specified
        3. Match engine if specified
        4. Prefer Kokoro over SAPI (higher quality)
        5. Prefer the style-compatible voice
        """
        candidates = self.available_voices()

        if engine:
            candidates = [v for v in candidates if v.engine == engine]
        if voice_type:
            candidates = [v for v in candidates if v.voice_type == voice_type]
        if language:
            candidates = [v for v in candidates if v.language == language]

        if not candidates:
            raise RuntimeError(
                "No available TTS voices matching the requested criteria. "
                "Install Kokoro-82M ONNX or ensure Windows SAPI voices are present."
            )

        # Prefer Kokoro (neural quality) over SAPI
        kokoro = [v for v in candidates if v.engine == "kokoro"]
        if kokoro:
            candidates = kokoro

        # If style specified, prefer a voice that supports it (all our voices support all styles)
        if style:
            style_candidates = [v for v in candidates if style in v.supported_styles]
            if style_candidates:
                candidates = style_candidates

        # Return the first candidate (default narrator preferred if available)
        for v in candidates:
            if v.voice_id == self._default_narrator:
                return v
        return candidates[0]

    # -- stats ------------------------------------------------------------

    def stats(self) -> dict[str, Any]:
        available = self.available_voices()
        engines: dict[str, int] = {}
        types: dict[str, int] = {}
        for v in self._voices.values():
            engines[v.engine] = engines.get(v.engine, 0) + 1
            types[v.voice_type] = types.get(v.voice_type, 0) + 1
        return {
            "total": len(self._voices),
            "available": len(available),
            "engines": engines,
            "types": types,
            "default_narrator": self._default_narrator,
        }

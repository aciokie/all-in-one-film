"""Main TTS synthesizer with caching, chunking, and voice management.

Handles long-script chunking, audio caching to avoid regenerating identical
narration, and sentence-level timing for scene synchronization.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .providers.kokoro import KOKORO_SAMPLE_RATE
from .registry import VoiceRegistry
from .types import (
    DEFAULT_NARRATOR_VOICE_ID,
    SpeakingStyle,
    SynthesisRequest,
    SynthesisResult,
    VoiceEntry,
    VoiceStylePreset,
    VOICE_STYLE_PRESETS,
)

# Cache directory for synthesized narration
CACHE_DIR_NAME = ".aiof-voice-cache"

# Sentence-splitting regex: split on sentence boundaries
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


class TTSSynthesizer:
    """High-level TTS synthesizer with caching and chunking."""

    def __init__(
        self,
        *,
        registry: VoiceRegistry | None = None,
        cache_dir: Path | None = None,
    ) -> None:
        self.registry = registry or VoiceRegistry()
        self.cache_dir = cache_dir or self._default_cache_dir()
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # -- public API -------------------------------------------------------

    def synthesize(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        style: SpeakingStyle = "documentary",
        speed: float | None = None,
        use_cache: bool = True,
        output_path: Path | None = None,
    ) -> SynthesisResult:
        """Synthesize speech from text.

        If ``use_cache`` is True and a cached version exists for the exact
        text+voice+style+speed combination, the cached file is returned
        without re-synthesizing.

        Long texts are automatically split into sentences and synthesized
        separately, then concatenated.
        """
        voice_id = voice_id or DEFAULT_NARRATOR_VOICE_ID
        voice = self.registry.get(voice_id)
        provider = self.registry.get_provider(voice_id)
        if output_path is not None:
            output_path = Path(output_path)

        # Check cache
        if use_cache:
            cache_key = self._cache_key(text, voice_id, style, speed)
            cached_path = self.cache_dir / f"{cache_key}.wav"
            if cached_path.is_file():
                meta_path = self.cache_dir / f"{cache_key}.json"
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                import numpy as np
                import soundfile as sf

                audio, sr = sf.read(str(cached_path))
                duration = len(audio) / sr
                return SynthesisResult(
                    audio_path=str(cached_path),
                    sample_rate=sr,
                    duration_seconds=duration,
                    voice_id=voice_id,
                    engine=voice.engine,
                    text=text,
                    style=style,
                    source_text=text,
                    cached=True,
                )

        # Synthesize (with chunking for long texts)
        result = self._synthesize_chunked(
            text, voice, provider, style, speed, output_path
        )

        # Save to cache
        if use_cache:
            cache_key = self._cache_key(text, voice_id, style, speed)
            cache_wav = self.cache_dir / f"{cache_key}.wav"
            cache_meta = self.cache_dir / f"{cache_key}.json"
            import shutil

            shutil.copy2(result.audio_path, cache_wav)
            cache_meta.write_text(
                json.dumps(
                    {
                        "text": text,
                        "voice_id": voice_id,
                        "style": style,
                        "speed": speed,
                        "duration": result.duration_seconds,
                        "engine": voice.engine,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

        return result

    def synthesize_to_file(
        self,
        text: str,
        output_path: Path,
        *,
        voice_id: str | None = None,
        style: SpeakingStyle = "documentary",
        speed: float | None = None,
        use_cache: bool = True,
    ) -> SynthesisResult:
        """Synthesize speech and write directly to ``output_path``."""
        return self.synthesize(
            text,
            voice_id=voice_id,
            style=style,
            speed=speed,
            use_cache=use_cache,
            output_path=output_path,
        )

    def segment_timing(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        style: SpeakingStyle = "documentary",
        speed: float | None = None,
    ) -> list[dict[str, Any]]:
        """Calculate sentence-level timing for scene synchronization.

        Returns a list of segments with start/end times and text, suitable
        for synchronizing narration with video scenes and generating subtitles.
        """
        voice_id = voice_id or DEFAULT_NARRATOR_VOICE_ID
        style_preset = VOICE_STYLE_PRESETS[style]
        effective_speed = speed if speed is not None else style_preset.speed

        sentences = self._split_sentences(text)
        segments: list[dict[str, Any]] = []
        current_time = 0.0

        for sentence in sentences:
            if not sentence.strip():
                continue
            # Synthesize to get duration (use cache if available)
            result = self.synthesize(
                sentence,
                voice_id=voice_id,
                style=style,
                speed=effective_speed,
                use_cache=True,
            )
            duration = result.duration_seconds
            segments.append(
                {
                    "text": sentence.strip(),
                    "start": round(current_time, 3),
                    "end": round(current_time + duration, 3),
                    "duration": round(duration, 3),
                    "voice_id": voice_id,
                    "style": style,
                    "audio_path": result.audio_path,
                }
            )
            current_time += duration

        return segments

    # -- internals --------------------------------------------------------

    def _synthesize_chunked(
        self,
        text: str,
        voice: VoiceEntry,
        provider: Any,
        style: SpeakingStyle,
        speed: float | None,
        output_path: Path | None,
    ) -> SynthesisResult:
        """Synthesize text, chunking into sentences if long."""
        sentences = self._split_sentences(text)

        if len(sentences) <= 1:
            # Single segment - synthesize directly
            request = SynthesisRequest(
                text=text, voice_id=voice.voice_id, style=style, speed=speed
            )
            out = output_path or self._temp_path()
            return provider.synthesize(request, out)

        # Multiple segments - synthesize each and concatenate
        import numpy as np
        import soundfile as sf

        audio_parts: list[np.ndarray] = []
        sample_rate = None
        total_duration = 0.0

        for sentence in sentences:
            if not sentence.strip():
                continue
            request = SynthesisRequest(
                text=sentence,
                voice_id=voice.voice_id,
                style=style,
                speed=speed,
            )
            out = self._temp_path()
            result = provider.synthesize(request, out)
            audio, sr = sf.read(result.audio_path)
            if sample_rate is None:
                sample_rate = sr
            elif sr != sample_rate:
                # Resample to match
                ratio = sr / sample_rate
                new_length = int(len(audio) / ratio)
                indices = np.linspace(0, len(audio) - 1, new_length)
                audio = np.interp(indices, np.arange(len(audio)), audio)
            audio_parts.append(audio)
            total_duration += result.duration_seconds

        if not audio_parts:
            raise ValueError("No text to synthesize")

        combined = np.concatenate(audio_parts)
        out = output_path or self._temp_path()
        out.parent.mkdir(parents=True, exist_ok=True)
        provider._write_audio(combined, out, sample_rate)

        return SynthesisResult(
            audio_path=str(out),
            sample_rate=sample_rate,
            duration_seconds=total_duration,
            voice_id=voice.voice_id,
            engine=voice.engine,
            text=text,
            style=style,
            source_text=text,
            cached=False,
        )

    def _split_sentences(self, text: str) -> list[str]:
        """Split text into sentences for chunking."""
        # Clean up the text first
        text = text.strip()
        if not text:
            return []

        # Split on sentence boundaries
        parts = _SENTENCE_SPLIT.split(text)
        # Rejoin very short fragments (less than 3 words) with the previous
        result: list[str] = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if result and len(part.split()) < 3:
                result[-1] = result[-1] + " " + part
            else:
                result.append(part)
        return result

    def _cache_key(self, text: str, voice_id: str, style: str, speed: float | None) -> str:
        """Generate a cache key for a synthesis request."""
        h = hashlib.sha256()
        h.update(text.encode("utf-8"))
        h.update(voice_id.encode("utf-8"))
        h.update(style.encode("utf-8"))
        h.update(str(speed).encode("utf-8"))
        return h.hexdigest()[:16]

    def _temp_path(self) -> Path:
        """Generate a temporary output path."""
        import tempfile

        return Path(tempfile.mkdtemp()) / "narration.wav"

    def _default_cache_dir(self) -> Path:
        """Return the default voice cache directory."""
        from ..paths import REPO_ROOT

        return REPO_ROOT / CACHE_DIR_NAME

    def clear_cache(self) -> int:
        """Clear all cached synthesis files. Returns count of files removed."""
        count = 0
        if self.cache_dir.is_dir():
            for f in self.cache_dir.iterdir():
                if f.is_file():
                    f.unlink()
                    count += 1
        return count

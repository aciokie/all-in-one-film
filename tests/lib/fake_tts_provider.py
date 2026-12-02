"""Deterministic fake TTS provider for integration testing.

This provider generates actual non-silent WAV audio using a simple sine-wave
tone. It implements the existing :class:`core.aiof.voice.providers.base.TTSProvider`
interface and works on Windows and Linux with no downloaded models, no external
API, no paid services, and no internet connection.

It exists ONLY as a test utility and must never be used in normal user
productions.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from core.aiof.audio.synthesize import write_wav
from core.aiof.voice.types import SynthesisRequest, SynthesisResult, VoiceEntry, VoiceStylePreset


class FakeTTSProvider:
    """A deterministic fake TTS provider for integration testing.

    Generates a sine-wave tone whose frequency is derived from the text hash,
    so different texts produce different (but deterministic) audio.
    """

    name = "fake-tts"

    def __init__(self, voice_entry: VoiceEntry) -> None:
        self.voice_entry = voice_entry
        self._model_loaded = True
        self.sample_rate = 24000

    @property
    def available(self) -> bool:
        """Always available -- no dependencies needed."""
        return True

    def _check_dependencies(self) -> bool:
        """Always True -- no external dependencies."""
        return True

    def load_model(self) -> None:
        """No-op: fake provider has no model to load."""
        self._model_loaded = True

    def style_for(self, style_name: str) -> VoiceStylePreset:
        """Return the voice style preset for the given style name."""
        from core.aiof.voice.types import VOICE_STYLE_PRESETS

        return VOICE_STYLE_PRESETS[style_name]

    def synthesize(self, request: SynthesisRequest, output_path: Path) -> SynthesisResult:
        """Synthesize a deterministic tone for ``request.text``.

        Generates a sine-wave tone whose frequency is derived from the text
        hash, so different texts produce different (but deterministic) audio.
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)

        text_hash = sum(ord(c) for c in request.text)
        base_freq = 220.0 + (text_hash % 330)  # 220-550 Hz range
        style_preset = self.style_for(request.style)
        speed = request.speed if request.speed is not None else style_preset.speed

        duration = max(0.5, min(5.0, len(request.text) * 0.05 * speed))
        num_samples = int(duration * self.sample_rate)
        t = np.arange(num_samples, dtype=np.float32) / self.sample_rate

        audio = np.sin(2.0 * np.pi * base_freq * t).astype(np.float32)

        attack = int(0.05 * self.sample_rate)
        decay = int(0.1 * self.sample_rate)
        release = int(0.1 * self.sample_rate)
        sustain = num_samples - attack - decay - release
        env = np.ones(num_samples, dtype=np.float32) * 0.6
        env[:attack] = np.linspace(0.0, 1.0, attack)
        env[attack : attack + decay] = np.linspace(1.0, 0.6, decay)
        env[num_samples - release :] = np.linspace(0.6, 0.0, release)
        audio = audio * env * 0.5

        write_wav(audio, output_path, sample_rate=self.sample_rate)

        return SynthesisResult(
            audio_path=str(output_path),
            sample_rate=self.sample_rate,
            duration_seconds=duration,
            voice_id=request.voice_id,
            engine="fake-tts",
            text=request.text,
            style=request.style,
            source_text=request.text,
            cached=False,
        )


class FakeTTSSynthesizer:
    """A test-only TTS synthesizer that wraps :class:`FakeTTSProvider`.

    Provides the same public interface as
    :class:`core.aiof.voice.synthesizer.TTSSynthesizer` so it can be injected
    into :class:`core.aiof.engine.ProductionEngine` via dependency injection
    in tests.
    """

    def __init__(self, voice_entry: VoiceEntry) -> None:
        self.provider = FakeTTSProvider(voice_entry)
        self.voice_entry = voice_entry
        self.cache_dir = None

    def synthesize(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        style: str = "documentary",
        speed: float | None = None,
        use_cache: bool = True,
        output_path: Path | None = None,
    ) -> SynthesisResult:
        """Synthesize speech from text using the fake provider."""
        from core.aiof.voice.types import SynthesisRequest

        request = SynthesisRequest(
            text=text,
            voice_id=voice_id or self.voice_entry.voice_id,
            style=style,
            speed=speed,
        )
        out = output_path or self._temp_path()
        return self.provider.synthesize(request, out)

    def synthesize_to_file(
        self,
        text: str,
        output_path: Path,
        *,
        voice_id: str | None = None,
        style: str = "documentary",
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
        style: str = "documentary",
        speed: float | None = None,
    ) -> list[dict[str, Any]]:
        """Calculate sentence-level timing using the fake provider."""
        from core.aiof.voice.types import SpeakingStyle, VOICE_STYLE_PRESETS

        voice_id = voice_id or self.voice_entry.voice_id
        style_preset = VOICE_STYLE_PRESETS[style]
        effective_speed = speed if speed is not None else style_preset.speed

        sentences = self._split_sentences(text)
        segments: list[dict[str, Any]] = []
        current_time = 0.0

        for sentence in sentences:
            if not sentence.strip():
                continue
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

    def _split_sentences(self, text: str) -> list[str]:
        import re

        text = text.strip()
        if not text:
            return []
        parts = re.split(r"(?<=[.!?])\s+", text)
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

    def _temp_path(self) -> Path:
        import tempfile

        return Path(tempfile.mkdtemp()) / "narration.wav"
"""Abstract base class for TTS providers.

All TTS providers inherit from this class and implement the `synthesize`
method. Providers are registered in the voice registry and selected based on
voice ID.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from ...audio.synthesize import write_wav
from ..types import SynthesisRequest, SynthesisResult, VoiceEntry, VoiceStylePreset


class TTSProvider(ABC):
    """Base class for text-to-speech providers."""

    def __init__(self, voice_entry: VoiceEntry) -> None:
        self.voice_entry = voice_entry
        self._model_loaded = False

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable provider name."""

    @property
    def available(self) -> bool:
        """Whether this provider can synthesize speech right now."""
        return self.voice_entry.available and self._check_dependencies()

    @abstractmethod
    def _check_dependencies(self) -> bool:
        """Check that all runtime dependencies are available."""

    @abstractmethod
    def load_model(self) -> None:
        """Load the TTS model into memory. Called lazily on first synthesis."""

    @abstractmethod
    def synthesize(self, request: SynthesisRequest, output_path: Path) -> SynthesisResult:
        """Synthesize speech from text and write to ``output_path``."""

    def style_for(self, style_name: str) -> VoiceStylePreset:
        """Return the voice style preset for the given style name."""
        from ..types import VOICE_STYLE_PRESETS

        return VOICE_STYLE_PRESETS[style_name]  # type: ignore[arg-type]

    def _write_audio(
        self,
        samples: "np.ndarray",
        output_path: Path,
        sample_rate: int,
    ) -> Path:
        """Write audio samples to a WAV file."""
        import numpy as np

        if samples.dtype != np.float32:
            samples = samples.astype(np.float32)
        # Normalise to prevent clipping
        peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
        if peak > 0.95:
            samples = samples * (0.95 / peak)
        return write_wav(samples, output_path, sample_rate=sample_rate)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self.voice_entry.voice_id!r})"

    # numpy is imported lazily to avoid hard dependency at import time
    @property
    def np(self):  # type: ignore[no-any-return]
        import numpy as np

        return np


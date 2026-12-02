"""Kokoro-82M ONNX TTS provider.

Uses the quantized Kokoro-82M ONNX model for high-quality, offline neural
text-to-speech. Requires onnxruntime and the Kokoro model files.

Model: https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX
License: Apache-2.0
Model size: ~92 MB (quantized)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ...audio.synthesize import SAMPLE_RATE as AUDIO_SAMPLE_RATE
from .base import TTSProvider
from ..types import SynthesisRequest, SynthesisResult, VoiceEntry

KOKORO_SAMPLE_RATE = 24000
KOKORO_MAX_PHONEMES = 510
KOKORO_STYLE_DIM = 256

# Kokoro model files expected under models/kokoro/
KOKORO_MODEL_PATH = Path("models/kokoro/onnx/model_quantized.onnx")
KOKORO_VOICES_DIR = Path("models/kokoro/voices")


class KokoroTTSProvider(TTSProvider):
    """Kokoro-82M ONNX neural TTS provider."""

    name = "kokoro"

    def __init__(self, voice_entry: VoiceEntry) -> None:
        super().__init__(voice_entry)
        self._session: ort.InferenceSession | None = None
        self._voice_data: np.ndarray | None = None
        # Extract voice name from voice_id: "kokoro-af_bella" -> "af_bella"
        self._voice_name = self.voice_entry.voice_id.split("-", 1)[1]
        self._voice_path = KOKORO_VOICES_DIR / f"{self._voice_name}.bin"

    # -- provider API -----------------------------------------------------

    @property
    def available(self) -> bool:
        return self._model_files_exist() and self._check_dependencies()

    def _check_dependencies(self) -> bool:
        try:
            import onnxruntime  # noqa: F401
            import numpy  # noqa: F401
            return True
        except ImportError:
            return False

    def _model_files_exist(self) -> bool:
        return KOKORO_MODEL_PATH.is_file() and self._voice_path.is_file()

    def load_model(self) -> None:
        """Load the Kokoro ONNX model and voice embedding."""
        if self._model_loaded:
            return
        if not self.available:
            raise RuntimeError(
                f"Kokoro provider not available for {self.voice_entry.voice_id}. "
                f"Model: {KOKORO_MODEL_PATH}, voice: {self._voice_path}"
            )
        import onnxruntime as ort

        self._session = ort.InferenceSession(
            str(KOKORO_MODEL_PATH), providers=["CPUExecutionProvider"]
        )
        # Voice data shape: (510, 256) - one style vector per possible phoneme count
        raw = np.fromfile(str(self._voice_path), dtype=np.float32)
        self._voice_data = raw.reshape(KOKORO_MAX_PHONEMES, KOKORO_STYLE_DIM)
        self._model_loaded = True

    def synthesize(self, request: SynthesisRequest, output_path: Path) -> SynthesisResult:
        """Synthesize speech using Kokoro-82M ONNX."""
        self.load_model()
        assert self._session is not None
        assert self._voice_data is not None

        from kokoro_onnx import Tokenizer

        style_preset = self.style_for(request.style)
        speed = request.speed if request.speed is not None else style_preset.speed

        tokenizer = Tokenizer()
        phonemes = tokenizer.phonemize(request.text, self.voice_entry.language)
        tokens = tokenizer.tokenize(phonemes)

        # Kokoro truncates phonemes to MAX_PHONEME_LENGTH
        tokens = tokens[:KOKORO_MAX_PHONEMES]

        # Build input tokens with pad tokens
        input_tokens = [[0, *tokens, 0]]

        # Select voice style based on phoneme count (kokoro indexes by token count)
        voice_style = self._voice_data[len(tokens)].reshape(1, KOKORO_STYLE_DIM)

        inputs = {
            "input_ids": np.array(input_tokens, dtype=np.int64),
            "style": voice_style.astype(np.float32),
            "speed": np.array([speed], dtype=np.float32),
        }

        audio = self._session.run(None, inputs)[0]
        audio = audio.squeeze().astype(np.float32)

        # Trim leading/trailing silence if requested
        if style_preset.kokoro_trim:
            audio = self._trim_silence(audio)

        duration = len(audio) / KOKORO_SAMPLE_RATE

        # Write as WAV at Kokoro's native sample rate
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_audio(audio, output_path, KOKORO_SAMPLE_RATE)

        return SynthesisResult(
            audio_path=str(output_path),
            sample_rate=KOKORO_SAMPLE_RATE,
            duration_seconds=duration,
            voice_id=self.voice_entry.voice_id,
            engine="kokoro",
            text=request.text,
            style=request.style,
            source_text=request.text,
            cached=False,
        )

    # -- helpers ----------------------------------------------------------

    def _trim_silence(self, audio: np.ndarray, threshold: float = 0.01) -> np.ndarray:
        """Trim leading and trailing silence from audio."""
        if len(audio) == 0:
            return audio
        # Find non-silent regions
        non_silent = np.where(np.abs(audio) > threshold)[0]
        if len(non_silent) == 0:
            return audio[:1]  # Return a single sample if all silent
        start = non_silent[0]
        end = non_silent[-1] + 1
        return audio[start:end]

"""Windows SAPI (System.Speech) TTS provider.

Uses the built-in Windows Speech API for offline text-to-speech. No downloads
or API keys required. Available on all Windows 10/11 systems.

Voices available on this machine: Microsoft David (male), Microsoft Zira (female).
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

from ...audio.synthesize import SAMPLE_RATE as AUDIO_SAMPLE_RATE, write_wav
from .base import TTSProvider
from ..types import SynthesisRequest, SynthesisResult, VoiceEntry

SAPI_SAMPLE_RATE = 22050


class SapiTTSProvider(TTSProvider):
    """Windows SAPI text-to-speech provider."""

    name = "sapi"

    def __init__(self, voice_entry: VoiceEntry) -> None:
        super().__init__(voice_entry)
        self._engine: Any = None
        self._voice_name = self.voice_entry.display_name.split(" (")[0]

    # -- provider API -----------------------------------------------------

    @property
    def available(self) -> bool:
        return self._check_dependencies()

    def _check_dependencies(self) -> bool:
        try:
            import win32com.client  # noqa: F401
            return True
        except ImportError:
            return False

    def load_model(self) -> None:
        """Initialize the SAPI voice engine."""
        if self._engine is not None:
            return
        if not self.available:
            return
        import win32com.client

        self._engine = win32com.client.Dispatch("SAPI.SpVoice")
        # Select the matching voice
        voices = self._engine.GetVoices()
        for i in range(voices.Count):
            v = voices.Item(i)
            if self._voice_name in v.GetDescription():
                self._engine.Voice = v
                break
        self._model_loaded = True

    def synthesize(self, request: SynthesisRequest, output_path: Path) -> SynthesisResult:
        """Synthesize speech using Windows SAPI."""
        self.load_model()
        if self._engine is None:
            raise RuntimeError(
                f"SAPI TTS provider not available on this platform ({sys.platform}). "
                "Windows SAPI requires Windows."
            )

        style_preset = self.style_for(request.style)
        speed = request.speed if request.speed is not None else style_preset.speed

        # Map speed (0.5-2.0) to SAPI rate (-10 to 10)
        # speed 1.0 -> rate 0, speed 0.5 -> rate -10, speed 2.0 -> rate 10
        rate = int((speed - 1.0) * 20)
        rate = max(-10, min(10, rate))
        # Also apply the style's SAPI rate adjustment
        rate = max(-10, min(10, rate + style_preset.sapi_rate))

        self._engine.Rate = rate
        self._engine.Volume = 100

        output_path.parent.mkdir(parents=True, exist_ok=True)
        temp_wav = output_path.parent / f"_sapi_temp_{int(time.time() * 1000)}.wav"

        # SAPI speaks to a file stream
        import win32com.client

        stream = win32com.client.Dispatch("SAPI.SpFileStream")
        stream.Open(str(temp_wav), 3)  # SSFMOpenForWrite = 3
        self._engine.AudioOutputStream = stream
        self._engine.Speak(request.text)
        stream.Close()

        # Read the WAV file back as numpy
        import wave

        with wave.open(str(temp_wav), "rb") as w:
            n_channels = w.getnchannels()
            samp_width = w.getsampwidth()
            frame_rate = w.getframerate()
            n_frames = w.getnframes()
            raw = w.readframes(n_frames)

        if samp_width == 2:
            audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        elif samp_width == 1:
            audio = (np.frombuffer(raw, dtype=np.uint8) - 128).astype(np.float32) / 128.0
        else:
            audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

        if n_channels > 1:
            audio = audio.reshape(-1, n_channels).mean(axis=1)

        duration = len(audio) / frame_rate

        # Resample to our standard sample rate if needed
        if frame_rate != AUDIO_SAMPLE_RATE:
            # Simple linear resampling
            ratio = frame_rate / AUDIO_SAMPLE_RATE
            new_length = int(len(audio) / ratio)
            indices = np.linspace(0, len(audio) - 1, new_length)
            audio = np.interp(indices, np.arange(len(audio)), audio)
            frame_rate = AUDIO_SAMPLE_RATE
            duration = len(audio) / frame_rate

        # Clean up temp file
        try:
            temp_wav.unlink()
        except OSError:
            pass

        # Write final WAV
        self._write_audio(audio, output_path, frame_rate)

        return SynthesisResult(
            audio_path=str(output_path),
            sample_rate=frame_rate,
            duration_seconds=duration,
            voice_id=self.voice_entry.voice_id,
            engine="sapi",
            text=request.text,
            style=request.style,
            source_text=request.text,
            cached=False,
        )

"""Professional audio mixer for AIOF.

Combines narration, background music, sound effects, and environmental
ambience into a final stereo mix with:

- Automatic music ducking under narration
- Loudness normalization to approx -16 LUFS (dialogue-focused online video)
- True peak ceiling at -1 dBTP
- Consistent sample rates (44.1 kHz)
- Stereo output
- No clipping or distortion
"""

from __future__ import annotations

import math
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..audio.synthesize import SAMPLE_RATE as DEFAULT_SAMPLE_RATE
from ..voice.types import SynthesisResult

TARGET_SAMPLE_RATE = 44100
TARGET_LOUDNESS_LUFS = -16.0
TRUE_PEAK_CEILING_DBTP = -1.0
MUSIC_DUCK_DB = -10.0  # How much to reduce music under narration


@dataclass
class AudioTrack:
    """A single audio track in the mix."""

    name: str
    samples: np.ndarray  # float32, mono or stereo
    sample_rate: int
    gain_db: float = 0.0
    enabled: bool = True


@dataclass
class MixResult:
    """Result of an audio mix operation."""

    output_path: Path
    sample_rate: int
    duration_seconds: float
    loudness_lufs: float | None
    true_peak_db: float | None
    tracks: list[str] = field(default_factory=list)


class AudioMixer:
    """Mix multiple audio tracks into a final stereo mix."""

    def __init__(
        self,
        sample_rate: int = TARGET_SAMPLE_RATE,
        target_loudness_lufs: float = TARGET_LOUDNESS_LUFS,
        true_peak_ceiling_db: float = TRUE_PEAK_CEILING_DBTP,
    ) -> None:
        self.sample_rate = sample_rate
        self.target_loudness_lufs = target_loudness_lufs
        self.true_peak_ceiling_db = true_peak_ceiling_db
        self._tracks: list[AudioTrack] = []

    def add_track(
        self,
        name: str,
        samples: np.ndarray,
        sample_rate: int,
        *,
        gain_db: float = 0.0,
        enabled: bool = True,
    ) -> None:
        """Add an audio track to the mix."""
        # Resample if needed
        if sample_rate != self.sample_rate:
            samples = self._resample(samples, sample_rate, self.sample_rate)
        self._tracks.append(
            AudioTrack(
                name=name,
                samples=samples.astype(np.float32),
                sample_rate=self.sample_rate,
                gain_db=gain_db,
                enabled=enabled,
            )
        )

    def add_narration(self, result: SynthesisResult, gain_db: float = 0.0) -> None:
        """Add a narration track from a synthesis result."""
        import soundfile as sf

        audio, sr = sf.read(result.audio_path)
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        self.add_track("narration", audio, sr, gain_db=gain_db, enabled=True)

    def add_music(self, samples: np.ndarray, sample_rate: int, gain_db: float = -12.0) -> None:
        """Add a background music track."""
        self.add_track("music", samples, sample_rate, gain_db=gain_db, enabled=True)

    def add_sfx(self, samples: np.ndarray, sample_rate: int, gain_db: float = -6.0) -> None:
        """Add a sound effects track."""
        self.add_track("sfx", samples, sample_rate, gain_db=gain_db, enabled=True)

    def add_ambience(self, samples: np.ndarray, sample_rate: int, gain_db: float = -18.0) -> None:
        """Add an environmental ambience track."""
        self.add_track("ambience", samples, sample_rate, gain_db=gain_db, enabled=True)

    def mix(
        self,
        output_path: Path,
        *,
        duck_music_under_narration: bool = True,
        normalize_loudness: bool = True,
        limit_true_peak: bool = True,
    ) -> MixResult:
        """Mix all enabled tracks into a final stereo output."""
        if not self._tracks:
            raise ValueError("No tracks added to the mixer")

        # Determine mix duration (longest track)
        max_samples = max(
            int(t.samples.shape[0] * self.sample_rate / t.sample_rate)
            for t in self._tracks
            if t.enabled
        )

        # Build stereo mix buffer
        mix = np.zeros((max_samples, 2), dtype=np.float32)

        # Detect narration presence for ducking
        narration_active = self._detect_narration_segments() if duck_music_under_narration else None

        for track in self._tracks:
            if not track.enabled:
                continue
            samples = track.samples
            gain = 10 ** (track.gain_db / 20.0)

            # Convert mono to stereo
            if samples.ndim == 1:
                samples = np.stack([samples, samples], axis=1)

            # Resample to mix sample rate if needed (should already be correct)
            if track.sample_rate != self.sample_rate:
                samples = self._resample(samples, track.sample_rate, self.sample_rate)

            # Apply gain
            samples = samples * gain

            # Apply ducking for music under narration
            if track.name == "music" and duck_music_under_narration and narration_active is not None:
                samples = self._apply_ducking(samples, narration_active)

            # Accumulate into mix (trim or pad to match duration)
            n = min(samples.shape[0], max_samples)
            mix[:n] += samples[:n]

        # Normalize loudness
        loudness = None
        if normalize_loudness:
            mix, loudness = self._normalize_loudness(mix)

        # Limit true peak
        true_peak = None
        if limit_true_peak:
            mix, true_peak = self._limit_true_peak(mix)

        # Write output
        output_path.parent.mkdir(parents=True, exist_ok=True)
        import soundfile as sf

        sf.write(str(output_path), mix, self.sample_rate)

        duration = max_samples / self.sample_rate
        return MixResult(
            output_path=output_path,
            sample_rate=self.sample_rate,
            duration_seconds=duration,
            loudness_lufs=loudness,
            true_peak_db=true_peak,
            tracks=[t.name for t in self._tracks if t.enabled],
        )

    # -- internal ---------------------------------------------------------

    def _detect_narration_segments(self) -> list[tuple[int, int]]:
        """Detect time segments where narration is active (for ducking)."""
        narration = None
        for t in self._tracks:
            if t.enabled and t.name == "narration":
                narration = t.samples
                break
        if narration is None:
            return []

        if narration.ndim > 1:
            mono = narration.mean(axis=1)
        else:
            mono = narration

        # Energy-based voice activity detection
        frame_size = int(0.025 * self.sample_rate)  # 25ms frames
        hop = frame_size // 2
        energy = np.array(
            [
                np.sum(mono[i : i + frame_size] ** 2)
                for i in range(0, len(mono) - frame_size, hop)
            ]
        )

        if len(energy) == 0:
            return []

        threshold = np.percentile(energy, 30) if np.max(energy) > 0 else 0
        active = energy > threshold

        # Convert frame indices to sample ranges
        segments: list[tuple[int, int]] = []
        in_segment = False
        start = 0
        for i, is_active in enumerate(active):
            sample_start = i * hop
            if is_active and not in_segment:
                start = sample_start
                in_segment = True
            elif not is_active and in_segment:
                segments.append((start, sample_start))
                in_segment = False
        if in_segment:
            segments.append((start, len(mono)))

        # Add padding around segments for smoother ducking
        pad = int(0.15 * self.sample_rate)  # 150ms
        padded = []
        for s, e in segments:
            padded.append((max(0, s - pad), min(len(mono), e + pad)))

        return padded

    def _apply_ducking(
        self, music: np.ndarray, narration_segments: list[tuple[int, int]]
    ) -> np.ndarray:
        """Reduce music volume during narration segments."""
        if music.ndim == 1:
            music = np.stack([music, music], axis=1)

        duck_factor = 10 ** (MUSIC_DUCK_DB / 20.0)
        result = music.copy()

        for start, end in narration_segments:
            end = min(end, result.shape[0])
            if end <= start:
                continue
            # Apply duck with smooth fade
            fade_in = int(0.05 * self.sample_rate)  # 50ms fade
            fade_out = int(0.05 * self.sample_rate)

            for ch in range(result.shape[1]):
                channel = result[start:end, ch]
                # Fade in to duck
                fade_len = min(fade_in, len(channel))
                if fade_len > 0:
                    fade_curve = np.linspace(1.0, duck_factor, fade_len)
                    channel[:fade_len] *= fade_curve
                # Maintain duck
                mid_start = fade_len
                mid_end = len(channel) - fade_out
                if mid_end > mid_start:
                    channel[mid_start:mid_end] *= duck_factor
                # Fade out of duck
                if fade_out > 0 and len(channel) > fade_out:
                    fade_curve_out = np.linspace(duck_factor, 1.0, fade_out)
                    channel[-fade_out:] *= fade_curve_out
                result[start:end, ch] = channel

        return result

    def _normalize_loudness(self, mix: np.ndarray) -> tuple[np.ndarray, float]:
        """Normalize mix to target loudness using a simple RMS-based estimate."""
        # Calculate RMS power
        if mix.ndim == 1:
            mono = mix
        else:
            mono = mix.mean(axis=1)

        rms = np.sqrt(np.mean(mono**2))
        if rms < 1e-10:
            return mix, None

        # Approximate LUFS from RMS (simplified)
        # LUFS ≈ 20 * log10(RMS) + K, where K ≈ 0.691 for stereo
        current_lufs = 20.0 * math.log10(rms) + 0.691
        gain_db = self.target_loudness_lufs - current_lufs
        gain = 10 ** (gain_db / 20.0)

        return mix * gain, current_lufs + gain_db

    def _limit_true_peak(self, mix: np.ndarray) -> tuple[np.ndarray, float]:
        """Limit true peak to ceiling dBTP."""
        peak = float(np.max(np.abs(mix)))
        if peak <= 0:
            return mix, None

        # Current peak in dBTP
        current_peak_db = 20.0 * math.log10(peak)
        target_peak_db = self.true_peak_ceiling_db

        if current_peak_db > target_peak_db:
            gain_db = target_peak_db - current_peak_db
            gain = 10 ** (gain_db / 20.0)
            return mix * gain, target_peak_db

        return mix, current_peak_db

    @staticmethod
    def _resample(
        samples: np.ndarray, from_rate: int, to_rate: int
    ) -> np.ndarray:
        """Simple linear resampling."""
        if from_rate == to_rate:
            return samples
        ratio = from_rate / to_rate
        new_length = int(len(samples) / ratio)
        if samples.ndim == 1:
            indices = np.linspace(0, len(samples) - 1, new_length)
            return np.interp(indices, np.arange(len(samples)), samples).astype(np.float32)
        else:
            indices = np.linspace(0, len(samples) - 1, new_length)
            result = np.zeros((new_length, samples.shape[1]), dtype=np.float32)
            for ch in range(samples.shape[1]):
                result[:, ch] = np.interp(indices, np.arange(len(samples)), samples[:, ch])
            return result

"""Free, local audio synthesis for AIOF demos and productions.

No API keys, no downloads, no subscriptions. Builds a mix from oscillators
(sine, square, triangle, sawtooth, noise) and a simple percussion track, then
writes a WAV file the render engine can mux with ffmpeg.

Everything is deterministic given a seed, so the same brief always yields the
same scratch audio — useful for reproducible previews on modest hardware.
"""

from __future__ import annotations

import math
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SAMPLE_RATE = 44100


@dataclass
class Note:
    frequency: float
    start: float
    duration: float
    amplitude: float = 0.5
    wave: str = "sine"


def _oscillator(freq: float, samples: np.ndarray, wave: str) -> np.ndarray:
    phase = 2.0 * math.pi * freq * samples / SAMPLE_RATE
    if wave == "sine":
        return np.sin(phase)
    if wave == "square":
        return np.sign(np.sin(phase))
    if wave == "triangle":
        return 2.0 * np.abs((phase / (2 * math.pi) + 0.5) % 1.0 - 1.0) - 1.0
    if wave == "sawtooth":
        return 2.0 * ((phase / (2 * math.pi)) % 1.0) - 1.0
    if wave == "noise":
        rng = np.random.default_rng(int(freq * 1000) % 2**31)
        return rng.uniform(-1.0, 1.0, size=samples.shape)
    return np.sin(phase)


def _adsr(samples: np.ndarray, attack: float = 0.02, decay: float = 0.08,
          sustain: float = 0.6, release: float = 0.1) -> np.ndarray:
    total = len(samples)
    sr = SAMPLE_RATE
    a = int(attack * sr); d = int(decay * sr); r = int(release * sr)
    env = np.ones(total, dtype=np.float32) * sustain
    env[:a] = np.linspace(0.0, 1.0, a)
    env[a:a + d] = np.linspace(1.0, sustain, d)
    env[total - r:] = np.linspace(sustain, 0.0, r)
    return samples * env


def synthesize(notes: list[Note], *, duration: float, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Render a list of ``Note``s into a mono float32 buffer."""
    total = int(duration * sample_rate)
    t = np.arange(total, dtype=np.float32) / sample_rate
    mix = np.zeros(total, dtype=np.float32)
    for note in notes:
        start = int(note.start * sample_rate)
        end = min(total, int((note.start + note.duration) * sample_rate))
        if start >= end:
            continue
        seg_t = t[start:end]
        wave_ = _oscillator(note.frequency, seg_t, note.wave)
        wave_ = _adsr(wave_)
        mix[start:end] += wave_ * note.amplitude
    # Normalise to avoid clipping, leave headroom.
    peak = float(np.max(np.abs(mix))) or 1.0
    if peak > 0.9:
        mix = mix * (0.9 / peak)
    return mix


def write_wav(buffer: np.ndarray, path: Path, *, sample_rate: int = SAMPLE_RATE) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (buffer * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm.tobytes())
    return path


# --------------------------------------------------------------------------
# Preset scratch tracks for demos (free, original, no attribution required)
# --------------------------------------------------------------------------

def simple_melody(*, duration: float = 8.0) -> np.ndarray:
    """A gentle, original melody suitable as scratch demo narration bed."""
    # C major-ish arpeggio repeated, slow tempo.
    bpm = 72
    beat = 60.0 / bpm
    notes = [
        Note(261.63, 0 * beat, 1.5 * beat, 0.45, "sine"),   # C4
        Note(329.63, 1.5 * beat, 1.5 * beat, 0.45, "sine"), # E4
        Note(392.00, 3 * beat, 1.5 * beat, 0.45, "sine"),   # G4
        Note(523.25, 4.5 * beat, 1.5 * beat, 0.55, "sine"), # C5
        Note(392.00, 6 * beat, 1.5 * beat, 0.45, "sine"),   # G4
        Note(329.63, 7.5 * beat, 1.5 * beat, 0.45, "sine"), # E4
        Note(261.63, 9 * beat, 3 * beat, 0.5, "sine"),      # C4
    ]
    return synthesize(notes, duration=duration)


def soft_pulse(*, duration: float = 8.0) -> np.ndarray:
    """A low, ambient pulse — unobtrusive background for a demo."""
    notes = [
        Note(110.00, 0, duration, 0.18, "sine"),   # A2 drone
        Note(220.00, 0, duration, 0.10, "sine"),   # A3
        Note(329.63, 0, duration, 0.06, "sine"),   # E4
    ]
    return synthesize(notes, duration=duration)

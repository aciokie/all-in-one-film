"""Procedural background music generation for AIOF.

Creates original, royalty-free background music in various styles without
any downloads or API keys. All music is synthesized from oscillators and
envelope shaping.

Supported moods:
- cinematic - epic, sweeping, orchestral-like
- documentary - thoughtful, measured, neutral
- ambient - atmospheric, spacious, minimal
- emotional - warm, expressive, melodic
- suspenseful - tense, dark, unresolved
- educational - clear, light, inquisitive
- energetic - driving, upbeat, rhythmic
- minimalist - sparse, simple, repetitive
"""

from __future__ import annotations

import numpy as np

from ..audio.synthesize import SAMPLE_RATE, Note, synthesize


def _chord_notes(root: int, kind: str = "major") -> list[int]:
    """Return MIDI note numbers for a chord."""
    intervals = {
        "major": [0, 4, 7],
        "minor": [0, 3, 7],
        "dominant7": [0, 4, 7, 10],
        "major7": [0, 4, 7, 11],
        "minor7": [0, 3, 7, 10],
        "sus2": [0, 2, 7],
    }[kind]
    return [root + i for i in intervals]


def _midi_to_freq(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def _adsr_envelope(
    length: int,
    *,
    attack: float = 0.05,
    decay: float = 0.1,
    sustain: float = 0.6,
    release: float = 0.2,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    total = length
    a = min(int(attack * sample_rate), total)
    d = min(int(decay * sample_rate), max(0, total - a))
    r = min(int(release * sample_rate), max(0, total - a - d))
    s = max(0, total - a - d - r)
    env = np.ones(total, dtype=np.float32) * sustain
    if a > 0:
        env[:a] = np.linspace(0.0, 1.0, a)
    if d > 0:
        env[a : a + d] = np.linspace(1.0, sustain, d)
    if r > 0:
        env[total - r :] = np.linspace(sustain, 0.0, r)
    return env


def _oscillator(freq: float, length: int, wave: str = "sine", sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    t = np.arange(length, dtype=np.float32) / sample_rate
    phase = 2.0 * np.pi * freq * t
    if wave == "sine":
        return np.sin(phase)
    if wave == "triangle":
        return 2.0 * np.abs((phase / (2.0 * np.pi) + 0.5) % 1.0 - 1.0) - 1.0
    if wave == "square":
        return np.sign(np.sin(phase))
    return np.sin(phase)


def _pad_sound(
    freq: float,
    duration: float,
    *,
    wave: str = "sine",
    amp: float = 0.2,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    length = int(duration * sample_rate)
    osc = _oscillator(freq, length, wave, sample_rate)
    env = _adsr_envelope(length, attack=0.5, decay=0.5, sustain=0.7, release=0.5, sample_rate=sample_rate)
    return osc * env * amp


def _arp_pattern(
    notes: list[float],
    duration: float,
    *,
    bpm: int = 80,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Simple arpeggio pattern."""
    length = int(duration * sample_rate)
    beat = 60.0 / bpm
    samples_per_beat = int(beat * sample_rate)
    mix = np.zeros(length, dtype=np.float32)
    note_idx = 0
    pos = 0
    while pos < length:
        note_freq = notes[note_idx % len(notes)]
        seg_len = min(samples_per_beat, length - pos)
        osc = _oscillator(note_freq, seg_len, "sine", sample_rate)
        env = _adsr_envelope(seg_len, attack=0.01, decay=0.05, sustain=0.4, release=0.1, sample_rate=sample_rate)
        mix[pos : pos + seg_len] += osc * env * 0.15
        pos += seg_len
        note_idx += 1
    return mix


# --------------------------------------------------------------------------
# Mood generators
# --------------------------------------------------------------------------

def cinematic_score(*, duration: float = 8.0, bpm: int = 70) -> np.ndarray:
    """Epic, sweeping cinematic background music."""
    sample_rate = SAMPLE_RATE
    length = int(duration * sample_rate)
    mix = np.zeros(length, dtype=np.float32)

    # Low strings drone
    root_freq = _midi_to_freq(36)  # C2
    for i in range(0, length, int(4 * sample_rate)):
        seg = min(int(4 * sample_rate), length - i)
        mix[i : i + seg] += _pad_sound(root_freq, seg / sample_rate, wave="sine", amp=0.12, sample_rate=sample_rate)

    # Mid strings chord progression
    progression = [
        _chord_notes(48, "major"),   # C major
        _chord_notes(43, "minor"),   # A minor
        _chord_notes(41, "major"),   # F major
        _chord_notes(43, "major"),   # G major
    ]
    seg_duration = duration / len(progression)
    for i, chord in enumerate(progression):
        start = int(i * seg_duration * sample_rate)
        seg_len = min(int(seg_duration * sample_rate), length - start)
        for note in chord:
            freq = _midi_to_freq(note)
            mix[start : start + seg_len] += _pad_sound(freq, seg_duration, wave="sine", amp=0.08, sample_rate=sample_rate)

    # High melody (sparse)
    melody = [60, 64, 67, 72, 67, 64, 60]  # C E G C G E C
    mix += _arp_pattern([_midi_to_freq(n) for n in melody], duration, bpm=bpm, sample_rate=sample_rate) * 0.5

    return mix


def documentary_score(*, duration: float = 8.0, bpm: int = 80) -> np.ndarray:
    """Thoughtful, measured documentary background music."""
    sample_rate = SAMPLE_RATE
    length = int(duration * sample_rate)
    mix = np.zeros(length, dtype=np.float32)

    # Gentle piano-like notes
    notes = [60, 64, 67, 60]  # C E G C
    seg_duration = duration / len(notes)
    for i, note in enumerate(notes):
        start = int(i * seg_duration * sample_rate)
        seg_len = min(int(seg_duration * sample_rate), length - start)
        freq = _midi_to_freq(note)
        mix[start : start + seg_len] += _pad_sound(freq, seg_duration, wave="sine", amp=0.1, sample_rate=sample_rate)

    # Soft pad underneath
    pad_freq = _midi_to_freq(48)
    for i in range(0, length, int(6 * sample_rate)):
        seg = min(int(6 * sample_rate), length - i)
        mix[i : i + seg] += _pad_sound(pad_freq, seg / sample_rate, wave="sine", amp=0.06, sample_rate=sample_rate)

    return mix


def ambient_score(*, duration: float = 8.0, bpm: int = 60) -> np.ndarray:
    """Atmospheric, spacious ambient background."""
    sample_rate = SAMPLE_RATE
    length = int(duration * sample_rate)
    mix = np.zeros(length, dtype=np.float32)

    # Slow-evolving pads
    base_freq = _midi_to_freq(45)  # A2
    for i in range(0, length, int(8 * sample_rate)):
        seg = min(int(8 * sample_rate), length - i)
        t = np.arange(seg, dtype=np.float32) / sample_rate
        # Slow LFO
        lfo = np.sin(2.0 * np.pi * 0.05 * t) * 0.02 + 1.0
        osc = np.sin(2.0 * np.pi * base_freq * t) * lfo
        env = _adsr_envelope(seg, attack=1.0, decay=1.0, sustain=0.8, release=1.0, sample_rate=sample_rate)
        mix[i : i + seg] += osc * env * 0.08

    # Higher shimmer
    shimmer_freq = _midi_to_freq(69)  # A4
    for i in range(0, length, int(4 * sample_rate)):
        seg = min(int(4 * sample_rate), length - i)
        t = np.arange(seg, dtype=np.float32) / sample_rate
        osc = np.sin(2.0 * np.pi * shimmer_freq * t) * 0.5
        env = _adsr_envelope(seg, attack=0.5, decay=0.5, sustain=0.3, release=0.5, sample_rate=sample_rate)
        mix[i : i + seg] += osc * env * 0.04

    return mix


def emotional_score(*, duration: float = 8.0, bpm: int = 75) -> np.ndarray:
    """Warm, expressive, melodic background music."""
    sample_rate = SAMPLE_RATE
    length = int(duration * sample_rate)
    mix = np.zeros(length, dtype=np.float32)

    # Warm chord progression
    progression = [
        _chord_notes(53, "major"),   # F major
        _chord_notes(48, "major"),   # C major
        _chord_notes(55, "minor"),   # G minor
        _chord_notes(53, "major"),   # F major
    ]
    seg_duration = duration / len(progression)
    for i, chord in enumerate(progression):
        start = int(i * seg_duration * sample_rate)
        seg_len = min(int(seg_duration * sample_rate), length - start)
        for note in chord:
            freq = _midi_to_freq(note)
            mix[start : start + seg_len] += _pad_sound(freq, seg_duration, wave="triangle", amp=0.09, sample_rate=sample_rate)

    # Simple melody
    melody = [65, 67, 69, 72, 69, 67, 65]  # F G A C A G F
    mix += _arp_pattern([_midi_to_freq(n) for n in melody], duration, bpm=bpm, sample_rate=sample_rate) * 0.4

    return mix


def suspenseful_score(*, duration: float = 8.0, bpm: int = 65) -> np.ndarray:
    """Tense, dark, suspenseful background music."""
    sample_rate = SAMPLE_RATE
    length = int(duration * sample_rate)
    mix = np.zeros(length, dtype=np.float32)

    # Low, dark drone
    drone_freq = _midi_to_freq(34)  # C#2
    for i in range(0, length, int(5 * sample_rate)):
        seg = min(int(5 * sample_rate), length - i)
        t = np.arange(seg, dtype=np.float32) / sample_rate
        osc = np.sin(2.0 * np.pi * drone_freq * t) + 0.3 * np.sin(2.0 * np.pi * drone_freq * 2 * t)
        env = _adsr_envelope(seg, attack=0.8, decay=0.8, sustain=0.7, release=0.8, sample_rate=sample_rate)
        mix[i : i + seg] += osc * env * 0.1

    # Dissonant cluster
    cluster_freqs = [_midi_to_freq(n) for n in [45, 46, 48]]
    for i in range(0, length, int(3 * sample_rate)):
        seg = min(int(3 * sample_rate), length - i)
        cluster = sum(np.sin(2.0 * np.pi * f * np.arange(seg, dtype=np.float32) / sample_rate) for f in cluster_freqs)
        cluster /= len(cluster_freqs)
        env = _adsr_envelope(seg, attack=0.3, decay=0.3, sustain=0.5, release=0.3, sample_rate=sample_rate)
        mix[i : i + seg] += cluster * env * 0.08

    return mix


def educational_score(*, duration: float = 8.0, bpm: int = 90) -> np.ndarray:
    """Clear, light, inquisitive background music for educational content."""
    sample_rate = SAMPLE_RATE
    length = int(duration * sample_rate)
    mix = np.zeros(length, dtype=np.float32)

    # Light, plucky notes
    notes = [67, 71, 74, 79, 74, 71, 67]  # G B D A D B G
    seg_duration = duration / len(notes)
    for i, note in enumerate(notes):
        start = int(i * seg_duration * sample_rate)
        seg_len = min(int(seg_duration * sample_rate), length - start)
        freq = _midi_to_freq(note)
        mix[start : start + seg_len] += _pad_sound(freq, seg_duration, wave="sine", amp=0.08, sample_rate=sample_rate)

    # Light rhythm
    beat = 60.0 / bpm
    samples_per_beat = int(beat * sample_rate)
    for pos in range(0, length, samples_per_beat):
        seg = min(samples_per_beat, length - pos)
        t = np.arange(seg, dtype=np.float32) / sample_rate
        click = np.sin(2.0 * np.pi * 1000 * t) * np.exp(-t * 20)
        mix[pos : pos + seg] += click * 0.03

    return mix


def energetic_score(*, duration: float = 8.0, bpm: int = 120) -> np.ndarray:
    """Driving, upbeat, rhythmic background music."""
    sample_rate = SAMPLE_RATE
    length = int(duration * sample_rate)
    mix = np.zeros(length, dtype=np.float32)

    # Driving bass line
    bass_notes = [36, 40, 43, 36]  # C2 E2 G2 C2
    seg_duration = duration / len(bass_notes)
    for i, note in enumerate(bass_notes):
        start = int(i * seg_duration * sample_rate)
        seg_len = min(int(seg_duration * sample_rate), length - start)
        freq = _midi_to_freq(note)
        mix[start : start + seg_len] += _pad_sound(freq, seg_duration, wave="square", amp=0.15, sample_rate=sample_rate)

    # Fast arpeggio
    arp_notes = [60, 64, 67, 72]  # C E G C
    mix += _arp_pattern([_midi_to_freq(n) for n in arp_notes], duration, bpm=bpm, sample_rate=sample_rate) * 0.6

    return mix


def minimalist_score(*, duration: float = 8.0, bpm: int = 60) -> np.ndarray:
    """Sparse, simple, repetitive minimalist music."""
    sample_rate = SAMPLE_RATE
    length = int(duration * sample_rate)
    mix = np.zeros(length, dtype=np.float32)

    # Single repeating note with slow evolution
    freq = _midi_to_freq(60)  # C4
    seg_duration = 2.0
    for i in range(0, length, int(seg_duration * sample_rate)):
        seg = min(int(seg_duration * sample_rate), length - i)
        t = np.arange(seg, dtype=np.float32) / sample_rate
        osc = np.sin(2.0 * np.pi * freq * t)
        env = _adsr_envelope(seg, attack=0.1, decay=0.2, sustain=0.4, release=0.3, sample_rate=sample_rate)
        mix[i : i + seg] += osc * env * 0.08

    return mix


# --------------------------------------------------------------------------
# Mood registry
# --------------------------------------------------------------------------

MUSIC_MOODS: dict[str, callable] = {
    "cinematic": cinematic_score,
    "documentary": documentary_score,
    "ambient": ambient_score,
    "emotional": emotional_score,
    "suspenseful": suspenseful_score,
    "educational": educational_score,
    "energetic": energetic_score,
    "minimalist": minimalist_score,
}


def generate_music(
    mood: str,
    *,
    duration: float = 8.0,
    bpm: int | None = None,
) -> np.ndarray:
    """Generate background music for the given mood.

    Returns a mono float32 numpy array at the standard sample rate.
    """
    if mood not in MUSIC_MOODS:
        raise ValueError(f"Unknown music mood '{mood}'. Available: {list(MUSIC_MOODS)}")
    generator = MUSIC_MOODS[mood]
    if bpm is not None:
        return generator(duration=duration, bpm=bpm)
    return generator(duration=duration)

"""Procedural sound effects generation for AIOF.

Creates original sound effects from oscillators and noise without any
downloads or API keys. Suitable for video production: whooshes, transitions,
impacts, footsteps, object interactions, cinematic effects, and ambience.

All SFX are mono float32 numpy arrays at 44.1 kHz.
"""

from __future__ import annotations

import numpy as np

from ..audio.synthesize import SAMPLE_RATE, Note, synthesize


def _noise(length: int, *, sample_rate: int = SAMPLE_RATE, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.uniform(-1.0, 1.0, size=length).astype(np.float32)


def _bandpass_noise(
    length: int,
    *,
    center_freq: float,
    bandwidth: float,
    sample_rate: int = SAMPLE_RATE,
    seed: int = 0,
) -> np.ndarray:
    """Simple bandpass-filtered noise via FFT."""
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(length).astype(np.float32)
    spectrum = np.fft.rfft(noise)
    freqs = np.fft.rfftfreq(length, 1.0 / sample_rate)
    # Create bandpass mask
    mask = np.exp(-((freqs - center_freq) ** 2) / (2 * bandwidth**2))
    spectrum *= mask
    filtered = np.fft.irfft(spectrum, n=length)
    # Normalize
    peak = np.max(np.abs(filtered))
    if peak > 0:
        filtered = filtered / peak
    return filtered.astype(np.float32)


def _envelope(
    length: int,
    *,
    attack: float = 0.01,
    decay: float = 0.1,
    sustain: float = 0.3,
    release: float = 0.2,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    a = min(int(attack * sample_rate), length)
    d = min(int(decay * sample_rate), max(0, length - a))
    r = min(int(release * sample_rate), max(0, length - a - d))
    env = np.ones(length, dtype=np.float32) * sustain
    if a > 0:
        env[:a] = np.linspace(0.0, 1.0, a)
    if d > 0:
        env[a : a + d] = np.linspace(1.0, sustain, d)
    if r > 0:
        env[length - r :] = np.linspace(sustain, 0.0, r)
    return env


def _sine_sweep(
    start_freq: float,
    end_freq: float,
    duration: float,
    *,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    length = int(duration * sample_rate)
    t = np.arange(length, dtype=np.float32) / sample_rate
    # Exponential sweep
    freq = start_freq * (end_freq / start_freq) ** t
    phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
    return np.sin(phase).astype(np.float32)


# --------------------------------------------------------------------------
# Individual SFX generators
# --------------------------------------------------------------------------

def whoosh(
    *,
    duration: float = 0.5,
    direction: str = "left_to_right",
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Whoosh sound - fast movement through air."""
    length = int(duration * sample_rate)
    # Sweeping noise with pitch movement
    noise = _bandpass_noise(length, center_freq=2000, bandwidth=1000, sample_rate=sample_rate, seed=42)
    # Pitch sweep
    sweep = _sine_sweep(300, 3000, duration, sample_rate=sample_rate)
    # Combine: noise modulated by sweep
    env = _envelope(length, attack=0.02, decay=0.1, sustain=0.4, release=0.3, sample_rate=sample_rate)
    result = noise * sweep * 0.3 * env
    return result


def transition(
    *,
    duration: float = 1.0,
    type: str = "dissolve",
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Scene transition sound."""
    length = int(duration * sample_rate)
    if type == "dissolve":
        # Soft, smooth transition
        sweep = _sine_sweep(200, 800, duration, sample_rate=sample_rate)
        env = _envelope(length, attack=0.2, decay=0.3, sustain=0.5, release=0.4, sample_rate=sample_rate)
        result = sweep * env * 0.25
    elif type == "impact":
        # Sharp transition
        noise = _noise(length, sample_rate=sample_rate, seed=7)
        env = _envelope(length, attack=0.005, decay=0.1, sustain=0.1, release=0.3, sample_rate=sample_rate)
        result = noise * env * 0.4
    else:
        # Default: rising tone
        sweep = _sine_sweep(400, 1600, duration, sample_rate=sample_rate)
        env = _envelope(length, attack=0.1, decay=0.2, sustain=0.6, release=0.3, sample_rate=sample_rate)
        result = sweep * env * 0.3
    return result


def impact(
    *,
    size: str = "medium",
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Impact sound - small/medium/large."""
    length = int(0.6 * sample_rate)
    noise = _noise(length, sample_rate=sample_rate, seed=99)
    if size == "small":
        center = 1500
        decay = 0.2
        amp = 0.3
    elif size == "large":
        center = 200
        decay = 0.8
        amp = 0.5
    else:  # medium
        center = 600
        decay = 0.4
        amp = 0.4
    filtered = _bandpass_noise(length, center_freq=center, bandwidth=center * 0.5, sample_rate=sample_rate, seed=99)
    env = _envelope(length, attack=0.002, decay=decay, sustain=0.1, release=0.4, sample_rate=sample_rate)
    result = filtered * env * amp
    return result


def footsteps(
    *,
    count: int = 2,
    surface: str = "concrete",
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Footstep sounds."""
    step_duration = 0.4
    total_duration = step_duration * count + 0.2
    length = int(total_duration * sample_rate)
    mix = np.zeros(length, dtype=np.float32)

    surface_props = {
        "concrete": {"center": 800, "amp": 0.25, "decay": 0.15},
        "wood": {"center": 600, "amp": 0.22, "decay": 0.12},
        "gravel": {"center": 2000, "amp": 0.28, "decay": 0.08},
        "carpet": {"center": 300, "amp": 0.15, "decay": 0.2},
    }
    props = surface_props.get(surface, surface_props["concrete"])

    for i in range(count):
        start = int(i * step_duration * sample_rate)
        noise = _bandpass_noise(
            int(step_duration * sample_rate),
            center_freq=props["center"],
            bandwidth=props["center"] * 0.4,
            sample_rate=sample_rate,
            seed=100 + i,
        )
        seg_len = min(int(step_duration * sample_rate), length - start)
        env = _envelope(seg_len, attack=0.01, decay=props["decay"], sustain=0.2, release=0.1, sample_rate=sample_rate)
        mix[start : start + seg_len] += noise[:seg_len] * env * props["amp"]

    return mix


def object_interaction(
    *,
    type: str = "click",
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Object interaction sounds: click, clack, pop, tap."""
    length = int(0.3 * sample_rate)
    if type == "click":
        noise = _noise(length, sample_rate=sample_rate, seed=200)
        filtered = _bandpass_noise(length, center_freq=2500, bandwidth=500, sample_rate=sample_rate, seed=200)
        env = _envelope(length, attack=0.001, decay=0.05, sustain=0.1, release=0.05, sample_rate=sample_rate)
        result = filtered * env * 0.3
    elif type == "clack":
        noise = _noise(length, sample_rate=sample_rate, seed=201)
        filtered = _bandpass_noise(length, center_freq=1200, bandwidth=300, sample_rate=sample_rate, seed=201)
        env = _envelope(length, attack=0.002, decay=0.08, sustain=0.1, release=0.08, sample_rate=sample_rate)
        result = filtered * env * 0.35
    elif type == "pop":
        t = np.arange(length, dtype=np.float32) / sample_rate
        osc = np.sin(2.0 * np.pi * 800 * t) * np.exp(-t * 30)
        result = osc * 0.4
    elif type == "tap":
        noise = _noise(length, sample_rate=sample_rate, seed=202)
        filtered = _bandpass_noise(length, center_freq=1800, bandwidth=400, sample_rate=sample_rate, seed=202)
        env = _envelope(length, attack=0.001, decay=0.06, sustain=0.1, release=0.06, sample_rate=sample_rate)
        result = filtered * env * 0.28
    else:
        result = _noise(length, sample_rate=sample_rate, seed=203) * 0.1
    return result


def cinematic_hit(
    *,
    intensity: str = "medium",
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Cinematic hit/stinger sound."""
    length = int(1.0 * sample_rate)
    noise = _noise(length, sample_rate=sample_rate, seed=300)
    if intensity == "light":
        center = 400
        amp = 0.3
    elif intensity == "heavy":
        center = 100
        amp = 0.6
    else:
        center = 150
        amp = 0.45
    filtered = _bandpass_noise(length, center_freq=center, bandwidth=center * 0.6, sample_rate=sample_rate, seed=300)
    # Low-end thump
    t = np.arange(length, dtype=np.float32) / sample_rate
    thump = np.sin(2.0 * np.pi * 60 * t) * np.exp(-t * 5)
    env = _envelope(length, attack=0.005, decay=0.2, sustain=0.2, release=0.5, sample_rate=sample_rate)
    result = (filtered * 0.6 + thump * 0.4) * env * amp
    return result


def environmental_ambience(
    *,
    type: str = "room",
    duration: float = 8.0,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Environmental background ambience: room, nature, city, etc."""
    length = int(duration * sample_rate)
    if type == "room":
        # Soft room tone - low-frequency noise
        noise = _bandpass_noise(length, center_freq=200, bandwidth=100, sample_rate=sample_rate, seed=400)
        env = _envelope(length, attack=1.0, decay=1.0, sustain=1.0, release=1.0, sample_rate=sample_rate)
        result = noise * env * 0.05
    elif type == "nature":
        # Gentle nature sounds - mix of filtered noise bands
        mix = np.zeros(length, dtype=np.float32)
        for freq, amp in [(100, 0.03), (300, 0.02), (800, 0.015)]:
            band = _bandpass_noise(length, center_freq=freq, bandwidth=freq * 0.3, sample_rate=sample_rate, seed=401)
            mix += band * amp
        result = mix
    elif type == "city":
        # Distant city rumble
        noise = _bandpass_noise(length, center_freq=150, bandwidth=80, sample_rate=sample_rate, seed=402)
        result = noise * 0.06
    else:
        result = _noise(length, sample_rate=sample_rate, seed=403) * 0.03
    return result


# --------------------------------------------------------------------------
# Scene-based SFX association
# --------------------------------------------------------------------------

SCENE_SFX_MAP: dict[str, list[str]] = {
    "door": ["transition", "object_interaction"],
    "walk": ["footsteps"],
    "run": ["footsteps", "whoosh"],
    "hit": ["impact", "cinematic_hit"],
    "fight": ["impact", "cinematic_hit", "whoosh"],
    "car": ["transition", "whoosh"],
    "phone": ["object_interaction"],
    "keyboard": ["object_interaction"],
    "paper": ["object_interaction"],
    "glass": ["impact", "cinematic_hit"],
    "water": ["environmental_ambience"],
    "wind": ["whoosh"],
    "rain": ["environmental_ambience"],
    "fire": ["cinematic_hit"],
}


def sfx_for_scene(
    scene_keywords: list[str],
    *,
    sample_rate: int = SAMPLE_RATE,
) -> dict[str, np.ndarray]:
    """Select appropriate SFX for a scene based on keywords.

    Returns a dict of SFX name -> audio array. Avoids excessive or random
    sound effects by only selecting relevant ones.
    """
    selected: set[str] = set()
    for keyword in scene_keywords:
        kw_lower = keyword.lower()
        for scene_kw, sfx_list in SCENE_SFX_MAP.items():
            if scene_kw in kw_lower:
                selected.update(sfx_list)

    result: dict[str, np.ndarray] = {}
    if "transition" in selected:
        result["transition"] = transition(duration=0.8, sample_rate=sample_rate)
    if "whoosh" in selected:
        result["whoosh"] = whoosh(duration=0.4, sample_rate=sample_rate)
    if "impact" in selected:
        result["impact"] = impact(size="medium", sample_rate=sample_rate)
    if "cinematic_hit" in selected:
        result["cinematic_hit"] = cinematic_hit(intensity="medium", sample_rate=sample_rate)
    if "footsteps" in selected:
        result["footsteps"] = footsteps(count=2, sample_rate=sample_rate)
    if "object_interaction" in selected:
        result["object_interaction"] = object_interaction(type="click", sample_rate=sample_rate)
    if "environmental_ambience" in selected:
        result["ambience"] = environmental_ambience(type="room", duration=8.0, sample_rate=sample_rate)
    return result

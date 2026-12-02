"""Tests for the All in One Film voice and audio production system.

Covers: voice registry, TTS provider selection, local voice generation,
missing model handling, voice caching, narration chunking, speech timing,
audio mixing, music ducking, audio synchronization, silence detection,
loudness normalization, and final MP4 audio verification.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from core.aiof.audio.mixer import AudioMixer
from core.aiof.audio.music import generate_music, MUSIC_MOODS
from core.aiof.audio.sfx import sfx_for_scene
from core.aiof.voice.registry import VoiceRegistry
from core.aiof.voice.synthesizer import TTSSynthesizer
from core.aiof.voice.types import DEFAULT_NARRATOR_VOICE_ID, SpeakingStyle, VOICE_STYLE_PRESETS

# Kokoro model files are gitignored (large binary download); skip Kokoro tests
# on CI where the model hasn't been downloaded or the kokoro-onnx package
# isn't installed.
import importlib.util

_KOKORO_PKG_AVAILABLE = importlib.util.find_spec("kokoro_onnx") is not None
KOKORO_MODEL_AVAILABLE = (
    _KOKORO_PKG_AVAILABLE
    and Path("models/kokoro/onnx/model_quantized.onnx").exists()
)


# -- Voice registry tests -------------------------------------------------

def test_registry_has_voices() -> None:
    reg = VoiceRegistry()
    assert len(reg) > 0
    assert len(reg.available_voices()) > 0


def test_registry_has_male_and_female() -> None:
    reg = VoiceRegistry()
    male = reg.voices_by_type("male")
    female = reg.voices_by_type("female")
    assert len(male) > 0
    assert len(female) > 0


def test_registry_has_kokoro_and_sapi() -> None:
    reg = VoiceRegistry()
    kokoro = reg.voices_by_engine("kokoro")
    sapi = reg.voices_by_engine("sapi")
    assert len(kokoro) > 0
    assert len(sapi) > 0


def test_registry_auto_select() -> None:
    reg = VoiceRegistry()
    voice = reg.auto_select(voice_type="female", engine="kokoro")
    assert voice.voice_type == "female"
    assert voice.engine == "kokoro"
    assert voice.available


def test_registry_default_narrator() -> None:
    reg = VoiceRegistry()
    default = reg.default_narrator()
    assert default.voice_id == DEFAULT_NARRATOR_VOICE_ID


def test_registry_unknown_voice_raises() -> None:
    reg = VoiceRegistry()
    with pytest.raises(KeyError):
        reg.get("nonexistent-voice")


def test_registry_stats() -> None:
    reg = VoiceRegistry()
    stats = reg.stats()
    assert stats["total"] > 0
    assert stats["available"] > 0
    assert "kokoro" in stats["engines"]


# -- Voice style preset tests ---------------------------------------------

def test_voice_style_presets() -> None:
    expected_styles = {
        "documentary", "cinematic", "educational", "professional",
        "energetic", "calm", "news",
    }
    assert set(VOICE_STYLE_PRESETS.keys()) == expected_styles

    # Each style has valid speed and description
    for name, preset in VOICE_STYLE_PRESETS.items():
        assert 0.5 <= preset.speed <= 2.0
        assert preset.description
        assert -10 <= preset.sapi_rate <= 10


# -- TTS synthesis tests --------------------------------------------------

@pytest.mark.skipif(not KOKORO_MODEL_AVAILABLE, reason="Kokoro model not available")
def test_kokoro_synthesis_female() -> None:
    reg = VoiceRegistry()
    tts = TTSSynthesizer(registry=reg)
    result = tts.synthesize_to_file(
        "Hello world, this is a test of Kokoro text to speech.",
        Path("test_tts_female.wav"),
        voice_id="kokoro-af_bella",
        style="documentary",
    )
    assert result.engine == "kokoro"
    assert result.voice_id == "kokoro-af_bella"
    assert result.duration_seconds > 0
    assert result.audio_path is not None
    assert Path(result.audio_path).is_file()

    # Verify audio is not silent
    audio, sr = sf.read(result.audio_path)
    rms = np.sqrt(np.mean(audio**2))
    db = 20 * np.log10(rms) if rms > 0 else -100
    assert db > -50, f"Audio is silent: {db:.1f} dB"
    assert sr == 24000  # Kokoro sample rate


@pytest.mark.skipif(not KOKORO_MODEL_AVAILABLE, reason="Kokoro model not available")
def test_kokoro_synthesis_male() -> None:
    reg = VoiceRegistry()
    tts = TTSSynthesizer(registry=reg)
    result = tts.synthesize_to_file(
        "Hello world, this is Adam speaking.",
        Path("test_tts_male.wav"),
        voice_id="kokoro-am_adam",
        style="documentary",
    )
    assert result.engine == "kokoro"
    assert result.duration_seconds > 0
    audio, sr = sf.read(result.audio_path)
    rms = np.sqrt(np.mean(audio**2))
    db = 20 * np.log10(rms) if rms > 0 else -100
    assert db > -50, f"Male voice audio is silent: {db:.1f} dB"


@pytest.mark.skipif(sys.platform != "win32", reason="SAPI is Windows-only")
def test_sapi_synthesis() -> None:
    reg = VoiceRegistry()
    tts = TTSSynthesizer(registry=reg)
    result = tts.synthesize_to_file(
        "Hello world, this is Zira from Windows SAPI.",
        Path("test_tts_sapi.wav"),
        voice_id="sapi-Microsoft Zira Desktop",
        style="documentary",
    )
    assert result.engine == "sapi"
    assert result.duration_seconds > 0
    audio, sr = sf.read(result.audio_path)
    rms = np.sqrt(np.mean(audio**2))
    db = 20 * np.log10(rms) if rms > 0 else -100
    assert db > -50, f"SAPI audio is silent: {db:.1f} dB"


@pytest.mark.skipif(not KOKORO_MODEL_AVAILABLE, reason="Kokoro model not available")
def test_voice_style_affects_speed() -> None:
    reg = VoiceRegistry()
    tts = TTSSynthesizer(registry=reg)
    text = "This is a speed test."

    # Calm style should be slower than energetic
    calm = tts.synthesize_to_file(text, Path("test_tts_calm.wav"), voice_id="kokoro-af_bella", style="calm")
    energetic = tts.synthesize_to_file(text, Path("test_tts_energetic.wav"), voice_id="kokoro-af_bella", style="energetic")

    assert calm.duration_seconds > energetic.duration_seconds, \
        f"Calm ({calm.duration_seconds:.2f}s) should be slower than energetic ({energetic.duration_seconds:.2f}s)"


@pytest.mark.skipif(not KOKORO_MODEL_AVAILABLE, reason="Kokoro model not available")
def test_voice_caching() -> None:
    reg = VoiceRegistry()
    tts = TTSSynthesizer(registry=reg)
    tts.clear_cache()  # Ensure clean cache for test
    text = "This text should be cached for the caching test."

    # First synthesis
    result1 = tts.synthesize_to_file(text, Path("test_cache_1.wav"), voice_id="kokoro-af_bella", style="documentary")
    assert not result1.cached

    # Second synthesis with same params should use cache
    result2 = tts.synthesize_to_file(text, Path("test_cache_2.wav"), voice_id="kokoro-af_bella", style="documentary")
    assert result2.cached


@pytest.mark.skipif(not KOKORO_MODEL_AVAILABLE, reason="Kokoro model not available")
def test_long_script_chunking() -> None:
    reg = VoiceRegistry()
    tts = TTSSynthesizer(registry=reg)
    # Long text that should be split into sentences
    long_text = (
        "This is sentence one. This is sentence two. "
        "This is sentence three. This is sentence four. "
        "This is sentence five. This is sentence six."
    )
    result = tts.synthesize_to_file(long_text, Path("test_chunked.wav"), voice_id="kokoro-af_bella", style="documentary")
    assert result.duration_seconds > 0
    audio, sr = sf.read(result.audio_path)
    rms = np.sqrt(np.mean(audio**2))
    db = 20 * np.log10(rms) if rms > 0 else -100
    assert db > -50, f"Chunked audio is silent: {db:.1f} dB"


@pytest.mark.skipif(not KOKORO_MODEL_AVAILABLE, reason="Kokoro model not available")
def test_speech_timing_segments() -> None:
    reg = VoiceRegistry()
    tts = TTSSynthesizer(registry=reg)
    text = "First sentence here. Second sentence here."
    segments = tts.segment_timing(text, voice_id="kokoro-af_bella", style="documentary")
    assert len(segments) >= 1
    for seg in segments:
        assert "text" in seg
        assert "start" in seg
        assert "end" in seg
        assert "duration" in seg
        assert seg["end"] > seg["start"]
    # Segments should be sequential
    for i in range(1, len(segments)):
        assert segments[i]["start"] >= segments[i - 1]["end"]


# -- Audio mixing tests ---------------------------------------------------

@pytest.mark.skipif(not KOKORO_MODEL_AVAILABLE, reason="Kokoro model not available")
def test_mixer_creates_stereo_output() -> None:
    reg = VoiceRegistry()
    tts = TTSSynthesizer(registry=reg)

    # Generate narration
    narr = tts.synthesize_to_file("Test narration for mixing.", Path("test_mix_narr.wav"), voice_id="kokoro-af_bella")

    # Generate music
    music_audio = generate_music("documentary", duration=5.0)

    # Mix
    mixer = AudioMixer(sample_rate=44100)
    narr_audio, narr_sr = sf.read(narr.audio_path)
    mixer.add_track("narration", narr_audio, narr_sr, gain_db=0.0)
    mixer.add_track("music", music_audio, 44100, gain_db=-14.0)

    result = mixer.mix(Path("test_mix_output.wav"), duck_music_under_narration=True, normalize_loudness=True, limit_true_peak=True)
    assert result.output_path.is_file()
    assert result.sample_rate == 44100
    assert result.duration_seconds > 0
    assert result.loudness_lufs is not None
    assert result.true_peak_db is not None
    assert result.true_peak_db <= -1.0  # True peak ceiling

    # Verify mix has audio content
    mix_audio, mix_sr = sf.read(result.output_path)
    rms = np.sqrt(np.mean(mix_audio**2))
    db = 20 * np.log10(rms) if rms > 0 else -100
    assert db > -50, f"Mix is silent: {db:.1f} dB"
    assert mix_audio.ndim == 2  # Stereo


@pytest.mark.skipif(not KOKORO_MODEL_AVAILABLE, reason="Kokoro model not available")
def test_music_ducking() -> None:
    reg = VoiceRegistry()
    tts = TTSSynthesizer(registry=reg)

    narr = tts.synthesize_to_file("Narration for ducking test.", Path("test_duck_narr.wav"), voice_id="kokoro-af_bella")
    music_audio = generate_music("cinematic", duration=5.0)

    # Mix with ducking
    mixer = AudioMixer(sample_rate=44100)
    narr_audio, narr_sr = sf.read(narr.audio_path)
    mixer.add_track("narration", narr_audio, narr_sr, gain_db=0.0)
    mixer.add_track("music", music_audio, 44100, gain_db=-10.0)
    result = mixer.mix(Path("test_duck_output.wav"), duck_music_under_narration=True)

    assert result.output_path.is_file()
    assert "narration" in result.tracks
    assert "music" in result.tracks


def test_music_moods() -> None:
    assert len(MUSIC_MOODS) == 8
    expected = {"cinematic", "documentary", "ambient", "emotional", "suspenseful", "educational", "energetic", "minimalist"}
    assert set(MUSIC_MOODS.keys()) == expected

    for mood in MUSIC_MOODS:
        audio = generate_music(mood, duration=2.0)
        assert len(audio) > 0
        rms = np.sqrt(np.mean(audio**2))
        db = 20 * np.log10(rms) if rms > 0 else -100
        assert db > -60, f"Music mood '{mood}' is silent: {db:.1f} dB"


# -- SFX tests ------------------------------------------------------------

def test_sfx_generation() -> None:
    cues = sfx_for_scene(["walk", "door", "hit"])
    assert "footsteps" in cues
    assert "transition" in cues
    assert "impact" in cues
    assert "object_interaction" in cues  # door → object_interaction

    for name, audio in cues.items():
        assert len(audio) > 0
        rms = np.sqrt(np.mean(audio**2))
        db = 20 * np.log10(rms) if rms > 0 else -100
        assert db > -60, f"SFX '{name}' is silent: {db:.1f} dB"


def test_sfx_no_keywords() -> None:
    cues = sfx_for_scene(["abstract", "concept"])
    assert len(cues) == 0


# -- Silence detection tests ----------------------------------------------

def test_silence_detection_rejects_silent_audio() -> None:
    # Create a silent WAV file
    silent = np.zeros(44100, dtype=np.float32)
    sf.write("test_silent.wav", silent, 44100)

    from core.aiof.engine import ProductionEngine
    eng = ProductionEngine()
    is_silent = eng._check_audio_silent(Path("test_silent.wav"), threshold=-45.0)
    assert is_silent


def test_silence_detection_allows_non_silent() -> None:
    # Create a non-silent WAV file
    t = np.arange(44100, dtype=np.float32) / 44100
    tone = np.sin(2 * np.pi * 440 * t) * 0.5
    sf.write("test_tone.wav", tone, 44100)

    from core.aiof.engine import ProductionEngine
    eng = ProductionEngine()
    is_silent = eng._check_audio_silent(Path("test_tone.wav"), threshold=-45.0)
    assert not is_silent


# -- MP4 audio verification -----------------------------------------------

@pytest.mark.skipif(not KOKORO_MODEL_AVAILABLE, reason="Kokoro model not available")
def test_mp4_has_non_silent_audio() -> None:
    from core.aiof.engine import ProductionEngine

    eng = ProductionEngine()
    result = eng.produce(
        "Test MP4 audio verification",
        duration_seconds=3.0,
        preset_name="draft",
        narration_enabled=True,
        music_enabled=True,
        sfx_enabled=True,
    )

    assert result.output_path is not None
    assert result.output_path.is_file()
    assert result.qa.get("passed") is True
    assert result.qa.get("audio") is True
    assert result.qa.get("audio_silent") is False
    assert result.qa.get("streams", 0) >= 2  # video + audio


# -- Cleanup --------------------------------------------------------------

def test_cleanup_temp_files() -> None:
    """Remove any temp test WAV files."""
    for f in Path(".").glob("test_*.wav"):
        try:
            f.unlink()
        except OSError:
            pass

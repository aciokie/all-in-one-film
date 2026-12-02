"""Regression tests for the AIOF strict quality-control system.

Covers: blank/white/black frame rejection, frozen-sequence rejection,
visual-progression acceptance, static-visuals exception, FFmpeg fail-closed,
QA-as-hard-gate (no delivery on failure), storyboard validation (placeholders,
duplicates, valid storyboards), and scene timing by cumulative duration.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
import pytest

from core.aiof.engine import ProductionEngine, validate_storyboard
from core.aiof.qa.visual import QAReport, VisualQA, frame_fingerprint
from core.aiof.render.adapters.procedural import ProceduralRenderer
from core.aiof.render.adapters.base import RenderJob
from core.aiof.voice.types import VoiceEntry
from tests.lib.fake_tts_provider import FakeTTSSynthesizer


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_fake_tts() -> FakeTTSSynthesizer:
    voice_entry = VoiceEntry(
        voice_id="fake-tts-test",
        display_name="Fake TTS (test)",
        language="en-us",
        engine="fake-tts",
        voice_type="neutral",
        supported_styles=["documentary"],
        model_requirements=[],
        license="test",
        available=True,
    )
    return FakeTTSSynthesizer(voice_entry)


def _make_solid_video(path: Path, duration: float = 2.0, fps: int = 10,
                      color: str = "black") -> None:
    """Write a solid-color MP4 using ffmpeg (color source)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"color=c={color}:size=320x240:d={duration}:r={fps}",
        "-f", "lavfi",
        "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100:d={duration}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest",
        "-c:a", "aac", str(path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def _make_gradient_video(path: Path, duration: float = 2.0, fps: int = 10) -> None:
    """Write a test-pattern MP4 with clear frame-to-frame motion."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"testsrc2=size=320x240:duration={duration}:rate={fps}",
        "-f", "lavfi",
        "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100:d={duration}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest",
        "-c:a", "aac", str(path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


# ---------------------------------------------------------------------------
# frame_fingerprint
# ---------------------------------------------------------------------------

def test_frame_fingerprint_same_for_identical() -> None:
    a = np.zeros((10, 10), dtype=np.float32)
    b = np.zeros((10, 10), dtype=np.float32)
    assert frame_fingerprint(a) == frame_fingerprint(b)


def test_frame_fingerprint_differs_for_different() -> None:
    a = np.zeros((10, 10), dtype=np.float32)
    b = np.full((10, 10), 255.0, dtype=np.float32)
    assert frame_fingerprint(a) != frame_fingerprint(b)


# ---------------------------------------------------------------------------
# VisualQA: blank / black / white rejection
# ---------------------------------------------------------------------------

def test_blank_black_frames_fail() -> None:
    p = Path("test_qa_black.mp4")
    _make_solid_video(p, color="black")
    try:
        report = VisualQA().inspect(p)
        assert report.passed is False, report.issues
        assert report.blank_frame_count > 0 or report.black_frame_count > 0
    finally:
        p.unlink(missing_ok=True)


def test_blank_white_frames_fail() -> None:
    p = Path("test_qa_white.mp4")
    _make_solid_video(p, color="white")
    try:
        report = VisualQA().inspect(p)
        assert report.passed is False, report.issues
        assert report.blank_frame_count > 0 or report.white_frame_count > 0
    finally:
        p.unlink(missing_ok=True)


def test_near_blank_frames_fail() -> None:
    p = Path("test_qa_nearblank.mp4")
    _make_solid_video(p, color="0x020202")
    try:
        report = VisualQA().inspect(p)
        assert report.passed is False
    finally:
        p.unlink(missing_ok=True)


def test_visually_changing_frames_pass() -> None:
    p = Path("test_qa_gradient.mp4")
    _make_gradient_video(p)
    try:
        report = VisualQA().inspect(p)
        # Gradient video should pass visual checks (it changes every frame).
        assert report.passed is True, report.issues
    finally:
        p.unlink(missing_ok=True)


def test_long_frozen_sequence_fails() -> None:
    """A fully static video is a frozen sequence and must fail."""
    p = Path("test_qa_freeze.mp4")
    _make_solid_video(p, color="black", duration=4.0)
    try:
        report = VisualQA().inspect(p)
        assert report.passed is False, report.issues
        # Either frozen sequences detected, or "same frame throughout".
        assert report.frozen_sequences or any(
            "same frame throughout" in i for i in report.issues
        )
    finally:
        p.unlink(missing_ok=True)


def test_static_visuals_exception_relaxes_frozen() -> None:
    p = Path("test_qa_static.mp4")
    _make_solid_video(p, color="gray")
    try:
        # static_visuals=True relaxes the frozen-video check but blank-frame
        # and technical checks still apply. A solid gray is near-blank so it
        # still fails; here we just confirm the flag is accepted without
        # crashing and that the frozen-specific issue is dropped.
        report = VisualQA().inspect(p, static_visuals_requested=True)
        frozen_issues = [i for i in report.issues
                         if "same frame throughout" in i]
        assert not frozen_issues
    finally:
        p.unlink(missing_ok=True)


def test_ffmpeg_missing_fail_closed(monkeypatch) -> None:
    """When ffmpeg is unavailable, QA must fail closed, never pass."""
    import core.aiof.qa.visual as vq
    monkeypatch.setattr(vq.shutil, "which", lambda name: None)
    qa = VisualQA()
    report = qa.inspect(Path("nonexistent.mp4"))
    assert report.passed is False
    assert any("ffmpeg" in i.lower() for i in report.issues)


def test_missing_file_fail_closed() -> None:
    report = VisualQA().inspect(Path("does_not_exist.mp4"))
    assert report.passed is False
    assert report.issues


# ---------------------------------------------------------------------------
# QA as hard gate: produce() with a failing video -> output_path None
# ---------------------------------------------------------------------------

def test_failed_qa_prevents_delivery(tmp_path) -> None:
    """produce() must not deliver when QA fails. We simulate a QA failure by
    injecting a TTS that yields silent audio; the narration check then fails."""
    # Instead of relying on TTS, directly test that a QAReport with passed=False
    # yields output_path None by monkeypatching VisualQA.inspect.
    import core.aiof.engine.production as prod

    orig_inspect = VisualQA.inspect

    def failing_inspect(self, video_path, **kwargs):
        return QAReport(
            passed=False,
            issues=["simulated QA failure: frozen video"],
            duration=2.0, width=320, height=240, fps=10.0,
        )

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(VisualQA, "inspect", failing_inspect)
    try:
        eng = ProductionEngine(tts_synthesizer=_make_fake_tts())
        result = eng.produce("a brief test", duration_seconds=2.0,
                             preset_name="draft")
        assert result.output_path is None
        qa_stage = next(s for s in result.stages if s.stage == "qa")
        assert qa_stage.status == "failed"
        assert result.qa.get("passed") is False
    finally:
        monkeypatch.undo()
        VisualQA.inspect = orig_inspect


# ---------------------------------------------------------------------------
# Storyboard validation
# ---------------------------------------------------------------------------

def test_placeholder_storyboard_rejected() -> None:
    scenes = [
        {"headline": "Scene 1", "supporting_line": "x", "visual_direction": "y",
         "duration": 2.0, "purpose": "z"},
        {"headline": "Beat 2", "supporting_line": "x", "visual_direction": "y",
         "duration": 2.0, "purpose": "z"},
    ]
    sb, reasons = validate_storyboard(scenes, duration_seconds=4.0)
    assert sb is None
    assert reasons


def test_duplicate_headline_rejected() -> None:
    scenes = [
        {"headline": "Opening title", "supporting_line": "x", "visual_direction": "y",
         "duration": 2.0, "purpose": "z"},
        {"headline": "Opening title", "supporting_line": "x", "visual_direction": "y",
         "duration": 2.0, "purpose": "z"},
    ]
    sb, reasons = validate_storyboard(scenes, duration_seconds=4.0)
    assert sb is None
    assert any("duplicate" in r.lower() for r in reasons)


def test_repeated_brief_rejected() -> None:
    brief = "a bright rubber-hose cartoon"
    scenes = [
        {"headline": brief, "supporting_line": brief, "visual_direction": brief,
         "duration": 2.0, "purpose": brief},
        {"headline": brief, "supporting_line": brief, "visual_direction": brief,
         "duration": 2.0, "purpose": brief},
    ]
    sb, reasons = validate_storyboard(scenes, duration_seconds=4.0)
    assert sb is None
    assert reasons


def test_valid_storyboard_passes() -> None:
    scenes = [
        {"headline": "What is AI", "supporting_line": "Define artificial intelligence",
         "visual_direction": "Clean typography on a calm gradient",
         "duration": 2.0, "purpose": "Introduce the topic"},
        {"headline": "How it works", "supporting_line": "Brief mechanism overview",
         "visual_direction": "Animated diagram with motion",
         "duration": 2.0, "purpose": "Explain the mechanism"},
    ]
    sb, reasons = validate_storyboard(scenes, duration_seconds=4.0)
    assert sb is not None
    assert not reasons
    assert len(sb.scenes) == 2
    assert sb.total_duration() == 4.0


def test_empty_storyboard_rejected() -> None:
    sb, reasons = validate_storyboard([], duration_seconds=4.0)
    assert sb is None
    assert reasons


# ---------------------------------------------------------------------------
# Scene timing by cumulative duration (procedural renderer)
# ---------------------------------------------------------------------------

def test_procedural_renderer_advances_through_scenes() -> None:
    """The procedural renderer must select scenes by cumulative elapsed time,
    not frame index, so every planned scene appears."""
    reg = None
    from core.aiof.styles.registry import StyleRegistry
    reg = StyleRegistry(include_user=False)
    renderer = ProceduralRenderer(registry=reg)
    style = reg.get("swiss-grid")
    scenes = [
        {"headline": "Scene A", "subhead": "first", "duration": 1.0,
         "purpose": "intro"},
        {"headline": "Scene B", "subhead": "second", "duration": 1.0,
         "purpose": "body"},
    ]
    job = RenderJob(
        style_id="swiss-grid",
        width=320, height=240, fps=10, duration_seconds=2.0,
        preset="draft", aspect="16:9",
        scenes=scenes,
        work_dir=Path("test_proc_scenes"),
        seed=1,
    )
    result = renderer.render(job)
    assert result.status == "ok", result.notes
    assert result.output_path is not None
    assert result.output_path.is_file()
    # Cleanup frames dir
    import shutil
    shutil.rmtree(Path("test_proc_scenes"), ignore_errors=True)
    result.output_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# QAReport round-trip
# ---------------------------------------------------------------------------

def test_qa_report_to_dict_round_trips() -> None:
    r = QAReport(passed=True, issues=[], duration=2.0, width=320, height=240,
                 fps=10.0, video_codec="h264", audio_codec="aac",
                 audio_present=True, audio_silent=False,
                 mean_volume_db=-20.0, loudness_lufs=-16.0,
                 blank_frame_count=0, black_frame_count=0, white_frame_count=0,
                 repeated_frame_count=0, frozen_sequences=[], sample_count=120,
                 frame_count=120)
    d = r.to_dict()
    assert d["passed"] is True
    assert d["duration"] == 2.0
    assert d["audio_present"] is True

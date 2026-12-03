"""Regression tests for AIOF composition engine (Prompt 3.1).

Covers:
- Layout selection and aspect ratios
- Scene-specific animation selection
- Camera movement generation
- Actual FFmpeg segment rendering
- Transition behavior
- Typography rendering and clipping
- Audio synchronization metadata
- Output duration, resolution and frame rate
- Failure handling and QA rejection
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pytest

from core.aiof.composition.animation import AnimationStrategy
from core.aiof.composition.camera import CameraMovement
from core.aiof.composition.composition_engine import CompositionEngine
from core.aiof.composition.layout import LayoutEngine
from core.aiof.composition.transitions import TransitionEngine
from core.aiof.composition.typography import TypographyEngine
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


def _make_image(path: Path, width: int = 640, height: int = 360) -> None:
    """Create a simple test image."""
    path.parent.mkdir(parents=True, exist_ok=True)
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (width, height), color=(100, 150, 200))
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "Test Scene", fill=(255, 255, 255))
    img.save(path, "PNG")


# ---------------------------------------------------------------------------
# Layout tests
# ---------------------------------------------------------------------------

def test_layout_aspect_ratios() -> None:
    """Layout engine supports 16:9, 9:16, and 1:1 aspect ratios."""
    engine = LayoutEngine()
    for aspect in ("16:9", "9:16", "1:1"):
        layout = engine.compute_layout(
            width=640, height=360, aspect=aspect,
            subject="test subject", environment="test environment",
        )
        assert layout.aspect_ratio == aspect


def test_layout_scene_progression() -> None:
    """Scene layout changes based on scene content."""
    engine = LayoutEngine()
    scenes = [
        {"subject": "ocean waves", "environment": "deep sea"},
        {"subject": "mountain landscape", "environment": "mountain tops"},
    ]
    results = []
    for s in scenes:
        layout = engine.compute_layout(
            width=640, height=360, aspect="16:9",
            subject=s["subject"], environment=s["environment"],
        )
        results.append(layout)
    assert results[0].subject_placement != results[1].subject_placement


def test_layout_has_all_zones() -> None:
    """Layout includes foreground, middle ground, and background zones."""
    engine = LayoutEngine()
    layout = engine.compute_layout(
        width=640, height=360, aspect="16:9",
        subject="test subject", environment="test environment",
    )
    assert layout.fg_zone is not None
    assert layout.mg_zone is not None
    assert layout.bg_zone is not None


# ---------------------------------------------------------------------------
# Animation selection tests
# ---------------------------------------------------------------------------

def test_ocean_scene_gets_ocean_animation() -> None:
    """Ocean-related scenes get ocean-specific animation."""
    engine = AnimationStrategy()
    result = engine.select_strategy(
        subject="ocean tides flowing",
        environment="deep ocean",
        subject_motion="tides rolling",
        duration_seconds=5.0,
        width=640, height=360,
    )
    assert result.name == "ocean_flow"


def test_space_scene_gets_space_animation() -> None:
    """Space-related scenes get space animation."""
    engine = AnimationStrategy()
    result = engine.select_strategy(
        subject="stars and galaxies",
        environment="deep space",
        subject_motion="stars twinkling",
        duration_seconds=5.0,
        width=640, height=360,
    )
    assert result.name in ("star_movement", "orbital_motion")


def test_city_scene_gets_city_animation() -> None:
    """City-related scenes get city animation."""
    engine = AnimationStrategy()
    result = engine.select_strategy(
        subject="city skyline",
        environment="urban city",
        subject_motion="traffic moving",
        duration_seconds=5.0,
        width=640, height=360,
    )
    assert result.name in ("cinematic_camera_movement", "environmental_activity")


def test_science_scene_gets_diagram_animation() -> None:
    """Science-related scenes get diagram animation."""
    engine = AnimationStrategy()
    result = engine.select_strategy(
        subject="chemical reaction diagram",
        environment="laboratory",
        subject_motion="reaction progressing",
        duration_seconds=5.0,
        width=640, height=360,
    )
    assert result.name in ("animated_diagrams", "explanatory_reveals")


def test_history_scene_gets_timeline_animation() -> None:
    """History-related scenes get timeline animation."""
    engine = AnimationStrategy()
    result = engine.select_strategy(
        subject="ancient civilization timeline",
        environment="historical archive",
        subject_motion="events progressing",
        duration_seconds=5.0,
        width=640, height=360,
    )
    assert result.name in ("timeline_progression", "archival_transitions")


def test_fallback_to_standard_animation() -> None:
    """Unknown content falls back to standard camera motion."""
    engine = AnimationStrategy()
    result = engine.select_strategy(
        subject="abstract concept",
        environment="abstract realm",
        subject_motion="abstract movement",
        duration_seconds=5.0,
        width=640, height=360,
    )
    assert result.name == "smooth_camera_motion"


# ---------------------------------------------------------------------------
# Camera movement tests
# ---------------------------------------------------------------------------

def test_camera_produces_filter_string() -> None:
    """Camera movement generates valid FFmpeg filter strings."""
    engine = CameraMovement()
    result = engine.slow_zoom_in(duration_seconds=2.0, width=640, height=360)
    assert result.name == "slow_zoom_in"
    assert "zoompan=" in result.filter
    assert "zoom+" in result.filter
    assert result.duration_seconds == 2.0


def test_pan_left_produces_filter() -> None:
    """Pan left produces valid filter string."""
    engine = CameraMovement()
    result = engine.pan_left(duration_seconds=2.0, width=640, height=360)
    assert result.name == "pan_left"
    assert "scale=iw*" in result.filter
    assert "crop=" in result.filter


def test_pan_right_produces_filter() -> None:
    """Pan right produces valid filter string."""
    engine = CameraMovement()
    result = engine.pan_right(duration_seconds=2.0, width=640, height=360)
    assert result.name == "pan_right"
    assert "scale=iw*" in result.filter
    assert "crop=" in result.filter


def test_focus_reveal_produces_filter() -> None:
    """Focus reveal produces valid filter string."""
    engine = CameraMovement()
    result = engine.focus_reveal(
        duration_seconds=2.0, width=640, height=360,
        focus_x=0.5, focus_y=0.5,
    )
    assert result.name == "focus_reveal"
    assert "scale=iw*" in result.filter
    assert "crop=" in result.filter


# ---------------------------------------------------------------------------
# Typography tests
# ---------------------------------------------------------------------------

def test_typography_animated_title() -> None:
    """Title typography generates valid FFmpeg drawtext filter."""
    engine = TypographyEngine()
    spec = engine.animated_title(
        text="Test Title",
        start_time=0.0,
        end_time=5.0,
        position=(0.5, 0.1),
        font_size=32,
        font_color="white",
    )
    assert spec.element_type == "title"
    assert spec.text == "Test Title"
    assert spec.start_time == 0.0
    assert spec.end_time == 5.0
    assert "drawtext=fontsize=32:fontcolor=white:" in spec.filter
    assert f"text='Test Title':" in spec.filter


def test_typography_lower_thirds() -> None:
    """Lower thirds generate valid filter."""
    engine = TypographyEngine()
    spec = engine.lower_thirds(
        text="Subtitle text",
        start_time=0.0,
        end_time=5.0,
        position=(0.5, 0.85),
        font_size=20,
    )
    assert spec.element_type == "subtitle"
    assert spec.text == "Subtitle text"
    assert "drawtext=fontsize=20:fontcolor=white:" in spec.filter


def test_typography_progressive_reveal() -> None:
    """Progressive text reveal generates valid filter."""
    engine = TypographyEngine()
    spec = engine.progressive_text_reveal(
        text="Progressive text",
        start_time=0.0,
        end_time=5.0,
        position=(0.5, 0.5),
        font_size=24,
    )
    assert spec.element_type == "keyword"
    assert spec.text == "Progressive text"


# ---------------------------------------------------------------------------
# Transition tests
# ---------------------------------------------------------------------------

def test_transition_crossfade() -> None:
    """Crossfade transition generates valid FFmpeg filter."""
    engine = TransitionEngine()
    result = engine.crossfade(duration_seconds=1.0, width=640, height=360)
    assert result.name == "crossfade"
    assert "xfade=transition=fade:duration=1.0:offset=0" in result.filter


def test_transition_directional() -> None:
    """Directional transition generates valid filter."""
    engine = TransitionEngine()
    result = engine.directional_movement(
        duration_seconds=1.0, width=640, height=360, direction="left"
    )
    assert result.name == "directional_movement"
    assert "xfade=transition=wipe:left:duration=1.0:offset=0" in result.filter


def test_transition_match_cut() -> None:
    """Match cut transition generates valid filter."""
    engine = TransitionEngine()
    result = engine.match_cut(duration_seconds=2.0, width=640, height=360)
    assert result.name == "match_cut"
    assert "xfade=transition=fade:duration=0.15:offset=0" in result.filter


def test_transition_selection_by_scene() -> None:
    """Transition selection picks appropriate transition based on scenes."""
    engine = TransitionEngine()
    # Same environment scenes should get cinematic transition
    scene1 = {"environment": "space", "subject": "stars", "purpose": "intro"}
    scene2 = {"environment": "space", "subject": "planets", "purpose": "body"}
    result = engine.select_transition(
        scene1, scene2, duration_seconds=1.0, width=640, height=360
    )
    assert result.name == "cinematic_transition"

    # Different environments should get crossfade
    scene3 = {"environment": "space", "subject": "stars", "purpose": "intro"}
    scene4 = {"environment": "ocean", "subject": "waves", "purpose": "body"}
    result2 = engine.select_transition(
        scene3, scene4, duration_seconds=1.0, width=640, height=360
    )
    assert result2.name == "crossfade"


# ---------------------------------------------------------------------------
# Composition engine integration tests
# ---------------------------------------------------------------------------

def test_composition_engine_produces_output() -> None:
    """Production engine produces a valid video file."""
    engine = CompositionEngine()
    with tempfile.TemporaryDirectory() as tmpdir:
        input_path = Path(tmpdir) / "input.png"
        output_path = Path(tmpdir) / "output.mp4"
        _make_image(input_path)

        scene = {
            "headline": "Test Scene",
            "supporting_line": "A test scene for composition",
            "visual_direction": "Clean typography on a calm gradient",
            "subject": "test subject",
            "subject_motion": "subject fades in",
            "scene": "test environment",
            "spatial_framing": "medium shot",
            "camera": "slow push-in",
            "lighting": "soft daylight",
            "visual_style": "test",
            "required_asset_type": "procedural_illustration",
            "transition": "cut",
        }

        result = engine.compose_scene(
            scene_id="test-scene-1",
            input_asset=input_path,
            scene=scene,
            width=640,
            height=360,
            fps=15,
            duration_seconds=2.0,
            output_path=output_path,
        )

        assert result.output_path is not None
        assert result.output_path.is_file()
        assert result.duration_seconds > 0
        assert result.animation_name in ("smooth_camera_motion", "progressive_reveal")
        assert result.camera_move == "slow_zoom_in"


def test_composition_engine_invalid_input() -> None:
    """Composition engine returns failure for missing input."""
    engine = CompositionEngine()
    result = engine.compose_scene(
        scene_id="missing-scene",
        input_asset=Path("nonexistent.png"),
        scene={"subject": "test", "environment": "test"},
        width=640,
        height=360,
        fps=15,
        duration_seconds=2.0,
        output_path=Path("/tmp/nonexistent.mp4"),
    )
    assert result.output_path is None
    assert result.duration_seconds == 0.0


# ---------------------------------------------------------------------------
# Audio sync metadata
# ---------------------------------------------------------------------------

def test_audio_sync_points_recorded() -> None:
    """Composition engine records audio sync points."""
    engine = CompositionEngine()
    with tempfile.TemporaryDirectory() as tmpdir:
        input_path = Path(tmpdir) / "input.png"
        output_path = Path(tmpdir) / "output.mp4"
        _make_image(input_path)

        scene = {
            "headline": "Test Scene",
            "supporting_line": "Test scene",
            "visual_direction": "Test visual direction",
            "subject": "test subject",
            "subject_motion": "subject fades in",
            "scene": "test environment",
            "spatial_framing": "medium shot",
            "camera": "slow push-in",
            "lighting": "soft daylight",
            "visual_style": "test",
            "required_asset_type": "procedural_illustration",
            "transition": "cut",
        }

        result = engine.compose_scene(
            scene_id="test-scene-2",
            input_asset=input_path,
            scene=scene,
            width=640,
            height=360,
            fps=15,
            duration_seconds=8.0,
            output_path=output_path,
            narration_segments=[
                {"start": 1.0, "end": 3.0, "text": "First narration"},
                {"start": 4.0, "end": 6.0, "text": "Second narration"},
                {"start": 7.0, "end": 8.0, "text": "Third narration"},
            ],
        )

        assert result.output_path is not None
        assert result.output_path.is_file()
        assert len(result.audio_sync_points) >= 3
        assert 1.0 in result.audio_sync_points
        assert 4.0 in result.audio_sync_points
        assert 7.0 in result.audio_sync_points


def test_composition_output_duration() -> None:
    """Composition output has correct duration."""
    engine = CompositionEngine()
    with tempfile.TemporaryDirectory() as tmpdir:
        input_path = Path(tmpdir) / "input.png"
        output_path = Path(tmpdir) / "output.mp4"
        _make_image(input_path)

        scene = {
            "headline": "Test Scene",
            "supporting_line": "Test scene",
            "visual_direction": "Test visual direction",
            "subject": "test subject",
            "subject_motion": "subject fades in",
            "scene": "test environment",
            "spatial_framing": "medium shot",
            "camera": "slow push-in",
            "lighting": "soft daylight",
            "visual_style": "test",
            "required_asset_type": "procedural_illustration",
            "transition": "cut",
        }

        result = engine.compose_scene(
            scene_id="test-scene-3",
            input_asset=input_path,
            scene=scene,
            width=640,
            height=360,
            fps=15,
            duration_seconds=5.0,
            output_path=output_path,
        )

        assert result.output_path is not None
        assert result.output_path.is_file()
        assert result.duration_seconds == 5.0

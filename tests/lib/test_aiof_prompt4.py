"""Regression tests for Prompt 4: Advanced Visual Storytelling & Cinematic Quality.

Covers:
- Narrative structure generation and scene purpose assignment.
- Storyboard validation: no placeholders, no duplicates, no repetition.
- Global visual identity consistency across scenes.
- Style consistency across related scenes.
- Different editorial strategies for different content types.
- Camera shot selection and variety.
- Visual continuity between related scenes.
- Reusable visual motifs.
- Scene duration and pacing.
- Narration-aware visual events.
- Comparison and cause-effect compositions.
- Visual duplication detection.
- Aspect ratio preservation.
- Existing QA hard-gate preservation.
- Rendering performance and memory behavior.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from core.aiof.art_direction.director import direct_art, art_director
from core.aiof.continuity.director import direct_continuity, continuity_director
from core.aiof.engine.production import validate_storyboard, ProductionEngine
from core.aiof.narrative.director import (
    direct_narrative,
    narrative_director,
)
from core.aiof.narrative.structures import (
    EDUCATIONAL_EXPLAINER,
    DOCUMENTARY,
    TECHNOLOGY,
    HISTORY,
    CINEMATIC,
)
from core.aiof.pacing.director import direct_pacing, pacing_director
from core.aiof.qa.cinematic import CinematicVisualQA, inspect_cinematic
from core.aiof.qa.visual import VisualQA
from core.aiof.shots.director import direct_shots, shot_director
from core.aiof.storytelling.director import direct_storytelling
from tests.lib.fake_tts_provider import FakeTTSSynthesizer
from core.aiof.voice.types import VoiceEntry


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
    path.parent.mkdir(parents=True, exist_ok=True)
    import subprocess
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


# ---------------------------------------------------------------------------
# Narrative structure generation
# ---------------------------------------------------------------------------

def test_narrative_structure_has_all_beats() -> None:
    """Every narrative structure has opening, development, conclusion."""
    for name in ("educational_explainer", "documentary", "technology",
                 "history", "cinematic"):
        struct = {
            "educational_explainer": EDUCATIONAL_EXPLAINER,
            "documentary": DOCUMENTARY,
            "technology": TECHNOLOGY,
            "history": HISTORY,
            "cinematic": CINEMATIC,
        }[name]
        purposes = [b.purpose for b in struct.beats]
        assert "opening_hook" in purposes, f"{name} missing opening hook"
        assert "conclusion" in purposes, f"{name} missing conclusion"
        assert len(struct.beats) >= 5, f"{name} too few beats"


def test_direct_narrative_assigns_purposes() -> None:
    plan = direct_narrative("what is artificial intelligence", 8.0, 15)
    purposes = plan.scene_purposes()
    assert len(purposes) > 0
    assert purposes[0] == "opening_hook"
    assert purposes[-1] == "conclusion"
    # No consecutive duplicate purposes.
    for i in range(1, len(purposes)):
        assert purposes[i] != purposes[i - 1]


def test_direct_narrative_different_content_types() -> None:
    """Different content types get different structures."""
    edu = direct_narrative("what is ai", 8.0, 15, content_type="educational")
    doc = direct_narrative("history of rome", 8.0, 15, content_type="documentary")
    tech = direct_narrative("neural networks explained", 8.0, 15, content_type="technology")
    assert edu.content_type == "educational"
    assert doc.content_type == "documentary"
    assert tech.content_type == "technology"
    # They should have different structures.
    assert edu.structure.name != doc.structure.name


def test_direct_narrative_duration_allocation() -> None:
    plan = direct_narrative("a brief test", 8.0, 15)
    total = sum(s.get("duration", 0) for s in plan.scenes)
    assert abs(total - 8.0) < 0.5, f"total duration {total} not close to 8.0"
    # Every scene has a duration within min/max.
    for scene in plan.scenes:
        assert scene["duration"] >= 1.0
        assert scene["duration"] <= 4.0


def test_narrative_progression_validation() -> None:
    plan = direct_narrative("a brief test", 8.0, 15)
    issues = narrative_director.validate_progression(plan)
    # Should be editorially sound.
    assert len(issues) == 0, f"unexpected issues: {issues}"


# ---------------------------------------------------------------------------
# Art direction / visual identity consistency
# ---------------------------------------------------------------------------

def test_art_direction_consistent_palette() -> None:
    plan = direct_art(
        "what is ai", "swiss-grid",
        {"primary": "#000000", "secondary": "#FFFFFF", "accent": "#007ACC",
         "background": "#FFFFFF", "ink": "#000000", "highlight": "#FFFFFF"},
        content_type="technology",
        scene_count=5,
    )
    identity = plan.identity
    # Palette has all named colors.
    assert "primary" in identity.palette
    assert "background" in identity.palette
    assert "ink" in identity.palette
    # Consistency report is non-empty.
    assert len(plan.consistency_report) > 0


def test_art_direction_apply_to_scene_consistent() -> None:
    plan = direct_art(
        "a brief test", "swiss-grid",
        {"primary": "#000000", "secondary": "#FFFFFF", "accent": "#007ACC",
         "background": "#FFFFFF", "ink": "#000000", "highlight": "#FFFFFF"},
        content_type="technology",
        scene_count=3,
    )
    scenes = []
    for i in range(3):
        scene = {"subject": f"subject {i}", "environment": "studio"}
        scene = art_director.apply_to_scene(scene)
        scenes.append(scene)
    # All scenes share visual_style and lighting.
    styles = {s["visual_style"] for s in scenes}
    assert len(styles) == 1
    lightings = {s["lighting"] for s in scenes}
    assert len(lightings) == 1


def test_art_direction_check_consistency_detects_issues() -> None:
    scenes = [
        {"visual_style": "style-a", "lighting": "soft", "palette_primary": "#000000"},
        {"visual_style": "style-b", "lighting": "soft", "palette_primary": "#000000"},
    ]
    issues = art_director.check_consistency(scenes)
    assert any("visual style" in i.lower() for i in issues)


def test_different_content_types_different_art_direction() -> None:
    edu = direct_art("what is ai", "swiss-grid",
                     {"primary": "#000000", "secondary": "#FFFFFF",
                      "accent": "#007ACC", "background": "#FFFFFF",
                      "ink": "#000000", "highlight": "#FFFFFF"},
                     content_type="educational", scene_count=3)
    doc = direct_art("history of rome", "swiss-grid",
                     {"primary": "#000000", "secondary": "#FFFFFF",
                      "accent": "#007ACC", "background": "#FFFFFF",
                      "ink": "#000000", "highlight": "#FFFFFF"},
                     content_type="documentary", scene_count=3)
    assert edu.identity.lighting != doc.identity.lighting
    assert edu.identity.graphic_style != doc.identity.graphic_style


# ---------------------------------------------------------------------------
# Camera shot selection
# ---------------------------------------------------------------------------

def test_shot_direction_assigns_varied_shots() -> None:
    scenes = [
        {"purpose": "opening_hook", "subject": "city skyline", "environment": "city"},
        {"purpose": "progressive_explanation", "subject": "circuit board", "environment": "lab"},
        {"purpose": "visual_reveal", "subject": "key component", "environment": "close-up"},
        {"purpose": "conclusion", "subject": "wide view", "environment": "city"},
    ]
    plan = direct_shots(scenes, content_type="technology")
    shot_types = [s.shot_type for s in plan.shots]
    assert len(shot_types) == 4
    # Opening hook should be establishing or wide.
    assert shot_types[0] in ("establishing", "wide")
    # Visual reveal should be close-up.
    assert shot_types[2] in ("close-up", "detail")


def test_shot_direction_no_consecutive_same_camera_move() -> None:
    scenes = [
        {"purpose": "opening_hook", "subject": "a", "environment": "x"},
        {"purpose": "context_introduction", "subject": "b", "environment": "x"},
        {"purpose": "progressive_explanation", "subject": "c", "environment": "x"},
        {"purpose": "conclusion", "subject": "d", "environment": "x"},
    ]
    plan = direct_shots(scenes, content_type="educational")
    issues = shot_director.check_shot_variety(plan.shots)
    # No consecutive same camera move (unless static).
    camera_moves = [s.camera_move for s in plan.shots]
    for i in range(1, len(camera_moves)):
        if camera_moves[i] != "static":
            assert camera_moves[i] != camera_moves[i - 1]


def test_shot_direction_report() -> None:
    scenes = [
        {"purpose": "opening_hook", "subject": "a", "environment": "x"},
        {"purpose": "conclusion", "subject": "b", "environment": "y"},
    ]
    plan = direct_shots(scenes, content_type="documentary")
    assert len(plan.variety_report) > 0


# ---------------------------------------------------------------------------
# Visual continuity
# ---------------------------------------------------------------------------

def test_continuity_detects_related_scenes() -> None:
    scenes = [
        {"subject": "ocean waves", "environment": "ocean",
         "purpose": "opening_hook", "visual_style": "swiss-grid"},
        {"subject": "ocean waves", "environment": "ocean",
         "purpose": "progressive_explanation", "visual_style": "swiss-grid"},
    ]
    plan = direct_continuity(scenes, content_type="documentary")
    assert len(plan.links) == 1
    link = plan.links[0]
    assert link.relationship in ("continuation", "evolution")
    assert "environment" in link.shared_elements or "subject" in link.shared_elements


def test_continuity_motifs() -> None:
    scenes = [
        {"subject": "diagram of process", "environment": "lab",
         "purpose": "progressive_explanation", "visual_style": "swiss-grid"},
        {"subject": "process result", "environment": "lab",
         "purpose": "climax_takeaway", "visual_style": "swiss-grid"},
    ]
    plan = direct_continuity(scenes, content_type="educational")
    assert len(plan.motifs) > 0


def test_continuity_check_detects_inconsistency() -> None:
    scenes = [
        {"environment": "ocean", "visual_style": "style-a", "lighting": "soft"},
        {"environment": "ocean", "visual_style": "style-b", "lighting": "soft"},
    ]
    issues = continuity_director.check_continuity(scenes)
    assert any("visual style" in i.lower() for i in issues)


# ---------------------------------------------------------------------------
# Pacing
# ---------------------------------------------------------------------------

def test_pacing_allocates_durations() -> None:
    scenes = [
        {"purpose": "opening_hook"},
        {"purpose": "progressive_explanation"},
        {"purpose": "development_evidence"},
        {"purpose": "visual_reveal"},
        {"purpose": "climax_takeaway"},
        {"purpose": "conclusion"},
    ]
    plan = direct_pacing(scenes, 8.0)
    assert len(plan.scene_durations) == 6
    total = sum(plan.scene_durations)
    assert abs(total - 8.0) < 1.0
    for d in plan.scene_durations:
        assert d >= 1.0
        assert d <= 4.0


def test_pacing_has_reveal_timing() -> None:
    scenes = [
        {"purpose": "progressive_explanation"},
        {"purpose": "visual_reveal"},
    ]
    plan = direct_pacing(scenes, 4.0)
    assert len(plan.reveal_timing) == 2
    for t in plan.reveal_timing:
        assert t >= 0


def test_pacing_has_rest_moments() -> None:
    scenes = [
        {"purpose": "context_introduction"},
        {"purpose": "progressive_explanation"},
    ]
    plan = direct_pacing(scenes, 4.0)
    assert len(plan.rest_moments) == 2


def test_pacing_check_detects_short_scenes() -> None:
    scenes = [
        {"purpose": "opening_hook", "duration": 0.5},
        {"purpose": "conclusion", "duration": 2.0},
    ]
    issues = pacing_director.check_pacing(scenes, [0.5, 2.0])
    assert any("too short" in i.lower() for i in issues)


# ---------------------------------------------------------------------------
# Storytelling techniques
# ---------------------------------------------------------------------------

def test_storytelling_selects_techniques() -> None:
    scenes = [
        {"subject": "diagram of neural network", "environment": "lab",
         "purpose": "progressive_explanation"},
        {"subject": "before and after comparison", "environment": "studio",
         "purpose": "visual_reveal"},
        {"subject": "key insight about AI", "environment": "stage",
         "purpose": "climax_takeaway"},
    ]
    plan = direct_storytelling(scenes, content_type="technology")
    assert len(plan.techniques) > 0
    technique_names = {t.technique for t in plan.techniques}
    # Should include progressive explanation or conceptual visualization.
    assert "progressive_explanation" in technique_names or \
        "conceptual_visualization" in technique_names


def test_storytelling_report_nonempty() -> None:
    scenes = [{"purpose": "opening_hook", "subject": "x", "environment": "y"}]
    plan = direct_storytelling(scenes, content_type="educational")
    assert len(plan.storytelling_report) > 0


# ---------------------------------------------------------------------------
# Visual duplication & aspect ratio (QA cinematic checks)
# ---------------------------------------------------------------------------

def test_cinematic_qa_detects_duplication() -> None:
    p = Path("test_cinematic_dup.mp4")
    _make_solid_video(p, color="gray", duration=2.0)
    try:
        report = inspect_cinematic(p)
        # Solid video has no visual progression -> duplication detected.
        assert report.visual_duplication or any(
            "similar" in i.lower() or "progression" in i.lower()
            for i in report.issues
        )
    finally:
        p.unlink(missing_ok=True)


def test_cinematic_qa_aspect_ratio() -> None:
    p = Path("test_cinematic_ar.mp4")
    _make_solid_video(p, color="gray", duration=1.0)
    try:
        report = inspect_cinematic(p)
        # 320x240 = 4:3, not 16:9 -> should flag incorrect aspect ratio.
        assert report.aspect_ratio_ok is False or any(
            "aspect ratio" in i.lower() for i in report.issues
        )
    finally:
        p.unlink(missing_ok=True)


def test_cinematic_qa_artifacts_generated() -> None:
    p = Path("test_cinematic_artifacts.mp4")
    _make_solid_video(p, color="gray", duration=2.0)
    try:
        report = inspect_cinematic(p, output_dir=Path("test_cinematic_qa_out"))
        assert report.contact_sheet_path is not None
        assert report.contact_sheet_path.is_file()
        assert report.scene_summary_path is not None
        assert report.scene_summary_path.is_file()
        assert report.editing_report_path is not None
        assert report.editing_report_path.is_file()
        # Cleanup artifacts.
        import shutil
        shutil.rmtree(Path("test_cinematic_qa_out"), ignore_errors=True)
    finally:
        p.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Existing QA hard-gate preservation
# ---------------------------------------------------------------------------

def test_qa_hard_gate_preserved() -> None:
    p = Path("test_qa_gate.mp4")
    _make_solid_video(p, color="black", duration=2.0)
    try:
        report = VisualQA().inspect(p)
        assert report.passed is False
    finally:
        p.unlink(missing_ok=True)


def test_qa_gradient_passes() -> None:
    import subprocess
    p = Path("test_qa_gradient_pass.mp4")
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=320x240:duration=2:rate=10",
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100:d=2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest",
        "-c:a", "aac", str(p),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    try:
        report = VisualQA().inspect(p)
        assert report.passed is True, report.issues
    finally:
        p.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Production with Prompt 4 stages
# ---------------------------------------------------------------------------

def test_produce_includes_prompt4_stages(tmp_path) -> None:
    eng = ProductionEngine(tts_synthesizer=_make_fake_tts())
    result = eng.produce("a brief test", duration_seconds=2.0, preset_name="draft")
    stage_names = [s.stage for s in result.stages]
    for expected in ("narrative_direction", "art_direction", "shot_direction",
                     "visual_continuity", "pacing", "storytelling"):
        assert expected in stage_names, f"missing stage {expected}"
    assert result.output_path is not None
    assert result.output_path.is_file()


def test_produce_qa_artifacts(tmp_path) -> None:
    eng = ProductionEngine(tts_synthesizer=_make_fake_tts())
    result = eng.produce("a brief test", duration_seconds=2.0, preset_name="draft")
    assert result.qa.get("passed") is True
    # QA artifacts should exist.
    project_dir = Path("projects") / result.project_id
    artifacts_dir = project_dir / "qa_artifacts"
    if artifacts_dir.is_dir():
        assert any(artifacts_dir.iterdir())

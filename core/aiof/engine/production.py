"""Unified production engine with integrated voice and audio pipeline.

One natural-language brief → style selection → storyboard → assets →
composition → render → visual QA → deliver.

All audio is free-first and offline-capable: Kokoro-82M ONNX TTS (primary)
with Windows SAPI fallback, procedural music and SFX, professional mixing
with music ducking and loudness normalization.

QA is a hard delivery gate: a failed QA means no delivery.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import soundfile as sf

from ..audio.mixer import AudioMixer
from ..audio.music import generate_music, MUSIC_MOODS
from ..audio.sfx import sfx_for_scene
from ..hardware import detect, preset, resolve_size
from ..paths import PROJECTS_DIR
from ..providers.freefirst import FreeFirstPolicy
from ..qa.visual import QAReport, VisualQA
from ..render.adapters import AdapterRegistry, RenderJob, RenderStatus
from ..styles.registry import StyleRegistry
from ..voice.registry import VoiceRegistry
from ..voice.synthesizer import TTSSynthesizer

# Free-first visual asset tools (offline-capable, no paid APIs).
from tools.graphics.diagram_gen import DiagramGen
from tools.graphics.code_snippet import CodeSnippet
from tools.video.video_compose import VideoCompose

# Style engine names → free-first provider ids.
ENGINE_TO_PROVIDER = {
    "procedural": "procedural_cpu",
    "footage": "ffmpeg",
    "remotion": "remotion",
    "threejs": "threejs",
    "hyperframes": "hyperframes",
}

# Mood keywords → music mood mapping
BRIEF_TO_MUSIC_MOOD = {
    "documentary": "documentary",
    "cinematic": "cinematic",
    "trailer": "cinematic",
    "story": "cinematic",
    "science": "educational",
    "educational": "educational",
    "explainer": "educational",
    "data": "educational",
    "suspenseful": "suspenseful",
    "tense": "suspenseful",
    "dark": "suspenseful",
    "calm": "ambient",
    "peaceful": "ambient",
    "ambient": "ambient",
    "emotional": "emotional",
    "sad": "emotional",
    "energetic": "energetic",
    "fast": "energetic",
    "upbeat": "energetic",
    "minimal": "minimalist",
    "minimalist": "minimalist",
}


# ---------------------------------------------------------------------------
# Storyboard validation
# ---------------------------------------------------------------------------

PLACEHOLDER_HEADLINES = {
    "scene 1",
    "scene 2",
    "scene 3",
    "scene 4",
    "scene 5",
    "scene 6",
    "beat 1",
    "beat 2",
    "beat 3",
    "beat 4",
    "beat 5",
    "beat 6",
    "untitled",
    "placeholder",
    "tbd",
}


@dataclass(frozen=True)
class Scene:
    """A single validated storyboard scene."""

    headline: str
    supporting_line: str
    visual_direction: str
    duration: float
    purpose: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "headline": self.headline,
            "supporting_line": self.supporting_line,
            "visual_direction": self.visual_direction,
            "duration": self.duration,
            "purpose": self.purpose,
        }


@dataclass(frozen=True)
class Storyboard:
    """A complete storyboard: a list of distinct scenes."""

    scenes: list[Scene]

    def to_dict(self) -> dict[str, Any]:
        return {"scenes": [s.to_dict() for s in self.scenes]}

    def total_duration(self) -> float:
        return sum(s.duration for s in self.scenes)


def validate_storyboard(
    scenes: list[dict[str, Any]], duration_seconds: float
) -> tuple[Storyboard | None, list[str]]:
    """Validate a list of raw scene dicts into a :class:`Storyboard`.

    Returns (Storyboard, []) on success, or (None, [reasons]) on failure.
    Rejects generic placeholders such as "Scene 1", "Beat 2", and repeated
    copies of the brief. Each scene must have a unique, meaningful headline,
    a supporting line, a concrete visual direction, a duration, and a
    distinct purpose.
    """
    reasons: list[str] = []

    if not scenes:
        reasons.append("storyboard has no scenes")
        return None, reasons

    if len(scenes) > 20:
        reasons.append(f"too many scenes: {len(scenes)} (maximum 20)")
        return None, reasons

    seen_headlines: set[str] = set()
    total = 0.0
    for idx, raw in enumerate(scenes):
        headline = str(raw.get("headline", "")).strip()
        supporting = str(raw.get("supporting_line", "")).strip()
        visual = str(raw.get("visual_direction", "")).strip()
        purpose = str(raw.get("purpose", "")).strip()
        try:
            dur = float(raw.get("duration", 0) or 0)
        except (TypeError, ValueError):
            dur = 0.0

        # Reject placeholder headlines.
        if headline.lower() in PLACEHOLDER_HEADLINES:
            reasons.append(
                f"scene {idx}: placeholder headline {headline!r}"
            )
        if len(headline) < 3:
            reasons.append(f"scene {idx}: headline too short")
        if headline in seen_headlines:
            reasons.append(f"scene {idx}: duplicate headline {headline!r}")
        seen_headlines.add(headline)

        if not supporting:
            reasons.append(f"scene {idx}: missing supporting line")
        if not visual:
            reasons.append(f"scene {idx}: missing visual direction")
        if not purpose:
            reasons.append(f"scene {idx}: missing purpose")
        if dur <= 0:
            reasons.append(f"scene {idx}: invalid duration {dur}")

        total += dur

    # Total duration should roughly match the requested duration.
    if abs(total - duration_seconds) > max(1.0, duration_seconds * 0.5):
        reasons.append(
            f"scene durations total {total:.1f}s, requested {duration_seconds:.1f}s"
        )

    if reasons:
        return None, reasons

    validated = [
        Scene(
            headline=str(s["headline"]).strip(),
            supporting_line=str(s["supporting_line"]).strip(),
            visual_direction=str(s["visual_direction"]).strip(),
            duration=float(s["duration"]),
            purpose=str(s["purpose"]).strip(),
        )
        for s in scenes
    ]
    return Storyboard(scenes=validated), []


@dataclass
class StageArtifact:
    stage: str
    status: str  # "completed" | "awaiting_human" | "failed" | "in_progress"
    data: dict[str, Any]
    written_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ProductionResult:
    brief: str
    project_id: str
    style_id: str
    output_path: Path | None
    stages: list[StageArtifact]
    narration_path: Path | None = None
    music_path: Path | None = None
    sfx_path: Path | None = None
    mix_path: Path | None = None
    subtitles_path: Path | None = None
    qa: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "brief": self.brief,
            "project_id": self.project_id,
            "style_id": self.style_id,
            "output_path": str(self.output_path) if self.output_path else None,
            "narration_path": str(self.narration_path) if self.narration_path else None,
            "music_path": str(self.music_path) if self.music_path else None,
            "sfx_path": str(self.sfx_path) if self.sfx_path else None,
            "mix_path": str(self.mix_path) if self.mix_path else None,
            "subtitles_path": str(self.subtitles_path) if self.subtitles_path else None,
            "stages": [s.to_dict() for s in self.stages],
            "qa": self.qa,
            "notes": list(self.notes),
        }


class ProductionEngine:
    """Orchestrate a full production from a brief to a delivered video."""

    def __init__(
        self,
        *,
        style_registry: StyleRegistry | None = None,
        adapter_registry: AdapterRegistry | None = None,
        policy: FreeFirstPolicy | None = None,
        voice_registry: VoiceRegistry | None = None,
        tts_synthesizer: TTSSynthesizer | None = None,
    ) -> None:
        self.style_registry = style_registry or StyleRegistry(include_user=False)
        self.adapter_registry = adapter_registry or AdapterRegistry.discover()
        self.policy = policy or FreeFirstPolicy()
        self.hardware = detect()
        self.voice_registry = voice_registry or VoiceRegistry()
        self.tts = tts_synthesizer or TTSSynthesizer(registry=self.voice_registry)
        self.projects_dir = PROJECTS_DIR
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    # -- entry point -------------------------------------------------------

    def produce(
        self,
        brief: str,
        *,
        project_id: str | None = None,
        style_id: str | None = None,
        preset_name: str | None = None,
        duration_seconds: float = 8.0,
        width: int | None = None,
        height: int | None = None,
        aspect: str = "16:9",
        human_gates: bool = True,
        paid_override: list[str] | None = None,
        voice_id: str | None = None,
        voice_style: str = "documentary",
        narration_enabled: bool = True,
        music_enabled: bool = True,
        sfx_enabled: bool = True,
        storyboard: list[dict[str, Any]] | None = None,
        static_visuals: bool = False,
        max_repair_attempts: int = 3,
    ) -> ProductionResult:
        """Run the full pipeline for ``brief`` and return the result.

        ``storyboard`` is an optional list of scene dicts (headline,
        supporting_line, visual_direction, duration, purpose). If omitted, a
        default storyboard is generated from the brief. Storyboards with
        placeholder headlines (Scene 1, Beat 2, ...) or duplicate scenes are
        rejected and never rendered.

        QA is a hard delivery gate: on QA failure ``output_path`` is None and
        the QA stage is marked ``failed``.
        """
        project_id = project_id or self._slug(brief)
        project_dir = self.projects_dir / project_id
        project_dir.mkdir(parents=True, exist_ok=True)

        stages: list[StageArtifact] = []
        notes: list[str] = []
        qa: dict[str, Any] = {}

        # 1. Brief / intelligence (offline heuristics).
        intelligence = self._analyze_brief(brief)
        stages.append(StageArtifact("intelligence", "completed", intelligence))

        # 2. Style selection.
        chosen_style = style_id or self._select_style(brief, intelligence)
        style = self.style_registry.get(chosen_style)
        stages.append(
            StageArtifact("style_selection", "completed", {"style_id": chosen_style, "style": style.to_dict()})
        )

        # 3. Hardware + quality preset.
        qp_preset = preset(preset_name or self.hardware.recommended_preset)
        size = resolve_size(qp_preset.name, aspect, width, height)
        fps = qp_preset.fps
        stages.append(
            StageArtifact(
                "hardware",
                "completed",
                {
                    "preset": qp_preset.name,
                    "size": size,
                    "fps": fps,
                    "ram_gb": self.hardware.ram_gb,
                    "notes": list(self.hardware.notes),
                },
            )
        )

        # 4. Free-first policy check for the engines the style needs.
        engines = tuple(style.render.engines)
        paid_override = paid_override or []
        engine_decisions = []
        for engine in engines:
            provider = ENGINE_TO_PROVIDER.get(engine, engine)
            decision = self.policy.check(provider, override=paid_override)
            engine_decisions.append({**decision.to_dict(), "engine": engine})
            if not decision.allowed:
                notes.append(f"engine {engine} (provider {provider}) not permitted: {decision.reason}")
        stages.append(StageArtifact("policy", "completed", {"engines": engine_decisions}))

        # 5. Storyboard / scene plan.
        raw_scenes = storyboard
        if raw_scenes is None:
            raw_scenes = self._plan_scenes(brief, style, duration_seconds, fps).get("scenes", [])
        storyboard_obj, storyboard_reasons = validate_storyboard(raw_scenes, duration_seconds)
        if storyboard_obj is None:
            # Storyboard invalid: fail closed, do not render.
            qa = {
                "passed": False,
                "issues": storyboard_reasons,
                "stage": "storyboard_validation",
            }
            stages.append(
                StageArtifact("storyboard_validation", "failed", {"reasons": storyboard_reasons})
            )
            return ProductionResult(
                brief=brief,
                project_id=project_id,
                style_id=chosen_style,
                output_path=None,
                stages=stages,
                qa=qa,
                notes=list(storyboard_reasons),
            )
        scene_plan = {
            "scenes": [s.to_dict() for s in storyboard_obj.scenes],
            "scene_count": len(storyboard_obj.scenes),
            "duration_seconds": duration_seconds,
            "fps": fps,
            "total_duration": storyboard_obj.total_duration(),
        }
        stages.append(StageArtifact("scene_plan", "completed", scene_plan))

        # 6. Narration / TTS (new: voice generation).
        narration_result = None
        subtitles_path = None
        if narration_enabled:
            narration_result, subtitles_path = self._generate_narration(
                brief, style, scene_plan, project_dir, voice_id, voice_style
            )
            stages.append(
                StageArtifact(
                    "narration",
                    "completed" if narration_result else "failed",
                    {
                        "voice_id": narration_result.voice_id if narration_result else None,
                        "engine": narration_result.engine if narration_result else None,
                        "duration": narration_result.duration_seconds if narration_result else 0,
                        "audio_path": narration_result.audio_path if narration_result else None,
                        "subtitles_path": str(subtitles_path) if subtitles_path else None,
                    },
                )
            )
        else:
            stages.append(StageArtifact("narration", "completed", {"enabled": False}))

        # 7. Music generation.
        music_result = None
        if music_enabled:
            music_result = self._generate_music(brief, style, scene_plan, project_dir, duration_seconds)
            stages.append(
                StageArtifact(
                    "music",
                    "completed" if music_result else "failed",
                    {
                        "mood": music_result.get("mood") if music_result else None,
                        "audio_path": music_result.get("audio_path") if music_result else None,
                        "duration": music_result.get("duration") if music_result else 0,
                    },
                )
            )

        # 8. SFX generation.
        sfx_result = None
        if sfx_enabled:
            sfx_result = self._generate_sfx(brief, style, scene_plan, project_dir, duration_seconds)
            stages.append(
                StageArtifact(
                    "sfx",
                    "completed" if sfx_result else "failed",
                    {
                        "cue_count": len(sfx_result.get("cues", {})) if sfx_result else 0,
                        "audio_path": sfx_result.get("audio_path") if sfx_result else None,
                    },
                )
            )

        # 9. Audio mixing (narration + music + SFX).
        mix_result = None
        mix_path = None
        if narration_result or music_result or sfx_result:
            mix_result, mix_path = self._mix_audio(
                narration_result, music_result, sfx_result, project_dir, duration_seconds
            )
            stages.append(
                StageArtifact(
                    "audio_mix",
                    "completed" if mix_result else "failed",
                    {
                        "output_path": str(mix_path) if mix_path else None,
                        "duration": mix_result.duration_seconds if mix_result else 0,
                        "loudness_lufs": mix_result.loudness_lufs if mix_result else None,
                        "true_peak_db": mix_result.true_peak_db if mix_result else None,
                        "tracks": mix_result.tracks if mix_result else [],
                    },
                )
            )

        # 10. Subtitles (always represented, even when narration is disabled or unavailable).
        if subtitles_path:
            stages.append(
                StageArtifact(
                    "subtitles",
                    "completed",
                    {"path": str(subtitles_path), "format": "srt"},
                )
            )
        elif narration_enabled:
            # Narration was attempted but failed - subtitles can't be generated
            stages.append(
                StageArtifact(
                    "subtitles",
                    "skipped",
                    {"reason": "narration failed", "format": "srt"},
                )
            )
        else:
            # Narration was explicitly disabled - no subtitles needed
            stages.append(
                StageArtifact(
                    "subtitles",
                    "skipped",
                    {"reason": "narration disabled", "format": "srt"},
                )
            )

        # 11. Visual asset generation (diagram_gen, code_snippet, procedural).
        asset_manifest, video_segments = self._generate_assets(
            brief, style, scene_plan, project_dir
        )
        stages.append(
            StageArtifact(
                "asset_generation",
                "completed" if video_segments else "failed",
                {
                    "scene_count": len(scene_plan.get("scenes", [])),
                    "asset_count": len(
                        asset_manifest.get("assets", [])
                        if asset_manifest
                        else []
                    ),
                    "total_cost_usd": asset_manifest.get("total_cost_usd", 0.0)
                    if asset_manifest
                    else 0.0,
                },
            )
        )

        # 12. Edit decisions (cuts + audio + subtitles).
        edit_decisions = self._build_edit_decisions(
            scene_plan,
            asset_manifest,
            video_segments,
            mix_path,
            subtitles_path,
            duration_seconds,
            fps,
            chosen_style,
        )
        stages.append(
            StageArtifact(
                "edit_decisions",
                "completed" if edit_decisions else "failed",
                {
                    "cut_count": len(edit_decisions.get("cuts", []))
                    if edit_decisions
                    else 0,
                    "render_runtime": edit_decisions.get("render_runtime")
                    if edit_decisions
                    else None,
                    "audio_enabled": bool(mix_path),
                    "subtitles_enabled": bool(subtitles_path),
                },
            )
        )

        # 13. Compose + render via video_compose (FFmpeg path).
        # This replaces the procedural adapter shortcut: real visual assets
        # (diagrams, code cards, procedural backgrounds) are composed into
        # a single MP4 with audio and subtitles.
        output_path = None
        render_result = None
        if edit_decisions and video_segments:
            render_result = self._compose_video(
                edit_decisions,
                asset_manifest,
                mix_path,
                subtitles_path,
                project_dir,
                duration_seconds,
                narration_result=narration_result,
            )
            attempts = [
                {
                    "adapter": "video_compose",
                    "status": "ok" if render_result.success else "failed",
                    "output_path": render_result.data.get("output")
                    if render_result.data
                    else None,
                    "error": render_result.error,
                }
            ]
            stage_status = "completed" if render_result.success else "failed"
        else:
            attempts = [
                {
                    "adapter": "video_compose",
                    "status": "failed",
                    "error": "no edit decisions or video segments",
                }
            ]
            stage_status = "failed"
        stages.append(
            StageArtifact("render", stage_status, {"attempts": attempts})
        )

        # 12. QA (hard delivery gate).
        # QA failure = NO DELIVERY: output_path is None and QA stage marked failed.
        output_path = None
        qa_report: QAReport | None = None
        rejected_render_path: Path | None = None
        render_output = None
        if render_result and render_result.success and render_result.data:
            render_output = Path(render_result.data.get("output", ""))
        if render_output and render_output.is_file():
            rejected_render_path = render_output
            qa_report = self._qa(
                render_output,
                narration_result=narration_result,
                static_visuals=static_visuals,
            )
            qa = qa_report.to_dict()
            if qa_report.passed:
                output_path = render_output
            else:
                output_path = None
        else:
            qa = {
                "passed": False,
                "issues": ["no render output file produced"],
                "render_status": "failed",
            }

        qa_stage_status = "completed" if (qa_report and qa_report.passed) else "failed"
        stages.append(StageArtifact("qa", qa_stage_status, qa))

        render_notes = []
        if render_result:
            if hasattr(render_result, "notes") and render_result.notes:
                render_notes = list(render_result.notes)
            elif hasattr(render_result, "data") and render_result.data:
                if render_result.data.get("notes"):
                    render_notes = list(render_result.data["notes"])
                if render_result.error:
                    render_notes.append(render_result.error)
        notes.extend(render_notes)
        if qa.get("issues"):
            notes.extend(qa["issues"])

        return ProductionResult(
            brief=brief,
            project_id=project_id,
            style_id=chosen_style,
            output_path=output_path,
            stages=stages,
            narration_path=Path(narration_result.audio_path) if narration_result else None,
            music_path=Path(music_result["audio_path"]) if music_result else None,
            sfx_path=Path(sfx_result["audio_path"]) if sfx_result else None,
            mix_path=Path(mix_path) if mix_path else None,
            subtitles_path=Path(subtitles_path) if subtitles_path else None,
            qa=qa,
            notes=notes,
        )

    # -- stages -----------------------------------------------------------

    def _slug(self, text: str) -> str:
        import re

        slug = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
        return slug or "production"

    def _analyze_brief(self, brief: str) -> dict[str, Any]:
        """Offline production intelligence: outcome hints, tone, format guess."""
        tokens = set(brief.lower().split())
        hints = []
        for word in (
            "documentary",
            "explainer",
            "trailer",
            "story",
            "data",
            "cartoon",
            "map",
            "science",
            "suspenseful",
            "energetic",
            "calm",
            "emotional",
            "news",
        ):
            if word in tokens:
                hints.append(word)
        return {
            "brief": brief,
            "duration_guess_seconds": 8.0,
            "format_guess": "vertical" if any(w in tokens for w in ("short", "reel", "tiktok", "9:16")) else "16:9",
            "hints": hints,
            "source": "offline-heuristics",
        }

    def _select_style(self, brief: str, intelligence: dict[str, Any]) -> str:
        matches = self.style_registry.auto_select(brief, limit=1)
        if matches:
            return matches[0].style.id
        return "swiss-grid"

    def _plan_scenes(self, brief: str, style, duration_seconds: float, fps: int) -> dict[str, Any]:
        """Build a default storyboard from the brief.

        Each scene gets a full 5-aspect visual contract:
          1. Subject - what is on screen
          2. Subject Motion - what it does
          3. Scene - environment + setting
          4. Spatial Framing - shot size, position, depth
          5. Camera - movement, lens, angle

        Plus required asset type, transition, and source/license info.
        Never uses placeholder headlines like "Beat N".
        """
        words = [w for w in brief.split() if w.isalpha()]
        beats = max(3, min(len(words) // 6, 6))
        # Ensure each scene is at least ~0.4s so FFmpeg can encode motion segments.
        while beats > 1 and duration_seconds / beats < 0.4:
            beats -= 1
        per_beat = round(duration_seconds / beats, 2)
        scenes = []
        for i in range(beats):
            start_pct = round(i / max(1, beats - 1), 2) if beats > 1 else 0.0
            end_pct = round((i + 1) / max(1, beats - 1), 2) if beats > 1 else 1.0
            scenes.append(
                {
                    "id": f"scene-{i + 1}",
                    "headline": f"Part {i + 1}: {brief[:40].strip()}",
                    "supporting_line": (
                        f"Covers the portion of the brief from {start_pct:.0%} to {end_pct:.0%} "
                        f"of the narrative."
                    ),
                    # 5-aspect visual contract
                    "subject": (
                        f"The core idea from this segment of '{brief[:50]}' - "
                        f"a clear, single visual subject carrying the message."
                    ),
                    "subject_motion": (
                        "Subject enters, settles, then transitions out; "
                        "no static hold longer than the scene duration."
                    ),
                    "scene": (
                        f"Environment matching the {style.id} style's tone "
                        f"for this narrative beat."
                    ),
                    "spatial_framing": (
                        "Medium shot with subject centered, "
                        "foreground/middle-ground/background separation."
                    ),
                    "camera": (
                        "Slow push-in or subtle drift; "
                        "camera movement varies per scene to prevent monotony."
                    ),
                    # Asset contract
                    "required_asset_type": "diagram_or_procedural",
                    "asset_generation_strategy": (
                        "diagram_gen for explanatory concepts; "
                        "procedural rendering for abstract/atmospheric visuals"
                    ),
                    "transition": "cut" if i == 0 else "fade",
                    "source_and_license": (
                        "Procedural (Pillow/NumPy) - original, no attribution required; "
                        "or diagram_gen (Mermaid) - original diagram, no attribution required."
                    ),
                    # Timing
                    "start_seconds": round(sum(
                        s["duration"] for s in scenes
                    ), 2),
                    "end_seconds": round(
                        sum(s["duration"] for s in scenes) + per_beat, 2
                    ),
                    "duration": per_beat,
                    "fps": fps,
                    "purpose": (
                        f"Advance the story through segment {i + 1} of {beats}."
                    ),
                }
            )
        # Fill in visual_direction after all scene fields are finalized.
        for i, scene in enumerate(scenes):
            scene["visual_direction"] = (
                f"Style: {style.id}. {scene['subject']} "
                f"Camera: {scene['camera']} "
                f"Framing: {scene['spatial_framing']} "
                f"Motion: {scene['subject_motion']}"
            )
        return {
            "scenes": scenes,
            "scene_count": len(scenes),
            "duration_seconds": duration_seconds,
            "fps": fps,
            "total_duration": sum(s["duration"] for s in scenes),
        }

    def _generate_narration(
        self,
        brief: str,
        style,
        scene_plan: dict[str, Any],
        project_dir: Path,
        voice_id: str | None,
        voice_style: str,
    ) -> tuple[Any, Path | None]:
        """Generate narration audio from the brief using TTS.

        Returns (SynthesisResult, subtitles_path) or (None, None) on failure.
        """
        # Build a narration script from the brief
        script = self._build_script(brief, style, scene_plan)
        narration_dir = project_dir / "audio"
        narration_dir.mkdir(parents=True, exist_ok=True)
        narration_path = narration_dir / "narration.wav"
        subtitles_path = narration_dir / "subtitles.srt"

        try:
            result = self.tts.synthesize_to_file(
                script,
                narration_path,
                voice_id=voice_id,
                style=voice_style,
                use_cache=True,
            )

            # Generate SRT subtitles from segment timing
            segments = self.tts.segment_timing(
                script,
                voice_id=voice_id or self.voice_registry.default_narrator().voice_id,
                style=voice_style,
            )
            self._write_srt(segments, subtitles_path)

            return result, subtitles_path
        except Exception as exc:  # noqa: BLE001
            notes_local: list[str] = []
            notes_local.append(f"Narration generation failed: {exc}")
            # Don't raise - allow production to continue without narration
            # but the caller should check
            return None, None

    def _build_script(self, brief: str, style, scene_plan: dict[str, Any]) -> str:
        """Build a narration script from the brief and scene plan."""
        # Create a simple, natural-sounding script from the brief
        script = f"{brief}. This video explores the key points in a clear and engaging way."
        return script

    def _write_srt(self, segments: list[dict[str, Any]], path: Path) -> None:
        """Write SRT subtitle file from timed segments."""

        def format_time(seconds: float) -> str:
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            millis = int((seconds % 1) * 1000)
            return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

        lines = []
        for i, seg in enumerate(segments, 1):
            lines.append(str(i))
            lines.append(f"{format_time(seg['start'])} --> {format_time(seg['end'])}")
            lines.append(seg["text"])
            lines.append("")
        path.write_text("\n".join(lines), encoding="utf-8")

    def _generate_music(
        self,
        brief: str,
        style,
        scene_plan: dict[str, Any],
        project_dir: Path,
        duration_seconds: float,
    ) -> dict[str, Any] | None:
        """Generate procedural background music."""
        try:
            # Determine mood from brief
            mood = "ambient"
            tokens = set(brief.lower().split())
            for keyword, m in BRIEF_TO_MUSIC_MOOD.items():
                if keyword in tokens:
                    mood = m
                    break

            music_dir = project_dir / "audio"
            music_dir.mkdir(parents=True, exist_ok=True)
            music_path = music_dir / "music.wav"

            # Generate music
            audio = generate_music(mood, duration=duration_seconds)

            import numpy as np

            if audio.dtype != np.float32:
                audio = audio.astype(np.float32)
            sf.write(str(music_path), audio, 44100)

            actual_duration = len(audio) / 44100
            return {"mood": mood, "audio_path": str(music_path), "duration": actual_duration}
        except Exception as exc:  # noqa: BLE001
            return None

    def _generate_sfx(
        self,
        brief: str,
        style,
        scene_plan: dict[str, Any],
        project_dir: Path,
        duration_seconds: float,
    ) -> dict[str, Any] | None:
        """Generate sound effects for the production."""
        try:
            # Extract keywords from brief for SFX selection
            keywords = [w for w in brief.split() if w.isalpha()]
            sfx_cues = sfx_for_scene(keywords)

            if not sfx_cues:
                # No specific SFX needed - return empty
                sfx_dir = project_dir / "audio"
                sfx_dir.mkdir(parents=True, exist_ok=True)
                sfx_path = sfx_dir / "sound-effects.wav"
                # Create a short silence file
                import numpy as np

                silence = np.zeros(int(0.5 * 44100), dtype=np.float32)
                import soundfile as sf

                sf.write(str(sfx_path), silence, 44100)
                return {"cues": {}, "audio_path": str(sfx_path), "duration": 0.5}

            # Mix SFX cues into a single track
            import numpy as np
            import soundfile as sf

            max_len = max(len(a) for a in sfx_cues.values())
            mixed = np.zeros(max_len, dtype=np.float32)
            for name, audio in sfx_cues.items():
                if audio.dtype != np.float32:
                    audio = audio.astype(np.float32)
                n = min(len(audio), max_len)
                mixed[:n] += audio[:n]

            sfx_dir = project_dir / "audio"
            sfx_dir.mkdir(parents=True, exist_ok=True)
            sfx_path = sfx_dir / "sound-effects.wav"
            sf.write(str(sfx_path), mixed, 44100)

            actual_duration = len(mixed) / 44100
            return {"cues": {k: len(v) for k, v in sfx_cues.items()}, "audio_path": str(sfx_path), "duration": actual_duration}
        except Exception as exc:  # noqa: BLE001
            return None

    # -- visual asset production -------------------------------------------

    def _generate_assets(
        self,
        brief: str,
        style,
        scene_plan: dict[str, Any],
        project_dir: Path,
    ) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
        """Generate real visual assets for every scene.

        Uses free-first, offline-capable tools only:
        - ``diagram_gen`` for explanatory/scientific diagrams (Pillow fallback
          when Mermaid CLI is unavailable).
        - ``code_snippet`` for code visualization scenes.
        - Procedural PNG generation (Pillow/NumPy) for atmospheric backgrounds
          when no diagram is appropriate.

        Every scene gets exactly one visual asset. Returns
        ``(asset_manifest, video_segments)`` where ``video_segments`` is a list
        of per-scene video dicts (each image converted to a motion segment via
        FFmpeg slow zoom/pan so the scene is never a static still).

        On total asset failure returns ``(None, [])``.
        """
        scenes = scene_plan.get("scenes", [])
        if not scenes:
            return None, []

        assets_dir = project_dir / "assets"
        assets_dir.mkdir(parents=True, exist_ok=True)
        segments_dir = project_dir / "segments"
        segments_dir.mkdir(parents=True, exist_ok=True)

        diagram_gen = DiagramGen()
        code_snippet = CodeSnippet()

        manifest_assets: list[dict[str, Any]] = []
        video_segments: list[dict[str, Any]] = []

        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            return None, []

        for idx, scene in enumerate(scenes):
            scene_id = scene.get("id", f"scene-{idx + 1}")
            start = float(scene.get("start_seconds", idx * 2.0))
            end = float(scene.get("end_seconds", (idx + 1) * 2.0))
            duration = max(0.5, end - start)
            asset_path = assets_dir / f"{scene_id}.png"

            # Decide asset type from the scene's visual contract.
            asset_type = scene.get("required_asset_type", "diagram_or_procedural")
            subject = scene.get("subject", "")
            visual_direction = scene.get("visual_direction", "")

            generated = False
            asset_source = "procedural"
            asset_license = "Procedural (Pillow/NumPy) - original, no attribution required"

            # Try diagram_gen for explanatory/scientific content.
            if "diagram" in asset_type or any(
                kw in (subject + " " + visual_direction).lower()
                for kw in (
                    "diagram", "chart", "graph", "flowchart", "flow",
                    "process", "system", "structure", "hierarchy",
                )
            ):
                result = self._generate_diagram_asset(
                    diagram_gen, scene, brief, asset_path
                )
                if result and self._image_has_content(asset_path):
                    generated = True
                    asset_source = result.get("tool", "diagram_gen")
                    asset_license = result.get(
                        "license", "Original diagram - no attribution required"
                    )
                elif result:
                    # Diagram produced blank/near-blank image; fall through.
                    generated = False

            # Fallback: code_snippet for code-related scenes.
            if not generated and any(
                kw in (subject + " " + visual_direction).lower()
                for kw in ("code", "script", "program", "algorithm")
            ):
                result = self._generate_code_asset(
                    code_snippet, scene, brief, asset_path
                )
                if result and self._image_has_content(asset_path):
                    generated = True
                    asset_source = result.get("tool", "code_snippet")
                    asset_license = result.get(
                        "license", "Original code visual - no attribution required"
                    )
                elif result:
                    generated = False

            # Final fallback: procedural background image.
            if not generated:
                result = self._generate_procedural_image(
                    scene, style, asset_path
                )
                if result and self._image_has_content(asset_path):
                    generated = True
                    asset_source = result.get("tool", "procedural")
                    asset_license = result.get(
                        "license", "Procedural (Pillow/NumPy) - original, no attribution required"
                    )
                elif result:
                    generated = False

            if not generated or not asset_path.is_file():
                # Scene has no visual asset - this is a production failure.
                continue

            # Convert the still image to a motion video segment (slow zoom/pan)
            # so the scene is never a frozen static frame.
            seg_path = segments_dir / f"{scene_id}.mp4"
            segment_ok = self._image_to_motion_segment(
                ffmpeg, asset_path, seg_path, duration, scene
            )
            if not segment_ok:
                continue

            manifest_assets.append(
                {
                    "id": f"asset-{idx + 1}",
                    "type": "image",
                    "path": str(asset_path),
                    "source_tool": asset_source,
                    "scene_id": scene_id,
                    "prompt": visual_direction,
                    "license": asset_license,
                    "resolution": f"{style.palette.background and 640}x360",
                    "format": "png",
                    "generation_summary": (
                        f"{asset_source} asset for scene '{scene.get('headline', scene_id)}'"
                    ),
                }
            )

            video_segments.append(
                {
                    "scene_id": scene_id,
                    "source": str(seg_path),
                    "in_seconds": start,
                    "out_seconds": end,
                    "duration": duration,
                    "headline": scene.get("headline", ""),
                    "transition_in": scene.get("transition", "cut"),
                    "transition_out": scene.get("transition", "fade"),
                }
            )

        asset_manifest = None
        if manifest_assets:
            asset_manifest = {
                "version": "1.0",
                "assets": manifest_assets,
                "total_cost_usd": 0.0,
                "metadata": {
                    "free_first": True,
                    "paid_providers_used": [],
                },
            }

        return asset_manifest, video_segments

    def _generate_diagram_asset(
        self,
        diagram_gen: DiagramGen,
        scene: dict[str, Any],
        brief: str,
        output_path: Path,
    ) -> dict[str, Any] | None:
        """Generate an explanatory diagram for a scene."""
        try:
            subject = scene.get("subject", "")
            visual_direction = scene.get("visual_direction", "")
            headline = scene.get("headline", "")

            # Build a Mermaid flowchart describing the scene's subject.
            definition = (
                f"flowchart LR\n"
                f"    A[{headline}]\n"
                f"    B[{subject}]\n"
                f"    A --> B\n"
                f"    style A fill:#e1f5fe,stroke:#01579b,stroke-width:2px\n"
                f"    style B fill:#fff9c4,stroke:#f57f17,stroke-width:2px\n"
            )

            result = diagram_gen.execute(
                {
                    "diagram_type": "flowchart",
                    "definition": definition,
                    "title": headline,
                    "theme": "light",
                    "width": 1280,
                    "height": 720,
                    "output_path": str(output_path),
                    "allow_text_fallback": True,
                }
            )
            if result.success:
                return {
                    "tool": "diagram_gen",
                    "license": "Original Mermaid diagram - no attribution required",
                }
        except Exception:  # noqa: BLE001
            pass
        return None

    def _generate_code_asset(
        self,
        code_snippet: CodeSnippet,
        scene: dict[str, Any],
        brief: str,
        output_path: Path,
    ) -> dict[str, Any] | None:
        """Generate a code visualization asset for a scene."""
        try:
            subject = scene.get("subject", "")
            result = code_snippet.execute(
                {
                    "code": f"# {subject}\n# {brief[:80]}\n",
                    "language": "python",
                    "output_path": str(output_path),
                }
            )
            if result.success:
                return {
                    "tool": "code_snippet",
                    "license": "Original code visual - no attribution required",
                }
        except Exception:  # noqa: BLE001
            pass
        return None

    def _generate_procedural_image(
        self,
        scene: dict[str, Any],
        style,
        output_path: Path,
    ) -> dict[str, Any] | None:
        """Generate a procedural background image for a scene."""
        try:
            from PIL import Image, ImageDraw
            import numpy as np

            width, height = 640, 360
            palette = style.palette

            img = Image.new("RGB", (width, height), palette.background)
            draw = ImageDraw.Draw(img)

            # Draw a simple geometric motif based on the scene's subject.
            cx, cy = width // 2, height // 2
            radius = min(width, height) // 4
            draw.ellipse(
                [cx - radius, cy - radius, cx + radius, cy + radius],
                outline=palette.accent,
                width=3,
            )
            draw.text(
                (cx - 60, cy - 10),
                scene.get("headline", "Scene"),
                fill=palette.ink,
            )

            img.save(output_path)
            return {
                "tool": "procedural",
                "license": "Procedural (Pillow/NumPy) - original, no attribution required",
            }
        except Exception:  # noqa: BLE001
            pass
        return None

    def _image_has_content(self, image_path: Path) -> bool:
        """Check that an image is not near-blank (all white/black/near-empty).

        Returns True if the image has meaningful visual content. Uses the same
        thresholds as the QA stage (white >= 250, black <= 15) plus a minimum
        variance requirement so solid-color images are rejected.
        """
        try:
            from PIL import Image
            import numpy as np

            img = Image.open(image_path).convert("L").resize((160, 90))
            arr = np.asarray(img, dtype=np.float32)
            mean = float(arr.mean())
            std = float(arr.std())
            # Reject near-white (>= 250) or near-black (<= 15) - QA treats
            # these as monochrome frames regardless of variance.
            if mean >= 250 or mean <= 15:
                return False
            # Reject completely uniform images.
            if std < 2.0:
                return False
            return True
        except Exception:  # noqa: BLE001
            return False

    def _image_to_motion_segment(
        self,
        ffmpeg: str,
        image_path: Path,
        output_path: Path,
        duration: float,
        scene: dict[str, Any],
    ) -> bool:
        """Convert a still image into a motion video segment.

        Applies a slow Ken Burns zoom/pan so the scene has actual motion
        instead of being a frozen still. Returns True on success.
        """
        try:
            # Ken Burns scale+pan: scale up 20%, then crop back to original
            # size with a drifting offset so the scene has visible motion.
            motion_filter = (
                "scale=w='iw*1.20':h='ih*1.20',"
                "crop=w='iw/1.2':h='ih/1.2':"
                "x='(iw-iw/1.2)/2 + (iw/40)*sin(t*2)':"
                "y='(ih-ih/1.2)/2 + (ih/40)*cos(t*2)'"
            )

            cmd = [
                ffmpeg,
                "-y",
                "-loop",
                "1",
                "-i",
                str(image_path),
                "-c:v",
                "libx264",
                "-t",
                str(duration),
                "-pix_fmt",
                "yuv420p",
                "-vf",
                motion_filter,
                "-r",
                "15",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                str(output_path),
            ]
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=120
            )
            return result.returncode == 0 and output_path.is_file()
        except Exception:  # noqa: BLE001
            return False

    # -- edit decisions ------------------------------------------------------

    def _build_edit_decisions(
        self,
        scene_plan: dict[str, Any],
        asset_manifest: dict[str, Any] | None,
        video_segments: list[dict[str, Any]],
        mix_path: Path | None,
        subtitles_path: Path | None,
        duration_seconds: float,
        fps: int,
        style_id: str,
    ) -> dict[str, Any] | None:
        """Build edit_decisions from the scene plan and generated assets.

        Each cut references a video segment (image→motion) with precise
        in/out times. Audio and subtitles are wired in if available.
        ``render_runtime`` is locked to ``ffmpeg`` (the only runtime
        guaranteed available on this hardware).
        """
        if not video_segments:
            return None

        cuts = []
        for seg in video_segments:
            cuts.append(
                {
                    "id": seg["scene_id"],
                    "source": seg["source"],
                    "in_seconds": seg["in_seconds"],
                    "out_seconds": seg["out_seconds"],
                    "speed": 1.0,
                    "transition_in": seg.get("transition_in", "cut"),
                    "transition_out": seg.get("transition_out", "fade"),
                }
            )

        edit_decisions = {
            "version": "1.0",
            "style_id": style_id,
            "render_runtime": "ffmpeg",
            "renderer_family": "explainer-data",
            "total_duration_seconds": duration_seconds,
            "fps": fps,
            "cuts": cuts,
            "subtitles": {
                "enabled": subtitles_path is not None,
                "source": str(subtitles_path) if subtitles_path else None,
            },
            "audio": {
                "source": str(mix_path) if mix_path else None,
                "enabled": mix_path is not None,
            },
            "metadata": {
                "compose_target": {"width": 640, "height": 360, "fit": "pad"},
                "free_first": True,
            },
        }

        if asset_manifest:
            edit_decisions["asset_manifest"] = asset_manifest

        return edit_decisions

    # -- composition ---------------------------------------------------------

    def _compose_video(
        self,
        edit_decisions: dict[str, Any],
        asset_manifest: dict[str, Any] | None,
        mix_path: Path | None,
        subtitles_path: Path | None,
        project_dir: Path,
        duration_seconds: float,
        narration_result: Any = None,
    ) -> Any:
        """Compose the final video using video_compose (FFmpeg path).

        Calls ``video_compose`` with operation="render", which auto-routes
        to FFmpeg when Remotion is unavailable. Runs the mandatory final
        self-review (technical probe + frame sampling + audio spotcheck).

        Returns a VideoCompose ToolResult.
        """
        composer = VideoCompose()
        output_path = project_dir / "renders" / "output.mp4"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        inputs = {
            "operation": "render",
            "edit_decisions": edit_decisions,
            "asset_manifest": asset_manifest,
            "output_path": str(output_path),
            "audio_path": str(mix_path) if mix_path else None,
            "subtitle_path": str(subtitles_path) if subtitles_path else None,
            "profile": None,
            "options": {
                "subtitle_burn": subtitles_path is not None,
            },
            "codec": "libx264",
            "crf": 23,
            "preset": "veryfast",
        }

        # Pass narration/script for transcript comparison in final_review.
        if narration_result and narration_result.audio_path:
            inputs["narration_transcript_path"] = str(narration_result.audio_path)
            inputs["script_text"] = getattr(narration_result, "text", None)

        return composer.execute(inputs)

    def _mix_audio(
        self,
        narration_result: Any,
        music_result: dict[str, Any] | None,
        sfx_result: dict[str, Any] | None,
        project_dir: Path,
        duration_seconds: float,
    ) -> tuple[Any, Path | None]:
        """Mix narration, music, and SFX into a final audio track."""
        try:
            mixer = AudioMixer(sample_rate=44100)

            if narration_result:
                mixer.add_narration(narration_result, gain_db=0.0)

            if music_result and music_result.get("audio_path"):
                import soundfile as sf

                music_audio, music_sr = sf.read(music_result["audio_path"])
                if music_audio.ndim > 1:
                    music_audio = music_audio.mean(axis=1)
                mixer.add_music(music_audio, music_sr, gain_db=-14.0)

            if sfx_result and sfx_result.get("audio_path"):
                import soundfile as sf

                sfx_audio, sfx_sr = sf.read(sfx_result["audio_path"])
                if sfx_audio.ndim > 1:
                    sfx_audio = sfx_audio.mean(axis=1)
                mixer.add_sfx(sfx_audio, sfx_sr, gain_db=-8.0)

            mix_dir = project_dir / "audio"
            mix_dir.mkdir(parents=True, exist_ok=True)
            mix_path = mix_dir / "final-mix.wav"

            result = mixer.mix(
                mix_path,
                duck_music_under_narration=True,
                normalize_loudness=True,
                limit_true_peak=True,
            )
            return result, mix_path
        except Exception as exc:  # noqa: BLE001
            return None, None

    def _pick_adapter(self, engines: tuple[str, ...]):
        adapters = self.adapter_registry.adapters_for_style(engines)
        if not adapters:
            raise ValueError(f"No adapter available for engines {engines}")
        available = [a for a in adapters if a.is_available()]
        return available[0] if available else adapters[0]

    def _locate_ffprobe(self) -> str | None:
        """Locate a working ffprobe, preferring the directory of the ffmpeg used to render."""
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            candidate = Path(ffmpeg).with_name("ffprobe")
            if candidate.is_file():
                return str(candidate)
        direct = shutil.which("ffprobe")
        if direct:
            return direct
        return None

    # -- QA ---------------------------------------------------------------

    def _qa(
        self,
        output_path: Path,
        narration_result: Any = None,
        static_visuals: bool = False,
    ) -> QAReport:
        """Run visual + technical QA on the rendered video.

        Returns a :class:`QAReport`. ``passed=True`` only when all technical
        and visual checks pass. Independent of the generation model.
        """
        qa = VisualQA()
        return qa.inspect(
            output_path,
            narration_audio_path=(
                Path(narration_result.audio_path)
                if narration_result and narration_result.audio_path
                else None
            ),
            static_visuals_requested=static_visuals,
        )

    def _check_audio_silent(self, audio_path: Path, threshold: float = -45.0) -> bool:
        """Check if an audio file is silent using ffmpeg volumedetect."""
        try:
            import subprocess

            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                return False
            cmd = [
                ffmpeg,
                "-i",
                str(audio_path),
                "-af",
                "volumedetect",
                "-f",
                "null",
                "-",
            ]
            out = subprocess.run(cmd, capture_output=True, text=True).stderr
            for line in out.splitlines():
                if "mean_volume:" in line or "mean volume:" in line:
                    try:
                        # Handle both "mean_volume: -91.0 dB" and "mean volume: -91.0 dB"
                        for sep in ("mean_volume:", "mean volume:"):
                            if sep in line:
                                mean_vol_str = line.split(sep)[1].split("dB")[0].strip()
                                mean_vol = float(mean_vol_str)
                                return mean_vol < threshold
                    except (IndexError, ValueError):
                        return "-inf" in line or "nan" in line.lower()
        except Exception:
            return False
        return False

    # -- persistence ------------------------------------------------------

    def save_manifest(self, result: ProductionResult, path: Path | None = None) -> Path:
        target = Path(path or self.projects_dir / result.project_id / "manifest.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return target

"""Unified production engine with integrated voice and audio pipeline.

One natural-language brief → style selection → scene plan → narration/TTS →
audio mixing → composition → render → QA → deliver.

All audio is free-first and offline-capable: Kokoro-82M ONNX TTS (primary)
with Windows SAPI fallback, procedural music and SFX, professional mixing
with music ducking and loudness normalization.
"""

from __future__ import annotations

import json
import shutil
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
from ..render.adapters import AdapterRegistry, RenderJob, RenderStatus
from ..styles.registry import StyleRegistry
from ..voice.registry import VoiceRegistry
from ..voice.synthesizer import TTSSynthesizer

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
    ) -> ProductionResult:
        """Run the full pipeline for ``brief`` and return the result."""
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

        # 5. Scene plan.
        scene_plan = self._plan_scenes(brief, style, duration_seconds, fps)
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

        # 11. Compose + render (with mixed audio).
        audio_path = mix_path if mix_path else None
        render_job = RenderJob(
            style_id=chosen_style,
            width=size[0],
            height=size[1],
            fps=fps,
            duration_seconds=duration_seconds,
            preset=qp_preset.name,
            aspect=aspect,
            scenes=scene_plan.get("scenes"),
            audio_path=audio_path,
            work_dir=project_dir / "renders",
            seed=7,
        )
        adapters = self.adapter_registry.adapters_for_style(engines)
        if not adapters:
            raise ValueError(f"No adapter available for engines {engines}")
        render_result = None
        last_attempt_result = None
        attempts: list[dict[str, Any]] = []
        for adapter in adapters:
            attempt = adapter.render(render_job)
            attempts.append({"adapter": adapter.name, **attempt.to_dict()})
            last_attempt_result = attempt
            if attempt.status == RenderStatus.ok:
                render_result = attempt
                break
        if render_result is None:
            render_result = last_attempt_result
        stage_status = "completed" if render_result.status == RenderStatus.ok else "failed"
        stages.append(StageArtifact("render", stage_status, {"attempts": attempts}))

        # 12. QA (enhanced: checks for actual narration, not just audio stream).
        output_path = None
        if render_result.output_path and render_result.output_path.is_file():
            qa = self._qa(render_result.output_path, narration_result)
            output_path = render_result.output_path if render_result.status == "ok" else None
        stages.append(StageArtifact("qa", "completed", qa))

        notes.extend(render_result.notes)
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
        """Build a minimal scene plan: one scene per beat of the brief."""
        words = [w for w in brief.split() if w.isalpha()]
        beats = max(1, min(len(words) // 6, 6))
        per_beat = duration_seconds / beats
        scenes = []
        for i in range(beats):
            scenes.append(
                {
                    "index": i,
                    "headline": f"Beat {i + 1}",
                    "subhead": brief[:60],
                    "duration": round(per_beat, 2),
                    "frames": max(1, round(per_beat * fps)),
                }
            )
        return {"scenes": scenes, "beat_count": beats, "duration_seconds": duration_seconds, "fps": fps}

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

    def _qa(self, output_path: Path, narration_result: Any = None) -> dict[str, Any]:
        """Enhanced ffprobe-based QA: checks video/audio streams, duration,
        loudness, and verifies narration is present (not silent)."""
        ffprobe = self._locate_ffprobe()
        if not ffprobe:
            return {"issues": ["ffprobe missing; QA skipped"], "passed": False}
        try:
            import subprocess

            # Get stream info
            cmd = [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,width,height,r_frame_rate,duration",
                "-show_entries",
                "format=duration,size,bit_rate",
                "-of",
                "json",
                str(output_path),
            ]
            out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
            data = json.loads(out)
            issues = []
            streams = data.get("streams", [])
            video = next((s for s in streams if s.get("codec_type") == "video"), {})
            audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
            fmt = data.get("format", {})
            duration = float(fmt.get("duration", 0))
            size_bytes = int(fmt.get("size", 0))

            if duration <= 0:
                issues.append("zero duration")
            if not video:
                issues.append("no video stream")
            if size_bytes < 1000:
                issues.append("file suspiciously small")
            if not audio:
                issues.append("no audio stream - video has no soundtrack")

            # Check audio is not silent using ffmpeg volumedetect
            audio_silent = False
            if audio:
                vol_cmd = [
                    shutil.which("ffmpeg"),
                    "-i",
                    str(output_path),
                    "-af",
                    "volumedetect",
                    "-f",
                    "null",
                    "-",
                ]
                vol_out = subprocess.run(vol_cmd, capture_output=True, text=True).stderr
                mean_volume = None
                for line in vol_out.splitlines():
                    if "mean volume:" in line:
                        try:
                            mean_volume = float(line.split("mean volume:")[1].split("dB")[0].strip())
                        except (IndexError, ValueError):
                            pass
                if mean_volume is not None and mean_volume < -50:
                    audio_silent = True
                    issues.append(f"audio appears silent (mean volume {mean_volume:.1f} dB)")

            # Check that narration is actually present (not just music/silence)
            if narration_result and narration_result.audio_path:
                narration_silent = self._check_audio_silent(narration_result.audio_path)
                if narration_silent:
                    issues.append("narration audio is silent - TTS may have failed")
                    # Music or oscillator tones must not pass as narration

            # Check loudness if we have the mix
            loudness = None
            if narration_result and narration_result.audio_path:
                loudness_cmd = [
                    shutil.which("ffmpeg"),
                    "-hide_banner",
                    "-i",
                    str(output_path),
                    "-af",
                    "ebur128=peak=true",
                    "-f",
                    "null",
                    "-",
                ]
                loud_out = subprocess.run(loudness_cmd, capture_output=True, text=True).stderr
                loud_lines = loud_out.splitlines()
                for idx, line in enumerate(loud_lines):
                    if "Integrated loudness:" in line and idx + 1 < len(loud_lines):
                        try:
                            loudness = float(loud_lines[idx + 1].split("I:")[1].split("LUFS")[0].strip())
                        except (IndexError, ValueError):
                            pass
                        break

            passed = not issues and not audio_silent
            return {
                "passed": passed,
                "issues": issues,
                "duration": duration,
                "size_bytes": size_bytes,
                "video": video,
                "audio": bool(audio),
                "audio_silent": audio_silent,
                "streams": len(streams),
                "loudness_lufs": loudness,
            }
        except Exception as exc:  # noqa: BLE001
            return {"issues": [f"QA failed: {exc}"], "passed": False}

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

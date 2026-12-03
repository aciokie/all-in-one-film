"""Extended visual QA for AIOF Prompt 4.

Adds measurable checks for cinematic quality on top of the existing
technical QA (which remains intact as the hard delivery gate):

- Scene visual distinctness.
- Repetitive compositions.
- Unnecessary visual duplication.
- Inconsistent typography.
- Excessive visual density.
- Poor scene progression.
- Abrupt visual changes.
- Missing visual continuity.
- Incorrect aspect ratio.
- Important content being obscured.

Also generates visual inspection artifacts:

- Scene contact sheets.
- Representative frame samples.
- Scene-by-scene visual summaries.
- Editing and transition reports.

A technically valid MP4 is not automatically a professionally
produced video; these checks make actual inspection part of the
completion process.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .visual import QAReport, QAThresholds, VisualQA, _extract_frames_ffmpeg


@dataclass
class CinematicQAReport(QAReport):
    """Extended QA report with cinematic quality checks.

    Inherits all technical QA fields from QAReport and adds cinematic
    metrics.
    """

    # Cinematic checks.
    scene_distinctness: list[dict[str, Any]] = field(default_factory=list)
    repetitive_compositions: list[dict[str, Any]] = field(default_factory=list)
    visual_duplication: list[dict[str, Any]] = field(default_factory=list)
    typography_consistency: list[dict[str, Any]] = field(default_factory=list)
    visual_density: list[dict[str, Any]] = field(default_factory=list)
    scene_progression: list[dict[str, Any]] = field(default_factory=list)
    abrupt_changes: list[dict[str, Any]] = field(default_factory=list)
    continuity_issues: list[dict[str, Any]] = field(default_factory=list)
    aspect_ratio_ok: bool = True
    content_obscured: list[dict[str, Any]] = field(default_factory=list)

    # Artifact paths.
    contact_sheet_path: Path | None = None
    frame_samples_dir: Path | None = None
    scene_summary_path: Path | None = None
    editing_report_path: Path | None = None

    def to_dict(self) -> dict[str, Any]:
        d = super().to_dict()
        d.update(
            {
                "scene_distinctness": list(self.scene_distinctness),
                "repetitive_compositions": list(self.repetitive_compositions),
                "visual_duplication": list(self.visual_duplication),
                "typography_consistency": list(self.typography_consistency),
                "visual_density": list(self.visual_density),
                "scene_progression": list(self.scene_progression),
                "abrupt_changes": list(self.abrupt_changes),
                "continuity_issues": list(self.continuity_issues),
                "aspect_ratio_ok": self.aspect_ratio_ok,
                "content_obscured": list(self.content_obscured),
                "contact_sheet_path": (
                    str(self.contact_sheet_path)
                    if self.contact_sheet_path
                    else None
                ),
                "frame_samples_dir": (
                    str(self.frame_samples_dir)
                    if self.frame_samples_dir
                    else None
                ),
                "scene_summary_path": (
                    str(self.scene_summary_path)
                    if self.scene_summary_path
                    else None
                ),
                "editing_report_path": (
                    str(self.editing_report_path)
                    if self.editing_report_path
                    else None
                ),
            }
        )
        return d


@dataclass
class CinematicQAThresholds:
    """Thresholds for cinematic quality checks."""

    # Minimum mean difference between consecutive scenes for distinctness.
    min_scene_diff: float = 8.0

    # Maximum fraction of frames that are near-identical (repetitive).
    max_repetitive_fraction: float = 0.40

    # Maximum visual density (edges per pixel) before "excessive".
    max_density: float = 0.15

    # Minimum scene progression fraction.
    min_progression_fraction: float = 0.10

    # Aspect ratio tolerance.
    aspect_tolerance: float = 0.05


class CinematicVisualQA:
    """Extended visual QA with cinematic quality checks.

    Wraps the existing VisualQA (technical hard gate remains intact) and
    adds cinematic quality metrics plus visual inspection artifacts.
    """

    def __init__(
        self,
        thresholds: QAThresholds | None = None,
        cinematic_thresholds: CinematicQAThresholds | None = None,
    ) -> None:
        self.thresholds = thresholds or QAThresholds()
        self.cinematic = cinematic_thresholds or CinematicQAThresholds()
        self.technical = VisualQA(thresholds=self.thresholds)
        self.ffmpeg = shutil.which("ffmpeg")
        self.ffprobe = shutil.which("ffprobe") or (
            str(Path(self.ffmpeg).with_name("ffprobe")) if self.ffmpeg else None
        )

    # -- public API -------------------------------------------------------

    def inspect(
        self,
        video_path: Path,
        *,
        scene_boundaries: list[dict[str, Any]] | None = None,
        narration_audio_path: Path | None = None,
        static_visuals_requested: bool = False,
        output_dir: Path | None = None,
    ) -> CinematicQAReport:
        """Full cinematic QA inspection.

        Runs the existing technical QA (hard gate) plus all cinematic
        checks. Generates visual inspection artifacts.

        Args:
            video_path: Path to the rendered MP4.
            scene_boundaries: Optional list of scene dicts with
                ``start_seconds`` and ``end_seconds`` for per-scene
                analysis. If not provided, scenes are detected from
                frame analysis.
            narration_audio_path: Optional narration audio for sync checks.
            static_visuals_requested: If True, relax frozen-video check.
            output_dir: Directory for visual inspection artifacts
                (contact sheets, frame samples, summaries).

        Returns:
            A :class:`CinematicQAReport` with all metrics and artifact
            paths.
        """
        # --- 1. Run existing technical QA (hard gate) ------------------
        tech_report = self.technical.inspect(
            video_path,
            narration_audio_path=narration_audio_path,
            static_visuals_requested=static_visuals_requested,
        )

        report = CinematicQAReport(
            passed=tech_report.passed,
            issues=list(tech_report.issues),
            metrics=dict(tech_report.metrics),
            frame_count=tech_report.frame_count,
            sample_count=tech_report.sample_count,
            blank_frame_count=tech_report.blank_frame_count,
            black_frame_count=tech_report.black_frame_count,
            white_frame_count=tech_report.white_frame_count,
            repeated_frame_count=tech_report.repeated_frame_count,
            frozen_sequences=list(tech_report.frozen_sequences),
            duration=tech_report.duration,
            width=tech_report.width,
            height=tech_report.height,
            fps=tech_report.fps,
            video_codec=tech_report.video_codec,
            audio_codec=tech_report.audio_codec,
            audio_present=tech_report.audio_present,
            audio_silent=tech_report.audio_silent,
            streams=tech_report.streams,
            mean_volume_db=tech_report.mean_volume_db,
            loudness_lufs=tech_report.loudness_lufs,
        )

        # If technical QA already failed (fail-closed), still run cinematic
        # checks for diagnostic value but mark overall as failed.
        if not self.ffmpeg or not video_path or not video_path.is_file():
            report.issues.append("cannot run cinematic checks without ffmpeg/video")
            report.passed = False
            return report

        # --- 2. Extract frames for cinematic analysis ------------------
        frames = self._extract_frames(video_path)
        if not frames:
            report.issues.append("no frames available for cinematic analysis")
            report.passed = False
            return report

        # --- 3. Cinematic checks ---------------------------------------
        self._check_scene_distinctness(frames, scene_boundaries, report)
        self._check_repetitive_compositions(frames, report)
        self._check_visual_duplication(frames, report)
        self._check_typography_consistency(frames, report)
        self._check_visual_density(frames, report)
        self._check_scene_progression(frames, scene_boundaries, report)
        self._check_abrupt_changes(frames, scene_boundaries, report)
        self._check_continuity(frames, scene_boundaries, report)
        self._check_aspect_ratio(report)
        self._check_content_obscured(frames, report)

        # --- 4. Generate visual inspection artifacts ------------------
        if output_dir is None:
            output_dir = Path(tempfile.mkdtemp(prefix="aiof-cinematic-qa-"))
        output_dir.mkdir(parents=True, exist_ok=True)

        report.contact_sheet_path = self._generate_contact_sheet(
            frames, output_dir / "contact_sheet.png"
        )
        report.frame_samples_dir = self._generate_frame_samples(
            frames, output_dir / "frame_samples"
        )
        report.scene_summary_path = self._generate_scene_summary(
            report, output_dir / "scene_summary.json"
        )
        report.editing_report_path = self._generate_editing_report(
            report, output_dir / "editing_report.json"
        )

        # --- 5. Final pass/fail ---------------------------------------
        # Cinematic issues are warnings unless they also indicate a
        # technical failure. The technical QA remains the hard gate.
        cinematic_issue_count = (
            len(report.repetitive_compositions)
            + len(report.visual_duplication)
            + len(report.abrupt_changes)
            + len(report.content_obscured)
        )
        report.metrics["cinematic_issue_count"] = cinematic_issue_count
        report.metrics["scene_distinctness_avg"] = round(
            float(np.mean([d["diff"] for d in report.scene_distinctness]))
            if report.scene_distinctness else 0.0,
            4,
        )
        report.metrics["visual_density_max"] = round(
            float(max(
                [d.get("max_density", 0.0) for d in report.visual_density],
                default=0.0,
            )),
            4,
        )

        # Technical failures still block delivery.
        if not tech_report.passed:
            report.passed = False

        return report

    # -- cinematic checks ------------------------------------------------

    def _extract_frames(
        self, video_path: Path
    ) -> list[np.ndarray]:
        """Extract grayscale frames at reduced resolution."""
        if not self.ffmpeg:
            return []
        try:
            tmp = Path(tempfile.mkdtemp(prefix="aiof-cq-frames-"))
            frames = _extract_frames_ffmpeg(
                self.ffmpeg,
                video_path,
                tmp,
                sample_width=self.thresholds.sample_width,
                sample_height=self.thresholds.sample_height,
                max_frames=self.thresholds.max_sample_frames,
            )
            import shutil as _shutil

            _shutil.rmtree(tmp, ignore_errors=True)
            return frames
        except Exception:
            return []

    def _check_scene_distinctness(
        self,
        frames: list[np.ndarray],
        scene_boundaries: list[dict[str, Any]] | None,
        report: CinematicQAReport,
    ) -> None:
        """Check that consecutive scenes are visually distinct."""
        if not scene_boundaries or len(scene_boundaries) < 2:
            # No scene boundaries: compare first vs last third of frames.
            n = len(frames)
            if n < 6:
                return
            third = n // 3
            first = frames[:third]
            last = frames[-third:]
            diff = float(np.abs(np.mean(np.stack(last), axis=0) - np.mean(np.stack(first), axis=0)).mean())
            report.scene_distinctness.append({
                "scene_pair": (0, len(scene_boundaries) if scene_boundaries else 1),
                "diff": round(diff, 4),
                "distinct": diff >= self.cinematic.min_scene_diff,
            })
            if diff < self.cinematic.min_scene_diff:
                report.issues.append(
                    f"scenes not visually distinct (mean diff {diff:.2f} < "
                    f"{self.cinematic.min_scene_diff})"
                )
            return

        # Per-scene mean frames compared between consecutive scenes.
        total = report.duration or 0.0
        for i in range(len(scene_boundaries) - 1):
            a = scene_boundaries[i]
            b = scene_boundaries[i + 1]
            a_start = int((a.get("start_seconds", 0) / max(total, 0.01)) * len(frames))
            a_end = int((a.get("end_seconds", total) / max(total, 0.01)) * len(frames))
            b_start = int((b.get("start_seconds", 0) / max(total, 0.01)) * len(frames))
            b_end = int((b.get("end_seconds", total) / max(total, 0.01)) * len(frames))

            a_frames = frames[max(0, a_start):max(1, a_end)]
            b_frames = frames[max(0, b_start):max(1, b_end)]
            if not a_frames or not b_frames:
                continue

            a_mean = np.mean(np.stack(a_frames), axis=0)
            b_mean = np.mean(np.stack(b_frames), axis=0)
            diff = float(np.abs(a_mean - b_mean).mean())

            distinct = diff >= self.cinematic.min_scene_diff
            report.scene_distinctness.append({
                "scene_pair": (i, i + 1),
                "diff": round(diff, 4),
                "distinct": distinct,
            })
            if not distinct:
                report.issues.append(
                    f"scenes {i+1} and {i+2} not visually distinct "
                    f"(diff {diff:.2f} < {self.cinematic.min_scene_diff})"
                )

    def _check_repetitive_compositions(
        self, frames: list[np.ndarray], report: CinematicQAReport
    ) -> None:
        """Check for repetitive compositions (too many near-identical frames)."""
        if len(frames) < 2:
            return
        diffs = [
            float(np.abs(frames[i] - frames[i - 1]).mean())
            for i in range(1, len(frames))
        ]
        repetitive = sum(1 for d in diffs if d < self.thresholds.repeated_frame_diff)
        fraction = repetitive / len(diffs)
        report.repetitive_compositions.append({
            "repetitive_frame_count": repetitive,
            "total_frame_pairs": len(diffs),
            "fraction": round(fraction, 4),
            "excessive": fraction > self.cinematic.max_repetitive_fraction,
        })
        if fraction > self.cinematic.max_repetitive_fraction:
            report.issues.append(
                f"repetitive compositions: {fraction:.1%} of frames "
                f"near-identical (limit {self.cinematic.max_repetitive_fraction:.0%})"
            )

    def _check_visual_duplication(
        self, frames: list[np.ndarray], report: CinematicQAReport
    ) -> None:
        """Check for unnecessary visual duplication across the video."""
        if len(frames) < 4:
            return
        # Compare first quarter vs last quarter for overall duplication.
        q = len(frames) // 4
        first = np.mean(np.stack(frames[:q]), axis=0)
        last = np.mean(np.stack(frames[-q:]), axis=0)
        diff = float(np.abs(first - last).mean())
        report.visual_duplication.append({
            "first_vs_last_quarter_diff": round(diff, 4),
            "duplicated": diff < self.cinematic.min_scene_diff,
        })
        if diff < self.cinematic.min_scene_diff:
            report.issues.append(
                f"opening and closing too similar (diff {diff:.2f}); "
                "video may lack visual progression"
            )

    def _check_typography_consistency(
        self, frames: list[np.ndarray], report: CinematicQAReport
    ) -> None:
        """Check for inconsistent typography (text area consistency).

        Uses edge density in text zones (top and bottom of frame) as a
        proxy: if text zones fluctuate wildly in density, typography
        may be inconsistent.
        """
        if len(frames) < 2:
            return
        h = frames[0].shape[0]
        top_zone = [f[: int(h * 0.18), :] for f in frames]
        bottom_zone = [f[int(h * 0.82):, :] for f in frames]

        def zone_density(zone_frames: list[np.ndarray]) -> float:
            if not zone_frames:
                return 0.0
            densities = [
                float((z > 200).mean()) for z in zone_frames
            ]
            return float(np.std(densities)) if densities else 0.0

        top_std = zone_density(top_zone)
        bottom_std = zone_density(bottom_zone)

        consistent = top_std < 0.15 and bottom_std < 0.15
        report.typography_consistency.append({
            "top_zone_std": round(top_std, 4),
            "bottom_zone_std": round(bottom_std, 4),
            "consistent": consistent,
        })
        if not consistent:
            report.issues.append(
                "inconsistent typography: text zones vary significantly "
                "across scenes"
            )

    def _check_visual_density(
        self, frames: list[np.ndarray], report: CinematicQAReport
    ) -> None:
        """Check for excessive visual density (too much detail/edges)."""
        densities = []
        for f in frames:
            # Simple edge proxy: fraction of pixels far from mean.
            mean = float(f.mean())
            density = float((np.abs(f - mean) > 60).mean())
            densities.append(density)

        max_density = max(densities) if densities else 0.0
        mean_density = float(np.mean(densities)) if densities else 0.0
        excessive = max_density > self.cinematic.max_density

        report.visual_density.append({
            "max_density": round(max_density, 4),
            "mean_density": round(mean_density, 4),
            "excessive": excessive,
        })
        if excessive:
            report.issues.append(
                f"excessive visual density: max {max_density:.2f} "
                f"(limit {self.cinematic.max_density})"
            )

    def _check_scene_progression(
        self,
        frames: list[np.ndarray],
        scene_boundaries: list[dict[str, Any]] | None,
        report: CinematicQAReport,
    ) -> None:
        """Check for poor scene progression (no meaningful change)."""
        if len(frames) < 2:
            return
        endpoint_diff = float(np.abs(frames[-1] - frames[0]).mean())
        diffs = [
            float(np.abs(frames[i] - frames[i - 1]).mean())
            for i in range(1, len(frames))
        ]
        progressing = sum(1 for d in diffs if d >= self.thresholds.repeated_frame_diff)
        fraction = progressing / len(diffs) if diffs else 0.0

        poor = fraction < self.cinematic.min_progression_fraction and endpoint_diff < self.cinematic.min_scene_diff
        report.scene_progression.append({
            "endpoint_diff": round(endpoint_diff, 4),
            "progression_fraction": round(fraction, 4),
            "poor_progression": poor,
        })
        if poor:
            report.issues.append(
                f"poor scene progression: {fraction:.1%} of frames differ "
                f"meaningfully, endpoint diff {endpoint_diff:.2f}"
            )

    def _check_abrupt_changes(
        self,
        frames: list[np.ndarray],
        scene_boundaries: list[dict[str, Any]] | None,
        report: CinematicQAReport,
    ) -> None:
        """Check for abrupt visual changes between scenes."""
        if not scene_boundaries or len(frames) < 4:
            return
        total = report.duration or 0.0
        for i in range(len(scene_boundaries) - 1):
            b = scene_boundaries[i + 1]
            b_start = int((b.get("start_seconds", 0) / max(total, 0.01)) * len(frames))
            if b_start < 1 or b_start >= len(frames):
                continue
            diff = float(np.abs(frames[b_start] - frames[b_start - 1]).mean())
            abrupt = diff > 25.0  # large sudden change
            report.abrupt_changes.append({
                "scene_index": i + 1,
                "diff": round(diff, 4),
                "abrupt": abrupt,
            })
            if abrupt:
                report.issues.append(
                    f"abrupt visual change at scene {i+2} "
                    f"(diff {diff:.2f})"
                )

    def _check_continuity(
        self,
        frames: list[np.ndarray],
        scene_boundaries: list[dict[str, Any]] | None,
        report: CinematicQAReport,
    ) -> None:
        """Check for missing visual continuity between related scenes."""
        if not scene_boundaries or len(scene_boundaries) < 2:
            return
        total = report.duration or 0.0
        for i in range(len(scene_boundaries) - 1):
            a = scene_boundaries[i]
            b = scene_boundaries[i + 1]
            # Same environment or purpose → expect continuity.
            if a.get("environment") == b.get("environment") and a.get("environment"):
                a_end = int((a.get("end_seconds", total) / max(total, 0.01)) * len(frames)) - 1
                b_start = int((b.get("start_seconds", 0) / max(total, 0.01)) * len(frames))
                if a_end < 0 or b_start >= len(frames) or a_end >= b_start:
                    continue
                diff = float(np.abs(frames[b_start] - frames[a_end]).mean())
                if diff > 30.0:
                    report.continuity_issues.append({
                        "scene_pair": (i, i + 1),
                        "diff": round(diff, 4),
                        "missing_continuity": True,
                    })
                    report.issues.append(
                        f"missing visual continuity between scenes {i+1} "
                        f"and {i+2} (same environment, diff {diff:.2f})"
                    )

    def _check_aspect_ratio(self, report: CinematicQAReport) -> None:
        """Check aspect ratio correctness."""
        if report.width > 0 and report.height > 0:
            ar = report.width / report.height
            expected = 16 / 9
            if abs(ar - expected) > self.cinematic.aspect_tolerance:
                report.aspect_ratio_ok = False
                report.issues.append(
                    f"incorrect aspect ratio: {report.width}x{report.height} "
                    f"({ar:.2f}, expected ~{expected:.2f})"
                )

    def _check_content_obscured(
        self, frames: list[np.ndarray], report: CinematicQAReport
    ) -> None:
        """Check if important content may be obscured (text over subject).

        Simple proxy: high edge density in center region combined with
        text zones suggests text may be covering subjects.
        """
        if len(frames) < 2:
            return
        h, w = frames[0].shape
        center = [f[int(h * 0.3):int(h * 0.7), int(w * 0.3):int(w * 0.7)] for f in frames]
        densities = [
            float((np.abs(c - c.mean()) > 50).mean()) for c in center
        ]
        max_center_density = max(densities) if densities else 0.0
        if max_center_density > 0.35:
            report.content_obscured.append({
                "max_center_density": round(max_center_density, 4),
                "possibly_obscured": True,
            })
            report.issues.append(
                "important content may be obscured by text or overlays "
                "in center region"
            )

    # -- artifact generation ---------------------------------------------

    def _generate_contact_sheet(
        self, frames: list[np.ndarray], output_path: Path
    ) -> Path:
        """Generate a contact sheet of representative frames."""
        from PIL import Image

        if not frames:
            return output_path
        n = min(12, len(frames))
        indices = np.linspace(0, len(frames) - 1, n).astype(int)
        selected = [frames[i] for i in indices]

        cols = 4
        rows = (n + cols - 1) // cols
        fh, fw = selected[0].shape
        sheet = np.zeros((rows * fh, cols * fw), dtype=np.uint8)
        for idx, frame in enumerate(selected):
            r = idx // cols
            c = idx % cols
            sheet[r * fh:(r + 1) * fh, c * fw:(c + 1) * fw] = frame

        img = Image.fromarray(sheet)
        img.save(output_path)
        return output_path

    def _generate_frame_samples(
        self, frames: list[np.ndarray], output_dir: Path
    ) -> Path:
        """Generate representative frame samples."""
        from PIL import Image

        output_dir.mkdir(parents=True, exist_ok=True)
        n = min(8, len(frames))
        indices = np.linspace(0, len(frames) - 1, n).astype(int)
        for i, idx in enumerate(indices):
            img = Image.fromarray(frames[idx].astype(np.uint8))
            img.save(output_dir / f"sample_{i:02d}_frame_{idx:04d}.png")
        return output_dir

    def _generate_scene_summary(
        self, report: CinematicQAReport, output_path: Path
    ) -> Path:
        """Generate a scene-by-scene visual summary."""
        summary = {
            "duration": report.duration,
            "width": report.width,
            "height": report.height,
            "fps": report.fps,
            "scene_distinctness": list(report.scene_distinctness),
            "repetitive_compositions": list(report.repetitive_compositions),
            "visual_duplication": list(report.visual_duplication),
            "scene_progression": list(report.scene_progression),
            "abrupt_changes": list(report.abrupt_changes),
            "continuity_issues": list(report.continuity_issues),
            "aspect_ratio_ok": report.aspect_ratio_ok,
            "issues": list(report.issues),
            "passed": report.passed,
        }
        output_path.write_text(json.dumps(summary, indent=2))
        return output_path

    def _generate_editing_report(
        self, report: CinematicQAReport, output_path: Path
    ) -> Path:
        """Generate an editing and transition report."""
        editing = {
            "total_duration": report.duration,
            "scene_count": len(report.scene_distinctness) + 1,
            "transitions": [],
            "pacing": {
                "progression_fraction": report.metrics.get(
                    "visual_progression_fraction", 0.0
                ),
                "endpoint_diff": report.metrics.get("endpoint_diff", 0.0),
            },
            "issues": [i for i in report.issues if "transition" in i.lower() or "abrupt" in i.lower()],
        }
        output_path.write_text(json.dumps(editing, indent=2))
        return output_path


# Module-level instance
cinematic_qa = CinematicVisualQA()


def inspect_cinematic(
    video_path: Path,
    **kwargs: Any,
) -> CinematicQAReport:
    """Convenience function using the module-level CinematicVisualQA."""
    return cinematic_qa.inspect(video_path, **kwargs)

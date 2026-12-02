"""Visual quality assurance for rendered video.

Uses FFmpeg/FFprobe to extract grayscale frames at reduced resolution and
deterministic Python checks to detect blank, frozen, repetitive, or
otherwise broken video. Independent of the generation model — the same
acceptance standards apply regardless of which model produced the video.

Thresholds are strict and documented. A video that shows essentially the
same frame throughout its duration MUST FAIL.

Missing FFmpeg, incomplete frame extraction, corrupted media, or failed
inspection must never automatically result in QA passing.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

# ---------------------------------------------------------------------------
# Thresholds (documented, strict, model-independent)
# ---------------------------------------------------------------------------

# A frame is "blank/near-blank" if its standard deviation of pixel intensity
# is below this value (0-255 grayscale). Essentially no visual content.
BLANK_STD_THRESHOLD: float = 3.0

# A frame is "completely black" if mean intensity <= this value.
BLACK_MEAN_THRESHOLD: float = 5.0

# A frame is "completely white" if mean intensity >= this value.
WHITE_MEAN_THRESHOLD: float = 250.0

# Two consecutive frames are considered "repeated" if their absolute mean
# difference is below this value.
REPEATED_FRAME_DIFF_THRESHOLD: float = 0.5

# A sequence is "frozen" if this fraction of consecutive frame pairs in a
# sliding window are below REPEATED_FRAME_DIFF_THRESHOLD.
FROZEN_SEQUENCE_FRACTION: float = 0.95

# Minimum fraction of frames that must show meaningful visual difference
# from their predecessor for the video to pass "visual progression."
MIN_VISUAL_PROGRESSION_FRACTION: float = 0.10

# Maximum fraction of frames allowed to be blank/near-blank.
MAX_BLANK_FRACTION: float = 0.05

# Maximum fraction of frames allowed to be completely black or white.
MAX_MONOCHROME_FRACTION: float = 0.02

# Number of evenly distributed sample frames to inspect (0 means "use all
# extracted frames").
MAX_SAMPLE_FRAMES: int = 120

# Reduced resolution for grayscale frame sampling (keeps CPU/RAM low).
SAMPLE_WIDTH: int = 160
SAMPLE_HEIGHT: int = 90


@dataclass
class QAThresholds:
    """Strict acceptance thresholds for visual QA."""

    blank_std: float = BLANK_STD_THRESHOLD
    black_mean: float = BLACK_MEAN_THRESHOLD
    white_mean: float = WHITE_MEAN_THRESHOLD
    repeated_frame_diff: float = REPEATED_FRAME_DIFF_THRESHOLD
    frozen_sequence_fraction: float = FROZEN_SEQUENCE_FRACTION
    min_visual_progression_fraction: float = MIN_VISUAL_PROGRESSION_FRACTION
    max_blank_fraction: float = MAX_BLANK_FRACTION
    max_monochrome_fraction: float = MAX_MONOCHROME_FRACTION
    max_sample_frames: int = MAX_SAMPLE_FRAMES
    sample_width: int = SAMPLE_WIDTH
    sample_height: int = SAMPLE_HEIGHT


@dataclass
class QAReport:
    """Machine-readable QA report with metrics and specific failure reasons."""

    passed: bool = False
    issues: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    frame_count: int = 0
    sample_count: int = 0
    blank_frame_count: int = 0
    black_frame_count: int = 0
    white_frame_count: int = 0
    repeated_frame_count: int = 0
    frozen_sequences: list[dict[str, Any]] = field(default_factory=list)
    duration: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    video_codec: str | None = None
    audio_codec: str | None = None
    audio_present: bool = False
    audio_silent: bool = False
    streams: int = 0
    mean_volume_db: float | None = None
    loudness_lufs: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "issues": list(self.issues),
            "metrics": dict(self.metrics),
            "frame_count": self.frame_count,
            "sample_count": self.sample_count,
            "blank_frame_count": self.blank_frame_count,
            "black_frame_count": self.black_frame_count,
            "white_frame_count": self.white_frame_count,
            "repeated_frame_count": self.repeated_frame_count,
            "frozen_sequences": list(self.frozen_sequences),
            "duration": self.duration,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "video_codec": self.video_codec,
            "audio_codec": self.audio_codec,
            "audio": self.audio_present,
            "audio_present": self.audio_present,
            "audio_silent": self.audio_silent,
            "streams": self.streams,
            "mean_volume_db": self.mean_volume_db,
            "loudness_lufs": self.loudness_lufs,
        }


def frame_fingerprint(image: np.ndarray) -> float:
    """Return a single scalar fingerprint (mean grayscale intensity) for a
    frame. Used for fast repeated-frame and frozen-sequence detection."""
    return float(image.mean())


def _extract_frames_ffmpeg(
    ffmpeg: str,
    video_path: Path,
    out_dir: Path,
    sample_width: int = SAMPLE_WIDTH,
    sample_height: int = SAMPLE_HEIGHT,
    max_frames: int = MAX_SAMPLE_FRAMES,
) -> list[np.ndarray]:
    """Extract evenly distributed grayscale frames from a video using FFmpeg.

    Returns a list of grayscale numpy arrays (sample_height x sample_width).
    Raises RuntimeError if FFmpeg is missing, extraction fails, or no frames
    are produced.
    """
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found; cannot extract frames for QA")

    # Get total frame count via ffprobe.
    ffprobe = shutil.which("ffprobe") or str(Path(ffmpeg).with_name("ffprobe"))
    probe_cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-count_packets",
        "-show_entries",
        "stream=nb_read_packets",
        "-of",
        "json",
        str(video_path),
    ]
    try:
        probe_out = subprocess.run(
            probe_cmd, capture_output=True, text=True, check=True
        ).stdout
        probe_data = json.loads(probe_out)
        streams = probe_data.get("streams", [])
        total_frames = int(streams[0].get("nb_read_packets", 0)) if streams else 0
    except Exception:
        total_frames = 0

    if total_frames <= 0:
        # Fall back to fps * duration.
        try:
            probe_cmd2 = [
                ffprobe,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=r_frame_rate,duration",
                "-of",
                "json",
                str(video_path),
            ]
            probe_out2 = subprocess.run(
                probe_cmd2, capture_output=True, text=True, check=True
            ).stdout
            data2 = json.loads(probe_out2)
            st2 = data2.get("streams", [{}])[0]
            fps_str = st2.get("r_frame_rate", "0/1")
            dur_str = st2.get("duration", "0")
            if "/" in fps_str:
                num, den = fps_str.split("/")
                fps = float(num) / max(1, float(den))
            else:
                fps = float(fps_str)
            duration = float(dur_str)
            total_frames = int(round(fps * duration))
        except Exception:
            total_frames = 0

    if total_frames <= 0:
        raise RuntimeError("could not determine video frame count; QA inspection failed")

    # Pick a step so we extract at most max_frames evenly distributed frames.
    # Uses a short "not(mod(n,step))" select expression instead of a giant
    # eq() chain, which would exceed ffmpeg's expression length / memory.
    step = max(1, total_frames // max_frames) if max_frames else 1
    select_expr = f"not(mod(n\\,{step}))"

    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-v",
        "error",
        "-i",
        str(video_path),
        "-vf",
        f"select='{select_expr}',scale={sample_width}:{sample_height},format=gray",
        "-f",
        "image2",
        str(out_dir / "frame_%04d.png"),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg frame extraction failed: {result.stderr.strip()}")

    # Load extracted frames in order.
    frames: list[np.ndarray] = []
    extracted = sorted(out_dir.glob("frame_*.png"))
    if not extracted:
        raise RuntimeError("no frames extracted; QA inspection failed")

    from PIL import Image

    for fp in extracted:
        img = Image.open(fp).convert("L")
        arr = np.asarray(img, dtype=np.float32)
        frames.append(arr)

    if not frames:
        raise RuntimeError("no frames could be loaded; QA inspection failed")

    return frames


def _analyze_frames(
    frames: list[np.ndarray],
    thresholds: QAThresholds,
) -> QAReport:
    """Analyze extracted frames for blank, frozen, repeated, and monotonic
    content. Returns a QAReport (passed may still be True at this point;
    stream-level checks are added by the caller)."""
    report = QAReport()
    report.frame_count = len(frames)
    report.sample_count = len(frames)

    if not frames:
        report.issues.append("no frames available for visual inspection")
        report.passed = False
        return report

    # Per-frame metrics.
    means = np.array([float(f.mean()) for f in frames])
    stds = np.array([float(f.std()) for f in frames])

    blank_mask = stds < thresholds.blank_std
    black_mask = means <= thresholds.black_mean
    white_mask = means >= thresholds.white_mean

    report.blank_frame_count = int(blank_mask.sum())
    report.black_frame_count = int(black_mask.sum())
    report.white_frame_count = int(white_mask.sum())

    blank_fraction = report.blank_frame_count / len(frames)
    mono_fraction = (report.black_frame_count + report.white_frame_count) / len(frames)

    if blank_fraction > thresholds.max_blank_fraction:
        report.issues.append(
            f"too many blank/near-blank frames: {blank_fraction:.1%} "
            f"(limit {thresholds.max_blank_fraction:.1%})"
        )

    if mono_fraction > thresholds.max_monochrome_fraction:
        report.issues.append(
            f"too many all-black or all-white frames: {mono_fraction:.1%} "
            f"(limit {thresholds.max_monochrome_fraction:.1%})"
        )

    # Frame-to-frame differences for frozen/repeated detection.
    diffs: list[float] = []
    for i in range(1, len(frames)):
        diff = float(np.abs(frames[i] - frames[i - 1]).mean())
        diffs.append(diff)

    # End-to-end progression: first vs last frame. Used to distinguish slow
    # motion (progresses over the video) from truly frozen video.
    endpoint_diff = float(np.abs(frames[-1] - frames[0]).mean()) if frames else 0.0

    repeated_mask = np.array([d < thresholds.repeated_frame_diff for d in diffs])
    report.repeated_frame_count = int(repeated_mask.sum())

    # Frozen sequences: sliding window where most consecutive pairs are
    # repeated. Only flagged when there is no meaningful end-to-end
    # progression (otherwise it is just slow motion).
    window = max(5, len(frames) // 20) or 1
    i = 0
    while i < len(diffs):
        if repeated_mask[i - 1] if i > 0 else False:
            # Start of a potential frozen run.
            start = i - 1
            j = i
            while j < len(diffs) and repeated_mask[j - 1]:
                j += 1
            end = j - 1  # inclusive index into frames
            run_len = end - start + 1
            if run_len >= window:
                frozen_frac = float(repeated_mask[start:end].mean())
                if frozen_frac >= thresholds.frozen_sequence_fraction:
                    report.frozen_sequences.append(
                        {
                            "start_frame": start,
                            "end_frame": end,
                            "duration_frames": run_len,
                            "frozen_fraction": round(frozen_frac, 3),
                        }
                    )
            i = j
        else:
            i += 1

    if report.frozen_sequences and endpoint_diff < thresholds.repeated_frame_diff:
        report.issues.append(
            f"{len(report.frozen_sequences)} frozen sequence(s) detected "
            f"(>= {thresholds.frozen_sequence_fraction:.0%} repeated in window)"
        )

    # Visual progression: fraction of frames that differ meaningfully from
    # their predecessor. Gated on endpoint difference so slow pans/zooms
    # (small per-frame steps, large net change) are not wrongly flagged.
    if diffs:
        progressing = int((np.array(diffs) >= thresholds.repeated_frame_diff).sum())
        progression_fraction = progressing / len(diffs)
        report.metrics["visual_progression_fraction"] = round(progression_fraction, 4)
        report.metrics["endpoint_diff"] = round(endpoint_diff, 4)
        if (
            progression_fraction < thresholds.min_visual_progression_fraction
            and endpoint_diff < thresholds.repeated_frame_diff
        ):
            report.issues.append(
                f"insufficient visual progression: {progression_fraction:.1%} of "
                f"frames differ meaningfully (minimum "
                f"{thresholds.min_visual_progression_fraction:.1%})"
            )

    # Blank video check: essentially the same frame throughout.
    if diffs:
        max_diff = float(np.max(diffs))
        mean_diff = float(np.mean(diffs))
        report.metrics["max_frame_diff"] = round(max_diff, 4)
        report.metrics["mean_frame_diff"] = round(mean_diff, 4)
        # Only fail "same frame throughout" when there is no meaningful
        # change anywhere: adjacent diffs are all tiny AND the endpoints
        # are nearly identical.
        if max_diff < thresholds.repeated_frame_diff and endpoint_diff < thresholds.repeated_frame_diff:
            report.issues.append(
                "video shows essentially the same frame throughout (frozen/blank video)"
            )
            report.passed = False

    report.metrics["blank_fraction"] = round(blank_fraction, 4)
    report.metrics["monochrome_fraction"] = round(mono_fraction, 4)
    report.metrics["repeated_frame_fraction"] = round(
        report.repeated_frame_count / max(1, len(diffs)), 4
    )

    return report


class VisualQA:
    """Run full visual QA on a rendered video file.

    Independent of the generation model. Returns a QAReport with
    ``passed=True`` only when all technical and visual checks pass.
    """

    def __init__(self, thresholds: QAThresholds | None = None) -> None:
        self.thresholds = thresholds or QAThresholds()
        self.ffmpeg = shutil.which("ffmpeg")
        self.ffprobe = shutil.which("ffprobe") or (
            str(Path(self.ffmpeg).with_name("ffprobe")) if self.ffmpeg else None
        )

    def inspect(
        self,
        video_path: Path,
        *,
        narration_audio_path: Path | None = None,
        static_visuals_requested: bool = False,
    ) -> QAReport:
        """Inspect ``video_path`` and return a QAReport.

        If ``static_visuals_requested`` is True, the frozen-video check is
        relaxed, but blank-frame and technical checks still apply.
        """
        report = QAReport(passed=False)

        # --- Technical pre-checks ---------------------------------------
        if not self.ffmpeg:
            report.issues.append("ffmpeg missing; QA inspection failed (fail closed)")
            report.passed = False
            return report

        if not video_path or not video_path.is_file():
            report.issues.append(f"video file missing or unreadable: {video_path}")
            report.passed = False
            return report

        try:
            report = self._run_inspection(
                video_path,
                narration_audio_path=narration_audio_path,
                static_visuals_requested=static_visuals_requested,
            )
        except Exception as exc:  # noqa: BLE001
            report.issues.append(f"QA inspection failed: {exc}")
            report.passed = False

        return report

    # -- internals -------------------------------------------------------

    def _run_inspection(
        self,
        video_path: Path,
        *,
        narration_audio_path: Path | None = None,
        static_visuals_requested: bool = False,
    ) -> QAReport:
        # Get stream info via ffprobe.
        probe_cmd = [
            self.ffprobe,
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,r_frame_rate,duration",
            "-show_entries",
            "format=duration,size,bit_rate",
            "-of",
            "json",
            str(video_path),
        ]
        probe_out = subprocess.run(
            probe_cmd, capture_output=True, text=True, check=True
        ).stdout
        data = json.loads(probe_out)
        streams = data.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), {})
        audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
        fmt = data.get("format", {})

        report = QAReport()
        report.streams = len(streams)
        report.duration = float(fmt.get("duration", 0) or 0)
        report.width = int(video.get("width", 0) or 0)
        report.height = int(video.get("height", 0) or 0)
        report.video_codec = video.get("codec_name")
        report.audio_codec = audio.get("codec_name") if audio else None
        report.audio_present = audio is not None

        fps_str = video.get("r_frame_rate", "0/1")
        try:
            if "/" in fps_str:
                num, den = fps_str.split("/")
                report.fps = float(num) / max(1, float(den))
            else:
                report.fps = float(fps_str)
        except Exception:
            report.fps = 0.0

        issues: list[str] = []

        if report.duration <= 0:
            issues.append("zero duration")
        if not video:
            issues.append("no video stream")
        fmt_size = int(fmt.get("size", 0) or 0)
        if fmt_size < 1000:
            issues.append("file suspiciously small")
        if not audio:
            issues.append("no audio stream - video has no soundtrack")

        # --- Audio checks ----------------------------------------------
        audio_silent = False
        mean_volume = None
        if audio:
            vol_cmd = [
                self.ffmpeg,
                "-i",
                str(video_path),
                "-af",
                "volumedetect",
                "-f",
                "null",
                "-",
            ]
            vol_out = subprocess.run(
                vol_cmd, capture_output=True, text=True
            ).stderr
            for line in vol_out.splitlines():
                if "mean volume:" in line:
                    try:
                        mean_volume = float(
                            line.split("mean volume:")[1].split("dB")[0].strip()
                        )
                    except (IndexError, ValueError):
                        pass
            report.mean_volume_db = mean_volume
            if mean_volume is not None and mean_volume < -50:
                audio_silent = True
                issues.append(
                    f"audio appears silent (mean volume {mean_volume:.1f} dB)"
                )

        report.audio_silent = audio_silent

        # --- Loudness --------------------------------------------------
        loudness = None
        loud_cmd = [
            self.ffmpeg,
            "-hide_banner",
            "-i",
            str(video_path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ]
        loud_out = subprocess.run(
            loud_cmd, capture_output=True, text=True
        ).stderr
        loud_lines = loud_out.splitlines()
        for idx, line in enumerate(loud_lines):
            if "Integrated loudness:" in line and idx + 1 < len(loud_lines):
                try:
                    loudness = float(
                        loud_lines[idx + 1].split("I:")[1].split("LUFS")[0].strip()
                    )
                except (IndexError, ValueError):
                    pass
                break
        report.loudness_lufs = loudness

        # --- Narration presence check ----------------------------------
        if narration_audio_path and narration_audio_path.is_file():
            narration_silent = self._check_audio_silent(narration_audio_path)
            if narration_silent:
                issues.append(
                    "narration audio is silent - TTS may have failed; "
                    "music or tones must not pass as narration"
                )

        # --- Frame extraction ------------------------------------------
        frames: list[np.ndarray] = []
        try:
            import tempfile

            tmp_dir = Path(tempfile.mkdtemp(prefix="aiof-qa-frames-"))
            frames = _extract_frames_ffmpeg(
                self.ffmpeg,
                video_path,
                tmp_dir,
                sample_width=self.thresholds.sample_width,
                sample_height=self.thresholds.sample_height,
                max_frames=self.thresholds.max_sample_frames,
            )
            # Cleanup temp frames.
            import shutil as _shutil

            _shutil.rmtree(tmp_dir, ignore_errors=True)
        except RuntimeError as exc:
            issues.append(str(exc))
            # Frame extraction failure is fail-closed.
            report.passed = False
            report.issues = issues
            report.metrics = {
                "duration": report.duration,
                "width": report.width,
                "height": report.height,
                "fps": report.fps,
                "video_codec": report.video_codec,
                "audio_codec": report.audio_codec,
                "audio_present": report.audio_present,
                "audio_silent": audio_silent,
                "mean_volume_db": mean_volume,
                "loudness_lufs": loudness,
            }
            return report

        # --- Visual analysis -------------------------------------------
        visual = _analyze_frames(frames, self.thresholds)
        issues.extend(visual.issues)
        report.blank_frame_count = visual.blank_frame_count
        report.black_frame_count = visual.black_frame_count
        report.white_frame_count = visual.white_frame_count
        report.repeated_frame_count = visual.repeated_frame_count
        report.frozen_sequences = visual.frozen_sequences
        report.metrics.update(visual.metrics)

        # If static visuals were explicitly requested, drop the frozen-video
        # issue but keep blank-frame and technical checks.
        if static_visuals_requested:
            issues = [
                i for i in issues if "same frame throughout" not in i
            ]

        # --- Final pass/fail -------------------------------------------
        # Fail closed: any issue means failure, unless it's a static-visuals
        # exception and the only issue was the frozen-video check.
        has_technical_failure = bool(issues) or audio_silent
        report.passed = not has_technical_failure

        report.issues = issues
        report.metrics.update(
            {
                "duration": report.duration,
                "width": report.width,
                "height": report.height,
                "fps": report.fps,
                "video_codec": report.video_codec,
                "audio_codec": report.audio_codec,
                "audio_present": report.audio_present,
                "audio_silent": audio_silent,
                "mean_volume_db": mean_volume,
                "loudness_lufs": loudness,
            }
        )
        return report

    def _check_audio_silent(self, audio_path: Path, threshold: float = -45.0) -> bool:
        """Check if an audio file is silent using ffmpeg volumedetect."""
        try:
            ffmpeg = self.ffmpeg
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

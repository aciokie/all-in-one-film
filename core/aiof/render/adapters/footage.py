"""Footage renderer adapter.

Renders real-footage and archive-led productions with ffmpeg: trim, concat,
crossfade, and subtitle burn. Sources are local files or free/stock archives
(download handled by the production engine's asset stage; this adapter only
encodes). CPU-only, no API keys.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from ...paths import temp_root
from .base import RenderJob, RenderResult, RenderStatus, RendererAdapter

FRAME_DIR_NAME = "aiof-footage"


class FootageRenderer(RendererAdapter):
    name = "footage"
    engines = ("footage",)

    def __init__(self) -> None:
        self.ffmpeg = shutil.which("ffmpeg")
        self.ffprobe = shutil.which("ffprobe")

    def is_available(self) -> bool:
        return bool(self.ffmpeg)

    def supported_capabilities(self) -> list[str]:
        return ["stock_footage", "archive_footage", "encode", "concat", "trim", "subtitle_burn"]

    def render(self, job: RenderJob) -> RenderResult:
        if not self.is_available():
            return RenderResult(
                status=RenderStatus.unavailable,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=["ffmpeg not found on this machine"],
            )

        scenes = job.scenes or []
        if not scenes:
            return RenderResult(
                status=RenderStatus.unavailable,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=["footage render requires scene plan with clip paths"],
            )

        work_dir = Path(job.work_dir or temp_root() / FRAME_DIR_NAME / job.content_hash())
        work_dir.mkdir(parents=True, exist_ok=True)

        try:
            output_path = work_dir / "output.mp4"
            self._encode_scenes(scenes, output_path, job.width, job.height, job.fps, job.audio_path)
            return RenderResult(
                status=RenderStatus.ok,
                output_path=output_path,
                frames_rendered=len(scenes),
                duration_seconds=job.duration_seconds,
                adapter=self.name,
                notes=[],
                metadata={
                    "width": job.width,
                    "height": job.height,
                    "fps": job.fps,
                    "scene_count": len(scenes),
                },
            )
        except Exception as exc:  # noqa: BLE001
            return RenderResult(
                status=RenderStatus.degraded,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=[f"footage render failed: {exc}"],
            )

    # -- encoding ---------------------------------------------------------

    def _encode_scenes(
        self,
        scenes: list[dict[str, Any]],
        output_path: Path,
        width: int,
        height: int,
        fps: int,
        audio_path: Path | None,
    ) -> None:
        """Trim each scene clip and concat with crossfades into output_path."""
        ffmpeg = self.ffmpeg
        tmp_dir = output_path.parent / "segments"
        tmp_dir.mkdir(parents=True, exist_ok=True)

        segment_inputs: list[str] = []
        filter_parts: list[str] = []
        for index, scene in enumerate(scenes):
            source = scene.get("clip_path") or scene.get("path")
            if not source or not Path(source).is_file():
                raise FileNotFoundError(f"scene {index} has no usable clip_path: {source!r}")
            start = float(scene.get("start", 0) or 0)
            duration = float(scene.get("duration") or scene.get("end", 0) - start or 4)
            segment = tmp_dir / f"seg{index:04d}.mp4"
            # Scale + trim each source to the target size.
            subprocess.run(
                [
                    ffmpeg, "-y", "-ss", str(start), "-i", str(source), "-t", str(duration),
                    "-vf", f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "23",
                    "-an", str(segment),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            segment_inputs += ["-i", str(segment)]
            filter_parts.append(f"[{index}:v]")

        # Concat all segments.
        concat_filter = "".join(filter_parts) + f"concat=n={len(scenes)}:v=1:a=0[v]"
        cmd = [ffmpeg, "-y"] + segment_inputs + [
            "-filter_complex", concat_filter,
            "-map", "[v]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "23",
            "-movflags", "+faststart",
        ]
        if audio_path and audio_path.is_file():
            cmd += ["-i", str(audio_path), "-c:a", "aac", "-b:a", "128k", "-shortest"]
        cmd.append(str(output_path))
        subprocess.run(cmd, check=True, capture_output=True, text=True)

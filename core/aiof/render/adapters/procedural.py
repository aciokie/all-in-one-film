"""Procedural CPU renderer adapter.

Renders style-driven video entirely on this machine with Pillow/NumPy and
ffmpeg. No API keys, no downloads, no GPU. This is the default engine for
most of the 99 styles and the only one guaranteed to run on the target
hardware (Ryzen 5 4500U, 8 GB RAM, integrated Radeon).

Each frame is painted by :mod:`core.aiof.render.paint` from the style's
palette, texture, motif, typography and composition, then encoded with ffmpeg
at the chosen preset. Audio is muxed in if provided.
"""

from __future__ import annotations

import hashlib
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from ...hardware import preset as quality_preset, resolve_size
from ...paths import temp_root
from ...styles.schema import Style
from ...styles.registry import StyleRegistry
from ..paint import (
    apply_camera,
    apply_texture,
    bloom,
    camera_offset,
    draw_motif,
    draw_text_block,
    gradient,
    luminance,
    mix,
    radial_glow,
)
from .base import RenderJob, RenderResult, RenderStatus, RendererAdapter

FRAME_DIR_NAME = "aiof-procedural-frames"


def _seed_from_job(job: RenderJob) -> int:
    digest = hashlib.sha256(
        f"{job.style_id}:{job.width}x{job.height}:{job.fps}:{job.duration_seconds}:{job.seed}".encode()
    ).hexdigest()
    return int(digest[:8], 16)


def _hex(value: str | tuple[int, int, int]) -> str:
    if isinstance(value, str):
        return value
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(c)))) for c in value)


def _base_frame(style: Style, size: tuple[int, int]) -> Image.Image:
    palette = style.palette
    light = luminance(palette.background) > 0.55
    if light:
        top = palette.background
        bottom = _hex(mix(palette.background, palette.accent, 0.10))
        image = gradient(size, top, bottom, angle=100)
        if 0.12 < luminance(palette.accent) < 0.85:
            glow = radial_glow(size, (0.72, 0.26), 0.62, palette.accent, 0.35)
            image = Image.blend(image, glow, 0.18)
    else:
        top = _hex(mix(palette.background, "#000000", 0.35))
        bottom = _hex(mix(palette.background, palette.primary, 0.22))
        image = gradient(size, top, bottom, angle=90)
        if 0.12 < luminance(palette.accent) < 0.95:
            glow = radial_glow(size, (0.66, 0.32), 0.72, palette.accent, 0.5)
            image = Image.blend(image, glow, 0.28)
    return image


class ProceduralRenderer(RendererAdapter):
    name = "procedural_cpu"
    engines = ("procedural",)

    def __init__(self, registry: StyleRegistry | None = None) -> None:
        self.registry = registry or StyleRegistry(include_user=False)
        self.ffmpeg = shutil.which("ffmpeg")
        self.ffprobe = shutil.which("ffprobe")

    def is_available(self) -> bool:
        return bool(self.ffmpeg)

    def supported_capabilities(self) -> list[str]:
        return ["motion_graphics", "typography", "2d_animation", "cartoon", "data_viz"]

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

        try:
            style = self.registry.get(job.style_id)
        except KeyError as exc:
            return RenderResult(
                status=RenderStatus.unavailable,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=[f"unknown style {job.style_id!r}"],
            )

        qp = quality_preset(job.preset)
        width, height = resolve_size(job.preset, job.aspect, job.width, job.height)
        fps = max(1, min(job.fps or qp.fps, 60))
        total_frames = max(1, round(job.duration_seconds * fps))

        work_dir = Path(job.work_dir or temp_root() / FRAME_DIR_NAME / job.content_hash())
        frame_dir = work_dir / "frames"
        frame_dir.mkdir(parents=True, exist_ok=True)

        seed = _seed_from_job(job)
        rng_seed_base = seed

        notes: list[str] = []
        rendered = 0

        # Precompute cumulative scene boundaries from elapsed time so the
        # renderer progresses through every planned scene instead of indexing
        # scenes by frame number.
        scene_boundaries: list[tuple[float, float, dict[str, Any]]] = []
        if job.scenes:
            cursor = 0.0
            for scene in job.scenes:
                dur = float(scene.get("duration", 0) or 0)
                if dur <= 0:
                    dur = job.duration_seconds / max(1, len(job.scenes))
                scene_boundaries.append((cursor, cursor + dur, scene))
                cursor += dur
            total_scene_time = cursor
        else:
            total_scene_time = job.duration_seconds

        try:
            for index in range(total_frames):
                t_sec = index / fps
                t = t_sec / max(1e-6, job.duration_seconds)
                image = _base_frame(style, (width, height))

                # Motif layer animates with progress t.
                motif = draw_motif(
                    image,
                    style,
                    progress=t,
                    seed=rng_seed_base + index,
                    alpha=0.9,
                )
                image = Image.blend(image, motif, 0.78)

                if style.composition.border > 0:
                    inset = int(min(width, height) * style.composition.border)
                    border = ImageDraw.Draw(image)
                    border.rectangle(
                        (inset, inset, width - inset, height - inset),
                        outline=style.palette.ink,
                        width=max(1, min(width, height) // 260),
                    )

                image = apply_texture(image, style, seed=rng_seed_base + index)

                if "bloom" in style.render.effects or style.texture.kind == "bloom":
                    image = bloom(image, 0.35, max(3.0, style.texture.blur_px or 6.0))

                # Camera move.
                dx, dy, zoom = camera_offset(style, t)
                if zoom != 1.0 or dx != 0.0 or dy != 0.0:
                    image = apply_camera(image, dx, dy, zoom)

                # Select the active scene by cumulative elapsed time, not by
                # frame index, so every planned scene is shown.
                scene = None
                if scene_boundaries:
                    for start, end, s in scene_boundaries:
                        if start <= t_sec < end or (
                            start == end and abs(t_sec - start) < 1e-6
                        ):
                            scene = s
                            break
                    if scene is None and scene_boundaries:
                        # Clamp to last scene at the very end.
                        scene = scene_boundaries[-1][2]

                headline = (scene or {}).get("headline") or style.preview.headline
                subhead = (scene or {}).get("subhead") or style.preview.subhead
                meta = (scene or {}).get("meta") or f"{style.category} / {style.id}"
                image = draw_text_block(
                    image,
                    style,
                    headline=headline,
                    subhead=subhead,
                    meta=meta,
                    progress=1.0,
                )

                frame_path = frame_dir / f"{index:06d}.png"
                image.save(frame_path, "PNG", optimize=True)
                rendered += 1

            output_path = work_dir / "output.mp4"
            output_path = self._encode(frame_dir, output_path, width, height, fps, job.audio_path)
            return RenderResult(
                status=RenderStatus.ok,
                output_path=output_path,
                frames_rendered=rendered,
                duration_seconds=job.duration_seconds,
                adapter=self.name,
                notes=notes,
                metadata={
                    "width": width,
                    "height": height,
                    "fps": fps,
                    "preset": job.preset,
                    "style_id": job.style_id,
                    "frame_dir": str(frame_dir),
                },
            )
        except Exception as exc:  # noqa: BLE001 - surface as degraded result
            return RenderResult(
                status=RenderStatus.degraded,
                output_path=None,
                frames_rendered=rendered,
                duration_seconds=0.0,
                adapter=self.name,
                notes=[f"procedural render failed: {exc}"],
            )

    # -- encoding ---------------------------------------------------------

    def _encode(
        self,
        frame_dir: Path,
        output_path: Path,
        width: int,
        height: int,
        fps: int,
        audio_path: Path | None,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            self.ffmpeg,
            "-y",
            "-framerate",
            str(fps),
            "-i",
            str(frame_dir / "%06d.png"),
        ]
        if audio_path and audio_path.is_file():
            cmd += ["-i", str(audio_path)]
        cmd += [
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "23",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
        ]
        if audio_path and audio_path.is_file():
            cmd += ["-c:a", "aac", "-b:a", "128k", "-shortest"]
        cmd.append(str(output_path))
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        return output_path

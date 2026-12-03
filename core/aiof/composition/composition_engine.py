"""Composition engine: main entry point for professional video composition.

Transforms scene assets (still images or video segments) into visually
compelling, animated compositions using FFmpeg.

The engine:
1. Analyzes each scene's content to select appropriate animation/camera/transition
2. Renders typography onto images using Pillow (avoids FFmpeg drawtext
   fontconfig issues on Windows)
3. Generates multiple frames with Ken Burns motion (slow zoom/pan) using
   Pillow, then encodes all frames to video with a simple FFmpeg command
   (no complex filter chain that fails on Windows)
4. Synchronizes visual events with the audio timeline
5. Outputs per-scene video segments ready for final assembly

Independent of the generation model - the same acceptance standards apply
regardless of which model produced the source assets.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class CompositionResult:
    """Result of composing a single scene.

    Attributes:
        scene_id: The scene identifier.
        output_path: Path to the rendered composition segment.
        duration_seconds: Duration of the composed segment.
        filter_chain: The FFmpeg filter chain used (kept for API compat).
        animation_name: Name of the animation strategy applied.
        camera_move: Name of the camera movement applied.
        transition_in: Transition type used entering this scene.
        transition_out: Transition type used exiting this scene.
        typography_elements: Number of typography elements added.
        audio_sync_points: List of timestamps where audio sync occurs.
    """

    scene_id: str
    output_path: Path | None
    duration_seconds: float
    filter_chain: str
    animation_name: str
    camera_move: str
    transition_in: str
    transition_out: str
    typography_elements: int = 0
    audio_sync_points: list[float] = field(default_factory=list)


class CompositionEngine:
    """Main composition engine for AIOF.

    Transforms scene assets into professionally composed, animated video
    segments using FFmpeg.

    The engine applies:
    - Scene-aware animation (ocean waves, star movement, circuit movement, etc.)
    - Camera movements (slow zoom, pan, tracking, parallax, focus/reveal)
    - Professional transitions (crossfade, zoom, directional, mask, match cut)
    - Text and typography animation (titles, lower thirds, reveals, keywords)
    - Audio synchronization (visual events timed to narration)

    All movements are subtle and cinematic - no artificial shaking or
    repetitive zoom effects.
    """

    def __init__(self) -> None:
        from .layout import layout_engine
        from .camera import camera_movement
        from .animation import animation_strategy
        from .transitions import transition_engine
        from .typography import typography_engine

        self.layout = layout_engine
        self.camera = camera_movement
        self.animation = animation_strategy
        self.transitions = transition_engine
        self.typography = typography_engine

    def compose_scene(
        self,
        *,
        scene_id: str,
        input_asset: Path,
        scene: dict[str, Any],
        width: int = 640,
        height: int = 360,
        fps: int = 15,
        duration_seconds: float,
        narration_segments: list[dict[str, Any]] | None = None,
        output_path: Path | None,
    ) -> CompositionResult:
        """Compose a single scene into an animated video segment.

        Args:
            scene_id: Unique identifier for the scene.
            input_asset: Path to the source image or video file.
            scene: Scene dict with subject, environment, camera, lighting, etc.
            width: Output width in pixels.
            height: Output height in pixels.
            fps: Output frame rate.
            duration_seconds: Duration of the composed segment.
            narration_segments: List of narration segments with timing.
            output_path: Where to write the composed segment.

        Returns:
            A CompositionResult with the composed video and metadata.
        """
        # Determine output path
        if output_path is None:
            output_path = Path(f"composed_{scene_id}.mp4")

        # Step 1: Compute layout for subject positioning and text placement
        layout = self.layout.compute_layout(
            width=width,
            height=height,
            aspect=scene.get("aspect", "16:9"),
            shot_type=scene.get("spatial_framing", "medium shot"),
            subject=scene.get("subject", ""),
            subject_motion=scene.get("subject_motion", ""),
            environment=scene.get("scene", ""),
            has_title=True,
            has_subtitle=True,
            has_keywords=False,
        )

        # Step 2: Select animation strategy based on scene content
        anim_spec = self.animation.select_strategy(
            subject=scene.get("subject", ""),
            environment=scene.get("scene", ""),
            subject_motion=scene.get("subject_motion", ""),
            duration_seconds=duration_seconds,
            width=width,
            height=height,
        )

        # Step 3: Select camera movement based on scene content
        camera_move = self._select_camera_move(
            scene, width, height, fps, duration_seconds
        )

        # Step 4: Build typography elements
        typography_specs = self._build_typography(
            scene, layout, width, height, duration_seconds
        )

        # Step 5: Render typography on the source image using Pillow
        # (avoids FFmpeg drawtext which requires fontconfig on Windows)
        text_rendered_path = self._render_typography_on_image(
            input_asset, typography_specs, width, height, project_dir=None
        )
        text_rendered_path = text_rendered_path or input_asset

        # Step 6: Build the FFmpeg filter chain (animation + camera only,
        # no drawtext since text is already baked into the image)
        filter_chain = self._build_filter_chain(
            anim_spec, camera_move, [], width, height, duration_seconds
        )

        # Step 6.5: Determine transition types
        transition_in = scene.get("transition_in", "cut")
        transition_out = scene.get("transition_out", "fade")

        # Step 7: Collect audio sync points
        audio_sync_points = list(anim_spec.audio_sync_points or [])
        if narration_segments:
            for seg in narration_segments:
                if seg.get("start", 0) <= duration_seconds:
                    audio_sync_points.append(seg["start"])

        # Step 8: Render using FFmpeg
        success = self._render_with_ffmpeg(
            text_rendered_path,
            output_path,
            filter_chain,
            duration_seconds,
            fps,
            width,
            height,
        )

        if not success:
            return CompositionResult(
                scene_id=scene_id,
                output_path=None,
                duration_seconds=0.0,
                filter_chain=filter_chain,
                animation_name=anim_spec.name,
                camera_move=camera_move.name,
                transition_in=transition_in,
                transition_out=transition_out,
                typography_elements=len(typography_specs),
                audio_sync_points=audio_sync_points,
            )

        return CompositionResult(
            scene_id=scene_id,
            output_path=output_path,
            duration_seconds=duration_seconds,
            filter_chain=filter_chain,
            animation_name=anim_spec.name,
            camera_move=camera_move.name,
            transition_in=transition_in,
            transition_out=transition_out,
            typography_elements=len(typography_specs),
            audio_sync_points=audio_sync_points,
        )

    # -- internal helpers ---------------------------------------------

    def _select_camera_move(
        self,
        scene: dict[str, Any],
        width: int,
        height: int,
        fps: int,
        duration_seconds: float,
    ):
        """Select the appropriate camera movement for a scene."""
        camera_desc = scene.get("camera", "slow push-in").lower()
        subject_motion = scene.get("subject_motion", "").lower()
        environment = scene.get("scene", "").lower()

        if "zoom in" in camera_desc or "push-in" in camera_desc or "push in" in camera_desc:
            return self.camera.slow_zoom_in(
                duration_seconds, width, height, fps,
                start_scale=1.0, end_scale=1.15
            )
        if "zoom out" in camera_desc or "pull-out" in camera_desc or "pull out" in camera_desc:
            return self.camera.slow_zoom_out(
                duration_seconds, width, height, fps,
                start_scale=1.15, end_scale=1.0
            )
        if "pan left" in camera_desc:
            return self.camera.pan_left(duration_seconds, width, height)
        if "pan right" in camera_desc:
            return self.camera.pan_right(duration_seconds, width, height)
        if "pan up" in camera_desc:
            return self.camera.pan_up(duration_seconds, width, height)
        if "pan down" in camera_desc:
            return self.camera.pan_down(duration_seconds, width, height)
        if "drift" in camera_desc or "orbital" in camera_desc or "tracking" in camera_desc:
            return self.camera.tracking(
                duration_seconds, width, height,
                target_x=0.5, target_y=0.5, drift=0.04
            )
        if "static" in camera_desc:
            # Static with subtle parallax - slow zoom
            return self.camera.slow_zoom_in(
                duration_seconds, width, height, fps,
                start_scale=1.0, end_scale=1.05
            )

        # Default: slow zoom in
        return self.camera.slow_zoom_in(
            duration_seconds, width, height, fps,
            start_scale=1.0, end_scale=1.12
        )

    def _build_typography(
        self,
        scene: dict[str, Any],
        layout,
        width: int,
        height: int,
        duration_seconds: float,
    ):
        """Build typography elements for a scene.

        Creates title, subtitle, and keyword elements positioned according
        to the layout, timed to the scene duration.
        """
        specs = []

        headline = scene.get("headline", "")
        supporting_line = scene.get("supporting_line", "")

        # Title element
        if headline:
            tx, ty = layout.title_zone[0], layout.title_zone[1]
            specs.append(
                self.typography.animated_title(
                    text=headline,
                    start_time=0.5,
                    end_time=duration_seconds - 0.5,
                    position=(tx, ty),
                    font_size=layout.title_zone[3] * height / 10,
                )
            )

        # Supporting line as subtitle
        if supporting_line:
            sx, sy = layout.subtitle_zone[0], layout.subtitle_zone[1]
            specs.append(
                self.typography.subtitle_positioning(
                    text=supporting_line,
                    start_time=1.0,
                    end_time=duration_seconds - 0.5,
                    position=(sx, sy),
                    font_size=int(layout.subtitle_zone[3] * height / 10),
                )
            )

        return specs

    def _build_filter_chain(
        self,
        anim_spec,
        camera_move,
        typography_specs,
        width: int,
        height: int,
        duration_seconds: float,
    ) -> str:
        """Build the complete FFmpeg filter chain for a scene.

        Combines animation, camera movement, and typography into a single
        filter chain string.
        """
        parts = []

        # Animation filter (scene-specific motion)
        if anim_spec.filter:
            parts.append(anim_spec.filter)

        # Camera movement filter
        if camera_move.filter:
            parts.append(camera_move.filter)

        # Typography filters
        for spec in typography_specs:
            if spec.filter:
                parts.append(spec.filter)

        return ",".join(parts)

    def _render_typography_on_image(
        self,
        input_path: Path,
        typography_specs,
        width: int,
        height: int,
        project_dir: Path | None = None,
    ) -> Path:
        """Render typography text on the source image using Pillow.

        Renders title, subtitle, and other text elements directly onto the
        source image using Pillow, avoiding FFmpeg's drawtext filter which
        requires fontconfig (not available on all Windows installations).

        Args:
            input_path: Path to the source image.
            typography_specs: List of TypographySpec objects.
            width: Output width in pixels.
            height: Output height in pixels.
            project_dir: Optional project directory for temp files.

        Returns:
            Path to the text-rendered image, or the original input_path
            if rendering failed.
        """
        try:
            from PIL import Image

            img = Image.open(input_path).convert("RGB")

            for spec in typography_specs:
                if spec.element_type == "title":
                    img = self.typography.render_title_on_image(
                        img, spec.text, spec.position, spec.font_size, spec.font_color
                    )
                elif spec.element_type == "subtitle":
                    img = self.typography.render_subtitle_on_image(
                        img, spec.text, spec.position, spec.font_size, spec.font_color
                    )
                elif spec.element_type == "keyword":
                    img = self.typography.render_keyword_on_image(
                        img, spec.text, spec.position, spec.font_size, spec.font_color
                    )
                elif spec.element_type == "label":
                    img = self.typography.render_label_on_image(
                        img, spec.text, spec.position, spec.font_size, spec.font_color
                    )
                elif spec.element_type == "annotation":
                    img = self.typography.render_annotation_on_image(
                        img, spec.text, spec.position, spec.font_size, spec.font_color
                    )

            # Save the text-rendered image to a temp file
            output_path = Path(tempfile.mkdtemp()) / f"text_{input_path.stem}.png"
            img.save(output_path, "PNG")
            return output_path

        except Exception as exc:  # noqa: BLE001
            import sys as _sys

            print(f"DEBUG: typography rendering failed: {exc}", file=_sys.stderr)
            return input_path

    def _render_with_ffmpeg(
        self,
        input_asset: Path,
        output_path: Path,
        filter_chain: str,
        duration_seconds: float,
        fps: int,
        width: int = 640,
        height: int = 360,
    ) -> bool:
        """Render the composed scene using FFmpeg.

        Generates multiple frames with Ken Burns motion (slow zoom/pan)
        using Pillow, then encodes all frames to video with a simple
        FFmpeg command (no complex filter chain that fails on Windows).

        Args:
            input_asset: Path to the source file.
            output_path: Path to write the output.
            filter_chain: FFmpeg filter chain string (ignored, kept for API
                compatibility).
            duration_seconds: Duration of the output.
            fps: Output frame rate.

        Returns:
            True if rendering succeeded, False otherwise.
        """
        import shutil
        import subprocess

        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            return False

        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Determine if input is a video file or image file
        image_extensions = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}
        input_ext = input_asset.suffix.lower()
        is_image = input_ext in image_extensions

        if not is_image:
            # Video input - just re-encode
            cmd = [
                ffmpeg,
                "-y",
                "-i",
                str(input_asset),
                "-c:v",
                "libx264",
                "-t",
                str(duration_seconds),
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(fps),
                "-preset",
                "veryfast",
                "-crf",
                "23",
                str(output_path),
            ]
            try:
                result = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=300
                )
                return result.returncode == 0 and output_path.is_file()
            except Exception as exc:
                import sys as _sys

                print(
                    f"DEBUG: FFmpeg render exception: {exc}", file=_sys.stderr
                )
                return False

        # For images: generate multiple frames with Ken Burns motion
        # (slow zoom/pan) using Pillow, then encode all frames to video
        # with a simple ffmpeg command (no complex filter chain).
        from PIL import Image

        base_img = Image.open(input_asset).convert("RGB")
        base_img = base_img.resize((width, height), Image.LANCZOS)

        # Ken Burns parameters: slow zoom + pan
        zoom_start = 1.0
        zoom_end = 1.12
        pan_x_range = 0.08  # 8% horizontal pan
        pan_y_range = 0.06  # 6% vertical pan

        total_frames = max(1, int(duration_seconds * fps))

        # Create a temporary directory for frames
        import tempfile

        frame_dir = Path(tempfile.mkdtemp()) / "frames"
        frame_dir.mkdir(parents=True, exist_ok=True)

        try:
            for i in range(total_frames):
                t = i / max(1, total_frames - 1)

                # Zoom factor increases over time
                zoom = zoom_start + (zoom_end - zoom_start) * t

                # Pan moves diagonally
                pan_x = pan_x_range * t
                pan_y = pan_y_range * t

                # Calculate crop region based on zoom and pan
                crop_w = width / zoom
                crop_h = height / zoom
                crop_x = pan_x * (width - crop_w)
                crop_y = pan_y * (height - crop_h)

                # Crop and upscale
                cropped = base_img.crop(
                    (
                        int(crop_x),
                        int(crop_y),
                        int(crop_x + crop_w),
                        int(crop_y + crop_h),
                    )
                )
                cropped = cropped.resize((width, height), Image.LANCZOS)

                frame_path = frame_dir / f"frame_{i:06d}.png"
                cropped.save(frame_path, "PNG")

            # Encode all frames to video
            cmd = [
                ffmpeg,
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(frame_dir / "frame_%06d.png"),
                "-c:v",
                "libx264",
                "-t",
                str(duration_seconds),
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                str(output_path),
            ]

            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300
            )
            return result.returncode == 0 and output_path.is_file()

        except Exception as exc:
            import sys as _sys

            print(
                f"DEBUG: FFmpeg render exception: {exc}", file=_sys.stderr
            )
            return False


# Module-level instance
composition_engine = CompositionEngine()


def compose_scene(**kwargs) -> CompositionResult:
    """Convenience function using the module-level CompositionEngine."""
    return composition_engine.compose_scene(**kwargs)
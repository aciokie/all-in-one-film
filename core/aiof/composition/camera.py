"""Reusable camera movement strategies.

Generates FFmpeg filter expressions for camera moves:
- Slow zoom in and out
- Pan left and right
- Tracking movement
- Parallax
- Focus and reveal transitions
- Smooth movement between compositions

All movements are subtle and cinematic - no artificial shaking or
repetitive zoom effects.

Filter expressions avoid colons inside expressions to prevent FFmpeg
from misparsing them as argument separators.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class CameraMove:
    """A single camera movement specification.

    Attributes:
        name: Human-readable move name.
        filter: FFmpeg video filter string.
        duration_seconds: How long the move lasts.
        ease: Easing function name ("linear", "ease_in", "ease_out", "ease_in_out").
    """

    name: str
    filter: str
    duration_seconds: float
    ease: str = "ease_in_out"


class CameraMovement:
    """Generates camera movement filter expressions for FFmpeg.

    All movements operate on a source frame scaled up slightly (to allow
    movement without exposing edges), then cropped back to the output
    resolution. Uses zoompan and scale/crop with simple expressions that
    avoid colons inside expressions (which FFmpeg would misparse as
    argument separators).
    """

    # Default scale factor for camera moves (20% overscan)
    OVERSANC = 1.20

    def slow_zoom_in(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        fps: int = 15,
        start_scale: float = 1.0,
        end_scale: float = 1.15,
    ) -> CameraMove:
        """Slow zoom in: camera appears to move closer to the subject."""
        # Use zoompan for smooth zoom with easing
        filter_str = (
            f"zoompan=z='min(zoom+0.003,"
            f"{end_scale})':d={int(duration_seconds * fps)}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"s={width}x{height}:fps={fps}"
        )
        return CameraMove(
            name="slow_zoom_in",
            filter=filter_str,
            duration_seconds=duration_seconds,
            ease="ease_in_out",
        )

    def slow_zoom_out(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        start_scale: float = 1.15,
        end_scale: float = 1.0,
    ) -> CameraMove:
        """Slow zoom out: camera appears to move away from the subject."""
        filter_str = (
            f"zoompan=z='max(zoom-0.003,"
            f"{end_scale})':d={int(duration_seconds * 15)}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"s={width}x{height}:fps={fps}"
        )
        return CameraMove(
            name="slow_zoom_out",
            filter=filter_str,
            duration_seconds=duration_seconds,
            ease="ease_in_out",
        )

    def pan_left(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        pan_amount: float = 0.15,
    ) -> CameraMove:
        """Pan left: camera moves horizontally to the left."""
        filter_str = (
            f"scale=iw*{self.OVERSANC}:ih*{self.OVERSANC},"
            f"crop='iw/{self.OVERSANC}:ih/{self.OVERSANC}:"
            f"(t/{duration_seconds})*{pan_amount}*iw/{self.OVERSANC}:"
            f"(ih-ih/{self.OVERSANC})/2'"
        )
        return CameraMove(
            name="pan_left",
            filter=filter_str,
            duration_seconds=duration_seconds,
            ease="linear",
        )

    def pan_right(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        pan_amount: float = 0.15,
    ) -> CameraMove:
        """Pan right: camera moves horizontally to the right."""
        filter_str = (
            f"scale=iw*{self.OVERSANC}:ih*{self.OVERSANC},"
            f"crop='iw/{self.OVERSANC}:ih/{self.OVERSANC}:"
            f"(1-{pan_amount})*iw/{self.OVERSANC}-"
            f"(t/{duration_seconds})*{pan_amount}*iw/{self.OVERSANC}:"
            f"(ih-ih/{self.OVERSANC})/2'"
        )
        return CameraMove(
            name="pan_right",
            filter=filter_str,
            duration_seconds=duration_seconds,
            ease="linear",
        )

    def pan_up(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        pan_amount: float = 0.10,
    ) -> CameraMove:
        """Pan up: camera moves vertically upward."""
        filter_str = (
            f"scale=iw*{self.OVERSANC}:ih*{self.OVERSANC},"
            f"crop='iw/{self.OVERSANC}:ih/{self.OVERSANC}:"
            f"(iw-iw/{self.OVERSANC})/2:"
            f"(t/{duration_seconds})*{pan_amount}*ih/{self.OVERSANC}'"
        )
        return CameraMove(
            name="pan_up",
            filter=filter_str,
            duration_seconds=duration_seconds,
            ease="linear",
        )

    def pan_down(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        pan_amount: float = 0.10,
    ) -> CameraMove:
        """Pan down: camera moves vertically downward."""
        filter_str = (
            f"scale=iw*{self.OVERSANC}:ih*{self.OVERSANC},"
            f"crop='iw/{self.OVERSANC}:ih/{self.OVERSANC}:"
            f"(iw-iw/{self.OVERSANC})/2:"
            f"(1-{pan_amount})*ih/{self.OVERSANC}-"
            f"(t/{duration_seconds})*{pan_amount}*ih/{self.OVERSANC}'"
        )
        return CameraMove(
            name="pan_down",
            filter=filter_str,
            duration_seconds=duration_seconds,
            ease="linear",
        )

    def tracking(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        target_x: float = 0.5,
        target_y: float = 0.5,
        drift: float = 0.04,
    ) -> CameraMove:
        """Tracking movement: camera follows a subject with slight drift."""
        filter_str = (
            f"scale=iw*{self.OVERSANC}:ih*{self.OVERSANC},"
            f"crop='iw/{self.OVERSANC}:ih/{self.OVERSANC}:"
            f"({target_x}*iw/2+{drift}*iw*sin(t*0.5))-"
            f"(iw/{self.OVERSANC})/2:"
            f"({target_y}*ih/2+{drift}*ih*cos(t*0.3))-"
            f"(ih/{self.OVERSANC})/2'"
        )
        return CameraMove(
            name="tracking",
            filter=filter_str,
            duration_seconds=duration_seconds,
            ease="linear",
        )

    def parallax_offsets(
        self,
        layers: int = 3,
    ) -> list[tuple[str, str]]:
        """Generate parallax offset expressions for multiple depth layers.

        Returns a list of (x_expr, y_expr) tuples that can be used with
        FFmpeg's overlay filter to create parallax effects. Each layer
        moves at a different speed/direction.

        These expressions avoid colons to prevent FFmpeg parsing issues.
        """
        offsets = []
        for i in range(layers):
            offset_x = f"{i}*iw/{layers}*sin(t*{0.3 + i * 0.1})"
            offset_y = f"{i}*ih/{layers}*cos(t*{0.2 + i * 0.15})"
            offsets.append((offset_x, offset_y))
        return offsets

    def focus_reveal(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        focus_x: float = 0.5,
        focus_y: float = 0.5,
        start_blur: float = 10.0,
        end_blur: float = 0.0,
    ) -> CameraMove:
        """Focus and reveal transition: starts blurred, sharpens on subject."""
        filter_str = (
            f"scale=iw*{self.OVERSANC}:ih*{self.OVERSANC},"
            f"boxblur={start_blur}*(1-t/{duration_seconds}):1,"
            f"crop='iw/{self.OVERSANC}:ih/{self.OVERSANC}:"
            f"({focus_x}*iw/2)-(iw/{self.OVERSANC})/2:"
            f"({focus_y}*ih/2)-(ih/{self.OVERSANC})/2'"
        )
        return CameraMove(
            name="focus_reveal",
            filter=filter_str,
            duration_seconds=duration_seconds,
            ease="ease_out",
        )

    def smooth_composition_transition(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        from_comp: dict[str, Any] | None = None,
        to_comp: dict[str, Any] | None = None,
    ) -> CameraMove:
        """Smooth movement between two compositions.

        Interpolates camera position from one composition's focal point
        to another's, creating a smooth cinematic move.
        """
        from_x = from_comp.get("focal_x", 0.5) if from_comp else 0.5
        from_y = from_comp.get("focal_y", 0.5) if from_comp else 0.5
        to_x = to_comp.get("focal_x", 0.5) if to_comp else 0.5
        to_y = to_comp.get("focal_y", 0.5) if to_comp else 0.5

        filter_str = (
            f"scale=iw*{self.OVERSANC}:ih*{self.OVERSANC},"
            f"crop='iw/{self.OVERSANC}:ih/{self.OVERSANC}:"
            f"({from_x}+({to_x}-{from_x})*t/{duration_seconds})*iw/"
            f"{self.OVERSANC}-(iw/{self.OVERSANC})/2:"
            f"({from_y}+({to_y}-{from_y})*t/{duration_seconds})*ih/"
            f"{self.OVERSANC}-(ih/{self.OVERSANC})/2'"
        )
        return CameraMove(
            name="smooth_composition_transition",
            filter=filter_str,
            duration_seconds=duration_seconds,
            ease="ease_in_out",
        )


# Module-level instance
camera_movement = CameraMovement()


def slow_zoom_in(**kwargs) -> CameraMove:
    return camera_movement.slow_zoom_in(**kwargs)


def slow_zoom_out(**kwargs) -> CameraMove:
    return camera_movement.slow_zoom_out(**kwargs)


def pan_left(**kwargs) -> CameraMove:
    return camera_movement.pan_left(**kwargs)


def pan_right(**kwargs) -> CameraMove:
    return camera_movement.pan_right(**kwargs)


def pan_up(**kwargs) -> CameraMove:
    return camera_movement.pan_up(**kwargs)


def pan_down(**kwargs) -> CameraMove:
    return camera_movement.pan_down(**kwargs)


def tracking(**kwargs) -> CameraMove:
    return camera_movement.tracking(**kwargs)


def focus_reveal(**kwargs) -> CameraMove:
    return camera_movement.focus_reveal(**kwargs)

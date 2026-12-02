"""Renderer adapter interface and shared result types.

Every renderer adapter turns a style + a scene plan into rendered frames (or a
finished video) without knowing about the production engine's business logic.
Adapters are capability-based: a style declares which ``render.engines`` it
needs, and the engine picks an adapter that supports them.

A render job is described by :class:`RenderJob` and answered with
:class:`RenderResult`. Both are plain dataclasses so adapters can be tested in
isolation and the engine can cache on the job's content hash.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


class RenderStatus(str, Enum):
    ok = "ok"
    degraded = "degraded"   # rendered, but with a known limitation
    unavailable = "unavailable"  # adapter cannot run on this machine


@dataclass(frozen=True)
class RenderJob:
    """A single render request."""

    style_id: str
    # Output frame size (even pixels) and duration.
    width: int
    height: int
    fps: int
    duration_seconds: float
    # What the style's preset calls for; callers may override.
    preset: str = "standard"
    aspect: str = "16:9"
    # Per-frame payload: the scene plan (list of frames) or None for a style
    # loop that the adapter drives itself (e.g. a procedural motif animation).
    scenes: list[dict[str, Any]] | None = None
    # Audio to mux (path or None).
    audio_path: Path | None = None
    # Working directory for intermediates (never auto-deleted).
    work_dir: Path | None = None
    seed: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    def content_hash(self) -> str:
        """Stable hash of everything that affects output bytes (for caching)."""
        import hashlib
        import json

        payload = {
            "style_id": self.style_id,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "duration_seconds": self.duration_seconds,
            "preset": self.preset,
            "aspect": self.aspect,
            "scenes": self.scenes,
            "audio_path": str(self.audio_path) if self.audio_path else None,
            "seed": self.seed,
            "extra": self.extra,
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode("utf-8")
        ).hexdigest()[:16]


@dataclass(frozen=True)
class RenderResult:
    status: RenderStatus
    output_path: Path | None
    frames_rendered: int
    duration_seconds: float
    adapter: str
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "output_path": str(self.output_path) if self.output_path else None,
            "frames_rendered": self.frames_rendered,
            "duration_seconds": self.duration_seconds,
            "adapter": self.adapter,
            "notes": list(self.notes),
            "metadata": dict(self.metadata),
        }


@runtime_checkable
class RendererAdapter(Protocol):
    """A renderer that can produce video frames from a style."""

    name: str
    engines: tuple[str, ...]

    def is_available(self) -> bool: ...

    def render(self, job: RenderJob) -> RenderResult: ...

    def supported_capabilities(self) -> list[str]:
        return []

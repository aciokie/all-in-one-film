"""Renderer adapter public surface.

``AdapterRegistry.discover()`` instantiates every importable adapter and is the
single entry point the production engine uses to resolve a style's
``render.engines`` to an available renderer.
"""

from .base import RenderJob, RenderResult, RenderStatus, RendererAdapter
from .footage import FootageRenderer
from .procedural import ProceduralRenderer
from .registry import AdapterRegistry

try:  # pragma: no cover - optional Node-based adapters
    from .hyperframes import HyperFramesRenderer
    from .remotion import RemotionRenderer
    from .threejs import ThreeJsRenderer
except Exception:  # pragma: no cover - import failure handled at discover time
    HyperFramesRenderer = None  # type: ignore[assignment]
    RemotionRenderer = None  # type: ignore[assignment]
    ThreeJsRenderer = None  # type: ignore[assignment]

__all__ = [
    "AdapterRegistry",
    "FootageRenderer",
    "HyperFramesRenderer",
    "ProceduralRenderer",
    "RenderJob",
    "RenderResult",
    "RenderStatus",
    "RendererAdapter",
    "RemotionRenderer",
    "ThreeJsRenderer",
]

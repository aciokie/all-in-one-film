"""Renderer adapter registry.

Maps engine names (from a style's ``render.engines``) to the adapter that can
render them, and reports which engines are available on this machine. The
production engine consults this registry to pick a render path for a job.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ...paths import temp_root
from .base import RenderJob, RenderResult, RenderStatus, RendererAdapter
from .footage import FootageRenderer
from .procedural import ProceduralRenderer

try:  # pragma: no cover - optional Node-based adapters
    from .remotion import RemotionRenderer
    from .threejs import ThreeJsRenderer
    from .hyperframes import HyperFramesRenderer
except Exception:  # pragma: no cover - module import failure is handled at runtime
    RemotionRenderer = None  # type: ignore[assignment]
    ThreeJsRenderer = None  # type: ignore[assignment]
    HyperFramesRenderer = None  # type: ignore[assignment]


@dataclass
class AdapterRegistry:
    """Holds one instance of each adapter and resolves engines to adapters."""

    adapters: dict[str, RendererAdapter] = field(default_factory=dict)

    @classmethod
    def discover(cls) -> "AdapterRegistry":
        """Instantiate every adapter that can be imported and report availability."""
        registry = cls()
        registry._register(ProceduralRenderer())
        registry._register(FootageRenderer())
        if RemotionRenderer is not None:
            try:
                registry._register(RemotionRenderer())
            except Exception:
                pass
        if ThreeJsRenderer is not None:
            try:
                registry._register(ThreeJsRenderer())
            except Exception:
                pass
        if HyperFramesRenderer is not None:
            try:
                registry._register(HyperFramesRenderer())
            except Exception:
                pass
        return registry

    def _register(self, adapter: RendererAdapter) -> None:
        for engine in adapter.engines:
            self.adapters[engine] = adapter

    def for_engine(self, engine: str) -> RendererAdapter | None:
        return self.adapters.get(engine)

    def adapters_for_style(self, engines: tuple[str, ...]) -> list[RendererAdapter]:
        """Return the ordered list of adapters that can render a style's engines.

        Prefers adapters whose engines are all requested, then falls back to
        per-engine adapters in style order.
        """
        found: list[RendererAdapter] = []
        seen: set[str] = set()
        for engine in engines:
            adapter = self.for_engine(engine)
            if adapter and id(adapter) not in seen:
                found.append(adapter)
                seen.add(id(adapter))
        return found

    def available_engines(self) -> list[str]:
        return [engine for engine, adapter in self.adapters.items() if adapter.is_available()]

    def unavailable_engines(self) -> list[str]:
        return [engine for engine, adapter in self.adapters.items() if not adapter.is_available()]

    def report(self) -> dict[str, Any]:
        return {
            "temp_root": str(temp_root()),
            "adapters": [
                {
                    "name": adapter.name,
                    "engines": list(adapter.engines),
                    "available": adapter.is_available(),
                    "capabilities": adapter.supported_capabilities(),
                }
                for adapter in sorted(self.adapters.values(), key=lambda a: a.name)
            ],
            "available_engines": self.available_engines(),
            "unavailable_engines": self.unavailable_engines(),
        }

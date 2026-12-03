"""Professional composition and animation engine for AIOF.

Transforms scene assets into visually compelling, animated compositions
using FFmpeg filter chains. Independent of the generation model — the same
acceptance standards apply regardless of which model produced the source
assets.

Modules:
- layout: Intelligent subject positioning, visual hierarchy, FG/MG/BG balance
- camera: Camera movement strategies (zoom, pan, tracking, parallax)
- animation: Scene-aware animation (ocean, space, technology, nature, etc.)
- transitions: Professional scene transitions (crossfade, zoom, mask, etc.)
- typography: Text animation (titles, lower thirds, reveals, keywords)
- composition_engine: Main engine tying everything together
"""

from .composition_engine import CompositionEngine, CompositionResult
from .layout import CompositionLayout, LayoutEngine
from .camera import CameraMovement, CameraMove
from .animation import AnimationStrategy, AnimationSpec
from .transitions import TransitionEngine, TransitionSpec
from .typography import TypographyEngine, TypographySpec

__all__ = [
    "CompositionEngine",
    "CompositionResult",
    "CompositionLayout",
    "LayoutEngine",
    "CameraMovement",
    "CameraMove",
    "AnimationStrategy",
    "AnimationSpec",
    "TransitionEngine",
    "TransitionSpec",
    "TypographyEngine",
    "TypographySpec",
]

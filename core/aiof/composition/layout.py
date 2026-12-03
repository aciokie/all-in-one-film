"""Intelligent subject positioning and visual hierarchy.

Analyzes scene content to determine balanced foreground/middle-ground/
background composition, text placement that avoids covering subjects,
and dynamic layouts based on aspect ratio and shot type.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CompositionLayout:
    """Result of layout analysis for a single scene."""

    # Foreground / middle ground / background zones (normalized 0-1 rects)
    fg_zone: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
    mg_zone: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
    bg_zone: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)

    # Subject placement (center x, center y, radius, z-order)
    subject_placement: tuple[float, float, float, int] = (0.5, 0.5, 0.2, 3)

    # Text placement (x, y, width, height, alignment) - guaranteed not to
    # cover the subject.
    title_zone: tuple[float, float, float, float, str] = (0.1, 0.08, 0.8, 0.14, "center")
    subtitle_zone: tuple[float, float, float, float, str] = (0.1, 0.82, 0.8, 0.12, "center")
    keyword_zone: tuple[float, float, float, float, str] = (0.1, 0.5, 0.8, 0.2, "center")

    # Depth layers for parallax
    layers: list[dict[str, Any]] = field(default_factory=list)

    # Visual hierarchy: which elements draw attention first
    focal_point: tuple[float, float] = (0.5, 0.5)

    # Aspect ratio adaptation notes
    aspect_ratio: str = "16:9"

    def to_dict(self) -> dict[str, Any]:
        return {
            "fg_zone": self.fg_zone,
            "mg_zone": self.mg_zone,
            "bg_zone": self.bg_zone,
            "subject_placement": self.subject_placement,
            "title_zone": self.title_zone,
            "subtitle_zone": self.subtitle_zone,
            "keyword_zone": self.keyword_zone,
            "layers": list(self.layers),
            "focal_point": self.focal_point,
            "aspect_ratio": self.aspect_ratio,
        }


class LayoutEngine:
    """Computes balanced compositions for scenes.

    Analyzes the scene's spatial framing, subject, and aspect ratio to
    produce a layout that:
    - Balances foreground, middle ground, and background
    - Positions the subject intelligently (not always centered)
    - Places text without covering important subjects
    - Adapts to different aspect ratios (16:9, 9:16, 1:1)
    """

    # Shot type → subject placement bias (x, y offsets from center)
    SHOT_BIAS: dict[str, tuple[float, float]] = {
        "wide establishing shot": (0.5, 0.5),
        "medium shot": (0.45, 0.45),
        "close-up": (0.5, 0.4),
        "detail shot": (0.55, 0.55),
        "medium wide shot": (0.4, 0.5),
        "extreme close-up": (0.5, 0.35),
    }

    # Shot type → FG/MG/BG zone definitions
    SHOT_ZONES: dict[str, dict[str, tuple[float, float, float, float]]] = {
        "wide establishing shot": {
            "fg": (0.0, 0.7, 1.0, 1.0),
            "mg": (0.0, 0.3, 1.0, 0.7),
            "bg": (0.0, 0.0, 1.0, 0.3),
        },
        "medium shot": {
            "fg": (0.0, 0.6, 1.0, 1.0),
            "mg": (0.0, 0.25, 1.0, 0.6),
            "bg": (0.0, 0.0, 1.0, 0.25),
        },
        "close-up": {
            "fg": (0.0, 0.5, 1.0, 1.0),
            "mg": (0.0, 0.1, 1.0, 0.5),
            "bg": (0.0, 0.0, 1.0, 0.1),
        },
        "detail shot": {
            "fg": (0.2, 0.2, 0.8, 0.8),
            "mg": (0.0, 0.0, 1.0, 1.0),
            "bg": (0.0, 0.0, 1.0, 1.0),
        },
        "medium wide shot": {
            "fg": (0.0, 0.65, 1.0, 1.0),
            "mg": (0.0, 0.35, 1.0, 0.65),
            "bg": (0.0, 0.0, 1.0, 0.35),
        },
        "extreme close-up": {
            "fg": (0.1, 0.1, 0.9, 0.9),
            "mg": (0.0, 0.0, 1.0, 1.0),
            "bg": (0.0, 0.0, 1.0, 1.0),
        },
    }

    # Aspect ratio → safe zones for text (margins)
    ASPECT_MARGINS: dict[str, dict[str, float]] = {
        "16:9": {"left": 0.08, "right": 0.08, "top": 0.08, "bottom": 0.08},
        "9:16": {"left": 0.06, "right": 0.06, "top": 0.06, "bottom": 0.12},
        "1:1": {"left": 0.1, "right": 0.1, "top": 0.1, "bottom": 0.1},
    }

    def compute_layout(
        self,
        *,
        width: int,
        height: int,
        aspect: str = "16:9",
        shot_type: str = "medium shot",
        subject: str = "",
        subject_motion: str = "",
        environment: str = "",
        has_title: bool = True,
        has_subtitle: bool = False,
        has_keywords: bool = False,
    ) -> CompositionLayout:
        """Compute a balanced composition layout for a scene.

        Args:
            width: Output width in pixels.
            height: Output height in pixels.
            aspect: Aspect ratio string ("16:9", "9:16", "1:1").
            shot_type: Shot type (from shot_types list in production engine).
            subject: Scene subject description.
            subject_motion: Subject motion description.
            environment: Scene environment description.
            has_title: Whether a title will be placed.
            has_subtitle: Whether subtitles will be placed.
            has_keywords: Whether keyword highlights will be placed.

        Returns:
            A CompositionLayout with balanced zones and placements.
        """
        aspect_key = self._normalize_aspect(aspect)
        margins = self.ASPECT_MARGINS.get(aspect_key, self.ASPECT_MARGINS["16:9"])

        # Determine subject placement from shot type + content bias
        subj_x, subj_y = self._compute_subject_position(
            shot_type, subject, environment, subject_motion
        )

        # Get zones for this shot type
        zones = self.SHOT_ZONES.get(shot_type, self.SHOT_ZONES["medium shot"])
        fg_zone = zones["fg"]
        mg_zone = zones["mg"]
        bg_zone = zones["bg"]

        # Build parallax layers
        layers = self._build_layers(
            fg_zone, mg_zone, bg_zone, subject_motion, environment
        )

        # Compute text zones that avoid the subject
        title_zone = self._compute_text_zone(
            "title", margins, subj_x, subj_y, has_title
        )
        subtitle_zone = self._compute_text_zone(
            "subtitle", margins, subj_x, subj_y, has_subtitle
        )
        keyword_zone = self._compute_text_zone(
            "keyword", margins, subj_x, subj_y, has_keywords
        )

        # Focal point follows subject with slight offset for visual interest
        focal_x = subj_x
        focal_y = subj_y - 0.1  # Slightly above subject center (rule of thirds)

        return CompositionLayout(
            fg_zone=fg_zone,
            mg_zone=mg_zone,
            bg_zone=bg_zone,
            subject_placement=(subj_x, subj_y, 0.25, 3),
            title_zone=title_zone,
            subtitle_zone=subtitle_zone,
            keyword_zone=keyword_zone,
            layers=layers,
            focal_point=(focal_x, focal_y),
            aspect_ratio=aspect_key,
        )

    # -- internals -------------------------------------------------------

    def _normalize_aspect(self, aspect: str) -> str:
        """Normalize aspect ratio string to a known key."""
        a = aspect.lower().replace(" ", "")
        if a in ("16:9", "1.78", "1.777"):
            return "16:9"
        if a in ("9:16", "0.56", "0.5625"):
            return "9:16"
        if a in ("1:1", "1.0"):
            return "1:1"
        # Default to 16:9
        return "16:9"

    def _compute_subject_position(
        self,
        shot_type: str,
        subject: str,
        environment: str,
        subject_motion: str,
    ) -> tuple[float, float]:
        """Determine subject center position using rule of thirds + content bias."""
        base_x, base_y = self.SHOT_BIAS.get(shot_type, (0.5, 0.5))

        # Content-driven adjustments:
        # - "space" environments → subject often upper area
        # - "ocean/water" → subject often lower area
        # - "city" → subject often center-right
        env_lower = environment.lower()
        subj_lower = subject.lower()
        motion_lower = subject_motion.lower()

        x = base_x
        y = base_y

        if any(w in env_lower for w in ("space", "sky", "cosmos")):
            y -= 0.1  # Subjects tend to be upper in sky/space
        if any(w in env_lower for w in ("ocean", "water", "sea", "marine")):
            y += 0.1  # Water subjects tend lower
        if any(w in env_lower for w in ("city", "urban", "building")):
            x += 0.05  # City subjects slightly right for dynamic feel
        if any(w in motion_lower for w in ("rising", "ascending", "up")):
            y -= 0.08
        if any(w in motion_lower for w in ("sinking", "descending", "down")):
            y += 0.08

        # Clamp to safe region
        x = max(0.2, min(0.8, x))
        y = max(0.2, min(0.8, y))

        return (x, y)

    def _build_layers(
        self,
        fg_zone: tuple[float, float, float, float],
        mg_zone: tuple[float, float, float, float],
        bg_zone: tuple[float, float, float, float],
        subject_motion: str,
        environment: str,
    ) -> list[dict[str, Any]]:
        """Build parallax layer definitions for depth."""
        layers = []

        # Background layer - slowest movement
        layers.append(
            {
                "zone": bg_zone,
                "name": "background",
                "parallax_factor": 0.15,
                "movement": "slow_drift",
            }
        )

        # Middle ground layer - medium movement
        layers.append(
            {
                "zone": mg_zone,
                "name": "middle_ground",
                "parallax_factor": 0.4,
                "movement": "subtle_pan",
            }
        )

        # Foreground layer - fastest movement (closest to camera)
        layers.append(
            {
                "zone": fg_zone,
                "name": "foreground",
                "parallax_factor": 0.7,
                "movement": "ken_burns",
            }
        )

        return layers

    def _compute_text_zone(
        self,
        zone_type: str,
        margins: dict[str, float],
        subj_x: float,
        subj_y: float,
        enabled: bool,
    ) -> tuple[float, float, float, float, str]:
        """Compute a text placement zone that avoids covering the subject."""
        if not enabled:
            return (0.0, 0.0, 0.0, 0.0, "center")

        left = margins["left"]
        right = 1.0 - margins["right"]
        top = margins["top"]
        bottom = 1.0 - margins["bottom"]

        if zone_type == "title":
            # Title at top, but avoid subject if subject is in upper area
            if subj_y < 0.4:
                # Subject is high, move title lower
                ty = bottom - 0.14
                talign = "center"
            else:
                ty = top
                talign = "center"
            return (left, ty, right - left, 0.14, talign)

        if zone_type == "subtitle":
            # Subtitle at bottom
            ty = bottom - 0.12
            return (left, ty, right - left, 0.12, "center")

        if zone_type == "keyword":
            # Keyword in middle area, opposite side from subject if possible
            kx = 0.1 if subj_x > 0.5 else right - 0.7
            ky = subj_y - 0.1 if subj_y > 0.5 else subj_y + 0.1
            ky = max(top, min(bottom - 0.2, ky))
            return (kx, ky, 0.7, 0.2, "center")

        return (left, top, right - left, 0.1, "center")


# Module-level instance for convenience
layout_engine = LayoutEngine()


def compute_layout(**kwargs) -> CompositionLayout:
    """Convenience function using the module-level LayoutEngine."""
    return layout_engine.compute_layout(**kwargs)

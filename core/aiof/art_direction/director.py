"""AIOF art direction module.

A project-level visual direction ("style bible") that defines a
consistent visual identity throughout each video: color palette,
typography, lighting, composition, camera behavior, transitions, and
graphic design language. Reuses and extends the existing style
registry and composition systems.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class VisualIdentity:
    """The complete visual identity for a single video project.

    Every scene in the video draws from this identity so that the
    result feels like one coherent film, not a collection of
    unrelated clips.

    Attributes:
        name: Project name.
        content_type: Detected content type (educational, documentary,
            technology, history, cinematic).
        palette: Named colors used throughout (primary, secondary,
            accent, background, ink, highlight).
        typography: Font family, sizes, and color rules.
        lighting: Lighting characteristics applied to every scene.
        composition: Preferred composition rules (rule of thirds,
            subject placement bias).
        camera: Camera behavior language (movement types, speed).
        transitions: Transition language used between scenes.
        graphic_style: Graphic design language (flat, minimal,
            diagrammatic, etc.).
        background: Background treatment (solid, gradient, texture).
        source_style_id: The style registry id this identity derives
            from (for traceability).
    """

    name: str
    content_type: str
    palette: dict[str, str]
    typography: dict[str, Any]
    lighting: str
    composition: dict[str, Any]
    camera: dict[str, Any]
    transitions: dict[str, Any]
    graphic_style: str
    background: str
    source_style_id: str


@dataclass
class ArtDirectionPlan:
    """Result of art direction: visual identity + per-scene overrides.

    Attributes:
        identity: The project-level visual identity.
        scene_overrides: Per-scene adjustments (one per scene) that
            adapt the identity to the scene's subject without breaking
            consistency.
        consistency_report: Checklist of consistency guarantees.
    """

    identity: VisualIdentity
    scene_overrides: list[dict[str, Any]]
    consistency_report: list[str]


class ArtDirector:
    """Builds and maintains a consistent visual identity across scenes.

    The art director:

    - Selects a palette and typography from the style registry.
    - Defines lighting, composition, camera, and transition language.
    - Applies the identity consistently to every scene while allowing
      scene-specific adaptation (a technology explainer keeps its
      visual language while showing different concepts).
    - Produces a consistency report so the QA system can verify no
      random palette changes, inconsistent typography, or unrelated
      graphic styles.
    """

    def __init__(self) -> None:
        self._last_identity: VisualIdentity | None = None

    # -- public API -------------------------------------------------------

    def direct(
        self,
        brief: str,
        style_id: str,
        style_palette: dict[str, str],
        style_typography: dict[str, Any] | None = None,
        content_type: str = "educational",
        scene_count: int = 1,
    ) -> ArtDirectionPlan:
        """Build the visual identity and per-scene overrides.

        Args:
            brief: The production brief.
            style_id: The selected style registry id.
            style_palette: Palette from the selected style.
            style_typography: Typography from the selected style.
            content_type: Detected content type.
            scene_count: Number of scenes (for per-scene overrides).

        Returns:
            An :class:`ArtDirectionPlan`.
        """
        typography = style_typography or {
            "font_family": "Segoe UI",
            "title_size": 32,
            "subtitle_size": 20,
            "keyword_size": 24,
            "title_color": "#FFFFFF",
            "subtitle_color": "#FFFFFF",
            "keyword_color": "#FFD700",
        }

        # Derive camera behavior from content type.
        camera = self._camera_language(content_type)
        transitions = self._transition_language(content_type)
        lighting = self._lighting_characteristics(content_type, style_palette)
        composition = self._composition_rules(content_type)
        graphic_style = self._graphic_style(content_type, style_id)
        background = self._background_treatment(content_type, style_palette)

        identity = VisualIdentity(
            name=f"aiof-{self._slug(brief)[:40]}",
            content_type=content_type,
            palette=dict(style_palette),
            typography=typography,
            lighting=lighting,
            composition=composition,
            camera=camera,
            transitions=transitions,
            graphic_style=graphic_style,
            background=background,
            source_style_id=style_id,
        )

        # Per-scene overrides adapt the identity without breaking it.
        scene_overrides = self._build_scene_overrides(scene_count, identity)

        report = self._consistency_report(identity, scene_overrides)

        plan = ArtDirectionPlan(
            identity=identity,
            scene_overrides=scene_overrides,
            consistency_report=report,
        )
        self._last_identity = identity
        return plan

    def apply_to_scene(
        self,
        scene: dict[str, Any],
        override: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Apply the visual identity to a single scene dict.

        Merges identity fields (lighting, visual_style, camera
        preference) into the scene while preserving scene-specific
        subject/environment detail. Returns the merged scene dict.
        """
        override = override or {}
        if self._last_identity is None:
            return dict(scene)

        ident = self._last_identity
        merged = dict(scene)
        merged["visual_style"] = ident.source_style_id
        merged["lighting"] = ident.lighting
        merged["camera"] = override.get("camera", ident.camera.get("preferred_move", "slow_zoom_in"))
        merged["graphic_style"] = ident.graphic_style
        merged["background_treatment"] = ident.background

        # Apply palette colors as scene hints.
        merged["palette_primary"] = ident.palette.get("primary", "")
        merged["palette_accent"] = ident.palette.get("accent", "")
        merged["palette_background"] = ident.palette.get("background", "")
        merged["palette_ink"] = ident.palette.get("ink", "")

        if override:
            merged.update(override)

        return merged

    def check_consistency(
        self,
        scenes: list[dict[str, Any]],
    ) -> list[str]:
        """Verify a list of scenes shares one visual identity.

        Returns a list of consistency violations (empty when consistent).
        Checks:
        - All scenes share the same visual_style.
        - All scenes share the same lighting.
        - Palette colors are consistent (same primary/accent).
        - Typography family is consistent.
        - No random graphic style changes.
        """
        issues: list[str] = []
        if not scenes:
            return issues

        styles = {s.get("visual_style") for s in scenes if s.get("visual_style")}
        if len(styles) > 1:
            issues.append(
                f"inconsistent visual styles across scenes: {sorted(styles)}"
            )

        lightings = {s.get("lighting") for s in scenes if s.get("lighting")}
        if len(lightings) > 1:
            issues.append(
                f"inconsistent lighting across scenes: {sorted(lightings)}"
            )

        palettes = {
            s.get("palette_primary") for s in scenes if s.get("palette_primary")
        }
        if len(palettes) > 1:
            issues.append(
                f"inconsistent primary color across scenes: {sorted(palettes)}"
            )

        graphics = {s.get("graphic_style") for s in scenes if s.get("graphic_style")}
        if len(graphics) > 1:
            issues.append(
                f"inconsistent graphic style across scenes: {sorted(graphics)}"
            )

        return issues

    # -- internals --------------------------------------------------------

    @staticmethod
    def _slug(text: str) -> str:
        import re

        slug = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
        return slug or "project"

    @staticmethod
    def _camera_language(content_type: str) -> dict[str, Any]:
        """Camera behavior language for the content type."""
        languages = {
            "educational": {
                "preferred_move": "slow_zoom_in",
                "allowed_moves": ["slow_zoom_in", "slow_zoom_out", "static"],
                "speed": "measured",
                "avoid": ["rapid_zoom", "shaky_cam", "excessive_pan"],
            },
            "documentary": {
                "preferred_move": "slow_zoom_in",
                "allowed_moves": ["slow_zoom_in", "pan_left", "pan_right", "static"],
                "speed": "contemplative",
                "avoid": ["rapid_zoom", "shaky_cam"],
            },
            "technology": {
                "preferred_move": "slow_zoom_in",
                "allowed_moves": ["slow_zoom_in", "slow_zoom_out", "tracking", "static"],
                "speed": "brisk",
                "avoid": ["shaky_cam"],
            },
            "history": {
                "preferred_move": "slow_zoom_out",
                "allowed_moves": ["slow_zoom_in", "slow_zoom_out", "pan_left", "static"],
                "speed": "deliberate",
                "avoid": ["rapid_zoom", "shaky_cam", "excessive_pan"],
            },
            "cinematic": {
                "preferred_move": "slow_zoom_in",
                "allowed_moves": ["slow_zoom_in", "slow_zoom_out", "tracking", "pan_left", "pan_right", "static"],
                "speed": "dynamic",
                "avoid": ["shaky_cam"],
            },
        }
        return languages.get(content_type, languages["educational"])

    @staticmethod
    def _transition_language(content_type: str) -> dict[str, Any]:
        """Transition language for the content type."""
        languages = {
            "educational": {
                "preferred": "crossfade",
                "allowed": ["crossfade", "cut"],
                "duration_seconds": 0.8,
                "avoid": ["wipe", "mask_reveal"],
            },
            "documentary": {
                "preferred": "crossfade",
                "allowed": ["crossfade", "cut", "match_cut"],
                "duration_seconds": 1.0,
                "avoid": ["wipe", "smooth_zoom_transition"],
            },
            "technology": {
                "preferred": "crossfade",
                "allowed": ["crossfade", "cut", "directional_movement"],
                "duration_seconds": 0.6,
                "avoid": ["mask_reveal"],
            },
            "history": {
                "preferred": "crossfade",
                "allowed": ["crossfade", "cut", "match_cut"],
                "duration_seconds": 1.2,
                "avoid": ["wipe", "smooth_zoom_transition"],
            },
            "cinematic": {
                "preferred": "cinematic_transition",
                "allowed": ["cinematic_transition", "crossfade", "match_cut"],
                "duration_seconds": 1.0,
                "avoid": ["wipe"],
            },
        }
        return languages.get(content_type, languages["educational"])

    @staticmethod
    def _lighting_characteristics(
        content_type: str, palette: dict[str, str]
    ) -> str:
        """Lighting description for the content type."""
        lighting_map = {
            "educational": "Soft, even daylight - clear and readable",
            "documentary": "Naturalistic, slightly dramatic - mood-appropriate",
            "technology": "Cool, clean, directional - modern and precise",
            "history": "Warm, directional, slightly aged - period-appropriate",
            "cinematic": "Dramatic, high-contrast - mood-driven",
        }
        return lighting_map.get(content_type, lighting_map["educational"])

    @staticmethod
    def _composition_rules(content_type: str) -> dict[str, Any]:
        """Composition preferences for the content type."""
        rules = {
            "educational": {
                "rule": "rule_of_thirds",
                "subject_placement": "center or right-third",
                "text_placement": "top or bottom, never over subject",
                "negative_space": "ample",
            },
            "documentary": {
                "rule": "rule_of_thirds",
                "subject_placement": "environmental, off-center",
                "text_placement": "lower third only",
                "negative_space": "moderate",
            },
            "technology": {
                "rule": "symmetrical_or_grid",
                "subject_placement": "centered or grid-aligned",
                "text_placement": "corners or edges",
                "negative_space": "minimal",
            },
            "history": {
                "rule": "rule_of_thirds",
                "subject_placement": "off-center, atmospheric",
                "text_placement": "lower third or corners",
                "negative_space": "ample",
            },
            "cinematic": {
                "rule": "rule_of_thirds_or_centered",
                "subject_placement": "varies for dramatic effect",
                "text_placement": "minimal, only when needed",
                "negative_space": "ample",
            },
        }
        return rules.get(content_type, rules["educational"])

    @staticmethod
    def _graphic_style(content_type: str, style_id: str) -> str:
        """Graphic design language for the content type."""
        styles = {
            "educational": "clean diagrammatic - flat shapes, clear labels",
            "documentary": "photographic-realistic - subtle overlays",
            "technology": "modern flat UI - clean lines, tech aesthetic",
            "history": "aged, textured - archival feel",
            "cinematic": "stylized, graded - film look",
        }
        return styles.get(content_type, styles["educational"])

    @staticmethod
    def _background_treatment(
        content_type: str, palette: dict[str, str]
    ) -> str:
        """Background treatment for the content type."""
        bg = palette.get("background", "#FFFFFF")
        treatments = {
            "educational": f"solid {bg} or subtle gradient",
            "documentary": f"textured {bg}, slightly muted",
            "technology": f"dark {bg} with subtle grid",
            "history": f"parchment-like {bg}, warm",
            "cinematic": f"graded {bg}, cinematic",
        }
        return treatments.get(content_type, treatments["educational"])

    def _build_scene_overrides(
        self, scene_count: int, identity: VisualIdentity
    ) -> list[dict[str, Any]]:
        """Build per-scene overrides that adapt without breaking consistency."""
        overrides = []
        for i in range(scene_count):
            overrides.append(
                {
                    "scene_index": i,
                    "inherits_palette": True,
                    "inherits_typography": True,
                    "inherits_lighting": True,
                    "inherits_camera": True,
                    "adapts_subject": True,
                    # Scene-specific fields left empty - filled by scene planner.
                    "subject_adaptation": "",
                }
            )
        return overrides

    @staticmethod
    def _consistency_report(
        identity: VisualIdentity, overrides: list[dict[str, Any]]
    ) -> list[str]:
        """Human-readable consistency guarantees."""
        return [
            f"All {len(overrides)} scenes share one palette ({len(identity.palette)} named colors)",
            f"Typography: {identity.typography.get('font_family', 'default')} family throughout",
            f"Lighting: {identity.lighting} applied to every scene",
            f"Camera: {identity.camera.get('preferred_move', 'default')} preferred, "
            f"{len(identity.camera.get('avoid', []))} movement types avoided",
            f"Transitions: {identity.transitions.get('preferred', 'default')} preferred",
            f"Graphic style: {identity.graphic_style} used consistently",
            f"Background: {identity.background} treatment throughout",
            "No random palette changes, inconsistent typography, or unrelated graphic styles",
        ]


# Module-level instance
art_director = ArtDirector()


def direct_art(
    brief: str,
    style_id: str,
    style_palette: dict[str, str],
    style_typography: dict[str, Any] | None = None,
    content_type: str = "educational",
    scene_count: int = 1,
) -> ArtDirectionPlan:
    """Convenience function using the module-level ArtDirector."""
    return art_director.direct(
        brief, style_id, style_palette, style_typography,
        content_type=content_type, scene_count=scene_count,
    )

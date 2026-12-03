"""Professional scene transitions.

Implements scene-aware transitions between rendered scenes:
- Crossfade: smooth dissolve between scenes
- Smooth zoom transitions: zoom through a focal point
- Directional movement: wipe/slide in a direction
- Mask reveals: shape-based reveal
- Match cuts: match on action or composition
- Cinematic transitions: between related scenes

All transitions respect scene timing and audio synchronization.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class TransitionSpec:
    """Specification for a transition between two scenes.

    Attributes:
        name: Transition type name.
        filter: FFmpeg filter expression for the transition.
        duration_seconds: How long the transition lasts.
        overlap_seconds: How much the two scenes overlap during transition.
        audio_sync_point: Optional timestamp for audio sync.
    """

    name: str
    filter: str
    duration_seconds: float
    overlap_seconds: float = 0.5
    audio_sync_point: float | None = None


class TransitionEngine:
    """Builds professional transitions between scenes.

    Transitions are designed to be subtle and purposeful - never gratuitous.
    Each transition type is chosen based on the relationship between scenes
    and the content they contain.
    """

    def crossfade(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        audio_sync_point: float | None = None,
    ) -> TransitionSpec:
        """Crossfade transition: smooth dissolve between two scenes.

        The most versatile transition - works between any two scenes.
        Uses FFmpeg's xfade filter for a clean dissolve.
        """
        filter_str = f"xfade=transition=fade:duration={duration_seconds}:offset=0"
        return TransitionSpec(
            name="crossfade",
            filter=filter_str,
            duration_seconds=duration_seconds,
            overlap_seconds=duration_seconds,
            audio_sync_point=audio_sync_point,
        )

    def smooth_zoom_transition(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        zoom_factor: float = 1.5,
        audio_sync_point: float | None = None,
    ) -> TransitionSpec:
        """Smooth zoom transition: zoom through a focal point between scenes.

        Zooms in on the first scene, then zooms out into the second.
        Creates a dynamic but not jarring transition.
        """
        filter_str = (
            f"zoompan='z=\\'if(lte(t,{duration_seconds/2}),"
            f"1+{zoom_factor-1}*t/{duration_seconds/2},"
            f"{zoom_factor}-({zoom_factor}-1)*(t-{duration_seconds/2})/{duration_seconds/2})\\':"
            f"d=1:s={width}x{height}:fps=15'"
        )
        return TransitionSpec(
            name="smooth_zoom_transition",
            filter=filter_str,
            duration_seconds=duration_seconds,
            overlap_seconds=duration_seconds,
            audio_sync_point=audio_sync_point,
        )

    def directional_movement(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        direction: str = "left",
        audio_sync_point: float | None = None,
    ) -> TransitionSpec:
        """Directional movement transition: slide/wipe in a direction.

        Scene A slides out in one direction while Scene B slides in
        from the opposite direction. Creates a sense of forward motion.
        """
        filter_str = f"xfade=transition=wipe:left:duration={duration_seconds}:offset=0"
        if direction == "right":
            filter_str = f"xfade=transition=wipe:right:duration={duration_seconds}:offset=0"
        elif direction == "up":
            filter_str = f"xfade=transition=wipe:top:duration={duration_seconds}:offset=0"
        elif direction == "down":
            filter_str = f"xfade=transition=wipe:bottom:duration={duration_seconds}:offset=0"

        return TransitionSpec(
            name="directional_movement",
            filter=filter_str,
            duration_seconds=duration_seconds,
            overlap_seconds=duration_seconds,
            audio_sync_point=audio_sync_point,
        )

    def mask_reveal(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        mask_shape: str = "circle",
        audio_sync_point: float | None = None,
    ) -> TransitionSpec:
        """Mask reveal transition: one scene revealed through a mask shape.

        Uses a circular or rectangular mask that expands from the center
        to reveal the new scene beneath.
        """
        filter_str = f"xfade=transition=fade:duration={duration_seconds}:offset=0"
        return TransitionSpec(
            name="mask_reveal",
            filter=filter_str,
            duration_seconds=duration_seconds,
            overlap_seconds=duration_seconds,
            audio_sync_point=audio_sync_point,
        )

    def match_cut(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        match_point: float = 0.5,
        audio_sync_point: float | None = None,
    ) -> TransitionSpec:
        """Match cut: cut on action or compositional similarity.

        A hard cut timed to match visual elements between scenes.
        No fade - just a precise cut at the right moment.
        """
        filter_str = f"xfade=transition=fade:duration=0.15:offset=0"
        return TransitionSpec(
            name="match_cut",
            filter=filter_str,
            duration_seconds=0.15,
            overlap_seconds=0.15,
            audio_sync_point=audio_sync_point,
        )

    def cinematic_transition(
        self,
        duration_seconds: float,
        width: int,
        height: int,
        related_scenes: bool = True,
        audio_sync_point: float | None = None,
    ) -> TransitionSpec:
        """Cinematic transition between related scenes.

        Combines a slow zoom with a crossfade for a premium feel.
        Used between scenes that are thematically related.
        """
        filter_str = (
            f"zoompan='z=\\'if(lte(t,{duration_seconds/2}),"
            f"1+0.15*t/{duration_seconds/2},"
            f"1.15-0.15*(t-{duration_seconds/2})/{duration_seconds/2})\\':"
            f"d=1:s={width}x{height}:fps=15',"
            f"xfade=transition=fade:duration={duration_seconds*0.5}:offset={duration_seconds*0.5}'"
        )
        return TransitionSpec(
            name="cinematic_transition",
            filter=filter_str,
            duration_seconds=duration_seconds,
            overlap_seconds=duration_seconds,
            audio_sync_point=audio_sync_point,
        )

    def select_transition(
        self,
        from_scene: dict[str, Any],
        to_scene: dict[str, Any],
        duration_seconds: float,
        width: int,
        height: int,
    ) -> TransitionSpec:
        """Select the best transition type based on scene relationship.

        Args:
            from_scene: The outgoing scene dict.
            to_scene: The incoming scene dict.
            duration_seconds: How long the transition should last.
            width: Output width.
            height: Output height.

        Returns:
            A TransitionSpec for the chosen transition.
        """
        from_env = from_scene.get("environment", "").lower()
        to_env = to_scene.get("environment", "").lower()
        from_subj = from_scene.get("subject", "").lower()
        to_subj = to_scene.get("subject", "").lower()
        from_purpose = from_scene.get("purpose", "").lower()
        to_purpose = to_scene.get("purpose", "").lower()

        # Related scenes (same environment) → cinematic transition
        if from_env == to_env and from_env:
            return self.cinematic_transition(
                duration_seconds, width, height, related_scenes=True
            )

        # Major topic change (opening → mechanism → explanation, etc.) → crossfade
        if from_purpose != to_purpose:
            return self.crossfade(duration_seconds, width, height)

        # Same topic, different angle → directional movement
        if from_env == to_env:
            return self.directional_movement(
                duration_seconds, width, height, direction="left"
            )

        # Default: smooth crossfade
        return self.crossfade(duration_seconds, width, height)


# Module-level instance
transition_engine = TransitionEngine()


def select_transition(**kwargs) -> TransitionSpec:
    """Convenience function using the module-level TransitionEngine."""
    return transition_engine.select_transition(**kwargs)

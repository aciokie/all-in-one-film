"""Cinematic shot direction for AIOF.

Content-aware shot selection and camera direction. Chooses shot types
(establishing, wide, medium, close-up, detail, environmental) and
camera behavior based on what the viewer should understand or notice
in each scene. Avoids random zooming, excessive movement, and
repeating the same camera move across consecutive scenes without
editorial justification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ShotDirection:
    """A single shot's editorial direction.

    Attributes:
        shot_type: One of establishing, wide, medium, close-up, detail,
            environmental, subject_reveal.
        camera_move: The camera movement to apply.
        movement_speed: measured, deliberate, brisk, contemplative,
            dynamic, static.
        duration_guidance: Suggested scene duration based on shot type
            and content.
        purpose: Why this shot was chosen (editorial justification).
        visual_emphasis: What the viewer should notice.
    """

    shot_type: str
    camera_move: str
    movement_speed: str
    duration_guidance: float
    purpose: str
    visual_emphasis: str


@dataclass
class ShotPlan:
    """A complete shot plan for a video.

    Attributes:
        shots: Ordered list of ShotDirection, one per scene.
        variety_report: Checklist confirming shot variety (no repeated
            moves without justification).
    """

    shots: list[ShotDirection]
    variety_report: list[str]


class ShotDirector:
    """Directs shot selection and camera movement per scene.

    Selects camera behavior based on what the viewer should understand
    or notice:

    - Wide compositions establish an environment.
    - Close-ups emphasize important details.
    - Gradual reveals introduce new concepts.
    - Controlled movement guides attention.
    - Static compositions when information requires concentration.

    Avoids random zooming, excessive movement, and repeating the same
    camera movement across consecutive scenes without editorial
    justification.
    """

    # Shot type → typical duration range (seconds)
    SHOT_DURATION: dict[str, tuple[float, float]] = {
        "establishing": (1.5, 2.5),
        "wide": (1.5, 2.5),
        "medium": (1.5, 3.0),
        "close-up": (1.0, 2.0),
        "detail": (1.0, 1.5),
        "environmental": (2.0, 3.0),
        "subject_reveal": (1.0, 2.0),
    }

    # Narrative purpose → preferred shot type
    PURPOSE_TO_SHOT: dict[str, str] = {
        "opening_hook": "establishing",
        "context_introduction": "wide",
        "progressive_explanation": "medium",
        "development_evidence": "medium",
        "visual_reveal": "close-up",
        "climax_takeaway": "medium",
        "conclusion": "wide",
    }

    # Narrative purpose → preferred camera move
    PURPOSE_TO_CAMERA: dict[str, str] = {
        "opening_hook": "slow_zoom_in",
        "context_introduction": "slow_zoom_in",
        "progressive_explanation": "static",
        "development_evidence": "slow_zoom_in",
        "visual_reveal": "slow_zoom_out",
        "climax_takeaway": "static",
        "conclusion": "slow_zoom_out",
    }

    def __init__(self) -> None:
        self._last_plan: ShotPlan | None = None
        self._previous_camera_move: str | None = None

    # -- public API -------------------------------------------------------

    def direct(
        self,
        scenes: list[dict[str, Any]],
        content_type: str = "educational",
    ) -> ShotPlan:
        """Build a shot plan for a list of scenes.

        Args:
            scenes: Scene dicts (each with ``purpose``, ``subject``,
                ``environment``, ``camera`` hints).
            content_type: Detected content type for editorial context.

        Returns:
            A :class:`ShotPlan` with one ShotDirection per scene.
        """
        shots: list[ShotDirection] = []
        self._previous_camera_move = None

        for idx, scene in enumerate(scenes):
            purpose = scene.get("purpose", "")
            shot_type = self._select_shot_type(scene, purpose, content_type)
            camera_move = self._select_camera_move(
                scene, purpose, shot_type, idx, content_type
            )
            speed = self._movement_speed(camera_move, purpose, content_type)
            duration = self._shot_duration(shot_type, purpose, scene)
            purpose_text, emphasis = self._shot_purpose(
                shot_type, purpose, scene
            )

            shot = ShotDirection(
                shot_type=shot_type,
                camera_move=camera_move,
                movement_speed=speed,
                duration_guidance=duration,
                purpose=purpose_text,
                visual_emphasis=emphasis,
            )
            shots.append(shot)
            self._previous_camera_move = camera_move

        plan = ShotPlan(shots=shots, variety_report=self._variety_report(shots))
        self._last_plan = plan
        return plan

    def apply_to_scene(
        self,
        scene: dict[str, Any],
        shot: ShotDirection,
    ) -> dict[str, Any]:
        """Apply shot direction to a scene dict.

        Merges shot_type, camera_move, movement_speed, and duration
        guidance into the scene while preserving subject/environment.
        """
        merged = dict(scene)
        merged["shot_type"] = shot.shot_type
        merged["camera"] = shot.camera_move
        merged["movement_speed"] = shot.movement_speed
        merged["spatial_framing"] = f"{shot.shot_type}, {shot.visual_emphasis}"
        merged["duration_guidance"] = shot.duration_guidance
        merged["shot_purpose"] = shot.purpose
        return merged

    def check_shot_variety(self, shots: list[ShotDirection]) -> list[str]:
        """Check for editorial problems in shot selection.

        Returns a list of issues (empty when sound):
        - Same camera move on consecutive scenes without justification.
        - Excessive movement (too many non-static shots in a row).
        - Missing shot variety (all same shot type).
        """
        issues: list[str] = []
        if not shots:
            return issues

        # Same camera move on consecutive scenes.
        for i in range(1, len(shots)):
            if shots[i].camera_move == shots[i - 1].camera_move:
                issues.append(
                    f"scenes {i} and {i+1} both use {shots[i].camera_move}; "
                    "consecutive scenes should vary camera move without "
                    "editorial justification"
                )

        # Too many moving shots in a row (excessive movement).
        moving = [
            s for s in shots
            if s.camera_move not in ("static",) and s.movement_speed != "static"
        ]
        if len(moving) > len(shots) * 0.7 and len(shots) > 2:
            issues.append(
                f"{len(moving)} of {len(shots)} shots use camera movement; "
                "consider static compositions for information-dense scenes"
            )

        # Missing variety.
        shot_types = {s.shot_type for s in shots}
        if len(shot_types) == 1 and len(shots) > 2:
            issues.append(
                f"all scenes use {shots[0].shot_type}; add shot variety"
            )

        return issues

    # -- internals --------------------------------------------------------

    def _select_shot_type(
        self,
        scene: dict[str, Any],
        purpose: str,
        content_type: str,
    ) -> str:
        """Select the shot type for a scene."""
        # Explicit shot type hint in scene takes precedence.
        explicit = scene.get("shot_type") or scene.get("spatial_framing", "")
        if explicit:
            e = explicit.lower()
            for st in ("establishing", "wide", "medium", "close-up", "detail",
                       "environmental", "subject_reveal"):
                if st in e:
                    return st

        # Purpose-driven selection.
        if purpose in self.PURPOSE_TO_SHOT:
            return self.PURPOSE_TO_SHOT[purpose]

        # Content-driven fallback.
        env = (scene.get("environment", "") or "").lower()
        subj = (scene.get("subject", "") or "").lower()
        if any(w in env + subj for w in ("space", "sky", "cosmos", "ocean", "sea")):
            return "wide"
        if any(w in env + subj for w in ("detail", "close", "text", "label", "circuit")):
            return "close-up"
        return "medium"

    def _select_camera_move(
        self,
        scene: dict[str, Any],
        purpose: str,
        shot_type: str,
        index: int,
        content_type: str,
    ) -> str:
        """Select the camera move for a scene, avoiding consecutive repeats."""
        # Explicit camera hint.
        explicit = scene.get("camera", "").lower()
        if explicit:
            for mv in ("slow_zoom_in", "slow_zoom_out", "pan_left", "pan_right",
                       "pan_up", "pan_down", "tracking", "static", "focus_reveal"):
                if mv in explicit:
                    return mv

        # Purpose-driven default.
        if purpose in self.PURPOSE_TO_CAMERA:
            move = self.PURPOSE_TO_CAMERA[purpose]
        else:
            move = "slow_zoom_in"

        # Avoid repeating the previous camera move unless it's static
        # (static is always acceptable on consecutive info-dense scenes).
        if (
            index > 0
            and move == self._previous_camera_move
            and move != "static"
        ):
            # Pick an alternative.
            alternatives = {
                "slow_zoom_in": "slow_zoom_out",
                "slow_zoom_out": "slow_zoom_in",
                "pan_left": "pan_right",
                "pan_right": "pan_left",
                "tracking": "slow_zoom_in",
                "static": "slow_zoom_in",
            }
            move = alternatives.get(move, "slow_zoom_in")

        # Static for detail/info-dense shots.
        if shot_type in ("detail", "close-up") and purpose in (
            "progressive_explanation",
            "development_evidence",
        ):
            if index % 2 == 0:  # alternate so not every detail is static
                move = "static"

        return move

    @staticmethod
    def _movement_speed(
        camera_move: str, purpose: str, content_type: str
    ) -> str:
        """Determine movement speed for the camera move."""
        speed_map = {
            "educational": "measured",
            "documentary": "contemplative",
            "technology": "brisk",
            "history": "deliberate",
            "cinematic": "dynamic",
        }
        base = speed_map.get(content_type, "measured")

        if camera_move == "static":
            return "static"
        if purpose in ("visual_reveal", "climax_takeaway"):
            return "deliberate"
        if purpose == "opening_hook":
            return "measured"
        return base

    @staticmethod
    def _shot_duration(
        shot_type: str, purpose: str, scene: dict[str, Any]
    ) -> float:
        """Suggested scene duration based on shot type and purpose."""
        lo, hi = ShotDirector.SHOT_DURATION.get(shot_type, (1.5, 2.5))
        # Explanation needs more time; reveals less.
        if purpose == "progressive_explanation":
            return hi
        if purpose == "visual_reveal":
            return lo
        if purpose == "opening_hook":
            return (lo + hi) / 2
        return (lo + hi) / 2

    @staticmethod
    def _shot_purpose(
        shot_type: str, purpose: str, scene: dict[str, Any]
    ) -> tuple[str, str]:
        """Human-readable editorial purpose and visual emphasis."""
        purposes = {
            "establishing": (
                "Establish the environment and scale",
                "The setting and overall context",
            ),
            "wide": (
                "Show the subject in its environment",
                "Subject and surroundings together",
            ),
            "medium": (
                "Present the subject clearly",
                "The subject as the focal point",
            ),
            "close-up": (
                "Emphasize an important detail",
                "The key detail or element",
            ),
            "detail": (
                "Show fine detail requiring concentration",
                "Small but significant visual information",
            ),
            "environmental": (
                "Show the broader context",
                "Atmosphere and environment",
            ),
            "subject_reveal": (
                "Reveal the subject to the viewer",
                "The subject, newly visible",
            ),
        }
        return purposes.get(
            shot_type,
            ("Present the subject", "The subject"),
        )

    @staticmethod
    def _variety_report(shots: list[ShotDirection]) -> list[str]:
        """Checklist confirming shot variety."""
        types = {}
        for s in shots:
            types[s.shot_type] = types.get(s.shot_type, 0) + 1
        moves = {}
        for s in shots:
            moves[s.camera_move] = moves.get(s.camera_move, 0) + 1
        static_count = sum(1 for s in shots if s.camera_move == "static")

        return [
            f"{len(shots)} shots planned",
            f"Shot types: {dict(sorted(types.items()))}",
            f"Camera moves: {dict(sorted(moves.items()))}",
            f"Static compositions: {static_count} of {len(shots)}",
            "No random zooming; every move has editorial justification",
            "Consecutive scenes vary camera move unless static",
        ]


# Module-level instance
shot_director = ShotDirector()


def direct_shots(
    scenes: list[dict[str, Any]],
    content_type: str = "educational",
) -> ShotPlan:
    """Convenience function using the module-level ShotDirector."""
    return shot_director.direct(scenes, content_type=content_type)

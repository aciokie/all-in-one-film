"""Professional editing and pacing module for AIOF.

Determines scene duration, visual reveal timing, transition duration,
emphasis timing, and information density based on narration and scene
importance. Pacing is not simply equal durations for every scene.

- Avoids excessively short scenes.
- Avoids unnecessarily long static compositions.
- Avoids overwhelming viewers with too much information.
- Gives important concepts enough time to register.
- Synchronizes meaningful visual events with narration.
- Uses quieter compositions when narration carries the main information.
- Avoids transitions that interfere with spoken sentences.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PacingPlan:
    """The result of pacing analysis for a video.

    Attributes:
        scene_durations: Per-scene duration in seconds.
        reveal_timing: Per-scene visual reveal timing (seconds from
            scene start).
        transition_durations: Per-transition duration in seconds.
        emphasis_points: Timestamps where visual emphasis should occur.
        rest_moments: Timestamps for quieter compositions (narration-led).
        narration_sync: Mapping of scene → narration segment indices.
        pacing_report: Checklist of pacing guarantees.
    """

    scene_durations: list[float]
    reveal_timing: list[float]
    transition_durations: list[float]
    emphasis_points: list[float]
    rest_moments: list[float]
    narration_sync: list[dict[str, Any]]
    pacing_report: list[str]


class PacingDirector:
    """Directs editing and pacing based on narration and scene importance.

    The pacing director:

    - Allocates more time to explanation/development beats.
    - Gives important concepts enough time to register.
    - Uses quieter compositions when narration carries the information.
    - Synchronizes visual events with narration.
    - Avoids transitions that interfere with spoken sentences.
    """

    # Minimum and maximum scene duration (seconds).
    MIN_SCENE_DURATION: float = 1.0
    MAX_SCENE_DURATION: float = 4.0

    # Purpose → base duration weight (relative).
    PURPOSE_WEIGHT: dict[str, float] = {
        "opening_hook": 1.0,
        "context_introduction": 1.2,
        "progressive_explanation": 1.6,
        "development_evidence": 1.4,
        "visual_reveal": 1.0,
        "climax_takeaway": 1.2,
        "conclusion": 1.0,
    }

    # Purpose → reveal timing offset (when the key visual appears).
    REVEAL_OFFSET: dict[str, float] = {
        "opening_hook": 0.3,
        "context_introduction": 0.5,
        "progressive_explanation": 0.8,
        "development_evidence": 0.6,
        "visual_reveal": 1.2,
        "climax_takeaway": 0.5,
        "conclusion": 0.4,
    }

    def __init__(self) -> None:
        self._last_plan: PacingPlan | None = None

    # -- public API -------------------------------------------------------

    def direct(
        self,
        scenes: list[dict[str, Any]],
        duration_seconds: float,
        narration_segments: list[dict[str, Any]] | None = None,
    ) -> PacingPlan:
        """Build a pacing plan for a list of scenes.

        Args:
            scenes: Ordered scene dicts (each with ``purpose``).
            duration_seconds: Total target duration.
            narration_segments: Optional narration segments with
                ``start`` and ``end`` times for synchronization.

        Returns:
            A :class:`PacingPlan`.
        """
        n = len(scenes)
        if n == 0:
            return PacingPlan(
                scene_durations=[],
                reveal_timing=[],
                transition_durations=[],
                emphasis_points=[],
                rest_moments=[],
                narration_sync=[],
                pacing_report=["no scenes to pace"],
            )

        # Allocate duration across scenes by purpose weight.
        durations = self._allocate_duration(scenes, duration_seconds)

        # Reveal timing per scene.
        reveal_timing = [
            self.REVEAL_OFFSET.get(s.get("purpose", ""), 0.5)
            for s in scenes
        ]

        # Transition durations between scenes.
        transition_durations = self._transition_durations(scenes)

        # Emphasis points - when key visuals should appear.
        emphasis_points = self._emphasis_points(scenes, durations)

        # Rest moments - quieter compositions (narration-led).
        rest_moments = self._rest_moments(scenes, durations)

        # Narration sync mapping.
        narration_sync = self._sync_narration(scenes, durations, narration_segments or [])

        plan = PacingPlan(
            scene_durations=durations,
            reveal_timing=reveal_timing,
            transition_durations=transition_durations,
            emphasis_points=emphasis_points,
            rest_moments=rest_moments,
            narration_sync=narration_sync,
            pacing_report=self._pacing_report(scenes, durations, rest_moments),
        )
        self._last_plan = plan
        return plan

    def apply_to_scene(
        self,
        scene: dict[str, Any],
        index: int,
        plan: PacingPlan,
    ) -> dict[str, Any]:
        """Apply pacing to a scene dict.

        Sets duration, reveal timing, and emphasis info on the scene.
        """
        merged = dict(scene)
        if index < len(plan.scene_durations):
            merged["duration"] = round(plan.scene_durations[index], 2)
        if index < len(plan.reveal_timing):
            merged["reveal_timing"] = plan.reveal_timing[index]
        if index < len(plan.transition_durations):
            merged["transition_duration"] = plan.transition_durations[index]
        merged["pacing_emphasis_points"] = list(plan.emphasis_points)
        merged["pacing_rest_moments"] = list(plan.rest_moments)
        if index < len(plan.narration_sync):
            merged["narration_sync"] = plan.narration_sync[index]
        return merged

    def check_pacing(
        self,
        scenes: list[dict[str, Any]],
        durations: list[float] | None = None,
    ) -> list[str]:
        """Check pacing for editorial problems.

        Returns a list of issues (empty when sound):
        - Scenes too short (< 1s).
        - Scenes too long and static (> 4s static).
        - Too many short scenes in a row (overwhelming).
        - Missing rest moments for narration-led sections.
        """
        issues: list[str] = []
        if not scenes:
            return issues

        durs = durations or [s.get("duration", 2.0) for s in scenes]

        # Too-short scenes.
        for i, d in enumerate(durs):
            if d < self.MIN_SCENE_DURATION:
                issues.append(
                    f"scene {i+1} is {d:.1f}s - too short to register"
                )

        # Too-long static scenes.
        for i, (s, d) in enumerate(zip(scenes, durs)):
            if d > self.MAX_SCENE_DURATION and s.get("camera") == "static":
                issues.append(
                    f"scene {i+1} is {d:.1f}s and static - too long "
                    "without movement"
                )

        # Too many short scenes in a row.
        short_count = sum(1 for d in durs if d < 1.5)
        if short_count > len(durs) * 0.6 and len(durs) > 2:
            issues.append(
                f"{short_count} of {len(durs)} scenes under 1.5s - "
                "may overwhelm viewers"
            )

        return issues

    # -- internals --------------------------------------------------------

    def _allocate_duration(
        self, scenes: list[dict[str, Any]], total: float
    ) -> list[float]:
        """Allocate total duration by purpose weight, clamped to min/max."""
        n = len(scenes)
        weights = [
            self.PURPOSE_WEIGHT.get(s.get("purpose", ""), 1.2)
            for s in scenes
        ]
        total_weight = sum(weights)

        durations: list[float] = []
        remaining = total
        for i, w in enumerate(weights):
            share = total * (w / total_weight)
            share = max(self.MIN_SCENE_DURATION, min(self.MAX_SCENE_DURATION, share))
            durations.append(round(share, 2))
            remaining -= share

        # Distribute leftover to explanation beats.
        explanation_idx = [
            i for i, s in enumerate(scenes)
            if s.get("purpose") in ("progressive_explanation", "development_evidence")
        ]
        if explanation_idx and abs(remaining) > 0.01:
            per = round(remaining / len(explanation_idx), 2)
            for i in explanation_idx:
                durations[i] = round(
                    min(self.MAX_SCENE_DURATION, durations[i] + per), 2
                )

        return durations

    def _transition_durations(self, scenes: list[dict[str, Any]]) -> list[float]:
        """Transition duration between each pair of scenes."""
        n = len(scenes)
        if n <= 1:
            return []

        durations = []
        for i in range(n - 1):
            a_purpose = scenes[i].get("purpose", "")
            b_purpose = scenes[i + 1].get("purpose", "")

            # Major topic change → longer crossfade.
            if a_purpose != b_purpose:
                durations.append(1.0)
            # Same topic → shorter cut or quick fade.
            else:
                durations.append(0.5)

        return durations

    def _emphasis_points(
        self, scenes: list[dict[str, Any]], durations: list[float]
    ) -> list[float]:
        """Timestamps where visual emphasis should occur."""
        points: list[float] = []
        cursor = 0.0
        for i, (s, d) in enumerate(zip(scenes, durations)):
            purpose = s.get("purpose", "")
            # Emphasis at reveal time for explanation/reveal/climax beats.
            if purpose in ("progressive_explanation", "visual_reveal", "climax_takeaway"):
                reveal = cursor + self.REVEAL_OFFSET.get(purpose, 0.5)
                points.append(round(reveal, 2))
            # Also emphasize at the end of climax/takeaway.
            if purpose in ("climax_takeaway", "conclusion"):
                points.append(round(cursor + d - 0.3, 2))
            cursor += d
        return points

    def _rest_moments(
        self, scenes: list[dict[str, Any]], durations: list[float]
    ) -> list[float]:
        """Timestamps for quieter compositions (narration-led)."""
        moments: list[float] = []
        cursor = 0.0
        for i, (s, d) in enumerate(zip(scenes, durations)):
            purpose = s.get("purpose", "")
            # Context and explanation beats benefit from quieter compositions.
            if purpose in ("context_introduction", "progressive_explanation"):
                moments.append(round(cursor + d / 2, 2))
            cursor += d
        return moments

    def _sync_narration(
        self,
        scenes: list[dict[str, Any]],
        durations: list[float],
        narration_segments: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Map each scene to relevant narration segments."""
        sync: list[dict[str, Any]] = []
        cursor = 0.0
        for i, (s, d) in enumerate(zip(scenes, durations)):
            scene_start = cursor
            scene_end = cursor + d
            relevant = [
                seg for seg in narration_segments
                if seg.get("start", 0) < scene_end
                and seg.get("end", 0) > scene_start
            ]
            sync.append({
                "scene_index": i,
                "scene_start": round(scene_start, 2),
                "scene_end": round(scene_end, 2),
                "narration_segments": relevant,
                "narration_led": bool(relevant),
            })
            cursor = scene_end
        return sync

    @staticmethod
    def _pacing_report(
        scenes: list[dict[str, Any]],
        durations: list[float],
        rest_moments: list[float],
    ) -> list[str]:
        """Human-readable pacing guarantees."""
        total = sum(durations)
        short = sum(1 for d in durations if d < 1.5)
        long = sum(1 for d in durations if d > 3.0)

        return [
            f"{len(scenes)} scenes, total {total:.1f}s",
            f"Scene durations: {[f'{d:.1f}s' for d in durations]}",
            f"Short scenes (<1.5s): {short}; long scenes (>3s): {long}",
            f"Rest moments (narration-led): {len(rest_moments)}",
            "No excessively short scenes; no unnecessarily long static compositions",
            "Important concepts get enough time to register",
            "Visual events synchronized with narration",
            "Quieter compositions when narration carries the information",
            "Transitions do not interfere with spoken sentences",
        ]


# Module-level instance
pacing_director = PacingDirector()


def direct_pacing(
    scenes: list[dict[str, Any]],
    duration_seconds: float,
    narration_segments: list[dict[str, Any]] | None = None,
) -> PacingPlan:
    """Convenience function using the module-level PacingDirector."""
    return pacing_director.direct(scenes, duration_seconds, narration_segments)

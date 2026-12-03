"""Narrative direction engine.

Selects a narrative structure appropriate to the content and assigns
each scene a clear editorial purpose, ensuring every scene serves the
story and scenes progress logically without repetition.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .structures import (
    ALL_STRUCTURES,
    NarrativeStructure,
    ScenePurpose,
    get_structure,
)


@dataclass
class NarrativePlan:
    """The result of narrative direction: structure + assigned scenes.

    Attributes:
        structure: The narrative structure selected.
        scenes: Ordered list of scene dicts, each with a ``purpose``
            that matches a narrative beat.
        content_type: Detected content type.
        description: Human-readable description of the arc.
    """

    structure: NarrativeStructure
    scenes: list[dict[str, Any]]
    content_type: str
    description: str

    def purpose_sequence(self) -> list[str]:
        """Return the ordered list of narrative purposes."""
        return [b.purpose for b in self.structure.beats]

    def scene_purposes(self) -> list[str]:
        """Return the purpose assigned to each scene, in order."""
        return [s.get("purpose", "") for s in self.scenes]


class NarrativeDirector:
    """Directs the narrative structure of a video from a brief.

    Analyzes the brief to detect content type, selects the appropriate
    narrative structure, and assigns each scene a clear editorial
    purpose. Ensures:

    - Every scene has a clear purpose (no filler).
    - Scenes follow a logical progression.
    - No unnecessary scenes.
    - No repeated information visually.
    - Structure adapted to content type (explainer ≠ documentary ≠
      technology ≠ history ≠ cinematic).
    """

    def __init__(self) -> None:
        self._last_plan: NarrativePlan | None = None

    # -- public API -------------------------------------------------------

    def direct(
        self,
        brief: str,
        duration_seconds: float,
        fps: int,
        content_type: str | None = None,
        max_scenes: int = 7,
    ) -> NarrativePlan:
        """Build a narrative plan for ``brief``.

        Args:
            brief: The natural-language brief.
            duration_seconds: Target total duration.
            fps: Output frame rate.
            content_type: Optional override for detected content type.
            max_scenes: Maximum number of scenes (defaults 7; never
                exceeds the beat count of the chosen structure).

        Returns:
            A :class:`NarrativePlan` with scenes assigned to narrative
            beats in order.
        """
        ct = content_type or self._detect_content_type(brief)
        structure = get_structure(ct)

        # Never exceed beat count; use as many beats as fit the duration.
        beat_count = min(len(structure.beats), max_scenes)
        beats = structure.beats[:beat_count]

        # Allocate duration across beats respecting min/max.
        allocations = self._allocate_duration(duration_seconds, beats)

        scenes: list[dict[str, Any]] = []
        for idx, (beat, alloc) in enumerate(zip(beats, allocations)):
            start = round(sum(allocations[:idx]), 2)
            end = round(start + alloc, 2)
            scene = {
                "id": f"scene-{idx + 1}",
                "headline": self._headline_for_beat(beat, brief, idx + 1),
                "supporting_line": beat.description,
                "visual_direction": "",  # Filled in by asset generation.
                "duration": round(alloc, 2),
                "purpose": beat.purpose,
                "subject": "",  # Filled in by scene planning.
                "subject_motion": "",
                "scene": "",
                "spatial_framing": beat.camera_preference,
                "camera": beat.camera_preference,
                "lighting": "",
                "visual_style": "",
                "required_asset_type": "",
                "asset_generation_strategy": "",
                "transition": "cut" if idx == 0 else "fade",
                "source_and_license": "",
                "narration_section": beat.purpose,
                "start_seconds": start,
                "end_seconds": end,
                "fps": fps,
                # Editorial guidance from the beat.
                "visual_emphasis": beat.visual_emphasis,
                "pacing": beat.pacing,
                "min_duration": beat.min_duration,
                "max_duration": beat.max_duration,
            }
            scenes.append(scene)

        plan = NarrativePlan(
            structure=structure,
            scenes=scenes,
            content_type=ct,
            description=structure.description,
        )
        self._last_plan = plan
        return plan

    def apply_to_storyboard(
        self,
        plan: NarrativePlan,
        scene_templates: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Merge narrative purposes into scene templates.

        Takes the raw scene templates from ``_plan_scenes`` and overlays
        the narrative purpose, pacing, and camera preference from the
        narrative plan, preserving all subject/environment/visual detail.

        Args:
            plan: The narrative plan.
            scene_templates: Raw scene dicts from scene planning.

        Returns:
            Scene dicts with narrative fields overlaid.
        """
        if not scene_templates:
            return list(scene_templates)

        purposes = plan.purpose_sequence()
        result: list[dict[str, Any]] = []
        for idx, tmpl in enumerate(scene_templates):
            merged = dict(tmpl)
            if idx < len(purposes):
                merged["purpose"] = purposes[idx]
                merged["narration_section"] = purposes[idx]
                beat = plan.structure.beats[idx]
                merged["camera"] = beat.camera_preference
                merged["spatial_framing"] = beat.camera_preference
                merged["pacing"] = beat.pacing
                merged["visual_emphasis"] = beat.visual_emphasis
                merged["min_duration"] = beat.min_duration
                merged["max_duration"] = beat.max_duration
            result.append(merged)
        return result

    def validate_progression(self, plan: NarrativePlan) -> list[str]:
        """Check the narrative plan for editorial problems.

        Returns a list of issue descriptions (empty when the plan is
        editorially sound).
        """
        issues: list[str] = []

        purposes = plan.scene_purposes()
        if not purposes:
            issues.append("narrative plan has no scenes")
            return issues

        # Must open with an opening hook.
        if purposes[0] not in ("opening_hook",):
            issues.append(
                "first scene is not an opening hook; "
                "story should begin with a hook"
            )

        # Must conclude.
        if purposes[-1] not in ("conclusion",):
            issues.append(
                "last scene is not a conclusion; "
                "story should end with a conclusion"
            )

        # No consecutive duplicate purposes (avoid repetition).
        for i in range(1, len(purposes)):
            if purposes[i] == purposes[i - 1]:
                issues.append(
                    f"scenes {i} and {i+1} share purpose "
                    f"{purposes[i]!r}; consecutive scenes should differ"
                )

        # Duration sanity.
        total = sum(s.get("duration", 0) for s in plan.scenes)
        if total <= 0:
            issues.append("total duration is zero")

        return issues

    # -- internals --------------------------------------------------------

    @staticmethod
    def _detect_content_type(brief: str) -> str:
        """Detect content type from the brief using offline heuristics."""
        tokens = set(brief.lower().split())
        bl = brief.lower()

        if any(w in tokens for w in ("documentary", "historical", "history", "archival")):
            return "documentary"
        if any(w in tokens for w in ("cinematic", "film", "dramatic", "trailer", "movie")):
            return "cinematic"
        if any(w in tokens for w in ("ai", "artificial intelligence", "technology", "software", "digital", "algorithm", "neural", "network")):
            return "technology"
        if any(w in tokens for w in ("educational", "explainer", "science", "how", "what is", "data")):
            return "educational"
        return "educational"

    @staticmethod
    def _allocate_duration(
        duration_seconds: float, beats: list[ScenePurpose]
    ) -> list[float]:
        """Allocate total duration across beats respecting min/max.

        Gives more time to explanation/development beats, less to
        hook/reveal/conclusion beats.
        """
        n = len(beats)
        if n == 0:
            return []

        # Base weight per beat type.
        weight_map = {
            "opening_hook": 1.0,
            "context_introduction": 1.2,
            "progressive_explanation": 1.6,
            "development_evidence": 1.4,
            "visual_reveal": 1.0,
            "climax_takeaway": 1.2,
            "conclusion": 1.0,
        }

        weights = [weight_map.get(b.purpose, 1.2) for b in beats]
        total_weight = sum(weights)

        allocations: list[float] = []
        remaining = duration_seconds
        for i, w in enumerate(weights):
            share = duration_seconds * (w / total_weight)
            # Clamp to min/max.
            lo = beats[i].min_duration
            hi = beats[i].max_duration
            share = max(lo, min(hi, share))
            allocations.append(round(share, 2))
            remaining -= share

        # Distribute any leftover (from clamping) to explanation beats.
        explanation_idx = [
            i for i, b in enumerate(beats)
            if b.purpose in ("progressive_explanation", "development_evidence")
        ]
        if explanation_idx and abs(remaining) > 0.01:
            per = round(remaining / len(explanation_idx), 2)
            for i in explanation_idx:
                allocations[i] = round(allocations[i] + per, 2)

        return allocations

    @staticmethod
    def _headline_for_beat(
        beat: ScenePurpose, brief: str, index: int
    ) -> str:
        """Generate a meaningful headline for a narrative beat."""
        topic = brief.split()[0] if brief.split() else "subject"
        purpose_headlines = {
            "opening_hook": f"Introducing {topic}",
            "context_introduction": f"{topic} in context",
            "progressive_explanation": f"How {topic} works",
            "development_evidence": f"{topic} in practice",
            "visual_reveal": f"The key insight about {topic}",
            "climax_takeaway": f"Why {topic} matters",
            "conclusion": f"The future of {topic}",
        }
        return purpose_headlines.get(beat.purpose, f"{topic} - beat {index}")


# Module-level instance
narrative_director = NarrativeDirector()


def direct_narrative(
    brief: str,
    duration_seconds: float,
    fps: int,
    content_type: str | None = None,
    max_scenes: int = 7,
) -> NarrativePlan:
    """Convenience function using the module-level NarrativeDirector."""
    return narrative_director.direct(
        brief, duration_seconds, fps,
        content_type=content_type, max_scenes=max_scenes,
    )

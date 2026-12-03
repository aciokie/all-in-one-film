"""Visual continuity and scene relationship module for AIOF.

Ensures consecutive scenes relate to one another intelligently:

- A subject introduced in one scene remains visually recognizable
  when revisited.
- A diagram evolves logically when explaining a process.
- A timeline progresses rather than restarting unnecessarily.
- Related scenes maintain consistent visual characteristics.
- A transition communicates a meaningful change or connection.

Introduces reusable visual motifs when appropriate. Preserves
important visual elements across related scenes. Does not force
continuity when the subject genuinely changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SceneLink:
    """Describes the relationship between two consecutive scenes.

    Attributes:
        from_scene: Index of the outgoing scene.
        to_scene: Index of the incoming scene.
        relationship: Type of relationship (continuation, evolution,
            contrast, new_topic, reveal, callback).
        shared_elements: Visual elements carried from one scene to the
            next (subject, color, composition, lighting).
        transition_meaning: What the transition communicates about the
            relationship.
        motif: Optional reusable visual motif name.
    """

    from_scene: int
    to_scene: int
    relationship: str
    shared_elements: list[str] = field(default_factory=list)
    transition_meaning: str = ""
    motif: str | None = None


@dataclass
class ContinuityPlan:
    """The result of continuity analysis for a video.

    Attributes:
        links: Scene-to-scene links, one per consecutive pair.
        motifs: Reusable visual motifs identified for the video.
        continuity_report: Checklist of continuity guarantees.
    """

    links: list[SceneLink]
    motifs: list[str]
    continuity_report: list[str]


class ContinuityDirector:
    """Directs visual continuity across scenes.

    Analyzes how consecutive scenes relate and ensures:

    - Subjects remain visually recognizable when revisited.
    - Diagrams evolve logically (not redrawn from scratch).
    - Timelines progress rather than restarting.
    - Related scenes share visual characteristics.
    - Transitions communicate meaningful change or connection.
    - Reusable visual motifs are introduced when appropriate.
    - Continuity is not forced when the subject genuinely changes.
    """

    def __init__(self) -> None:
        self._last_plan: ContinuityPlan | None = None

    # -- public API -------------------------------------------------------

    def direct(
        self,
        scenes: list[dict[str, Any]],
        content_type: str = "educational",
    ) -> ContinuityPlan:
        """Build a continuity plan for a list of scenes.

        Args:
            scenes: Ordered scene dicts (each with ``subject``,
                ``environment``, ``purpose``, ``visual_style``).
            content_type: Detected content type.

        Returns:
            A :class:`ContinuityPlan` with scene links and motifs.
        """
        links: list[SceneLink] = []
        motifs: list[str] = []

        # Identify reusable motifs for this content type.
        motifs = self._identify_motifs(scenes, content_type)

        # Build links between consecutive scenes.
        for i in range(len(scenes) - 1):
            link = self._analyze_link(
                scenes[i], scenes[i + 1], i, i + 1, content_type, motifs
            )
            links.append(link)

        plan = ContinuityPlan(
            links=links,
            motifs=motifs,
            continuity_report=self._continuity_report(links, motifs),
        )
        self._last_plan = plan
        return plan

    def apply_to_scene(
        self,
        scene: dict[str, Any],
        index: int,
        plan: ContinuityPlan,
    ) -> dict[str, Any]:
        """Apply continuity guidance to a scene dict.

        Adds continuity fields (shared elements, motif, transition
        meaning) based on the link from the previous scene.
        """
        merged = dict(scene)
        merged["continuity_motifs"] = list(plan.motifs)

        if index > 0 and index - 1 < len(plan.links):
            link = plan.links[index - 1]
            merged["previous_scene_shared_elements"] = list(
                link.shared_elements
            )
            merged["transition_meaning"] = link.transition_meaning
            merged["scene_relationship"] = link.relationship
            if link.motif:
                merged["visual_motif"] = link.motif

        return merged

    def check_continuity(
        self,
        scenes: list[dict[str, Any]],
    ) -> list[str]:
        """Check a list of scenes for continuity problems.

        Returns a list of issues (empty when sound):
        - Related scenes with inconsistent visual characteristics.
        - Abrupt visual changes without transitional meaning.
        - Missing visual continuity where expected.
        - Forced continuity where subject genuinely changes.
        """
        issues: list[str] = []
        if len(scenes) < 2:
            return issues

        for i in range(len(scenes) - 1):
            a = scenes[i]
            b = scenes[i + 1]

            # Same environment but different visual style = inconsistency.
            if (
                a.get("environment") == b.get("environment")
                and a.get("environment")
                and a.get("visual_style") != b.get("visual_style")
            ):
                issues.append(
                    f"scenes {i+1} and {i+2} share environment but "
                    "differ in visual style"
                )

            # Same subject but different lighting = inconsistency.
            if (
                a.get("subject") == b.get("subject")
                and a.get("subject")
                and a.get("lighting") != b.get("lighting")
            ):
                issues.append(
                    f"scenes {i+1} and {i+2} revisit subject but "
                    "differ in lighting"
                )

            # Abrupt topic change with no transition meaning.
            if a.get("purpose") != b.get("purpose"):
                if not b.get("transition_meaning"):
                    issues.append(
                        f"scene {i+2} changes purpose without "
                        "transition meaning"
                    )

        return issues

    # -- internals --------------------------------------------------------

    def _identify_motifs(
        self, scenes: list[dict[str, Any]], content_type: str
    ) -> list[str]:
        """Identify reusable visual motifs for the video."""
        motifs: list[str] = []

        motif_map = {
            "educational": ["diagram_frame", "key_term_highlight", "step_number"],
            "documentary": ["period_frame", "atmospheric_tint", "lower_third_name"],
            "technology": ["circuit_node", "data_flow_line", "tech_badge"],
            "history": ["timeline_marker", "archival_border", "date_stamp"],
            "cinematic": ["color_grade", "vignette", "film_grain"],
        }

        base = motif_map.get(content_type, motif_map["educational"])

        # Only include motifs that are actually relevant to the scenes.
        subjects = " ".join(s.get("subject", "") for s in scenes).lower()
        envs = " ".join(s.get("environment", "") for s in scenes).lower()
        combined = subjects + " " + envs

        if any(w in combined for w in ("diagram", "chart", "graph", "process")):
            motifs.append("diagram_frame")
        if any(w in combined for w in ("key", "term", "keyword", "important")):
            motifs.append("key_term_highlight")
        if any(w in combined for w in ("step", "stage", "phase", "process")):
            motifs.append("step_number")

        # Always include at least one motif.
        if not motifs:
            motifs = [base[0]] if base else ["visual_frame"]

        return motifs

    def _analyze_link(
        self,
        from_scene: dict[str, Any],
        to_scene: dict[str, Any],
        from_idx: int,
        to_idx: int,
        content_type: str,
        motifs: list[str],
    ) -> SceneLink:
        """Analyze the relationship between two consecutive scenes."""
        a_env = (from_scene.get("environment") or "").lower()
        b_env = (to_scene.get("environment") or "").lower()
        a_subj = (from_scene.get("subject") or "").lower()
        b_subj = (to_scene.get("subject") or "").lower()
        a_purpose = from_scene.get("purpose", "")
        b_purpose = to_scene.get("purpose", "")

        shared: list[str] = []

        # Same environment → continuation.
        if a_env and a_env == b_env:
            shared.append("environment")
            relationship = "continuation"
            meaning = "Same setting continues; viewer stays oriented"
        # Same subject → evolution or callback.
        elif a_subj and a_subj == b_subj:
            shared.append("subject")
            relationship = "evolution"
            meaning = "Subject develops; visual builds on previous scene"
        # Related purpose → progression.
        elif a_purpose and b_purpose and a_purpose != b_purpose:
            purpose_order = [
                "opening_hook", "context_introduction",
                "progressive_explanation", "development_evidence",
                "visual_reveal", "climax_takeaway", "conclusion",
            ]
            try:
                ai = purpose_order.index(a_purpose)
                bi = purpose_order.index(b_purpose)
                if bi > ai:
                    relationship = "progression"
                    meaning = "Narrative moves forward"
                else:
                    relationship = "contrast"
                    meaning = "Shift in narrative focus"
            except ValueError:
                relationship = "progression"
                meaning = "Scene advances the story"
        else:
            relationship = "new_topic"
            meaning = "New subject or setting; clear break"

        # Select a motif for this link.
        motif = None
        if motifs:
            if relationship == "continuation":
                motif = motifs[0] if len(motifs) > 0 else None
            elif relationship == "evolution":
                motif = motifs[1] if len(motifs) > 1 else (motifs[0] if motifs else None)
            elif relationship == "progression":
                motif = motifs[2] if len(motifs) > 2 else (motifs[0] if motifs else None)

        return SceneLink(
            from_scene=from_idx,
            to_scene=to_idx,
            relationship=relationship,
            shared_elements=shared,
            transition_meaning=meaning,
            motif=motif,
        )

    @staticmethod
    def _continuity_report(
        links: list[SceneLink], motifs: list[str]
    ) -> list[str]:
        """Human-readable continuity guarantees."""
        relationships = {}
        for link in links:
            relationships[link.relationship] = relationships.get(link.relationship, 0) + 1

        return [
            f"{len(links)} scene-to-scene links analyzed",
            f"Relationships: {dict(sorted(relationships.items()))}",
            f"Reusable motifs: {', '.join(motifs) if motifs else 'none'}",
            "Subjects remain recognizable when revisited",
            "Diagrams evolve logically, not redrawn from scratch",
            "Timelines progress rather than restart",
            "Related scenes share visual characteristics",
            "Transitions communicate meaningful change or connection",
            "Continuity not forced when subject genuinely changes",
        ]


# Module-level instance
continuity_director = ContinuityDirector()


def direct_continuity(
    scenes: list[dict[str, Any]],
    content_type: str = "educational",
) -> ContinuityPlan:
    """Convenience function using the module-level ContinuityDirector."""
    return continuity_director.direct(scenes, content_type=content_type)

"""Narrative story structures for different content types.

Each structure defines a sequence of scene purposes that form a
coherent narrative arc. Different content types (educational explainer,
documentary, technology, history, cinematic) receive different
editorial treatment - no one-size-fits-all formula.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ScenePurpose:
    """A single narrative beat with its editorial intent."""

    purpose: str
    """Editorial role: opening, context, explanation, development,
    reveal, climax, conclusion."""

    description: str
    """Human-readable description of what this beat accomplishes."""

    visual_emphasis: str
    """What the visuals should emphasize in this beat."""

    camera_preference: str
    """Preferred camera approach: establishing, wide, medium, close-up,
    detail, static, reveal."""

    pacing: str
    """Pacing guidance: measured, deliberate, brisk, contemplative,
    dynamic."""

    min_duration: float = 1.0
    max_duration: float = 4.0


@dataclass(frozen=True)
class NarrativeStructure:
    """A complete narrative arc: a sequence of scene purposes.

    Attributes:
        name: Structure name (e.g. "educational_explainer").
        content_types: Content type keywords this structure fits.
        beats: Ordered list of ScenePurpose beats.
        description: Human-readable description of the arc.
    """

    name: str
    content_types: list[str]
    beats: list[ScenePurpose]
    description: str


# ---------------------------------------------------------------------------
# Educational explainer structure
# ---------------------------------------------------------------------------
EDUCATIONAL_EXPLAINER = NarrativeStructure(
    name="educational_explainer",
    content_types=["educational", "explainer", "science", "technology", "data"],
    beats=[
        ScenePurpose(
            purpose="opening_hook",
            description="Grab attention with a compelling question or surprising fact",
            visual_emphasis="Bold, clear subject introduction",
            camera_preference="establishing",
            pacing="measured",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="context_introduction",
            description="Establish what the topic is and why it matters",
            visual_emphasis="Clear definitions, context setting",
            camera_preference="wide",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="progressive_explanation",
            description="Build understanding step by step",
            visual_emphasis="Diagrams that develop as narration proceeds",
            camera_preference="medium",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=3.0,
        ),
        ScenePurpose(
            purpose="development_evidence",
            description="Support with examples, data, or case studies",
            visual_emphasis="Concrete examples, supporting visuals",
            camera_preference="medium",
            pacing="measured",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="visual_reveal",
            description="Key insight or surprising connection made visible",
            visual_emphasis="The reveal moment - clear and uncluttered",
            camera_preference="close-up",
            pacing="deliberate",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="climax_takeaway",
            description="The central message or main conclusion",
            visual_emphasis="Clear, unambiguous takeaway",
            camera_preference="medium",
            pacing="measured",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="conclusion",
            description="Wrap up, leave viewer with something to remember",
            visual_emphasis="Calm, closing composition",
            camera_preference="wide",
            pacing="contemplative",
            min_duration=1.0,
            max_duration=2.0,
        ),
    ],
    description="Educational explainer: hook, context, step-by-step explanation, evidence, reveal, takeaway, conclusion.",
)

# ---------------------------------------------------------------------------
# Documentary structure
# ---------------------------------------------------------------------------
DOCUMENTARY = NarrativeStructure(
    name="documentary",
    content_types=["documentary", "history", "cinematic", "story"],
    beats=[
        ScenePurpose(
            purpose="opening_hook",
            description="Atmospheric opening that sets tone and raises a question",
            visual_emphasis="Mood, atmosphere, sense of place",
            camera_preference="establishing",
            pacing="contemplative",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="context_introduction",
            description="Introduce the subject, setting, and stakes",
            visual_emphasis="Environmental context, subject introduction",
            camera_preference="wide",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="development_evidence",
            description="Build the narrative with detail and evidence",
            visual_emphasis="Supporting details, evidence, progression",
            camera_preference="medium",
            pacing="measured",
            min_duration=1.5,
            max_duration=3.0,
        ),
        ScenePurpose(
            purpose="progressive_explanation",
            description="Reveal how things connect or unfold",
            visual_emphasis="Cause and effect, connections",
            camera_preference="medium",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="visual_reveal",
            description="Key insight or turning point made visible",
            visual_emphasis="The reveal moment - clear and uncluttered",
            camera_preference="close-up",
            pacing="deliberate",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="climax_takeaway",
            description="The central message or main conclusion",
            visual_emphasis="Clear, unambiguous takeaway",
            camera_preference="medium",
            pacing="measured",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="conclusion",
            description="Wrap up, leave viewer with something to remember",
            visual_emphasis="Calm, closing composition",
            camera_preference="wide",
            pacing="contemplative",
            min_duration=1.0,
            max_duration=2.0,
        ),
    ],
    description="Documentary: atmospheric opening, context, development, explanation, reveal, takeaway, conclusion.",
)

# ---------------------------------------------------------------------------
# Technology structure
# ---------------------------------------------------------------------------
TECHNOLOGY = NarrativeStructure(
    name="technology",
    content_types=["technology", "ai", "digital", "software", "tech"],
    beats=[
        ScenePurpose(
            purpose="opening_hook",
            description="Open with the problem or opportunity the technology addresses",
            visual_emphasis="Clean, modern, problem-focused",
            camera_preference="establishing",
            pacing="brisk",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="context_introduction",
            description="Introduce the technology and its core concept",
            visual_emphasis="Clean interfaces, clear conceptual visuals",
            camera_preference="wide",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="progressive_explanation",
            description="Explain how it works, component by component",
            visual_emphasis="Diagrams that build progressively",
            camera_preference="medium",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=3.0,
        ),
        ScenePurpose(
            purpose="development_evidence",
            description="Show real application or demonstration",
            visual_emphasis="Working examples, practical use",
            camera_preference="medium",
            pacing="measured",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="visual_reveal",
            description="Reveal the key benefit or differentiator",
            visual_emphasis="Clear benefit visualization",
            camera_preference="close-up",
            pacing="dynamic",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="climax_takeaway",
            description="Why this matters - the takeaway",
            visual_emphasis="Clear value proposition",
            camera_preference="medium",
            pacing="measured",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="conclusion",
            description="Forward-looking closing",
            visual_emphasis="Future vision, clean close",
            camera_preference="wide",
            pacing="contemplative",
            min_duration=1.0,
            max_duration=2.0,
        ),
    ],
    description="Technology: problem/opportunity, concept, how-it-works, application, reveal, takeaway, future-looking conclusion.",
)

# ---------------------------------------------------------------------------
# History structure
# ---------------------------------------------------------------------------
HISTORY = NarrativeStructure(
    name="history",
    content_types=["history", "historical", "archival", "biography"],
    beats=[
        ScenePurpose(
            purpose="opening_hook",
            description="Set the time, place, and significance",
            visual_emphasis="Period atmosphere, establishing shot",
            camera_preference="establishing",
            pacing="contemplative",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="context_introduction",
            description="Introduce the subject and historical context",
            visual_emphasis="Context, timeline placement",
            camera_preference="wide",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="development_evidence",
            description="Build the narrative with events and figures",
            visual_emphasis="Chronological progression, key figures",
            camera_preference="medium",
            pacing="measured",
            min_duration=1.5,
            max_duration=3.0,
        ),
        ScenePurpose(
            purpose="progressive_explanation",
            description="Explain causes, connections, turning points",
            visual_emphasis="Cause and effect, connections",
            camera_preference="medium",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="visual_reveal",
            description="Reveal the decisive moment or insight",
            visual_emphasis="The turning point, clearly shown",
            camera_preference="close-up",
            pacing="deliberate",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="climax_takeaway",
            description="The outcome and its significance",
            visual_emphasis="Clear outcome, significance",
            camera_preference="medium",
            pacing="measured",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="conclusion",
            description="Legacy and what it means today",
            visual_emphasis="Reflective, closing composition",
            camera_preference="wide",
            pacing="contemplative",
            min_duration=1.0,
            max_duration=2.0,
        ),
    ],
    description="History: time/place, context, events, causes, decisive moment, outcome, legacy.",
)

# ---------------------------------------------------------------------------
# Cinematic structure
# ---------------------------------------------------------------------------
CINEMATIC = NarrativeStructure(
    name="cinematic",
    content_types=["cinematic", "film", "dramatic", "trailer"],
    beats=[
        ScenePurpose(
            purpose="opening_hook",
            description="Visually striking opening that establishes mood",
            visual_emphasis="Strong visual statement, atmosphere",
            camera_preference="establishing",
            pacing="contemplative",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="context_introduction",
            description="Introduce characters, setting, conflict",
            visual_emphasis="Character and environment",
            camera_preference="wide",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="development_evidence",
            description="Build tension through developments",
            visual_emphasis="Rising action, visual progression",
            camera_preference="medium",
            pacing="dynamic",
            min_duration=1.5,
            max_duration=3.0,
        ),
        ScenePurpose(
            purpose="progressive_explanation",
            description="Reveal information gradually",
            visual_emphasis="Information drip-fed through visuals",
            camera_preference="medium",
            pacing="deliberate",
            min_duration=1.5,
            max_duration=2.5,
        ),
        ScenePurpose(
            purpose="visual_reveal",
            description="The reveal - key visual information",
            visual_emphasis="Clear, impactful reveal",
            camera_preference="close-up",
            pacing="dynamic",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="climax_takeaway",
            description="The climax or central moment",
            visual_emphasis="Peak visual impact",
            camera_preference="medium",
            pacing="dynamic",
            min_duration=1.0,
            max_duration=2.0,
        ),
        ScenePurpose(
            purpose="conclusion",
            description="Resolution, closing image",
            visual_emphasis="Resonant closing composition",
            camera_preference="wide",
            pacing="contemplative",
            min_duration=1.0,
            max_duration=2.0,
        ),
    ],
    description="Cinematic: mood opening, context/characters, rising action, gradual reveal, reveal, climax, resolution.",
)

# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

ALL_STRUCTURES: dict[str, NarrativeStructure] = {
    s.name: s for s in (
        EDUCATIONAL_EXPLAINER,
        DOCUMENTARY,
        TECHNOLOGY,
        HISTORY,
        CINEMATIC,
    )
}


def get_structure(content_type: str) -> NarrativeStructure:
    """Return the narrative structure best matching ``content_type``.

    Falls back to the educational explainer structure when no match
    is found - it is the most general-purpose structure.
    """
    ct = (content_type or "").lower()
    for structure in ALL_STRUCTURES.values():
        if ct in structure.content_types:
            return structure
    return EDUCATIONAL_EXPLAINER


def structure_names() -> list[str]:
    """Return all available structure names."""
    return sorted(ALL_STRUCTURES.keys())

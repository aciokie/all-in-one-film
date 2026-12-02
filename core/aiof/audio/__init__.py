"""Free, local audio synthesis and mixing for AIOF.

Includes:
- Oscillator-based synthesis (synthesize.py) - scratch/debug audio
- Professional mixing (mixer.py) - narration, music, SFX, ambience
- Procedural music generation (music.py) - original background scores
- Sound effects (sfx.py) - whooshes, impacts, transitions, ambience
"""

from .mixer import AudioMixer, MixResult
from .music import MUSIC_MOODS, generate_music
from .synthesize import (
    Note,
    simple_melody,
    soft_pulse,
    synthesize,
    write_wav,
)
from .sfx import (
    SCENE_SFX_MAP,
    cinematic_hit,
    environmental_ambience,
    footsteps,
    impact,
    object_interaction,
    sfx_for_scene,
    transition,
    whoosh,
)

__all__ = [
    "Note",
    "simple_melody",
    "soft_pulse",
    "synthesize",
    "write_wav",
    "AudioMixer",
    "MixResult",
    "MUSIC_MOODS",
    "generate_music",
    "whoosh",
    "transition",
    "impact",
    "footsteps",
    "object_interaction",
    "cinematic_hit",
    "environmental_ambience",
    "sfx_for_scene",
    "SCENE_SFX_MAP",
]

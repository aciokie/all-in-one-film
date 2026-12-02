"""Voice data types for the AIOF TTS system.

Defines the voice registry entries, voice style presets, and synthesis
request/result types used across all TTS providers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

VoiceEngine = Literal["kokoro", "sapi"]
VoiceType = Literal["male", "female", "neutral"]
SpeakingStyle = Literal[
    "documentary",
    "cinematic",
    "educational",
    "professional",
    "energetic",
    "calm",
    "news",
]


@dataclass(frozen=True)
class VoiceEntry:
    """A single available voice in the registry."""

    voice_id: str
    display_name: str
    language: str
    engine: VoiceEngine
    voice_type: VoiceType
    supported_styles: list[SpeakingStyle]
    model_requirements: list[str]
    license: str
    available: bool
    sample_rate: int = 24000


@dataclass(frozen=True)
class VoiceStylePreset:
    """A speaking style preset that maps to provider-specific TTS settings.

    Each preset adjusts speed, and provider-specific parameters to match the
    intended speaking style. Only controls that the selected TTS engine
    genuinely supports are exposed.
    """

    name: SpeakingStyle
    description: str
    # Speed multiplier (1.0 = normal). Kokoro supports 0.5-2.0.
    speed: float
    # Kokoro-specific: none beyond speed. SAPI-specific: rate (-10 to 10).
    sapi_rate: int = 0
    # Kokoro-specific: none beyond speed.
    kokoro_trim: bool = True


@dataclass(frozen=True)
class SynthesisRequest:
    """A request to synthesize speech from text."""

    text: str
    voice_id: str
    style: SpeakingStyle = "documentary"
    speed: float | None = None  # Override the style's default speed


@dataclass(frozen=True)
class SynthesisResult:
    """The result of a speech synthesis operation."""

    audio_path: str
    sample_rate: int
    duration_seconds: float
    voice_id: str
    engine: VoiceEngine
    text: str
    style: SpeakingStyle
    source_text: str  # The original, uncleaned text
    cached: bool = False


# --------------------------------------------------------------------------
# Voice style presets
# --------------------------------------------------------------------------

VOICE_STYLE_PRESETS: dict[SpeakingStyle, VoiceStylePreset] = {
    "documentary": VoiceStylePreset(
        name="documentary",
        description="Natural documentary narrator - calm, authoritative, measured pace",
        speed=0.95,
        sapi_rate=-1,
        kokoro_trim=True,
    ),
    "cinematic": VoiceStylePreset(
        name="cinematic",
        description="Cinematic storytelling - dramatic, expressive, varied pace",
        speed=0.9,
        sapi_rate=-2,
        kokoro_trim=True,
    ),
    "educational": VoiceStylePreset(
        name="educational",
        description="Educational explainer - clear, articulate, steady pace",
        speed=1.0,
        sapi_rate=0,
        kokoro_trim=True,
    ),
    "professional": VoiceStylePreset(
        name="professional",
        description="Professional presenter - confident, medium pace, crisp",
        speed=1.05,
        sapi_rate=1,
        kokoro_trim=True,
    ),
    "energetic": VoiceStylePreset(
        name="energetic",
        description="Energetic storytelling - fast, enthusiastic, lively",
        speed=1.2,
        sapi_rate=3,
        kokoro_trim=True,
    ),
    "calm": VoiceStylePreset(
        name="calm",
        description="Calm narration - slow, relaxed, soothing",
        speed=0.8,
        sapi_rate=-3,
        kokoro_trim=True,
    ),
    "news": VoiceStylePreset(
        name="news",
        description="News presenter - authoritative, steady, professional",
        speed=1.0,
        sapi_rate=0,
        kokoro_trim=True,
    ),
}

# --------------------------------------------------------------------------
# Default voice registry
# --------------------------------------------------------------------------

DEFAULT_VOICES: list[VoiceEntry] = [
    # Kokoro voices (female)
    VoiceEntry(
        voice_id="kokoro-af_bella",
        display_name="Bella (Kokoro)",
        language="en-us",
        engine="kokoro",
        voice_type="female",
        supported_styles=[
            "documentary",
            "cinematic",
            "educational",
            "professional",
            "energetic",
            "calm",
            "news",
        ],
        model_requirements=["kokoro-82m-onnx"],
        license="Apache-2.0",
        available=True,
    ),
    VoiceEntry(
        voice_id="kokoro-af_sarah",
        display_name="Sarah (Kokoro)",
        language="en-us",
        engine="kokoro",
        voice_type="female",
        supported_styles=[
            "documentary",
            "cinematic",
            "educational",
            "professional",
            "energetic",
            "calm",
            "news",
        ],
        model_requirements=["kokoro-82m-onnx"],
        license="Apache-2.0",
        available=True,
    ),
    VoiceEntry(
        voice_id="kokoro-af_nicole",
        display_name="Nicole (Kokoro)",
        language="en-us",
        engine="kokoro",
        voice_type="female",
        supported_styles=[
            "documentary",
            "cinematic",
            "educational",
            "professional",
            "energetic",
            "calm",
            "news",
        ],
        model_requirements=["kokoro-82m-onnx"],
        license="Apache-2.0",
        available=True,
    ),
    # Kokoro voices (male)
    VoiceEntry(
        voice_id="kokoro-am_adam",
        display_name="Adam (Kokoro)",
        language="en-us",
        engine="kokoro",
        voice_type="male",
        supported_styles=[
            "documentary",
            "cinematic",
            "educational",
            "professional",
            "energetic",
            "calm",
            "news",
        ],
        model_requirements=["kokoro-82m-onnx"],
        license="Apache-2.0",
        available=True,
    ),
    VoiceEntry(
        voice_id="kokoro-am_michael",
        display_name="Michael (Kokoro)",
        language="en-us",
        engine="kokoro",
        voice_type="male",
        supported_styles=[
            "documentary",
            "cinematic",
            "educational",
            "professional",
            "energetic",
            "calm",
            "news",
        ],
        model_requirements=["kokoro-82m-onnx"],
        license="Apache-2.0",
        available=True,
    ),
    VoiceEntry(
        voice_id="kokoro-am_puck",
        display_name="Puck (Kokoro)",
        language="en-us",
        engine="kokoro",
        voice_type="male",
        supported_styles=[
            "documentary",
            "cinematic",
            "educational",
            "professional",
            "energetic",
            "calm",
            "news",
        ],
        model_requirements=["kokoro-82m-onnx"],
        license="Apache-2.0",
        available=True,
    ),
    # Windows SAPI voices (fallback)
    VoiceEntry(
        voice_id="sapi-Microsoft David Desktop",
        display_name="David (Windows SAPI)",
        language="en-us",
        engine="sapi",
        voice_type="male",
        supported_styles=[
            "documentary",
            "educational",
            "professional",
            "energetic",
            "calm",
            "news",
        ],
        model_requirements=["windows-sapi"],
        license="Microsoft",
        available=True,
    ),
    VoiceEntry(
        voice_id="sapi-Microsoft Zira Desktop",
        display_name="Zira (Windows SAPI)",
        language="en-us",
        engine="sapi",
        voice_type="female",
        supported_styles=[
            "documentary",
            "educational",
            "professional",
            "energetic",
            "calm",
            "news",
        ],
        model_requirements=["windows-sapi"],
        license="Microsoft",
        available=True,
    ),
]

DEFAULT_NARRATOR_VOICE_ID = "kokoro-af_bella"

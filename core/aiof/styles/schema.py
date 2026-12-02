"""Typed style model and schema validation."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from jsonschema import Draft202012Validator

from ..paths import STYLE_SCHEMA

Category = Literal[
    "documentary",
    "cinematic",
    "painting",
    "sketch",
    "illustration",
    "cartoon",
    "motion-graphics",
    "typography",
    "environment",
    "miniature",
    "map",
    "dataviz",
    "scientific",
    "simulation",
    "experimental",
]


class Palette(BaseModel):
    model_config = ConfigDict(extra="forbid")
    background: str
    ink: str
    primary: str
    accent: str
    highlight: str
    muted: str


class Texture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str
    strength: float = Field(ge=0, le=1)
    scale: float = Field(ge=0.2, le=6)
    blur_px: float = Field(ge=0, le=40)
    vignette: float = Field(ge=0, le=1)


class Typography(BaseModel):
    model_config = ConfigDict(extra="forbid")
    family: Literal["serif", "sans", "mono", "display", "hand"]
    heading_weight: int = Field(ge=300, le=900)
    tracking_em: float = Field(ge=-0.05, le=0.4)
    case: Literal["upper", "title", "lower"]
    scale: float = Field(ge=0.6, le=1.6)


class Motion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    easing: Literal["linear", "ease-out", "ease-in-out", "spring", "step"]
    entrance: Literal["fade", "slide-up", "slide-left", "wipe", "draw", "scale", "none"]
    camera: Literal["static", "drift", "push-in", "pull-out", "handheld", "parallax"]
    transition: Literal["cut", "dissolve", "wipe", "flash", "zoom"]
    tempo: float = Field(ge=0.4, le=2.2)


class Composition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    layout: Literal["centered", "split", "grid", "full-bleed", "lower-third", "poster", "editorial"]
    density: float = Field(ge=0, le=1)
    margin: float = Field(ge=0.02, le=0.2)
    border: float = Field(ge=0, le=0.08)


class RenderHints(BaseModel):
    model_config = ConfigDict(extra="forbid")
    engines: list[str]
    layers: list[str]
    effects: list[str]
    scene_preset: str


class AudioSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mood: str
    bpm: int = Field(ge=40, le=200)
    instruments: list[str]
    mix: Literal["sparse", "warm", "dense", "percussive", "ambient"]


class Preview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: str
    subhead: str
    motif: str


class Provenance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    author: str
    license: str
    derived_from: str
    notes: str | None = None


class Style(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str
    version: int
    category: Category
    tags: list[str]
    summary: str
    best_for: list[str]
    palette: Palette
    texture: Texture
    typography: Typography
    motion: Motion
    composition: Composition
    render: RenderHints
    audio: AudioSpec
    preview: Preview
    provenance: Provenance

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


@lru_cache(maxsize=1)
def _schema() -> dict[str, Any]:
    with open(STYLE_SCHEMA, encoding="utf-8") as handle:
        return json.load(handle)


def validate_style(data: dict[str, Any]) -> Style:
    """Validate against the JSON Schema, then parse into the typed model.

    The double check is deliberate: the JSON Schema is the contract other
    renderers (JS, HyperFrames, Remotion) can read, while the pydantic model
    gives Python callers attribute access with the same constraints.
    """
    validator = Draft202012Validator(_schema())
    errors = sorted(validator.iter_errors(data), key=lambda err: list(err.path))
    if errors:
        first = errors[0]
        location = ".".join(str(part) for part in first.path) or "<root>"
        raise ValueError(f"style {data.get('id', '?')!r} invalid at {location}: {first.message}")
    return Style.model_validate(data)


def load_style_file(path: Path) -> Style:
    with open(path, encoding="utf-8") as handle:
        return validate_style(json.load(handle))

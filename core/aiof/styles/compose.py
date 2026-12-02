"""Compose compatible styles and derive custom variants.

Two operations:

* :func:`combine` merges a base style with an overlay. The base keeps the
  structure (category, motion, layout) so the result still reads as one coherent
  look; the overlay contributes palette accents, texture and type weight.
* :func:`derive` applies explicit overrides for the "make it mine" flow: brand
  colours, fonts, lighting/texture strength, motion speed.

Both return a validated :class:`Style` whose provenance records where it came
from, so a custom style never pretends to be a library original.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from .schema import Style, validate_style


def _blend_hex(a: str, b: str, amount: float = 0.5) -> str:
    ar, ag, ab = (int(a[i : i + 2], 16) for i in (1, 3, 5))
    br, bg, bb = (int(b[i : i + 2], 16) for i in (1, 3, 5))
    return "#%02X%02X%02X" % (
        round(ar + (br - ar) * amount),
        round(ag + (bg - ag) * amount),
        round(ab + (bb - ab) * amount),
    )


COMPATIBLE_CATEGORIES = {
    ("documentary", "cinematic"),
    ("cinematic", "documentary"),
    ("motion-graphics", "typography"),
    ("typography", "motion-graphics"),
    ("motion-graphics", "dataviz"),
    ("dataviz", "motion-graphics"),
    ("illustration", "painting"),
    ("painting", "illustration"),
    ("cartoon", "illustration"),
    ("illustration", "cartoon"),
    ("environment", "cartoon"),
    ("cartoon", "environment"),
    ("map", "dataviz"),
    ("dataviz", "map"),
    ("scientific", "simulation"),
    ("simulation", "scientific"),
    ("experimental", "cinematic"),
}


def compatible(base: Style, overlay: Style) -> bool:
    if base.id == overlay.id:
        return True
    if (base.category, overlay.category) in COMPATIBLE_CATEGORIES:
        return True
    return bool(set(base.render.engines) & set(overlay.render.engines)) and base.composition.layout == overlay.composition.layout


def combine(base: Style, overlay: Style, *, style_id: str, name: str) -> Style:
    """Merge two styles into a new, validated style."""
    if not compatible(base, overlay):
        raise ValueError(
            f"{base.id} ({base.category}) and {overlay.id} ({overlay.category}) are not compatible; "
            "pick styles that share a category family or layout"
        )
    data: dict[str, Any] = deepcopy(base.to_dict())
    palette = data["palette"]
    palette["accent"] = _blend_hex(base.palette.accent, overlay.palette.accent, 0.55)
    palette["highlight"] = _blend_hex(base.palette.highlight, overlay.palette.highlight, 0.35)
    data["texture"] = deepcopy(overlay.to_dict()["texture"])
    data["typography"]["heading_weight"] = max(
        base.typography.heading_weight, overlay.typography.heading_weight
    )
    data["typography"]["case"] = overlay.typography.case
    data["motion"]["tempo"] = round((base.motion.tempo + overlay.motion.tempo) / 2, 2)
    engines = [engine for engine in base.render.engines if engine in overlay.render.engines]
    data["render"]["engines"] = engines or list(base.render.engines)
    data["render"]["effects"] = sorted(set(base.render.effects) | set(overlay.render.effects))
    data["id"] = style_id
    data["name"] = name
    data["preview"]["headline"] = name
    data["preview"]["subhead"] = f"{base.name} with {overlay.name}"
    data["provenance"] = {
        "author": "All in One Film",
        "license": "AGPL-3.0-or-later",
        "derived_from": f"compose:{base.id}+{overlay.id}",
        "notes": "Combination of two library styles via core.aiof.styles.compose.combine.",
    }
    return validate_style(data)


ALLOWED_OVERRIDES = {
    "primary",
    "accent",
    "highlight",
    "background",
    "ink",
    "family",
    "heading_weight",
    "case",
    "tracking_em",
    "scale",
    "texture_kind",
    "texture_strength",
    "blur_px",
    "vignette",
    "tempo",
    "camera",
    "transition",
    "layout",
    "border",
}


def derive(style: Style, *, style_id: str, name: str, overrides: dict[str, Any]) -> Style:
    """Create a custom variant with explicit, validated overrides."""
    unknown = set(overrides) - ALLOWED_OVERRIDES
    if unknown:
        raise ValueError(f"unsupported style overrides: {', '.join(sorted(unknown))}")
    data = deepcopy(style.to_dict())
    data["id"] = style_id
    data["name"] = name
    data["preview"]["headline"] = name

    for key in ("primary", "accent", "highlight", "background", "ink"):
        if key in overrides:
            data["palette"][key] = overrides[key]
    for key in ("family", "heading_weight", "case", "tracking_em", "scale"):
        if key in overrides:
            data["typography"][key] = overrides[key]
    if "texture_kind" in overrides:
        data["texture"]["kind"] = overrides["texture_kind"]
    for key in ("texture_strength", "blur_px", "vignette"):
        if key in overrides:
            data["texture"][key] = overrides[key]
    for key in ("tempo", "camera", "transition"):
        if key in overrides:
            data["motion"][key] = overrides[key]
    if "layout" in overrides:
        data["composition"]["layout"] = overrides["layout"]
    if "border" in overrides:
        data["composition"]["border"] = overrides["border"]

    data["provenance"] = {
        "author": "All in One Film",
        "license": "AGPL-3.0-or-later",
        "derived_from": f"derive:{style.id}",
        "notes": "Custom variant; see overrides in the style file.",
    }
    return validate_style(data)

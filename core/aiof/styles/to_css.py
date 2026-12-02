"""Bridge a style definition to CSS custom properties and JS tokens.

Any renderer that speaks CSS (HyperFrames, the Remotion composer, a plain HTML
page) can consume a style without importing Python. The token names are the
contract:

    --aiof-bg, --aiof-ink, --aiof-primary, --aiof-accent, --aiof-highlight,
    --aiof-muted, --aiof-font, --aiof-weight, --aiof-tracking, --aiof-scale,
    --aiof-tempo, --aiof-transition, --aiof-border, --aiof-margin

alongside a JSON token object for non-CSS consumers.
"""

from __future__ import annotations

import json
from typing import Any

from .schema import Style

FONT_STACKS = {
    "serif": 'Georgia, "Times New Roman", "Noto Serif", serif',
    "sans": '"Segoe UI", Inter, system-ui, "Helvetica Neue", Arial, sans-serif',
    "mono": '"Cascadia Mono", Consolas, "JetBrains Mono", ui-monospace, monospace',
    "display": 'Impact, "Arial Black", "Helvetica Neue", sans-serif',
    "hand": '"Segoe Print", "Comic Sans MS", "Bradley Hand", cursive',
}


def tokens(style: Style) -> dict[str, Any]:
    palette = style.palette
    typography = style.typography
    return {
        "id": style.id,
        "name": style.name,
        "category": style.category,
        "colors": {
            "background": palette.background,
            "ink": palette.ink,
            "primary": palette.primary,
            "accent": palette.accent,
            "highlight": palette.highlight,
            "muted": palette.muted,
        },
        "type": {
            "family": typography.family,
            "font_stack": FONT_STACKS[typography.family],
            "weight": typography.heading_weight,
            "tracking_em": typography.tracking_em,
            "case": typography.case,
            "scale": typography.scale,
        },
        "motion": style.motion.model_dump(),
        "composition": style.composition.model_dump(),
        "texture": style.texture.model_dump(),
        "audio": style.audio.model_dump(),
        "effects": list(style.render.effects),
    }


def css_variables(style: Style, *, selector: str = ":root") -> str:
    token = tokens(style)
    colors = token["colors"]
    type_ = token["type"]
    motion = token["motion"]
    comp = token["composition"]
    texture = token["texture"]
    lines = [
        f"{selector} {{",
        f"  --aiof-bg: {colors['background']};",
        f"  --aiof-ink: {colors['ink']};",
        f"  --aiof-primary: {colors['primary']};",
        f"  --aiof-accent: {colors['accent']};",
        f"  --aiof-highlight: {colors['highlight']};",
        f"  --aiof-muted: {colors['muted']};",
        f"  --aiof-font: {type_['font_stack']};",
        f"  --aiof-weight: {type_['weight']};",
        f"  --aiof-tracking: {type_['tracking_em']}em;",
        f"  --aiof-scale: {type_['scale']};",
        f"  --aiof-tempo: {motion['tempo']};",
        f"  --aiof-easing: {motion['easing']};",
        f"  --aiof-transition: {motion['transition']};",
        f"  --aiof-camera: {motion['camera']};",
        f"  --aiof-margin: {comp['margin']}%;",
        f"  --aiof-border: {comp['border']};",
        f"  --aiof-grain: {texture['strength']};",
        f"  --aiof-vignette: {texture['vignette']};",
        "}",
    ]
    return "\n".join(lines)


def css_document(style: Style) -> str:
    return f"/* All in One Film style: {style.name} ({style.id}) */\n" + css_variables(style)


def json_tokens(style: Style) -> str:
    return json.dumps(tokens(style), indent=2, ensure_ascii=False)

"""Reproducible style previews.

A preview is not a stock image: it is drawn from the style's own palette,
texture, motif, typography and composition every time it is requested. If a
style renders here without error, its definition is executable by the
procedural renderer; the same functions draw video frames.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterable

from PIL import Image

from ..paths import STYLE_PREVIEW_DIR
from ..render.paint import (
    apply_texture,
    bloom,
    draw_motif,
    draw_text_block,
    gradient,
    luminance,
    mix,
    radial_glow,
)
from ..styles.schema import Style

PREVIEW_SIZE = (960, 540)
SIGNATURE_SIZE = 32


def _seed(style: Style) -> int:
    digest = hashlib.sha256(style.id.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def _hex(value: tuple[int, int, int] | str) -> str:
    if isinstance(value, str):
        return value
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(channel)))) for channel in value)


def _base(style: Style, size: tuple[int, int]) -> Image.Image:
    """Background: the palette's own light, not a grey wash."""
    palette = style.palette
    light = luminance(palette.background) > 0.55
    accent_lum = luminance(palette.accent)
    if light:
        image = gradient(size, palette.background, _hex(mix(palette.background, "#000000", 0.07)), angle=90)
        if 0.12 < accent_lum < 0.85:
            glow = radial_glow(size, (0.72, 0.26), 0.62, palette.accent, 0.35)
            image = Image.blend(image, glow, 0.18)
    else:
        top = _hex(mix(palette.background, "#000000", 0.35))
        bottom = _hex(mix(palette.background, palette.primary, 0.22))
        image = gradient(size, top, bottom, angle=90)
        if 0.12 < accent_lum < 0.95:
            glow = radial_glow(size, (0.66, 0.32), 0.72, palette.accent, 0.5)
            image = Image.blend(image, glow, 0.28)
    return image


def render_preview(
    style: Style,
    *,
    size: tuple[int, int] = PREVIEW_SIZE,
    headline: str | None = None,
    subhead: str | None = None,
    progress: float = 1.0,
) -> Image.Image:
    """Draw one style preview frame at ``size``."""
    seed = _seed(style)
    width, height = size
    image = _base(style, size)

    motif_layer = draw_motif(image, style, progress=progress, seed=seed, alpha=0.9)
    image = Image.blend(image, motif_layer, 0.78)

    if style.composition.border > 0:
        from PIL import ImageDraw

        inset = int(min(width, height) * style.composition.border)
        border = ImageDraw.Draw(image)
        border.rectangle(
            (inset, inset, width - inset, height - inset),
            outline=style.palette.ink,
            width=max(1, min(width, height) // 260),
        )

    image = apply_texture(image, style, seed=seed)

    if "bloom" in style.render.effects or style.texture.kind == "bloom":
        image = bloom(image, 0.35, max(3.0, style.texture.blur_px or 6.0))

    headline = headline or style.preview.headline
    subhead = subhead if subhead is not None else style.preview.subhead
    meta = f"{style.category} / {style.id}"
    image = draw_text_block(image, style, headline=headline, subhead=subhead, meta=meta, progress=1.0)
    return image


def preview_path(style: Style, directory: Path | None = None) -> Path:
    root = Path(directory or STYLE_PREVIEW_DIR)
    return root / f"{style.id}.png"


def write_preview(
    style: Style,
    *,
    directory: Path | None = None,
    size: tuple[int, int] = PREVIEW_SIZE,
    overwrite: bool = False,
) -> Path:
    target = preview_path(style, directory)
    if target.is_file() and not overwrite:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    render_preview(style, size=size).save(target, "PNG", optimize=True)
    return target


def write_all_previews(
    styles: Iterable[Style],
    *,
    directory: Path | None = None,
    size: tuple[int, int] = PREVIEW_SIZE,
    overwrite: bool = False,
) -> list[Path]:
    written: list[Path] = []
    for style in styles:
        written.append(write_preview(style, directory=directory, size=size, overwrite=overwrite))
    return written


def signature(image: Image.Image, size: int = SIGNATURE_SIZE) -> "np.ndarray":
    """Downscaled RGB signature used to compare previews honestly."""
    import numpy as np

    small = image.convert("RGB").resize((size, size), Image.LANCZOS)
    return np.asarray(small, dtype=np.float32) / 255.0


def distance(a: "np.ndarray", b: "np.ndarray") -> float:
    """Mean absolute difference between two signatures, 0..1."""
    import numpy as np

    return float(np.abs(a - b).mean())


def is_flat(image: Image.Image) -> float:
    """Standard deviation of luminance; near zero means a blank frame.

    A genuinely blank frame (solid white or black) has std below ~1. Light
    backgrounds with subtle texture measure much higher, so the threshold the
    caller applies must account for style lightness — see the build script.
    """
    import numpy as np

    array = np.asarray(image.convert("L").resize((64, 64), Image.LANCZOS), dtype=np.float32)
    return float(array.std())


def nearly_blank(image: Image.Image, *, threshold: float = 2.0) -> bool:
    """True only when the frame is genuinely uniform (no texture, text, motif)."""
    return is_flat(image) < threshold

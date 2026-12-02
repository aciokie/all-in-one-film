"""Deterministic painting primitives shared by previews and rendered frames.

Everything here is CPU-only Pillow/NumPy. A style's palette, texture, motif and
typography are turned into pixels by these functions, which is what makes the
style files executable rather than decorative.
"""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

if TYPE_CHECKING:  # avoids styles -> preview -> paint -> styles import cycles
    from ..styles.schema import Style

# --------------------------------------------------------------------------
# Colour
# --------------------------------------------------------------------------


def rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def rgba(value: str, alpha: int = 255) -> tuple[int, int, int, int]:
    return (*rgb(value), alpha)


def mix(a: str | tuple[int, int, int], b: str | tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    ar, ag, ab = rgb(a) if isinstance(a, str) else a
    br, bg, bb = rgb(b) if isinstance(b, str) else b
    return (
        round(ar + (br - ar) * amount),
        round(ag + (bg - ag) * amount),
        round(ab + (bb - ab) * amount),
    )


def luminance(value: str) -> float:
    r, g, b = (channel / 255 for channel in rgb(value))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


# --------------------------------------------------------------------------
# Fonts
# --------------------------------------------------------------------------

FONT_CANDIDATES: dict[str, list[str]] = {
    "serif": [
        "C:/Windows/Fonts/georgia.ttf",
        "C:/Windows/Fonts/constan.ttf",
        "C:/Windows/Fonts/times.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/System/Library/Fonts/Supplemental/Georgia.ttf",
        "styles/fonts/NotoSerif-Regular.ttf",
    ],
    "sans": [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "styles/fonts/Inter-Regular.ttf",
    ],
    "mono": [
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/cour.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/System/Library/Fonts/Supplemental/Courier New.ttf",
        "styles/fonts/JetBrainsMono-Regular.ttf",
    ],
    "display": [
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/ariblk.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Impact.ttf",
    ],
    "hand": [
        "C:/Windows/Fonts/segoepr.ttf",
        "C:/Windows/Fonts/comic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Chalkboard.ttc",
    ],
}

_FONT_CACHE: dict[tuple[str, int, bool], ImageFont.FreeTypeFont] = {}


def font(family: str, size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont:
    key = (family, size, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    chosen: Path | None = None
    for candidate in FONT_CANDIDATES.get(family, FONT_CANDIDATES["sans"]):
        path = Path(candidate)
        if path.is_file():
            chosen = path
            break
    if bold:
        bold_map = {
            "C:/Windows/Fonts/segoeui.ttf": "C:/Windows/Fonts/seguisb.ttf",
            "C:/Windows/Fonts/georgia.ttf": "C:/Windows/Fonts/georgiab.ttf",
            "C:/Windows/Fonts/consola.ttf": "C:/Windows/Fonts/consolab.ttf",
            "C:/Windows/Fonts/arial.ttf": "C:/Windows/Fonts/arialbd.ttf",
        }
        bold_path = Path(bold_map.get(str(chosen), "")) if chosen else None
        if bold_path and bold_path.is_file():
            chosen = bold_path
    if chosen:
        loaded = ImageFont.truetype(str(chosen), max(6, int(size)))
    else:  # pragma: no cover - only when no system font exists
        loaded = ImageFont.load_default(max(6, int(size)))
    _FONT_CACHE[key] = loaded
    return loaded


# --------------------------------------------------------------------------
# Backgrounds and shapes
# --------------------------------------------------------------------------


def gradient(size: tuple[int, int], top: str, bottom: str, *, angle: float = 90.0) -> Image.Image:
    width, height = size
    ys = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    xs = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    theta = math.radians(angle)
    t = np.clip(xs * math.cos(theta) + ys * math.sin(theta), 0.0, 1.0)
    top_rgb = np.array(rgb(top), dtype=np.float32)
    bottom_rgb = np.array(rgb(bottom), dtype=np.float32)
    field = top_rgb[None, None, :] * (1 - t[..., None]) + bottom_rgb[None, None, :] * t[..., None]
    return Image.fromarray(field.astype(np.uint8), "RGB")


def radial_glow(size: tuple[int, int], centre: tuple[float, float], radius: float, colour: str, strength: float = 1.0) -> Image.Image:
    width, height = size
    ys, xs = np.mgrid[0:height, 0:width]
    cx, cy = centre[0] * width, centre[1] * height
    dist = np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2) / max(1.0, radius * max(width, height))
    falloff = np.clip(1.0 - dist, 0.0, 1.0) ** 2
    layer = np.zeros((height, width, 3), dtype=np.float32)
    layer[:] = np.array(rgb(colour), dtype=np.float32)
    alpha = (falloff * strength * 255).astype(np.uint8)
    glow = Image.fromarray(layer.astype(np.uint8), "RGB")
    mask = Image.fromarray(alpha, "L")
    return Image.composite(glow, Image.new("RGB", size, (0, 0, 0)), mask)


def blend(base: Image.Image, layer: Image.Image, opacity: float = 1.0) -> Image.Image:
    if opacity >= 1.0:
        return base
    return Image.blend(base, layer, max(0.0, min(1.0, opacity)))


def rounded(draw: ImageDraw.ImageDraw, box: tuple[float, float, float, float], radius: float, fill=None, outline=None, width: int = 1) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


# --------------------------------------------------------------------------
# Texture
# --------------------------------------------------------------------------


def _noise(width: int, height: int, seed: int, scale: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if scale <= 1.05:
        return rng.standard_normal((height, width)).astype(np.float32)
    coarse = rng.standard_normal((max(2, int(height / scale)), max(2, int(width / scale)))).astype(np.float32)
    img = Image.fromarray(((coarse * 0.5 + 0.5) * 255).clip(0, 255).astype(np.uint8), "L")
    return (np.asarray(img.resize((width, height), Image.BICUBIC), dtype=np.float32) / 255.0 - 0.5) * 2.0


def apply_texture(image: Image.Image, style: Style, *, seed: int = 0, t: float = 0.0) -> Image.Image:
    spec = style.texture
    if spec.kind == "none" or spec.strength <= 0.001:
        return _vignette(image, spec.vignette)

    width, height = image.size
    strength = spec.strength
    noise = _noise(width, height, seed, spec.scale)
    arr = np.asarray(image, dtype=np.float32)
    out = arr

    if spec.kind in ("grain", "noise"):
        amount = 10 + 26 * strength
        out = arr + noise[..., None] * amount
    elif spec.kind in ("paper", "canvas"):
        weave = np.sin(np.linspace(0, math.pi * height / max(1.0, spec.scale * 3), height))[:, None]
        out = arr * (1.0 - 0.06 * strength) + arr * weave[..., None] * 0.06 * strength
        out = out + noise[..., None] * (6 + 14 * strength)
        out = out * np.array([1.02, 1.0, 0.965], dtype=np.float32)
    elif spec.kind == "grid":
        step = max(4, int(min(width, height) * 0.045 * spec.scale))
        lines = np.zeros((height, width), dtype=np.float32)
        lines[::step, :] = 1.0
        lines[:, ::step] = 1.0
        grid_colour = np.array(rgb(style.palette.primary), dtype=np.float32)
        out = arr * (1 - 0.18 * strength * lines[..., None]) + grid_colour * (0.18 * strength * lines[..., None])
        out = out + noise[..., None] * 4 * strength
    elif spec.kind == "halftone":
        cell = max(3, int(3 + 5 * spec.scale))
        ys, xs = np.mgrid[0:height, 0:width]
        dots = (np.sin(xs * math.pi / cell) * np.sin(ys * math.pi / cell)) * 0.5 + 0.5
        lum = arr.mean(axis=2, keepdims=True) / 255.0
        out = arr * (1 - 0.35 * strength) + (dots[..., None] * lum * 255.0) * (0.35 * strength)
        out = out - (1 - dots[..., None]) * 18 * strength
    elif spec.kind in ("scanline", "crt"):
        rows = (np.arange(height) % 2).astype(np.float32)[:, None, None]
        out = arr * (1 - 0.16 * strength * rows)
        if spec.kind == "crt":
            shift = max(1, int(round(spec.scale)))
            shifted = np.roll(arr, shift, axis=1)
            out = out * 0.85 + shifted * 0.15
            out[..., 0] *= 1.04
            out[..., 2] *= 0.97
    elif spec.kind in ("watercolor", "inkbleed"):
        blurred = image.filter(ImageFilter.GaussianBlur(radius=max(1.0, spec.blur_px or 2.0)))
        soft = np.asarray(blurred, dtype=np.float32)
        out = arr * (1 - 0.5 * strength) + soft * (0.5 * strength)
        out = out + noise[..., None] * 6 * strength
    elif spec.kind == "chalk":
        lum = arr.mean(axis=2, keepdims=True) / 255.0
        out = arr + np.clip(noise[..., None] * 26 * strength * (0.35 + lum), -30, 30)
    elif spec.kind == "riso":
        out = arr.copy()
        out[..., 0] = np.roll(arr[..., 0], 2, axis=1)
        out[..., 2] = np.roll(arr[..., 2], -2, axis=1)
        out = out + noise[..., None] * 8 * strength
        out = np.round(out / 32.0) * 32.0
    elif spec.kind == "dither":
        bayer = np.array(
            [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32
        ) / 16.0
        tiled = np.tile(bayer, (height // 4 + 1, width // 4 + 1))[:height, :width]
        threshold = 0.5 + (tiled - 0.5) * strength
        out = np.where(arr / 255.0 > threshold[..., None], 255.0, 0.0) * 0.55 + arr * 0.45
    elif spec.kind == "frost":
        blobs = (noise > (1.2 - strength))[..., None].astype(np.float32)
        out = arr + blobs * 40 * strength
        out = np.asarray(
            Image.fromarray(out.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)),
            dtype=np.float32,
        )
    elif spec.kind == "bloom":
        bright = Image.fromarray(np.clip(arr - 150, 0, 255).astype(np.uint8))
        blurred = np.asarray(bright.filter(ImageFilter.GaussianBlur(radius=max(2.0, spec.blur_px or 6.0))), dtype=np.float32)
        out = arr + blurred * (0.9 * strength)

    image = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
    return _vignette(image, spec.vignette)


def _vignette(image: Image.Image, strength: float) -> Image.Image:
    if strength <= 0.001:
        return image
    width, height = image.size
    ys, xs = np.mgrid[0:height, 0:width]
    nx = (xs / max(1, width - 1)) * 2 - 1
    ny = (ys / max(1, height - 1)) * 2 - 1
    radius = np.sqrt(nx**2 + ny**2) / math.sqrt(2)
    mask = np.clip(1.0 - strength * (radius**2.2), 0.0, 1.0)[..., None]
    arr = np.asarray(image, dtype=np.float32) * mask
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB")


def bloom(image: Image.Image, amount: float = 0.45, radius: float = 8.0) -> Image.Image:
    arr = np.asarray(image, dtype=np.float32)
    bright = Image.fromarray(np.clip(arr - 170, 0, 255).astype(np.uint8))
    glow = bright.filter(ImageFilter.GaussianBlur(radius=radius))
    out = np.asarray(image, dtype=np.float32) + np.asarray(glow, dtype=np.float32) * amount
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


# --------------------------------------------------------------------------
# Motifs
# --------------------------------------------------------------------------


def draw_motif(
    image: Image.Image,
    style: Style,
    *,
    progress: float = 1.0,
    seed: int = 7,
    alpha: float = 1.0,
) -> Image.Image:
    """Draw the style's motif layer. ``progress`` animates the drawing."""
    motif = style.preview.motif
    width, height = image.size
    palette = style.palette
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    rng = random.Random(seed)
    ink = rgba(palette.primary, int(255 * alpha))
    accent = rgba(palette.accent, int(230 * alpha))
    soft = rgba(palette.muted, int(150 * alpha))
    unit = min(width, height)
    p = max(0.0, min(1.0, progress))
    cx, cy = width * 0.5, height * 0.5

    if motif == "sun":
        radius = unit * (0.14 + 0.05 * p)
        draw.ellipse((cx - radius, cy - radius * 1.1, cx + radius, cy + radius * 0.9), fill=accent)
        for i in range(12):
            angle = i * math.pi / 6
            r1, r2 = radius * 1.25, radius * (1.35 + 0.3 * p)
            draw.line(
                (cx + math.cos(angle) * r1, cy + math.sin(angle) * r1, cx + math.cos(angle) * r2, cy + math.sin(angle) * r2),
                fill=soft,
                width=max(1, unit // 220),
            )
    elif motif == "rings":
        for i in range(5):
            radius = unit * (0.08 + i * 0.075) * (0.6 + 0.4 * p)
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=ink if i % 2 == 0 else accent, width=max(2, unit // 180))
    elif motif == "horizon":
        draw.rectangle((0, height * 0.62, width, height), fill=rgba(palette.muted, int(120 * alpha)))
        draw.line((0, height * 0.62, width, height * 0.62), fill=accent, width=max(2, unit // 200))
        draw.ellipse((width * 0.62, height * 0.42, width * 0.62 + unit * 0.16, height * 0.42 + unit * 0.16), fill=accent)
    elif motif == "waves":
        for row in range(5):
            points = []
            for x in range(0, width + 8, 8):
                y = height * (0.42 + row * 0.09) + math.sin((x / width) * math.pi * 4 + row + p * 3) * unit * 0.03
                points.append((x, y))
            draw.line(points, fill=ink if row % 2 == 0 else accent, width=max(2, unit // 220))
    elif motif == "grid":
        step = unit * 0.09
        for x in np.arange(width * 0.5 - step * 4, width * 0.5 + step * 4, step):
            draw.line((x, height * 0.18, x, height * 0.86), fill=soft, width=1)
        for y in np.arange(height * 0.18, height * 0.87, step):
            draw.line((width * 0.12, y, width * 0.88, y), fill=soft, width=1)
        draw.rectangle(
            (width * 0.5 - step * 1.6, height * 0.4, width * 0.5 + step * 1.6 * p, height * 0.4 + step * 2.2),
            fill=accent,
        )
    elif motif == "stripes":
        count = 9
        for i in range(count):
            x = width * (0.1 + i * 0.09)
            top = height * (0.18 + 0.03 * math.sin(i + p * 4))
            draw.rectangle((x, top, x + unit * 0.035, height * 0.86), fill=ink if i % 3 else accent)
    elif motif == "peaks":
        base = height * 0.82
        pts = [(0, base)]
        for i in range(1, 6):
            x = width * (0.08 + i * 0.16)
            peak = base - unit * (0.12 + 0.1 * ((i * 37) % 5) / 5) * (0.7 + 0.3 * p)
            pts.append((x, peak))
            pts.append((x + width * 0.08, base))
        pts.append((width, base))
        draw.polygon(pts, fill=rgba(palette.muted, int(200 * alpha)))
        draw.line(pts, fill=ink, width=max(2, unit // 220))
    elif motif == "arch":
        for i in range(3):
            inset = unit * (0.06 + i * 0.06)
            box = (width * 0.5 - unit * 0.28 + inset, height * 0.24 + inset, width * 0.5 + unit * 0.28 - inset, height * 0.9)
            draw.arc(box, start=180, end=360, fill=accent if i % 2 else ink, width=max(2, unit // 180))
            draw.line((box[0], box[1] + (box[3] - box[1]) * 0.5, box[0], box[3]), fill=ink, width=max(2, unit // 220))
            draw.line((box[2], box[1] + (box[3] - box[1]) * 0.5, box[2], box[3]), fill=ink, width=max(2, unit // 220))
    elif motif == "rays":
        origin = (width * 0.5, height * 0.78)
        for i in range(14):
            angle = -math.pi + i * math.pi / 13
            length = unit * (0.35 + 0.15 * ((i * 17) % 4) / 4) * p
            draw.line(
                (origin[0], origin[1], origin[0] + math.cos(angle) * length, origin[1] + math.sin(angle) * length),
                fill=accent if i % 3 == 0 else soft,
                width=max(1, unit // 260),
            )
    elif motif == "nodes":
        pts = []
        for i in range(9):
            angle = i * 2 * math.pi / 9 + p * 0.6
            radius = unit * (0.18 + 0.1 * ((i * 13) % 3) / 3)
            pts.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
        for i, point in enumerate(pts):
            draw.line((point[0], point[1], pts[(i + 1) % len(pts)][0], pts[(i + 1) % len(pts)][1]), fill=soft, width=1)
            draw.ellipse((point[0] - unit * 0.016, point[1] - unit * 0.016, point[0] + unit * 0.016, point[1] + unit * 0.016), fill=accent if i % 2 else ink)
    elif motif == "orbit":
        for i in range(3):
            radius = unit * (0.16 + i * 0.08)
            draw.ellipse((cx - radius, cy - radius * 0.62, cx + radius, cy + radius * 0.62), outline=soft, width=max(1, unit // 240))
        angle = p * math.pi * 2
        px, py = cx + math.cos(angle) * unit * 0.24, cy + math.sin(angle) * unit * 0.15
        draw.ellipse((px - unit * 0.03, py - unit * 0.03, px + unit * 0.03, py + unit * 0.03), fill=accent)
        draw.ellipse((cx - unit * 0.05, cy - unit * 0.05, cx + unit * 0.05, cy + unit * 0.05), fill=ink)
    elif motif == "blocks":
        for i in range(6):
            size = unit * (0.12 + 0.03 * ((i * 7) % 3))
            x = width * (0.16 + (i % 3) * 0.23)
            y = height * (0.28 + (i // 3) * 0.26)
            draw.rectangle((x, y, x + size * p, y + size * 0.8 * p), fill=accent if i % 2 else ink)
    elif motif == "spiral":
        points = []
        turns = 4
        for step in range(int(140 * p) + 2):
            angle = step / 140 * turns * 2 * math.pi
            radius = unit * 0.03 + unit * 0.23 * (step / 140)
            points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
        draw.line(points, fill=ink, width=max(2, unit // 200))
    elif motif == "dunes":
        for i in range(4):
            y = height * (0.5 + i * 0.1)
            pts = [(0, y)]
            for x in range(0, width + 10, 12):
                pts.append((x, y + math.sin(x / width * math.pi * 2 + i) * unit * 0.035))
            pts.append((width, height))
            pts.append((0, height))
            draw.polygon(pts, fill=rgba(palette.muted if i % 2 else palette.accent, 90))
    elif motif == "skyline":
        x = 0
        rng2 = random.Random(seed + 3)
        while x < width:
            bw = unit * rng2.uniform(0.05, 0.12)
            bh = unit * rng2.uniform(0.12, 0.42) * (0.75 + 0.25 * p)
            draw.rectangle((x, height * 0.88 - bh, x + bw, height * 0.88), fill=rgba(palette.primary if rng2.random() > 0.4 else palette.muted, 210))
            for wy in range(int(bh // (unit * 0.06))):
                for wx in range(max(1, int(bw // (unit * 0.04)))):
                    if rng2.random() > 0.55:
                        draw.rectangle(
                            (x + wx * unit * 0.04 + unit * 0.01, height * 0.88 - bh + wy * unit * 0.06 + unit * 0.02,
                             x + wx * unit * 0.04 + unit * 0.028, height * 0.88 - bh + wy * unit * 0.06 + unit * 0.042),
                            fill=rgba(palette.highlight, 220),
                        )
            x += bw + unit * 0.012
    elif motif == "contour":
        for i in range(7):
            pts = []
            for x in range(0, width + 16, 16):
                y = height * (0.25 + i * 0.075) + math.sin(x / width * math.pi * 2.4 + i * 0.7) * unit * 0.05
                pts.append((x, y))
            draw.line(pts, fill=rgba(palette.primary if i % 2 else palette.accent, 190), width=max(1, unit // 240))
    elif motif == "scatter":
        rng2 = random.Random(seed + 11)
        for _ in range(int(220 * p) + 10):
            x, y = rng2.random() * width, rng2.random() * height
            r = unit * rng2.uniform(0.004, 0.013)
            colour = accent if abs(x - width * 0.62) < unit * 0.14 and abs(y - height * 0.44) < unit * 0.14 else soft
            draw.ellipse((x - r, y - r, x + r, y + r), fill=colour)
    elif motif == "flow":
        rng2 = random.Random(seed + 5)
        for _ in range(46):
            x, y = rng2.random() * width, rng2.random() * height
            pts = [(x, y)]
            for _step in range(int(14 * p) + 2):
                angle = math.sin(x / width * 5.0) * math.pi + math.cos(y / height * 4.0) * 0.8
                x += math.cos(angle) * unit * 0.035
                y += math.sin(angle) * unit * 0.035
                pts.append((x, y))
            draw.line(pts, fill=accent if rng2.random() > 0.7 else soft, width=1)
    elif motif == "cells":
        rng2 = random.Random(seed + 9)
        for _ in range(16):
            x, y = rng2.random() * width, rng2.random() * height
            r = unit * rng2.uniform(0.035, 0.09) * (0.6 + 0.4 * p)
            draw.ellipse((x - r, y - r, x + r, y + r), outline=ink, width=max(1, unit // 240), fill=rgba(palette.accent, 40))
            draw.ellipse((x - r * 0.3, y - r * 0.3, x + r * 0.3, y + r * 0.3), fill=accent)
    elif motif == "stars":
        rng2 = random.Random(seed + 13)
        for _ in range(int(90 * p) + 8):
            x, y = rng2.random() * width, rng2.random() * height * 0.8
            r = unit * rng2.uniform(0.002, 0.007)
            draw.ellipse((x - r, y - r, x + r, y + r), fill=rgba(palette.highlight, 230))
        draw.line((width * 0.1, height * 0.7, width * 0.7, height * 0.32), fill=soft, width=1)
    elif motif == "circuit":
        step = unit * 0.11
        for i in range(4):
            y = height * (0.3 + i * 0.13)
            draw.line((width * 0.08, y, width * (0.08 + 0.2 * p + i * 0.15), y), fill=ink, width=max(2, unit // 220))
            draw.line((width * (0.08 + 0.2 * p + i * 0.15), y, width * (0.2 + 0.2 * p + i * 0.15), y - step * 0.6), fill=ink, width=max(2, unit // 220))
            draw.ellipse((width * (0.2 + 0.2 * p + i * 0.15) - step * 0.08, y - step * 0.68, width * (0.2 + 0.2 * p + i * 0.15) + step * 0.08, y - step * 0.52), fill=accent)
    elif motif == "blueprint":
        step = unit * 0.07
        for x in np.arange(0, width, step):
            draw.line((x, 0, x, height), fill=rgba(palette.primary, 70), width=1)
        for y in np.arange(0, height, step):
            draw.line((0, y, width, y), fill=rgba(palette.primary, 70), width=1)
        draw.rectangle((width * 0.2, height * 0.28, width * (0.2 + 0.55 * p), height * 0.72), outline=rgba(palette.ink, 220), width=max(2, unit // 200))
        draw.line((width * 0.2, height * 0.72, width * 0.2 + 0.55 * width * p, height * 0.28), fill=rgba(palette.ink, 160), width=1)
    elif motif == "hatch":
        spacing = max(4, int(unit * 0.018))
        for i in range(-height, width, spacing):
            draw.line((i, height, i + height, 0), fill=rgba(palette.primary, 90), width=1)
    elif motif == "dots":
        step = max(6, int(unit * 0.045))
        for y in range(0, height, step):
            for x in range(0, width, step):
                r = step * 0.16 * (0.5 + 0.5 * p)
                draw.ellipse((x - r, y - r, x + r, y + r), fill=rgba(palette.accent, 120))
    elif motif == "ladder":
        for i in range(4):
            x = width * (0.25 + i * 0.16)
            draw.line((x, height * 0.2, x, height * 0.85), fill=ink, width=max(2, unit // 220))
        for i in range(7):
            y = height * (0.24 + i * 0.09)
            draw.line((width * 0.25, y, width * 0.73, y), fill=rgba(palette.primary, 170), width=max(1, unit // 260))
    elif motif == "stairs":
        for i in range(6):
            w = unit * (0.09 + i * 0.05) * p
            h = unit * 0.07
            x = width * 0.28 + i * unit * 0.05
            y = height * 0.78 - i * h
            draw.rectangle((x, y, x + w, y + h), fill=accent if i % 2 else ink)
    elif motif == "window":
        draw.rectangle((width * 0.34, height * 0.2, width * 0.66, height * 0.8), outline=ink, width=max(2, unit // 200))
        draw.line((width * 0.5, height * 0.2, width * 0.5, height * 0.8), fill=soft, width=max(2, unit // 220))
        draw.line((width * 0.34, height * 0.5, width * 0.66, height * 0.5), fill=soft, width=max(2, unit // 220))
        draw.ellipse((width * 0.56, height * 0.24, width * 0.56 + unit * 0.1, height * 0.24 + unit * 0.1), fill=rgba(palette.accent, 120))
    elif motif == "tunnel":
        half_w = unit * 0.36
        half_h = unit * 0.34
        for i in range(9):
            inset = i * unit * 0.055
            if inset >= min(half_w, half_h):
                break
            draw.rectangle(
                (width * 0.5 - half_w + inset, height * 0.5 - half_h + inset,
                 width * 0.5 + half_w - inset, height * 0.5 + half_h - inset),
                outline=rgba(palette.primary if i % 2 else palette.accent, 170),
                width=max(1, unit // 260),
            )
    elif motif == "bloom":
        for i in range(7):
            angle = i * math.pi / 7
            r = unit * 0.26 * p
            draw.ellipse((cx + math.cos(angle) * r - unit * 0.08, cy + math.sin(angle) * r - unit * 0.08,
                          cx + math.cos(angle) * r + unit * 0.08, cy + math.sin(angle) * r + unit * 0.08),
                         fill=rgba(palette.accent if i % 2 else palette.primary, 150))
    elif motif == "ripple":
        for i in range(7):
            radius = unit * (0.06 + i * 0.05) * p
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=rgba(palette.accent, 200), width=max(1, unit // 260))
    elif motif == "constellation":
        rng2 = random.Random(seed + 17)
        pts = [(rng2.random() * width, rng2.random() * height) for _ in range(10)]
        for i, (x, y) in enumerate(pts[:-1]):
            nx, ny = pts[i + 1]
            draw.line((x, y, nx, ny), fill=rgba(palette.muted, 120), width=1)
        for x, y in pts:
            r = unit * 0.008
            draw.ellipse((x - r, y - r, x + r, y + r), fill=rgba(palette.highlight, 240))
    elif motif == "rain":
        rng2 = random.Random(seed + 21)
        for _ in range(int(120 * p) + 10):
            x, y = rng2.random() * width, rng2.random() * height
            length = unit * rng2.uniform(0.02, 0.06)
            draw.line((x, y, x - length * 0.35, y + length), fill=rgba(palette.highlight, 120), width=1)
    elif motif == "typeonly":
        pass  # the typography layer carries this style
    else:  # unknown motif: a restrained geometric mark, never an empty frame
        draw.ellipse((cx - unit * 0.18, cy - unit * 0.18, cx + unit * 0.18, cy + unit * 0.18), outline=ink, width=max(2, unit // 200))
        draw.line((cx - unit * 0.26, cy, cx + unit * 0.26, cy), fill=accent, width=max(2, unit // 220))

    return Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB")


# --------------------------------------------------------------------------
# Typography
# --------------------------------------------------------------------------


def _tracked_text(draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, fnt: ImageFont.FreeTypeFont, fill, tracking: float) -> None:
    x, y = xy
    for char in text:
        draw.text((x, y), char, font=fnt, fill=fill)
        x += draw.textlength(char, font=fnt) + tracking


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=fnt) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_text_block(
    image: Image.Image,
    style: Style,
    *,
    headline: str,
    subhead: str = "",
    meta: str = "",
    progress: float = 1.0,
) -> Image.Image:
    """Lay out the style's type according to its composition rules.

    A soft plate in the background colour sits behind the words whenever the
    motif would otherwise run through them. That is both a legibility rule and a
    design device the styles rely on (lower-thirds, poster titles).
    """
    width, height = image.size
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    typo = style.typography
    layout = style.composition.layout
    margin = style.composition.margin
    unit = min(width, height)

    headline = headline.upper() if typo.case == "upper" else headline
    if typo.case == "lower":
        headline = headline.lower()

    size = int(unit * 0.085 * typo.scale)
    if layout in ("poster", "full-bleed"):
        size = int(unit * 0.115 * typo.scale)
    if layout == "lower-third":
        size = int(unit * 0.055 * typo.scale)
    if layout == "centered":
        size = int(unit * 0.1 * typo.scale)

    left = width * margin
    right = width * (1 - margin)
    max_width = right - left

    # Shrink until the headline fits in at most three lines.
    for _ in range(14):
        fnt = font(typo.family, size, bold=typo.heading_weight >= 600)
        lines = wrap(draw, headline, fnt, max_width)
        if len(lines) <= 3 or size <= int(unit * 0.03):
            break
        size = int(size * 0.92)

    sub_size = max(10, int(unit * 0.026 * typo.scale))
    sub_fnt = font(typo.family, sub_size, bold=False)
    meta_fnt = font("mono", max(8, int(unit * 0.017)), bold=False)

    ascent, descent = fnt.getmetrics()
    line_height = int((ascent + descent) * 1.08)
    block_height = max(line_height * len(lines), ascent)

    sub_lines = wrap(draw, subhead, sub_fnt, max_width * 0.82) if subhead else []
    sub_ascent, sub_descent = sub_fnt.getmetrics()
    sub_line_height = int((sub_ascent + sub_descent) * 1.25)
    sub_height = len(sub_lines[:2]) * sub_line_height + (unit * 0.02 if sub_lines else 0)

    total_height = block_height + sub_height

    if layout == "lower-third":
        top = height * 0.70
        left = width * 0.07
        right = width * 0.72
        max_width = right - left
        lines = wrap(draw, headline, fnt, max_width)
    elif layout == "editorial":
        top = height * 0.18
    elif layout == "poster":
        top = height * 0.46 - total_height * 0.5
    else:
        top = height * 0.5 - total_height * 0.58

    alpha = int(255 * max(0.0, min(1.0, progress)))

    # Measure the text mass so the plate hugs it without swallowing the frame.
    widest = 0
    for line in lines:
        box = draw.textbbox((0, 0), line, font=fnt)
        widest = max(widest, box[2] - box[0])
    for line in sub_lines[:2]:
        box = draw.textbbox((0, 0), line, font=sub_fnt)
        widest = max(widest, box[2] - box[0])

    pad_x = unit * 0.028
    pad_y = unit * 0.022
    plate = (
        left - pad_x,
        top - pad_y,
        min(width - unit * 0.01, left + widest + pad_x),
        top + total_height + pad_y,
    )
    dark_bg = luminance(style.palette.background) < 0.5
    plate_box = (
        max(0, int(plate[0])),
        max(0, int(plate[1])),
        min(width, int(plate[2])),
        min(height, int(plate[3])),
    )
    scrim_needed = layout == "lower-third"
    if plate_box[2] > plate_box[0] and plate_box[3] > plate_box[1]:
        patch = image.crop(plate_box).resize((1, 1), Image.BOX).getpixel((0, 0))
        patch_lum = (0.2126 * patch[0] + 0.7152 * patch[1] + 0.0722 * patch[2]) / 255
        scrim_needed = scrim_needed or abs(patch_lum - luminance(style.palette.ink)) < 0.34
    if scrim_needed:
        draw.rounded_rectangle(
            plate,
            radius=unit * 0.012,
            fill=rgba(style.palette.background, int(196 * progress)),
            outline=rgba(style.palette.muted, int(80 * progress)) if layout == "lower-third" else None,
            width=1,
        )

    if layout == "grid":
        draw.line(
            (left, top - unit * 0.03, min(width - margin * width, left + widest), top - unit * 0.03),
            fill=rgba(style.palette.accent, alpha),
            width=max(2, unit // 240),
        )

    ink = rgba(style.palette.ink, alpha)
    shadow = rgba(style.palette.background, int(alpha * 0.55))
    y = top
    for line in lines:
        if typo.tracking_em:
            _tracked_text(draw, (left + 2, y + 3), line, fnt, shadow, typo.tracking_em * size)
            _tracked_text(draw, (left, y), line, fnt, ink, typo.tracking_em * size)
        else:
            draw.text((left + 2, y + 3), line, font=fnt, fill=shadow)
            draw.text((left, y), line, font=fnt, fill=ink)
        y += line_height

    if sub_lines:
        y += unit * 0.02
        for line in sub_lines[:2]:
            draw.text((left + 2, y + 2), line, font=sub_fnt, fill=shadow)
            draw.text((left, y), line, font=sub_fnt, fill=rgba(style.palette.muted, int(alpha * 0.95)))
            y += sub_line_height

    if meta:
        meta_colour = rgba(style.palette.muted, int(alpha * 0.85))
        draw.text(
            (width * margin, height * (1 - margin) - unit * 0.02),
            meta.upper(),
            font=meta_fnt,
            fill=meta_colour,
        )

    # Palette rule: a small swatch strip makes the definition visible and testable.
    if layout in ("poster", "editorial", "grid", "centered", "full-bleed"):
        sw_x = width * (1 - margin) - unit * 0.23
        sw_y = height * (1 - margin) - unit * 0.02
        for index, colour in enumerate([style.palette.primary, style.palette.accent, style.palette.highlight]):
            draw.rectangle(
                (
                    sw_x + index * unit * 0.072,
                    sw_y,
                    sw_x + index * unit * 0.072 + unit * 0.056,
                    sw_y + unit * 0.015,
                ),
                fill=rgba(colour, alpha),
            )

    return Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB")
# --------------------------------------------------------------------------
# Frame helpers
# --------------------------------------------------------------------------


def ease(value: float, kind: str) -> float:
    t = max(0.0, min(1.0, value))
    if kind == "linear":
        return t
    if kind == "ease-out":
        return 1 - (1 - t) ** 3
    if kind == "ease-in-out":
        return 3 * t * t - 2 * t * t * t
    if kind == "spring":
        if t in (0.0, 1.0):
            return t
        return 1 - math.cos(t * math.pi * 1.5) * math.exp(-4 * t)
    if kind == "step":
        return math.floor(t * 6) / 6
    return t


def camera_offset(style: Style, t: float) -> tuple[float, float, float]:
    """Return (dx, dy, zoom) for the style's camera move at time t."""
    mode = style.motion.camera
    eased = ease(t, style.motion.easing)
    if mode == "push-in":
        return 0.0, 0.0, 1.0 + 0.06 * eased
    if mode == "pull-out":
        return 0.0, 0.0, 1.06 - 0.06 * eased
    if mode == "drift":
        return -0.012 * eased, 0.006 * eased, 1.0
    if mode == "parallax":
        return -0.02 * eased, 0.0, 1.0 + 0.02 * eased
    if mode == "handheld":
        return math.sin(t * 9.0) * 0.004, math.cos(t * 7.0) * 0.003, 1.0
    return 0.0, 0.0, 1.0


def apply_camera(image: Image.Image, dx: float, dy: float, zoom: float) -> Image.Image:
    if zoom == 1.0 and dx == 0.0 and dy == 0.0:
        return image
    width, height = image.size
    new_w, new_h = int(width * zoom), int(height * zoom)
    scaled = image.resize((new_w, new_h), Image.BICUBIC)
    left = int((new_w - width) / 2 + dx * width)
    top = int((new_h - height) / 2 + dy * height)
    left = max(0, min(new_w - width, left))
    top = max(0, min(new_h - height, top))
    return scaled.crop((left, top, left + width, top + height))


def contact_sheet(images: Iterable[Image.Image], columns: int, cell: tuple[int, int]) -> Image.Image:
    items = list(images)
    rows = max(1, math.ceil(len(items) / columns))
    sheet = Image.new("RGB", (cell[0] * columns, cell[1] * rows), (20, 20, 20))
    for index, item in enumerate(items):
        thumb = item.copy()
        thumb.thumbnail(cell, Image.LANCZOS)
        x = (index % columns) * cell[0] + (cell[0] - thumb.width) // 2
        y = (index // columns) * cell[1] + (cell[1] - thumb.height) // 2
        sheet.paste(thumb, (x, y))
    return sheet


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def difference_hash(image: Image.Image, size: int = 8) -> int:
    """Cheap perceptual hash used to prove previews are visually distinct."""
    small = image.convert("L").resize((size, size), Image.LANCZOS)
    pixels = list(small.getdata())
    mean = sum(pixels) / len(pixels)
    bits = 0
    for index, pixel in enumerate(pixels):
        if pixel > mean:
            bits |= 1 << index
    return bits


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def overlay_texture_noise(image: Image.Image, amount: float, seed: int) -> Image.Image:
    if amount <= 0:
        return image
    arr = np.asarray(image, dtype=np.float32)
    noise = _noise(image.width, image.height, seed, 1.0)
    return Image.fromarray((arr + noise[..., None] * amount).clip(0, 255).astype(np.uint8), "RGB")


def soft_shadow(image: Image.Image, offset: tuple[int, int] = (4, 8), blur: float = 6.0, opacity: float = 0.35) -> Image.Image:
    alpha = image.convert("RGBA").split()[-1]
    shadow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    shadow.putalpha(ImageChops.offset(alpha, offset[0], offset[1]).point(lambda v: int(v * opacity)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(shadow, image.convert("RGBA")).convert("RGB")

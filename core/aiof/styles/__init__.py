"""Style system public surface."""

from .catalog import build as build_catalog
from .gallery import build_gallery
from .preview import render_preview, write_all_previews, write_preview
from .registry import StyleMatch, StyleRegistry, slugify
from .schema import Style, validate_style

__all__ = [
    "Style",
    "StyleMatch",
    "StyleRegistry",
    "build_gallery",
    "build_catalog",
    "render_preview",
    "slugify",
    "validate_style",
    "write_all_previews",
    "write_preview",
]

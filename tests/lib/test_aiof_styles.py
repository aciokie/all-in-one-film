"""Tests for the All in One Film style system.

The style library is the single executable definition every renderer reads, so
these tests guard the contract: 99 original styles, every one valid, every one
with a reproducible preview, lookup/search/auto_select working, and combine +
derive producing valid variants.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.aiof.paths import STYLE_GALLERY_DIR, STYLE_LIBRARY_DIR, STYLE_PREVIEW_DIR
from core.aiof.render.paint import difference_hash, hamming
from core.aiof.styles import StyleRegistry, slugify
from core.aiof.styles.catalog import build as build_catalog
from core.aiof.styles.compose import combine, derive
from core.aiof.styles.preview import render_preview
from core.aiof.styles.schema import validate_style


def test_catalog_builds_ninety_nine_unique_styles() -> None:
    styles = build_catalog()
    assert len(styles) == 99
    ids = [style["id"] for style in styles]
    assert len(set(ids)) == 99, "duplicate style id"


@pytest.mark.parametrize("record", build_catalog())
def test_every_style_validates_against_schema(record: dict) -> None:
    validate_style(record)


def test_library_files_written_for_every_style() -> None:
    for record in build_catalog():
        path = STYLE_LIBRARY_DIR / record["id"] / "style.json"
        assert path.is_file(), f"missing library file {path}"
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        assert data["id"] == record["id"]


def test_previews_exist_for_every_style() -> None:
    for record in build_catalog():
        path = STYLE_PREVIEW_DIR / f'{record["id"]}.png'
        assert path.is_file(), f"missing preview {path}"


def test_previews_are_visually_distinct() -> None:
    """No two previews may be near-identical (an empty/placeholder style)."""
    import numpy as np

    from core.aiof.styles.preview import signature

    signatures: dict[str, np.ndarray] = {}
    for record in build_catalog():
        image = render_preview(
            validate_style(record),
            size=(480, 270),
        )
        signatures[record["id"]] = signature(image)

    ids = sorted(signatures)
    violations = []

    for i, left in enumerate(ids):
        for right in ids[i + 1 :]:
            diff = float(np.abs(signatures[left] - signatures[right]).mean())
            if diff < 0.01:
                violations.append((left, right, round(diff, 4)))
    assert not violations, f"previews too similar: {violations[:10]}"


def test_registry_loads_all_styles() -> None:
    registry = StyleRegistry(include_user=False)
    assert len(registry) == 99
    assert registry.errors == []
    assert registry.get("swiss-grid").name == "Swiss Grid"


def test_registry_lookup_by_name() -> None:
    registry = StyleRegistry(include_user=False)
    assert registry.get("Swiss Grid").id == "swiss-grid"


def test_registry_unknown_style_raises() -> None:
    registry = StyleRegistry(include_user=False)
    with pytest.raises(KeyError):
        registry.get("definitely-not-a-style")


def test_registry_search_returns_matches() -> None:
    registry = StyleRegistry(include_user=False)
    results = registry.search("cartoon")
    assert results
    assert any(s.id == "bean-town" for s in results)
    results = registry.search("qwertyuiop asdfghjkl zxcvbnm")
    assert results == []


def test_registry_auto_select_picks_plausible_styles() -> None:
    registry = StyleRegistry(include_user=False)
    matches = registry.auto_select("a 1930s cartoon with rubber-hose limbs dancing on a beat")
    assert matches
    top = matches[0].style
    assert top.category == "cartoon"
    assert any("cartoon" in m.reasons[0] or "cartoon" in " ".join(m.reasons) for m in matches[:3])


def test_registry_stats() -> None:
    registry = StyleRegistry(include_user=False)
    stats = registry.stats()
    assert stats["total"] == 99
    assert stats["categories"]
    assert stats["custom"] == 0


def test_slugify() -> None:
    assert slugify("Bean Town") == "bean-town"
    assert slugify("  SwiSS   GRID!  ") == "swiss-grid"


def test_combine_produces_valid_variant() -> None:
    registry = StyleRegistry(include_user=False)
    base = registry.get("swiss-grid")
    overlay = registry.get("bauhaus-blocks")
    variant = combine(base, overlay, style_id="swiss-bauhaus", name="Swiss Bauhaus")
    assert variant.id == "swiss-bauhaus"
    assert variant.name == "Swiss Bauhaus"
    validate_style(variant.to_dict())
    assert variant.provenance.derived_from == "compose:swiss-grid+bauhaus-blocks"


def test_combine_rejects_incompatible() -> None:
    registry = StyleRegistry(include_user=False)
    base = registry.get("swiss-grid")
    overlay = registry.get("bean-town")
    with pytest.raises(ValueError):
        combine(base, overlay, style_id="x", name="X")


def test_derive_produces_valid_variant() -> None:
    registry = StyleRegistry(include_user=False)
    base = registry.get("swiss-grid")
    variant = derive(
        base,
        style_id="swiss-midnight",
        name="Swiss Midnight",
        overrides={"primary": "#1A1A2E", "accent": "#4ECDC4", "tempo": 1.1},
    )
    assert variant.id == "swiss-midnight"
    assert variant.palette.primary == "#1A1A2E"
    assert variant.palette.accent == "#4ECDC4"
    assert variant.motion.tempo == 1.1
    validate_style(variant.to_dict())
    assert variant.provenance.derived_from == "derive:swiss-grid"


def test_derive_rejects_unknown_override() -> None:
    registry = StyleRegistry(include_user=False)
    base = registry.get("swiss-grid")
    with pytest.raises(ValueError):
        derive(base, style_id="x", name="X", overrides={"nonexistent": 1})


def test_categories_cover_required_range() -> None:
    registry = StyleRegistry(include_user=False)
    cats = registry.categories()
    expected = {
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
    }
    assert set(cats) == expected


def test_gallery_and_index_exist() -> None:
    assert (STYLE_GALLERY_DIR / "index.html").is_file()
    assert (STYLE_LIBRARY_DIR.parent / "index.json").is_file()


def test_difference_hash_detects_change() -> None:
    from PIL import Image

    a = Image.new("RGB", (16, 16), (255, 0, 0))
    # right half blue, left half red: clearly different spatial pattern
    b = Image.new("RGB", (16, 16))
    for x in range(16):
        for y in range(16):
            b.putpixel((x, y), (255, 0, 0) if x < 8 else (0, 0, 255))
    ha = difference_hash(a)
    hb = difference_hash(b)
    assert hamming(ha, hb) > 0

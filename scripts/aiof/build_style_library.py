"""Build the All in One Film style library from its authoring catalog.

Run from the repository root:

    .venv\\Scripts\\python.exe -m scripts.aiof.build_style_library

It performs four steps, and fails loudly if any of them is incomplete:

1. validate every style record against ``styles/schema/style.schema.json``,
2. write one ``styles/library/<id>/style.json`` per style,
3. render one reproducible 960x540 preview per style into ``styles/previews``,
4. rebuild ``styles/gallery/index.html`` and ``styles/index.json``.

Nothing is deleted: existing files are overwritten only for ids in the catalog,
and unknown files inside the library are left alone (a user style is never
touched).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from core.aiof.paths import STYLE_GALLERY_DIR, STYLE_LIBRARY_DIR, STYLE_PREVIEW_DIR, repo_relative
from core.aiof.styles.catalog import build as build_catalog
from core.aiof.styles.catalog import categories as catalog_categories
from core.aiof.styles.gallery import build_gallery, write_index
from core.aiof.styles.preview import (
    PREVIEW_SIZE,
    distance as preview_distance,
    nearly_blank,
    render_preview,
    signature as preview_signature,
)
from core.aiof.styles.schema import validate_style


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-previews", action="store_true", help="skip rendering previews")
    parser.add_argument("--preview-width", type=int, default=PREVIEW_SIZE[0])
    parser.add_argument("--preview-height", type=int, default=PREVIEW_SIZE[1])
    parser.add_argument("--require-distinct", action="store_true", default=True)
    parser.add_argument(
        "--distinct-threshold",
        type=float,
        default=0.035,
        help="minimum mean absolute RGB difference between any two previews (0..1)",
    )
    args = parser.parse_args(argv)

    records = build_catalog()
    print(f"catalog: {len(records)} style records")

    # 1. validate
    styles = []
    errors: list[str] = []
    for record in records:
        try:
            styles.append(validate_style(record))
        except Exception as exc:  # noqa: BLE001 - reported, not swallowed
            errors.append(f"{record.get('id', '?')}: {exc}")
    if errors:
        print("validation failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    ids = [style.id for style in styles]
    duplicates = {style_id for style_id in ids if ids.count(style_id) > 1}
    if duplicates:
        print(f"duplicate style ids: {sorted(duplicates)}", file=sys.stderr)
        return 1
    print(f"validated: {len(styles)} styles, {len(set(ids))} unique ids")

    # 2. write style files
    for style in styles:
        _write_json(STYLE_LIBRARY_DIR / style.id / "style.json", style.to_dict())
    print(f"wrote: {repo_relative(STYLE_LIBRARY_DIR)}/<id>/style.json x{len(styles)}")

    # 3. previews
    if not args.no_previews:
        size = (args.preview_width, args.preview_height)
        signatures: dict[str, object] = {}
        flat: list[tuple[str, float]] = []
        for index, style in enumerate(styles, start=1):
            image = render_preview(style, size=size)
            target = STYLE_PREVIEW_DIR / f"{style.id}.png"
            target.parent.mkdir(parents=True, exist_ok=True)
            image.save(target, "PNG", optimize=True)
            signatures[style.id] = preview_signature(image)
            if nearly_blank(image, threshold=2.0):
                flat.append(style.id)
            if index % 20 == 0 or index == len(styles):
                print(f"  previews {index}/{len(styles)}", flush=True)
        print(f"wrote: {repo_relative(STYLE_PREVIEW_DIR)}/*.png x{len(styles)}")

        if flat:
            print("previews are nearly blank:", file=sys.stderr)
            for style_id in flat:
                print(f"  - {style_id}", file=sys.stderr)
            return 1

        if args.require_distinct and len(signatures) > 1:
            ordered = sorted(signatures)
            closest = (1.0, "", "")
            for i, left in enumerate(ordered):
                for right in ordered[i + 1 :]:
                    value = preview_distance(signatures[left], signatures[right])
                    if value < closest[0]:
                        closest = (value, left, right)
            threshold = args.distinct_threshold
            if closest[0] < threshold:
                print(
                    f"previews too similar: {closest[1]} and {closest[2]} differ by "
                    f"{closest[0]:.4f} (threshold {threshold})",
                    file=sys.stderr,
                )
                return 1
            print(
                f"distinctness: closest pair {closest[1]} / {closest[2]} at "
                f"{closest[0]:.4f} (threshold {threshold})"
            )

    # 4. gallery
    html_path = build_gallery(styles, output_dir=STYLE_GALLERY_DIR, preview_dir=STYLE_PREVIEW_DIR)
    index_path = write_index(styles, output_dir=STYLE_GALLERY_DIR)
    print(f"wrote: {repo_relative(html_path)}")
    print(f"wrote: {repo_relative(index_path)}")

    counts = catalog_categories()
    print("categories:")
    for category in counts:
        count = sum(1 for style in styles if style.category == category)
        print(f"  {category:16s} {count}")
    print(f"done: {len(styles)} styles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

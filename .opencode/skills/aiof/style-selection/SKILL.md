# AIOF style selection

Select the right All in One Film style for a brief, offline and free.

## When to use

The user has a natural-language brief and needs a style chosen before rendering. Use this whenever a production begins and no style was explicitly named.

## Ideal state

Given any brief, the system picks one of the 99 original styles whose palette, motif, motion, and audio match the brief's intent, and can show why. The style is always valid (schema-checked) and has a reproducible preview.

## How it works

1. Read `core/aiof/styles/registry.py` — `StyleRegistry.auto_select(brief, limit=3)` ranks styles deterministically (tags, description words, outcome hints such as "documentary"/"trailer"/"data", engine availability, BPM tie-break).
2. Confirm the chosen style's `render.engines` map to an available adapter via `AdapterRegistry.discover().available_engines()`.
3. If none of the top-3 fit, let the user pick from `styles/gallery/index.html` or `core.aiof.styles.catalog.build()`.
4. Record the choice in the production manifest (`ProductionEngine.produce(...)` writes `style_id`).

## Contract

- Input: a brief string; optional category/engine constraints.
- Output: a chosen `style_id` plus human-readable reasons.
- Never suggest a style with no preview or no `styles/library/<id>/style.json`.
- Never select a paid provider for style rendering.

## Files

- `core/aiof/styles/registry.py` — `StyleRegistry`, `auto_select`, `search`
- `core/aiof/styles/catalog.py` — the 99 original style definitions
- `styles/gallery/index.html` — browsable preview gallery
- `tests/lib/test_aiof_styles.py` — coverage for selection, validation, previews

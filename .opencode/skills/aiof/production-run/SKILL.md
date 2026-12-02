# AIOF production run

Run the unified production engine end-to-end from a brief to a delivered video.

## When to use

The user wants a video made from a natural-language brief, with style selection, composition, render, QA, and a manifest — all free-first.

## How it works

1. `from core.aiof.engine import ProductionEngine; eng = ProductionEngine()`
2. `result = eng.produce(brief, duration_seconds=8, preset_name="draft")`
   - `preset_name`: `draft` (default, fastest), `preview`, `standard`, `high`, `max` (2K, opt-in only).
   - `duration_seconds`: target length.
   - `paid_override`: only if the user explicitly names a paid provider (never default).
3. `result.output_path` is the delivered MP4; `result.qa` holds ffprobe inspection; `result.stages` lists every stage's status.
4. `eng.save_manifest(result)` writes `projects/<project-id>/manifest.json` for resume/inspection.

## Contract

- Input: brief string; optional style_id, preset, duration, size, aspect.
- Output: `ProductionResult` with output_path, qa, stages, notes.
- Every render is verified with ffprobe before being called "done."
- Never commit a render or user file deletion; temp lives under `.aiof-tmp` or `AIOF_TEMP_DIR`.

## Hardware default

The target is a Ryzen 5 4500U / 8 GB RAM / integrated Radeon. `standard` (720p) is the default preset; `max`/`high` require explicit opt-in.

## Files

- `core/aiof/engine/production.py` — `ProductionEngine`, `produce()`, `save_manifest()`
- `core/aiof/hardware.py` — `detect()`, presets
- `core/aiof/providers/freefirst.py` — free-first enforcement
- `tests/lib/test_aiof_engine.py` — coverage

# All in One Film — Feature Matrix

AIOF = OpenMontage foundation + the style system, renderer adapters, unified engine,
and free-first policy added in this repository. OpenMontage capabilities are
preserved; AIOF additions sit alongside them.

## Style library

| Feature | Status | Notes |
|---------|--------|-------|
| 99 original styles | ✅ | `styles/library/<id>/style.json` x99, all schema-valid |
| 15 categories | ✅ | documentary, cinematic, painting, sketch, illustration, cartoon, motion-graphics, typography, environment, miniature, map, dataviz, scientific, simulation, experimental |
| Searchable gallery | ✅ | `styles/gallery/index.html` — offline HTML, category filters, text search |
| Category filters | ✅ | One filter button per category in the gallery |
| Previews per style | ✅ | 960×540 reproducible PNG, drawn from the style's own palette/motif/type |
| Reusable style configs | ✅ | One JSON per style; loadable by any renderer |
| Custom / saved styles | ✅ | `styles/user/<id>/style.json` via `StyleRegistry.save_custom` |
| Compatible-style combining | ✅ | `core.aiof.styles.compose.combine` (palette + texture + engines merged) |
| Custom variants (derive) | ✅ | `core.aiof.styles.compose.derive` with validated overrides |
| Automatic style selection | ✅ | `StyleRegistry.auto_select(brief)` — offline heuristic ranking |
| No empty style names | ✅ | Every style has name/summary/motif and a rendered preview |

## Renderer adapters

| Adapter | Engines | Verified | Free | Notes |
|---------|---------|----------|------|-------|
| procedural_cpu | procedural | ✅ | ✅ | Pillow/NumPy + ffmpeg; CPU-only |
| footage | footage | ✅ | ✅ | ffmpeg trim/concat of local clips |
| remotion | remotion, threejs | adapter-only* | ✅ | needs `remotion-composer/node_modules` |
| threejs | threejs | adapter-only* | ✅ | needs remotion-composer |
| hyperframes | hyperframes | adapter-only* | ✅ | needs Node ≥ 22 + npx |

\* Adapter code written and imports cleanly; render path not exercised because
Node packages aren't installed on this machine. Falls back gracefully.

## Unified production engine

| Feature | Status | Notes |
|---------|--------|-------|
| One brief → video | ✅ | `ProductionEngine.produce()` |
| Style auto-selection | ✅ | Offline heuristic |
| Hardware-aware presets | ✅ | draft/preview/standard/high/max; standard default on 8 GB |
| Free-first provider policy | ✅ | Paid providers blocked unless explicit override |
| ffprobe QA | ✅ | Video/audio streams, duration, size checked before "done" |
| Resumable checkpoints | ✅ | Canonical JSON artifacts per stage, `manifest.json` persistence |
| Temp dirs off system drive | ✅ | `AIOF_TEMP_DIR` or repo `.aiof-tmp`; nothing auto-deleted |

## Free-first

| Feature | Status | Notes |
|---------|--------|-------|
| No subscriptions / API credits / credit cards | ✅ | Default policy `free_only` |
| Local rendering | ✅ | procedural_cpu renderer runs on this machine |
| Offline TTS | adapter | piper / kokoro listed as optional free providers |
| Free licensed media | adapter | pexels, pixabay, wikimedia, freesound (some need free API keys) |
| Paid providers never auto-selected | ✅ | Enforced in code, not just config |
| Paid never silently incurs cost | ✅ | `max_automatic_spend_usd: 0`, override required |

## OpenMontage (preserved)

| Feature | Status |
|---------|--------|
| 13 pipeline manifests | ✅ `pipeline_defs/` |
| Tool registry + BaseTool contract | ✅ `tools/` |
| Remotion + HyperFrames composition | ✅ `remotion-composer/` |
| Checkpoint / gate protocol | ✅ `lib/checkpoint.py` |
| Style playbooks | ✅ `styles/*.yaml` |

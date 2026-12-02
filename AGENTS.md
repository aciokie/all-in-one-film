# All in One Film (AIOF)

**A unified, free-first video creation system.** AIOF sits on top of the OpenMontage foundation (preserved in `AGENT_GUIDE.md`, `pipeline_defs/`, `tools/`, `remotion-composer/`) and adds a single style-definition format, renderer adapters, a unified production engine, and a strict free-first provider policy.

Read this file first. It is the OpenCode-native entry point for the AIOF system.

## What AIOF is

AIOF turns one natural-language brief into a delivered video:

```
brief → style selection → scene plan → assets → composition → render → QA → deliver
```

Every stage is CPU-first and free-by-default: no subscriptions, no API credits, no credit cards. Paid providers are never auto-selected.

## Core modules (under `core/aiof/`)

| Module | Purpose |
|--------|---------|
| `core/aiof/paths.py` | Repo-root-resolved filesystem layout; `AIOF_TEMP_DIR` honoured |
| `core/aiof/hardware.py` | Hardware detection + quality presets (draft/preview/standard/high/max); 8 GB / Ryzen 4500U default |
| `core/aiof/providers/freefirst.py` | Free-first provider policy; paid providers blocked unless explicitly overridden |
| `core/aiof/styles/` | 99 original styles, schema validation, registry, search, auto_select, preview rendering, gallery, CSS tokens, combine/derive |
| `core/aiof/render/adapters/` | Renderer adapters: procedural_cpu (verified), footage, remotion, threejs, hyperframes; `AdapterRegistry.discover()` |
| `core/aiof/engine/production.py` | Unified `ProductionEngine` orchestrating brief → deliver, with ffprobe QA and manifest persistence |
| `core/aiof/qa/visual.py` | Strict, model-independent visual QA: blank/frozen/repeated frame detection, stream integrity, audio checks |

## How to use

### Build the style library (99 styles + previews + gallery)

```
.venv\Scripts\python.exe -m scripts.aiof.build_style_library
```

Validates all 99 styles against `styles/schema/style.schema.json`, writes `styles/library/<id>/style.json`, renders a reproducible preview per style, and rebuilds `styles/gallery/index.html` + `styles/index.json`.

### Run the full test suite

```
.venv\Scripts\python.exe -m pytest tests/lib tests/styles tests/contracts -q
```

Baseline: 1515 OpenMontage contract tests + 220 AIOF tests, all passing.

### Render a zero-paid demo from a brief

```
.venv\Scripts\python.exe -c "
from core.aiof.engine import ProductionEngine
eng = ProductionEngine()
result = eng.produce('<your brief here>', duration_seconds=8, preset_name='draft')
print(result.output_path)
"
```

`preset_name=draft` is the safe default for modest hardware. Use `preview`/`standard` for review copies. `max` (2K) is opt-in only.

## Free-first policy

`providers/freefirst_policy.yaml` lists local/free providers (ffmpeg, procedural_cpu, procedural_audio, piper, kokoro, remotion, threejs, hyperframes, pexels, pixabay, wikimedia, freesound) and a `paid` list that is **never auto-selected**. `core/aiof/providers/freefirst.py` enforces this: a paid provider renders only when the caller passes an explicit override, and every refusal is returned as data.

## Quality control (hard delivery gate)

QA is model-independent and fail-closed. `core/aiof/qa/visual.py` inspects up
to 120 evenly distributed grayscale frames (160×90) via FFmpeg and enforces
strict thresholds for blank, black, white, frozen, repeated, and
insufficiently-progressing video, plus stream integrity and audio checks.

`ProductionEngine.produce()` treats QA as a hard gate: on failure
`output_path` is `None`, the QA stage is marked `failed`, and the rejected
render is preserved for debugging. Storyboards with placeholder headlines
("Scene 1", "Beat 2") or duplicates are rejected before rendering. The
procedural renderer advances through scenes by cumulative elapsed time.

Maximum three repair attempts per failed video. Never lower thresholds to
make a video pass.

## OpenMontage pipeline contract (preserved)

OpenMontage's production pipeline lives in `AGENT_GUIDE.md` (Rule Zero: all production goes through a pipeline), `pipeline_defs/*.yaml`, `skills/`, and `tools/`. AIOF does not replace it; AIOF adapters can be routed into OpenMontage `video_compose` (Remotion / HyperFrames / FFmpeg) where those runtimes are installed.

## OpenCode skill / command conventions

- Skills: `.opencode/skills/<skill-id>/SKILL.md`
- Commands: `.opencode/commands/<name>.md`
- Agents: `.opencode/agents/<name>/`

This repo's AIOF skills live under `.opencode/skills/aiof/`.

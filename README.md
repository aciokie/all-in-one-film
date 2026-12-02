# All in One Film (AIOF)

A unified, free-first video creation system. One natural-language brief →
researched, styled, composed, rendered, QA-checked, and delivered video — with
no subscriptions, no API credits, and no credit cards required.

AIOF sits on the OpenMontage foundation (AGPL-3.0, preserved) and adds a single
executable style format, renderer adapters, a unified production engine, and a
strict free-first provider policy. Built for modest hardware (Ryzen 5 4500U,
8 GB RAM, integrated Radeon) — CPU rendering, draft/preview presets, temp dirs
off the system drive.

```
brief → style → scene plan → assets → render → QA → deliver
```

## What's in the box

- **99 original styles** across 15 categories (documentary, cinematic,
  painting, sketch, illustration, cartoon, motion-graphics, typography,
  environment, miniature, map, dataviz, scientific, simulation, experimental).
  Every style has a reproducible preview, searchable gallery, and valid config.
- **Renderer adapters:** procedural CPU (verified), footage (verified), and
  adapter-ready Remotion / Three.js / HyperFrames paths.
- **Unified production engine** — `ProductionEngine.produce(brief)` handles
  style selection, scene planning, assets, render, ffprobe QA, and a
  resumable manifest.
- **Free-first provider policy** — paid providers (OpenAI, ElevenLabs, Veo,
  Kling, etc.) are never auto-selected and never silently incur cost.
- **OpenCode-native** — skills, commands, and agents under `.opencode/`.
- **Real demo video** — `demo/demo-final.mp4` (640×360, 5s, h264+aac),
  verified with ffprobe, rendered with zero paid APIs.

## Quick start

```powershell
# 1. Build the style library (99 styles + previews + gallery)
.venv\Scripts\python.exe -m scripts.aiof.build_style_library

# 2. Render a demo from a brief
.venv\Scripts\python.exe -m scripts.aiof.render_demo "a bright rubber-hose cartoon teapot dance" --preset draft --duration 5

# 3. Or drive it from Python
.venv\Scripts\python.exe -c "
from core.aiof.engine import ProductionEngine
eng = ProductionEngine()
result = eng.produce('a swiss-grid typography explainer', duration_seconds=8, preset_name='draft')
print(result.output_path)
"
```

Open the style gallery: `styles/gallery/index.html` (offline, no server).

## Test

```powershell
.venv\Scripts\python.exe -m pytest tests/lib tests/styles tests/contracts -q
```

Baseline: 1515 OpenMontage contract tests + 220 AIOF tests, all passing.

## Hardware presets

| Preset | Size | FPS | Best for |
|--------|------|-----|----------|
| draft | 640×360 | 15 | Timing/text checks |
| preview | 960×540 | 24 | Review copies |
| standard | 1280×720 | 24 | Default on 8 GB machines |
| high | 1920×1080 | 30 | Delivery, if you have time |
| max | 2560×1440 | 30 | 2K — opt-in only |

`standard` is the default on 8 GB class machines; `max` is never the default.

## Free-first

`providers/freefirst_policy.yaml` lists local/free providers and a `paid` list
that is never auto-selected. The policy is enforced in code
(`core/aiof/providers/freefirst.py`): a paid provider renders only with an
explicit, logged override, and `max_automatic_spend_usd` is 0.

## License

AGPL-3.0-or-later (OpenMontage foundation preserved). Third-party design
influences: Lemo-Opuscar (MIT code; CC BY-NC 4.0 docs not used) and Claude
Animated Shorts (MIT; references not redistributed). See `LICENSE`,
`THIRD_PARTY_NOTICES.md`, `ATTRIBUTION.md`, and `docs/LICENSE_AUDIT.md`.

## Docs

- `docs/FEATURE_MATRIX.md` — capability matrix
- `docs/AIOF-ARCHITECTURE.md` — layer map and data flow
- `docs/LICENSE_AUDIT.md` — license audit
- `docs/IMPLEMENTATION_PLAN.md` — phased plan and status
- `docs/ARCHITECTURE.md` — OpenMontage architecture (preserved)

# All in One Film — Architecture

AIOF layers on top of the OpenMontage foundation (preserved in `AGENT_GUIDE.md`,
`pipeline_defs/`, `tools/`, `remotion-composer/`). OpenMontage's architecture is
documented in `docs/ARCHITECTURE.md`; this file describes what AIOF adds and how
the pieces fit together.

OpenMontage architecture (preserved) → AIOF additions (this file).

## Design goals

- **One engine, four production modes:** real-footage, code-generated (procedural),
  image-based, and hybrid — selected automatically per brief.
- **One project format, asset system, audio system, composition process** shared
  by every renderer adapter.
- **Free-first by default:** no subscriptions, API credits, or credit cards; paid
  providers never auto-selected.
- **Modest hardware first:** Ryzen 5 4500U / 8 GB RAM / integrated Radeon; CPU
  rendering, draft/preview presets, low-res previews, temp dirs off the system drive.
- **OpenCode-native:** skills, commands, agents under `.opencode/`.
- **Nothing fake:** every shipped feature has a test or a verified render.

## Layer map

```
┌─────────────────────────────────────────────┐
│  User brief / natural-language request      │
└────────────────────┬────────────────────────┘
                     ▼
┌─────────────────────────────────────────────┐
│  ProductionEngine (core/aiof/engine)        │
│  • intelligence → style → scene → assets    │
│  • render → QA → manifest                   │
└────────────────────┬────────────────────────┘
                     ▼
┌─────────────────────────────────────────────┐
│  StyleRegistry  (core/aiof/styles)          │  99 original styles, auto_select,
│  AdapterRegistry (core/aiof/render/adapters)│  search, combine, derive
│  FreeFirstPolicy (core/aiof/providers)      │  free-first enforcement
│  Hardware profile (core/aiof/hardware)      │  presets for this machine
└────────────────────┬────────────────────────┘
                     ▼
┌─────────────────────────────────────────────┐
│  Renderer adapters                          │
│  • procedural_cpu  (verified)               │
│  • footage         (verified)               │
│  • remotion        (adapter-only)           │
│  • threejs         (adapter-only)           │
│  • hyperframes     (adapter-only)           │
└────────────────────┬────────────────────────┘
                     ▼
┌─────────────────────────────────────────────┐
│  OpenMontage tool registry + BaseTool       │  (preserved)
│  remotion-composer / HyperFrames runtimes   │  (preserved, optional)
│  ffmpeg / ffprobe                           │  (system requirement)
└─────────────────────────────────────────────┘
```

## Data flow (one production)

1. **Brief analysis** — offline heuristics detect outcome hints (documentary,
   trailer, data, cartoon, …) and a format guess.
2. **Style selection** — `StyleRegistry.auto_select(brief)` ranks the 99 styles
   by tags, description words, outcome hints, engine availability, and BPM
   tie-break. Returns human-readable reasons.
3. **Hardware + preset** — `detect()` inspects RAM/CPU/ffmpeg/node/disk and picks
   `draft`/`preview`/`standard`/`high`/`max`. `standard` (720p) is the default on
   8 GB class machines.
4. **Free-first policy** — each engine the style needs maps to a provider id and
   is checked against `freefirst_policy.yaml`. Paid providers are refused unless
   the caller passes an explicit override.
5. **Scene plan** — beats derived from the brief; one scene per beat with headline,
   subhead, duration, frame count.
6. **Assets** — local/free only; synthesized audio via `core.aiof.audio` when no
   track exists.
7. **Render** — `RenderJob` dispatched to the first available adapter for the
   style's engines, with fallback. Frames painted by `core.aiof.render.paint`
   (Pillow/NumPy) or delegated to remotion/threejs/hyperframes.
8. **QA** — ffprobe inspection of streams, duration, size; must pass before
   "done."
9. **Manifest** — `projects/<id>/manifest.json` records every stage, QA result,
   and notes for resume/inspection.

## Style definition (the executable contract)

`styles/schema/style.schema.json` — one JSON Schema every renderer reads.
Fields: id, name, category, tags, summary, best_for, palette, texture,
typography, motion, composition, render (engines/layers/effects/scene_preset),
audio (mood/bpm/instruments/mix), preview (headline/subhead/motif), provenance.

Authoring source: `core/aiof/styles/catalog.py` (99 `S(...)` calls, written
from scratch for this repository — not copied from any other project's style
prompts, docs, images, or demos).

Build: `scripts.aiof.build_style_library` validates, writes
`styles/library/<id>/style.json`, renders `styles/previews/<id>.png`, and
rebuilds `styles/gallery/index.html` + `styles/index.json`.

## Provider policy (free-first)

`providers/freefirst_policy.yaml` — version 1, `default_policy: free_only`.
- `free_local`: ffmpeg, procedural_cpu, procedural_audio, piper, kokoro,
  remotion, threejs, hyperframes, pexels, pixabay, wikimedia, freesound.
- `paid`: openai, elevenlabs, google_veo, google_imagen, runway, kling, minimax,
  pika, luma, higgsfield, heygen, fal, replicate, atlas, comfyui_cloud, seedance,
  sora — never auto-selected.

Enforcement: `core.aiof.providers.freefirst.FreeFirstPolicy.check(provider)`;
`require()` raises `PermissionError` on refusal; every refusal returned as data.

## Hardware target

Default profile: AMD Ryzen 5 4500U, 8 GB RAM, integrated Radeon, Windows 11,
NVMe + HDD. `detect()` reads RAM via `GlobalMemoryStatusEx`, CPU via `os.cpu_count()`
/`wmic`, GPU via `Get-CimInstance Win32_VideoController`, ffmpeg/ffprobe/node
via PATH + Program Files fallback, temp disk via `shutil.disk_usage`.

Presets: draft (640×360@15), preview (960×540@24), standard (1280×720@24,
default), high (1920×1080@30), max (2560×1440@30, opt-in only).

## License

AGPL-3.0-or-later (OpenMontage foundation preserved). AIOF additions are
AGPL-3.0-or-later, independently authored. Third-party: Lemo-Opuscar core code
MIT (study only, no docs/prompts/images copied), Claude Animated Shorts MIT
(study only, no reference materials redistributed). See
`THIRD_PARTY_NOTICES.md` and `ATTRIBUTION.md`.

## OpenCode-native layer

- Root `AGENTS.md` — entry point
- `.opencode/skills/aiof/*/SKILL.md` — style-selection, render-selection,
  production-run skills
- `.opencode/commands/aiof-styles.md`, `aiof-render.md`
- `.opencode/agents/aiof-diagnose/agent.md`

# All in One Film — Implementation Plan

Phased implementation matching the agreed plan: foundation → renderers → styles
→ unified production → automation/optimization → testing → docs. Status current
as of the latest working session.

## Phase 0 — Foundation (complete)

- Repo created from OpenMontage clone (726-commit history preserved), `origin`
  → `upstream`, push URL `no-push://aiof`.
- Python 3.14.6 venv at `.venv` with pyyaml, pydantic, jsonschema,
  python-dotenv, Pillow, numpy, pytest installed; `requests`, fastapi, uvicorn,
  watchfiles, websockets, google-auth, google-genai, openai, pythainlp added.
- Baseline OpenMontage contract tests green: 1515 passed, 9 skipped.
- One Windows encoding bug in `tests/lib/test_terminal_frame_pacing.py` fixed
  (`encoding="utf-8"` on `read_text` + `subprocess` output).

## Phase 1 — Audit docs (complete)

- `docs/FEATURE_MATRIX.md` — 99 styles, adapters, engine, free-first matrix.
- `docs/AIOF-ARCHITECTURE.md` — layer map, data flow, style contract, policy,
  hardware target, OpenCode layer. (OpenMontage's existing `docs/ARCHITECTURE.md`
  preserved untouched.)
- `docs/LICENSE_AUDIT.md` — AGPL-3.0-or-later; MIT/CC-BY-NC sources audited,
  nothing copied from non-compatible docs.
- `docs/IMPLEMENTATION_PLAN.md` — this file.

## Phase 2 — Core modules (complete)

| Module | File | Status |
|--------|------|--------|
| Paths / layout | `core/aiof/paths.py` | ✅ |
| Hardware detection + presets | `core/aiof/hardware.py` | ✅ |
| Free-first provider policy | `core/aiof/providers/freefirst.py` + `freefirst_policy.yaml` | ✅ |
| Style schema | `styles/schema/style.schema.json` | ✅ |
| 99 style catalog | `core/aiof/styles/catalog.py` | ✅ |
| Typed style model + validation | `core/aiof/styles/schema.py` | ✅ |
| Style registry + auto_select | `core/aiof/styles/registry.py` | ✅ |
| Style preview rendering | `core/aiof/styles/preview.py` | ✅ |
| Style gallery + index | `core/aiof/styles/gallery.py` | ✅ |
| Style combine / derive | `core/aiof/styles/compose.py` | ✅ |
| Style → CSS tokens | `core/aiof/styles/to_css.py` | ✅ |
| Painting primitives | `core/aiof/render/paint.py` | ✅ |
| Renderer adapter base | `core/aiof/render/adapters/base.py` | ✅ |
| Procedural CPU adapter | `core/aiof/render/adapters/procedural.py` | ✅ (verified render) |
| Footage adapter | `core/aiof/render/adapters/footage.py` | ✅ (code + import) |
| Remotion adapter | `core/aiof/render/adapters/remotion.py` | adapter-only (Node not installed) |
| Three.js adapter | `core/aiof/render/adapters/threejs.py` | adapter-only |
| HyperFrames adapter | `core/aiof/render/adapters/hyperframes.py` | adapter-only |
| Adapter registry | `core/aiof/render/adapters/registry.py` | ✅ |
| Audio synthesis | `core/aiof/audio/synthesize.py` | ✅ |
| Unified production engine | `core/aiof/engine/production.py` | ✅ (verified end-to-end) |
| Style library build script | `scripts/aiof/build_style_library.py` | ✅ |
| Demo render script | `scripts/aiof/render_demo.py` | ✅ (demo-final.mp4 verified) |

## Phase 3 — Style library build (complete)

- 99 styles validated against schema, unique IDs.
- 99 `styles/library/<id>/style.json` written.
- 99 previews rendered at 480×270 (build) / 960×540 (gallery), visually distinct
  (closest pair hamming-distance equivalent > threshold).
- `styles/gallery/index.html` + `styles/index.json` rebuilt.
- Category coverage: documentary 8, cinematic 8, painting 7, sketch 7,
  illustration 7, cartoon 7, motion-graphics 7, typography 6, environment 6,
  miniature 6, map 6, dataviz 6, scientific 6, simulation 6, experimental 6.

## Phase 4 — OpenCode-native instruction layer (complete)

- Root `AGENTS.md` — AIOF entry point.
- `.opencode/skills/aiof/style-selection/SKILL.md`
- `.opencode/skills/aiof/render-selection/SKILL.md`
- `.opencode/skills/aiof/production-run/SKILL.md`
- `.opencode/commands/aiof-styles.md`
- `.opencode/commands/aiof-render.md`
- `.opencode/agents/aiof-diagnose/agent.md`

## Phase 5 — Testing (complete)

- `tests/lib/test_aiof_styles.py` — 30 tests: catalog count/uniqueness, schema
  validation, library files, previews exist, visual distinctness, registry
  lookup/search/auto_select/stats, slugify, combine/derive, categories,
  gallery/index, hash, round-trip.
- `tests/lib/test_aiof_engine.py` — 8 tests: all stages, manifest, policy
  blocks paid, explicit override, adapter registry report, hardware preset,
  unknown style, to_dict round-trip.
- Full suite: 220 lib/styles tests + 1515 contract tests, all passing.

## Phase 6 — Demo video (complete)

- `demo/demo-final.mp4` — 640×360, 15fps, 5s, h264 + aac, zero paid APIs.
- `demo/demo-report.json` — ffprobe verification: 2 streams, duration 5.0s,
  QA passed, loudness measured.
- Verified via `ffprobe`; QA reports `passed: true`.

## Remaining (not yet started)

| Item | Why | Est. |
|------|-----|------|
| README.md | Project front page | small |
| THIRD_PARTY_NOTICES.md + ATTRIBUTION.md | License compliance | small |
| TTS integration (piper/kokoro) | Offline narration | medium |
| Footage adapter exercised with real clips | End-to-end footage path | medium |
| Remotion/threejs/hyperframes adapter render tests | Node packages not installed | medium (blocked on install) |
| Resume / checkpoint integration with OpenMontage `lib/checkpoint.py` | Production resume | medium |
| CI config for test suite | Automated gating | small |

## Testing doctrine

- No fake/placeholder features presented as done.
- Every render verified with ffprobe before "done."
- `tests/lib` + `tests/styles` run in ~28s; `tests/contracts` in ~3min.
- Paid providers blocked by code (`FreeFirstPolicy`), not convention.

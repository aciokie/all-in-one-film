# All in One Film — License Audit

AIOF is built on OpenMontage (AGPL-3.0) and studies two other systems. The whole
repository is **AGPL-3.0-or-later**; no blanket license is claimed, and where a
source's terms were unclear, an original alternative was implemented instead of
copying.

## Licenses in this repository

| File / scope | License | Source |
|--------------|---------|--------|
| All AIOF-added code (`core/aiof/`, `scripts/aiof/`, `.opencode/`) | AGPL-3.0-or-later | Authored for this repository |
| OpenMontage foundation preserved (`AGENT_GUIDE.md`, `pipeline_defs/`, `tools/`, `remotion-composer/`, `lib/`, `schemas/`, `styles/*.yaml`, `backlot/`, `ink-theater/`) | AGPL-3.0 | `_sources/openmontage` |
| Style library definitions (`styles/library/*/style.json`, `styles/schema/`) | AGPL-3.0-or-later | Independently authored for this repository |
| Previews + gallery (`styles/previews/`, `styles/gallery/`) | AGPL-3.0-or-later | Rendered from AIOF style definitions |
| `LICENSE` | AGPL-3.0 | `_sources/openmontage` (preserved) |

## Third-party sources studied (NOT copied into this repo)

| Source | License | What was reused | What was NOT reused |
|--------|---------|-----------------|---------------------|
| Lemo-Opuscar (`_sources/lemo-opuscar`) | MIT (code), CC BY-NC 4.0 (docs/style prompts) | Rendering/TTS/audio toolkit *design approach* studied (`core/`, `tts/`, `audio/`, `render/`) | `styles/*` STYLE.md content, style prompts, `poster.jpg` demos, reference images, LICENSES dir text — CC BY-NC 4.0, not copied |
| Claude Animated Shorts (`_sources/claude-animated-shorts`) | MIT | 2D-cartoon-in-3D rendering approach studied (`templates/bridge/*.ts`, `templates/audio/*.py`) | `references/` study material — must not be redistributed; not copied |

## File-level audit notes

- `core/aiof/styles/catalog.py`: 99 style definitions. Each records
  `provenance.derived_from: "original"` and notes "Independently authored
  parameters; no upstream style prompt or asset reused." Nothing was copied
  from Lemo-Opuscar's CC BY-NC 4.0 style docs or prompts.
- `core/aiof/render/adapters/remotion.py`, `threejs.py`, `hyperframes.py`:
  delegate to locally installed runtimes; no third-party code bundled. The
  Three.js/cartoon approach was studied from Claude Animated Shorts (MIT) but
  the composition entries are authored here from AIOF style tokens.
- `core/aiof/audio/synthesize.py`: original oscillator-based synthesis, no
  third-party audio libraries beyond numpy/Pillow already vendored.
- `core/aiof/render/paint.py`: original Pillow/NumPy painting primitives, no
  third-party art assets.

## Attribution

See `ATTRIBUTION.md` for credit lines required by the MIT sources whose design
was studied, and for the OpenMontage AGPL-3.0 preservation notice.

## Limitations documented

- Lemo-Opuscar style prompts/docs are CC BY-NC 4.0 (non-commercial, no
  derivatives for distribution). AIOF does not incorporate them; when a style's
  look was desired, an original definition was authored instead.
- Claude Animated Shorts `references/` is private study material and is not
  redistributed or referenced by path in shipped code.
- Where a provider's terms were unclear (e.g. stock footage licences), the
  provider is listed as "needs free key / check each file's licence" rather than
  assumed clear.

## Verification

`tests/lib/test_aiof_styles.py` validates every style record against
`styles/schema/style.schema.json` and confirms `provenance.derived_from` is
present on all 99 styles.

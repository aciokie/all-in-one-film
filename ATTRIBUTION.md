# All in One Film — Attribution

Short credit lines for the third-party works AIOF builds on or studied.

## Foundation (preserved)

OpenMontage — agent-orchestrated video production platform.
- License: GNU AGPL-3.0
- This repository is a fork/descendant of OpenMontage (726-commit history
  preserved) and remains AGPL-3.0-or-later.
- See `LICENSE` and `THIRD_PARTY_NOTICES.md`.

## Studied (design only — nothing copied)

Lemo-Opuscar — cinematic style library + rendering/TTS/audio toolkit.
- Code license: MIT (SecondFirst Pty Ltd, trading as LemoLab).
- Docs/style prompts are CC BY-NC 4.0 and were NOT used.
- Informed: renderer adapter structure, TTS/audio pipeline design.

Claude Animated Shorts — 2D cartoon characters in 3D worlds.
- Code license: MIT (Mr omi).
- `references/` study material NOT redistributed.
- Informed: Three.js/Remotion adapter design approach.

## Authored for this repository

- All 99 AIOF style definitions (`core/aiof/styles/catalog.py`,
  `styles/library/*/style.json`) — independently authored; each carries
  `provenance.derived_from: "original"`.
- All renderer adapters, the production engine, the free-first policy, the
  hardware profile, the audio synthesis, and the OpenCode skill/command/agent
  layer — original AIOF code, AGPL-3.0-or-later.
- All preview renders (`styles/previews/*.png`) and the gallery
  (`styles/gallery/index.html`) — generated from AIOF style definitions, no
  stock or third-party images.

## Demo video

`demo/demo-final.mp4` — rendered entirely with free, local tools
(procedural_cpu renderer + synthesized oscillator audio + ffmpeg). No paid
providers, no API credits, no credit cards. Original music bed synthesized in
`core/aiof/audio/synthesize.py`.

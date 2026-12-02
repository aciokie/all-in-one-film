# All in One Film — Third-Party Notices

AIOF incorporates, adapts from, or studies the following third-party works.
This file satisfies attribution requirements for the MIT-licensed sources whose
design was studied, and preserves the OpenMontage AGPL-3.0 notice.

## 1. OpenMontage (foundation — preserved, AGPL-3.0)

OpenMontage is the codebase foundation for this repository. It was cloned
locally (726-commit history preserved) and its `origin` remote renamed to
`upstream` with push URL `no-push://aiof` to prevent accidental public pushes.

- Location in this repo: `AGENT_GUIDE.md`, `PROJECT_CONTEXT.md`,
  `pipeline_defs/`, `tools/`, `lib/`, `schemas/`, `styles/*.yaml`,
  `remotion-composer/`, `backlot/`, `ink-theater/`, `tests/` (OpenMontage
  portion).
- License: GNU Affero General Public License v3.0 — see `LICENSE`.
- Copyright: OpenMontage authors (see `LICENSE` and upstream git history).
- This repository remains AGPL-3.0-or-later as required by OpenMontage's
  copyleft. AIOF additions are licensed under the same terms.

The full AGPL-3.0 license text is in `LICENSE`.

## 2. Lemo-Opuscar (design studied — MIT code, CC BY-NC 4.0 docs)

Lemo-Opuscar's rendering/TTS/audio toolkit design was studied to inform AIOF's
renderer adapters and audio system. Only its MIT-licensed code was consulted;
none of it was copied into this repository.

- Source: `_sources/lemo-opuscar` (not part of this repository).
- Code license: MIT — Copyright (c) 2026 SecondFirst Pty Ltd, trading as
  LemoLab (formerly Lemomo). Full text in `_sources/lemo-opuscar/LICENSE`.
- Docs / style prompts / poster images / demos: CC BY-NC 4.0 — NOT copied into
  this repository. AIOF's 99 style definitions were independently authored and
  carry `provenance.derived_from: "original"`.

MIT license text (for reference):

```
MIT License

Copyright (c) 2026 SecondFirst Pty Ltd, trading as LemoLab

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 3. Claude Animated Shorts (design studied — MIT)

The 2D-cartoon-characters-in-3D-worlds animation engine approach was studied
to inform AIOF's Three.js/Remotion adapter design. Only the MIT-licensed source
was consulted; none was copied, and the `references/` study material was not
redistributed or referenced by path in shipped code.

- Source: `_sources/claude-animated-shorts` (not part of this repository).
- License: MIT — Copyright (c) 2026 Mr omi. Full text in
  `_sources/claude-animated-shorts/LICENSE`.

MIT license text (for reference):

```
MIT License

Copyright (c) 2026 Mr omi

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 4. Python dependencies (vendored in `.venv`, not committed)

The following are installed into `.venv` for development and are not part of
the committed repository: pyyaml, pydantic, jsonschema, python-dotenv, Pillow,
numpy, pytest, requests, fastapi, uvicorn, watchfiles, websockets, google-auth,
google-genai, openai, pythainlp. Each retains its own license; see
`.venv/Lib/site-packages/*/LICENSE*` or the package metadata.

## 5. System requirements (not bundled)

- ffmpeg / ffprobe (GPL/LGPL — third-party, must be installed separately)
- Node.js / npm (MIT-ish — must be installed separately for Remotion /
  Three.js / HyperFrames adapters)

Neither is copied into this repository; `core/aiof/hardware.py` locates them on
PATH at runtime.

## How to treat this file

`THIRD_PARTY_NOTICES.md` is part of the AIOF repository and must be distributed
with any redistribution. `ATTRIBUTION.md` contains the short credit lines.

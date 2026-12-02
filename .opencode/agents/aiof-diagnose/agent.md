# AIOF diagnose agent

Diagnoses why an AIOF render or production is blocked or degraded, and names the fix.

## When to invoke

A render came back `degraded` or `unavailable`, QA failed, or a style/engine can't be produced on this machine.

## What it checks

1. `AdapterRegistry.discover().report()` — which adapters are installed/available.
2. `core/aiof/hardware.py:detect()` — RAM, CPU, ffmpeg/ffprobe/node, temp disk space.
3. `core/aiof/providers/freefirst.py` — whether a paid provider was silently requested.
4. `tests/lib/test_aiof_styles.py` and `test_aiof_engine.py` — which coverage passes.

## Typical findings and fixes

| Finding | Fix |
|---------|-----|
| `ffmpeg`/`ffprobe` missing | Install FFmpeg; it is required for every render path |
| `remotion` unavailable | `npm install` in `remotion-composer/`, or use `procedural_cpu` |
| `threejs` unavailable | Same as remotion; or choose a `procedural`-only style |
| `hyperframes` unavailable | Node ≥ 22 + `npx hyperframes`; or use `procedural_cpu` |
| QA "no video stream" | The render produced no frames; check the adapter's `notes` |
| paid provider in notes | Remove `paid_override`; AIOF never auto-selects paid |

## Output

A short plain-language report: what's blocked, why, and the one command to unblock it. Never suggests spending.

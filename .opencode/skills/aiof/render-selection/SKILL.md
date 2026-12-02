# AIOF renderer selection

Pick the renderer adapter that can actually produce a style's required engines on this machine.

## When to use

After a style is chosen, before rendering. The style declares `render.engines` (e.g. `["procedural"]`, `["threejs", "procedural"]`, `["footage"]`). Match those to an available adapter.

## How it works

1. Call `AdapterRegistry.discover()` to instantiate every importable adapter.
2. `report()` lists each adapter with its engines, availability, and capabilities.
3. `available_engines()` / `unavailable_engines()` show what can and cannot render here.
4. `adapters_for_style(engines)` returns adapters in style engine order; `ProductionEngine` tries them with fallback until one returns `ok`.

## Adapter matrix

| Adapter | Engines | Verified on target hardware | Notes |
|---------|---------|----------------------------|-------|
| procedural_cpu | procedural | yes | Pillow/NumPy + ffmpeg; CPU-only, always free |
| footage | footage | yes | ffmpeg trim/concat of local clips |
| remotion | remotion, threejs | only if node + remotion-composer/node_modules | delegate to `npx remotion render` |
| threejs | threejs | only if node + remotion-composer | Three.js cartoon via Remotion |
| hyperframes | hyperframes | only if node ≥ 22 + npx + ffmpeg | HTML/GSAP via `npx hyperframes` |

## Contract

- Input: a tuple of engine names.
- Output: an available `RendererAdapter`, or a clear "unavailable" report naming what to install.
- Never silently swap runtime. If the chosen adapter is unavailable, surface it and name the install step.

## Files

- `core/aiof/render/adapters/registry.py` — `AdapterRegistry`
- `core/aiof/render/adapters/base.py` — `RenderJob`, `RenderResult`, `RendererAdapter`
- `core/aiof/hardware.py` — `detect()` reports ffmpeg/node/ffprobe availability

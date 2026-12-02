---
description: Render a zero-paid-API demo video from a brief
---

Render a short video from a natural-language brief using only free/local providers.

Usage: `/aiof-render <brief>`

Options (optional, after the brief):
- `--preset draft|preview|standard|high|max` (default: draft)
- `--duration <seconds>` (default: 8)
- `--style <style-id>` (default: auto-selected)

Examples:
- `/aiof-render a 1930s rubber-hose cartoon teapot dance`
- `/aiof-render swiss grid typography explainer --preset preview --duration 5`

Runs `core.aiof.engine.ProductionEngine.produce()`, verifies the MP4 with ffprobe, and writes `projects/<id>/manifest.json`. Never selects a paid provider.

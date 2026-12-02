# AIOF quality control

Strict, model-independent production-quality gate for AIOF video output.

## When to use

After every render, before a video is delivered. The quality-control system
inspects the **actual rendered video file**, not production logs, and enforces
the same acceptance standards regardless of which generation model produced
the video. A weak model must produce simpler but polished content; it must
never deliver empty, frozen, repetitive, incoherent, or broken videos.

## Ideal state

Every delivered video passes a strict, machine-verified QA gate covering:

- Blank / near-blank / all-black / all-white frames
- Frozen sequences and repeated frames
- Insufficient visual progression
- Stream integrity (resolution, fps, duration, video + audio)
- Audio silence and narration presence
- Storyboard validity (no placeholders, no duplicates)

QA failure means **no delivery**: `output_path` is None, the QA stage is
marked `failed`, and the rejected render is preserved for debugging.

## How it works

1. `core/aiof/qa/visual.py` — `VisualQA` extracts up to 120 evenly
   distributed grayscale frames at reduced resolution (160×90) using FFmpeg
   and applies deterministic thresholds (blank, frozen, repeated,
   progression, monochrome, audio).
2. `core/aiof/engine/production.py` — `ProductionEngine._qa()` wraps
   `VisualQA` and returns a `QAReport`. On failure, `output_path` is set to
   `None` and the QA stage is marked `failed`.
3. Storyboard validation — `validate_storyboard()` rejects placeholder
   headlines ("Scene 1", "Beat 2"), duplicates, missing fields, and scene
   duration mismatches before any rendering happens.
4. Procedural renderer — `core/aiof/render/adapters/procedural.py` selects
   scenes by cumulative elapsed time so every planned scene is shown.

## Contract

- Input: rendered video path, optional narration audio path,
  `static_visuals` flag.
- Output: `QAReport` (`passed`, `issues`, `metrics`, frame counts).
- Fail closed: missing FFmpeg, incomplete extraction, corrupted media, or
  failed inspection never passes.
- Maximum three repair attempts per failed video.

## Thresholds (documented, strict)

See `core/aiof/qa/visual.py` `QAThresholds`. Key values:
- Blank frame std < 3.0; black mean <= 5.0; white mean >= 250.0
- Repeated frame diff < 0.5; frozen sequence fraction >= 0.95
- Max blank fraction 5%; max monochrome fraction 2%
- Min visual progression fraction 10%; up to 120 sample frames

## Files

- `core/aiof/qa/__init__.py`
- `core/aiof/qa/visual.py` — `VisualQA`, `QAReport`, `QAThresholds`
- `core/aiof/engine/production.py` — QA gate, storyboard validation
- `core/aiof/render/adapters/procedural.py` — scene timing by elapsed time
- `tests/lib/test_aiof_qa.py` — QA regression tests
- `.opencode/agents/quality-critic/agent.md` — independent critic agent

"""All in One Film (AIOF) production core.

AIOF sits on top of OpenMontage's tool/pipeline layer and adds the pieces the
three source systems had separately:

* a single style-definition format (`styles/library`) that every renderer reads,
* renderer adapters (procedural CPU, footage, Remotion, Three.js cartoon,
  HyperFrames) behind one interface,
* automatic engine selection for a natural-language brief,
* free-first provider policy, hardware-aware quality presets, resumable and
  cached renders, and automated output inspection.

The package is deliberately import-light: importing :mod:`core.aiof` must not
require ffmpeg, Node, or any network access.
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "0.1.0"

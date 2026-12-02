"""Visual quality assurance for AIOF video output.

Frame-level inspection that is independent of the generation model:
blank/near-blank detection, frozen-sequence detection, repeated-frame
detection, and visual-progression measurement using grayscale frame
sampling at reduced resolution.
"""

from .visual import VisualQA, QAReport, QAThresholds, frame_fingerprint

__all__ = ["VisualQA", "QAReport", "QAThresholds", "frame_fingerprint"]

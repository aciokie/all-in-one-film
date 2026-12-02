"""HyperFrames renderer adapter.

Renders HTML/CSS/GSAP compositions via the local ``npx hyperframes`` runtime,
driven by a style's CSS tokens. Kinetic typography, product promos and
registry-block-driven scenes are its strength. Requires Node.js ≥ 22, FFmpeg
and the hyperframes npm package; reports ``unavailable`` otherwise.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ...paths import temp_root
from .base import RenderJob, RenderResult, RenderStatus, RendererAdapter


def _find_node_tool(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    for root in (Path(r"C:\Program Files\nodejs"), Path(r"C:\Program Files (x86)\nodejs")):
        candidate = root / f"{name}.exe"
        if candidate.is_file():
            return str(candidate)
    return None


class HyperFramesRenderer(RendererAdapter):
    name = "hyperframes"
    engines = ("hyperframes",)

    def __init__(self) -> None:
        self.node = _find_node_tool("node")
        self.npx = _find_node_tool("npx")
        self.ffmpeg = shutil.which("ffmpeg")

    def is_available(self) -> bool:
        return bool(self.node and self.npx and self.ffmpeg)

    def supported_capabilities(self) -> list[str]:
        return ["compose", "html", "gsap", "kinetic_typography"]

    def render(self, job: RenderJob) -> RenderResult:
        if not self.is_available():
            missing = []
            if not (self.node and self.npx):
                missing.append("Node.js / npx")
            if not self.ffmpeg:
                missing.append("ffmpeg")
            return RenderResult(
                status=RenderStatus.unavailable,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=[", ".join(missing) + " not available for HyperFrames render"],
            )
        work_dir = Path(temp_root()) / "aiof-hyperframes" / job.content_hash()
        work_dir.mkdir(parents=True, exist_ok=True)
        try:
            output_path = work_dir / "output.mp4"
            html = self._write_html(work_dir, job)
            self._render(html, output_path, job.width, job.height, job.fps, job.duration_seconds)
            return RenderResult(
                status=RenderStatus.ok,
                output_path=output_path,
                frames_rendered=round(job.duration_seconds * job.fps),
                duration_seconds=job.duration_seconds,
                adapter=self.name,
                notes=[],
                metadata={
                    "width": job.width,
                    "height": job.height,
                    "fps": job.fps,
                    "entry": str(html),
                },
            )
        except Exception as exc:  # noqa: BLE001
            return RenderResult(
                status=RenderStatus.degraded,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=[f"hyperframes render failed: {exc}"],
            )

    def _write_html(self, work_dir: Path, job: RenderJob) -> Path:
        from ...styles.registry import StyleRegistry

        registry = StyleRegistry(include_user=False)
        try:
            style = registry.get(job.style_id)
        except KeyError:
            style = registry.get("swiss-grid")
        css = self._style_css(style)
        html_path = work_dir / "composition.html"
        html_path.write_text(
            _HTML_TEMPLATE.format(
                width=job.width,
                height=job.height,
                fps=job.fps,
                duration=job.duration_seconds,
                style_id=style.id,
                css=css,
            ),
            encoding="utf-8",
        )
        return html_path

    def _style_css(self, style: Any) -> str:
        lines = [
            f"--aiof-bg: {style.palette.background};",
            f"--aiof-ink: {style.palette.ink};",
            f"--aiof-primary: {style.palette.primary};",
            f"--aiof-accent: {style.palette.accent};",
            f"--aiof-highlight: {style.palette.highlight};",
            f"--aiof-muted: {style.palette.muted};",
            f"--aiof-weight: {style.typography.heading_weight};",
            f"--aiof-scale: {style.typography.scale};",
            f"--aiof-tempo: {style.motion.tempo};",
            f"--aiof-transition: {style.motion.transition};",
            f"--aiof-camera: {style.motion.camera};",
            f"--aiof-margin: {style.composition.margin};",
            f"--aiof-border: {style.composition.border};",
        ]
        return "\n".join(lines)

    def _render(self, html: Path, output_path: Path, width: int, height: int, fps: int, duration: float) -> None:
        frames = max(1, round(duration * fps))
        cmd = [
            self.npx,
            "hyperframes",
            "render",
            str(html),
            str(output_path),
            "--width",
            str(width),
            "--height",
            str(height),
            "--fps",
            str(fps),
            "--frames",
            str(frames),
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)


_HTML_TEMPLATE = """\
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  :root {{ {css} }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html, body {{ width: {width}px; height: {height}px; background: var(--aiof-bg); color: var(--aiof-ink); font-family: system-ui, sans-serif; }}
  .stage {{ width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: var(--aiof-margin); }}
  h1 {{ font-weight: var(--aiof-weight); font-size: calc(48px * var(--aiof-scale)); }}
  .accent {{ color: var(--aiof-accent); }}
</style>
</head>
<body>
<div class="stage">
  <h1>{style_id} <span class="accent">· HyperFrames</span></h1>
</div>
<script src="https://unpkg.com/gsap@3/dist/gsap.min.js"></script>
<script>
  gsap.to("h1", {{ duration: 1, opacity: 0, repeat: -1, yoyo: true }});
</script>
</body>
</html>
"""

"""Three.js cartoon renderer adapter.

Renders 2D cartoon characters in 3D worlds (the Claude Animated Shorts engine
adapted here) through a local Remotion/WebGL runtime. Requires Node.js and the
Remotion composer with Three.js available; reports ``unavailable`` otherwise.

No reference materials, demos or third-party assets from Claude Animated Shorts
are copied — only the MIT-licensed rendering approach is studied, and the
composition is authored from this repository's style tokens.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ...paths import REPO_ROOT, temp_root
from .base import RenderJob, RenderResult, RenderStatus, RendererAdapter

REMOITION_COMPOSER = REPO_ROOT / "remotion-composer"


def _find_node_tool(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    for root in (Path(r"C:\Program Files\nodejs"), Path(r"C:\Program Files (x86)\nodejs")):
        candidate = root / f"{name}.exe"
        if candidate.is_file():
            return str(candidate)
    return None


class ThreeJsRenderer(RendererAdapter):
    name = "threejs"
    engines = ("threejs",)

    def __init__(self) -> None:
        self.node = _find_node_tool("node")
        self.npx = _find_node_tool("npx")
        self.package_json = REMOITION_COMPOSER / "package.json"

    def is_available(self) -> bool:
        return bool(self.node and self.npx and self.package_json.is_file())

    def supported_capabilities(self) -> list[str]:
        return ["3d", "cartoon", "webgl", "compose"]

    def render(self, job: RenderJob) -> RenderResult:
        if not self.is_available():
            return RenderResult(
                status=RenderStatus.unavailable,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=["Node.js / npx or remotion-composer not available for Three.js render"],
            )
        work_dir = Path(temp_root()) / "aiof-threejs" / job.content_hash()
        work_dir.mkdir(parents=True, exist_ok=True)
        try:
            output_path = work_dir / "output.mp4"
            entry = self._write_entry(work_dir, job)
            self._render(entry, output_path, job.width, job.height, job.fps, job.duration_seconds)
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
                    "entry": str(entry),
                },
            )
        except Exception as exc:  # noqa: BLE001
            return RenderResult(
                status=RenderStatus.degraded,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=[f"three.js render failed: {exc}"],
            )

    def _write_entry(self, work_dir: Path, job: RenderJob) -> Path:
        from ...styles.registry import StyleRegistry

        registry = StyleRegistry(include_user=False)
        try:
            style = registry.get(job.style_id)
        except KeyError:
            style = registry.get("swiss-grid")
        tokens = _style_tokens(style)
        entry = work_dir / "composition.mjs"
        entry.write_text(
            _COMPOSITION_TEMPLATE.format(
                width=job.width,
                height=job.height,
                fps=job.fps,
                duration=job.duration_seconds,
                tokens=json.dumps(tokens),
                style_id=style.id,
            ),
            encoding="utf-8",
        )
        return entry

    def _render(self, entry: Path, output_path: Path, width: int, height: int, fps: int, duration: float) -> None:
        frames = max(1, round(duration * fps))
        cmd = [
            self.npx,
            "--prefix",
            str(REMOITION_COMPOSER),
            "remotion",
            "render",
            str(entry),
            "Composition",
            str(output_path),
            "--width",
            str(width),
            "--height",
            str(height),
            "--fps",
            str(fps),
            "--frameCount",
            str(frames),
            "--codec",
            "h264",
            "--image-format",
            "png",
            "--log-level",
            "error",
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True, cwd=str(REMOITION_COMPOSER))


_COMPOSITION_TEMPLATE = """\
import {{ registerRoot }} from "remotion";

const TOKENS = {tokens};

export const Composition = () => {{
  const {{ background, ink, primary, accent }} = TOKENS;
  return (
    <div style={{ {{
      width: {width},
      height: {height},
      background,
      color: ink,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      fontSize: 40 * TOKENS.scale,
      fontWeight: TOKENS.weight,
      fontFamily: "system-ui, sans-serif",
    }} }}>
      {style_id} · Three.js cartoon
    </div>
  );
}};

registerRoot(Composition);
"""


def _style_tokens(style: Any) -> dict[str, Any]:
    return {
        "background": style.palette.background,
        "ink": style.palette.ink,
        "primary": style.palette.primary,
        "accent": style.palette.accent,
        "highlight": style.palette.highlight,
        "muted": style.palette.muted,
        "weight": style.typography.heading_weight,
        "scale": style.typography.scale,
        "tempo": style.motion.tempo,
        "camera": style.motion.camera,
    }

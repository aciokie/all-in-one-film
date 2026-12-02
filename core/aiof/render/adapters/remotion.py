"""Remotion renderer adapter.

Delegates to a local Remotion composition (``remotion-composer/``) driven by a
style's CSS tokens. Requires Node.js and a ``node_modules`` install inside
``remotion-composer/``; neither is assumed present on the target machine, so
this adapter reports ``unavailable`` until both exist.

Remotion bundles copy ~1.3 GB of ``public/`` per bundle, so renders use a
working dir off the system drive (``AIOF_TEMP_DIR`` or the repo's
``.aiof-tmp``) and never delete prior render folders.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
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


class RemotionRenderer(RendererAdapter):
    name = "remotion"
    engines = ("remotion", "threejs")

    def __init__(self) -> None:
        self.node = _find_node_tool("node")
        self.npx = _find_node_tool("npx")
        self.package_json = REMOITION_COMPOSER / "package.json"
        self.node_modules = REMOITION_COMPOSER / "node_modules"

    def is_available(self) -> bool:
        return bool(self.node and self.npx and self.package_json.is_file())

    def supported_capabilities(self) -> list[str]:
        return ["compose", "react", "caption_burn", "3d", "cartoon", "webgl"]

    def _needs_install(self) -> bool:
        return not self.node_modules.is_dir()

    def render(self, job: RenderJob) -> RenderResult:
        if not self.is_available():
            return RenderResult(
                status=RenderStatus.unavailable,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=["Node.js / npx or remotion-composer not available"],
            )
        if self._needs_install():
            return RenderResult(
                status=RenderStatus.unavailable,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=[
                    "remotion-composer/node_modules missing; run `npm install` in remotion-composer/"
                ],
            )

        work_dir = Path(tempfile.mkdtemp(prefix="aiof-remotion-", dir=str(temp_root())))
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
                    "work_dir": str(work_dir),
                },
            )
        except Exception as exc:  # noqa: BLE001
            return RenderResult(
                status=RenderStatus.degraded,
                output_path=None,
                frames_rendered=0,
                duration_seconds=0.0,
                adapter=self.name,
                notes=[f"remotion render failed: {exc}"],
            )

    # -- entry point generation ------------------------------------------

    def _write_entry(self, work_dir: Path, job: RenderJob) -> Path:
        """Write a small, style-driven Remotion composition entry."""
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
import {{ renderStill, registerRoot }} from "remotion";

const TOKENS = {tokens};

export const Composition = () => {{
  const {{ background, ink, primary, accent, highlight, muted }} = TOKENS;
  const style = {{
    background,
    color: ink,
    fontFamily: "system-ui, sans-serif",
    fontWeight: TOKENS.weight,
  }};
  return (
    <div style={{ {{
      width: {width},
      height: {height},
      background,
      color: ink,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      fontSize: 48 * TOKENS.scale,
      fontWeight: TOKENS.weight,
    }} }}>
      {style_id}
    </div>
  );
}};

registerRoot(Composition);
"""


def _style_tokens(style: Any) -> dict[str, Any]:
    """Minimal CSS token surface consumed by a Remotion composition."""
    return {
        "background": style.palette.background,
        "ink": style.palette.ink,
        "primary": style.palette.primary,
        "accent": style.palette.accent,
        "highlight": style.palette.highlight,
        "muted": style.palette.muted,
        "font": "system-ui, sans-serif",
        "weight": style.typography.heading_weight,
        "tracking": style.typography.tracking_em,
        "scale": style.typography.scale,
        "tempo": style.motion.tempo,
        "transition": style.motion.transition,
        "camera": style.motion.camera,
        "margin": style.composition.margin,
        "border": style.composition.border,
    }

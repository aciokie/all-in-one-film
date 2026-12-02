"""Filesystem layout for All in One Film.

Everything is resolved from the repository root so the package works from any
working directory (the CLI, tests, and OpenCode skills all call in differently).
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

STYLES_DIR = REPO_ROOT / "styles"
STYLE_LIBRARY_DIR = STYLES_DIR / "library"
STYLE_USER_DIR = STYLES_DIR / "user"
STYLE_PREVIEW_DIR = STYLES_DIR / "previews"
STYLE_GALLERY_DIR = STYLES_DIR / "gallery"
STYLE_SCHEMA = STYLES_DIR / "schema" / "style.schema.json"

PROJECTS_DIR = REPO_ROOT / "projects"
PROVIDER_POLICY = REPO_ROOT / "providers" / "freefirst_policy.yaml"
RENDERERS_DIR = REPO_ROOT / "renderers"
ANIMATION_DIR = REPO_ROOT / "animation"
AUDIO_DIR = REPO_ROOT / "audio"
DOCS_DIR = REPO_ROOT / "docs"


def temp_root() -> Path:
    """Return the working temp root, honouring AIOF_TEMP_DIR.

    The default lives inside the repository so renders never fill the Windows
    system drive; callers that need a different disk can point AIOF_TEMP_DIR at
    one. Nothing here is ever deleted automatically.
    """
    override = os.environ.get("AIOF_TEMP_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return REPO_ROOT / ".aiof-tmp"


def repo_relative(path: Path) -> str:
    """Best-effort repo-relative path for logs and reports."""
    try:
        return str(path.resolve().relative_to(REPO_ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)

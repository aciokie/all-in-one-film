"""Style library: loading, search, automatic selection and custom styles."""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from ..paths import STYLE_LIBRARY_DIR, STYLE_USER_DIR
from .schema import Style, load_style_file, validate_style

_SLUG = re.compile(r"[^a-z0-9]+")
_WORD = re.compile(r"[a-z0-9]+")

# Words in a request that point at a production outcome rather than a look.
OUTCOME_HINTS: dict[str, dict[str, Any]] = {
    "documentary": {"categories": ["documentary"], "engines": ["footage"], "weight": 3.0},
    "explainer": {"categories": ["motion-graphics", "dataviz", "sketch"], "engines": ["procedural", "remotion"], "weight": 2.6},
    "tutorial": {"categories": ["sketch", "motion-graphics"], "engines": ["procedural"], "weight": 2.2},
    "lesson": {"categories": ["sketch", "scientific"], "engines": ["procedural"], "weight": 2.2},
    "trailer": {"categories": ["cinematic"], "engines": ["procedural", "footage"], "weight": 3.0},
    "teaser": {"categories": ["cinematic"], "engines": ["procedural"], "weight": 2.6},
    "story": {"categories": ["cartoon", "illustration", "cinematic"], "engines": ["threejs", "procedural"], "weight": 2.4},
    "children": {"categories": ["illustration", "cartoon"], "engines": ["procedural"], "weight": 2.2},
    "history": {"categories": ["documentary", "illustration", "map"], "engines": ["footage", "procedural"], "weight": 2.2},
    "science": {"categories": ["scientific", "simulation"], "engines": ["procedural"], "weight": 2.4},
    "data": {"categories": ["dataviz"], "engines": ["procedural", "remotion"], "weight": 2.8},
    "chart": {"categories": ["dataviz"], "engines": ["procedural"], "weight": 2.6},
    "report": {"categories": ["dataviz", "documentary"], "engines": ["procedural"], "weight": 2.0},
    "product": {"categories": ["motion-graphics", "cinematic"], "engines": ["procedural", "threejs"], "weight": 2.2},
    "launch": {"categories": ["motion-graphics", "typography"], "engines": ["procedural", "hyperframes"], "weight": 2.4},
    "music": {"categories": ["experimental", "typography"], "engines": ["procedural"], "weight": 2.0},
    "travel": {"categories": ["map", "documentary"], "engines": ["footage"], "weight": 2.0},
    "map": {"categories": ["map"], "engines": ["procedural"], "weight": 2.6},
    "space": {"categories": ["scientific", "environment"], "engines": ["procedural", "threejs"], "weight": 2.2},
    "math": {"categories": ["scientific", "simulation"], "engines": ["procedural"], "weight": 2.2},
    "cartoon": {"categories": ["cartoon"], "engines": ["threejs", "procedural"], "weight": 2.8},
    "animation": {"categories": ["cartoon", "motion-graphics"], "engines": ["procedural", "remotion"], "weight": 2.4},
    "poem": {"categories": ["typography", "painting"], "engines": ["procedural"], "weight": 2.0},
    "abstract": {"categories": ["experimental", "simulation"], "engines": ["procedural"], "weight": 2.0},
}


def slugify(value: str) -> str:
    slug = _SLUG.sub("-", value.strip().lower()).strip("-")
    return slug or "style"


def _tokens(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))


@dataclass
class StyleMatch:
    style: Style
    score: float
    reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.style.id,
            "name": self.style.name,
            "category": self.style.category,
            "score": round(self.score, 2),
            "reasons": self.reasons,
            "engines": self.style.render.engines,
        }


class StyleRegistry:
    """Loads the library and user styles and answers lookup questions."""

    def __init__(
        self,
        library_dir: Path | None = None,
        user_dir: Path | None = None,
        *,
        include_user: bool = True,
    ) -> None:
        self.library_dir = Path(library_dir or STYLE_LIBRARY_DIR)
        self.user_dir = Path(user_dir or STYLE_USER_DIR)
        self.include_user = include_user
        self._styles: dict[str, Style] = {}
        self._errors: list[str] = []
        self.reload()

    # -- loading ----------------------------------------------------------

    def reload(self) -> None:
        self._styles = {}
        self._errors = []
        for style in self._load_dir(self.library_dir, required=True):
            self._styles[style.id] = style
        if self.include_user:
            for style in self._load_dir(self.user_dir, required=False):
                self._styles[style.id] = style

    def _load_dir(self, path: Path, *, required: bool) -> list[Style]:
        found: list[Style] = []
        if not path.is_dir():
            if required:
                self._errors.append(f"style library missing: {path}")
            return found
        for style_json in sorted(path.glob("*/style.json")):
            try:
                found.append(load_style_file(style_json))
            except Exception as exc:  # pragma: no cover - surfaced via errors
                self._errors.append(f"{style_json}: {exc}")
        return found

    # -- queries ----------------------------------------------------------

    @property
    def errors(self) -> list[str]:
        return list(self._errors)

    def __len__(self) -> int:
        return len(self._styles)

    def __iter__(self):
        return iter(self.sorted())

    def all(self) -> list[Style]:
        return sorted(self._styles.values(), key=lambda style: (style.category, style.id))

    def sorted(self) -> list[Style]:
        return self.all()

    def get(self, style_id: str) -> Style:
        key = slugify(style_id)
        if key in self._styles:
            return self._styles[key]
        # Allow lookup by display name, exactly, then loosely.
        for style in self._styles.values():
            if style.name.lower() == style_id.strip().lower():
                return style
        raise KeyError(f"unknown style {style_id!r}; try `aiof styles search`")

    def categories(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for style in self._styles.values():
            counts[style.category] = counts.get(style.category, 0) + 1
        return dict(sorted(counts.items()))

    def search(
        self,
        query: str = "",
        *,
        category: str | None = None,
        tag: str | None = None,
        engine: str | None = None,
    ) -> list[Style]:
        query_tokens = _tokens(query)
        results: list[tuple[float, Style]] = []
        for style in self._styles.values():
            if category and style.category != category:
                continue
            if tag and tag.lower() not in {t.lower() for t in style.tags}:
                continue
            if engine and engine not in style.render.engines:
                continue
            if not query_tokens:
                results.append((0.0, style))
                continue
            haystack = " ".join(
                [
                    style.id.replace("-", " "),
                    style.name,
                    style.category,
                    style.summary,
                    " ".join(style.tags),
                    " ".join(style.best_for),
                ]
            )
            score = len(query_tokens & _tokens(haystack))
            if score:
                results.append((float(score), style))
        return [style for _, style in sorted(results, key=lambda item: (-item[0], item[1].id))]

    def auto_select(
        self,
        brief: str,
        *,
        category: str | None = None,
        available_engines: Iterable[str] | None = None,
        limit: int = 3,
    ) -> list[StyleMatch]:
        """Rank styles for a natural-language brief, with human-readable reasons.

        Heuristic, deterministic and offline. An LLM agent may override the
        result, but the default path never needs one.
        """
        tokens = _tokens(brief)
        engines = set(available_engines or [])
        matches: list[StyleMatch] = []

        for style in self._styles.values():
            if category and style.category != category:
                continue
            score = 0.0
            reasons: list[str] = []

            tag_hits = tokens & {t.lower() for t in style.tags}
            if tag_hits:
                score += 1.6 * len(tag_hits)
                reasons.append("tags match: " + ", ".join(sorted(tag_hits)))

            text_tokens = _tokens(" ".join([style.name, style.summary, " ".join(style.best_for), style.category.replace("-", " ")]))
            text_hits = tokens & text_tokens
            if text_hits:
                score += 0.8 * len(text_hits)
                reasons.append("described as: " + ", ".join(sorted(text_hits)))

            for word, hint in OUTCOME_HINTS.items():
                if word in tokens:
                    if style.category in hint["categories"]:
                        score += hint["weight"]
                        reasons.append(f"fits a {word} brief")
                    if set(style.render.engines) & set(hint["engines"]):
                        score += hint["weight"] * 0.35

            if engines:
                if set(style.render.engines) & engines:
                    score += 0.7
                    reasons.append("engine available here")
                else:
                    score -= 1.5

            # Deterministic tie-break: shorter, calmer styles first.
            score += 0.01 * (200 - style.audio.bpm)
            matches.append(StyleMatch(style=style, score=score, reasons=reasons or ["default library pick"]))

        matches.sort(key=lambda match: (-match.score, match.style.id))
        return matches[:limit]

    # -- custom styles ----------------------------------------------------

    def custom_path(self, style_id: str) -> Path:
        return self.user_dir / slugify(style_id) / "style.json"

    def save_custom(self, style: Style | dict[str, Any], *, overwrite: bool = False) -> Path:
        payload = style.to_dict() if isinstance(style, Style) else validate_style(style).to_dict()
        target = self.custom_path(payload["id"])
        if target.exists() and not overwrite:
            raise FileExistsError(f"user style {payload['id']!r} already exists; pass overwrite=True")
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        self._styles[payload["id"]] = validate_style(payload)
        return target

    def delete_custom(self, style_id: str) -> None:
        target = self.custom_path(style_id).parent
        if not target.is_dir() or self.user_dir not in target.parents and target.parent != self.user_dir:
            raise KeyError(f"no user style {style_id!r}")
        shutil.rmtree(target)
        self._styles.pop(slugify(style_id), None)

    def is_custom(self, style_id: str) -> bool:
        return self.custom_path(style_id).is_file()

    # -- reporting --------------------------------------------------------

    def stats(self) -> dict[str, Any]:
        return {
            "total": len(self._styles),
            "categories": self.categories(),
            "custom": sum(1 for style in self._styles.values() if self.is_custom(style.id)),
            "errors": self.errors,
        }

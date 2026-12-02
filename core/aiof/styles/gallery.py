"""Static, self-contained style gallery.

The gallery is one HTML file plus the preview PNGs, so it opens from the
filesystem with no server and no network. Every card is generated from the
style's own definition: preview image, palette swatches, palette hexes,
engines, audio feel and the searchable text. Nothing is hand-written, which is
what keeps the gallery honest as styles are added or changed.
"""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from ..paths import STYLE_GALLERY_DIR, STYLE_PREVIEW_DIR
from .schema import Style

CATEGORY_LABELS = {
    "documentary": "Documentary",
    "cinematic": "Cinematic",
    "painting": "Watercolour & Painting",
    "sketch": "Sketch & Whiteboard",
    "illustration": "Illustration",
    "cartoon": "Cartoon & Animation",
    "motion-graphics": "Motion Graphics",
    "typography": "Typography",
    "environment": "2D & 3D Worlds",
    "miniature": "Miniature",
    "map": "Maps & Geography",
    "dataviz": "Data Visualisation",
    "scientific": "Scientific",
    "simulation": "Simulation",
    "experimental": "Experimental",
}

_CSS = """
:root{color-scheme:dark light}
*{box-sizing:border-box}
body{margin:0;font:16px/1.5 "Segoe UI",system-ui,sans-serif;background:#111214;color:#e9e9e6}
header{padding:40px 32px 24px;border-bottom:1px solid #2a2c30}
h1{margin:0 0 6px;font-size:28px;letter-spacing:-.01em}
header p{margin:0;color:#a3a6ab;max-width:70ch}
.controls{display:flex;flex-wrap:wrap;gap:10px;padding:20px 32px;position:sticky;top:0;background:#141518ee;backdrop-filter:blur(8px);border-bottom:1px solid #2a2c30;z-index:5}
input[type=search]{flex:1 1 260px;min-width:200px;padding:10px 12px;border-radius:8px;border:1px solid #34373c;background:#1a1c1f;color:inherit;font-size:15px}
button{font:inherit;font-size:14px;padding:8px 12px;border-radius:999px;border:1px solid #34373c;background:#1a1c1f;color:#c9ccd1;cursor:pointer}
button[aria-pressed=true]{background:#e9e9e6;color:#111214;border-color:#e9e9e6}
.count{color:#8b8f95;font-size:14px;align-self:center;margin-left:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:20px;padding:28px 32px 64px}
.card{border:1px solid #2a2c30;border-radius:12px;overflow:hidden;background:#17191c;display:flex;flex-direction:column}
.card img{width:100%;display:block;aspect-ratio:16/9;object-fit:cover;background:#000}
.card .body{padding:14px 16px 18px;display:flex;flex-direction:column;gap:8px}
.card h2{margin:0;font-size:17px}
.cat{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:#8b8f95}
.sum{margin:0;color:#b9bcc1;font-size:14px}
.swatches{display:flex;gap:6px}
.sw{width:22px;height:22px;border-radius:5px;border:1px solid #00000055}
.meta{margin:0;font-family:Consolas,ui-monospace,monospace;font-size:11.5px;color:#83878d;word-break:break-word}
.tags{display:flex;flex-wrap:wrap;gap:5px}
.tag{font-size:11px;padding:2px 7px;border-radius:999px;background:#22252a;color:#a8acb2}
footer{padding:24px 32px 64px;color:#7e8288;font-size:13px;border-top:1px solid #2a2c30}
.empty{padding:48px 32px;color:#8b8f95}
"""

_JS = """
const cards=[...document.querySelectorAll('.card')];
const search=document.getElementById('q');
const chips=[...document.querySelectorAll('[data-cat]')];
const count=document.getElementById('count');
let cat='all';
function apply(){
  const q=search.value.trim().toLowerCase();
  let shown=0;
  for(const card of cards){
    const hay=card.dataset.text;
    const okCat=cat==='all'||card.dataset.category===cat;
    const okQ=!q||hay.includes(q);
    const ok=okCat&&okQ;
    card.hidden=!ok;
    if(ok)shown++;
  }
  count.textContent=shown+' of '+cards.length+' styles';
}
for(const chip of chips){
  chip.addEventListener('click',()=>{
    cat=chip.dataset.cat;
    for(const other of chips)other.setAttribute('aria-pressed',String(other===chip));
    apply();
  });
}
search.addEventListener('input',apply);
apply();
"""


def _search_text(style: Style) -> str:
    parts = [
        style.id,
        style.name,
        style.category,
        style.summary,
        " ".join(style.tags),
        " ".join(style.best_for),
        " ".join(style.render.engines),
        style.audio.mood,
        style.texture.kind,
        style.typography.family,
        style.composition.layout,
    ]
    return " ".join(parts).lower()


def _card(style: Style, preview_dir: Path, relative_root: str) -> str:
    image = preview_dir / f"{style.id}.png"
    src = f"{relative_root}/{html.escape(image.name)}"
    palette = style.palette
    swatches = "".join(
        f'<span class="sw" style="background:{html.escape(colour)}" title="{html.escape(colour)}"></span>'
        for colour in (
            palette.background,
            palette.ink,
            palette.primary,
            palette.accent,
            palette.highlight,
            palette.muted,
        )
    )
    tags = "".join(f'<span class="tag">{html.escape(tag)}</span>' for tag in style.tags)
    category = CATEGORY_LABELS.get(style.category, style.category)
    return f"""
    <article class="card" data-category="{html.escape(style.category)}" data-text="{html.escape(_search_text(style))}">
      <img src="{src}" alt="{html.escape(style.name)} style preview" loading="lazy" width="960" height="540">
      <div class="body">
        <span class="cat">{html.escape(category)}</span>
        <h2>{html.escape(style.name)}</h2>
        <p class="sum">{html.escape(style.summary)}</p>
        <div class="swatches">{swatches}</div>
        <p class="meta">{html.escape(style.id)} · {html.escape(", ".join(style.render.engines))} · {style.audio.bpm} bpm · {html.escape(style.audio.mix)}</p>
        <div class="tags">{tags}</div>
      </div>
    </article>"""


def render_gallery_html(
    styles: Iterable[Style],
    *,
    preview_dir: Path | None = None,
    relative_root: str = "../previews",
    title: str = "All in One Film — Style Library",
) -> str:
    style_list = sorted(styles, key=lambda style: (style.category, style.name))
    previews = Path(preview_dir or STYLE_PREVIEW_DIR)
    categories: dict[str, int] = {}
    for style in style_list:
        categories[style.category] = categories.get(style.category, 0) + 1

    chips = ['<button data-cat="all" aria-pressed="true">All</button>']
    for category, count in sorted(categories.items(), key=lambda item: CATEGORY_LABELS.get(item[0], item[0])):
        label = CATEGORY_LABELS.get(category, category)
        chips.append(
            f'<button data-cat="{html.escape(category)}" aria-pressed="false">{html.escape(label)} ({count})</button>'
        )

    cards = "".join(_card(style, previews, relative_root) for style in style_list)
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    total = len(style_list)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>{_CSS}</style>
</head>
<body>
<header>
  <h1>{html.escape(title)}</h1>
  <p>{total} original styles across {len(categories)} categories. Every preview is drawn from the style definition by the renderer in this repository, so nothing here is a stock image and each card is reproducible.</p>
</header>
<nav class="controls">
  <input id="q" type="search" placeholder="Search styles, tags, engines, mood…" aria-label="Search styles">
  {''.join(chips)}
  <span class="count" id="count">{total} of {total} styles</span>
</nav>
<main class="grid">{cards}
</main>
<footer>Generated {generated} by <code>core/aiof/styles/gallery.py</code>. Previews are 960×540 PNG rendered locally with Pillow; no network, no API, no cost.</footer>
<script>{_JS}</script>
</body>
</html>
"""


def build_gallery(
    styles: Iterable[Style],
    *,
    output_dir: Path | None = None,
    preview_dir: Path | None = None,
    name: str = "index.html",
) -> Path:
    target_dir = Path(output_dir or STYLE_GALLERY_DIR)
    previews = Path(preview_dir or STYLE_PREVIEW_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / name
    relative = Path(
        __import__("os").path.relpath(previews, target_dir)
    ).as_posix()
    html_text = render_gallery_html(styles, preview_dir=previews, relative_root=relative)
    target.write_text(html_text, encoding="utf-8")
    return target


def write_index(
    styles: Iterable[Style],
    *,
    output_dir: Path | None = None,
) -> Path:
    """Write ``styles/index.json``: the machine-readable catalog."""
    style_list = sorted(styles, key=lambda style: (style.category, style.id))
    target_dir = Path(output_dir or STYLE_GALLERY_DIR).parent
    target = target_dir / "index.json"
    payload = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(style_list),
        "categories": {},
        "styles": [
            {
                "id": style.id,
                "name": style.name,
                "category": style.category,
                "summary": style.summary,
                "tags": style.tags,
                "engines": style.render.engines,
                "preview": f"previews/{style.id}.png",
                "style_file": f"library/{style.id}/style.json",
            }
            for style in style_list
        ],
    }
    counts: dict[str, int] = {}
    for style in style_list:
        counts[style.category] = counts.get(style.category, 0) + 1
    payload["categories"] = dict(sorted(counts.items()))
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target

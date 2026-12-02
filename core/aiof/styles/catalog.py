"""Authoring source for the All in One Film style library.

Every style here is written from scratch for this repository. Nothing is copied
from another project's style prompts, documentation, images or demo material;
the parameters below are the complete, executable definition each renderer
reads. :mod:`scripts.aiof.build_style_library` turns this table into one JSON
file per style, validates it against ``styles/schema/style.schema.json``, renders
a reproducible preview and rebuilds the gallery.

Adding a style means adding one ``S(...)`` line and re-running the build.
"""

from __future__ import annotations

from typing import Any

STYLE_VERSION = 1


def _rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#%02X%02X%02X" % tuple(max(0, min(255, round(c))) for c in rgb)


def _luminance(value: str) -> float:
    r, g, b = (channel / 255 for channel in _rgb(value))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def mix(a: str, b: str, amount: float) -> str:
    """Mix two hex colours; amount 0 returns a, 1 returns b."""
    ar, ag, ab = _rgb(a)
    br, bg, bb = _rgb(b)
    return _hex((ar + (br - ar) * amount, ag + (bg - ag) * amount, ab + (bb - ab) * amount))


# Per-category defaults. A style may override any of them.
CATEGORY_DEFAULTS: dict[str, dict[str, Any]] = {
    "documentary": dict(
        easing="ease-out", entrance="fade", camera="drift", transition="dissolve",
        tempo=0.9, layout="lower-third", density=0.45, margin=0.08, border=0.0,
        engines=["footage", "procedural"], effects=["grain"], mix="warm",
        instruments=["piano", "cello"],
    ),
    "cinematic": dict(
        easing="ease-in-out", entrance="fade", camera="push-in", transition="dissolve",
        tempo=0.8, layout="full-bleed", density=0.35, margin=0.05, border=0.0,
        engines=["procedural", "footage", "threejs"], effects=["vignette", "bloom"],
        mix="dense", instruments=["strings", "low brass", "drums"],
    ),
    "painting": dict(
        easing="ease-out", entrance="fade", camera="drift", transition="dissolve",
        tempo=0.7, layout="poster", density=0.4, margin=0.07, border=0.02,
        engines=["procedural"], effects=["texture"], mix="ambient",
        instruments=["felt piano", "cello"],
    ),
    "sketch": dict(
        easing="linear", entrance="draw", camera="static", transition="cut",
        tempo=1.0, layout="editorial", density=0.5, margin=0.09, border=0.0,
        engines=["procedural", "remotion"], effects=["texture"], mix="sparse",
        instruments=["marimba", "pencil"],
    ),
    "illustration": dict(
        easing="ease-out", entrance="slide-up", camera="drift", transition="dissolve",
        tempo=0.9, layout="editorial", density=0.55, margin=0.08, border=0.02,
        engines=["procedural", "remotion"], effects=["texture"], mix="warm",
        instruments=["nylon guitar", "celesta", "strings"],
    ),
    "cartoon": dict(
        easing="spring", entrance="scale", camera="parallax", transition="cut",
        tempo=1.25, layout="full-bleed", density=0.5, margin=0.05, border=0.0,
        engines=["threejs", "procedural"], effects=["ink", "dof", "bloom"],
        mix="dense", instruments=["pizzicato", "tuba", "glockenspiel", "snare"],
    ),
    "motion-graphics": dict(
        easing="spring", entrance="scale", camera="static", transition="wipe",
        tempo=1.2, layout="grid", density=0.55, margin=0.09, border=0.0,
        engines=["procedural", "remotion", "hyperframes"], effects=["clean"],
        mix="percussive", instruments=["synth bass", "clicks", "pads"],
    ),
    "typography": dict(
        easing="ease-in-out", entrance="slide-left", camera="drift", transition="cut",
        tempo=1.3, layout="centered", density=0.3, margin=0.1, border=0.0,
        engines=["procedural", "remotion", "hyperframes"], effects=["clean"],
        mix="sparse", instruments=["sub bass", "hi-hat", "typing"],
    ),
    "environment": dict(
        easing="ease-in-out", entrance="fade", camera="parallax", transition="dissolve",
        tempo=0.85, layout="full-bleed", density=0.4, margin=0.04, border=0.0,
        engines=["threejs", "procedural"], effects=["dof", "bloom", "fog"],
        mix="ambient", instruments=["synth pads", "flute", "field recordings"],
    ),
    "miniature": dict(
        easing="ease-out", entrance="scale", camera="push-in", transition="dissolve",
        tempo=0.95, layout="full-bleed", density=0.5, margin=0.05, border=0.0,
        engines=["threejs", "procedural"], effects=["dof", "bloom"],
        mix="warm", instruments=["music box", "celesta", "pizzicato"],
    ),
    "map": dict(
        easing="ease-out", entrance="wipe", camera="drift", transition="dissolve",
        tempo=1.0, layout="full-bleed", density=0.45, margin=0.06, border=0.01,
        engines=["procedural", "remotion"], effects=["clean"], mix="sparse",
        instruments=["pulse", "strings", "ticks"],
    ),
    "dataviz": dict(
        easing="ease-out", entrance="scale", camera="static", transition="wipe",
        tempo=1.1, layout="grid", density=0.6, margin=0.08, border=0.0,
        engines=["procedural", "remotion"], effects=["clean"], mix="percussive",
        instruments=["clicks", "marimba", "bass"],
    ),
    "scientific": dict(
        easing="linear", entrance="draw", camera="static", transition="cut",
        tempo=0.9, layout="editorial", density=0.55, margin=0.08, border=0.0,
        engines=["procedural", "remotion"], effects=["clean"], mix="ambient",
        instruments=["drone", "glass", "ticks"],
    ),
    "simulation": dict(
        easing="linear", entrance="none", camera="drift", transition="dissolve",
        tempo=1.0, layout="full-bleed", density=0.5, margin=0.05, border=0.0,
        engines=["procedural", "threejs"], effects=["clean"], mix="ambient",
        instruments=["drone", "pulse", "noise"],
    ),
    "experimental": dict(
        easing="step", entrance="wipe", camera="handheld", transition="flash",
        tempo=1.4, layout="full-bleed", density=0.6, margin=0.04, border=0.0,
        engines=["procedural", "hyperframes"], effects=["glitch", "grain"],
        mix="dense", instruments=["broken synth", "tape", "drums"],
    ),
}

STYLES: list[dict[str, Any]] = []


def S(
    slug: str,
    name: str,
    category: str,
    summary: str,
    bg: str,
    ink: str,
    primary: str,
    accent: str,
    texture: str,
    texture_strength: float,
    family: str,
    weight: int,
    case: str,
    motif: str,
    bpm: int,
    mood: str,
    tags: list[str],
    best_for: list[str],
    *,
    engines: list[str] | None = None,
    layout: str | None = None,
    effects: list[str] | None = None,
    layers: list[str] | None = None,
    scene_preset: str | None = None,
    blur: float = 0.0,
    vignette: float | None = None,
    tracking: float | None = None,
    scale: float = 1.0,
    density: float | None = None,
    texture_scale: float = 1.0,
) -> None:
    defaults = CATEGORY_DEFAULTS[category]
    engines = engines or list(defaults["engines"])
    effects = effects or list(defaults["effects"])
    layout = layout or defaults["layout"]
    scene_preset = scene_preset or f"{category}-{motif}"
    if vignette is None:
        # Light backgrounds get a whisper of a vignette; dark ones can take
        # a real falloff without turning muddy.
        vignette = 0.10 if _luminance(bg) > 0.55 else 0.30
    density_value = defaults["density"] if density is None else density
    layers = layers or ["background", "motif", "texture", "type"]

    STYLES.append(
        {
            "id": slug,
            "name": name,
            "version": STYLE_VERSION,
            "category": category,
            "tags": tags,
            "summary": summary,
            "best_for": best_for,
            "palette": {
                "background": bg,
                "ink": ink,
                "primary": primary,
                "accent": accent,
                "highlight": mix(accent, "#FFFFFF", 0.45),
                "muted": mix(bg, ink, 0.55),
            },
            "texture": {
                "kind": texture,
                "strength": texture_strength,
                "scale": texture_scale,
                "blur_px": blur,
                "vignette": vignette,
            },
            "typography": {
                "family": family,
                "heading_weight": weight,
                "tracking_em": defaults.get("tracking", 0.0) if tracking is None else tracking,
                "case": case,
                "scale": scale,
            },
            "motion": {
                "easing": defaults["easing"],
                "entrance": defaults["entrance"],
                "camera": defaults["camera"],
                "transition": defaults["transition"],
                "tempo": defaults["tempo"],
            },
            "composition": {
                "layout": layout,
                "density": density_value,
                "margin": defaults["margin"],
                "border": defaults["border"],
            },
            "render": {
                "engines": engines,
                "layers": layers,
                "effects": effects,
                "scene_preset": scene_preset,
            },
            "audio": {
                "mood": mood,
                "bpm": bpm,
                "instruments": list(defaults["instruments"]),
                "mix": defaults["mix"],
            },
            "preview": {
                "headline": name,
                "subhead": summary,
                "motif": motif,
            },
            "provenance": {
                "author": "All in One Film",
                "license": "AGPL-3.0-or-later",
                "derived_from": "original",
                "notes": "Independently authored parameters; no upstream style prompt or asset reused.",
            },
        }
    )


# --------------------------------------------------------------------------
# 01. Documentary and newsreel (8)
# --------------------------------------------------------------------------
S("dust-and-paper", "Dust and Paper", "documentary",
  "Grainy archive plates, a typewriter voice and a slow archival push.",
  "#15120F", "#F1E7D3", "#C39A4E", "#8A5A32", "grain", 0.55, "serif", 700, "upper",
  "arch", 72, "elegiac", ["archive", "history", "grain", "sepi"], ["historical documentary", "archive-led essay"],
  engines=["footage", "procedural"], scene_preset="archive-plate")
S("night-newsreel", "Night Newsreel", "documentary",
  "Monochrome newsreel with hard titles and projector flicker.",
  "#0B0B0C", "#F4F4F0", "#B9B9B2", "#E0C36A", "scanline", 0.4, "display", 800, "upper",
  "stripes", 84, "urgent", ["newsreel", "mono", "flicker"], ["news recap", "retro report"],
  engines=["footage", "procedural"], effects=["grain"], scene_preset="newsreel")
S("field-notes", "Field Notes", "documentary",
  "Naturalist documentary: cream paper, fern green, specimen labels.",
  "#F2EDE1", "#23281F", "#3F6B44", "#B5763A", "paper", 0.35, "serif", 600, "title",
  "contour", 76, "patient", ["nature", "science", "paper"], ["nature documentary", "field science"],
  engines=["footage", "procedural"], layout="editorial")
S("river-chronicle", "River Chronicle", "documentary",
  "Long-form documentary in river blues and sand, wide and unhurried.",
  "#10222B", "#E9EFEA", "#4C8FA8", "#D9B382", "none", 0.0, "sans", 500, "title",
  "waves", 68, "flowing", ["water", "longform", "calm"], ["geography essay", "environmental documentary"])
S("testimony", "Testimony", "documentary",
  "Charcoal interview frames lit by one amber lamp.",
  "#191715", "#EDE6DC", "#A65E3A", "#E0A458", "noise", 0.3, "serif", 500, "title",
  "window", 70, "intimate", ["interview", "portrait", "warm"], ["interview-led film", "oral history"])
S("city-ledger", "City Ledger", "documentary",
  "Urban documentary in slate and taxi yellow, built from columns and grids.",
  "#1D2226", "#EDEDE6", "#C9A227", "#5E8AA8", "grain", 0.3, "sans", 600, "upper",
  "grid", 96, "restless", ["city", "urban", "grid"], ["urban documentary", "civic explainer"])
S("frontline-radio", "Frontline Radio", "documentary",
  "Olive dispatch, red alerts and a radio-tower silhouette.",
  "#22241A", "#EAE6D6", "#7C8A4A", "#C0392B", "scanline", 0.45, "mono", 500, "upper",
  "rays", 100, "tense", ["war", "radio", "signal"], ["conflict history", "dispatch story"])
S("cold-open-archival", "Cold Open Archival", "documentary",
  "Navy cold open, white dossier type, one decisive red stamp.",
  "#0E1A26", "#F2F4F5", "#2E6E8E", "#C8442E", "grain", 0.28, "mono", 600, "upper",
  "blueprint", 80, "deliberate", ["dossier", "cold-open", "navy"], ["investigation", "cold open"])

# --------------------------------------------------------------------------
# 02. Cinematic and film (8)
# --------------------------------------------------------------------------
S("ember-trailer", "Ember Trailer", "cinematic",
  "Black trailer frame, ember orange, smoke and a hard push-in.",
  "#080706", "#F6F0E8", "#E2571E", "#F0A34A", "bloom", 0.5, "display", 900, "upper",
  "horizon", 60, "epic", ["trailer", "epic", "fire"], ["trailer", "teaser", "launch film"],
  engines=["procedural", "footage", "threejs"], scene_preset="trailer-ember")
S("teal-noir", "Teal Noir", "cinematic",
  "Night city noir: teal shadow, sodium amber, rain on glass.",
  "#0A1416", "#E6EEE9", "#2E7D7A", "#E3A857", "frost", 0.35, "sans", 600, "title",
  "rain", 66, "brooding", ["noir", "rain", "night"], ["crime story", "mood piece"],
  engines=["footage", "procedural"])
S("desert-scope", "Desert Scope", "cinematic",
  "Anamorphic desert: bleached sand, deep shade, one long horizon.",
  "#D9B37D", "#2A1F18", "#9C5B32", "#F2D7A6", "grain", 0.4, "display", 700, "upper",
  "dunes", 58, "austere", ["desert", "western", "wide"], ["western", "travel film"])
S("neon-rain", "Neon Rain", "cinematic",
  "Cyberpunk downpour in magenta and cyan over wet asphalt.",
  "#0A0614", "#EDEAF7", "#D92E9C", "#33C6C0", "bloom", 0.6, "display", 800, "upper",
  "circuit", 110, "electric", ["cyberpunk", "neon", "future"], ["sci-fi short", "tech launch"],
  engines=["procedural", "threejs"])
S("winter-static", "Winter Static", "cinematic",
  "Snow-white drama with blue shadow and held breath.",
  "#EEF2F6", "#1B2733", "#7DA0BE", "#C9D9E6", "frost", 0.5, "serif", 500, "title",
  "peaks", 62, "still", ["snow", "cold", "quiet"], ["winter story", "quiet drama"])
S("golden-hour", "Golden Hour", "cinematic",
  "Cream light, warm grain and a slow drifting camera.",
  "#F5E3C4", "#33241A", "#D08A3E", "#F7C979", "grain", 0.45, "serif", 500, "title",
  "sun", 64, "nostalgic", ["warm", "romance", "sun"], ["romance", "memory film"])
S("monolith", "Monolith", "cinematic",
  "Hard sci-fi minimalism: black field, white slab, one red line.",
  "#050506", "#F4F4F4", "#B8BCC2", "#D8232A", "none", 0.0, "sans", 700, "upper",
  "blocks", 54, "severe", ["scifi", "minimal", "monolith"], ["sci-fi concept", "architecture film"])
S("handheld-truth", "Handheld Truth", "cinematic",
  "Vérité grey-green with imperfect framing and honest grain.",
  "#1E2420", "#E8E9E2", "#6E8B6A", "#C4A66A", "grain", 0.6, "mono", 400, "title",
  "window", 74, "raw", ["verite", "handheld", "real"], ["street documentary", "behind the scenes"])

# --------------------------------------------------------------------------
# 03. Watercolour and painting (7)
# --------------------------------------------------------------------------
S("wet-forest", "Wet Forest", "painting",
  "Watercolour woodland: bleeding greens, wet edges, paper breathing through.",
  "#F7F3E8", "#20372C", "#4E7D5A", "#A8C686", "watercolor", 0.7, "serif", 500, "title",
  "peaks", 70, "verdant", ["watercolor", "forest", "soft"], ["nature story", "gentle explainer"])
S("oil-harbor", "Oil Harbor", "painting",
  "Thick oil impasto: harbour blues, ochre docks, palette-knife light.",
  "#1B2A36", "#EFE6D2", "#3F6C86", "#D9A05B", "canvas", 0.65, "serif", 600, "title",
  "waves", 66, "saltlit", ["oil", "harbour", "texture"], ["maritime story", "art-led film"])
S("gouache-market", "Gouache Market", "painting",
  "Opaque gouache market: coral awnings, chalky light, flat colour blocks.",
  "#F1E4CF", "#2B2119", "#DB6B4B", "#3F8C86", "canvas", 0.45, "sans", 600, "title",
  "arch", 92, "lively", ["gouache", "market", "warm"], ["food film", "travel illustration"])
S("ink-mountain", "Ink Mountain", "painting",
  "Sumi ink mountains with one red seal and a paper-white sky.",
  "#F6F3EB", "#121212", "#3A3A3A", "#B23A2B", "inkbleed", 0.55, "serif", 500, "title",
  "peaks", 52, "contemplative", ["ink", "mountain", "east"], ["fable", "meditation", "landscape"])
S("pastel-dawn", "Pastel Dawn", "painting",
  "Soft pastel dawn: peach, lavender and a low blurred sun.",
  "#F3E6EF", "#3B3040", "#E39AA8", "#8E7CC3", "paper", 0.5, "sans", 400, "title",
  "sun", 60, "tender", ["pastel", "dawn", "soft"], ["wellness", "children", "calm"])
S("fresco-wall", "Fresco Wall", "painting",
  "Cracked fresco plaster, terracotta pigment, aged by centuries.",
  "#E4CDA9", "#3B2A1E", "#A65A34", "#6E7B4B", "paper", 0.7, "serif", 600, "upper",
  "arch", 62, "ancient", ["fresco", "history", "plaster"], ["history explainer", "myth"])
S("palette-knife", "Palette Knife", "painting",
  "Abstract impasto slabs with hard edges and saturated colour.",
  "#22201F", "#F2EDE4", "#E0533B", "#2E86AB", "canvas", 0.8, "display", 700, "upper",
  "blocks", 100, "bold", ["abstract", "impasto", "colour"], ["art film", "title sequence"])

# --------------------------------------------------------------------------
# 04. Sketch and whiteboard (7)
# --------------------------------------------------------------------------
S("whiteboard-room", "Whiteboard Room", "sketch",
  "Marker on whiteboard, blue and black, drawn stroke by stroke.",
  "#FAFAF8", "#1F2933", "#2B6CB0", "#E53E3E", "none", 0.0, "hand", 500, "title",
  "ladder", 90, "friendly", ["whiteboard", "explainer", "marker"], ["explainer", "teaching"],
  engines=["procedural", "remotion"])
S("chalk-lesson", "Chalk Lesson", "sketch",
  "Green board, chalk dust, a lesson written by hand.",
  "#1F332B", "#F1EFE4", "#D9D3B8", "#E3B04B", "chalk", 0.6, "hand", 500, "title",
  "grid", 84, "scholarly", ["chalk", "classroom", "board"], ["lesson", "maths explainer"])
S("pencil-margin", "Pencil Margin", "sketch",
  "Graphite notes in a paper margin, smudged and corrected.",
  "#F4F1E9", "#2C2C2C", "#6B6B6B", "#C05A3E", "paper", 0.4, "hand", 400, "title",
  "hatch", 76, "studious", ["pencil", "notes", "sketch"], ["process explainer", "notebook story"])
S("marker-wall", "Marker Wall", "sketch",
  "Bold marker on kraft paper, highlighter yellow, fast confidence.",
  "#D8C3A0", "#23201C", "#D94F2B", "#F2C230", "paper", 0.55, "hand", 700, "upper",
  "stripes", 104, "energetic", ["marker", "workshop", "bold"], ["workshop", "ideation"])
S("blueprint-desk", "Blueprint Desk", "sketch",
  "Cyanotype blueprint with white technical lines and dimension marks.",
  "#123A5C", "#E8F1F5", "#87C5E0", "#F2C879", "grid", 0.5, "mono", 500, "upper",
  "blueprint", 78, "precise", ["blueprint", "technical", "plan"], ["architecture", "engineering"],
  engines=["procedural", "remotion"])
S("one-line-story", "One Line Story", "sketch",
  "A single unbroken line telling the whole story on warm white.",
  "#FBF8F1", "#1A1A1A", "#1A1A1A", "#D46A4C", "none", 0.0, "hand", 400, "title",
  "spiral", 72, "playful", ["line", "minimal", "drawing"], ["short story", "poetic explainer"])
S("sketchbook-travel", "Sketchbook Travel", "sketch",
  "Ink and wash travel notes with a stamp and a torn edge.",
  "#F2EBDC", "#2A2B2E", "#4B6E8A", "#B4553B", "watercolor", 0.45, "hand", 500, "title",
  "horizon", 82, "wandering", ["travel", "sketchbook", "wash"], ["travelogue", "diary"])

# --------------------------------------------------------------------------
# 05. Traditional illustration (7)
# --------------------------------------------------------------------------
S("storybook-gouache", "Storybook Gouache", "illustration",
  "Children's book gouache: rounded shapes, warm cream, gentle wonder.",
  "#FBF1D9", "#2E2A26", "#D97742", "#5C8D6A", "canvas", 0.4, "serif", 700, "title",
  "sun", 88, "wonder", ["storybook", "children", "warm"], ["children's story", "fable"])
S("woodcut-tale", "Woodcut Tale", "illustration",
  "Carved woodcut lines, black ink, one rust-red plate.",
  "#EFE7D6", "#141210", "#141210", "#A6402C", "inkbleed", 0.6, "serif", 700, "upper",
  "hatch", 70, "folk", ["woodcut", "folk", "print"], ["folk tale", "legend"])
S("paper-cut-scene", "Paper Cut Scene", "illustration",
  "Layered paper cut-outs with soft drop shadows and deep stacks.",
  "#F5EDE0", "#22201E", "#3E6B7A", "#D98C4A", "paper", 0.35, "sans", 600, "title",
  "peaks", 74, "crafted", ["paper", "layers", "craft"], ["storybook", "craft explainer"])
S("stencil-poster", "Stencil Poster", "illustration",
  "Screenprint stencil: two inks, slight misregistration, bold silhouette.",
  "#E8DCC8", "#171717", "#C63C2F", "#2C6E63", "riso", 0.5, "display", 800, "upper",
  "blocks", 96, "protest", ["stencil", "poster", "print"], ["campaign", "history of dissent"])
S("botanical-plate", "Botanical Plate", "illustration",
  "Scientific botanical plate: fine hatching, Latin labels, aged cream.",
  "#F4EEDC", "#2B3327", "#4F6B3A", "#8E6B4A", "paper", 0.45, "serif", 500, "title",
  "contour", 64, "exact", ["botanical", "science", "plate"], ["plant science", "natural history"])
S("retro-ad", "Retro Ad", "illustration",
  "Mid-century advertising: flat shapes, limited ink, confident slogan.",
  "#EFE3C8", "#24303A", "#D24B3E", "#2E7C8C", "halftone", 0.4, "display", 700, "upper",
  "rays", 108, "optimistic", ["retro", "advertising", "midcentury"], ["brand story", "retro spoof"])
S("linocut-field", "Linocut Field", "illustration",
  "Rough linocut field: carved texture, earthen ink, heavy pressure.",
  "#E9DFC9", "#1C1A17", "#5A4A32", "#9E4B2C", "inkbleed", 0.55, "serif", 700, "upper",
  "dunes", 68, "earthy", ["linocut", "print", "earth"], ["rural story", "craft film"])

# --------------------------------------------------------------------------
# 06. Cartoon and animation (7)
# --------------------------------------------------------------------------
S("bean-town", "Bean Town", "cartoon",
  "Hand-inked bean characters walking a painted 3D town with real depth.",
  "#8FC3E8", "#241726", "#E8734A", "#3F7F5F", "none", 0.0, "sans", 700, "title",
  "skyline", 112, "charming", ["cartoon", "3d", "town", "story"],
  ["animated story short", "explainer with characters"],
  engines=["threejs", "procedural"], effects=["ink", "dof", "bloom"], scene_preset="cartoon-town")
S("saturday-cel", "Saturday Cel", "cartoon",
  "Cel animation with painted backgrounds and flat character colour.",
  "#F2D9A8", "#201A16", "#D65A3A", "#3D7EA6", "grain", 0.25, "display", 700, "upper",
  "sun", 104, "bright", ["cel", "retro cartoon", "paint"], ["retro cartoon", "kids explainer"],
  engines=["procedural", "remotion"])
S("rubber-hose", "Rubber Hose", "cartoon",
  "1930s rubber-hose limbs, pie-cut eyes, dancing on a beat.",
  "#EDE6D6", "#141414", "#141414", "#C0392B", "grain", 0.5, "display", 800, "upper",
  "rings", 118, "zany", ["1930s", "rubberhose", "dance"], ["music video", "retro comedy"],
  engines=["procedural"])
S("pixel-quest", "Pixel Quest", "cartoon",
  "16-bit pixel adventure: limited palette, hard edges, tile world.",
  "#1B1B2F", "#F4F4E8", "#F2A03D", "#4FA3A5", "dither", 0.7, "mono", 700, "upper",
  "stairs", 120, "adventurous", ["pixel", "retro game", "tiles"], ["game story", "retro explainer"])
S("clay-buddies", "Clay Buddies", "cartoon",
  "Claymation softness: thumbprints, felt light, tiny sets.",
  "#F0E2CC", "#2B2520", "#C97B4A", "#6C8F5E", "noise", 0.4, "sans", 600, "title",
  "dunes", 98, "tactile", ["clay", "stop motion", "soft"], ["craft story", "kids story"])
S("comic-panel", "Comic Panel", "cartoon",
  "Comic page rhythm: panels, gutters, halftone dots, bold captions.",
  "#F7F1DD", "#171717", "#D8402F", "#2A6FA8", "halftone", 0.65, "display", 800, "upper",
  "grid", 106, "punchy", ["comic", "panels", "halftone"], ["true story", "history short"])
S("doodle-squad", "Doodle Squad", "cartoon",
  "Doodle characters on ruled paper, improvised and alive.",
  "#FCFAF2", "#232323", "#2B6CB0", "#E0A32E", "none", 0.0, "hand", 500, "title",
  "nodes", 100, "loose", ["doodle", "characters", "hand"], ["fun explainer", "social short"],
  engines=["procedural", "remotion"])

# --------------------------------------------------------------------------
# 07. Motion graphics (7)
# --------------------------------------------------------------------------
S("swiss-grid", "Swiss Grid", "motion-graphics",
  "Twelve columns, one signal red, every element on the baseline.",
  "#F2F0EA", "#111111", "#D8261C", "#111111", "none", 0.0, "sans", 700, "upper",
  "grid", 120, "rational", ["swiss", "grid", "minimal"], ["corporate explainer", "data story"])
S("bauhaus-blocks", "Bauhaus Blocks", "motion-graphics",
  "Primary shapes in primary colours, arranged like a poster that moves.",
  "#F0E9D8", "#1A1A1A", "#D93A2B", "#1F5FA8", "paper", 0.25, "sans", 700, "upper",
  "blocks", 116, "constructive", ["bauhaus", "shapes", "primary"], ["design story", "art explainer"])
S("kinetic-stack", "Kinetic Stack", "motion-graphics",
  "Stacked words snapping into place, one idea per beat.",
  "#0F0F12", "#F7F7F2", "#4ED9C4", "#F2C14E", "none", 0.0, "sans", 800, "upper",
  "stripes", 124, "driving", ["kinetic type", "beat", "stack"], ["manifesto", "social hook"],
  engines=["procedural", "hyperframes", "remotion"])
S("glass-interface", "Glass Interface", "motion-graphics",
  "Frosted panels over a soft gradient, product-UI clean.",
  "#E8EEF7", "#17202A", "#3B7DD8", "#8E6BD8", "frost", 0.3, "sans", 600, "title",
  "rings", 110, "modern", ["ui", "glass", "product"], ["product demo", "app explainer"],
  engines=["procedural", "remotion", "hyperframes"])
S("iso-flow", "Iso Flow", "motion-graphics",
  "Isometric diagram blocks connected by animated routes.",
  "#F4F6F2", "#1E2A26", "#2F8F83", "#E0A03A", "none", 0.0, "sans", 600, "title",
  "orbit", 100, "systematic", ["isometric", "diagram", "process"], ["system explainer", "architecture"])
S("signal-bars", "Signal Bars", "motion-graphics",
  "Equaliser bars and waveforms driving the frame.",
  "#0D1117", "#E6EDF3", "#3FB950", "#58A6FF", "scanline", 0.2, "mono", 600, "upper",
  "waves", 128, "pulsing", ["audio", "bars", "data"], ["music visual", "metrics story"])
S("paper-fold", "Paper Fold", "motion-graphics",
  "Flat paper panels folding to reveal the next idea.",
  "#F6F1E7", "#22201D", "#C96F3E", "#4B7A6B", "paper", 0.4, "sans", 600, "title",
  "arch", 94, "crafted", ["paper", "fold", "reveal"], ["explainer", "invitation"])

# --------------------------------------------------------------------------
# 08. Typography and kinetic text (6)
# --------------------------------------------------------------------------
S("mono-brief", "Mono Brief", "typography",
  "Terminal monospace briefing, one accent, zero decoration.",
  "#0C0C0D", "#EDEDE8", "#7BD88F", "#E5C07B", "scanline", 0.18, "mono", 500, "lower",
  "typeonly", 96, "clinical", ["mono", "terminal", "brief"], ["technical explainer", "dev story"],
  engines=["procedural", "remotion"])
S("poster-shout", "Poster Shout", "typography",
  "One enormous word per frame, cropped and unmissable.",
  "#E8462C", "#111111", "#F6E9D8", "#111111", "none", 0.0, "display", 900, "upper",
  "typeonly", 132, "loud", ["poster", "loud", "big type"], ["launch", "social ad"])
S("editorial-serif", "Editorial Serif", "typography",
  "Magazine spread: high-contrast serif, drop caps, generous leading.",
  "#FBF7EF", "#1D1C1A", "#8C2F26", "#3B5A6B", "paper", 0.3, "serif", 600, "title",
  "typeonly", 72, "considered", ["magazine", "serif", "editorial"], ["essay film", "interview"])
S("neon-sign", "Neon Sign", "typography",
  "Bent neon lettering glowing against wet brick.",
  "#120B10", "#FDEFF4", "#F23C8F", "#38D6E0", "bloom", 0.7, "display", 700, "upper",
  "typeonly", 114, "nocturnal", ["neon", "sign", "glow"], ["nightlife", "music promo"])
S("slab-headline", "Slab Headline", "typography",
  "Heavy slab headlines stamped on newsprint.",
  "#EFEAE0", "#161514", "#1F3A5F", "#A33B2A", "halftone", 0.35, "serif", 800, "upper",
  "typeonly", 88, "authoritative", ["slab", "newsprint", "headline"], ["news story", "sports"])
S("type-only-drift", "Type Only Drift", "typography",
  "Words drifting through depth, no imagery at all.",
  "#101418", "#E8EEF2", "#8FA9B8", "#D9A05B", "grain", 0.25, "sans", 500, "lower",
  "typeonly", 78, "drifting", ["type", "minimal", "depth"], ["poetry film", "title sequence"])

# --------------------------------------------------------------------------
# 09. 2D and 3D environments (6)
# --------------------------------------------------------------------------
S("low-poly-valley", "Low Poly Valley", "environment",
  "Faceted low-poly valley with flat shading and long shadows.",
  "#BBD9E8", "#25303A", "#5C8F6A", "#D9A05B", "none", 0.0, "sans", 600, "title",
  "peaks", 84, "open", ["lowpoly", "valley", "3d"], ["world flythrough", "game pitch"],
  engines=["threejs", "procedural"])
S("painted-village", "Painted Village", "environment",
  "Painted 3D village: textured walls, ink lines, warm windows.",
  "#9CC4DF", "#241726", "#D98C4A", "#4F7A5C", "canvas", 0.3, "sans", 600, "title",
  "skyline", 92, "homely", ["village", "painted", "storybook"], ["story setting", "world reveal"],
  engines=["threejs", "procedural"])
S("orbital-station", "Orbital Station", "environment",
  "Station interior in cold white, orbit blue and warning amber.",
  "#0A0F14", "#E7EDF2", "#4C8FD9", "#E8A33D", "none", 0.0, "sans", 500, "upper",
  "orbit", 76, "clinical", ["space", "station", "orbit"], ["space explainer", "sci-fi scene"],
  engines=["threejs", "procedural"])
S("canyon-flythrough", "Canyon Flythrough", "environment",
  "Red canyon walls passing a moving camera in deep perspective.",
  "#8C3B2A", "#F2D6B8", "#D97742", "#F2B872", "grain", 0.35, "display", 700, "upper",
  "tunnel", 82, "sweeping", ["canyon", "flythrough", "red"], ["landscape film", "travel"])
S("rainforest-canopy", "Rainforest Canopy", "environment",
  "Layered jungle canopy with dappled light and humid green depth.",
  "#0F2418", "#E4EFD9", "#4F9B5C", "#C9D96B", "noise", 0.3, "sans", 500, "title",
  "cells", 74, "alive", ["jungle", "green", "layers"], ["nature film", "ecology"])
S("underwater-reef", "Underwater Reef", "environment",
  "Reef blues with caustic light and slow drifting particles.",
  "#0A3A4A", "#E6F4F1", "#2E9CA8", "#E8B04A", "watercolor", 0.4, "sans", 500, "title",
  "waves", 68, "weightless", ["ocean", "reef", "blue"], ["marine science", "calm story"])

# --------------------------------------------------------------------------
# 10. Miniature worlds (6)
# --------------------------------------------------------------------------
S("tilt-shift-town", "Tilt Shift Town", "miniature",
  "A real town shrunk by tilt-shift focus and saturated colour.",
  "#C7D9E2", "#2A2E33", "#D98C4A", "#5C8F6A", "none", 0.0, "sans", 600, "title",
  "skyline", 90, "toylike", ["tiltshift", "town", "miniature"], ["city story", "whimsical explainer"],
  engines=["threejs", "procedural"], effects=["dof", "bloom"], blur=8.0)
S("tabletop-diorama", "Tabletop Diorama", "miniature",
  "A diorama on a wooden table with studio light and visible craft.",
  "#D9C4A5", "#2A241D", "#B5653C", "#4F7A63", "grain", 0.3, "sans", 600, "title",
  "arch", 86, "crafted", ["diorama", "table", "model"], ["concept story", "history scene"])
S("matchbox-city", "Matchbox City", "miniature",
  "Matchbox-scale streets with tiny cars and paper buildings.",
  "#EFE4CE", "#232019", "#C0392B", "#2E7C8C", "paper", 0.4, "sans", 700, "upper",
  "grid", 104, "playful", ["matchbox", "city", "toy"], ["kids explainer", "city planning"])
S("snow-globe", "Snow Globe", "miniature",
  "A scene inside glass: falling snow, curved highlights, quiet.",
  "#DCE8F2", "#243244", "#7FA8C9", "#E8EDF2", "frost", 0.45, "serif", 600, "title",
  "ripple", 62, "wistful", ["snowglobe", "glass", "quiet"], ["holiday story", "memory"])
S("model-railway", "Model Railway", "miniature",
  "Model railway countryside with painted hills and tiny signals.",
  "#C9DCC4", "#25301F", "#8C5A3C", "#C0392B", "canvas", 0.3, "serif", 600, "title",
  "peaks", 96, "nostalgic", ["railway", "model", "countryside"], ["journey story", "history of rail"])
S("dollhouse-cutaway", "Dollhouse Cutaway", "miniature",
  "A cutaway house with lit rooms and lives inside.",
  "#F0E0C8", "#2B2118", "#B5603C", "#3F6B7A", "paper", 0.3, "sans", 600, "title",
  "window", 80, "curious", ["dollhouse", "cutaway", "rooms"], ["family story", "architecture"])

# --------------------------------------------------------------------------
# 11. Maps and geography (6)
# --------------------------------------------------------------------------
S("atlas-route", "Atlas Route", "map",
  "An aged atlas with a drawn route and distance marks.",
  "#EFE6D2", "#2B2A26", "#B5653C", "#3F6B7A", "paper", 0.5, "serif", 600, "title",
  "contour", 72, "exploratory", ["map", "atlas", "route"], ["journey film", "history of travel"])
S("transit-lines", "Transit Lines", "map",
  "Transit diagram: coloured lines, station dots, clean geometry.",
  "#F5F5F0", "#1A1A1A", "#D93A2B", "#2A6FA8", "none", 0.0, "sans", 600, "upper",
  "nodes", 116, "systematic", ["transit", "network", "diagram"], ["city explainer", "network story"],
  engines=["procedural", "remotion"])
S("contour-relief", "Contour Relief", "map",
  "Topographic contours stacked into a relief you can read.",
  "#E9E3D2", "#2A2C25", "#7A8C4A", "#B5653C", "none", 0.0, "sans", 500, "title",
  "contour", 68, "precise", ["topography", "relief", "terrain"], ["geography", "landscape science"])
S("vintage-chart", "Vintage Chart", "map",
  "Hand-coloured vintage chart with sea monsters in the margin.",
  "#E8D9B8", "#2B2118", "#8C3B2A", "#3F5F7A", "paper", 0.6, "serif", 600, "title",
  "stars", 60, "romantic", ["vintage", "chart", "exploration"], ["age of exploration", "myth"])
S("satellite-sweep", "Satellite Sweep", "map",
  "Satellite imagery scanning across terrain with grid overlays.",
  "#0B1A16", "#DFE9E2", "#4F8F6A", "#E8A33D", "noise", 0.25, "mono", 500, "upper",
  "grid", 86, "watchful", ["satellite", "imagery", "scan"], ["environmental monitoring", "geopolitics"],
  engines=["procedural", "remotion"])
S("war-room-map", "War Room Map", "map",
  "Ops-room map table with markers, arrows and cold light.",
  "#14201C", "#E6E2D2", "#C0392B", "#8C9A4A", "grain", 0.35, "mono", 500, "upper",
  "rays", 92, "tense", ["operations", "strategy", "map"], ["conflict analysis", "strategy explainer"])

# --------------------------------------------------------------------------
# 12. Data visualisation (6)
# --------------------------------------------------------------------------
S("bar-ledger", "Bar Ledger", "dataviz",
  "Clean bars on ruled paper with a single accent for the outlier.",
  "#F7F4EC", "#1C1C1C", "#2A6FA8", "#D93A2B", "none", 0.0, "sans", 600, "upper",
  "stripes", 108, "factual", ["bars", "chart", "clean"], ["data story", "report summary"],
  engines=["procedural", "remotion"])
S("line-signal", "Line Signal", "dataviz",
  "A line chart drawn in real time on a dark grid.",
  "#0E1417", "#E8F0F2", "#4ED9C4", "#E8A33D", "scanline", 0.2, "mono", 500, "upper",
  "waves", 100, "analytical", ["line", "trend", "dark"], ["trend story", "finance explainer"],
  engines=["procedural", "remotion"])
S("scatter-field", "Scatter Field", "dataviz",
  "Thousands of points, one highlighted cluster, soft depth.",
  "#111318", "#E9EDF2", "#8E6BD8", "#4ED9C4", "none", 0.0, "sans", 500, "title",
  "scatter", 96, "exploratory", ["scatter", "cluster", "points"], ["research story", "correlation"])
S("kpi-wall", "KPI Wall", "dataviz",
  "A wall of oversized numbers, each one a headline.",
  "#0F1115", "#F2F5F7", "#3FB950", "#58A6FF", "none", 0.0, "sans", 800, "upper",
  "blocks", 124, "assertive", ["kpi", "numbers", "dashboard"], ["results", "annual review"])
S("pie-split", "Pie Split", "dataviz",
  "Donut segments opening like a shutter on one share.",
  "#F4F1E8", "#20201D", "#D97742", "#3F6B7A", "none", 0.0, "sans", 600, "title",
  "rings", 104, "clear", ["donut", "share", "parts"], ["share of total", "budget story"])
S("treemap-city", "Treemap City", "dataviz",
  "A treemap drawn as a city seen from above.",
  "#E9EDF0", "#1B2126", "#2F8F83", "#E8A33D", "none", 0.0, "sans", 600, "title",
  "blocks", 90, "structural", ["treemap", "city", "hierarchy"], ["market map", "budget breakdown"])

# --------------------------------------------------------------------------
# 13. Scientific visualisation (6)
# --------------------------------------------------------------------------
S("cell-atlas", "Cell Atlas", "scientific",
  "Cells and organelles on a cool plate with fine labels.",
  "#EFF3F2", "#1C2A2A", "#3F8C86", "#C05A3E", "none", 0.0, "sans", 500, "title",
  "cells", 78, "curious", ["biology", "cells", "atlas"], ["biology explainer", "medicine"])
S("orbital-mechanics", "Orbital Mechanics", "scientific",
  "Orbits traced in thin arcs around a bright mass.",
  "#070B12", "#DCE6F2", "#4C8FD9", "#E8A33D", "none", 0.0, "sans", 500, "title",
  "orbit", 70, "cosmic", ["physics", "orbit", "space"], ["physics explainer", "space science"])
S("molecular-blue", "Molecular Blue", "scientific",
  "Molecules in blueprint blue with bond angles called out.",
  "#0E2233", "#E6F0F7", "#5AB0D9", "#F2C879", "grid", 0.3, "mono", 500, "upper",
  "nodes", 84, "precise", ["chemistry", "molecule", "blueprint"], ["chemistry explainer", "drug science"])
S("seismic-trace", "Seismic Trace", "scientific",
  "Seismic traces stacked over strata in earth tones.",
  "#241E19", "#F0E6D6", "#C97B4A", "#7A8C4A", "grain", 0.4, "mono", 500, "upper",
  "waves", 76, "deep", ["geology", "seismic", "earth"], ["earth science", "geology story"])
S("anatomical-plate", "Anatomical Plate", "scientific",
  "Engraved anatomy plate: fine line, sepia paper, numbered parts.",
  "#EFE4CC", "#221C15", "#7A4A32", "#3F5F6B", "paper", 0.5, "serif", 500, "title",
  "contour", 64, "studious", ["anatomy", "engraving", "medicine"], ["medical explainer", "history of science"])
S("particle-shower", "Particle Shower", "scientific",
  "Particle tracks radiating from a collision point.",
  "#080A0F", "#E8EEF5", "#E2571E", "#4ED9C4", "noise", 0.3, "mono", 500, "upper",
  "rays", 88, "violent", ["particles", "physics", "tracks"], ["particle physics", "energy story"])

# --------------------------------------------------------------------------
# 14. Simulation and procedural (6)
# --------------------------------------------------------------------------
S("flow-field", "Flow Field", "simulation",
  "Thousands of particles following a hidden vector field.",
  "#0B0F14", "#E6EDF3", "#4ED9C4", "#8E6BD8", "none", 0.0, "mono", 400, "lower",
  "flow", 94, "emergent", ["flow", "particles", "field"], ["systems explainer", "abstract ident"])
S("cellular-growth", "Cellular Growth", "simulation",
  "Cells dividing across a grid until a pattern appears.",
  "#101512", "#E8F0E6", "#7BD88F", "#E8A33D", "none", 0.0, "mono", 400, "lower",
  "cells", 82, "organic", ["cellular", "growth", "grid"], ["biology", "emergence story"])
S("crowd-dynamics", "Crowd Dynamics", "simulation",
  "Dots as people: flows, bottlenecks and a single counter-flow.",
  "#F2F0E9", "#1F1F1F", "#2A6FA8", "#D93A2B", "none", 0.0, "sans", 500, "title",
  "scatter", 108, "busy", ["crowd", "agents", "movement"], ["urban planning", "behaviour science"])
S("fluid-ink", "Fluid Ink", "simulation",
  "Ink dropped in water: curls, tendrils, slow diffusion.",
  "#0A1218", "#E8F2F5", "#3F8C86", "#D97742", "watercolor", 0.5, "serif", 500, "title",
  "spiral", 66, "hypnotic", ["fluid", "ink", "diffusion"], ["abstract intro", "chemistry"])
S("gravity-well", "Gravity Well", "simulation",
  "A lattice bent by mass, with bodies rolling into the dip.",
  "#07090E", "#DCE6F2", "#4C8FD9", "#E2571E", "grid", 0.35, "mono", 500, "upper",
  "tunnel", 72, "weighty", ["gravity", "spacetime", "lattice"], ["relativity explainer", "cosmology"])
S("swarm-intelligence", "Swarm Intelligence", "simulation",
  "A swarm finding order with no leader in sight.",
  "#0C1116", "#E6F0EC", "#7BD88F", "#58A6FF", "none", 0.0, "mono", 400, "lower",
  "constellation", 98, "emergent", ["swarm", "agents", "order"], ["AI explainer", "biology"])

# --------------------------------------------------------------------------
# 15. Experimental visual effects (6)
# --------------------------------------------------------------------------
S("datamosh-ghost", "Datamosh Ghost", "experimental",
  "Broken codec motion dragging colour where the picture was.",
  "#0A0A0C", "#F2F2F2", "#E2571E", "#3F8C86", "dither", 0.6, "mono", 500, "upper",
  "flow", 126, "unstable", ["datamosh", "glitch", "codec"], ["music video", "abstract short"])
S("slit-scan", "Slit Scan", "experimental",
  "Time smeared into vertical bands, one pixel column at a time.",
  "#111014", "#F4F0EA", "#D93A8C", "#4ED9C4", "scanline", 0.5, "display", 700, "upper",
  "stripes", 120, "temporal", ["slitscan", "time", "bands"], ["time story", "ident"])
S("feedback-loop", "Feedback Loop", "experimental",
  "Camera pointed at its own output until a tunnel forms.",
  "#05070A", "#E8F0F2", "#4ED9C4", "#8E6BD8", "crt", 0.6, "mono", 500, "lower",
  "tunnel", 90, "recursive", ["feedback", "tunnel", "crt"], ["abstract intro", "psychology"])
S("halftone-bloom", "Halftone Bloom", "experimental",
  "Giant halftone dots blooming into a photograph.",
  "#F4EFE3", "#171717", "#D93A2B", "#2A6FA8", "halftone", 0.8, "display", 800, "upper",
  "bloom", 112, "graphic", ["halftone", "dots", "print"], ["poster film", "print story"])
S("scanner-bed", "Scanner Bed", "experimental",
  "Objects pressed on glass, scanned line by line in the dark.",
  "#0B0B0B", "#F2F2F2", "#C0C0C0", "#E2571E", "noise", 0.5, "mono", 400, "title",
  "ladder", 74, "intimate", ["scanner", "objects", "flatbed"], ["object story", "craft"])
S("signal-decay", "Signal Decay", "experimental",
  "A transmission losing itself: dropouts, tearing, colour bleed.",
  "#0B0D10", "#EDF2F5", "#D93A2B", "#4C8FD9", "crt", 0.7, "mono", 500, "upper",
  "ripple", 118, "degraded", ["glitch", "signal", "decay"], ["warning film", "tech horror"])


def build() -> list[dict[str, Any]]:
    """Return the full, validated style records (99 by default)."""
    if not STYLES:
        raise RuntimeError("style catalog is empty")
    return STYLES


def categories() -> list[str]:
    seen: list[str] = []
    for style in build():
        if style["category"] not in seen:
            seen.append(style["category"])
    return seen

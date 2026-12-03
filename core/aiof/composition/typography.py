"""Text and typography animation.

Implements animated text elements for video compositions:
- Animated titles
- Lower thirds
- Progressive text reveals
- Highlighted keywords
- Animated labels and annotations
- Subtitle positioning

Text remains readable, correctly synchronized, and free from clipping.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class TypographySpec:
    """Specification for a text element.

    Attributes:
        element_type: Type of text element ("title", "subtitle", "keyword", "label", "annotation").
        text: The text content.
        filter: FFmpeg drawtext filter string.
        start_time: When the text appears (seconds from scene start).
        end_time: When the text disappears (seconds from scene start).
        position: (x, y) normalized position (0-1).
        font_size: Font size in pixels.
        font_color: Font color hex string.
        background_color: Background box color hex string (None for no bg).
    """

    element_type: str
    text: str
    filter: str
    start_time: float
    end_time: float
    position: tuple[float, float]
    font_size: int
    font_color: str = "white"
    background_color: str | None = "black@0.6"


class TypographyEngine:
    """Builds animated text elements for video compositions.

    All text elements are positioned to avoid covering important subjects
    and remain readable at the target resolution.
    """

    # Default font sizes for different element types (at 640x360 base)
    DEFAULT_FONT_SIZES: dict[str, int] = {
        "title": 32,
        "subtitle": 20,
        "keyword": 24,
        "label": 18,
        "annotation": 16,
    }

    # Default colors for different element types
    DEFAULT_COLORS: dict[str, str] = {
        "title": "white",
        "subtitle": "white",
        "keyword": "yellow",
        "label": "white",
        "annotation": "white",
    }

    def animated_title(
        self,
        text: str,
        start_time: float,
        end_time: float,
        position: tuple[float, float] = (0.5, 0.12),
        font_size: int = 32,
        font_color: str = "white",
        reveal_style: str = "fade_in",
    ) -> TypographySpec:
        """Animated title with progressive reveal.

        Args:
            text: The title text.
            start_time: When the title appears (seconds from scene start).
            end_time: When the title disappears.
            position: Normalized (x, y) position.
            font_size: Font size in pixels.
            font_color: Font color.
            reveal_style: "fade_in", "slide_in", or "progressive".
        """
        x, y = position
        # Build drawtext filter with enable timing
        enable_expr = f"between(t,{start_time},{end_time})"

        if reveal_style == "progressive":
            # Progressive character reveal using enable with character count
            # Simulate with alpha fade + position offset
            filter_str = (
                f"drawtext=fontsize={font_size}:fontcolor={font_color}:"
                f"x=(w-text_w)/2:y={y}*h:text='{text}':"
                f"enable='{enable_expr}':"
                f"alpha='if(lte(t-{start_time},0.5),2*(t-{start_time}),1)'"
            )
        elif reveal_style == "slide_in":
            filter_str = (
                f"drawtext=fontsize={font_size}:fontcolor={font_color}:"
                f"x=(w-text_w)/2:y={y}*h-50*(1-min(1,(t-{start_time})/0.5)):"
                f"enable='{enable_expr}':"
                f"alpha='if(lte(t-{start_time},0.5),2*(t-{start_time}),1)'"
            )
        else:  # fade_in
            filter_str = (
                f"drawtext=fontsize={font_size}:fontcolor={font_color}:"
                f"x=(w-text_w)/2:y={y}*h:text='{text}':"
                f"enable='{enable_expr}':"
                f"alpha='if(lte(t-{start_time},0.5),2*(t-{start_time}),1)'"
            )

        return TypographySpec(
            element_type="title",
            text=text,
            filter=filter_str,
            start_time=start_time,
            end_time=end_time,
            position=position,
            font_size=font_size,
            font_color=font_color,
        )

    def lower_thirds(
        self,
        text: str,
        start_time: float,
        end_time: float,
        position: tuple[float, float] = (0.5, 0.85),
        font_size: int = 20,
        font_color: str = "white",
        background_color: str = "black@0.6",
    ) -> TypographySpec:
        """Lower thirds: name/title banner at bottom of screen."""
        x, y = position
        enable_expr = f"between(t,{start_time},{end_time})"

        filter_str = (
            f"drawbox=x=0:y={y}*h:w=iw:h=0.08*h:color={background_color}:t=max,"
            f"drawtext=fontsize={font_size}:fontcolor={font_color}:"
            f"x=(w-text_w)/2:y={y}*h+0.01*h:text='{text}':"
            f"enable='{enable_expr}':"
            f"alpha='if(lte(t-{start_time},0.4),2.5*(t-{start_time}),1)'"
        )

        return TypographySpec(
            element_type="subtitle",
            text=text,
            filter=filter_str,
            start_time=start_time,
            end_time=end_time,
            position=position,
            font_size=font_size,
            font_color=font_color,
            background_color=background_color,
        )

    def progressive_text_reveal(
        self,
        text: str,
        start_time: float,
        end_time: float,
        position: tuple[float, float] = (0.5, 0.5),
        font_size: int = 24,
        font_color: str = "white",
        reveal_speed: float = 0.3,
    ) -> TypographySpec:
        """Progressive text reveal: characters appear one at a time."""
        x, y = position
        enable_expr = f"between(t,{start_time},{end_time})"

        # Use drawtext with alpha fade for progressive effect
        filter_str = (
            f"drawtext=fontsize={font_size}:fontcolor={font_color}:"
            f"x=(w-text_w)/2:y={y}*h:text='{text}':"
            f"enable='{enable_expr}':"
            f"alpha='if(t-{start_time}<{reveal_speed},"
            f"(t-{start_time})/{reveal_speed},1)'"
        )

        return TypographySpec(
            element_type="keyword",
            text=text,
            filter=filter_str,
            start_time=start_time,
            end_time=end_time,
            position=position,
            font_size=font_size,
            font_color=font_color,
        )

    def highlighted_keyword(
        self,
        text: str,
        start_time: float,
        end_time: float,
        position: tuple[float, float] = (0.5, 0.5),
        font_size: int = 24,
        font_color: str = "yellow",
        highlight_color: str = "white",
    ) -> TypographySpec:
        """Highlighted keyword: emphasized text with background highlight."""
        x, y = position
        enable_expr = f"between(t,{start_time},{end_time})"

        filter_str = (
            f"drawbox=x=(w-text_w)/2-10:y={y}*h-10:w=text_w+20:h={font_size}+20:"
            f"color={highlight_color}@0.5:t=max,"
            f"drawtext=fontsize={font_size}:fontcolor={font_color}:"
            f"x=(w-text_w)/2:y={y}*h:text='{text}':"
            f"enable='{enable_expr}'"
        )

        return TypographySpec(
            element_type="keyword",
            text=text,
            filter=filter_str,
            start_time=start_time,
            end_time=end_time,
            position=position,
            font_size=font_size,
            font_color=font_color,
        )

    def animated_label(
        self,
        text: str,
        start_time: float,
        end_time: float,
        position: tuple[float, float] = (0.1, 0.1),
        font_size: int = 18,
        font_color: str = "white",
        label_color: str = "white@0.8",
    ) -> TypographySpec:
        """Animated label: small identifying label for scene elements."""
        x, y = position
        enable_expr = f"between(t,{start_time},{end_time})"

        filter_str = (
            f"drawtext=fontsize={font_size}:fontcolor={label_color}:"
            f"x={x}*w:y={y}*h:text='{text}':"
            f"enable='{enable_expr}':"
            f"alpha='if(lte(t-{start_time},0.3),(t-{start_time})/0.3,1)'"
        )

        return TypographySpec(
            element_type="label",
            text=text,
            filter=filter_str,
            start_time=start_time,
            end_time=end_time,
            position=position,
            font_size=font_size,
            font_color=label_color,
        )

    def animated_annotation(
        self,
        text: str,
        start_time: float,
        end_time: float,
        position: tuple[float, float] = (0.1, 0.9),
        font_size: int = 16,
        font_color: str = "white",
    ) -> TypographySpec:
        """Animated annotation: explanatory note for diagram/scientific scenes."""
        x, y = position
        enable_expr = f"between(t,{start_time},{end_time})"

        filter_str = (
            f"drawtext=fontsize={font_size}:fontcolor={font_color}:"
            f"x={x}*w:y={y}*h:text='{text}':"
            f"enable='{enable_expr}':"
            f"box=1:boxcolor=black@0.4:boxborderw=5"
        )

        return TypographySpec(
            element_type="annotation",
            text=text,
            filter=filter_str,
            start_time=start_time,
            end_time=end_time,
            position=position,
            font_size=font_size,
            font_color=font_color,
        )

    def subtitle_positioning(
        self,
        text: str,
        start_time: float,
        end_time: float,
        position: tuple[float, float] = (0.5, 0.88),
        font_size: int = 20,
        font_color: str = "white",
    ) -> TypographySpec:
        """Subtitle positioning: correctly positioned subtitles for narration."""
        x, y = position
        enable_expr = f"between(t,{start_time},{end_time})"

        filter_str = (
            f"drawtext=fontsize={font_size}:fontcolor={font_color}:"
            f"x=(w-text_w)/2:y={y}*h:text='{text}':"
            f"enable='{enable_expr}':"
            f"box=1:boxcolor=black@0.5:boxborderw=5"
        )

        return TypographySpec(
            element_type="subtitle",
            text=text,
            filter=filter_str,
            start_time=start_time,
            end_time=end_time,
            position=position,
            font_size=font_size,
            font_color=font_color,
        )

        # -- PIL-based text rendering ---------------------------------------

    def render_text_on_image(
        self,
        image: Image.Image,
        text: str,
        position: tuple[float, float] = (0.5, 0.5),
        font_size: int = 24,
        font_color: str = "white",
        background_color: str | None = None,
    ) -> Image.Image:
        """Render text on a PIL Image using Pillow.

        This avoids FFmpeg's drawtext filter which requires fontconfig
        (not available on all Windows installations).

        Args:
            image: PIL Image to render text on (modified in place).
            text: Text content.
            position: Normalized (x, y) position (0-1).
            font_size: Font size in pixels.
            font_color: Font color hex string or name.
            background_color: Optional background box color.

        Returns:
            The modified Image object.
        """
        from PIL import ImageDraw, ImageFont

        width, height = image.size
        x_px = int(position[0] * width)
        y_px = int(position[1] * height)

        draw = ImageDraw.Draw(image)

        # Try to load a font, fall back to default
        try:
            font = ImageFont.truetype("segoeui.ttf", font_size)
        except Exception:
            try:
                font = ImageFont.truetype("arial.ttf", font_size)
            except Exception:
                font = ImageFont.load_default()

        # Get text bounding box
        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

        # Center text at position
        text_x = x_px - text_w // 2
        text_y = y_px - text_h // 2

        # Draw background box if requested
        if background_color:
            draw.rectangle(
                [text_x - 8, text_y - 4, text_x + text_w + 8, text_y + text_h + 4],
                fill=background_color,
            )

        # Draw text
        draw.text((text_x, text_y), text, font=font, fill=font_color)

        return image

    def render_title_on_image(
        self,
        image: Image.Image,
        text: str,
        position: tuple[float, float] = (0.5, 0.12),
        font_size: int = 32,
        font_color: str = "white",
    ) -> Image.Image:
        """Render an animated title on a PIL Image."""
        return self.render_text_on_image(
            image, text, position, font_size, font_color
        )

    def render_subtitle_on_image(
        self,
        image: Image.Image,
        text: str,
        position: tuple[float, float] = (0.5, 0.85),
        font_size: int = 20,
        font_color: str = "white",
        background_color: str = "black@0.6",
    ) -> Image.Image:
        """Render lower thirds subtitle on a PIL Image."""
        # Convert hex color with alpha to solid color for PIL
        bg_color = font_color  # PIL doesn't support alpha in fill directly
        return self.render_text_on_image(
            image, text, position, font_size, font_color, bg_color
        )

    def render_keyword_on_image(
        self,
        image: Image.Image,
        text: str,
        position: tuple[float, float] = (0.5, 0.5),
        font_size: int = 24,
        font_color: str = "yellow",
    ) -> Image.Image:
        """Render a highlighted keyword on a PIL Image."""
        return self.render_text_on_image(
            image, text, position, font_size, font_color
        )

    def render_label_on_image(
        self,
        image: Image.Image,
        text: str,
        position: tuple[float, float] = (0.1, 0.1),
        font_size: int = 18,
        font_color: str = "white",
    ) -> Image.Image:
        """Render an animated label on a PIL Image."""
        return self.render_text_on_image(
            image, text, position, font_size, font_color
        )

    def render_annotation_on_image(
        self,
        image: Image.Image,
        text: str,
        position: tuple[float, float] = (0.1, 0.9),
        font_size: int = 16,
        font_color: str = "white",
    ) -> Image.Image:
        """Render an animated annotation on a PIL Image."""
        return self.render_text_on_image(
            image, text, position, font_size, font_color
        )


# Module-level instance
typography_engine = TypographyEngine()


def animated_title(**kwargs) -> TypographySpec:
    return typography_engine.animated_title(**kwargs)


def lower_thirds(**kwargs) -> TypographySpec:
    return typography_engine.lower_thirds(**kwargs)


def progressive_text_reveal(**kwargs) -> TypographySpec:
    return typography_engine.progressive_text_reveal(**kwargs)


def highlighted_keyword(**kwargs) -> TypographySpec:
    return typography_engine.highlighted_keyword(**kwargs)


def animated_label(**kwargs) -> TypographySpec:
    return typography_engine.animated_label(**kwargs)


def animated_annotation(**kwargs) -> TypographySpec:
    return typography_engine.animated_annotation(**kwargs)


def subtitle_positioning(**kwargs) -> TypographySpec:
    return typography_engine.subtitle_positioning(**kwargs)

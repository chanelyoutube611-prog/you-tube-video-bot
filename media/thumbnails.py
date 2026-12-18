"""Thumbnail Studio: Pillow-based original thumbnail generator with templates,
text overlays, background asset cropping, and brand styling.
"""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int] = (56, 189, 248)) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 6:
        try:
            return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
        except ValueError:
            return fallback
    return fallback


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
        ]
    )
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _crop_cover(img: Image.Image, width: int, height: int, focus: str = "center") -> Image.Image:
    src_ratio = img.width / max(1, img.height)
    dst_ratio = width / max(1, height)

    if src_ratio > dst_ratio:
        new_h = height
        new_w = int(round(height * src_ratio))
    else:
        new_w = width
        new_h = int(round(width / max(0.01, src_ratio)))

    resized = img.convert("RGB").resize((max(width, new_w), max(height, new_h)))
    if focus == "left":
        left = 0
    elif focus == "right":
        left = max(0, resized.width - width)
    else:
        left = max(0, (resized.width - width) // 2)
    top = max(0, (resized.height - height) // 2)
    return resized.crop((left, top, left + width, top + height))


def render_thumbnail(
    output_path: Path | str,
    *,
    headline_text: str,
    subheadline_text: str = "",
    template_name: str = "high_contrast_split",
    accent_color: str = "#38bdf8",
    background_image_path: Path | str | None = None,
    crop_focus: str = "center",
    width: int = 1280,
    height: int = 720,
) -> dict[str, Any]:
    """Render an original 1280x720 YouTube thumbnail PNG using Pillow."""
    accent = _hex_to_rgb(accent_color)
    canvas = Image.new("RGBA", (width, height), (11, 15, 23, 255))

    if background_image_path and Path(background_image_path).is_file():
        with Image.open(background_image_path) as bg_src:
            cropped = _crop_cover(bg_src, width, height, focus=crop_focus).convert("RGBA")
            canvas.paste(cropped, (0, 0))
    else:
        # Procedural dark studio gradient
        grad = Image.new("RGBA", (width, height))
        px = grad.load()
        for y in range(height):
            t = y / max(1, height - 1)
            r = int(12 + (accent[0] * 0.22) * (1.0 - t))
            g = int(17 + (accent[1] * 0.20) * (1.0 - t))
            b = int(28 + (accent[2] * 0.28) * t)
            for x in range(width):
                px[x, y] = (min(255, r), min(255, g), min(255, b), 255)
        canvas = grad

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    if template_name == "high_contrast_split":
        draw.polygon(
            [(0, 0), (int(width * 0.64), 0), (int(width * 0.52), height), (0, height)],
            fill=(10, 14, 22, 225),
        )
        draw.line(
            [(int(width * 0.64), 0), (int(width * 0.52), height)],
            fill=(*accent, 255),
            width=10,
        )
        text_x, wrap_chars = 68, 16
    elif template_name == "cinematic_badge":
        draw.rectangle([(0, int(height * 0.45)), (width, height)], fill=(8, 11, 18, 215))
        draw.rounded_rectangle(
            [(64, 54), (360, 112)],
            radius=12,
            fill=(*accent, 240),
        )
        badge_font = _load_font(28, bold=True)
        draw.text((86, 66), "EVIDENCE BRIEF", font=badge_font, fill=(8, 12, 18, 255))
        text_x, wrap_chars = 68, 24
    elif template_name == "minimal_focus":
        draw.rounded_rectangle(
            [(56, 56), (width - 56, height - 56)],
            radius=24,
            outline=(*accent, 220),
            width=6,
            fill=(10, 14, 22, 165),
        )
        text_x, wrap_chars = 100, 22
    else:  # bold_headline
        draw.rectangle([(0, 0), (width, height)], fill=(10, 14, 20, 175))
        draw.rectangle([(0, 0), (26, height)], fill=(*accent, 255))
        text_x, wrap_chars = 78, 20

    composed = Image.alpha_composite(canvas, overlay)
    tdraw = ImageDraw.Draw(composed)

    head_font = _load_font(76 if width >= 1200 else 44, bold=True)
    sub_font = _load_font(36 if width >= 1200 else 22, bold=False)

    lines = textwrap.wrap(headline_text.strip().upper() or "UNTITLED EPISODE", width=wrap_chars)[:4]
    y_cursor = int(height * 0.48) if template_name == "cinematic_badge" else 130

    for line in lines:
        tdraw.text(
            (text_x, y_cursor),
            line,
            font=head_font,
            fill=(248, 250, 252, 255),
            stroke_width=4,
            stroke_fill=(6, 9, 14, 255),
        )
        y_cursor += 90 if width >= 1200 else 54

    if subheadline_text.strip():
        y_cursor += 16
        tdraw.text(
            (text_x, min(height - 70, y_cursor)),
            subheadline_text.strip()[:72],
            font=sub_font,
            fill=(*accent, 255),
            stroke_width=2,
            stroke_fill=(6, 9, 14, 255),
        )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    composed.convert("RGB").save(out, format="PNG", optimize=True)
    return {
        "output_image_path": str(out.resolve()),
        "width": width,
        "height": height,
        "template_name": template_name,
    }

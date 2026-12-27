"""Crisp supersampled Pillow vector-style icons for TubeFlow (zero emojis)."""

from __future__ import annotations

import math

import customtkinter as ctk
from PIL import Image, ImageDraw


def _hex_to_rgba(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    c = color.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return (255, 255, 255, alpha)
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def _draw_rounded_line(
    draw: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    color: tuple[int, int, int, int],
    width: int,
    closed: bool = False,
) -> None:
    if closed:
        pts = pts + [pts[0]]
    draw.line(pts, fill=color, width=width, joint="curve")
    r = max(1, width // 2)
    for x, y in pts:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=color)


def _render_icon_pil(name: str, color: str, size: int = 16) -> Image.Image:
    scale = 4
    s = 24 * scale  # 24x24 virtual viewBox scaled 4x for crisp LANCZOS downsampling
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rgba = _hex_to_rgba(color)
    w = max(2, int(round(1.9 * scale)))

    def p(x: float, y: float) -> tuple[float, float]:
        return (x * scale, y * scale)

    def box(x1: float, y1: float, x2: float, y2: float) -> tuple[float, float, float, float]:
        return (x1 * scale, y1 * scale, x2 * scale, y2 * scale)

    if name == "download":
        _draw_rounded_line(d, [p(12, 3.5), p(12, 15.2)], rgba, w)
        _draw_rounded_line(d, [p(7.2, 10.7), p(12, 15.5), p(16.8, 10.7)], rgba, w)
        _draw_rounded_line(d, [p(4.5, 16.5), p(4.5, 19.2), p(5.3, 20), p(18.7, 20), p(19.5, 19.2), p(19.5, 16.5)], rgba, w)

    elif name == "activity":
        _draw_rounded_line(
            d,
            [p(2.5, 12.5), p(6.5, 12.5), p(9.2, 5), p(14.3, 19), p(17.2, 12.5), p(21.5, 12.5)],
            rgba,
            w,
        )

    elif name == "settings":
        # Clean gear ring + 8 subtle teeth
        cx, cy = 12 * scale, 12 * scale
        outer_r = 9.0 * scale
        inner_r = 6.9 * scale
        for i in range(8):
            ang = math.radians(i * 45)
            x1 = cx + math.cos(ang) * inner_r
            y1 = cy + math.sin(ang) * inner_r
            x2 = cx + math.cos(ang) * outer_r
            y2 = cy + math.sin(ang) * outer_r
            _draw_rounded_line(d, [(x1, y1), (x2, y2)], rgba, max(2, int(round(2.5 * scale))))
        d.ellipse(box(5.6, 5.6, 18.4, 18.4), outline=rgba, width=w)
        d.ellipse(box(9.2, 9.2, 14.8, 14.8), outline=rgba, width=w)

    elif name == "paste":
        d.rounded_rectangle(box(5, 5.5, 19, 20.5), radius=2.2 * scale, outline=rgba, width=w)
        d.rounded_rectangle(box(8.8, 3.2, 15.2, 7.0), radius=1.4 * scale, fill=rgba)
        _draw_rounded_line(d, [p(9, 11.5), p(15, 11.5)], rgba, max(2, int(round(1.6 * scale))))
        _draw_rounded_line(d, [p(9, 15.2), p(13.5, 15.2)], rgba, max(2, int(round(1.6 * scale))))

    elif name == "trash":
        _draw_rounded_line(d, [p(4.2, 7), p(19.8, 7)], rgba, w)
        _draw_rounded_line(d, [p(9.2, 7), p(9.2, 4.4), p(14.8, 4.4), p(14.8, 7)], rgba, w)
        _draw_rounded_line(d, [p(6.4, 7.2), p(7.4, 19.6), p(16.6, 19.6), p(17.6, 7.2)], rgba, w)
        _draw_rounded_line(d, [p(10.2, 10.6), p(10.5, 16.4)], rgba, max(2, int(round(1.5 * scale))))
        _draw_rounded_line(d, [p(13.8, 10.6), p(13.5, 16.4)], rgba, max(2, int(round(1.5 * scale))))

    elif name == "search":
        d.ellipse(box(4.0, 4.0, 16.2, 16.2), outline=rgba, width=w)
        _draw_rounded_line(d, [p(14.8, 14.8), p(20.0, 20.0)], rgba, w)

    elif name == "folder":
        _draw_rounded_line(
            d,
            [p(3.2, 6.2), p(9.2, 6.2), p(11.3, 8.6), p(20.8, 8.6), p(20.8, 19.0), p(3.2, 19.0)],
            rgba,
            w,
            closed=True,
        )

    elif name == "open_external":
        _draw_rounded_line(d, [p(13.8, 4.2), p(19.8, 4.2), p(19.8, 10.2)], rgba, w)
        _draw_rounded_line(d, [p(10.5, 13.5), p(19.5, 4.5)], rgba, w)
        _draw_rounded_line(d, [p(11.0, 5.5), p(4.5, 5.5), p(4.5, 19.5), p(18.5, 19.5), p(18.5, 13.0)], rgba, w)

    elif name == "play":
        d.polygon([p(6.8, 4.8), p(19.2, 12.0), p(6.8, 19.2)], fill=rgba)

    elif name == "pause":
        d.rounded_rectangle(box(6.2, 4.8, 10.2, 19.2), radius=1.2 * scale, fill=rgba)
        d.rounded_rectangle(box(13.8, 4.8, 17.8, 19.2), radius=1.2 * scale, fill=rgba)

    elif name == "stop":
        d.rounded_rectangle(box(5.6, 5.6, 18.4, 18.4), radius=2.2 * scale, fill=rgba)

    elif name == "refresh":
        d.arc(box(4.5, 4.5, 19.5, 19.5), start=35, end=315, fill=rgba, width=w)
        _draw_rounded_line(d, [p(19.2, 4.5), p(19.4, 9.6), p(14.4, 9.2)], rgba, w)

    elif name == "copy":
        d.rounded_rectangle(box(8.8, 8.8, 19.6, 19.6), radius=2.0 * scale, outline=rgba, width=w)
        _draw_rounded_line(d, [p(15.2, 8.5), p(15.2, 4.8), p(4.6, 4.8), p(4.6, 15.2), p(8.5, 15.2)], rgba, w)

    elif name == "close":
        _draw_rounded_line(d, [p(6.0, 6.0), p(18.0, 18.0)], rgba, w)
        _draw_rounded_line(d, [p(18.0, 6.0), p(6.0, 18.0)], rgba, w)

    elif name == "sliders":
        _draw_rounded_line(d, [p(4, 7), p(20, 7)], rgba, max(2, int(round(1.7 * scale))))
        d.ellipse(box(7.2, 4.8, 11.6, 9.2), fill=rgba)
        _draw_rounded_line(d, [p(4, 12.5), p(20, 12.5)], rgba, max(2, int(round(1.7 * scale))))
        d.ellipse(box(13.0, 10.3, 17.4, 14.7), fill=rgba)
        _draw_rounded_line(d, [p(4, 18), p(20, 18)], rgba, max(2, int(round(1.7 * scale))))
        d.ellipse(box(8.6, 15.8, 13.0, 20.2), fill=rgba)

    elif name == "sun":
        d.ellipse(box(8.0, 8.0, 16.0, 16.0), outline=rgba, width=w)
        cx, cy = 12 * scale, 12 * scale
        for i in range(8):
            ang = math.radians(i * 45)
            x1 = cx + math.cos(ang) * (6.6 * scale)
            y1 = cy + math.sin(ang) * (6.6 * scale)
            x2 = cx + math.cos(ang) * (9.2 * scale)
            y2 = cy + math.sin(ang) * (9.2 * scale)
            _draw_rounded_line(d, [(x1, y1), (x2, y2)], rgba, max(2, int(round(1.7 * scale))))

    elif name == "moon":
        mask = Image.new("L", (s, s), 0)
        md = ImageDraw.Draw(mask)
        md.ellipse(box(4.4, 4.4, 19.6, 19.6), fill=255)
        md.ellipse(box(9.6, 2.2, 23.0, 15.6), fill=0)
        solid = Image.new("RGBA", (s, s), rgba)
        img.paste(solid, (0, 0), mask)

    elif name == "alert":
        _draw_rounded_line(d, [p(12, 3.8), p(20.6, 19.2), p(3.4, 19.2)], rgba, w, closed=True)
        _draw_rounded_line(d, [p(12, 9.2), p(12, 13.8)], rgba, w)
        d.ellipse(box(11.0, 16.0, 13.0, 18.0), fill=rgba)

    elif name == "check":
        _draw_rounded_line(d, [p(5.0, 12.6), p(10.0, 17.5), p(19.2, 6.8)], rgba, w)

    elif name == "chevron_down":
        _draw_rounded_line(d, [p(6.5, 9.2), p(12.0, 14.8), p(17.5, 9.2)], rgba, w)

    elif name == "link":
        _draw_rounded_line(d, [p(9.5, 14.5), p(14.5, 9.5)], rgba, w)
        d.arc(box(3.5, 9.0, 13.5, 19.0), start=110, end=340, fill=rgba, width=w)
        d.arc(box(10.5, 5.0, 20.5, 15.0), start=-70, end=160, fill=rgba, width=w)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def make_icon(name: str, light_color: str, dark_color: str, size: int = 16) -> ctk.CTkImage:
    """Create a dual-theme CTkImage icon that adapts automatically to Light and Dark mode."""
    light_img = _render_icon_pil(name, light_color, size=size)
    dark_img = _render_icon_pil(name, dark_color, size=size)
    return ctk.CTkImage(light_image=light_img, dark_image=dark_img, size=(size, size))


def make_mono_icon(name: str, color: str, size: int = 16) -> ctk.CTkImage:
    """Create a single-color CTkImage icon (ideal for accent buttons)."""
    img = _render_icon_pil(name, color, size=size)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))


def make_brand_logo(size: int = 36) -> ctk.CTkImage:
    """Render the TubeFlow violet squircle logo with a crisp white play/flow mark."""
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Outer violet rounded squircle
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.28), fill=(124, 58, 237, 255))
    # Subtle top inner highlight for depth
    d.rounded_rectangle(
        (int(s * 0.04), int(s * 0.04), int(s * 0.96), int(s * 0.96)),
        radius=int(s * 0.25),
        outline=(196, 181, 253, 80),
        width=max(1, int(scale * 0.8)),
    )
    # Crisp white play triangle slightly offset right for optical centering
    tri = [
        (s * 0.36, s * 0.27),
        (s * 0.74, s * 0.50),
        (s * 0.36, s * 0.73),
    ]
    d.polygon(tri, fill=(255, 255, 255, 255))
    # Subtle flow accent bar along the bottom inside the mark
    bar_w = max(2, int(s * 0.065))
    d.rounded_rectangle(
        (int(s * 0.28), int(s * 0.80), int(s * 0.72), int(s * 0.80) + bar_w),
        radius=bar_w // 2,
        fill=(221, 214, 254, 215),
    )

    out = img.resize((size, size), Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=out, dark_image=out, size=(size, size))

#!/usr/bin/env python3
"""
double_mat.py — Add a double mat (and optional frame) on a gray background.

The image is resized to match the specified physical dimensions at 300 DPI.
Mat depth is in inches and applies to the outer mat. The inner accent mat is
auto-sized. Both mats share the same color; edge shading gives the inner mat
definition. The background drop shadow is soft and natural-looking.

An optional frame can be added outside the mat with configurable width, depth
(simulated via bevel shading), and color.

Usage:
    python double_mat.py <input> <width_in> <height_in> <mat_in> [options]

Required arguments:
    input_image      Path to artwork image
    width_in         Artwork width in inches  (e.g. 10)
    height_in        Artwork height in inches (e.g. 8)
    mat_depth_in     Outer mat depth in inches (e.g. 3)

Optional arguments:
    -o OUTPUT        Output file path (default: <input>_matted.<ext>)
    --frame-width W  Frame width in inches (e.g. 1.5)  [enables frame]
    --frame-depth D  Frame depth in inches for bevel effect (e.g. 0.75)
    --frame-color C  Frame color as R,G,B or hex  (e.g. 80,60,40 or #503C28)

Examples:
    # Mat only
    python double_mat.py painting.jpg 10 8 3

    # With a dark walnut frame
    python double_mat.py painting.jpg 10 8 3 --frame-width 1.5 --frame-depth 0.75 --frame-color 60,45,30

    # With a white frame, custom output
    python double_mat.py painting.jpg 16 12 4 --frame-width 2 --frame-depth 1 --frame-color #F0EDE8 -o output.jpg
"""

import sys
import re
import argparse
from pathlib import Path
from PIL import Image, ImageFilter, ImageDraw
import numpy as np

# ── Fixed style settings ───────────────────────────────────────────────────

DPI = 300

# Both mats share the same base color
MAT_COLOR            = (245, 242, 235)   # warm white/cream

# Inner mat sizing
INNER_MAT_RATIO      = 0.12             # inner mat = 12% of outer mat width
REVEAL_RATIO         = 0.04             # reveal line = 4% of outer mat width

# Inner mat edge shadow (separates it visually from outer mat)
INNER_SHADOW_OPACITY = 100
INNER_SHADOW_RATIO   = 0.35

# Background
BACKGROUND_COLOR     = (155, 155, 155)  # medium gray wall
BACKGROUND_RATIO     = 1.2             # padding = 120% of outer mat width

# Soft drop shadow
SHADOW_COLOR         = (80, 80, 80)
SHADOW_RATIO         = 0.1
SHADOW_BLUR_PASSES   = 6
SHADOW_OFFSET_RATIO  = 0.08

# Frame bevel shading — how much lighter/darker the bevel faces are
FRAME_BEVEL_LIGHT    = 0.55            # top/left face: lighten by this fraction
FRAME_BEVEL_DARK     = 0.40            # bottom/right face: darken by this fraction

# ── End of style settings ──────────────────────────────────────────────────


def parse_color(s):
    """Parse a color string: 'R,G,B' or '#RRGGBB' → (R, G, B)."""
    s = s.strip()
    if s.startswith('#'):
        s = s.lstrip('#')
        return tuple(int(s[i:i+2], 16) for i in (0, 2, 4))
    parts = s.split(',')
    if len(parts) == 3:
        return tuple(int(p.strip()) for p in parts)
    raise ValueError(f"Cannot parse color: {s!r}. Use R,G,B or #RRGGBB.")


def make_soft_shadow(mat_w, mat_h, shadow_spread, offset, blur_passes, shadow_rgb, bg_rgb):
    """Natural drop shadow: multiple layered blurred passes, heavier bottom-right."""
    pad = shadow_spread + offset + 20
    total_w = mat_w + pad * 2
    total_h = mat_h + pad * 2
    r, g, b = shadow_rgb

    layers = [
        (offset,       offset,       180,  0),
        (offset + 4,   offset + 6,   100,  6),
        (offset - 2,   offset + 2,    60, 10),
        (offset // 2,  offset // 2,   40, 14),
    ]

    result = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
    for x_nudge, y_nudge, opacity, blur_extra in layers:
        layer = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        sx, sy = pad + x_nudge, pad + y_nudge
        draw.rectangle([sx, sy, sx + mat_w, sy + mat_h], fill=(r, g, b, opacity))
        radius = max(2, (shadow_spread + blur_extra) // 3)
        for _ in range(blur_passes):
            layer = layer.filter(ImageFilter.GaussianBlur(radius=radius))
        result = Image.alpha_composite(result, layer)

    arr = np.array(result).astype(np.float32)
    h, w = arr.shape[:2]
    mid_y, mid_x = h // 2, w // 2
    for row in range(mid_y, h):
        fade = (row - mid_y) / max(1, h - mid_y)
        arr[row, :, 3] = np.clip(arr[row, :, 3] * (1.0 + 0.25 * fade), 0, 255)
    for col in range(mid_x, w):
        fade = (col - mid_x) / max(1, w - mid_x)
        arr[:, col, 3] = np.clip(arr[:, col, 3] * (1.0 + 0.15 * fade), 0, 255)

    return Image.fromarray(arr.astype(np.uint8), "RGBA"), pad


def apply_inner_mat_shadow(canvas, x, y, w, h, shadow_depth, opacity):
    """Darkens inner mat perimeter to simulate depth vs outer mat."""
    arr = np.array(canvas).astype(np.float32)
    for side in ('top', 'bottom', 'left', 'right'):
        for i in range(shadow_depth):
            alpha = opacity * (1.0 - i / shadow_depth) * 0.6
            darken = 1.0 - (alpha / 255.0) * 0.45
            if side == 'top':
                row = y + i
                if 0 <= row < arr.shape[0]:
                    arr[row, x:x+w] *= darken
            elif side == 'bottom':
                row = y + h - 1 - i
                if 0 <= row < arr.shape[0]:
                    arr[row, x:x+w] *= darken
            elif side == 'left':
                col = x + i
                if 0 <= col < arr.shape[1]:
                    arr[y:y+h, col] *= darken
            elif side == 'right':
                col = x + w - 1 - i
                if 0 <= col < arr.shape[1]:
                    arr[y:y+h, col] *= darken
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def draw_frame(canvas, fx, fy, outer_w, outer_h, frame_px, depth_px, frame_color):
    """
    Draws a beveled picture frame.

    The frame occupies a border of frame_px pixels around the mat.
    Bevel depth_px controls the width of the angled face on each side,
    giving a 3D raised-rail illusion through light/dark face shading.

      outer edge (frame_color base)
      ┌──────────────────────────────┐
      │  top-left bevel (lighter)    │
      │    ┌────────────────────┐    │
      │    │   mat area         │    │
      │    └────────────────────┘    │
      │  bottom-right bevel (darker) │
      └──────────────────────────────┘

    Faces:
      - Flat outer rail face: base frame_color
      - Top/left inner bevel: lighter (light source upper-left)
      - Bottom/right inner bevel: darker
    """
    draw = ImageDraw.Draw(canvas)

    r, g, b = frame_color

    # ── Helpers ────────────────────────────────────────────────────────────
    def lighten(rgb, amt):
        return tuple(min(255, int(c + (255 - c) * amt)) for c in rgb)

    def darken(rgb, amt):
        return tuple(max(0, int(c * (1 - amt))) for c in rgb)

    base   = frame_color
    light  = lighten(base, FRAME_BEVEL_LIGHT)
    dark   = darken(base,  FRAME_BEVEL_DARK)
    # Mid tones for the outer flat rail
    rail_top   = lighten(base, FRAME_BEVEL_LIGHT * 0.3)
    rail_side  = base
    rail_bot   = darken(base, FRAME_BEVEL_DARK * 0.3)

    inner_x = fx + frame_px
    inner_y = fy + frame_px
    inner_r = fx + outer_w - frame_px
    inner_b = fy + outer_h - frame_px

    bevel = min(depth_px, frame_px - 1)

    # ── 1. Fill the whole frame area with base color ───────────────────────
    draw.rectangle([fx, fy, fx + outer_w - 1, fy + outer_h - 1], fill=rail_side)

    # ── 2. Slightly lighter top rail, slightly darker bottom rail ──────────
    # Top band
    draw.rectangle([fx, fy, fx + outer_w - 1, fy + frame_px - bevel - 1], fill=rail_top)
    # Bottom band
    draw.rectangle([fx, fy + outer_h - frame_px + bevel, fx + outer_w - 1, fy + outer_h - 1], fill=rail_bot)

    # ── 3. Bevel faces using trapezoid polygons ────────────────────────────
    # Top bevel (light)
    draw.polygon([
        (fx,           fy + frame_px - bevel),
        (fx + outer_w, fy + frame_px - bevel),
        (inner_r,      inner_y),
        (inner_x,      inner_y),
    ], fill=light)

    # Bottom bevel (dark)
    draw.polygon([
        (fx,           fy + outer_h - frame_px + bevel),
        (fx + outer_w, fy + outer_h - frame_px + bevel),
        (inner_r,      inner_b),
        (inner_x,      inner_b),
    ], fill=dark)

    # Left bevel (light)
    draw.polygon([
        (fx + frame_px - bevel, fy),
        (fx + frame_px - bevel, fy + outer_h),
        (inner_x,               inner_b),
        (inner_x,               inner_y),
    ], fill=light)

    # Right bevel (dark)
    draw.polygon([
        (fx + outer_w - frame_px + bevel, fy),
        (fx + outer_w - frame_px + bevel, fy + outer_h),
        (inner_r,                          inner_b),
        (inner_r,                          inner_y),
    ], fill=dark)

    # ── 4. Thin shadow line inside the frame opening ───────────────────────
    shadow_line = darken(base, 0.6)
    draw.rectangle([inner_x, inner_y, inner_r, inner_b], outline=shadow_line, width=max(1, bevel // 4))

    return canvas


def add_double_mat(input_path, width_in, height_in, mat_depth_in,
                   frame_width_in=None, frame_depth_in=None, frame_color=None,
                   output_path=None):

    src = Path(input_path)
    if not src.exists():
        print(f"Error: file not found: {input_path}")
        sys.exit(1)

    if output_path is None:
        suffix = "_framed" if frame_width_in else "_matted"
        output_path = str(src.parent / f"{src.stem}{suffix}{src.suffix}")

    # ── Inches → pixels ────────────────────────────────────────────────────
    art_w         = round(width_in  * DPI)
    art_h         = round(height_in * DPI)
    outer_px      = round(mat_depth_in * DPI)
    inner_px      = max(4, round(outer_px * INNER_MAT_RATIO))
    reveal_px     = max(2, round(outer_px * REVEAL_RATIO))
    bg_pad_px     = round(outer_px * BACKGROUND_RATIO)
    shadow_spread = max(20, round(outer_px * SHADOW_RATIO))
    shadow_offset = max(10, round(outer_px * SHADOW_OFFSET_RATIO))
    inner_shad_px = max(4, round(inner_px * INNER_SHADOW_RATIO))

    frame_px  = round(frame_width_in * DPI) if frame_width_in else 0
    depth_px  = round(frame_depth_in * DPI) if frame_depth_in else 0

    print(f"Artwork:          {width_in}\" x {height_in}\"  →  {art_w} x {art_h} px")
    print(f"Outer mat:        {mat_depth_in}\"  →  {outer_px} px")
    print(f"Inner accent mat:           {inner_px} px")
    if frame_px:
        print(f"Frame:            {frame_width_in}\" wide, {frame_depth_in}\" depth  →  {frame_px} px / {depth_px} px bevel")

    # ── Resize artwork ─────────────────────────────────────────────────────
    artwork = Image.open(src).convert("RGB")
    artwork = artwork.resize((art_w, art_h), Image.LANCZOS)

    total_border = outer_px + inner_px + reveal_px

    # Mat board dimensions (artwork + mat)
    mat_w = art_w + total_border * 2
    mat_h = art_h + total_border * 2

    # Framed dimensions (mat + frame, if any)
    framed_w = mat_w + frame_px * 2
    framed_h = mat_h + frame_px * 2

    # Shadow is cast by the outermost element (frame or mat)
    shadow_img, shadow_pad = make_soft_shadow(
        framed_w, framed_h, shadow_spread, shadow_offset,
        SHADOW_BLUR_PASSES, SHADOW_COLOR, BACKGROUND_COLOR
    )

    canvas_w = framed_w + shadow_pad * 2 + bg_pad_px * 2
    canvas_h = framed_h + shadow_pad * 2 + bg_pad_px * 2
    print(f"Final canvas:     {canvas_w} x {canvas_h} px\n")

    # ── Build canvas ───────────────────────────────────────────────────────
    canvas = Image.new("RGB", (canvas_w, canvas_h), BACKGROUND_COLOR)

    shadow_x = bg_pad_px
    shadow_y = bg_pad_px
    canvas.paste(shadow_img, (shadow_x, shadow_y), mask=shadow_img.split()[3])

    # Top-left of the outermost element (frame if present, else mat)
    outer_x = shadow_x + shadow_pad
    outer_y = shadow_y + shadow_pad

    # ── Frame ──────────────────────────────────────────────────────────────
    if frame_px > 0 and frame_color:
        canvas = draw_frame(canvas, outer_x, outer_y, framed_w, framed_h,
                            frame_px, depth_px, frame_color)
        mat_x = outer_x + frame_px
        mat_y = outer_y + frame_px
    else:
        mat_x = outer_x
        mat_y = outer_y

    # ── Outer mat ─────────────────────────────────────────────────────────
    outer_mat = Image.new("RGB", (mat_w, mat_h), MAT_COLOR)
    canvas.paste(outer_mat, (mat_x, mat_y))

    # ── Inner mat ─────────────────────────────────────────────────────────
    inner_x = mat_x + outer_px
    inner_y = mat_y + outer_px
    inner_w = art_w + (inner_px + reveal_px) * 2
    inner_h = art_h + (inner_px + reveal_px) * 2
    inner_mat = Image.new("RGB", (inner_w, inner_h), MAT_COLOR)
    canvas.paste(inner_mat, (inner_x, inner_y))

    canvas = apply_inner_mat_shadow(canvas, inner_x, inner_y, inner_w, inner_h,
                                    inner_shad_px, INNER_SHADOW_OPACITY)

    # ── Reveal line ────────────────────────────────────────────────────────
    reveal_x = inner_x + inner_px
    reveal_y = inner_y + inner_px
    reveal_w = art_w + reveal_px * 2
    reveal_h = art_h + reveal_px * 2
    reveal_color = tuple(max(0, c - 15) for c in MAT_COLOR)
    canvas.paste(Image.new("RGB", (reveal_w, reveal_h), reveal_color), (reveal_x, reveal_y))

    # ── Artwork ────────────────────────────────────────────────────────────
    art_x = mat_x + total_border
    art_y = mat_y + total_border
    canvas.paste(artwork, (art_x, art_y))

    # ── Save ──────────────────────────────────────────────────────────────
    canvas.save(output_path, quality=95, dpi=(DPI, DPI))
    print(f"Saved: {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Add a double mat (and optional frame) to an artwork image.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument("input_image",    help="Path to artwork image")
    parser.add_argument("width_in",       type=float, help="Artwork width in inches")
    parser.add_argument("height_in",      type=float, help="Artwork height in inches")
    parser.add_argument("mat_depth_in",   type=float, help="Outer mat depth in inches")
    parser.add_argument("-o", "--output", dest="output_image", default=None,
                        help="Output file path")
    parser.add_argument("--frame-width",  type=float, default=None, metavar="INCHES",
                        help="Frame width in inches (enables frame)")
    parser.add_argument("--frame-depth",  type=float, default=None, metavar="INCHES",
                        help="Frame depth/bevel in inches (default: half of frame-width)")
    parser.add_argument("--frame-color",  type=str,   default=None, metavar="COLOR",
                        help="Frame color as R,G,B or #RRGGBB (e.g. 80,60,40 or #503C28)")

    args = parser.parse_args()

    frame_color = None
    if args.frame_color:
        try:
            frame_color = parse_color(args.frame_color)
        except ValueError as e:
            print(f"Error: {e}")
            sys.exit(1)

    frame_depth = args.frame_depth
    if args.frame_width and frame_depth is None:
        frame_depth = args.frame_width / 2  # sensible default

    add_double_mat(
        args.input_image,
        args.width_in,
        args.height_in,
        args.mat_depth_in,
        frame_width_in=args.frame_width,
        frame_depth_in=frame_depth,
        frame_color=frame_color,
        output_path=args.output_image,
    )


if __name__ == "__main__":
    main()

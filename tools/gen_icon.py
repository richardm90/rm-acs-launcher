#!/usr/bin/env python3
"""Regenerates data/rm-acs-launcher.png.

Colours, border thickness and "RM" position/size are lifted directly from
rm-5250's tools/gen_icon.cpp (../rm-5250), so both apps' icons stay visually
consistent -- same navy/orange palette, same Liberation Sans "RM" wordmark
synthetically thickened towards a Black weight (Liberation Sans has no true
Black), sitting in the same place at the same size relative to the canvas.

rm-5250 pairs "RM" with a "5250" wordmark below it. This app has no such
label, so a right-pointing "launch" triangle -- this app's existing badge --
fills that same slot instead, at that slot's position and height.

Run with no arguments from the repo root:
    python3 tools/gen_icon.py
"""
import os

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_PATH = os.path.join(REPO_ROOT, "data", "rm-acs-launcher.png")

FONT_BOLD_PATH = "/usr/share/fonts/liberation/LiberationSans-Bold.ttf"

# Palette: navy background, gold border, orange wordmark/badge -- matches
# rm-5250's tools/gen_icon.cpp kBackground/kBorder/kText exactly (border and
# text were briefly the same orange, then split back apart there once a
# distinct gold border read better at small sizes).
BACKGROUND = (0x0F, 0x25, 0x47, 255)
BORDER = (0xD9, 0x82, 0x2B, 255)
TEXT = (0xF2, 0x7C, 0x24, 255)

# Proportions, as fractions of the canvas -- copied from rm-5250's
# kBorderFraction/kRmTop/kRmHeight. kTextTop/kTextHeight is rm-5250's slot
# for its "5250" wordmark; here it holds the launch-triangle badge instead.
BORDER_FRACTION = 16.0 / 1024.0
RM_TOP = 252.0 / 1024.0
RM_HEIGHT = 294.0 / 1024.0
BADGE_TOP = 626.0 / 1024.0
BADGE_HEIGHT = 215.0 / 1024.0

# Synthetic-Black thickening applied to "RM", as a fraction of the
# reference pixel size below -- matches rm-5250's kThickenFraction. Applied
# as PIL's per-glyph stroke_width rather than rm-5250's QPainterPathStroker
# dilation, but at the same relative weight.
THICKEN_FRACTION = 0.02
REFERENCE_PIXEL_SIZE = 1000

# rm-5250 keeps a badge triangle's own aspect ratio; equilateral (vertical
# edge trailing, apex leading) reads as a clean "launch" glyph at any size.
BADGE_ASPECT = 0.87  # width / height

SIZE = 512


def fit_text(text, target_height, stroke_fraction=0.0):
    """Returns (font, stroke_width, ink_bbox) sized so the glyphs' own ink
    height equals target_height, following rm-5250's approach of measuring
    proportions once at a reference size and scaling uniformly from there."""
    trial_size = REFERENCE_PIXEL_SIZE
    font = ImageFont.truetype(FONT_BOLD_PATH, trial_size)
    stroke_width = round(stroke_fraction * trial_size)
    bbox = font.getbbox(text, stroke_width=stroke_width)
    ink_height = bbox[3] - bbox[1]

    scale = target_height / ink_height
    final_size = max(1, round(trial_size * scale))
    font = ImageFont.truetype(FONT_BOLD_PATH, final_size)
    stroke_width = round(stroke_fraction * final_size)
    bbox = font.getbbox(text, stroke_width=stroke_width)
    return font, stroke_width, bbox


def draw_centered_text(draw, canvas_size, text, target_top, target_height):
    font, stroke_width, bbox = fit_text(text, target_height, THICKEN_FRACTION)
    left, top, right, bottom = bbox
    origin_x = canvas_size / 2.0 - (left + right) / 2.0
    origin_y = target_top - top
    draw.text(
        (origin_x, origin_y),
        text,
        font=font,
        fill=TEXT,
        stroke_width=stroke_width,
        stroke_fill=TEXT,
    )


def draw_launch_badge(draw, canvas_size, target_top, target_height):
    height = target_height
    width = height * BADGE_ASPECT
    left = (canvas_size - width) / 2.0
    right = left + width
    top = target_top
    bottom = top + height
    mid_y = (top + bottom) / 2.0
    draw.polygon([(left, top), (left, bottom), (right, mid_y)], fill=TEXT)


def render_icon(size):
    image = Image.new("RGBA", (size, size), BORDER)
    draw = ImageDraw.Draw(image)

    border = max(1, round(size * BORDER_FRACTION))
    draw.rectangle(
        [border, border, size - border - 1, size - border - 1], fill=BACKGROUND
    )

    draw_centered_text(draw, size, "RM", size * RM_TOP, size * RM_HEIGHT)
    draw_launch_badge(draw, size, size * BADGE_TOP, size * BADGE_HEIGHT)

    return image


def main():
    image = render_icon(SIZE)
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    image.save(OUTPUT_PATH, "PNG")
    print(f"wrote {OUTPUT_PATH} ({image.width}x{image.height})")


if __name__ == "__main__":
    main()

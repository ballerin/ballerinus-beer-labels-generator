#!/usr/bin/env python3
"""
Beer Label Generator — Ballerinus
==================================
Reads a YAML config, loads images from source/, and composes an oval gothic
label PNG (Franziskaner‑style).

Ring structure (outside → inside):
  1. Solid primary ring
  2. Secondary ring
  3. Background band (contains arched name + style + ABV + volume)
  4. Solid primary inner ring
  5. Centerpiece area (central character, clipped to inner ring)

Usage:
    python scripts/generate_label.py configs/apple_cider.yaml
    python scripts/generate_label.py configs/apple_cider.yaml -o out.png
"""

import argparse
import math
import os
import sys
from pathlib import Path
from typing import Optional, Tuple

import yaml
from PIL import Image, ImageDraw, ImageFont
import aggdraw

# ---------------------------------------------------------------------------
# Project root
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "source"
CENTERPIECES = SOURCE / "centerpieces"
LOGOS = SOURCE / "logos"
FONTS = SOURCE / "fonts"
OUTPUT = ROOT / "output" / "png"


# ===================================================================
# Anti-aliased ellipse helpers  (aggdraw — PIL has no AA support)
# ===================================================================
def aa_ellipse_fill(draw_ag, bbox, color):
    """Filled anti-aliased ellipse."""
    brush = aggdraw.Brush(color)
    draw_ag.ellipse(bbox, brush)


def aa_ellipse_outline(draw_ag, bbox, color, width):
    """Outlined anti-aliased ellipse."""
    pen = aggdraw.Pen(color, width)
    draw_ag.ellipse(bbox, pen)


def aa_flush(draw_ag):
    """Commit aggdraw to the underlying PIL image."""
    draw_ag.flush()


# ===================================================================
# Helpers
# ===================================================================
def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def load_image(path: Path,
               size: Optional[Tuple[int, int]] = None
               ) -> Optional[Image.Image]:
    if not path.exists():
        print(f"  ⚠  Image not found: {path}  (skipped)",
              file=sys.stderr)
        return None
    img = Image.open(path).convert("RGBA")
    if size:
        img.thumbnail(size, Image.LANCZOS)
    return img


def load_fonts(config: dict):
    """Load the gothic font (or fallback).

    Font sizes can be overridden in config.
    """
    font_name = config.get("font", "gothic.ttf")
    font_path = FONTS / font_name
    sizes = {
        "brand": int(
            (config.get("brand") or {}).get("size", 48)
            if isinstance(config.get("brand"), dict)
            else config.get("brand_size", 48)
        ),
        "style": int(
            (config.get("style") or {}).get("size", 32)
            if isinstance(config.get("style"), dict)
            else config.get("style_size", 32)
        ),
        "info": int((config.get("info") or {}).get("size", 26)),
    }
    fonts = {}
    for key, size in sizes.items():
        try:
            if font_path.exists():
                fonts[key] = ImageFont.truetype(str(font_path), size)
            else:
                fonts[key] = ImageFont.truetype(
                    "/usr/share/fonts/truetype/dejavu/"
                    "DejaVuSans-Bold.ttf", size)
        except Exception:
            fonts[key] = ImageFont.load_default()
    return fonts


# ===================================================================
# Oval geometry helpers
# ===================================================================
def oval_bbox(cx: int, cy: int, rx: int, ry: int) -> Tuple[int, int, int, int]:
    return (cx - rx, cy - ry, cx + rx, cy + ry)


def oval_point(cx: int, cy: int, rx: int, ry: int,
               angle_deg: float) -> Tuple[float, float]:
    rad = math.radians(angle_deg)
    return (cx + rx * math.cos(rad), cy - ry * math.sin(rad))


# ===================================================================
# Arched text — renders each character individually along an
# elliptical arc with proportional character-width spacing.
# ===================================================================
def arched_text(
    draw: ImageDraw.Draw,
    text: str,
    cx: int, cy: int,
    arc_rx: float, arc_ry: float,
    start_deg: float, end_deg: float,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int],
    region: str = "top",
):
    n = len(text)
    if n <= 1:
        return

    # Pre-compute each character's pixel width for proportional
    # spacing.  Wide letters (W, M) get more room; narrow letters
    # (i, l) get less.
    char_widths = []
    for ch in text:
        bbox = draw.textbbox((0, 0), ch, font=font)
        char_widths.append(bbox[2] - bbox[0])
    total_width = sum(char_widths)

    span = end_deg - start_deg
    # running sum of widths up to the *start* of the current character
    cumul = 0.0

    for i, (ch, cw) in enumerate(zip(text, char_widths)):
        # Place the centre of this character proportionally along the arc.
        frac = (
            (cumul + cw / 2.0) / total_width
            if total_width > 0 else i / (n - 1)
        )
        cumul += cw

        angle = start_deg + frac * span
        rad = math.radians(angle)
        px = cx + arc_rx * math.cos(rad)
        py = cy - arc_ry * math.sin(rad)

        bbox = draw.textbbox((0, 0), ch, font=font)
        cw_px, ch_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        char_im = Image.new("RGBA", (cw_px + 10, ch_h + 10), (0, 0, 0, 0))
        cd = ImageDraw.Draw(char_im)
        cd.text((5 - bbox[0], 5 - bbox[1]), ch, font=font, fill=fill)

        rot = (angle - 270) if region == "top" else (angle - 90)
        rotated = char_im.rotate(rot, expand=True, resample=Image.BICUBIC)

        ix = int(px - rotated.width / 2)
        iy = int(py - rotated.height / 2)
        draw._image.paste(rotated, (ix, iy), rotated)


# ===================================================================
# MAIN COMPOSER
# ===================================================================
def generate_label(config_path: str,
                   output_path: Optional[str] = None) -> str:
    with open(config_path) as fh:
        cfg = yaml.safe_load(fh)

    brand_cfg = cfg.get("brand", {})
    if isinstance(brand_cfg, dict):
        brand = brand_cfg.get("text", "")
        brand_arc = float(brand_cfg.get("arc", 132))
        brand_off = float(brand_cfg.get("offset", 0))
    else:
        brand = brand_cfg
        brand_arc = float(cfg.get("brand_arc", 132))
        brand_off = float(cfg.get("brand_offset", 0))

    style_cfg = cfg.get("style", {})
    if isinstance(style_cfg, dict):
        style = style_cfg.get("text", "")
        style_arc = float(style_cfg.get("arc", 108))
        style_off = float(style_cfg.get("offset", 0))
    else:
        style = style_cfg
        style_arc = float(cfg.get("style_arc", 108))
        style_off = float(cfg.get("style_offset", 0))
    info_cfg = cfg.get("info", {})
    info_left = info_cfg.get("left", "")
    info_right = info_cfg.get("right", "")

    col = cfg["colors"]
    pri = hex_to_rgb(col["primary"])
    sec = hex_to_rgb(col["secondary"])
    bg_fill = hex_to_rgb(col["background"])
    txt = hex_to_rgb(col["text"])

    dims = cfg.get("dimensions", {})
    W = int(dims.get("canvas_width", 750))
    H = int(dims.get("canvas_height", 1100))
    margin_x = int(dims.get("margin_x", 25))
    margin_y = int(dims.get("margin_y", 90))

    fonts = load_fonts(cfg)

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    cx, cy = W // 2, H // 2
    O_rx = W // 2 - margin_x
    O_ry = H // 2 - margin_y

    # ---- concentric ring layout (outside → inside) ----
    rings = cfg.get("rings", {})
    r1w = int(rings.get("outer_width", 10))
    s2w = int(rings.get("secondary_width", 10))
    r4w = int(rings.get("inner_width", 7))
    band_width = int(rings.get("band_width", 82))

    ag = aggdraw.Draw(canvas)

    # 1. outer ring
    aa_ellipse_outline(ag, oval_bbox(cx, cy, O_rx, O_ry), pri, r1w)

    # 2. secondary ring (inner edge of outer ring)
    S_rx = O_rx - r1w // 2 - s2w // 2
    S_ry = O_ry - r1w // 2 - s2w // 2
    aa_ellipse_outline(ag, oval_bbox(cx, cy, S_rx, S_ry), sec, s2w)

    # 3. background band fill
    band_outer_rx = S_rx - s2w // 2
    band_outer_ry = S_ry - s2w // 2
    band_inner_rx = band_outer_rx - band_width
    band_inner_ry = band_outer_ry - band_width
    aa_ellipse_fill(
        ag, oval_bbox(cx, cy, band_outer_rx, band_outer_ry), bg_fill)

    # 4. inner ring
    I_rx = band_inner_rx
    I_ry = band_inner_ry
    aa_ellipse_outline(ag, oval_bbox(cx, cy, I_rx, I_ry), pri, r4w)

    # 5. centerpiece area
    cp_rx = I_rx - r4w // 2
    cp_ry = I_ry - r4w // 2
    aa_ellipse_fill(ag, oval_bbox(cx, cy, cp_rx, cp_ry), bg_fill)

    # clip canvas to outer edge of outer ring
    aa_flush(ag)
    clip_mask = Image.new("L", (W, H), 0)
    clip_ag = aggdraw.Draw(clip_mask)
    aa_ellipse_fill(
        clip_ag,
        oval_bbox(cx, cy, O_rx + r1w // 2, O_ry + r1w // 2),
        255)
    aa_flush(clip_ag)
    canvas.putalpha(clip_mask)

    # ---- centerpiece (separate layer, clipped to inner ring) ----
    cp_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cp_ag = aggdraw.Draw(cp_layer)
    aa_ellipse_fill(cp_ag, oval_bbox(cx, cy, cp_rx, cp_ry), bg_fill)
    aa_flush(cp_ag)

    cp_cfg = cfg.get("centerpiece", {})
    if isinstance(cp_cfg, str):
        cp_cfg = {"image": cp_cfg}
    cp_image = cp_cfg.get("image", "")
    cp_zoom = float(cp_cfg.get("zoom", 1.0))
    cp_ox = int(cp_cfg.get("offset_x", 0))
    cp_oy = int(cp_cfg.get("offset_y", 15))

    if cp_image:
        char_img = load_image(CENTERPIECES / cp_image)
        if char_img:
            # scale factor so figure fits within the oval (ellipse
            # axes differ from a true circle, hence 0.56 / 0.52)
            max_fh = int(cp_ry * 2 * 0.56 * cp_zoom)
            max_fw = int(cp_rx * 2 * 0.52 * cp_zoom)
            char_img.thumbnail((max_fw, max_fh), Image.LANCZOS)
            fx = cx - char_img.width // 2 + cp_ox
            fy = cy - char_img.height // 2 + cp_oy
            cp_layer.paste(char_img, (fx, fy), char_img)

    # clip to inner ring and paste onto canvas
    cp_mask = Image.new("L", (W, H), 0)
    cm_ag = aggdraw.Draw(cp_mask)
    aa_ellipse_fill(cm_ag, oval_bbox(cx, cy, cp_rx, cp_ry), 255)
    aa_flush(cm_ag)
    cp_layer.putalpha(cp_mask)
    canvas.paste(cp_layer, (0, 0), cp_layer)

    # ---- logos ----
    text_rx = (band_outer_rx + band_inner_rx) / 2
    text_ry = (band_outer_ry + band_inner_ry) / 2

    logos_cfg = cfg.get("logos", {})
    logo_recolor = logos_cfg.get("recolor")
    flip_left = bool(logos_cfg.get("flip_left", False))
    flip_right = bool(logos_cfg.get("flip_right", False))

    for side, angle, do_flip in [
        ("left", 180, flip_left),
        ("right", 0, flip_right),
    ]:
        logo_name = logos_cfg.get(side, "")
        if not logo_name:
            continue
        logo_sz = int(logos_cfg.get(
            f"{side}_size", logos_cfg.get("size", 60)))
        logo_img = load_image(LOGOS / logo_name, (logo_sz, logo_sz))
        if not logo_img:
            continue

        if logo_recolor:
            orig_alpha = logo_img.split()[3]
            target = hex_to_rgb(logo_recolor)
            logo_img = Image.new("RGBA", logo_img.size, target + (255,))
            logo_img.putalpha(orig_alpha)

        if do_flip:
            logo_img = logo_img.transpose(Image.FLIP_LEFT_RIGHT)

        lx_px, ly_px = oval_point(cx, cy, text_rx, text_ry, angle)
        canvas.paste(logo_img,
                     (int(lx_px - logo_img.width / 2),
                      int(ly_px - logo_img.height / 2)),
                     logo_img)

    # ---- arched text ----
    # style at top, brand at bottom

    # Style at top of band
    arched_text(draw, style, cx, cy,
                text_rx + style_off, text_ry + style_off,
                270 - style_arc / 2, 270 + style_arc / 2,
                font=fonts["style"], fill=txt, region="top")

    # Brand at bottom of band
    arched_text(draw, brand, cx, cy,
                text_rx + brand_off, text_ry + brand_off,
                90 + brand_arc / 2, 90 - brand_arc / 2,
                font=fonts["brand"], fill=txt, region="bottom")

    # info text (ABV / volume) spread from bottom centre
    info_angle = float(info_cfg.get("angle", 90))
    mid_rx = (band_outer_rx + band_inner_rx) / 2
    mid_ry = (band_outer_ry + band_inner_ry) / 2

    if info_left:
        lx, ly = oval_point(cx, cy, mid_rx, mid_ry, 90 + info_angle)
        bb = draw.textbbox((0, 0), info_left, font=fonts["info"])
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        draw.text((int(lx - tw / 2), int(ly - th / 2)),
                  info_left, fill=txt, font=fonts["info"])

    if info_right:
        rx, ry = oval_point(cx, cy, mid_rx, mid_ry, 90 - info_angle)
        bb = draw.textbbox((0, 0), info_right, font=fonts["info"])
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        draw.text((int(rx - tw / 2), int(ry - th / 2)),
                  info_right, fill=txt, font=fonts["info"])

    # ---- save ----
    if output_path is None:
        stem = Path(config_path).stem
        output_path = str(OUTPUT / f"{stem}.png")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    canvas.save(output_path)
    print(f"✅ Label saved → {output_path}")
    return output_path


# ===================================================================
# Entry point
# ===================================================================
if __name__ == "__main__":
    p = argparse.ArgumentParser(
        description="Generate a Ballerinus beer label PNG")
    p.add_argument("config", help="Path to YAML config file")
    p.add_argument("-o", "--output", help="Output PNG path", default=None)
    args = p.parse_args()
    generate_label(args.config, args.output)

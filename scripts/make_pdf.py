#!/usr/bin/env python3
"""
A4 PDF Maker — Ballerinus
===========================
Takes one or more label PNGs and tiles copies onto an A4 sheet, saving a
print‑ready PDF at 300 DPI.

Usage:
    python scripts/make_pdf.py output/png/apple_cider.png
    python scripts/make_pdf.py output/png/apple_cider.png \
        -n 6 -o output/pdf/cider_sheet.pdf
    python scripts/make_pdf.py lbl1.png lbl2.png lbl3.png
"""

import argparse
import os
import sys
from pathlib import Path

from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas

# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PDF = ROOT / "output" / "pdf"

# A4 in points (reportlab) = 595.27 × 841.89 pt
A4_W, A4_H = A4  # points

# 300 DPI → pixel dimensions for a full A4 raster
DPI = 300
A4_PX_W = int(A4_W / 72 * DPI)  # ~2480
A4_PX_H = int(A4_H / 72 * DPI)  # ~3508


# ---------------------------------------------------------------------------
def make_pdf(
    png_paths: list[str],
    output_path: str | None = None,
    copies_per_label: int = 4,
    cols: int = 2,
    rows: int = 2,
):
    """
    Compose an A4 PDF sheet with labels tiled in a grid.

    If one PNG is given it is repeated `copies_per_label` times.
    If multiple PNGs are given they are cycled to fill the grid.
    """
    # --- load all label images ---
    images: list[Image.Image] = []
    for p in png_paths:
        img = Image.open(p).convert("RGBA")
        images.append(img)

    if not images:
        print("❌ No images provided.", file=sys.stderr)
        sys.exit(1)

    # If only one image, repeat it
    if len(images) == 1 and copies_per_label > 1:
        images = images * copies_per_label

    total_slots = cols * rows
    images = images[:total_slots]  # truncate to grid size
    # Pad with last image if we have fewer
    while len(images) < total_slots:
        images.append(images[-1])

    # compute cell dimensions
    margin_x = 10 * mm  # 10 mm margins
    margin_y = 12 * mm
    usable_w = A4_W - 2 * margin_x
    usable_h = A4_H - 2 * margin_y
    cell_w = usable_w / cols
    cell_h = usable_h / rows

    # --- scale labels to fit cells (keep aspect ratio) ---
    cell_w_px = cell_w / 72 * DPI
    cell_h_px = cell_h / 72 * DPI

    scaled_images: list[Image.Image] = []
    for img in images:
        scaled = img.copy()
        scale = min(cell_w_px / img.width, cell_h_px / img.height)
        new_w = int(img.width * scale)
        new_h = int(img.height * scale)
        scaled = scaled.resize((new_w, new_h), Image.LANCZOS)
        scaled_images.append(scaled)

    # --- build the full A4 raster ---
    sheet = Image.new("RGBA", (A4_PX_W, A4_PX_H), (255, 255, 255, 255))

    margin_x_px = int(margin_x / 72 * DPI)
    margin_y_px = int(margin_y / 72 * DPI)
    cell_w_px_int = int(cell_w_px)
    cell_h_px_int = int(cell_h_px)

    for idx, img in enumerate(scaled_images):
        col = idx % cols
        row = idx // cols
        # Centre the label inside its cell
        x_offset = (
            margin_x_px + col * cell_w_px_int
            + (cell_w_px_int - img.width) // 2
        )
        y_offset = (
            margin_y_px + row * cell_h_px_int
            + (cell_h_px_int - img.height) // 2
        )
        sheet.paste(img, (x_offset, y_offset), img)

    # flatten to RGB, save as JPEG for reportlab embedding
    temp_jpg = str(OUTPUT_PDF / "_temp_sheet.jpg")
    os.makedirs(OUTPUT_PDF, exist_ok=True)
    sheet_rgb = Image.new("RGB", sheet.size, (255, 255, 255))
    sheet_rgb.paste(sheet, mask=sheet.split()[3])
    sheet_rgb.save(temp_jpg, quality=95)

    if output_path is None:
        stem = Path(png_paths[0]).stem
        output_path = str(OUTPUT_PDF / f"{stem}_sheet.pdf")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    c = rl_canvas.Canvas(output_path, pagesize=A4)
    c.drawImage(temp_jpg, 0, 0, width=A4_W, height=A4_H)
    c.showPage()
    c.save()

    os.remove(temp_jpg)
    print(f"✅ PDF saved → {output_path}  ({total_slots} labels on A4)")


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Tile beer labels onto an A4 PDF sheet"
    )
    parser.add_argument("pngs", nargs="+", help="One or more label PNG files")
    parser.add_argument(
        "-n", "--copies", type=int, default=4,
        help="Copies of a single label to tile (default: 4)",
    )
    parser.add_argument("-o", "--output", help="Output PDF path", default=None)
    parser.add_argument("--cols", type=int, default=2)
    parser.add_argument("--rows", type=int, default=2)
    args = parser.parse_args()
    make_pdf(args.pngs, args.output, args.copies, args.cols, args.rows)

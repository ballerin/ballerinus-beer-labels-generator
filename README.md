# 🍺 Ballerinus Beer Label Generator

Generate Franziskaner‑style oval gothic beer labels from YAML config files.

My goal was to create a simple, flexible tool for designing custom labels for my homebrewed beers, without the need for modifiying vector graphics by hand at every iteration. 


<p align="center">
  <img src="output/png/weissbier.png" width="30%" alt="Weissbier" />
  &nbsp;
  <img src="output/png/stout.png" width="30%" alt="Stout" />
  &nbsp;
  <img src="output/png/apple_cider.png" width="30%" alt="Apple Cider" />
</p>

## Project structure

```
beer_labels/
├── configs/                  # YAML configs — one per beer
│   ├── apple_cider.yaml
│   ├── stout.yaml
│   └── weissbier.yaml
├── source/
│   ├── backgrounds/          # Background textures (optional)
│   ├── centerpieces/          # Central character (transparent PNG)
│   ├── logos/                # Side emblems (transparent PNG)
│   └── fonts/                # Gothic .ttf font
├── output/
│   ├── png/                  # Generated single-label PNGs
│   └── pdf/                  # A4 print‑ready PDF sheets
├── scripts/
│   ├── generate_label.py     # Compose one label PNG from config
│   └── make_pdf.py           # Tile labels onto an A4 PDF
├── requirements.txt
└── README.md
```

## Quick start

### 1. Create a virtual environment & install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Add a gothic font

Place any **gothic / blackletter `.ttf`** font in `source/fonts/`.

Set the font name in your config (see below).  If the font is **not** found,
the script tries the system DejaVu Sans Bold (Linux only), then falls back to
PIL's default bitmap font as a last resort.

### 3. Add your images

| Folder             | What goes there                                         |
|--------------------|---------------------------------------------------------|
| `source/centerpieces/` | Central character — any PNG or JPEG                 |
| `source/logos/`    | Side emblems — wheat, apple, coffee, hop, etc.          |

### 4. Write a config

Copy one of the examples in `configs/` and edit it.  Full config reference:

```yaml
# ── Brand (bottom arch) ──────────────────────────────────────────
brand:
  text: "BALLERINUS"       # text displayed along the bottom arc
  arc: 100                 # angular span in degrees
  size: 82                 # font size (px)
  offset: -1               # radial offset from the band midline

# ── Style (top arch) ─────────────────────────────────────────────
style:
  text: "Weißbier"         # text displayed along the top arc
  arc: 60                  # angular span in degrees
  size: 72                 # font size (px)
  offset: 0                # radial offset from the band midline

# ── Info text (left / right of bottom centre) ────────────────────
info:
  left: "4.6%"             # ABV (left side)
  right: "33cl"            # volume (right side)
  size: 38                 # font size (px)
  angle: 115               # angular spread from bottom centre (90°)

# ── Logos (side emblems in the band) ─────────────────────────────
logos:
  left: "wheat.png"        # filename in source/logos/
  right: "wheat.png"
  left_size: 180           # max dimension in px (default: 60)
  right_size: 180
  recolor: "#E8D5A3"       # optional — tint logo to this hex colour
  flip_left: true          # optional — mirror the left logo
  flip_right: false        # optional — mirror the right logo

# ── Colours ──────────────────────────────────────────────────────
colors:
  primary: "#ffbf00"       # outer & inner rings
  secondary: "#E8D5A3"     # middle ring
  background: "#0D0D0D"    # label background & band fill
  text: "#E8D5A3"          # text colour

# ── Rings ────────────────────────────────────────────────────────
rings:
  outer_width: 16          # outer solid ring thickness (px)
  secondary_width: 16      # middle ring thickness (px)
  inner_width: 10          # inner solid ring thickness (px)
  band_width: 100          # background band radial width (px)

# ── Centerpiece ──────────────────────────────────────────────────
centerpiece:
  image: "monk.png"        # filename in source/centerpieces/
  zoom: 2.1                # scale factor (1.0 = default)
  offset_x: -15            # horizontal nudge (px)
  offset_y: 0              # vertical nudge (px)

# ── Dimensions ───────────────────────────────────────────────────
dimensions:
  canvas_width: 800        # output PNG width (px)
  canvas_height: 1000      # output PNG height (px)
  margin_x: 20             # horizontal margin from canvas edge
  margin_y: 20             # vertical margin from canvas edge

# ── Font ─────────────────────────────────────────────────────────
font: "OldLondon.ttf"      # .ttf file in source/fonts/
```

### 5. Generate a label

```bash
python scripts/generate_label.py configs/weissbier.yaml
# → output/png/weissbier.png
```

Custom output path:

```bash
python scripts/generate_label.py configs/weissbier.yaml -o my_label.png
```

### 6. Make an A4 PDF sheet

Tile copies of one label (default 2×2 grid):

```bash
python scripts/make_pdf.py output/png/weissbier.png
# → output/pdf/weissbier_sheet.pdf
```

Mix different labels on the same sheet:

```bash
python scripts/make_pdf.py cider.png stout.png weiss.png
```

Custom grid and copy count:

```bash
python scripts/make_pdf.py label.png -n 6 --cols 3 --rows 2
```

## Label design

The label follows the classic Franziskaner oval layout with five concentric
layers (outside → inside):

1. **Solid primary ring** — outermost border
2. **Secondary ring** — accent colour
3. **Background band** — dark fill containing:
   - Beer style arched at the **top**
   - Brand name arched at the **bottom**
   - Side emblems (logos)
   - ABV / volume info
4. **Solid primary inner ring** — inner border
5. **Centerpiece area** — central character, clipped to the inner ring

All ovals are anti-aliased via `aggdraw` for smooth edges.

### Arched text spacing

Characters are spaced **proportionally** to their pixel width.  Wide letters
(W, M) get more room on the arc than narrow letters (i, l), producing natural
kerning along the curve.

### Logo recolouring

If `recolor` is set under `logos:`, the logo image is tinted to that colour
while preserving its alpha channel.  If omitted, the logo is pasted with its
**original** colours.

## Attribution

### Centerpieces

| File                 | Used by         | Source               |
|----------------------|-----------------|----------------------|
| `monk.png`           | weissbier       | AI‑generated (personal) |
| `brewmaster.png`     | stout           | AI‑generated (personal) |
| `picking_apples.png` | apple cider     | AI‑generated (personal) |

### Side emblems

| File         | Used by                        | Source                                            |
|--------------|--------------------------------|---------------------------------------------------|
| `wheat.png`  | weissbier               | [The Noun Project](https://thenounproject.com/icon/wheat-28449/) |
| `coffee.png` | stout                          | [FreeIconsPNG](https://www.freeiconspng.com/img/13667) |
| `apple.png`  | apple cider                    | [The Noun Project](https://thenounproject.com/icon/apple-8379344/) |

### Fonts

| File             | Source |
|------------------|--------|
| `OldLondon.ttf`  | [DaFont](https://www.dafont.com/old-london.font)      |

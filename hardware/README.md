# Khru Chang box: hardware and printed parts

**Status: designed and rendered, not yet test-printed.** The STLs come straight from the Blender model that the renders use, so treat them as a first draft: check wall thickness, clearances and screw positions before printing a set.

![Exploded assembly](../docs/renders/assembly/exploded.jpg)

## Parts list

| Part | Qty | Notes |
|---|---|---|
| NVIDIA Jetson Orin Nano Super Developer Kit | 1 | about $249; powered by its 19 V DC barrel adapter (7–25 W) |
| SSD1306 0.96" OLED, 128×64, I2C | 1–2 | screen A shows the elephant face and status; screen B (optional) the QR codes. Wiring table: `khru-chang-hackathon-plan.md` §8 |
| Female-to-female jumper wires | 4 per screen | 3.3 V, SDA, SCL, GND to the 40-pin header (screen A on bus 7: pins 1, 3, 5, 6) |
| M3 × 10 screws | 2 | base plate to shell (heat-set inserts in the shell recommended) |
| USB-C cable | 1 | set-up link to a laptop only; not needed in use |
| Printed parts | 7 | below |

## Printed parts (`stl/`, millimetres)

| File | Size (mm) | Suggested material and colour |
|---|---|---|
| `shell.stl` | 171 × 141 × 116 | PLA or PETG, pale blue-grey; ears, trunk and tail are one piece with the shell |
| `base_plate.stl` | 168 × 136 × 10 | PLA, terracotta |
| `window_frame.stl` | 44 × 55 × 7 | PLA, turmeric |
| `inner_ear_left.stl`, `inner_ear_right.stl` | 20 × 29 × 41 | PLA, terracotta inlays |
| `screen_bezel_a.stl`, `screen_bezel_b.stl` | 40 × 3 × 28 | PLA, terracotta / turmeric |

The domed window over the Jetson is clear acrylic (or clear PETG) and is not included as an STL.

**Suggested print settings (untested):** 0.2 mm layers, 3 walls, 15 % gyroid infill. Print the shell with tree supports under the ears and trunk; the other parts print flat without supports. The shell fits a 220 × 220 mm bed.

## Renders

`docs/renders/assembly/` has `assembled.jpg`, `exploded.jpg` and `exploded-slide.png` (deck layout, title space on the left). The screens show the box's real display frames, generated with `backend/display.py`. In the renders the two M3 screws are drawn 1.6× larger than life so they're visible.

Regenerate everything (Blender 4.2+ or 5.x, Cycles):

```bash
# the two screen textures (the real celebrate frame and the open-app QR page)
mkdir -p SCRATCH/tex && uv run --python 3.10 --with pillow --with qrcode python -c "
from PIL import Image; from backend import display
a = display.render_single({'mood': 'celebrate', 'line1': 'ป.2 คณิต', 'line2': '⭐ 5/5', 'wifi': 'KhruChang'}, 1.0)
b = display.render_qr_page('app', {'mood': 'idle', 'line1': '', 'line2': '', 'wifi': 'KhruChang'})
for im, n in ((a, 'oled_a'), (b, 'oled_b')): im.convert('L').resize((512, 256), Image.NEAREST).convert('RGB').save(f'SCRATCH/tex/{n}.png')"
blender -b -P tools/khru_chang_model/render_assembly.py -- stills docs/renders/assembly SCRATCH 1920 1080 40
blender -b -P tools/khru_chang_model/render_assembly.py -- stl hardware SCRATCH
KC_FRAMES=72 blender -b -P tools/khru_chang_model/render_assembly.py -- anim /tmp SCRATCH 1280 720 16
```

Stills are rendered on a transparent background with a shadow-catcher floor and composited onto the deck's cream (#F7F0E1).

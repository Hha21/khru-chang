"""The box's OLED(s): Khru Chang's elephant face + status.

- One screen (bus 7):  face on the left 64x64, status on the right 64x64.
- Two screens:         face full-size on screen A (bus 7), status on screen B (bus 1).
Screens are detected at startup; with none, the backend runs normally (the dashboard can show /api/box).
Uses the SSD1306 driver from ~/jetson-lab/oledkit (KC_OLEDKIT to change).

Preview without hardware:  python -m backend.display preview out_dir/
"""
import math
import os
import sys
import threading
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 128, 64
THAI_FONTS = ["/usr/share/fonts/opentype/tlwg/Waree.otf", "/usr/share/fonts/truetype/tlwg/Waree.ttf",
              "/usr/share/fonts/opentype/tlwg/Loma.otf", "/usr/share/fonts/truetype/tlwg/Loma.ttf",
              "/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf"]
_font_cache = {}


def font(size: int):
    if size not in _font_cache:
        for path in THAI_FONTS:
            if Path(path).exists():
                _font_cache[size] = ImageFont.truetype(path, size)
                break
        else:
            _font_cache[size] = ImageFont.load_default()
    return _font_cache[size]


# ---- the elephant -------------------------------------------------------------------------
def draw_elephant(d: ImageDraw.ImageDraw, ox: int, oy: int, s: float, mood: str, t: float):
    """Draw a 64x64-unit elephant face at (ox, oy), scaled by s. t = seconds, for animation."""
    def P(x, y):
        return (ox + x * s, oy + y * s)

    def box(x0, y0, x1, y1):
        return [P(x0, y0), P(x1, y1)]

    # ears (big, behind the head), then the head over them
    d.ellipse(box(1, 10, 25, 44), outline=1, width=max(1, int(2 * s)), fill=0)
    d.ellipse(box(39, 10, 63, 44), outline=1, width=max(1, int(2 * s)), fill=0)
    d.ellipse(box(13, 6, 51, 46), outline=1, width=max(1, int(2 * s)), fill=0)
    # trunk: two curves down from the middle of the face, curling up at the end
    lw = max(1, int(2 * s))
    sway = math.sin(t * 2.0) * 1.5 if mood in ("happy", "encouraging") else 0
    d.line([P(28, 34), P(27 + sway, 46), P(29 + sway, 55), P(35 + sway, 58), P(39 + sway, 54)], fill=1, width=lw)
    d.line([P(36, 34), P(35 + sway, 45), P(36 + sway, 51), P(39 + sway, 54)], fill=1, width=lw)

    # eyes
    blink = (t % 4.0) < 0.15 and mood in ("idle", "listening")
    ex = [(23, 26), (41, 26)]
    if blink:
        for x, y in ex:
            d.line([P(x - 3, y), P(x + 3, y)], fill=1, width=lw)
    elif mood == "happy":
        for x, y in ex:  # ^ ^
            d.line([P(x - 4, y + 2), P(x, y - 2), P(x + 4, y + 2)], fill=1, width=lw)
    elif mood == "encouraging":
        x, y = ex[0]
        d.line([P(x - 4, y + 2), P(x, y - 2), P(x + 4, y + 2)], fill=1, width=lw)  # wink
        x, y = ex[1]
        d.ellipse(box(x - 3, y - 3, x + 3, y + 3), fill=1)
    elif mood == "thinking":
        for x, y in ex:  # looking up and to the side
            d.ellipse(box(x - 3, y - 3, x + 3, y + 3), outline=1, width=1)
            d.ellipse(box(x, y - 3, x + 3, y), fill=1)
    elif mood == "listening":
        for x, y in ex:  # wide open
            d.ellipse(box(x - 4, y - 4, x + 4, y + 4), outline=1, width=1)
            d.ellipse(box(x - 2, y - 2, x + 2, y + 2), fill=1)
    else:  # idle
        for x, y in ex:
            d.ellipse(box(x - 3, y - 3, x + 3, y + 3), fill=1)

    # cheeks / smile beside the trunk
    if mood in ("happy", "encouraging"):  # blush marks under the eyes, clear of the trunk
        for x in (16, 43):
            d.line([P(x, 34), P(x + 2, 32)], fill=1, width=1)
            d.line([P(x + 3, 34), P(x + 5, 32)], fill=1, width=1)
    # thinking dots float up beside the head
    if mood == "thinking":
        n = int(t * 3) % 4
        for i in range(n):
            cx, cy = 55 + i * 3, 8 - i * 3
            d.ellipse(box(cx - 1, cy - 1, cx + 1, cy + 1), fill=1)


def draw_star(d, cx, cy, r, fill=1):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def draw_wifi_icon(d, x, y, size=9):
    """Small WiFi symbol with its bottom-left corner at (x, y + size)."""
    cx, cy = x + size / 2, y + size
    for r in (size * 0.95, size * 0.62):
        d.arc([cx - r, cy - r, cx + r, cy + r], 225, 315, fill=1, width=1)
    d.ellipse([cx - 1, cy - 2, cx + 1, cy], fill=1)


def fitting_font(d, text, width, sizes):
    for size in sizes:
        f = font(size)
        if d.textlength(text, font=f) <= width:
            return f
    return None


def draw_text_top(d, xy, text, f):
    """Draw text so its ink (including Thai marks above the line) starts at y."""
    x, y = xy
    top = d.textbbox((0, 0), text, font=f)[1]
    d.text((x, y - top), text, font=f, fill=1)
    bb = d.textbbox((0, 0), text, font=f)
    return y + (bb[3] - bb[1])


def draw_status(d, x0, w, box_state, big=False):
    """Status in a column starting at x0, width w: line1, line2 (or a star score), WiFi name."""
    line1 = box_state.get("line1", "")
    line2 = box_state.get("line2", "")
    wifi = box_state.get("wifi", "")
    f1 = fitting_font(d, line1, w - 2, [16, 14, 12] if big else [12, 11, 10]) or font(10)
    y = draw_text_top(d, (x0 + 1, 1), fit(d, line1, f1, w - 2), f1) + (6 if big else 5)
    if line2.startswith("⭐"):
        score = line2.lstrip("⭐ ").strip()
        f2 = font(24 if big else 17)
        r = (11 if big else 7)
        draw_star(d, x0 + 1 + r, y + r, r)
        draw_text_top(d, (x0 + 2 * r + 4, y), score, f2)
    else:
        f2 = fitting_font(d, line2, w - 2, [20, 18, 16, 14] if big else [14, 12, 11, 10])
        if f2:
            draw_text_top(d, (x0 + 1, y), line2, f2)
        else:  # wrap onto two lines at the smallest size
            f2 = font(14 if big else 10)
            words, first = line2, ""
            while words and d.textlength(first + words[0], font=f2) <= w - 2:
                first, words = first + words[0], words[1:]
            y = draw_text_top(d, (x0 + 1, y), first, f2) + 2
            draw_text_top(d, (x0 + 1, y), fit(d, words.strip(), f2, w - 2), f2)
    if wifi:
        f3 = fitting_font(d, wifi, w - 14, [10, 9] if big else [9, 8, 7]) or font(7)
        draw_wifi_icon(d, x0 + 1, H - 12, 9)
        draw_text_top(d, (x0 + 13, H - 11), fit(d, wifi, f3, w - 14), f3)


def fit(d, text, f, width):
    while text and d.textlength(text, font=f) > width:
        text = text[:-1]
    return text


def render_single(box_state, t):
    img = Image.new("1", (W, H), 0)
    d = ImageDraw.Draw(img)
    draw_elephant(d, 0, 0, 1.0, box_state.get("mood", "idle"), t)
    draw_status(d, 66, 62, box_state)
    return img


def render_face(box_state, t):
    img = Image.new("1", (W, H), 0)
    draw_elephant(ImageDraw.Draw(img), 32, 0, 1.0, box_state.get("mood", "idle"), t)
    return img


def render_status(box_state, t):
    img = Image.new("1", (W, H), 0)
    draw_status(ImageDraw.Draw(img), 0, W, box_state, big=True)
    return img


# ---- hardware loop -------------------------------------------------------------------------
class Displays:
    def __init__(self, get_box):
        self.get_box = get_box
        self.screens = []
        sys.path.insert(0, os.path.expanduser(os.environ.get("KC_OLEDKIT", "~/jetson-lab")))
        try:
            from oledkit import SSD1306
        except Exception as e:
            print(f"[display] oledkit not available ({e}); running without screens", flush=True)
            return
        for bus in (7, 1):
            try:
                self.screens.append(SSD1306(bus=bus))
            except Exception:
                pass
        print(f"[display] {len(self.screens)} screen(s) found", flush=True)

    def start(self):
        if self.screens:
            threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        t0 = time.time()
        while True:
            t = time.time() - t0
            try:
                b = self.get_box()
                if len(self.screens) >= 2:
                    self.screens[0].show(render_face(b, t))
                    self.screens[1].show(render_status(b, t))
                else:
                    self.screens[0].show(render_single(b, t))
            except Exception as e:  # a loose wire must never take the backend down
                print(f"[display] {e}", flush=True)
                time.sleep(2)
            time.sleep(0.1)


def preview(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    states = [("idle", "ครูช้าง", "สวัสดี"), ("listening", "ป.2 คณิต", "ถามได้เลย"),
              ("thinking", "ป.2 คณิต", "กำลังตรวจ..."), ("happy", "ป.2 คณิต", "⭐ 5/5"),
              ("encouraging", "ป.2 คณิต", "⭐ 4/5")]
    sheet = Image.new("L", (W * 3 * 4 + 40, (H * 4 + 10) * len(states)), 60)
    for row, (mood, l1, l2) in enumerate(states):
        b = {"mood": mood, "line1": l1, "line2": l2, "wifi": "KhruChang"}
        for col, img in enumerate([render_single(b, 1.0), render_face(b, 1.0), render_status(b, 1.0)]):
            big = img.convert("L").resize((W * 4, H * 4), Image.NEAREST)
            sheet.paste(big, (col * (W * 4 + 20), row * (H * 4 + 10)))
    sheet.save(out / "oled_preview.png")
    print(out / "oled_preview.png")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "preview":
        preview(sys.argv[2])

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
    if mood == "celebrate":  # D11: trunk swung up beside the head, trumpeting
        lift = math.sin(t * 6.0) * 1.5
        # a filled band, so the ear outline behind it is hidden
        band = [P(28, 34), P(29, 44), P(38, 51), P(50, 50), P(58, 41), P(61, 30 + lift), P(58, 20 + lift),
                P(52, 22 + lift), P(54, 30 + lift), P(51, 38), P(45, 43), P(38, 43), P(36, 34)]
        d.polygon(band, fill=0, outline=1)
        d.line(band + [band[0]], fill=1, width=lw)
    else:
        sway = math.sin(t * 2.0) * 1.5 if mood in ("happy", "encouraging") else 0
        d.line([P(28, 34), P(27 + sway, 46), P(29 + sway, 55), P(35 + sway, 58), P(39 + sway, 54)], fill=1, width=lw)
        d.line([P(36, 34), P(35 + sway, 45), P(36 + sway, 51), P(39 + sway, 54)], fill=1, width=lw)

    # eyes
    blink = (t % 4.0) < 0.15 and mood in ("idle", "listening")
    ex = [(23, 26), (41, 26)]
    if blink:
        for x, y in ex:
            d.line([P(x - 3, y), P(x + 3, y)], fill=1, width=lw)
    elif mood in ("happy", "celebrate"):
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
    if mood in ("happy", "encouraging", "celebrate"):  # blush marks under the eyes, clear of the trunk
        for x in (16, 43) if mood != "celebrate" else (16,):
            d.line([P(x, 34), P(x + 2, 32)], fill=1, width=1)
            d.line([P(x + 3, 34), P(x + 5, 32)], fill=1, width=1)
    # stars twinkle around the head when celebrating (D11)
    if mood == "celebrate":
        for i, (cx, cy, r) in enumerate([(5, 5, 4), (58, 6, 3), (5, 56, 3), (31, 2, 2)]):
            if (int(t * 4) + i) % 3 != 0:
                draw_star(d, *P(cx, cy), r * s)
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
    if line2.strip() and set(line2.strip()) <= {"⭐"}:  # D13: a row of stars
        r = 9 if big else 6
        for i in range(len(line2.strip())):
            draw_star(d, x0 + 1 + r + i * (2 * r + 3), y + r, r)
    elif line2.startswith("⭐"):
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


APP_URL = os.environ.get("KC_APP_URL", "http://10.42.0.1:8000/")


def wifi_qr_data(ssid: str) -> str:
    esc = "".join("\\" + c if c in '\\;,:"' else c for c in ssid)
    return f"WIFI:T:nopass;S:{esc};;"


_qr_cache = {}


def qr_image(data: str, height: int = H) -> Image.Image:
    """QR code as dark modules on a lit square (phones read that more reliably than inverted)."""
    if data not in _qr_cache:
        import qrcode
        qr = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_L)
        qr.add_data(data)
        qr.make(fit=True)
        m = qr.get_matrix()
        n = len(m)
        quiet = 3
        scale = max(1, height // (n + 2 * quiet))
        while (n + 2 * quiet) * scale > height and quiet > 1:
            quiet -= 1
        side = (n + 2 * quiet) * scale
        img = Image.new("1", (side, side), 1)
        d = ImageDraw.Draw(img)
        for y, row in enumerate(m):
            for x, dark in enumerate(row):
                if dark:
                    x0, y0 = (x + quiet) * scale, (y + quiet) * scale
                    d.rectangle([x0, y0, x0 + scale - 1, y0 + scale - 1], fill=0)
        _qr_cache[data] = img
    return _qr_cache[data]


def render_qr_page(kind: str, box_state) -> Image.Image:
    wifi = box_state.get("wifi", "KhruChang")
    data = wifi_qr_data(wifi) if kind == "wifi" else APP_URL
    img = Image.new("1", (W, H), 0)
    q = qr_image(data)
    img.paste(q, (0, (H - q.height) // 2))
    d = ImageDraw.Draw(img)
    x0, w = q.width + 4, W - q.width - 5
    title, sub, small = (("สแกน", "เชื่อม WiFi", wifi) if kind == "wifi" else
                         ("สแกน", "เปิดแอป", APP_URL.replace("http://", "").rstrip("/")))
    f1 = fitting_font(d, title, w, [16, 14, 12]) or font(12)
    y = draw_text_top(d, (x0, 3), title, f1) + 6
    f2 = fitting_font(d, sub, w, [14, 12, 11, 10]) or font(10)
    y = draw_text_top(d, (x0, y), sub, f2) + 6
    f3 = fitting_font(d, small, w - (12 if kind == "wifi" else 0), [10, 9, 8, 7]) or font(7)
    if kind == "wifi":
        draw_wifi_icon(d, x0, H - 12, 9)
        draw_text_top(d, (x0 + 12, H - 11), fit(d, small, f3, w - 12), f3)
    else:
        draw_text_top(d, (x0, H - 11), fit(d, small, f3, w), f3)
    return img


def slide(old: Image.Image, new: Image.Image, frac: float) -> Image.Image:
    """new slides in from the right over old; frac 0..1."""
    k = int(W * frac)
    img = Image.new("1", (W, H), 0)
    img.paste(old.crop((k, 0, W, H)), (0, 0))
    img.paste(new.crop((0, 0, k, H)), (W - k, 0))
    return img


# ---- D13 elephant coding game -------------------------------------------------------------
CODING_STEP_S = 0.35  # one move per 0.35 s
CODING_HOLD_S = 2.5   # keep the final frame before going back to the face


def coding_active(box_state, now=None) -> bool:
    c = box_state.get("coding")
    if not c:
        return False
    now = time.time() if now is None else now
    return now - c["started"] < len(c["path"]) * CODING_STEP_S + CODING_HOLD_S


def _tree(d, x, y, cell):
    m = cell / 2
    d.polygon([(x + m, y + 1), (x + 2, y + cell - 3), (x + cell - 2, y + cell - 3)], fill=1)
    d.line([(x + m, y + cell - 3), (x + m, y + cell - 1)], fill=1)


def _banana(d, x, y, cell):
    d.arc([x + 2, y - cell * 0.15, x + cell - 2, y + cell - 3], 30, 150, fill=1, width=2)


def _mini_elephant(d, x, y, cell):
    cx, cy, r = x + cell / 2, y + cell / 2 - 1, max(2, cell // 4)
    d.ellipse([cx - r - 2, cy - r, cx - r + 1, cy + 1], outline=1)          # ears
    d.ellipse([cx + r - 1, cy - r, cx + r + 2, cy + 1], outline=1)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=1)                    # head
    d.line([(cx, cy + r - 1), (cx, cy + r + 2)], fill=1)                   # trunk


def render_coding(c, now) -> Image.Image:
    """The puzzle grid with the elephant walking its path (left), step count / result (right)."""
    img = Image.new("1", (W, H), 0)
    d = ImageDraw.Draw(img)
    w, h, path = c["width"], c["height"], c["path"]
    cell = max(6, min(76 // w, 62 // h, 14))  # leave ~50 px on the right for the text
    gx, gy = 1, (H - cell * h) // 2
    d.rectangle([gx, gy, gx + w * cell, gy + h * cell], outline=1)
    for i in range(1, w):
        for j in range(1, h):
            d.point((gx + i * cell, gy + j * cell), fill=1)
    for tx, ty in c["trees"]:
        _tree(d, gx + tx * cell, gy + ty * cell, cell)
    _banana(d, gx + c["goal"][0] * cell, gy + c["goal"][1] * cell, cell)
    elapsed = now - c["started"]
    idx = min(len(path) - 1, int(elapsed / CODING_STEP_S))
    for px, py in path[:idx]:  # footprints
        d.ellipse([gx + px * cell + cell / 2 - 1, gy + py * cell + cell / 2 - 1,
                   gx + px * cell + cell / 2 + 1, gy + py * cell + cell / 2 + 1], fill=1)
    ex, ey = path[idx]
    _mini_elephant(d, gx + ex * cell, gy + ey * cell, cell)
    done = elapsed >= len(path) * CODING_STEP_S
    x0 = gx + w * cell + 4
    col = W - x0 - 1
    f = fitting_font(d, "ช้างหาทาง", col, [11, 10, 9, 8]) or font(8)
    y = draw_text_top(d, (x0, 2), fit(d, "ช้างหาทาง", f, col), f) + 6

    def say(text, yy):
        ff = fitting_font(d, text, col, [12, 11, 10, 9]) or font(9)
        return draw_text_top(d, (x0, yy), fit(d, text, ff, col), ff)

    if not done:
        say(f"ก้าว {idx}", y)
    elif c.get("success"):
        r = 5
        for i in range(c.get("stars", 0)):
            draw_star(d, x0 + r + 1 + i * (2 * r + 2), y + r + 2, r)
        say("ถึงแล้ว!", y + 2 * r + 8)
    else:
        if c.get("fail") in ("tree", "edge"):  # an X where the elephant bumped
            bx, by = gx + ex * cell + cell / 2, gy + ey * cell + cell / 2
            d.line([(bx + cell / 2, by - 3), (bx + cell / 2 + 5, by + 2)], fill=1, width=2)
            d.line([(bx + cell / 2, by + 2), (bx + cell / 2 + 5, by - 3)], fill=1, width=2)
        say("ลองใหม่", y)
    return img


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

    # page, seconds shown when the box is idle
    PAGES = [("main", 7.0), ("wifi", 6.0), ("app", 6.0)]
    SLIDE_S = 0.45

    def _page(self, kind, b, t, two_screens):
        if kind == "main":
            return render_status(b, t) if two_screens else render_single(b, t)
        return render_qr_page(kind, b)

    def _loop(self):
        t0 = time.time()
        page, page_since = 0, time.time()
        sliding = None  # (old_image, new_index, started)
        b = {}
        while True:
            now = time.time()
            t = now - t0
            try:
                b = self.get_box()
                two = len(self.screens) >= 2
                busy = b.get("mood") != "idle" or coding_active(b, now)
                if busy and page != 0:            # a child is waiting: jump back to the face
                    page, page_since, sliding = 0, now, None
                elif not busy and sliding is None and now - page_since > self.PAGES[page][1]:
                    nxt = (page + 1) % len(self.PAGES)
                    sliding = (self._page(self.PAGES[page][0], b, t, two), nxt, now)
                if sliding:
                    old, nxt, started = sliding
                    frac = min(1.0, (now - started) / self.SLIDE_S)
                    frame = slide(old, self._page(self.PAGES[nxt][0], b, t, two), frac)
                    if frac >= 1.0:
                        page, page_since, sliding = nxt, now, None
                else:
                    frame = self._page(self.PAGES[page][0], b, t, two)
                if coding_active(b, now):  # D13: the elephant walks the child's program
                    frame = render_coding(b["coding"], now)
                if two:
                    self.screens[0].show(render_face(b, t))
                    self.screens[1].show(frame)
                else:
                    self.screens[0].show(frame)
            except Exception as e:  # a loose wire must never take the backend down
                print(f"[display] {e}", flush=True)
                time.sleep(2)
            time.sleep(0.03 if sliding else 0.05 if coding_active(b, now) else 0.1)


def preview(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    states = [("celebrate", "ป.2 คณิต", "⭐ 5/5"), ("idle", "ครูช้าง", "สวัสดี"), ("listening", "ป.2 คณิต", "ถามได้เลย"),
              ("thinking", "ป.2 คณิต", "กำลังตรวจ..."), ("happy", "ป.2 คณิต", "⭐ 5/5"),
              ("encouraging", "ป.2 คณิต", "⭐ 4/5")]
    sheet = Image.new("L", (W * 3 * 4 + 40, (H * 4 + 10) * len(states)), 60)
    for row, (mood, l1, l2) in enumerate(states):
        b = {"mood": mood, "line1": l1, "line2": l2, "wifi": "KhruChang"}
        for col, img in enumerate([render_single(b, 1.0), render_face(b, 1.0), render_status(b, 1.0)]):
            big = img.convert("L").resize((W * 4, H * 4), Image.NEAREST)
            sheet.paste(big, (col * (W * 4 + 20), row * (H * 4 + 10)))
    b = {"mood": "idle", "line1": "ครูช้าง", "line2": "สวัสดี", "wifi": "KhruChang"}
    extra = [render_qr_page("wifi", b), render_qr_page("app", b),
             slide(render_single(b, 1.0), render_qr_page("wifi", b), 0.5)]
    sheet2 = Image.new("L", (sheet.width, sheet.height + H * 4 + 10), 60)
    sheet2.paste(sheet, (0, 0))
    for col, img in enumerate(extra):
        sheet2.paste(img.convert("L").resize((W * 4, H * 4), Image.NEAREST),
                     (col * (W * 4 + 20), sheet.height))
    sheet = sheet2
    sheet.save(out / "oled_preview.png")
    coding_preview(out)
    for kind in ("wifi", "app"):
        render_qr_page(kind, b).convert("L").resize((W * 6, H * 6), Image.NEAREST).save(out / f"qr_{kind}.png")
    print(out / "oled_preview.png")


def coding_preview(out: Path):
    """Frames of three runs (a solve, a bump into a tree, a loop solve) on one sheet: coding_preview.png."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from backend import coding
    puzzles = coding.load()
    runs = [(puzzles["c06"], ["R", "U", "R", "R", "D", "R"]), (puzzles["c07"], puzzles["c07"]["starter"]),
            (puzzles["c10"], [{"repeat": 4, "do": ["R", "U"]}])]
    rows = []
    for p, prog in runs:
        r = coding.run(p, prog)
        c = {"width": p["width"], "height": p["height"], "trees": p["trees"], "goal": p["goal"],
             "path": r["path"], "success": r["success"], "stars": r["stars"],
             "fail": (r["fail"] or {}).get("reason"), "started": 0.0}
        times = [0.0, CODING_STEP_S * 2.2, CODING_STEP_S * len(r["path"]) + 0.5]
        rows.append([render_coding(c, t) for t in times])
    sheet = Image.new("L", (3 * (W * 4 + 20), len(rows) * (H * 4 + 10)), 60)
    for ri, row in enumerate(rows):
        for ci, img in enumerate(row):
            sheet.paste(img.convert("L").resize((W * 4, H * 4), Image.NEAREST),
                        (ci * (W * 4 + 20), ri * (H * 4 + 10)))
    sheet.save(out / "coding_preview.png")
    print(out / "coding_preview.png")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "preview":
        preview(sys.argv[2])

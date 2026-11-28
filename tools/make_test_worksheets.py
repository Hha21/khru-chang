"""Make synthetic "phone photos" of filled-in worksheets, plus ground truth, for testing and the benchmark.

Layout follows API.md §6. Answers are drawn as blue "handwriting" (a casual font with per-digit
jitter), then the page gets photo effects: rotation, perspective, uneven light, blur, JPEG.

    python tools/make_test_worksheets.py content/lessons/p2-math-add-carry.json out_dir/
"""
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

THAI_FONT = "/usr/share/fonts/opentype/tlwg/Waree.otf"
HAND_FONT = "/usr/share/fonts/opentype/comic-neue/ComicNeue-Bold.otf"
W, H = 1240, 1754  # A4 at 150 dpi

# Each case: answers by question number (None = left blank), plus photo-effect strength.
CASES = [
    {"name": "clean-4of5", "answers": {1: "32", 2: "62", 3: "65", 4: "91", 5: "61"}, "mess": 0.3},
    {"name": "mixed-errors", "answers": {1: "42", 2: "52", 3: "65", 4: "19", 5: None}, "mess": 0.6},
    {"name": "all-right-crooked", "answers": {1: "42", 2: "62", 3: "65", 4: "91", 5: "61"}, "mess": 1.0},
    {"name": "concat-and-off-by-one", "answers": {1: "312", 2: "63", 3: "65", 4: "91", 5: "61"}, "mess": 0.8},
]


def hand_digits(img, xy, text, size, rng):
    """Draw text digit by digit with jitter, like a child's pen."""
    x, y = xy
    font = ImageFont.truetype(HAND_FONT, size)
    for ch in text:
        s = int(size * rng.uniform(0.9, 1.15))
        f = ImageFont.truetype(HAND_FONT, s) if s != size else font
        tile = Image.new("L", (s * 2, s * 2), 0)
        ImageDraw.Draw(tile).text((s // 2, s // 3), ch, font=f, fill=255)
        tile = tile.rotate(rng.uniform(-10, 10), resample=Image.BICUBIC)
        ink = Image.new("RGB", tile.size, (rng.randint(20, 40), rng.randint(40, 70), rng.randint(140, 180)))
        img.paste(ink, (int(x), int(y + rng.uniform(-6, 6))), tile)
        x += s * rng.uniform(0.55, 0.7)


def render(lesson, case, seed):
    rng = random.Random(seed)
    ws = lesson["worksheet"]
    page = Image.new("RGB", (W, H), (250, 248, 242))
    d = ImageDraw.Draw(page)
    d.text((90, 80), ws["title_th"], font=ImageFont.truetype(THAI_FONT, 52), fill=(20, 20, 20))
    d.text((W - 360, 90), ws["id"], font=ImageFont.truetype(THAI_FONT, 34), fill=(20, 20, 20))
    d.text((90, 175), "ชื่อ ______________________   ชั้น ป.2", font=ImageFont.truetype(THAI_FONT, 36), fill=(20, 20, 20))
    qfont = ImageFont.truetype(THAI_FONT, 64)
    y = 330
    for item in ws["items"]:
        d.text((110, y), f"{item['n']})   {item['question']}  =", font=qfont, fill=(15, 15, 15))
        box = (640, y - 10, 900, y + 95)
        d.rectangle(box, outline=(30, 30, 30), width=4)
        ans = case["answers"].get(item["n"])
        if ans:
            hand_digits(page, (box[0] + 30, box[1] - 5), ans, 92, rng)
        y += 210
    return photo_effects(page, case["mess"], rng)


def photo_effects(page, mess, rng):
    # perspective: move the corners a little, as if the phone wasn't parallel to the page
    m = 60 * mess
    quad = [(rng.uniform(0, m), rng.uniform(0, m)), (rng.uniform(0, m), H - rng.uniform(0, m)),
            (W - rng.uniform(0, m), H - rng.uniform(0, m)), (W - rng.uniform(0, m), rng.uniform(0, m))]
    page = page.transform((W, H), Image.QUAD, [c for p in quad for c in p], resample=Image.BICUBIC,
                          fillcolor=(90, 80, 70))
    page = page.rotate(rng.uniform(-4, 4) * mess, resample=Image.BICUBIC, expand=True, fillcolor=(90, 80, 70))
    # uneven light: a soft shadow from one side
    shade = Image.linear_gradient("L").rotate(rng.choice([0, 90, 180, 270])).resize(page.size)
    dark = Image.new("RGB", page.size, (0, 0, 0))
    page = Image.composite(dark, page, shade.point(lambda v: int(v * 0.35 * mess)))
    page = page.filter(ImageFilter.GaussianBlur(0.5 + 0.8 * mess))
    scale = 1280 / max(page.size)
    return page.resize((int(page.width * scale), int(page.height * scale)), Image.LANCZOS)


def main(lesson_path, out_dir):
    lesson = json.loads(Path(lesson_path).read_text(encoding="utf-8"))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    truth = []
    for i, case in enumerate(CASES):
        img = render(lesson, case, seed=i)
        path = out / f"{lesson['worksheet']['id']}-{case['name']}.jpg"
        img.save(path, quality=82)
        truth.append({"file": path.name, "lesson_id": lesson["id"], "worksheet_id": lesson["worksheet"]["id"],
                      "answers": {str(k): v for k, v in case["answers"].items()}})
        print(path, img.size, path.stat().st_size // 1024, "KB")
    (out / "truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:3])

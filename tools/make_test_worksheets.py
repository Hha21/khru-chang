"""Make synthetic "phone photos" of filled-in worksheets, plus ground truth, for testing and the benchmark.

Pages follow the printed layout (content/worksheets/build.py, API.md §6): arithmetic as
"n) a + b = [box]", equations as "n) 2x + 3 = 11   x = [box]", word problems with the Thai
story above the sum. Answers are blue "handwriting" (a casual font with per-character jitter),
then the page gets photo effects: rotation, perspective, uneven light, blur, JPEG.

    python tools/make_test_worksheets.py OUT_DIR LESSON_ID [LESSON_ID ...]
    python tools/make_test_worksheets.py OUT_DIR --all-math
    KC_THAI_FONT=/path/Thai.ttf KC_HAND_FONT=/path/Casual.ttf python tools/make_test_worksheets.py ...

Maths worksheets only (multiple-choice sheets are answered by tapping in the app, API.md D14).

Each lesson gets two pages: "mixed" (Q1 wrong in a way typical of the topic, Q2 written as
"x = …" on equation sheets, Q3 left blank, the rest right) and "all-right" (messier photo).
truth.json records what the child wrote, exactly as drawn.
"""
import json
import os
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend import marking  # noqa: E402

# Fonts: the defaults are Debian/Ubuntu paths (fonts-tlwg-waree, fonts-comic-neue). On a Mac or
# elsewhere, point KC_THAI_FONT at any Thai-capable .ttf/.otf and KC_HAND_FONT at a casual font.
THAI_FONT = os.environ.get("KC_THAI_FONT", "/usr/share/fonts/opentype/tlwg/Waree.otf")
HAND_FONT = os.environ.get("KC_HAND_FONT", "/usr/share/fonts/opentype/comic-neue/ComicNeue-Bold.otf")


def check_fonts():
    missing = [f"{var}={path}" for var, path in (("KC_THAI_FONT", THAI_FONT), ("KC_HAND_FONT", HAND_FONT))
               if not Path(path).is_file()]
    if missing:
        sys.exit("Font not found: " + ", ".join(missing) + ". Install fonts-tlwg-waree and fonts-comic-neue "
                 "(Debian/Ubuntu), or set KC_THAI_FONT (a Thai font) and KC_HAND_FONT to font files you have.")
W, H = 1240, 1754  # A4 at 150 dpi
INK = (25, 25, 30)


def typical_mistake(item) -> str:
    """A wrong answer of the kind a child really makes on this sort of question."""
    p = marking.parse_question(item["question"])
    c = p.answer
    if isinstance(p, marking.Equation) or (isinstance(p, marking.Problem) and (p.a < 0 or p.b < 0 or c < 0)):
        return str(-c) if c else "1"                  # sign slip
    if p.op == "+" and p.a % 10 + p.b % 10 >= 10:
        return str(c - 10)                            # forgot to carry
    if p.op == "÷":
        return str(c + 1)
    if p.op == "×" and c >= 10 and str(c)[::-1] != str(c):
        return str(c)[::-1].lstrip("0") or "0"        # swapped digits
    return str(c + 1)


def cases_for(lesson):
    items = lesson["worksheet"]["items"]
    is_eq = any("=" in i["question"] for i in items)
    right = {i["n"]: str(i["answer"]) for i in items}
    mixed = dict(right)
    mixed[items[0]["n"]] = typical_mistake(items[0])
    if is_eq and len(items) > 1:
        mixed[items[1]["n"]] = f"x = {right[items[1]['n']]}"
    if len(items) > 2:
        mixed[items[2]["n"]] = None
    return [{"name": "mixed", "answers": mixed, "mess": 0.5},
            {"name": "all-right", "answers": right, "mess": 1.0}]


def hand_text(img, xy, text, size, rng):
    """Draw text character by character with jitter, like a child's pen."""
    x, y = xy
    for ch in text:
        if ch == " ":
            x += size * 0.3
            continue
        s = int(size * rng.uniform(0.9, 1.12))
        f = ImageFont.truetype(HAND_FONT, s)
        tile = Image.new("L", (s * 2, s * 2), 0)
        ImageDraw.Draw(tile).text((s // 2, s // 3), ch, font=f, fill=255)  # the hand font has "-", not "−"
        tile = tile.rotate(rng.uniform(-9, 9), resample=Image.BICUBIC)
        ink = Image.new("RGB", tile.size, (rng.randint(20, 40), rng.randint(40, 70), rng.randint(140, 180)))
        img.paste(ink, (int(x), int(y + rng.uniform(-5, 5))), tile)
        x += s * (0.45 if ch in "-=" else rng.uniform(0.55, 0.68))


def wrap(d, text, font, width):
    lines, line = [], ""
    for ch in text:
        if d.textlength(line + ch, font=font) > width and line:
            cut = line.rfind(" ")
            if cut > 0:
                lines.append(line[:cut]); line = line[cut + 1:] + ch
            else:
                lines.append(line); line = ch
        else:
            line += ch
    return lines + ([line] if line else [])


def render(lesson, case, seed):
    rng = random.Random(seed)
    ws = lesson["worksheet"]
    page = Image.new("RGB", (W, H), (250, 248, 242))
    d = ImageDraw.Draw(page)
    d.text((80, 70), ws["title_th"], font=ImageFont.truetype(THAI_FONT, 46), fill=INK)
    d.text((W - 380, 80), ws["id"], font=ImageFont.truetype(THAI_FONT, 32), fill=INK)
    grade = lesson["grade"]
    level = f"ป.{grade}" if grade <= 6 else f"ม.{grade - 6}"
    d.text((80, 160), f"ชื่อ ______________________   ชั้น {level}", font=ImageFont.truetype(THAI_FONT, 34), fill=INK)
    items = ws["items"]
    has_story = any(i.get("story_th") for i in items)
    qsize = 52 if not has_story else 44
    qfont, sfont = ImageFont.truetype(THAI_FONT, qsize), ImageFont.truetype(THAI_FONT, 30)
    step = (H - 300 - 80) // len(items)
    y = 270
    for item in items:
        q = item["question"].replace("-", "−")
        yy = y
        if item.get("story_th"):
            for line in wrap(d, f"{item['n']})  {item['story_th']}", sfont, W - 200)[:2]:
                d.text((90, yy), line, font=sfont, fill=INK)
                yy += 44
            yy += 22  # room so the answer box doesn't cover the story
            label = f"     {q} ="
        elif "=" in item["question"]:
            label = f"{item['n']})  {q}     x ="
        else:
            label = f"{item['n']})  {q} ="
        d.text((90, yy), label, font=qfont, fill=INK)
        bx = int(90 + d.textlength(label, font=qfont) + 25)
        box = (bx, yy - 12, bx + 300, yy + qsize + 30)
        d.rectangle(box, outline=(30, 30, 30), width=4)
        ans = case["answers"].get(item["n"])
        if ans:
            hand_text(page, (box[0] + 18, box[1] - 4), ans, int(qsize * 1.35), rng)
        y += step
    return photo_effects(page, case["mess"], rng)


def photo_effects(page, mess, rng):
    m = 60 * mess
    quad = [(rng.uniform(0, m), rng.uniform(0, m)), (rng.uniform(0, m), H - rng.uniform(0, m)),
            (W - rng.uniform(0, m), H - rng.uniform(0, m)), (W - rng.uniform(0, m), rng.uniform(0, m))]
    page = page.transform((W, H), Image.QUAD, [c for p in quad for c in p], resample=Image.BICUBIC,
                          fillcolor=(90, 80, 70))
    page = page.rotate(rng.uniform(-4, 4) * mess, resample=Image.BICUBIC, expand=True, fillcolor=(90, 80, 70))
    shade = Image.linear_gradient("L").rotate(rng.choice([0, 90, 180, 270])).resize(page.size)
    page = Image.composite(Image.new("RGB", page.size, (0, 0, 0)), page,
                           shade.point(lambda v: int(v * 0.35 * mess)))
    page = page.filter(ImageFilter.GaussianBlur(0.5 + 0.8 * mess))
    scale = 1280 / max(page.size)
    return page.resize((int(page.width * scale), int(page.height * scale)), Image.LANCZOS)


def main(out_dir, lesson_ids):
    from backend import content
    lessons = content.load_lessons()
    check_fonts()
    if lesson_ids == ["--all-math"]:  # maths only: the generator draws answer boxes, not multiple choice
        lesson_ids = [lid for lid, l in lessons.items() if l.get("worksheet") and l.get("subject") == "math"]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    truth = []
    for li, lid in enumerate(lesson_ids):
        lesson = lessons[lid]
        for ci, case in enumerate(cases_for(lesson)):
            img = render(lesson, case, seed=li * 10 + ci)
            path = out / f"{lesson['worksheet']['id']}-{case['name']}.jpg"
            img.save(path, quality=82)
            truth.append({"file": path.name, "lesson_id": lid, "worksheet_id": lesson["worksheet"]["id"],
                          "answers": {str(k): v for k, v in case["answers"].items()}})
            print(path.name, img.size, path.stat().st_size // 1024, "KB")
    (out / "truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])

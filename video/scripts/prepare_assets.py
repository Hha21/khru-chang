"""Build the video's assets from the repo's own code and files (run from the repo root).

    uv run -q --python 3.10 --with pillow --with qrcode --with numpy --with opencv-python-headless \
        python video/scripts/prepare_assets.py [--box http://192.168.55.1:8000] [--extra DIR ...]

- real OLED frames (backend/display.py): moods, QR pages, a coding-game walk, upscaled like a glowing OLED
- the real hand-drawn worksheet photo, the answer boxes code found, and the strip the model reads (backend/boxes.py)
- renders and screenshots, resized
- real Thai voice clips + texts from the box API (if reachable)
"""
import json
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "video" / "public"
OUT.mkdir(parents=True, exist_ok=True)
args = sys.argv[1:]
BOX = args[args.index("--box") + 1] if "--box" in args else "http://192.168.55.1:8000"
EXTRA = [Path(a) for i, a in enumerate(args) if i and args[i - 1] == "--extra"]

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from backend import boxes, display  # noqa: E402


def oled(img, name, scale=8):
    """1-bit 128x64 frame -> white-on-black PNG, nearest-neighbour upscaled."""
    big = img.convert("L").resize((img.width * scale, img.height * scale), Image.NEAREST)
    rgb = Image.merge("RGB", [big.point(lambda v: 235 if v else 6), big.point(lambda v: 244 if v else 8),
                              big.point(lambda v: 255 if v else 12)])
    rgb.save(OUT / "oled" / f"{name}.png")


def fit(src, dst, max_w=1600):
    im = Image.open(src).convert("RGB")
    if im.width > max_w:
        im = im.resize((max_w, int(im.height * max_w / im.width)), Image.LANCZOS)
    im.save(OUT / dst, quality=88)
    return im.size


def main():
    (OUT / "oled").mkdir(exist_ok=True)
    # 1) OLED moods + status, QR pages
    lines = {"idle": ("ครูช้าง", "สวัสดี"), "thinking": ("ป.2 คณิต", "กำลังตรวจ..."), "encouraging": ("ป.2 คณิต", "⭐ 3/5"),
             "happy": ("ป.2 คณิต", "ตอบแล้ว!"), "celebrate": ("ป.2 คณิต", "⭐ 3/3")}
    for mood, (l1, l2) in lines.items():
        for k, t in enumerate((0.3, 1.3)):
            oled(display.render_single({"mood": mood, "line1": l1, "line2": l2, "wifi": "KhruChang"}, t), f"{mood}-{k}")
    b = {"mood": "idle", "line1": "ครูช้าง", "line2": "สวัสดี", "wifi": "KhruChang"}
    oled(display.render_qr_page("wifi", b), "qr-wifi")
    oled(display.render_qr_page("app", b), "qr-app")
    # 2) a coding walk on the box (puzzle c06, solved)
    from backend import coding
    p = coding.load()["c06"]
    prog = ["R", "U", "R", "R", "D", "R"]
    r = coding.run(p, prog)
    c = {"width": p["width"], "height": p["height"], "trees": p["trees"], "goal": p["goal"], "path": r["path"],
         "success": r["success"], "stars": r["stars"], "fail": (r["fail"] or {}).get("reason"), "started": 0.0}
    n = len(r["path"])
    for i in range(n + 1):
        oled(display.render_coding(c, display.CODING_STEP_S * i + (0.5 if i == n else 0.05)), f"coding-{i:02d}")
    meta = {"coding_frames": n + 1, "coding_ok": r["success"], "coding_stars": r["stars"]}
    # 3) the real hand-drawn photo: boxes found + the strip the model reads
    photo = (ROOT / "tests/fixtures/handdrawn-ws-p2-add-1.jpg").read_bytes()
    found = boxes.analyse(photo, 5)
    orig = boxes.decode(photo)
    import cv2
    over = orig.copy()
    for bx, ink in zip(found["boxes"], found["inked"]):
        col = (90, 140, 60) if ink else (60, 90, 200)  # BGR: leaf green / terracotta
        cv2.polylines(over, [bx["pts"].astype(int)], True, col, 6)
    cv2.imwrite(str(OUT / "handdrawn-photo.jpg"), orig, [cv2.IMWRITE_JPEG_QUALITY, 90])
    cv2.imwrite(str(OUT / "handdrawn-boxes.jpg"), over, [cv2.IMWRITE_JPEG_QUALITY, 90])
    inked = [(bx, k + 1) for k, (bx, ok) in enumerate(zip(found["boxes"], found["inked"])) if ok]
    (OUT / "strip.jpg").write_bytes(boxes.strip(found["img"], [b for b, _ in inked], [k for _, k in inked]))
    meta["ink"] = [round(x * 100, 1) for x in found["ink"]]
    # 4) renders + screenshots
    for f in (ROOT / "docs/renders").glob("*.jpg"):
        fit(f, f"render-{f.name}", 1920)
    for f in (ROOT / "docs/screenshots").glob("*.jpg"):
        fit(f, f"shot-{f.name}")
    for d in EXTRA:
        for f in d.glob("*.png"):
            fit(f, f"x-{f.stem}.jpg")
    # 5) real voice + text from the box
    try:
        import base64  # noqa: F401
        boundary = "kcvideo"
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"student_id\"\r\n\r\ns01\r\n"
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"lesson_id\"\r\n\r\np2-math-add-carry\r\n"
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"w.jpg\"\r\n"
                f"Content-Type: image/jpeg\r\n\r\n").encode() + photo + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(BOX + "/api/worksheet", body,
                                     {"Content-Type": f"multipart/form-data; boundary={boundary}"})
        ws = json.load(urllib.request.urlopen(req, timeout=60))
        urllib.request.urlretrieve(BOX + ws["audio_url"], OUT / "voice-worksheet.wav")
        meta["worksheet"] = {k: ws[k] for k in ("score", "total", "feedback_th", "feedback_en", "seconds")}
        meta["worksheet"]["items"] = [{k: i[k] for k in ("n", "question", "child_answer", "correct_answer",
                                                         "error_type", "explanation_th", "explanation_en")}
                                      for i in ws["items"]]
        q = json.dumps({"student_id": "s04", "lesson_id": None, "question": "ภูเขาไฟเกิดจากอะไร"}).encode()
        ask = json.load(urllib.request.urlopen(urllib.request.Request(
            BOX + "/api/ask", q, {"Content-Type": "application/json"}), timeout=90))
        meta["ask"] = {k: ask.get(k) for k in ("answer_th", "answer_en", "source", "source_title", "seconds")}
        meta["ask"]["question"] = "ภูเขาไฟเกิดจากอะไร"
    except Exception as e:  # the box may be off: the video still renders from the files above
        print("box not reachable:", e)
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    fonts = OUT / "fonts"
    fonts.mkdir(exist_ok=True)
    for name in ("NotoSans-Regular", "NotoSans-Bold", "NotoSans-Black", "NotoSansThai-Regular", "NotoSansThai-Bold",
                 "NotoSansThai-Black"):
        shutil.copy(f"/usr/share/fonts/truetype/noto/{name}.ttf", fonts / f"{name}.ttf")
    print(json.dumps(meta, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()

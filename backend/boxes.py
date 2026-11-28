"""Find the answer boxes on a worksheet photo and decide, with code, which ones have ink in them.

Why: when the vision model reads a whole page it can see the printed question, and on an empty
box it tends to write the answer it would give (measured: 4 of 6 sheet types). So code finds
the boxes (thick rectangles of one size, in reading order), code decides blank vs written
(ink against the local paper colour, or blue/coloured ink), and the model reads only cut-outs
of the handwriting, without the questions (reader.py). If the boxes can't be matched to the
worksheet's items, reader.py falls back to whole-page reading.
"""
from typing import List, Optional

try:  # numpy/OpenCV are only needed on the box (real mode); the mock runs without them
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

MAX_SIDE = 1280
INK_FRACTION = 0.012  # share of a box's inside that must be ink for it to count as written


def _cv2():
    import cv2  # imported lazily: the mock backend runs without OpenCV
    return cv2


def decode(photo: bytes):
    cv2 = _cv2()
    img = cv2.imdecode(np.frombuffer(photo, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None
    s = MAX_SIDE / max(img.shape[:2])
    if s < 1:
        img = cv2.resize(img, (int(img.shape[1] * s), int(img.shape[0] * s)), interpolation=cv2.INTER_AREA)
    return img


def _order(pts):
    """Corners as top-left, top-right, bottom-right, bottom-left."""
    pts = np.array(pts, dtype=np.float32)
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype=np.float32)


def find_boxes(img) -> List[dict]:
    """Answer boxes, top to bottom: [{"pts": 4x2 corners, "w": .., "h": .., "cy": ..}]."""
    cv2 = _cv2()
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    th = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 35, 10)
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(th, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    area_img = gray.shape[0] * gray.shape[1]
    cands = []
    for c in contours:
        area = cv2.contourArea(c)
        if not 0.003 * area_img < area < 0.08 * area_img:
            continue
        (cx, cy), (w, h), _ = cv2.minAreaRect(c)
        w, h = max(w, h), min(w, h)
        if h < 10 or not 1.6 <= w / h <= 4.5 or area / (w * h) < 0.80:
            continue
        cands.append({"pts": _order(cv2.boxPoints(cv2.minAreaRect(c))), "w": w, "h": h, "cx": cx, "cy": cy,
                      "area": w * h})
    # a thick border gives an outer and an inner outline: keep one (the outer, it survives scribbles)
    cands.sort(key=lambda b: -b["area"])
    boxes = []
    for b in cands:
        if any(abs(b["cx"] - k["cx"]) < 0.3 * k["h"] and abs(b["cy"] - k["cy"]) < 0.3 * k["h"] for k in boxes):
            continue
        boxes.append(b)
    if not boxes:
        return []
    # answer boxes are all one size: keep the cluster around the most common size
    med = float(np.median([b["area"] for b in boxes]))
    boxes = [b for b in boxes if 0.55 * med <= b["area"] <= 1.8 * med]
    return sorted(boxes, key=lambda b: b["cy"])


def find_drawn_boxes(img):
    """Hand-drawn boxes, where corners often don't meet and side bars are short: find long
    horizontal strokes and pair each with the nearest one below it that overlaps it; the space
    between a pair is the box. Returns (boxes, cleaned image with the long strokes painted out)."""
    cv2 = _cv2()
    H, W = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 35, 10)
    thick = cv2.dilate(ink, np.ones((3, 3), np.uint8))
    rect = cv2.getStructuringElement
    horiz = cv2.morphologyEx(thick, cv2.MORPH_OPEN, rect(cv2.MORPH_RECT, (max(20, W // 22), 1)))
    vert = cv2.morphologyEx(thick, cv2.MORPH_OPEN, rect(cv2.MORPH_RECT, (1, max(20, int(H * 0.042)))))
    n, _, stats, cents = cv2.connectedComponentsWithStats(horiz, 8)
    segs = sorted(((stats[i][0], stats[i][0] + stats[i][2], cents[i][1]) for i in range(1, n)
                   if stats[i][2] >= W // 22), key=lambda s: s[2])
    used, found = set(), []
    for i, (x0, x1, y) in enumerate(segs):
        if i in used:
            continue
        for j in range(i + 1, len(segs)):
            if j in used:
                continue
            u0, u1, v = segs[j]
            gap, overlap = v - y, min(x1, u1) - max(x0, u0)
            if gap < 0.025 * H:
                continue
            if gap > 0.14 * H:
                break
            if overlap >= 0.6 * min(x1 - x0, u1 - u0):
                used |= {i, j}
                bx0, bx1 = max(x0, u0), min(x1, u1)
                w, h = bx1 - bx0, v - y
                if 0.6 <= w / h <= 6.0:  # hand-drawn boxes can be nearly square
                    pts = np.array([[bx0, y], [bx1, y], [bx1, v], [bx0, v]], dtype=np.float32)
                    found.append({"pts": pts, "w": float(w), "h": float(h), "cx": (bx0 + bx1) / 2,
                                  "cy": (y + v) / 2, "area": float(w * h)})
                break
    if found:
        med = float(np.median([b["area"] for b in found]))
        found = [b for b in found if 0.45 * med <= b["area"] <= 2.2 * med]
    cleaned = img.copy()
    cleaned[cv2.dilate(cv2.bitwise_or(horiz, vert), np.ones((5, 5), np.uint8)) > 0] = 255  # strokes out
    return sorted(found, key=lambda b: b["cy"]), cleaned


def crop(img, box, margin: float = 0.10, out_h: int = 120):
    """The inside of a box, straightened, with the border trimmed off."""
    cv2 = _cv2()
    w, h = box["w"], box["h"]
    out_w = int(out_h * w / h)
    dst = np.array([[0, 0], [out_w, 0], [out_w, out_h], [0, out_h]], dtype=np.float32)
    flat = cv2.warpPerspective(img, cv2.getPerspectiveTransform(box["pts"], dst), (out_w, out_h))
    mx, my = int(out_w * margin * 0.6), int(out_h * margin)
    return flat[my:out_h - my, mx:out_w - mx]


def ink_fraction(inside) -> float:
    """Share of pixels that are ink: darker than the local paper, or strongly coloured (blue pen)."""
    cv2 = _cv2()
    gray = cv2.cvtColor(inside, cv2.COLOR_BGR2GRAY).astype(np.int16)
    paper = cv2.medianBlur(gray.astype(np.uint8), 31).astype(np.int16)
    dark = (paper - gray) > 40
    hsv = cv2.cvtColor(inside, cv2.COLOR_BGR2HSV)
    coloured = (hsv[..., 1] > 90) & (hsv[..., 2] < 200)
    return float((dark | coloured).mean())


def analyse(photo: bytes, n_items: int) -> Optional[dict]:
    """{"img", "boxes", "inked": [bool], "ink": [float]} if exactly n_items boxes are found, else None."""
    img = decode(photo)
    if img is None:
        return None
    boxes, kind = find_boxes(img), "printed"
    if len(boxes) != n_items:
        boxes, img = find_drawn_boxes(img)  # hand-drawn sheet: open corners, wobbly lines
        kind = "drawn"
        if len(boxes) != n_items:
            return None
    margin = 0.10 if kind == "printed" else 0.12
    ink = [ink_fraction(crop(img, b, margin=margin)) for b in boxes]
    return {"img": img, "boxes": boxes, "ink": ink, "inked": [f >= INK_FRACTION for f in ink], "kind": kind}


def strip(img, boxes, labels, row_h: int = 110):
    """One image: each row is the question number, then the cut-out of that answer box."""
    cv2 = _cv2()
    rows = []
    for b, label in zip(boxes, labels):
        c = crop(img, b, margin=0.05, out_h=row_h)
        c = cv2.resize(c, (max(1, int(c.shape[1] * row_h / c.shape[0])), row_h))  # trimming made it shorter
        pad = np.full((row_h, 110, 3), 255, np.uint8)
        cv2.putText(pad, f"{label})", (8, int(row_h * 0.68)), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 3)
        row = np.hstack([pad, c])
        rows.append(row)
    width = max(r.shape[1] for r in rows)
    rows = [np.hstack([r, np.full((r.shape[0], width - r.shape[1], 3), 255, np.uint8)]) for r in rows]
    gap = np.full((24, width, 3), 255, np.uint8)
    out = np.vstack([x for r in rows for x in (r, gap)][:-1])
    ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return buf.tobytes()

"""Family view (D15): a child's progress for a carer at home, built by code from the box's own data.

Written for a grandparent who may not read well (a short summary that is also read aloud, and one
thing to do together at home with everyday things) and for a parent working far away (a message
to send on LINE when there's signal). No model is involved, so it is exact and the same in the mock.
English text uses the child's name rather than guessing a pronoun.
"""
import hashlib
import hmac
import secrets
import threading
import time
from pathlib import Path
from typing import Optional

RUNTIME = Path(__file__).resolve().parent.parent / "runtime"
_SECRET_FILE = RUNTIME / "family_secret"
_lock = threading.Lock()
_fails = {}  # student_id -> [timestamps of wrong codes]
MAX_FAILS, WINDOW_S = 10, 600

# One activity per skill, with things every home has; {name} is the child's name.
ACTIVITIES = {
    "add-within-20": ("นับผลไม้หรือก้อนหินด้วยกัน แล้วลองรวมสองกองเข้าด้วยกัน",
                      "Count fruit or pebbles together, then put two piles together and count again."),
    "carrying": ("มัดไม้หรือหลอดเป็นมัดละ 10 แล้วลองบวกกัน พอครบ 10 ให้มัดรวมเป็นหนึ่งมัด",
                 "Bundle sticks or straws in tens and add with them: when you reach ten, tie them into one bundle."),
    "borrowing": ("ใช้มัดไม้มัดละ 10 ลองหยิบออก ถ้าไม่พอให้แกะออกหนึ่งมัด",
                  "Use bundles of ten sticks to take some away; when there aren't enough, untie one bundle."),
    "times-tables": ("นับไข่ในแผงทีละ 2 ทีละ 5 ด้วยกัน", "Count eggs in a tray in twos and fives together."),
    "long-multiplication": ("ช่วยกันคิดราคาของจากตลาด เช่น ซื้อ 12 ถุง ถุงละ 15 บาท",
                            "Work out market prices together, like 12 bags at 15 baht each."),
    "long-division": ("แบ่งขนมหรือเมล็ดถั่วใส่ถ้วยให้เท่ากัน แล้วนับว่าได้ถ้วยละเท่าไร",
                      "Share sweets or beans equally into cups and count how many each cup gets."),
    "choose-operation": ("เล่าเรื่องซื้อของให้{name}ฟัง แล้วถามว่าต้องบวก ลบ คูณ หรือหาร",
                         "Tell {name} a shopping story and ask whether to add, subtract, multiply or divide."),
    "integers": ("ใช้บันไดบ้านเป็นเส้นจำนวน เดินขึ้นเป็นบวก เดินลงเป็นลบ",
                 "Use the stairs as a number line: steps up are plus, steps down are minus."),
    "one-step-eq": ("เล่นเกมทายของในกล่อง ใช้ไม้แขวนเสื้อทำตาชั่งให้สองข้างเท่ากัน",
                    "Play 'what's in the box?' with a coat-hanger balance, keeping both sides equal."),
    "thai-vowels": ("อ่านป้ายหรือฉลากในบ้านด้วยกัน แล้วช่วยกันหาสระอา อี อู",
                    "Read signs and labels at home together and look for the vowels aa, ii and uu."),
    "animal-words": ("ชี้สัตว์รอบบ้าน แล้วลองพูดชื่อภาษาอังกฤษด้วยกัน",
                     "Point at animals around home and say their English names together."),
    "plant-needs": ("ปลูกถั่วงอกในแก้วด้วยกัน รดน้ำทุกวัน แล้วดูว่าโตขึ้นอย่างไร",
                    "Grow bean sprouts in a cup together, water them every day and watch them grow."),
    "water-cycle": ("ต้มน้ำแล้วดูไอน้ำเกาะฝาหม้อแล้วหยดลงมา เหมือนเมฆและฝน",
                    "Boil water and watch the steam gather on the lid and drip, like clouds and rain."),
    "elephants": ("ให้{name}เล่าเรื่องช้างที่เรียนมาให้ฟัง", "Ask {name} to tell you what they learned about elephants."),
}
ACTIVITIES["carrying-3"] = ACTIVITIES["carrying"]
ACTIVITIES["borrowing-3"] = ACTIVITIES["borrowing"]
ACTIVITIES["two-step-eq"] = ACTIVITIES["both-sides-eq"] = ACTIVITIES["one-step-eq"]
ACTIVITIES["plant-parts"] = ("ปลูกถั่วงอกในแก้วด้วยกัน แล้วดูราก ลำต้น และใบที่โตขึ้น",
                             "Grow bean sprouts in a cup together and look at the roots, stem and leaves as they grow.")
DEFAULT = ("ให้{name}เล่าให้ฟังว่าวันนี้เรียนอะไรกับครูช้าง", "Ask {name} to tell you what they learned with Khru Chang today.")


def _secret() -> bytes:
    with _lock:
        if not _SECRET_FILE.exists():
            _SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
            _SECRET_FILE.write_text(secrets.token_hex(16))
        return _SECRET_FILE.read_text().strip().encode()


def code_for(student_id: str) -> str:
    """A 4-digit family code, stable across restarts (HMAC of the id with the box's secret)."""
    digest = hmac.new(_secret(), student_id.encode(), hashlib.sha256).hexdigest()
    return str(int(digest, 16) % 10000).zfill(4)


def check_code(student_id: str, code: str) -> str:
    """'ok', 'wrong' or 'locked' (too many wrong tries in the last 10 minutes)."""
    now = time.time()
    with _lock:
        recent = [t for t in _fails.get(student_id, []) if now - t < WINDOW_S]
        _fails[student_id] = recent
        if len(recent) >= MAX_FAILS:
            return "locked"
    if hmac.compare_digest(str(code or "").strip(), code_for(student_id)):
        return "ok"
    with _lock:
        _fails.setdefault(student_id, []).append(now)
    return "wrong"


def qr_svg(url: str) -> str:
    try:
        import qrcode
        import qrcode.image.svg
        img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, border=2)
        svg = img.to_string(encoding="unicode") if hasattr(img, "to_string") else ""
        return svg if isinstance(svg, str) else svg.decode()
    except Exception:
        return ""


def _join(items, lang):
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return (" ".join(items[:-1]) + " และ" + items[-1]) if lang == "th" else (", ".join(items[:-1]) + " and " + items[-1])


def activities(student: dict, stuck: list) -> list:
    out = []
    for s in stuck[:3]:
        th, en = ACTIVITIES.get(s["skill"], DEFAULT)
        out.append({"skill": s["skill"], "th": th.format(name=student["name"]), "en": en.format(name=student["name_en"])})
    if not out:
        th, en = DEFAULT
        out.append({"skill": None, "th": th.format(name=student["name"]), "en": en.format(name=student["name_en"])})
    return out


def build(student: dict, dash: dict, feed: list) -> dict:
    """The family view for one child. dash: the child's /api/dashboard entry; feed: the whole feed."""
    mine = [f for f in feed if f["student_id"] == student["id"]]
    w = dash.get("attempts", 0)
    q = sum(1 for f in mine if f["kind"] in ("ask", "flagged"))
    c = dash.get("coding_solved", 0) or 0
    mastered, stuck = dash.get("mastered", []), dash.get("stuck_on", [])
    th_name, en_name = student["name"], student["name_en"]

    if not (w or q or c or mastered):
        sum_th = f"ช่วงนี้{th_name}ยังไม่ได้ทำกิจกรรมกับครูช้างเลยค่ะ"
        sum_en = f"{en_name} hasn't done anything with Khru Chang yet."
    else:
        did_th = [x for x in (f"ทำใบงาน {w} ชุด" if w else "", f"ถามคำถาม {q} ข้อ" if q else "",
                              f"เล่นเกมเขียนโปรแกรมผ่าน {c} ด่าน" if c else "") if x]
        did_en = [x for x in (f"did {w} worksheet{'s' if w != 1 else ''}" if w else "",
                              f"asked {q} question{'s' if q != 1 else ''}" if q else "",
                              f"solved {c} coding level{'s' if c != 1 else ''}" if c else "") if x]
        sum_th = f"ช่วงนี้{th_name}" + (" " + " ".join(did_th) if did_th else "")
        sum_en = f"Recently {en_name} " + (_join(did_en, "en") if did_en else "used Khru Chang") + "."
        if mastered:
            sum_th += f" เก่งเรื่อง{_join([m['label_th'] for m in mastered], 'th')}แล้ว"
            sum_en += f" {en_name} has mastered {_join([m['label_en'] for m in mastered], 'en')}."
        if stuck:
            sum_th += f" กำลังฝึกเรื่อง{_join([s['label_th'] for s in stuck], 'th')}อยู่ค่ะ"
            sum_en += f" {en_name} is still practising {_join([s['label_en'] for s in stuck], 'en')}."
        else:
            sum_th += "ค่ะ"
    acts = activities(student, stuck)
    line_th = f"ข่าวจากครูช้าง: {sum_th} ชวนทำที่บ้าน: {acts[0]['th']}"[:300]
    line_en = f"News from Khru Chang: {sum_en} Try at home: {acts[0]['en']}"[:300]
    latest = {"score": dash["score"], "total": dash["total"]} if dash.get("total") else None
    return {
        "student": {k: student[k] for k in ("id", "name", "name_en", "grade", "avatar")},
        "summary_th": sum_th, "summary_en": sum_en,
        "stats": {"worksheets": w, "questions": q, "coding_solved": c, "mastered": len(mastered)},
        "latest_score": latest, "mastered": mastered, "stuck_on": stuck, "home_activities": acts,
        "highlights": [{k: f[k] for k in ("time", "kind", "summary_th", "summary_en")} for f in mine[:5]],
        "line_message_th": line_th, "line_message_en": line_en,
    }

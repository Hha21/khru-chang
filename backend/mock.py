"""Mock AI: canned but contract-exact behaviour so the frontend can be built without the Jetson.

Mock rules (documented in API.md §8):
- /api/ask: a question that trips the real box's blocklist (tutor.blocked, e.g. "บุหรี่"), or that
  contains "ช้าง" or "elephant" (kept for older tests), is out of scope and goes to the teacher.
  The blocklist case matches the real box; "ช้าง" does not (a real box with the Wikipedia ZIM
  answers it from the encyclopedia, D7).
- /api/worksheet: a photo under 10 KB comes back "unclear"; otherwise question 1 is read as a
  carrying/borrowing mistake and the rest as correct. On a multiple-choice worksheet (D6)
  question 1 circles the wrong option and the rest the right one.
"""
import math
import struct
import wave
from pathlib import Path

from . import marking
from .tutor import blocked

UNCLEAR_BELOW_BYTES = 10_000


def write_chime(path: Path, seconds: float = 0.7, rate: int = 16000):
    """A two-note chime standing in for Thai speech."""
    frames = bytearray()
    n = int(seconds * rate)
    for i in range(n):
        t = i / rate
        f = 660 if t < seconds / 2 else 880
        env = math.exp(-6 * (t % (seconds / 2)))
        frames += struct.pack("<h", int(12000 * env * math.sin(2 * math.pi * f * t)))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))


def ask(lesson, question: str) -> dict:
    q = question.lower()
    if ("ไดโนเสาร์" in q or "dinosaur" in q) and not blocked(question):  # D7: answered from the (mock) encyclopedia
        return {"in_scope": False, "source": "encyclopedia", "source_title": "ไดโนเสาร์",
                "answer_th": "(คำตอบตัวอย่างจากวิกิพีเดีย) ไดโนเสาร์เป็นสัตว์เลื้อยคลานที่อาศัยอยู่บนโลกเมื่อหลายล้านปีก่อน",
                "answer_en": "(Mock answer from Wikipedia) Dinosaurs were reptiles that lived on Earth millions of years ago.",
                "mood": "happy"}
    if blocked(question) or "ช้าง" in q or "elephant" in q or lesson is None:
        return {"in_scope": False, "source": "none", "source_title": None,
                "answer_th": "คำถามนี้ดีมาก แต่ไม่ได้อยู่ในบทเรียนวันนี้ ลองถามครูนะ",
                "answer_en": "That's a great question, but it isn't in today's lesson. Try asking your teacher!",
                "mood": "encouraging"}
    first_th = lesson["text_th"].split(" ")[0]
    return {"in_scope": True, "source": "lesson", "source_title": None,
            "answer_th": f"(คำตอบตัวอย่าง) {first_th}",
            "answer_en": f"(Mock answer) This is where Khru Chang answers “{question}” from the lesson "
                         f"“{lesson['title_en']}”.",
            "mood": "happy"}


def read_worksheet(lesson: dict, photo: bytes):
    """Pretend to read the photo. Returns (status, [(n, question, child_answer)])."""
    if len(photo) < UNCLEAR_BELOW_BYTES:
        return "unclear", []
    items = []
    for item in lesson["worksheet"]["items"]:
        if item.get("type") == "choice":  # D6: question 1 circles the next option, the rest the right one
            keys = [o["key"] for o in item["options"]]
            wrong = keys[(keys.index(item["answer"]) + 1) % len(keys)]
            items.append((item["n"], item["question_th"], wrong if item["n"] == 1 else item["answer"]))
            continue
        p = marking.parse_question(item["question"])
        child = p.answer
        if item["n"] == 1:
            ones_carry = p.op == "+" and p.a % 10 + p.b % 10 >= 10
            ones_borrow = p.op == "-" and p.a % 10 < p.b % 10
            child = p.answer - 10 if ones_carry else p.answer + 10 if ones_borrow else p.answer + 1
        items.append((item["n"], item["question"], str(child)))
    return "ok", items

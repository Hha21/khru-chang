"""Deterministic marking for arithmetic worksheets.

The model only *reads* the worksheet. This module decides what is right, what kind of mistake
it is, and provides template explanations (also the fallback when the LLM fails or its
explanation doesn't keep the facts).
"""
import re
from dataclasses import dataclass
from typing import Optional

_Q = re.compile(r"^\s*(\d+)\s*([+\-−])\s*(\d+)\s*$")


@dataclass
class Problem:
    a: int
    op: str  # "+" or "-"
    b: int

    @property
    def answer(self) -> int:
        return self.a + self.b if self.op == "+" else self.a - self.b

    def __str__(self) -> str:
        return f"{self.a} {self.op} {self.b}"


def parse_question(q: str) -> Optional[Problem]:
    m = _Q.match(q)
    if not m:
        return None
    return Problem(int(m.group(1)), "-" if m.group(2) in "-−" else "+", int(m.group(3)))


def parse_answer(s: Optional[str]) -> Optional[int]:
    if s is None:
        return None
    digits = re.sub(r"\D", "", s)
    return int(digits) if digits else None


def classify(p: Problem, child: Optional[int]) -> str:
    c = p.answer
    if child is None:
        return "blank"
    if child == c:
        return "none"
    if p.op == "+":
        ones = p.a % 10 + p.b % 10
        if ones >= 10 and (child == c - 10 or str(child) == f"{p.a // 10 + p.b // 10}{ones}"):
            return "forgot_carry"
        if c >= 10 and str(child) == str(c)[::-1]:
            return "swapped_digits"  # checked before wrong_operation: 55 + 36 -> 19 is more likely reversed
        if child == p.a - p.b:
            return "wrong_operation"
    else:
        if p.a % 10 < p.b % 10:
            # subtracted the smaller digit from the larger in each column, or borrowed but
            # forgot to take the ten away
            columnwise = abs(p.a // 10 - p.b // 10) * 10 + abs(p.a % 10 - p.b % 10)
            if child in (columnwise, c + 10):
                return "forgot_borrow"
        if child == p.a + p.b:
            return "wrong_operation"
    if abs(child - c) == 1:
        return "off_by_one"
    if c >= 10 and str(child) == str(c)[::-1]:
        return "swapped_digits"
    return "other"


def explain(p: Problem, error: str) -> tuple:
    """(explanation_th, explanation_en) for a wrong item, or (None, None) if correct."""
    c = p.answer
    a1, a10, b1, b10 = p.a % 10, p.a // 10, p.b % 10, p.b // 10
    two_digit = p.a < 100 and p.b < 100
    if error == "none":
        return None, None
    if error == "forgot_carry" and two_digit:
        s1, t = a1 + b1, a10 + b10 + 1
        return (f"{a1} บวก {b1} ได้ {s1} เขียน {s1 - 10} แล้วทด 1 ไปหลักสิบ "
                f"หลักสิบเป็น {a10} + {b10} + 1 = {t} คำตอบคือ {c} จ้ะ",
                f"{a1} plus {b1} is {s1}: write {s1 - 10} and carry 1 to the tens. "
                f"Tens: {a10} + {b10} + 1 = {t}. The answer is {c}.")
    if error == "forgot_borrow" and two_digit:
        d1, t = a1 + 10 - b1, a10 - 1
        return (f"{a1} ลบ {b1} ไม่พอ ต้องยืม 1 จากหลักสิบ ได้ {a1 + 10} ลบ {b1} เท่ากับ {d1} "
                f"หลักสิบเหลือ {t} ลบ {b10} เท่ากับ {t - b10} คำตอบคือ {c} จ้ะ",
                f"{a1} minus {b1} doesn't work, so borrow 1 ten: {a1 + 10} minus {b1} is {d1}. "
                f"The tens are now {t}, and {t} minus {b10} is {t - b10}. The answer is {c}.")
    if error == "off_by_one":
        return (f"เกือบถูกแล้ว! ลองนับใหม่อีกครั้งนะ คำตอบคือ {c} จ้ะ",
                f"So close! Count again carefully. The answer is {c}.")
    if error == "swapped_digits":
        return (f"ตัวเลขถูกแล้ว แต่สลับหลักกัน หลักสิบคือ {c // 10 % 10} หลักหน่วยคือ {c % 10} คำตอบคือ {c} จ้ะ",
                f"The right digits, but swapped. The tens are {c // 10 % 10} and the ones are {c % 10}: "
                f"the answer is {c}.")
    if error == "wrong_operation":
        th_op, th_other = ("บวก", "ลบ") if p.op == "+" else ("ลบ", "บวก")
        en_op, en_other = ("adding", "taking away") if p.op == "+" else ("taking away", "adding")
        return (f"ข้อนี้เป็นการ{th_op} ไม่ใช่การ{th_other}นะ {p} = {c} จ้ะ",
                f"This one is {en_op}, not {en_other}: {p} = {c}.")
    if error == "blank":
        return ("ข้อนี้ยังไม่ได้ตอบ ลองทำดูนะ", "This one is still empty. Give it a try!")
    return (f"ลองทำใหม่ทีละหลัก เริ่มจากหลักหน่วยนะ คำตอบที่ถูกคือ {c} จ้ะ",
            f"Try again one column at a time, starting with the ones. The answer is {c}.")


def feedback(score: int, total: int, wrong: list) -> tuple:
    """Overall (feedback_th, feedback_en, mood)."""
    if total and score == total:
        return "เก่งมาก ถูกทุกข้อเลย!", f"Excellent, all {total} correct!", "happy"
    nums = ", ".join(str(n) for n in wrong)
    return (f"เก่งมาก ถูก {score} ข้อจาก {total} ข้อ ลองดูข้อ {nums} อีกทีนะ",
            f"Good work, {score} out of {total}! Have another look at question {nums}.",
            "encouraging")


def mark_item(n: int, question: str, child_answer: Optional[str]) -> dict:
    """Mark one item. Returns a dict matching schemas.MarkedItem."""
    p = parse_question(question)
    if p is None:
        raise ValueError(f"cannot parse question {question!r}")
    child = parse_answer(child_answer)
    err = classify(p, child)
    th, en = explain(p, err)
    return {"n": n, "question": str(p), "child_answer": None if child is None else str(child),
            "correct_answer": str(p.answer), "correct": err == "none", "error_type": err,
            "explanation_th": th, "explanation_en": en}


ERROR_TYPES = ["forgot_carry", "forgot_borrow", "off_by_one", "swapped_digits", "wrong_operation", "blank", "other"]


def speech_summary(score: int, total: int) -> str:
    """The spoken opening of worksheet feedback (few variants, so it can be cached)."""
    return "เก่งมาก ถูกทุกข้อเลย" if total and score == total else f"เก่งมาก ถูก {score} ข้อจาก {total} ข้อ"


def speech_segments(score: int, total: int, items: list) -> list:
    """What the box says about a marked worksheet: summary, then the first mistake explained."""
    segs = [speech_summary(score, total)]
    first = next((i for i in items if not i["correct"]), None)
    if first:
        segs += [f"ข้อ {first['n']}", first["explanation_th"]]
    return segs


def all_speech_for(worksheet: dict) -> list:
    """Every sentence speech_segments() can produce for this worksheet (for the TTS cache)."""
    out = [speech_summary(k, len(worksheet["items"])) for k in range(len(worksheet["items"]) + 1)]
    for item in worksheet["items"]:
        p = parse_question(item["question"])
        out.append(f"ข้อ {item['n']}")
        out += [explain(p, e)[0] for e in ERROR_TYPES]
    return out

"""Deterministic marking for maths worksheets (API.md §4, D2).

The model only *reads* the worksheet. This module decides what is right, what kind of mistake
it is, and builds the explanations from fixed Thai/English templates filled with code-computed
values. These templates are what children read and hear; no model rewords them.

Questions: `a + b`, `a - b`, `a × b` (or `x`, `*`), `a ÷ b` (or `/`, exact only), and linear
equations in x such as `2x + 3 = 11` or `5x - 7 = 3x + 1` (the answer is the value of x).
"""
import re
from dataclasses import dataclass
from itertools import combinations
from typing import Optional, Union

_NUM = r"\(?\s*([-−]?\s*\d+)\s*\)?"
_Q = re.compile(rf"^\s*{_NUM}\s*([+\-−×*÷/])\s*{_NUM}\s*$")
# letter x as "times" only in the unambiguous form "7 x 8": spaces round it, unsigned second operand
_QX = re.compile(rf"^\s*{_NUM}\s+([xX])\s+(\d+)\s*$")
_DASHES = str.maketrans({"−": "-", "–": "-", "—": "-", "－": "-"})
_OPS = {"+": "+", "-": "-", "−": "-", "×": "×", "x": "×", "X": "×", "*": "×", "÷": "÷", "/": "÷"}
_TERM = re.compile(r"[+-]?(\d*x|\d+)")
_TH_OP = {"+": "บวก", "-": "ลบ", "×": "คูณ", "÷": "หาร"}
_EN_OP = {"+": "adding", "-": "taking away", "×": "multiplying", "÷": "dividing"}
_TH_COL = ["หน่วย", "สิบ", "ร้อย", "พัน", "หมื่น"]
_EN_COL = ["ones", "tens", "hundreds", "thousands", "ten-thousands"]


def _paren(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


def _apply(a: int, op: str, b: int) -> Optional[int]:
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "×":
        return a * b
    return a // b if b and a % b == 0 else None


@dataclass
class Problem:
    a: int
    op: str  # "+", "-", "×" or "÷"
    b: int

    @property
    def answer(self) -> int:
        return _apply(self.a, self.op, self.b)

    def __str__(self) -> str:
        return f"{self.a} {self.op} {_paren(self.b)}"


@dataclass
class Equation:
    """c1·x + k1 = c2·x + k2, solved as (c1 - c2)·x = k2 - k1, i.e. C·x = D."""
    c1: int
    k1: int
    c2: int
    k2: int
    op = "="  # lets code that switches on .op (e.g. mock.py) tell equations apart

    @property
    def C(self) -> int:
        return self.c1 - self.c2

    @property
    def D(self) -> int:
        return self.k2 - self.k1

    @property
    def answer(self) -> int:
        return self.D // self.C

    @staticmethod
    def side(c: int, k: int) -> str:
        parts = []
        if c:
            parts.append({1: "x", -1: "-x"}.get(c, f"{c}x"))
        if k or not parts:
            parts.append(str(k) if not parts else f"{'+' if k > 0 else '-'} {abs(k)}")
        return " ".join(parts)

    def __str__(self) -> str:
        return f"{self.side(self.c1, self.k1)} = {self.side(self.c2, self.k2)}"


def _parse_side(s: str) -> Optional[tuple]:
    s = s.replace(" ", "").replace("−", "-").replace("X", "x")
    terms = re.findall(r"[+-]?[^+-]+", s)
    if not s or "".join(terms) != s or not all(_TERM.fullmatch(t) for t in terms):
        return None
    c = k = 0
    for t in terms:
        if t.endswith("x"):
            num = t[:-1]
            c += -1 if num == "-" else 1 if num in ("", "+") else int(num)
        else:
            k += int(t)
    return c, k


def parse_question(q: str) -> Optional[Union[Problem, Equation]]:
    if "=" in q:
        sides = q.split("=")
        if len(sides) != 2 or "x" not in q.lower():
            return None
        left, right = _parse_side(sides[0]), _parse_side(sides[1])
        if left is None or right is None:
            return None
        e = Equation(left[0], left[1], right[0], right[1])
        return e if e.C and e.D % e.C == 0 else None
    m = _Q.match(q) or _QX.match(q)
    if not m:
        return None
    a, b = (int(g.replace("−", "-").replace(" ", "")) for g in (m.group(1), m.group(3)))
    p = Problem(a, _OPS[m.group(2)], b)
    return p if p.answer is not None else None


_ANSWER = re.compile(r"(?:x=)?([+-]?)(\d+)")


def parse_answer(s: Optional[str]) -> Optional[int]:
    """'42', '-5', '−5', '(-4)', 'x = 4', 'x=-3' -> int.

    Blank or anything else ('4.5', '5-3', '1 - 2') -> None, which marks as blank/unreadable
    rather than guessing by gluing digits together."""
    if s is None:
        return None
    s = re.sub(r"[\s()\[\]]", "", s.translate(_DASHES)).lower()
    m = _ANSWER.fullmatch(s)
    if not m:
        return None
    return -int(m.group(2)) if m.group(1) == "-" else int(m.group(2))


def _digits(n: int, width: int) -> list:
    """Digits of n, ones first, padded with zeros to `width`."""
    return [n // 10 ** i % 10 for i in range(width)]


def _slips(width: int) -> set:
    """Every sum of distinct 10, 100, ... below 10**width: one per column that slipped."""
    pows = [10 ** i for i in range(1, width)]
    return {sum(c) for r in range(1, len(pows) + 1) for c in combinations(pows, r)}


def _classify_equation(e: Equation, child: int) -> str:
    c = e.answer
    if c and child == -c:
        return "sign_error"
    # moved a term across "=" without changing its sign
    for C, D in ((e.C, e.k2 + e.k1), (e.c1 + e.c2, e.D), (e.c1 + e.c2, e.k2 + e.k1)):
        if C and D % C == 0 and child == D // C:
            return "sign_error"
    if abs(e.C) != 1 and child in (e.D, e.D - e.C, e.D * e.C):
        return "wrong_operation"  # didn't divide by the coefficient (or subtracted / multiplied)
    if abs(child - c) == 1:
        return "off_by_one"
    return "other"


def classify(p: Union[Problem, Equation], child: Optional[int]) -> str:
    if child is None:
        return "blank"
    c = p.answer
    if child == c:
        return "none"
    if isinstance(p, Equation):
        return _classify_equation(p, child)
    if c and child == -c:
        return "sign_error"
    nonneg = p.a >= 0 and p.b >= 0
    width = len(str(max(abs(p.a), abs(p.b))))
    if p.op in "+-" and not nonneg and child in (_apply(-p.a, p.op, p.b), _apply(p.a, p.op, -p.b)):
        return "sign_error"
    if p.op in "+-" and nonneg and p.a < 100 and p.b < 100 and c >= 0:
        # two-digit a ± b: exactly the original (pre-D2) rules
        if p.op == "+":
            ones = p.a % 10 + p.b % 10
            if ones >= 10 and (child == c - 10 or str(child) == f"{p.a // 10 + p.b // 10}{ones}"):
                return "forgot_carry"
            if c >= 10 and str(child) == str(c)[::-1]:
                return "swapped_digits"  # before wrong_operation: 55 + 36 -> 19 is more likely reversed
            if child == p.a - p.b:
                return "wrong_operation"
        else:
            if p.a % 10 < p.b % 10:
                columnwise = abs(p.a // 10 - p.b // 10) * 10 + abs(p.a % 10 - p.b % 10)
                if child in (columnwise, c + 10):
                    return "forgot_borrow"
            if child == p.a + p.b:
                return "wrong_operation"
    elif p.op == "+" and nonneg:
        da, db = _digits(p.a, width), _digits(p.b, width)
        no_carry = sum((x + y) % 10 * 10 ** i for i, (x, y) in enumerate(zip(da, db)))
        if no_carry != c:  # some column carried
            ones = p.a % 10 + p.b % 10
            side_by_side = ones >= 10 and str(child) == f"{p.a // 10 + p.b // 10}{ones}"
            if side_by_side or child == no_carry or c - child in _slips(width + 1):
                return "forgot_carry"
        if child == p.a - p.b:
            return "wrong_operation"
    elif p.op == "-" and nonneg:
        da, db = _digits(p.a, width), _digits(p.b, width)
        if c >= 0 and any(x < y for x, y in zip(da, db)):
            # subtracted the smaller digit from the larger in each column, or borrowed but
            # forgot to take the ten away
            columnwise = sum(abs(x - y) * 10 ** i for i, (x, y) in enumerate(zip(da, db)))
            if child == columnwise or child - c in _slips(width):
                return "forgot_borrow"
        if child == p.a + p.b:
            return "wrong_operation"
    elif p.op == "×" and child == p.a + p.b:
        return "wrong_operation"
    elif p.op == "÷" and child in (p.a * p.b, p.a - p.b):
        return "wrong_operation"
    if abs(child - c) == 1:
        return "off_by_one"
    if c >= 10 and child >= 0 and str(child) == str(c)[::-1]:
        return "swapped_digits"
    if p.op in "×÷":
        return "times_table"
    return "other"


def _column_walk(p: Problem) -> tuple:
    """Step-by-step column addition / subtraction for numbers of any size (th, en)."""
    width = len(str(max(p.a, p.b)))
    da, db = _digits(p.a, width), _digits(p.b, width)
    th, en, carry = [], [], 0
    for i, (x, y) in enumerate(zip(da, db)):
        col_th, col_en = _TH_COL[min(i, 4)], _EN_COL[min(i, 4)]
        if p.op == "+":
            s = x + y + carry
            extra = " + 1" if carry else ""
            if s >= 10 and i < width - 1:
                th.append(f"หลัก{col_th} {x} + {y}{extra} = {s} เขียน {s - 10} ทด 1")
                en.append(f"{col_en}: {x} + {y}{extra} = {s}, write {s - 10} and carry 1")
            else:
                th.append(f"หลัก{col_th} {x} + {y}{extra} = {s}")
                en.append(f"{col_en}: {x} + {y}{extra} = {s}")
            carry = 1 if s >= 10 else 0
        else:
            top = x - carry  # -1 when a 0 has to lend: it borrows too, and becomes 9
            gave_th = f"{x} ให้ยืมไป 1 " if carry else ""
            gave_en = f"{x} lent 1, so " if carry else ""
            if top < y:
                nxt = _TH_COL[min(i + 1, 4)]
                short_th = "" if carry else f"{x} ลบ {y} ไม่พอ "
                short_en = "" if carry else f"{x} minus {y} doesn't work, so "
                th.append(f"หลัก{col_th} {gave_th + 'แล้ว' if carry else ''}{short_th}ยืม 1 จากหลัก{nxt} "
                          f"ได้ {top + 10} - {y} = {top + 10 - y}")
                en.append(f"{col_en}: {gave_en}{short_en}borrow 1 from the {_EN_COL[min(i + 1, 4)]}: "
                          f"{top + 10} - {y} = {top + 10 - y}")
                carry = 1
            else:
                left_th = f"เหลือ {top} " if carry else f"{x} "
                left_en = f"{top} is left, and " if carry else ""
                th.append(f"หลัก{col_th} {gave_th}{left_th}- {y} = {top - y}")
                en.append(f"{col_en}: {gave_en}{left_en}{top} - {y} = {top - y}")
                carry = 0
    en_text = ". ".join(s[0].upper() + s[1:] for s in en) + f". The answer is {p.answer}."
    return " ".join(th) + f" คำตอบคือ {p.answer} จ้ะ", en_text


def _explain_equation(e: Equation, error: str) -> tuple:
    c, C, D = e.answer, e.C, e.D
    step = f"{Equation.side(C, 0)} = {D}"
    if C == 1:
        solve_th, solve_en = f"คำตอบคือ x = {c}", f"so x = {c}"
    elif C == -1:
        solve_th, solve_en = f"ดังนั้น x = {c}", f"so x = {c}"
    else:
        solve_th = f"เอา {_paren(C)} หารทั้งสองข้าง ได้ x = {D} ÷ {_paren(C)} = {c}"
        solve_en = f"divide both sides by {_paren(C)}: x = {D} ÷ {_paren(C)} = {c}"
    if error == "sign_error":
        return (f"ย้ายข้างต้องเปลี่ยนเครื่องหมาย บวกเป็นลบ ลบเป็นบวก จะได้ {step} {solve_th} จ้ะ",
                f"When a term moves to the other side of =, its sign changes (plus becomes minus, "
                f"minus becomes plus). That gives {step}, {solve_en}.")
    if error == "wrong_operation":
        return (f"จาก {step} ต้อง{solve_th} จ้ะ",
                f"From {step}, {solve_en}.")
    if error == "off_by_one":
        return (f"เกือบถูกแล้ว! {step} {solve_th} จ้ะ",
                f"So close! {step}, {solve_en}.")
    v = e.c1 * c + e.k1
    return (f"ย้ายข้างจะได้ {step} {solve_th} ลองแทน x = {c} ดูนะ สองข้างได้ {v} เท่ากันพอดี",
            f"Move the terms across to get {step}, {solve_en}. Check by putting x = {c} back in: "
            f"both sides come to {v}.")


def explain(p: Union[Problem, Equation], error: str, child: Optional[int] = None) -> tuple:
    """(explanation_th, explanation_en) for a wrong item, or (None, None) if correct."""
    if error == "none":
        return None, None
    if error == "blank":
        return ("ข้อนี้ยังไม่ได้ตอบ ลองทำดูนะ", "This one is still empty. Give it a try!")
    if isinstance(p, Equation):
        return _explain_equation(p, error)
    c = p.answer
    a1, a10, b1, b10 = p.a % 10, p.a // 10, p.b % 10, p.b // 10
    nonneg = p.a >= 0 and p.b >= 0
    two_digit = nonneg and p.a < 100 and p.b < 100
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
    if error in ("forgot_carry", "forgot_borrow") and nonneg and p.op in "+-":
        return _column_walk(p)
    if error == "sign_error":
        if p.op == "-" and p.b < 0:
            return (f"ลบด้วยจำนวนลบ ก็เหมือนบวก {p} = {p.a} + {-p.b} = {c} จ้ะ",
                    f"Taking away a negative is the same as adding: {p} = {p.a} + {-p.b} = {c}.")
        if c < 0:
            return (f"ระวังเครื่องหมายนะ {p} ได้ผลเป็นจำนวนลบ คือ {c} จ้ะ",
                    f"Watch the sign: {p} comes out negative, {c}.")
        return (f"ระวังเครื่องหมายนะ {p} = {c} เป็นจำนวนบวกจ้ะ",
                f"Watch the sign: {p} = {c}, a positive number.")
    if error == "times_table":
        if p.op == "÷":
            return (f"ลองคิดว่า {_paren(p.b)} คูณอะไรได้ {p.a} เพราะ {_paren(p.b)} × {_paren(c)} = {p.a} "
                    f"ดังนั้น {p} = {c} จ้ะ",
                    f"Think: {_paren(p.b)} times what makes {p.a}? {_paren(p.b)} × {_paren(c)} = {p.a}, "
                    f"so {p} = {c}.")
        if 1 < p.b <= 12 and 0 < p.a <= 12:
            prev = p.a * (p.b - 1)
            return (f"ลองท่องสูตรคูณแม่ {p.a} อีกครั้งนะ {p.a} × {p.b - 1} = {prev} บวกอีก {p.a} "
                    f"ได้ {c} ดังนั้น {p} = {c} จ้ะ",
                    f"Go over the {p.a} times table again: {p.a} × {p.b - 1} = {prev}, plus one more "
                    f"{p.a} makes {c}. So {p} = {c}.")
        return (f"ลองคูณใหม่อีกครั้งทีละหลักนะ {p} = {c} จ้ะ",
                f"Multiply again one step at a time: {p} = {c}.")
    if error == "off_by_one":
        return (f"เกือบถูกแล้ว! ลองนับใหม่อีกครั้งนะ คำตอบคือ {c} จ้ะ",
                f"So close! Count again carefully. The answer is {c}.")
    if error == "swapped_digits":
        return (f"ตัวเลขถูกแล้ว แต่สลับหลักกัน หลักสิบคือ {c // 10 % 10} หลักหน่วยคือ {c % 10} คำตอบคือ {c} จ้ะ",
                f"The right digits, but swapped. The tens are {c // 10 % 10} and the ones are {c % 10}: "
                f"the answer is {c}.")
    if error == "wrong_operation":
        child_op = {"+": "-", "-": "+", "×": "+", "÷": "×"}[p.op]
        if p.op == "÷" and child == p.a - p.b:
            child_op = "-"
        return (f"ข้อนี้เป็นการ{_TH_OP[p.op]} ไม่ใช่การ{_TH_OP[child_op]}นะ {p} = {c} จ้ะ",
                f"This one is {_EN_OP[p.op]}, not {_EN_OP[child_op]}: {p} = {c}.")
    if not nonneg:
        return (f"ลองนับบนเส้นจำนวนดูนะ คำตอบที่ถูกคือ {c} จ้ะ",
                f"Try it on a number line. The answer is {c}.")
    return (f"ลองทำใหม่ทีละหลัก เริ่มจากหลักหน่วยนะ คำตอบที่ถูกคือ {c} จ้ะ",
            f"Try again one column at a time, starting with the ones. The answer is {c}.")


def feedback(score: int, total: int, wrong: list) -> tuple:
    """Overall (feedback_th, feedback_en, mood)."""
    if total and score == total:
        return "เก่งมาก ถูกทุกข้อเลย!", f"Excellent, all {total} correct!", "celebrate"  # D11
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
    th, en = explain(p, err, child)
    return {"n": n, "question": str(p), "child_answer": None if child is None else str(child),
            "correct_answer": str(p.answer), "correct": err == "none", "error_type": err,
            "explanation_th": th, "explanation_en": en}


ERROR_TYPES = ["forgot_carry", "forgot_borrow", "off_by_one", "swapped_digits", "wrong_operation",
               "times_table", "sign_error", "blank", "other"]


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
    """The sentences speech_segments() can produce for this worksheet, for the TTS cache.

    Explanations depend on the question and the kind of mistake (plus, for ÷, whether the
    child subtracted), not on the exact wrong answer, so this list is small."""
    out = [speech_summary(k, len(worksheet["items"])) for k in range(len(worksheet["items"]) + 1)]
    for item in worksheet["items"]:
        if item.get("type") == "choice":  # D6: one wrong-choice and one blank explanation each
            out.append(f"ข้อ {item['n']}")
            keys = [o["key"] for o in item["options"]]
            wrong = next(k for k in keys if k != item["answer"])
            out += [mark_choice(item, wrong)["explanation_th"], mark_choice(item, None)["explanation_th"]]
            continue
        p = parse_question(item["question"])
        if p is None:
            continue
        out.append(f"ข้อ {item['n']}")
        out += [explain(p, e)[0] for e in ERROR_TYPES]
        if isinstance(p, Problem) and p.op == "÷":
            out.append(explain(p, "wrong_operation", p.a - p.b)[0])
    return [t for t in out if t]


# ---- multiple choice (D6) ----------------------------------------------------------------
CHOICE_KEYS = ["ก", "ข", "ค", "ง"]
_LATIN_KEYS = {"a": "ก", "b": "ข", "c": "ค", "d": "ง"}


def parse_choice(s: Optional[str], keys: list) -> Optional[str]:
    """'ข', 'ข)', '(ข)', ' ข. ', 'b' -> 'ข' if it is one of `keys`. Blank, two keys or anything
    else -> None (marked blank / unreadable: never guess which circle the child meant)."""
    if s is None:
        return None
    s = re.sub(r"[\s()\[\].]", "", s).lower()
    s = _LATIN_KEYS.get(s, s)
    return s if s in keys else None


def mark_choice(item: dict, child_answer: Optional[str]) -> dict:
    """Mark one multiple-choice item (content.py has checked it). Returns a dict matching
    schemas.MarkedItem. The explanation names the right option and quotes the lesson sentence
    stored with the item (`evidence_th` / `evidence_en`), so nothing in it is made up."""
    keys = [o["key"] for o in item["options"]]
    child = parse_choice(child_answer, keys)
    right = next(o for o in item["options"] if o["key"] == item["answer"])
    err = "blank" if child is None else "none" if child == item["answer"] else "wrong_choice"
    if err == "none":
        th = en = None
    elif err == "blank":
        th = f"ข้อนี้ยังไม่ได้เลือกคำตอบ คำตอบที่ถูกคือ {right['key']}) {right['th']} ลองอ่านบทเรียนดูนะ"
        en = (f"No answer was chosen. The right answer is {right['key']}) {right['en']}. "
              f"Have a look at the lesson.")
    else:
        th = f"คำตอบที่ถูกคือ {right['key']}) {right['th']} บทเรียนบอกว่า “{item['evidence_th']}” จ้ะ"
        en = f"The right answer is {right['key']}) {right['en']}. The lesson says: “{item['evidence_en']}”"
    return {"n": item["n"], "type": "choice", "question": item["question_th"],
            "question_en": item["question_en"], "child_answer": child, "correct_answer": item["answer"],
            "correct": err == "none", "error_type": err, "explanation_th": th, "explanation_en": en}


def mark_lesson_item(worksheet: dict, n: int, question: str, child_answer: Optional[str]) -> dict:
    """Mark item n of a worksheet: maths (mark_item) or multiple choice (mark_choice)."""
    item = next((i for i in worksheet["items"] if i["n"] == n), None)
    if item is not None and item.get("type") == "choice":
        return mark_choice(item, child_answer)
    return mark_item(n, question, child_answer)

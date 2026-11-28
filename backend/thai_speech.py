"""Turn display text into something the MMS Thai voice can say.

The voice's vocabulary is Thai letters only (plus 0, 1, 2, 4 and "-"), so numbers and maths symbols
must become Thai words, and ำ must be decomposed into ํ + า, or they are silently skipped.
"""
import re
import unicodedata

DIGITS = ["ศูนย์", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"]
PLACES = ["", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน"]
SYMBOLS = [(r"\s*\+\s*", " บวก "),
           (r"(?<=[\dxX)])\s+[-−]\s+(?=[\d(xX])", " ลบ "),        # a - b  (binary minus)
           (r"\s*=\s*", " เท่ากับ "), (r"\s*[×\*]\s*", " คูณ "), (r"\s*[÷/]\s*(?=[\d(])", " หาร "),
           (r"[-−](?=\d)", " ลบ"),                                   # -3  (negative number)
           (r"(?<![A-Za-z])[xX](?![A-Za-z])", "เอ็กซ์")]              # the unknown in 2x + 3 = 11


def _below_million(n: int) -> str:
    s = str(n)
    out = []
    for i, ch in enumerate(s):
        d, pos = int(ch), len(s) - i - 1
        if d == 0:
            continue
        if pos == 0 and d == 1 and len(s) > 1 and s[-2] != "0":
            word = "เอ็ด"
        elif pos == 1 and d == 1:
            word = ""
        elif pos == 1 and d == 2:
            word = "ยี่"
        else:
            word = DIGITS[d]
        out.append(word + PLACES[pos])
    return "".join(out)


def thai_number(n: int) -> str:
    if n == 0:
        return DIGITS[0]
    if n < 0:
        return "ลบ" + thai_number(-n)
    hi, lo = divmod(n, 1_000_000)
    if hi:
        return thai_number(hi) + "ล้าน" + (_below_million(lo) if lo else "")
    return _below_million(n)


def to_speech(text: str) -> str:
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)          # 1,050 -> 1050
    for pattern, word in SYMBOLS:
        text = re.sub(pattern, word, text)
    text = re.sub(r"\d+", lambda m: thai_number(int(m.group())), text)
    text = unicodedata.normalize("NFKD", text)               # ำ -> ํ + า
    text = re.sub(r"[!?.,:;()\"“”'‘’⭐/]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()

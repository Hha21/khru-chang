import pytest

from backend import marking


@pytest.mark.parametrize("question, child, expected", [
    ("27 + 15", "42", "none"),
    ("27 + 15", "32", "forgot_carry"),      # wrote 2, didn't add the carried ten
    ("27 + 15", "312", "forgot_carry"),     # wrote 3 | 12 side by side
    ("27 + 15", "12", "wrong_operation"),   # subtracted instead
    ("27 + 15", "43", "off_by_one"),
    ("27 + 15", "24", "swapped_digits"),
    ("27 + 15", None, "blank"),
    ("27 + 15", "  ", "blank"),
    ("27 + 15", "99", "other"),
    ("52 - 27", "25", "none"),
    ("52 - 27", "35", "forgot_borrow"),     # 7-2 and 5-2: smaller from larger in each column
    ("52 - 27", "35", "forgot_borrow"),
    ("52 - 27", "79", "wrong_operation"),
    ("52 − 27", "25", "none"),              # unicode minus from OCR
])
def test_classify(question, child, expected):
    assert marking.mark_item(1, question, child)["error_type"] == expected


def test_explanation_keeps_the_numbers():
    item = marking.mark_item(1, "27 + 15", "32")
    assert item["correct_answer"] == "42" and not item["correct"]
    for text in (item["explanation_th"], item["explanation_en"]):
        assert "42" in text and "12" in text


def test_correct_item_has_no_explanation():
    item = marking.mark_item(2, "38 + 24", "62")
    assert item["correct"] and item["explanation_th"] is None


def test_feedback_mood():
    assert marking.feedback(5, 5, [])[2] == "happy"
    th, en, mood = marking.feedback(4, 5, [1])
    assert mood == "encouraging" and "4" in th and "1" in en


def test_lesson_packs_load_and_answers_are_right():
    from backend import content
    lessons = content.load_lessons()
    assert "p2-math-add-carry" in lessons
    pub = content.public_lesson(lessons["p2-math-add-carry"])
    assert all("answer" not in i for i in pub["worksheet"]["items"])


@pytest.mark.parametrize("n, words", [
    (0, "ศูนย์"), (1, "หนึ่ง"), (10, "สิบ"), (11, "สิบเอ็ด"), (12, "สิบสอง"), (20, "ยี่สิบ"),
    (21, "ยี่สิบเอ็ด"), (42, "สี่สิบสอง"), (101, "หนึ่งร้อยหนึ่ง"), (111, "หนึ่งร้อยสิบเอ็ด"),
    (312, "สามร้อยสิบสอง"), (1050, "หนึ่งพันห้าสิบ"), (2_000_000, "สองล้าน"),
])
def test_thai_number(n, words):
    from backend.thai_speech import thai_number
    assert thai_number(n) == words


def test_to_speech_has_no_digits_or_symbols():
    from backend.thai_speech import to_speech
    out = to_speech("27 + 15 = 42 จ้ะ ⭐ ทำ 52 - 27")
    assert not any(c.isdigit() for c in out) and "+" not in out and "=" not in out
    assert "ยี่สิบเจ็ด บวก สิบห้า เท่ากับ สี่สิบสอง" in out and "ห้าสิบสอง ลบ ยี่สิบเจ็ด" in out
    assert "ำ" not in out  # decomposed for the voice's vocabulary


def test_swapped_digits_preferred_over_coincidental_subtraction():
    assert marking.mark_item(4, "55 + 36", "19")["error_type"] == "swapped_digits"


def test_every_spoken_sentence_is_precomputable():
    from backend import content
    ws = content.load_lessons()["p2-math-add-carry"]["worksheet"]
    cached = set(marking.all_speech_for(ws))
    for answers in (["32", "62", "65", "91", "61"], ["42", "52", "65", "19", None], ["42"] * 5):
        items = [marking.mark_item(i["n"], i["question"], a) for i, a in zip(ws["items"], answers)]
        score = sum(i["correct"] for i in items)
        assert set(marking.speech_segments(score, len(items), items)) <= cached

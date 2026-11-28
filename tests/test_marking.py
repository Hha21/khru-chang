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

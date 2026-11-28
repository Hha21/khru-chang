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
    assert marking.feedback(5, 5, [])[2] == "celebrate"  # D11
    th, en, mood = marking.feedback(4, 5, [1])
    assert mood == "encouraging" and "4" in th and "1" in en


def test_lesson_packs_load_and_answers_are_right():
    from backend import content
    lessons = content.load_lessons()
    assert "p2-math-add-carry" in lessons
    pub = content.public_lesson(lessons["p2-math-add-carry"])
    assert all("answer" not in i for i in pub["worksheet"]["items"])


# ---- D2: ×, ÷, negatives and linear equations -------------------------------------------

@pytest.mark.parametrize("question, normalised, answer", [
    ("7 × 8", "7 × 8", "56"),
    ("7 x 8", "7 × 8", "56"),
    ("7*8", "7 × 8", "56"),
    ("156 ÷ 12", "156 ÷ 12", "13"),
    ("156 / 12", "156 ÷ 12", "13"),
    ("-3 + 5", "-3 + 5", "2"),
    ("4 - 9", "4 - 9", "-5"),
    ("5 - (-3)", "5 - (-3)", "8"),
    ("2x + 3 = 11", "2x + 3 = 11", "4"),
    ("5x - 7 = 3x + 1", "5x - 7 = 3x + 1", "4"),
    ("x - 4 = -9", "x - 4 = -9", "-5"),
    ("3x = 12", "3x = 12", "4"),
    ("−x + 2 = 7", "-x + 2 = 7", "-5"),
    ("403 - 158", "403 - 158", "245"),
])
def test_parse_question(question, normalised, answer):
    item = marking.mark_item(1, question, answer)
    assert item["question"] == normalised and item["correct"] and item["correct_answer"] == answer


@pytest.mark.parametrize("question", ["7 ÷ 2", "5 ÷ 0", "2x + 3 = 10", "x = x", "2y + 1 = 5", "hello",
                                      "3x-2", "3x - 2", "7x8", "7 x -8", "2x"])
def test_unmarkable_questions_are_refused(question):
    assert marking.parse_question(question) is None


@pytest.mark.parametrize("raw, value", [
    ("4", 4), ("x = 4", 4), ("x=4", 4), ("X = -3", -3), ("-5", -5), ("−5", -5), (" 4 2 ", 42),
    ("(-4)", -4), ("x = (-4)", -4), ("[-4]", -4),
    ("–4", -4), ("—4", -4), ("－4", -4), ("- 5", -5), ("4.5", None), ("5-3", None), ("1 - 2", None),
    ("42.", None), ("x = 4 = 5", None),
    ("", None), ("x =", None), (None, None),
])
def test_parse_answer(raw, value):
    assert marking.parse_answer(raw) == value


@pytest.mark.parametrize("question, child, expected", [
    ("7 × 8", "54", "times_table"),
    ("7 × 8", "63", "times_table"),
    ("7 × 8", "15", "wrong_operation"),
    ("7 × 8", "65", "swapped_digits"),
    ("6 × 7", "x = 42", "none"),
    ("156 ÷ 12", "11", "times_table"),
    ("156 ÷ 12", "12", "off_by_one"),
    ("7 × 8", "55", "off_by_one"),
    ("156 ÷ 12", "31", "swapped_digits"),
    ("48 ÷ 6", "288", "wrong_operation"),
    ("48 ÷ 6", "42", "wrong_operation"),
    ("4 - 9", "5", "sign_error"),
    ("-3 + 5", "-2", "sign_error"),
    ("-3 + 5", "8", "sign_error"),            # dropped the minus on -3
    ("5 - (-3)", "2", "sign_error"),          # took away 3 instead of adding
    ("-6 - 2", "-4", "sign_error"),
    ("-6 - 2", "-9", "off_by_one"),
    ("2x + 3 = 11", "x = 4", "none"),
    ("2x + 3 = 11", "7", "sign_error"),       # 2x = 11 + 3
    ("2x + 3 = 11", "8", "wrong_operation"),  # forgot to divide by 2
    ("2x + 3 = 11", "-4", "sign_error"),
    ("5x - 7 = 3x + 1", "1", "sign_error"),   # 8x = 8: moved 3x without changing its sign
    ("5x - 7 = 3x + 1", "-3", "sign_error"),  # 2x = -6: moved -7 without changing its sign
    ("5x - 7 = 3x + 1", "5", "off_by_one"),
    ("x - 4 = -9", "-13", "sign_error"),
    ("x - 4 = -9", "5", "sign_error"),
    ("x - 4 = -9", "20", "other"),
    ("x - 4 = -9", None, "blank"),
    ("268 + 157", "315", "forgot_carry"),     # no carrying at all
    ("268 + 157", "415", "forgot_carry"),     # carried into the tens, forgot the hundreds
    ("268 + 157", "425", "none"),
    ("403 - 158", "355", "forgot_borrow"),    # smaller from larger in each column
    ("403 - 158", "345", "forgot_borrow"),
    ("403 - 158", "561", "wrong_operation"),
])
def test_classify_d2(question, child, expected):
    assert marking.mark_item(1, question, child)["error_type"] == expected


@pytest.mark.parametrize("question, child", [
    ("7 × 8", "54"), ("156 ÷ 12", "11"), ("4 - 9", "5"), ("5 - (-3)", "2"), ("7 × 8", "15"),
    ("48 ÷ 6", "42"), ("2x + 3 = 11", "7"), ("2x + 3 = 11", "8"), ("5x - 7 = 3x + 1", "1"),
    ("x - 4 = -9", "20"), ("268 + 157", "315"), ("403 - 158", "355"), ("-6 - 2", "-9"),
])
def test_new_explanations_keep_the_answer(question, child):
    item = marking.mark_item(1, question, child)
    assert not item["correct"]
    for text in (item["explanation_th"], item["explanation_en"]):
        assert text and item["correct_answer"] in text


def test_equation_explanation_shows_the_step():
    item = marking.mark_item(1, "2x + 3 = 11", "7")
    assert "2x = 8" in item["explanation_th"] and "2x = 8" in item["explanation_en"]
    assert "เปลี่ยนเครื่องหมาย" in item["explanation_th"]


def test_every_error_type_is_in_the_schema_and_store():
    from typing import get_args
    from backend import schemas, store
    types = set(get_args(schemas.ErrorType))
    assert {"times_table", "sign_error"} <= types
    assert types - {"none"} <= set(store.ERROR_LABEL)


def test_mock_reads_new_question_types():
    from backend import mock
    lesson = {"worksheet": {"items": [{"n": 1, "question": "2x + 3 = 11"}, {"n": 2, "question": "7 × 8"}]}}
    status, items = mock.read_worksheet(lesson, b"x" * 20_000)
    assert status == "ok" and [marking.mark_item(*i)["correct"] for i in items] == [False, True]


@pytest.mark.parametrize("question", ["7 ÷ 2", "3x-2", "2x + 3 = 10"])
def test_content_loader_refuses_unmarkable_questions(tmp_path, monkeypatch, question):
    import json
    from backend import content
    (tmp_path / "lessons").mkdir()
    lesson = {"id": "bad", "grade": 5, "subject": "math", "skills": [{"id": "s"}],
              "worksheet": {"items": [{"n": 1, "question": question, "answer": "1", "skill": "s"}]}}
    (tmp_path / "lessons" / "bad.json").write_text(json.dumps(lesson), encoding="utf-8")
    monkeypatch.setattr(content, "CONTENT", tmp_path)
    with pytest.raises(ValueError, match="can't parse"):
        content.load_lessons()


def _classify_pre_d2(a, op, b, child):
    """classify() for a ± b as it was before D2 (commit 179f848), plus backend-pipeline's one change:
    for +, reversed digits are checked before a coincidental wrong operation (22 + 9 -> 13)."""
    c = a + b if op == "+" else a - b
    if child is None:
        return "blank"
    if child == c:
        return "none"
    if op == "+":
        ones = a % 10 + b % 10
        if ones >= 10 and (child == c - 10 or str(child) == f"{a // 10 + b // 10}{ones}"):
            return "forgot_carry"
        if c >= 10 and str(child) == str(c)[::-1]:
            return "swapped_digits"
        if child == a - b:
            return "wrong_operation"
    else:
        if a % 10 < b % 10:
            columnwise = abs(a // 10 - b // 10) * 10 + abs(a % 10 - b % 10)
            if child in (columnwise, c + 10):
                return "forgot_borrow"
        if child == a + b:
            return "wrong_operation"
    if abs(child - c) == 1:
        return "off_by_one"
    if c >= 10 and str(child) == str(c)[::-1]:
        return "swapped_digits"
    return "other"


def test_original_a_plus_minus_b_classify_exactly_as_before():
    """Every 2-digit a ± b with a non-negative result, against every plausible child answer."""
    checked = 0
    for a in range(100):
        for b in range(100):
            for op in "+-":
                c = a + b if op == "+" else a - b
                if c < 0:
                    continue  # negative results are new (sign_error, D2)
                p = marking.Problem(a, op, b)
                ones = a % 10 + b % 10
                kids = {c, c + 1, c - 1, c + 10, c - 10, a + b, abs(a - b), int(str(c)[::-1]), 0, 99,
                        abs(a // 10 - b // 10) * 10 + abs(a % 10 - b % 10)}
                if ones >= 10:
                    kids.add(int(f"{a // 10 + b // 10}{ones}"))
                for child in (k for k in kids if k >= 0):  # pre-D2 answers could not be negative
                    assert marking.classify(p, child) == _classify_pre_d2(a, op, b, child), (a, op, b, child)
                    checked += 1
    assert checked > 100_000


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


@pytest.mark.parametrize("text, spoken", [
    ("2x + 3 = 11", "สองเอ็กซ์ บวก สาม เท่ากับ สิบเอ็ด"),
    ("x = -4", "เอ็กซ์ เท่ากับ ลบสี่"),
    ("-3 + 5", "ลบสาม บวก ห้า"),
    ("84 ÷ 4", "แปดสิบสี่ หาร สี่"),
    ("123 × 12", "หนึ่งร้อยยี่สิบสาม คูณ สิบสอง"),
    ("5x - 7 = 3x + 1", "ห้าเอ็กซ์ ลบ เจ็ด เท่ากับ สามเอ็กซ์ บวก หนึ่ง"),
    ("7 - (-2)", "เจ็ด ลบ ลบสอง"),
])
def test_to_speech_new_question_types(text, spoken):
    from backend.thai_speech import to_speech
    assert to_speech(text) == spoken


def test_reader_prompt_matches_printed_layout():
    from backend import content, reader
    lessons = content.load_lessons()
    eq_lesson = next(l for l in lessons.values()
                     if l.get("worksheet") and any("=" in i["question"] for i in l["worksheet"]["items"]))
    eq = reader.prompt_for(eq_lesson["worksheet"])
    first = eq_lesson["worksheet"]["items"][0]["question"].replace("-", "−")
    assert "x = [ box ]" in eq and first in eq
    story = reader.prompt_for(lessons["p6-math-word-problems"]["worksheet"])
    assert "ซื้อสมุด" in story


def test_every_lesson_worksheet_speech_is_speakable():
    """Every precomputed sentence must reduce to Thai letters and spaces (nothing the voice drops)."""
    import re
    from backend import content
    from backend.thai_speech import to_speech
    for lesson in content.load_lessons().values():
        if lesson.get("worksheet"):
            for text in marking.all_speech_for(lesson["worksheet"]):
                spoken = to_speech(text)
                if lesson["subject"] == "english":  # D6: English words in quotes; the voice skips them
                    spoken = re.sub(r"[A-Za-z]+", " ", spoken)
                assert re.fullmatch(r"[\u0E00-\u0E7F\s]+", spoken), (lesson["id"], text, spoken)


def test_grade_th_labels():
    from backend.store import grade_th
    assert [grade_th(g) for g in (1, 6, 7, 9)] == ["ป.1", "ป.6", "ม.1", "ม.3"]

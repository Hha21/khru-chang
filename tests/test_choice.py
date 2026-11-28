"""Multiple-choice worksheets (D6): code marks, the explanation only uses code-supplied values."""
import json

import pytest

from backend import content, marking

ITEM = {"n": 1, "type": "choice", "question_th": "พืชใช้ส่วนไหนดูดน้ำจากดิน", "question_en": "Which part?",
        "options": [{"key": "ก", "th": "ใบ", "en": "leaves"}, {"key": "ข", "th": "ราก", "en": "roots"},
                    {"key": "ค", "th": "ดอก", "en": "flowers"}],
        "answer": "ข", "skill": "plant-needs",
        "evidence_th": "พืชใช้รากดูดน้ำจากดิน", "evidence_en": "Plants take up water through their roots."}


@pytest.mark.parametrize("raw, key", [("ข", "ข"), (" ข) ", "ข"), ("(ข)", "ข"), ("b", "ข"), ("B.", "ข"),
                                      ("ง", None), ("ก ข", None), ("", None), (None, None), ("ราก", None)])
def test_parse_choice(raw, key):
    assert marking.parse_choice(raw, ["ก", "ข", "ค"]) == key


def test_right_choice():
    item = marking.mark_choice(ITEM, "ข")
    assert item["correct"] and item["error_type"] == "none" and item["explanation_th"] is None
    assert item["type"] == "choice" and item["child_answer"] == "ข" and item["correct_answer"] == "ข"


def test_wrong_choice_names_the_answer_and_quotes_the_lesson():
    item = marking.mark_choice(ITEM, "ก")
    assert not item["correct"] and item["error_type"] == "wrong_choice" and item["child_answer"] == "ก"
    assert "ข) ราก" in item["explanation_th"] and ITEM["evidence_th"] in item["explanation_th"]
    assert "ข) roots" in item["explanation_en"] and ITEM["evidence_en"] in item["explanation_en"]


def test_unreadable_choice_is_blank():
    item = marking.mark_choice(ITEM, "ก ค")
    assert item["error_type"] == "blank" and item["child_answer"] is None and "ข) ราก" in item["explanation_th"]


def test_mark_lesson_item_dispatches():
    ws = {"items": [ITEM, {"n": 2, "question": "27 + 15", "answer": "42", "skill": "s"}]}
    assert marking.mark_lesson_item(ws, 1, "ignored", "ข")["correct"]
    assert marking.mark_lesson_item(ws, 2, "27 + 15", "32")["error_type"] == "forgot_carry"


def test_schema_and_store_know_wrong_choice():
    from typing import get_args
    from backend import schemas, store
    assert "wrong_choice" in get_args(schemas.ErrorType) and "wrong_choice" in store.ERROR_LABEL
    schemas.MarkedItem(**marking.mark_choice(ITEM, "ก"))


def test_public_lesson_hides_choice_answers():
    lessons = content.load_lessons()
    for lid in ("p2-sci-plant-needs", "p3-sci-water-cycle", "p4-sci-plant-parts", "p5-sci-elephants",
                "p1-thai-vowels", "p3-eng-animals"):
        items = content.public_lesson(lessons[lid])["worksheet"]["items"]
        assert 5 <= len(items) <= 6
        for i in items:
            assert i["type"] == "choice" and i["options"] and "answer" not in i and "evidence_th" not in i
        from backend import schemas
        schemas.Lesson(**content.public_lesson(lessons[lid]))


def test_mock_choice_worksheet_q1_wrong_rest_right():
    from backend import mock
    lesson = content.load_lessons()["p3-sci-water-cycle"]
    status, read = mock.read_worksheet(lesson, b"x" * 20_000)
    marked = [marking.mark_lesson_item(lesson["worksheet"], *r) for r in read]
    assert status == "ok" and [m["correct"] for m in marked] == [False] + [True] * (len(marked) - 1)
    assert marked[0]["error_type"] == "wrong_choice"


@pytest.mark.parametrize("change, message", [
    ({"answer": "ง"}, "not one of the option keys"),
    ({"options": ITEM["options"][:1]}, "2-4 options"),
    ({"options": [dict(o, key=k) for o, k in zip(ITEM["options"], "กคข")]}, "in order"),
    ({"skill": "nope"}, "skill"),
    ({"evidence_th": "ไม่มีในบทเรียน"}, "evidence_th"),
])
def test_content_loader_refuses_bad_choice_items(tmp_path, monkeypatch, change, message):
    (tmp_path / "lessons").mkdir()
    lesson = {"id": "bad", "grade": 2, "subject": "science", "skills": [{"id": "plant-needs"}],
              "text_th": "พืชใช้รากดูดน้ำจากดิน", "text_en": "Plants take up water through their roots.",
              "worksheet": {"items": [{**ITEM, **change}]}}
    (tmp_path / "lessons" / "bad.json").write_text(json.dumps(lesson, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(content, "CONTENT", tmp_path)
    with pytest.raises(ValueError, match=message):
        content.load_lessons()

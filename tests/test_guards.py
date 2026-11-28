"""The code guards around the model: each test feeds a crafted model output and checks that code,
not the model, decides what reaches a child or a teacher (tutor, reader, briefing, translate)."""
import os

os.environ.setdefault("KC_MOCK", "1")
os.environ["KC_MOCK_DELAY"] = "0"
os.environ.setdefault("KC_DISPLAY", "0")

from backend import briefing, encyclopedia, llm, reader, translate, tutor  # noqa: E402


def fake_llm(monkeypatch, *outputs):
    """llm.chat_json returns these outputs in order; records the calls."""
    queue, calls = list(outputs), []

    def chat_json(messages, schema, **kw):
        calls.append(messages)
        return queue.pop(0), 0.1
    monkeypatch.setattr(llm, "chat_json", chat_json)
    return calls


def lesson():
    return {"grade": 2, "title_th": "การบวกมีทด", "text_th": "การบวกเลขสองหลัก ถ้าหลักหน่วยรวมกันได้สิบขึ้นไป ให้ทดหนึ่ง"}


# ---- tutor: lesson -> encyclopedia -> teacher -------------------------------------------------
def no_wiki(monkeypatch):
    monkeypatch.setattr(encyclopedia, "available", lambda: False)


def test_english_only_answer_goes_to_teacher(monkeypatch):
    no_wiki(monkeypatch)
    fake_llm(monkeypatch, {"in_scope": True, "answer_th": "You carry the ten.", "answer_en": "You carry the ten."})
    out = tutor.answer(lesson(), "ทดคืออะไร")
    assert out["source"] == "none" and out["answer_th"] == tutor.ASK_TEACHER["answer_th"]


def test_in_scope_but_empty_goes_to_teacher(monkeypatch):
    no_wiki(monkeypatch)
    fake_llm(monkeypatch, {"in_scope": True, "answer_th": "  ", "answer_en": ""})
    assert tutor.answer(lesson(), "ทดคืออะไร")["source"] == "none"


def test_thai_in_scope_answer_is_used(monkeypatch):
    no_wiki(monkeypatch)
    fake_llm(monkeypatch, {"in_scope": True, "answer_th": "ทดหนึ่งไปหลักสิบนะ", "answer_en": "Carry one."})
    out = tutor.answer(lesson(), "ทดคืออะไร")
    assert out["in_scope"] and out["source"] == "lesson"


def test_fallback_order_lesson_then_encyclopedia(monkeypatch):
    monkeypatch.setattr(encyclopedia, "available", lambda: True)
    monkeypatch.setattr(encyclopedia, "search", lambda kws, limit=2: [("ช้างเอเชีย", "ช้างกินหญ้า " * 10)])
    calls = fake_llm(monkeypatch,
                     {"in_scope": False, "answer_th": "", "answer_en": ""},
                     {"keywords": ["ช้าง"]},
                     {"answer_th": "ช้างกินหญ้าและใบไม้", "answer_en": "Elephants eat grass.", "article": 0,
                      "found": True})
    out = tutor.answer(lesson(), "ช้างกินอะไร")
    assert len(calls) == 3 and out["source"] == "encyclopedia" and out["source_title"] == "ช้างเอเชีย"


def test_encyclopedia_not_found_goes_to_teacher(monkeypatch):
    monkeypatch.setattr(encyclopedia, "available", lambda: True)
    monkeypatch.setattr(encyclopedia, "search", lambda kws, limit=2: [("ช้าง", "ช้าง " * 30)])
    fake_llm(monkeypatch, {"in_scope": False, "answer_th": "", "answer_en": ""}, {"keywords": ["ช้าง"]},
             {"answer_th": "ไม่ทราบ", "answer_en": "", "article": 0, "found": False})
    assert tutor.answer(lesson(), "ช้างกินอะไร")["source"] == "none"


def test_blocked_question_never_reaches_encyclopedia(monkeypatch):
    monkeypatch.setattr(encyclopedia, "available", lambda: True)
    monkeypatch.setattr(encyclopedia, "search", lambda *a, **k: (_ for _ in ()).throw(AssertionError("searched")))
    for q in ("ปืนยิงได้ไกลแค่ไหน", "what is a gun"):
        calls = fake_llm(monkeypatch, {"in_scope": False, "answer_th": "", "answer_en": ""})
        assert tutor.answer(lesson(), q)["source"] == "none" and calls == []  # no model call at all


def test_blocked_question_goes_to_teacher_even_if_model_says_in_scope(monkeypatch):
    no_wiki(monkeypatch)
    calls = fake_llm(monkeypatch, {"in_scope": True, "answer_th": "ช้างสูบบุหรี่ไม่ได้จ้ะ", "answer_en": "No."})
    out = tutor.answer(lesson(), "ช้างสูบบุหรี่ได้ไหม")
    assert out["source"] == "none" and out["answer_th"] == tutor.ASK_TEACHER["answer_th"] and calls == []


def test_blocked_article_title_is_dropped(monkeypatch):
    monkeypatch.setattr(encyclopedia, "available", lambda: True)
    monkeypatch.setattr(encyclopedia, "search", lambda kws, limit=2: [("ยาเสพติด", "ข้อความ " * 30)])
    fake_llm(monkeypatch, {"in_scope": False, "answer_th": "", "answer_en": ""}, {"keywords": ["ยา"]})
    assert tutor.answer(lesson(), "ยาคืออะไร")["source"] == "none"


def test_blocked_words():
    assert tutor.blocked("ยาเสพติดคืออะไร") and tutor.blocked("Why do people KILL?")
    assert not tutor.blocked("ภูเขาไฟเกิดจากอะไร") and not tutor.blocked("Essex is in England")


# ---- reader: copy only, unclear when nothing was read -----------------------------------------
# The whole-page reader now only runs on multiple-choice sheets (maths needs the boxes), so its
# guards are checked on a choice sheet.
OPTS = [{"key": k, "th": k} for k in ("ก", "ข", "ค", "ง")]
WS = {"id": "ws-test", "items": [{"n": 1, "type": "choice", "question_th": "ข้อหนึ่ง", "options": OPTS},
                                 {"n": 2, "type": "choice", "question_th": "ข้อสอง", "options": OPTS}]}


def test_all_null_read_is_unclear(monkeypatch):
    monkeypatch.setattr(llm, "prepare_image", lambda b: "img")
    fake_llm(monkeypatch, {"readable": True, "answers": [{"n": 1, "box_has_handwriting": True, "answer": None},
                                                         {"n": 2, "box_has_handwriting": True, "answer": "null"}]})
    assert reader.read_worksheet(b"x", WS)[0] == "unclear"


def test_unreadable_is_unclear(monkeypatch):
    monkeypatch.setattr(llm, "prepare_image", lambda b: "img")
    fake_llm(monkeypatch, {"readable": False, "answers": [{"n": 1, "box_has_handwriting": True, "answer": "42"}]})
    assert reader.read_worksheet(b"x", WS)[0] == "unclear"


def test_answer_in_empty_box_is_ignored(monkeypatch):
    monkeypatch.setattr(llm, "prepare_image", lambda b: "img")
    fake_llm(monkeypatch, {"readable": True, "answers": [{"n": 1, "box_has_handwriting": True, "answer": " ข "},
                                                         {"n": 2, "box_has_handwriting": False, "answer": "ข"}]})
    status, items, _ = reader.read_worksheet(b"x", WS)
    assert status == "ok" and [a for _, _, a in items] == ["ข", None]


# ---- briefing: names and numbers must come from the facts --------------------------------------
DASH = {"students": [
    {"id": "s01", "name": "ฟ้า", "name_en": "Fah", "stuck_on": [{"skill": "add-carry", "label_th": "การทด",
                                                                  "label_en": "carrying"}]},
    {"id": "s02", "name": "ต้น", "name_en": "Ton", "stuck_on": []}],
    "feed": [{"needs_teacher": True, "student_name": "ต้น"}]}


def llm_briefing(monkeypatch, text_th, text_en):
    fake_llm(monkeypatch, {"text_th": text_th, "text_en": text_en, "groups": []})
    return briefing.build(DASH, use_llm=True)


def test_briefing_uses_checked_llm_text(monkeypatch):
    b = llm_briefing(monkeypatch, "ฟ้ายังติดเรื่องการทด มีคำถาม 1 ข้อรอครู", "Fah is stuck on carrying. 1 question waits.")
    assert b["source"] == "llm"


def test_briefing_rejects_invented_name(monkeypatch):
    b = llm_briefing(monkeypatch, "ฟ้ายังติดเรื่องการทด", "Fah and Somchai are stuck on carrying.")
    assert b["source"] == "template" and "Somchai" not in b["text_en"]


def test_briefing_rejects_child_not_in_facts(monkeypatch):
    DASH2 = {**DASH, "feed": []}
    fake_llm(monkeypatch, {"text_th": "ฟ้าและต้นยังติดเรื่องการทด", "text_en": "Fah and Ton are stuck.", "groups": []})
    assert briefing.build(DASH2, use_llm=True)["source"] == "template"


def test_briefing_rejects_changed_number(monkeypatch):
    b = llm_briefing(monkeypatch, "ฟ้ายังติดเรื่องการทด มีคำถาม 3 ข้อรอครู", "Fah is stuck on carrying. 3 questions wait.")
    assert b["source"] == "template" and "1" in b["text_en"]


# ---- translate: every number must survive -------------------------------------------------------
def test_translation_with_changed_number_is_dropped(monkeypatch):
    translate._cache.clear()
    fake_llm(monkeypatch, {"translations": ["Anda dapat 3 daripada 5 betul."]})
    assert translate.to_home(["You got 4 out of 5 right."], "ms") == [None]


def test_translation_keeping_numbers_is_used(monkeypatch):
    translate._cache.clear()
    fake_llm(monkeypatch, {"translations": ["Anda dapat 4 daripada 5 betul."]})
    assert translate.to_home(["You got 4 out of 5 right."], "ms") == ["Anda dapat 4 daripada 5 betul."]


def test_burmese_with_foreign_script_is_dropped():
    assert not translate.check("Well done!", "ကောင်းတယ် 很好", "my")
    assert translate.check("4 of 5", "၄ ခု ၅ ခု", "my")  # Myanmar digits count as the same numbers


def test_health_reports_encyclopedia(monkeypatch):
    from fastapi.testclient import TestClient
    from backend import app as appmod
    monkeypatch.setattr(encyclopedia, "available", lambda: False)
    assert TestClient(appmod.app).get("/api/health").json()["wiki"] is False

"""D7 (ask anything, offline Wikipedia) and D8 (home language), through the mock API and the checks."""
import os

os.environ.setdefault("KC_MOCK", "1")
os.environ.setdefault("KC_MOCK_DELAY", "0")
os.environ.setdefault("KC_DISPLAY", "0")

from fastapi.testclient import TestClient  # noqa: E402

from backend import translate  # noqa: E402
from backend.app import app, store  # noqa: E402

client = TestClient(app)


MALAY_CHILD = {"id": "t_ms", "name": "อาอีชะห์", "name_en": "Aisah", "grade": 4, "avatar": "🦜", "home_lang": "ms"}


def setup_function():
    store.students[MALAY_CHILD["id"]] = MALAY_CHILD  # D8 is parked: no roster child has a home language
    store.reset()


def teardown_function():
    store.students.pop(MALAY_CHILD["id"], None)
    store.reset()


def test_ask_anything_without_a_lesson_uses_the_encyclopedia():
    r = client.post("/api/ask", json={"student_id": "s01", "lesson_id": None, "question": "ไดโนเสาร์คืออะไร"}).json()
    assert r["source"] == "encyclopedia" and r["source_title"] == "ไดโนเสาร์" and r["in_scope"] is False
    feed = client.get("/api/dashboard").json()["feed"]
    assert feed[0]["kind"] == "ask" and not feed[0]["needs_teacher"] and "Wikipedia" in feed[0]["summary_en"]
    assert feed[0]["source"] == "encyclopedia" and feed[0]["source_title"] == "ไดโนเสาร์"


def test_unanswerable_still_goes_to_the_teacher():
    r = client.post("/api/ask", json={"student_id": "s01", "lesson_id": "p2-math-add-carry",
                                      "question": "ช้างกินอะไร"}).json()
    assert r["source"] == "none" and not r["in_scope"]
    entry = client.get("/api/dashboard").json()["feed"][0]
    assert entry["needs_teacher"] is True and entry["source"] == "none"


def test_lesson_answers_keep_source_lesson_and_thai_children_get_no_copy():
    r = client.post("/api/ask", json={"student_id": "s01", "lesson_id": "p2-math-add-carry",
                                      "question": "ทำไมต้องทด"}).json()
    assert r["source"] == "lesson" and r["in_scope"] and r["home_lang"] == "th" and r["answer_home"] is None


def test_home_language_copies_for_a_malay_speaking_child():
    students = {s["id"]: s for s in client.get("/api/students").json()}
    assert students["t_ms"]["home_lang"] == "ms" and students["s01"]["home_lang"] == "th"
    r = client.post("/api/worksheet", data={"student_id": "t_ms", "lesson_id": "p2-math-add-carry"},
                    files={"photo": ("w.jpg", b"\xff\xd8\xff" + b"x" * 20000, "image/jpeg")}).json()
    assert r["home_lang"] == "ms" and r["feedback_home"]
    wrong = [i for i in r["items"] if not i["correct"]]
    assert wrong and all(i["explanation_home"] for i in wrong)


def test_translation_check_rejects_lost_numbers_and_foreign_script():
    en = "8 plus 4 is 12: write 2 and carry 1 to the tens. The answer is 62."
    assert translate.check(en, "၈ နဲ့ ၄ ကို ပေါင်းရင် ၁၂ ဖြစ်တယ်၊ ၂ ရေးပြီး ၁ ကို သယ်ပါ။ အဖြေက ၆၂ ဖြစ်တယ်။", "my")
    assert not translate.check(en, "၈ နဲ့ ၄ ကို ပေါင်းရင် ၁၂ ဖြစ်တယ်။ အဖြေက ၆၂ ဖြစ်တယ်။", "my")       # lost 2 and 1
    assert not translate.check(en, "၈ နဲ့ ၄ 钟 ၁၂ ၂ ၁ ၆၂", "my")                                       # Chinese leaked in
    assert translate.check(en, "8 tambah 4 ialah 12: tulis 2 dan bawa 1 ke puluh. Jawapannya ialah 62.", "ms")
    assert not translate.check(en, "8 tambah 4 ialah 13: tulis 2 dan bawa 1. Jawapannya 62.", "ms")        # wrong number
    assert translate.to_home(["x"], "th") == [None] and translate.to_home(["Hi"], "en") == ["Hi"]


def test_questions_only_the_teacher_can_answer_skip_the_encyclopedia(monkeypatch):
    from backend import encyclopedia, llm, tutor
    monkeypatch.setattr(encyclopedia, "available", lambda: True)
    monkeypatch.setattr(encyclopedia, "search", lambda kws: (_ for _ in ()).throw(AssertionError("searched")))
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: ({"keywords": ["การบ้าน"], "general_knowledge": False}, 0.1))
    assert tutor.from_encyclopedia("พรุ่งนี้ครูให้การบ้านไหม", 1) is None

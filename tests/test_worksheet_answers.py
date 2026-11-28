"""D14: answering a worksheet in the app (multiple choice by tapping, maths by typing)."""
import os

os.environ.setdefault("KC_MOCK", "1")
os.environ.setdefault("KC_MOCK_DELAY", "0")
os.environ.setdefault("KC_DISPLAY", "0")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import LESSONS, app, store  # noqa: E402

client = TestClient(app)


def setup_function():
    store.reset()


def choice_lesson():
    return next(l for l in LESSONS.values()
                if l.get("worksheet") and all(i.get("type") == "choice" for i in l["worksheet"]["items"]))


def test_multiple_choice_by_tapping():
    lesson = choice_lesson()
    items = lesson["worksheet"]["items"]
    answers = {str(i["n"]): i["answer"] for i in items}
    first = items[0]
    wrong = next(o["key"] for o in first["options"] if o["key"] != first["answer"])
    answers[str(first["n"])] = wrong
    answers[str(items[1]["n"])] = None
    r = client.post("/api/worksheet/answers", json={"student_id": "s04", "lesson_id": lesson["id"],
                                                    "answers": answers}).json()
    assert r["status"] == "ok" and r["total"] == len(items) and r["score"] == len(items) - 2
    by_n = {i["n"]: i for i in r["items"]}
    assert by_n[first["n"]]["error_type"] == "wrong_choice" and by_n[first["n"]]["child_answer"] == wrong
    assert by_n[items[1]["n"]]["error_type"] == "blank"
    assert all(by_n[i["n"]]["correct"] for i in items[2:])
    assert client.get("/api/dashboard").json()["feed"][0]["kind"] == "worksheet"


def test_typed_maths_answers_are_marked_like_a_photo():
    r = client.post("/api/worksheet/answers", json={"student_id": "s01", "lesson_id": "p2-math-add-carry",
                                                    "answers": {"1": "32", "2": "62", "3": "65", "4": "91"}}).json()
    by_n = {i["n"]: i for i in r["items"]}
    assert r["score"] == 3 and r["total"] == 5
    assert by_n[1]["error_type"] == "forgot_carry" and by_n[5]["error_type"] == "blank"


def test_all_right_and_errors():
    lesson = choice_lesson()
    answers = {str(i["n"]): i["answer"] for i in lesson["worksheet"]["items"]}
    r = client.post("/api/worksheet/answers", json={"student_id": "s04", "lesson_id": lesson["id"], "answers": answers}).json()
    assert r["score"] == r["total"]
    no_ws = next((l["id"] for l in LESSONS.values() if not l.get("worksheet")), None)
    if no_ws:
        assert client.post("/api/worksheet/answers", json={"student_id": "s01", "lesson_id": no_ws,
                                                           "answers": {}}).status_code == 400
    assert client.post("/api/worksheet/answers", json={"student_id": "s01", "lesson_id": "p2-math-add-carry",
                                                       "answers": {"1": "9" * 30}}).status_code == 400


def test_multiple_choice_photo_is_refused():
    """D14: the photo endpoint does not read coloured-in circles; the child taps instead."""
    jpeg = b"\xff\xd8\xff" + b"x" * 2000
    r = client.post("/api/worksheet", data={"student_id": "s04", "lesson_id": choice_lesson()["id"]},
                    files={"photo": ("w.jpg", jpeg, "image/jpeg")})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "use_tap_answers"
    assert r.json()["detail"]["message_th"]

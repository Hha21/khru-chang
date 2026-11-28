"""D5: the teacher answers an out-of-scope question and the child's phone picks it up."""
import os

os.environ.setdefault("KC_MOCK", "1")
os.environ["KC_MOCK_DELAY"] = "0"
os.environ.setdefault("KC_DISPLAY", "0")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import app  # noqa: E402

client = TestClient(app)


def ask(question):
    r = client.post("/api/ask", json={"student_id": "s01", "lesson_id": "p2-math-add-carry", "question": question})
    assert r.status_code == 200
    return r.json()


def test_reply_flow():
    client.post("/api/reset")
    a = ask("ช้างกินอะไร")
    assert a["in_scope"] is False
    flagged = client.get("/api/dashboard").json()["feed"][0]
    assert flagged["id"] == a["id"] and flagged["kind"] == "flagged" and flagged["needs_teacher"]
    assert client.get("/api/replies", params={"student_id": "s01"}).json() == []

    r = client.post("/api/teacher/reply", json={"question_id": a["id"], "answer_th": "ช้างกินหญ้าและผลไม้จ้ะ"})
    assert r.status_code == 200 and r.json() == {"ok": True}

    replies = client.get("/api/replies", params={"student_id": "s01"}).json()
    assert len(replies) == 1
    rep = replies[0]
    assert rep["question_id"] == a["id"] and rep["question"] == "ช้างกินอะไร"
    assert rep["answer_th"] == "ช้างกินหญ้าและผลไม้จ้ะ" and rep["answer_en"] is None
    assert rep["audio_url"] and client.get(rep["audio_url"]).status_code == 200
    assert client.get("/api/replies", params={"student_id": "s02"}).json() == []

    item = client.get("/api/dashboard").json()["feed"][0]
    assert item["needs_teacher"] is False and item["answered"] is True
    assert item["reply_th"] == "ช้างกินหญ้าและผลไม้จ้ะ"
    assert client.get("/api/box").json()["mood"] == "happy"


def test_english_only_reply_has_no_audio():
    client.post("/api/reset")
    a = ask("elephant food?")
    r = client.post("/api/teacher/reply", json={"question_id": a["id"], "answer_th": "Grass and fruit!",
                                                "answer_en": "Grass and fruit!"})
    assert r.status_code == 200
    rep = client.get("/api/replies", params={"student_id": "s01"}).json()[0]
    assert rep["answer_th"] == rep["answer_en"] == "Grass and fruit!" and rep["audio_url"] is None
    item = client.get("/api/dashboard").json()["feed"][0]
    assert item["answered"] and item["reply_en"] == "Grass and fruit!"


def test_reply_unknown_or_in_scope_id_is_404():
    client.post("/api/reset")
    r = client.post("/api/teacher/reply", json={"question_id": "a_nope00", "answer_th": "x"})
    assert r.status_code == 404 and r.json()["detail"]["code"] == "question_not_found"
    in_scope = ask("ทำไมต้องทด")
    r = client.post("/api/teacher/reply", json={"question_id": in_scope["id"], "answer_th": "x"})
    assert r.status_code == 404


def test_replies_unknown_student_is_404():
    assert client.get("/api/replies", params={"student_id": "nobody"}).status_code == 404


def test_mock_blocklisted_question_goes_to_teacher():
    # The scripted demo question: the real box sends blocklisted topics to the teacher, so the mock does too.
    client.post("/api/reset")
    a = ask("ช้างสูบบุหรี่ได้ไหม")
    assert a["in_scope"] is False and a["source"] == "none"
    assert client.get("/api/dashboard").json()["feed"][0]["needs_teacher"]
    b = ask("ไดโนเสาร์สูบบุหรี่ไหม")
    assert b["in_scope"] is False and b["source"] == "none"

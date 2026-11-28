"""D12: optional teacher key, upload limits, text limits, no leaked exceptions, photo retention."""
import os

os.environ.setdefault("KC_MOCK", "1")
os.environ["KC_MOCK_DELAY"] = "0"
os.environ.setdefault("KC_DISPLAY", "0")

from fastapi.testclient import TestClient  # noqa: E402

from backend import app as appmod, tutor  # noqa: E402

client = TestClient(appmod.app)
JPEG = b"\xff\xd8\xff" + b"x" * 20000
WS = {"student_id": "s01", "lesson_id": "p2-math-add-carry"}


def test_teacher_key(monkeypatch):
    monkeypatch.delenv("KC_TEACHER_KEY", raising=False)
    assert client.post("/api/reset").status_code == 200  # unset: unchanged
    monkeypatch.setenv("KC_TEACHER_KEY", "s3cret")
    for path, body in [("/api/reset", None), ("/api/teacher/reply", {"question_id": "x", "answer_th": "ก"})]:
        for headers in ({}, {"X-Teacher-Key": "wrong"}):
            r = client.post(path, json=body, headers=headers)
            assert r.status_code == 401 and r.json()["detail"]["code"] == "teacher_key_required"
    assert client.post("/api/reset", headers={"X-Teacher-Key": "s3cret"}).status_code == 200


def test_upload_limits():
    big = b"\xff\xd8\xff" + b"x" * (10 << 20)
    r = client.post("/api/worksheet", data=WS, files={"photo": ("w.jpg", big, "image/jpeg")})
    assert r.status_code == 413 and r.json()["detail"]["code"] == "photo_too_large"
    r = client.post("/api/worksheet", data=WS, files={"photo": ("w.jpg", big[:(10 << 20) + 100], "image/jpeg")})
    assert r.status_code == 413  # under the Content-Length slack: caught by the chunked read
    r = client.post("/api/worksheet", data=WS, files={"photo": ("w.jpg", b"GIF89a" + b"x" * 20000, "image/jpeg")})
    assert r.status_code == 415 and r.json()["detail"]["code"] == "not_an_image"
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 20000
    assert client.post("/api/worksheet", data=WS, files={"photo": ("w.png", png, "image/png")}).status_code == 200


def test_text_limits():
    assert client.post("/api/ask", json={**WS, "question": "ก" * 301}).status_code == 422
    assert client.post("/api/teacher/reply", json={"question_id": "x", "answer_th": "ก" * 301}).status_code == 422
    assert client.post("/api/practice/p_000000/answer", json={"n": 1, "answer": "1" * 21}).status_code == 422


def test_model_error_is_generic(monkeypatch):
    monkeypatch.setattr(appmod, "MOCK", False)

    def boom(*a):
        raise RuntimeError("secret /path/leak")
    monkeypatch.setattr(tutor, "answer", boom)
    r = client.post("/api/ask", json={**WS, "question": "7 + 5 เท่าไร"})
    assert r.status_code == 503 and "leak" not in r.text
    assert r.json()["detail"]["message_en"] == "The model failed"


def test_photos_not_kept_by_default(monkeypatch):
    before = set(appmod.PHOTO_DIR.iterdir())
    assert client.post("/api/worksheet", data=WS, files={"photo": ("w.jpg", JPEG, "image/jpeg")}).status_code == 200
    assert set(appmod.PHOTO_DIR.iterdir()) == before
    monkeypatch.setattr(appmod, "KEEP_PHOTOS", True)
    r = client.post("/api/worksheet", data=WS, files={"photo": ("w.jpg", JPEG, "image/jpeg")})
    kept = appmod.PHOTO_DIR / f"{r.json()['id']}.jpg"
    assert kept.exists()
    kept.unlink()

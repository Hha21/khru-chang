"""D15 family view: codes, privacy, and a summary built by code from the box's data."""
import os

os.environ.setdefault("KC_MOCK", "1")
os.environ.setdefault("KC_MOCK_DELAY", "0")
os.environ.setdefault("KC_DISPLAY", "0")

from fastapi.testclient import TestClient  # noqa: E402

from backend import family  # noqa: E402
from backend.app import LESSONS, STUDENTS, app, store  # noqa: E402

client = TestClient(app)


def setup_function():
    store.reset()
    family._fails.clear()


def wrong(sid):
    return "0000" if family.code_for(sid) != "0000" else "1111"


def test_codes_are_four_digits_stable_and_have_a_qr():
    codes = client.get("/api/family/codes").json()
    assert len(codes) == len(STUDENTS)
    first = codes[0]
    assert len(first["code"]) == 4 and first["code"].isdigit()
    assert first["code"] == family.code_for(first["student_id"])
    assert first["url"].endswith(f"/family/#/{first['student_id']}/{first['code']}")
    assert "<svg" in first["qr_svg"]


def test_wrong_code_is_refused_then_locked():
    assert client.get(f"/api/family/s01?code={wrong('s01')}").status_code == 403
    for _ in range(10):
        client.get(f"/api/family/s01?code={wrong('s01')}")
    assert client.get(f"/api/family/s01?code={family.code_for('s01')}").status_code == 429


def test_view_is_built_from_the_childs_activity():
    items = LESSONS["p2-math-add-carry"]["worksheet"]["items"]
    client.post("/api/worksheet/answers", json={"student_id": "s01", "lesson_id": "p2-math-add-carry",
                                                "answers": {"1": "32", "2": "62", "3": "65", "4": "91", "5": "61"}})
    client.post("/api/ask", json={"student_id": "s01", "lesson_id": "p2-math-add-carry", "question": "ทำไมต้องทด"})
    v = client.get(f"/api/family/s01?code={family.code_for('s01')}").json()
    assert v["student"]["name_en"] == "Fah" and v["stats"]["worksheets"] == 1 and v["stats"]["questions"] == 1
    assert v["latest_score"] == {"score": 4, "total": len(items)}
    assert [s["skill"] for s in v["stuck_on"]] == ["carrying"]
    assert v["home_activities"][0]["skill"] == "carrying" and "10" in v["home_activities"][0]["th"]
    assert "Fah" in v["summary_en"] and "ฟ้า" in v["summary_th"]
    assert " she " not in f" {v['summary_en'].lower()} " and " he " not in f" {v['summary_en'].lower()} "
    assert len(v["line_message_th"]) <= 300 and v["audio_url"].startswith("/audio/f_")
    assert v["highlights"] and all(h["kind"] in ("worksheet", "ask") for h in v["highlights"])


def test_a_child_with_no_activity_gets_a_gentle_default():
    v = client.get(f"/api/family/s07?code={family.code_for('s07')}").json()
    assert v["stats"]["worksheets"] == 0 and v["stuck_on"] == [] and v["home_activities"][0]["skill"] is None


def test_every_skill_in_the_content_has_a_home_activity():
    skills = {s["id"] for l in LESSONS.values() for s in l.get("skills", [])}
    assert skills <= set(family.ACTIVITIES), skills - set(family.ACTIVITIES)

"""D9 practice to mastery, D10 teacher's briefing, D11 celebrate."""
import os

os.environ.setdefault("KC_MOCK", "1")
os.environ["KC_MOCK_DELAY"] = "0"
os.environ.setdefault("KC_DISPLAY", "0")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import briefing, content, marking, practice  # noqa: E402
from backend.app import app  # noqa: E402
from backend.marking import Equation, Problem  # noqa: E402

client = TestClient(app)
LESSONS = content.load_lessons()
MATHS = [l for l in LESSONS.values() if practice.maths_items(l)]
SEEDS = range(60)


# ---- generators: the targeted difficulty is really there ----------------------------------
def _gen(lesson, wrong=None, seed=0):
    plan = practice.plan(lesson, [wrong] if wrong else [])
    avoid = {str(marking.parse_question(i["question"])) for i in practice.maths_items(lesson)}
    qs = practice.generate(plan["template"], plan["error"], plan["harder"], seed, avoid=avoid, skill=plan["skill"])
    return plan, qs, avoid


@pytest.mark.parametrize("lesson", MATHS, ids=lambda l: l["id"])
def test_every_maths_lesson_gets_three_new_valid_questions(lesson):
    for seed in SEEDS:
        plan, qs, avoid = _gen(lesson, seed=seed)
        assert len(qs) == 3 and len(set(qs)) == 3, (seed, qs)
        assert not set(qs) & avoid, "practice must not repeat the worksheet"
        t = marking.parse_question(plan["template"])
        for q in qs:
            p = marking.parse_question(q)
            assert p is not None, q
            assert type(p) is type(t), (plan["template"], q)
            if isinstance(p, Problem):
                if not practice.has_negative(t):
                    assert p.op == t.op, (plan["template"], q)
                assert p.answer is not None
            else:
                assert (p.c2 == 0) == (t.c2 == 0) and p.C != 0 and p.D % p.C == 0


@pytest.mark.parametrize("lesson_id, skill_word, test", [
    ("p2-math-add-carry", "carry", practice.carries),
    ("p3-math-3digit-add-sub", "carry", practice.carries),
    ("p2-math-sub-borrow", "borrow", practice.borrows),
])
def test_skill_difficulty_is_guaranteed(lesson_id, skill_word, test):
    lesson = LESSONS[lesson_id]
    for seed in SEEDS:
        plan, qs, _ = _gen(lesson, seed=seed)
        assert skill_word in plan["skill"]
        for q in qs:
            assert test(marking.parse_question(q)), (seed, q)


@pytest.mark.parametrize("lesson_id, wrong, check", [
    ("p2-math-add-carry", {"n": 1, "question": "27 + 15", "error_type": "forgot_carry"}, practice.carries),
    ("p3-math-3digit-add-sub", {"n": 1, "question": "245 + 132", "error_type": "forgot_carry"}, practice.carries),
    ("p3-math-3digit-add-sub", {"n": 5, "question": "403 - 158", "error_type": "forgot_borrow"}, practice.borrows),
    ("p2-math-sub-borrow", {"n": 1, "question": "52 - 27", "error_type": "forgot_borrow"}, practice.borrows),
    ("m1-math-negative-numbers", {"n": 2, "question": "4 - 9", "error_type": "sign_error"}, practice.has_negative),
    ("p6-math-word-problems", {"n": 2, "question": "500 - 275", "error_type": "forgot_borrow"}, practice.borrows),
])
def test_practice_aims_at_the_mistake(lesson_id, wrong, check):
    for seed in SEEDS:
        plan, qs, _ = _gen(LESSONS[lesson_id], wrong, seed)
        assert plan["error"] == wrong["error_type"] and not plan["harder"]
        for q in qs:
            assert check(marking.parse_question(q)), (seed, q)


def test_times_table_slips_get_the_hard_tables():
    for seed in SEEDS:
        _, qs, _ = _gen(LESSONS["p4-math-times-tables"], {"n": 3, "question": "7 × 8", "error_type": "times_table"}, seed)
        for q in qs:
            p = marking.parse_question(q)
            assert p.op == "×" and 6 <= p.a <= 9 and 6 <= p.b <= 12, q


def test_division_is_exact_and_equations_need_dividing():
    for seed in SEEDS:
        _, qs, _ = _gen(LESSONS["p5-math-long-division"], {"n": 1, "question": "84 ÷ 4", "error_type": "other"}, seed)
        assert all(marking.parse_question(q).op == "÷" for q in qs)  # parse_question rejects inexact ÷
        _, qs, _ = _gen(LESSONS["m2-math-two-step-equations"],
                        {"n": 2, "question": "2x + 3 = 11", "error_type": "wrong_operation"}, seed)
        for q in qs:
            e = marking.parse_question(q)
            assert isinstance(e, Equation) and abs(e.C) > 1, q


# ---- API: streak, mastery, celebrate, feed, errors ------------------------------------------
def _answer(pid, n, ans):
    r = client.post(f"/api/practice/{pid}/answer", json={"n": n, "answer": ans})
    assert r.status_code == 200, r.text
    return r.json()


def test_practice_flow_to_mastery():
    client.post("/api/reset")
    # mock worksheet: question 1 comes back as a carrying mistake
    r = client.post("/api/worksheet", data={"student_id": "s01", "lesson_id": "p2-math-add-carry"},
                    files={"photo": ("ws.jpg", b"\xff\xd8\xff" + b"x" * 20000, "image/jpeg")})
    assert r.status_code == 200 and r.json()["items"][0]["error_type"] == "forgot_carry"

    p = client.post("/api/practice", json={"student_id": "s01", "lesson_id": "p2-math-add-carry"}).json()
    assert p["skill"] == "carrying" and len(p["items"]) == 3 and p["intro_home"] is None
    assert p["audio_url"] and client.get(p["audio_url"]).status_code == 200
    assert all(practice.carries(marking.parse_question(i["question"])) for i in p["items"])
    answers = {i["n"]: str(marking.parse_question(i["question"]).answer) for i in p["items"]}

    wrong = _answer(p["id"], 1, str(int(answers[1]) - 10))          # forgot to carry
    assert not wrong["correct"] and wrong["streak"] == 0 and wrong["mood"] == "encouraging"
    assert wrong["explanation_th"] and wrong["audio_url"] and not wrong["mastered"]

    a1 = _answer(p["id"], 1, answers[1])
    a2 = _answer(p["id"], 2, answers[2])
    assert (a1["streak"], a2["streak"]) == (1, 2) and a2["mood"] == "happy" and not a2["done"]
    again = _answer(p["id"], 2, answers[2])                            # repeating a right answer doesn't count
    assert again["streak"] == 2
    a3 = _answer(p["id"], 3, answers[3])
    assert a3["streak"] == 3 and a3["mastered"] and a3["mood"] == "celebrate" and a3["done"]
    assert client.get("/api/box").json()["mood"] == "celebrate"

    dash = client.get("/api/dashboard").json()
    fah = next(s for s in dash["students"] if s["id"] == "s01")
    assert [m["skill"] for m in fah["mastered"]] == ["carrying"]
    entry = dash["feed"][0]
    assert entry["kind"] == "practice" and entry["id"] == p["id"] and "mastered" in entry["summary_en"]

    # a second practice now gets slightly harder ones (still carrying) and mastery stays
    p2 = client.post("/api/practice", json={"student_id": "s01", "lesson_id": "p2-math-add-carry"}).json()
    assert p2["id"] != p["id"] and p2["skill"] == "carrying"


def test_practice_errors():
    client.post("/api/reset")
    assert client.post("/api/practice/p_000000/answer", json={"n": 1, "answer": "3"}).status_code == 404
    p = client.post("/api/practice", json={"student_id": "s01", "lesson_id": "p1-math-add-within-20"}).json()
    assert client.post(f"/api/practice/{p['id']}/answer", json={"n": 9, "answer": "3"}).json()["detail"]["code"] == "bad_item"
    r = client.post("/api/practice", json={"student_id": "s01", "lesson_id": "p4-sci-plant-parts"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "not_maths"
    assert client.post("/api/practice", json={"student_id": "nope", "lesson_id": "p2-math-add-carry"}).status_code == 404


def test_full_marks_celebrate():
    assert marking.feedback(6, 6, [])[2] == "celebrate"
    assert marking.feedback(0, 0, [])[2] != "celebrate"


# ---- D10 briefing ------------------------------------------------------------------------------
DASH = {"students": [
    {"id": "s01", "name": "ฟ้า", "name_en": "Fah", "stuck_on": [{"skill": "carrying", "label_th": "การทด", "label_en": "carrying in addition"}]},
    {"id": "s02", "name": "ต้น", "name_en": "Ton", "stuck_on": [{"skill": "carrying", "label_th": "การทด", "label_en": "carrying in addition"}]},
    {"id": "s03", "name": "มิว", "name_en": "Mew", "stuck_on": []},
    {"id": "s04", "name": "บีม", "name_en": "Beam", "stuck_on": []},
], "feed": [{"student_name": "มิว", "needs_teacher": True}]}


def test_briefing_template_from_facts():
    b = briefing.build(DASH, use_llm=False)
    assert b["source"] == "template" and b["questions_waiting"] == 1
    assert b["groups"][0]["students"] == ["s01", "s02"] and b["groups"][0]["suggestion_en"]
    assert "Fah" in b["text_en"] and "Ton" in b["text_en"] and "ฟ้า" in b["text_th"]
    f = briefing.facts(DASH)
    assert briefing.check(b["text_th"], b["text_en"], f)  # the template always passes its own check


@pytest.mark.parametrize("text_th, text_en", [
    ("ฟ้าและต้นยังติดเรื่องการทด", "Fah, Ton and Somchai are stuck on carrying."),       # invented name
    ("ฟ้าและต้นยังติดเรื่องการทด", "Fah and Ton got 7 wrong."),                           # invented number
    ("ฟ้า ต้น และบีมยังติดเรื่องการทด", "Fah and Ton are stuck on carrying."),             # Beam isn't in the facts
    ("Fah and Ton are stuck on carrying", "Fah and Ton are stuck on carrying."),           # not Thai
    ("ฟ้าและต้นยังติดเรื่องการทด", "Beam and Ton are stuck on carrying."),                # Beam isn't in the facts
])
def test_briefing_check_rejects_made_up_facts(text_th, text_en):
    assert not briefing.check(text_th, text_en, briefing.facts(DASH))


def test_briefing_check_accepts_a_faithful_note():
    assert briefing.check("ฟ้าและต้นยังติดเรื่องการทด ลองจับกลุ่ม 10 นาที มีคำถาม 1 ข้อรอครูอยู่",
                          "Good morning! Fah and Ton are both stuck on carrying. Try a 10-minute group. "
                          "One question is waiting for you.", briefing.facts(DASH))


def test_briefing_endpoint_mock():
    client.post("/api/reset")
    b = client.get("/api/briefing").json()
    assert b["source"] == "template" and b["groups"] == [] and b["questions_waiting"] == 0 and b["text_th"]


def test_mastered_skill_is_not_stuck_and_a_new_mistake_unmasters_it():
    from backend.app import store
    sid = "s02"
    lesson = store.lessons["p2-math-add-carry"]
    result = {"items": [{"n": 1, "question": "27 + 15", "correct": False, "error_type": "forgot_carry"}],
              "score": 4, "total": 5}
    store.record_worksheet("w_aaaaaa", store.students[sid], lesson, result)
    store.mastered[sid].add("carrying")
    ton = next(x for x in store.dashboard()["students"] if x["id"] == sid)
    assert [m["skill"] for m in ton["mastered"]] == ["carrying"] and ton["stuck_on"] == []
    store.record_worksheet("w_bbbbbb", store.students[sid], lesson, result)
    ton = next(x for x in store.dashboard()["students"] if x["id"] == sid)
    assert ton["mastered"] == [] and [s["skill"] for s in ton["stuck_on"]] == ["carrying"]

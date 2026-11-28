"""D13 elephant coding game: puzzles, the simulator, hints, limits, and the endpoints (mock mode)."""
import copy
import itertools
import os

import pytest

os.environ.setdefault("KC_MOCK", "1")
os.environ.setdefault("KC_MOCK_DELAY", "0")
os.environ.setdefault("KC_DISPLAY", "0")

from fastapi.testclient import TestClient  # noqa: E402

from backend import coding  # noqa: E402
from backend.app import app, store  # noqa: E402

PUZZLES = coding.load()
client = TestClient(app)


def setup_function():
    store.reset()


def brute_force_best(p, limit=9):
    """Fewest moves by trying every program of plain moves, shortest first."""
    for n in range(1, limit + 1):
        for prog in itertools.product("UDLR", repeat=n):
            r = coding.run(p, list(prog))
            if r["success"] and r["moves"] == n:
                return n
    return None


# ---- puzzles ---------------------------------------------------------------------------------
def test_ten_puzzles_in_a_ramp_all_solvable():
    levels = [p["level"] for p in PUZZLES.values()]
    assert len(PUZZLES) == 10 and levels == sorted(levels)
    assert {p["concept"] for p in PUZZLES.values()} == {"sequence", "debug", "loop"}
    for p in PUZZLES.values():
        assert p["best"] >= 1 and p["width"] <= 7 and p["height"] <= 5
        assert p["title_th"] and p["title_en"] and p["story_th"] and p["story_en"]


@pytest.mark.parametrize("pid", [pid for pid, p in PUZZLES.items() if p["best"] <= 7])
def test_best_matches_brute_force(pid):
    p = PUZZLES[pid]
    assert brute_force_best(p, limit=p["best"]) == p["best"]


def test_debug_starters_fail_and_loop_puzzles_allow_loops():
    for p in PUZZLES.values():
        if p["concept"] == "debug":
            assert p["starter"] and not coding.run(p, p["starter"])["success"]
        else:
            assert p["starter"] is None
        assert p["allow_loops"] == (p["concept"] == "loop")


@pytest.mark.parametrize("change, message", [
    ({"start": [2, 3]}, "not on a tree"),            # start on the tree
    ({"goal": [9, 0]}, "not on a tree"),             # goal off the grid
    ({"trees": [[1, 3], [1, 2], [1, 1], [1, 0]]}, "can't be reached"),  # a wall
    ({"starter": ["R", "U", "R", "R", "D", "R"]}, "already works"),     # the bug is fixed
    ({"width": 8}, "at most"),
])
def test_broken_puzzles_are_refused(change, message):
    p = copy.deepcopy(PUZZLES["c06"])
    p.update(change)
    with pytest.raises(ValueError, match=message):
        coding.check(p)


# ---- the simulator -------------------------------------------------------------------------
def test_tree_edge_short_with_the_right_step_and_hint():
    p = PUZZLES["c06"]  # 5x4, start (0,3), goal (4,3), tree (2,3)
    r = coding.run(p, ["R", "R"])
    assert r["fail"] == {"step": 2, "reason": "tree", "item": 1} and r["path"] == [[0, 3], [1, 3]]
    assert "ก้าวที่ 2" in r["hint_th"] and "step 2" in r["hint_en"] and "up" in r["hint_en"]
    r = coding.run(p, ["D"])
    assert r["fail"]["reason"] == "edge" and r["fail"]["step"] == 1 and r["path"] == [[0, 3]]
    r = coding.run(p, ["U", "R"])
    assert r["fail"] == {"step": 3, "reason": "short", "item": None}
    assert "3 right" in r["hint_en"] and "1 down" in r["hint_en"]


def test_success_stars_and_stopping_at_the_bananas():
    p = PUZZLES["c06"]  # best 6
    r = coding.run(p, ["R", "U", "R", "R", "D", "R"])
    assert r["success"] and r["stars"] == 3 and r["moves"] == 6 and r["path"][-1] == [4, 3]
    r = coding.run(p, ["U", "R", "R", "R", "D", "R"])  # also 6
    assert r["stars"] == 3
    r = coding.run(p, ["U", "U", "R", "R", "R", "D", "D", "R"])  # 8 = best + 2
    assert r["success"] and r["stars"] == 2
    r = coding.run(p, ["U", "U", "U", "R", "R", "R", "R", "D", "D", "D"])  # 10
    assert r["success"] and r["stars"] == 1
    r = coding.run(p, ["R", "U", "R", "R", "D", "R", "L", "L"])  # extra moves after the bananas are ignored
    assert r["success"] and r["moves"] == 6


def test_loops_expand_and_solve():
    assert coding.run(PUZZLES["c08"], [{"repeat": 6, "do": ["R"]}])["stars"] == 3
    assert coding.run(PUZZLES["c09"], [{"repeat": 4, "do": ["U"]}, {"repeat": 6, "do": ["R"]}])["stars"] == 3
    r = coding.run(PUZZLES["c10"], [{"repeat": 4, "do": ["R", "U"]}])
    assert r["success"] and r["moves"] == 8 and r["stars"] == 3
    # 7x3 grid from (0,1): R, RRR, then DD; the second D (move 6, from block 2) leaves the grid
    r = coding.run(PUZZLES["c08"], ["R", {"repeat": 3, "do": ["R"]}, {"repeat": 2, "do": ["D"]}])
    assert r["fail"] == {"step": 6, "reason": "edge", "item": 2} and r["path"][-1] == [4, 2]


def test_too_long_is_a_run_not_an_error():
    r = coding.run(PUZZLES["c08"], [{"repeat": 9, "do": ["U", "D"] * 4}])  # 72 moves, never arrives
    assert r["fail"] == {"step": 61, "reason": "too_long", "item": 0}
    assert "repeat block" in r["hint_en"]


@pytest.mark.parametrize("pid, program", [
    ("c01", ["R", "X"]),                                   # unknown move
    ("c01", [{"repeat": 4, "do": ["R"]}]),                 # loops not allowed here
    ("c08", [{"repeat": 2, "do": [{"repeat": 2, "do": ["R"]}]}]),  # nested
    ("c08", [{"repeat": 1, "do": ["R"]}]),                 # repeat once
    ("c08", [{"repeat": 10, "do": ["R"]}]),                # repeat 10 times
    ("c08", ["R"] * 31),                                    # too many blocks
    ("c08", []),                                            # empty
    ("c08", [5]),                                           # not a move
])
def test_bad_programs(pid, program):
    with pytest.raises(coding.BadProgram):
        coding.run(PUZZLES[pid], program)


# ---- endpoints -------------------------------------------------------------------------------
def test_puzzles_endpoint():
    ps = client.get("/api/coding/puzzles").json()
    assert [p["id"] for p in ps] == [f"c{i:02d}" for i in range(1, 11)]
    c06 = next(p for p in ps if p["id"] == "c06")
    assert c06["best"] == 6 and c06["starter"] and c06["start"] == [0, 3] and c06["trees"] == [[2, 3]]


def test_run_endpoint_solve_feed_dashboard_and_box():
    body = {"student_id": "s01", "puzzle_id": "c06", "program": ["R", "U", "R", "R", "D", "R"]}
    r = client.post("/api/coding/run", json=body).json()
    assert r["success"] and r["stars"] == 3 and r["mood"] == "celebrate" and r["id"].startswith("k_")
    assert r["audio_url"] == f"/audio/{r['id']}.wav"
    assert client.get(r["audio_url"]).status_code == 200
    client.post("/api/coding/run", json=body)  # solving the same puzzle again doesn't count twice
    dash = client.get("/api/dashboard").json()
    fah = next(s for s in dash["students"] if s["id"] == "s01")
    assert fah["coding_solved"] == 1
    assert dash["feed"][0]["kind"] == "coding" and "Fix it" in dash["feed"][0]["summary_en"]
    box = client.get("/api/box").json()
    assert box["line1"] == "ช้างหาทาง" and box["line2"] == "⭐⭐⭐" and "coding" not in box
    assert store.box()["coding"]["path"][-1] == [4, 3]  # the screen animates this


def test_run_endpoint_failure_and_errors():
    r = client.post("/api/coding/run", json={"student_id": "s01", "puzzle_id": "c07",
                                             "program": PUZZLES["c07"]["starter"]}).json()
    assert not r["success"] and r["fail"]["reason"] == "tree" and r["mood"] == "encouraging"
    fah = next(s for s in client.get("/api/dashboard").json()["students"] if s["id"] == "s01")
    assert fah["coding_solved"] == 0
    e = client.post("/api/coding/run", json={"student_id": "s01", "puzzle_id": "nope", "program": ["R"]})
    assert e.status_code == 404 and e.json()["detail"]["code"] == "puzzle_not_found"
    e = client.post("/api/coding/run", json={"student_id": "s01", "puzzle_id": "c01", "program": ["Q"]})
    assert e.status_code == 400 and e.json()["detail"]["code"] == "bad_program"
    e = client.post("/api/coding/run", json={"student_id": "nobody", "puzzle_id": "c01", "program": ["R"]})
    assert e.status_code == 404

"""Play a realistic morning in a multi-grade class through the box's real API, for the demo.

Everything the dashboard and briefing then show comes from real requests: worksheets answered in
the app with typical mistakes (D14), questions (lesson, off-topic -> Wikipedia, one only the teacher
can answer), a child practising carrying to mastery (D9), and coding levels (D13).

    python tools/seed_demo.py                      # the box over USB: http://192.168.55.1:8000
    python tools/seed_demo.py --base http://localhost:8000 --no-reset
    python tools/seed_demo.py --teacher-key KEY    # if KC_TEACHER_KEY is set on the box
"""
import argparse
import collections
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import content, marking  # noqa: E402  (answer keys only; no model, no server)

LESSONS = content.load_lessons()


def call(base, method, path, body=None, key=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json"})
    if key:
        req.add_header("X-Teacher-Key", key)
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def right(item):
    if item.get("type") == "choice":
        return item["answer"]
    return str(marking.parse_question(item["question"]).answer)


def mistake(item):
    """A typical wrong answer for this item (what a child really writes)."""
    if item.get("type") == "choice":
        keys = [o["key"] for o in item["options"]]
        return keys[(keys.index(item["answer"]) + 1) % len(keys)]
    p = marking.parse_question(item["question"])
    c = p.answer
    if isinstance(p, marking.Equation) or getattr(p, "a", 0) < 0 or getattr(p, "b", 0) < 0 or c < 0:
        return str(-c) if c else "1"          # sign slip
    if p.op == "+":
        return str(c - 10)                    # forgot to carry
    if p.op == "-":
        return str(c + 10)                    # forgot to borrow
    if p.op == "×":
        return str(c + p.a)                   # one group too many
    return str(c + 2)                         # ÷


def worksheet(base, sid, lid, wrong=(), blank=()):
    items = LESSONS[lid]["worksheet"]["items"]
    answers = {str(i["n"]): (None if i["n"] in blank else mistake(i) if i["n"] in wrong else right(i)) for i in items}
    r = call(base, "POST", "/api/worksheet/answers", {"student_id": sid, "lesson_id": lid, "answers": answers})
    print(f"  worksheet {sid} {lid}: {r['score']}/{r['total']}  {[i['error_type'] for i in r['items'] if not i['correct']]}")


def ask(base, sid, lid, q):
    t = time.time()
    r = call(base, "POST", "/api/ask", {"student_id": sid, "lesson_id": lid, "question": q})
    print(f"  ask {sid}: {q} -> {r.get('source')} {r.get('source_title') or ''} ({time.time() - t:.1f}s)")


def practise_to_mastery(base, sid, lid):
    p = call(base, "POST", "/api/practice", {"student_id": sid, "lesson_id": lid})
    for it in p["items"]:
        r = call(base, "POST", f"/api/practice/{p['id']}/answer",
                 {"n": it["n"], "answer": str(marking.parse_question(it["question"]).answer)})
    print(f"  practice {sid} {p['skill']}: streak {r['streak']}, mastered {r['mastered']}")


def solve(puzzle):
    """Fewest-moves route by BFS (the program a careful child would write)."""
    W, H = puzzle["width"], puzzle["height"]
    trees = {tuple(t) for t in puzzle["trees"]}
    start, goal = tuple(puzzle["start"]), tuple(puzzle["goal"])
    q, seen = collections.deque([(start, [])]), {start}
    while q:
        (x, y), path = q.popleft()
        if (x, y) == goal:
            return path
        for m, (dx, dy) in (("U", (0, -1)), ("D", (0, 1)), ("L", (-1, 0)), ("R", (1, 0))):
            n = (x + dx, y + dy)
            if 0 <= n[0] < W and 0 <= n[1] < H and n not in trees and n not in seen:
                seen.add(n)
                q.append((n, path + [m]))
    return []


def code(base, sid, puzzle, first_try=None):
    if first_try:
        r = call(base, "POST", "/api/coding/run", {"student_id": sid, "puzzle_id": puzzle["id"], "program": first_try})
        print(f"  coding {sid} {puzzle['id']} first try: {r['success']} {r['fail']}")
        time.sleep(1.5)
    r = call(base, "POST", "/api/coding/run", {"student_id": sid, "puzzle_id": puzzle["id"], "program": solve(puzzle)})
    print(f"  coding {sid} {puzzle['id']}: solved {r['success']} in {r['moves']} moves, {r['stars']} stars")
    time.sleep(1.5)  # let the box's screen play the walk


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://192.168.55.1:8000")
    ap.add_argument("--teacher-key", default=None)
    ap.add_argument("--no-reset", action="store_true")
    a = ap.parse_args()
    b = a.base.rstrip("/")
    if not a.no_reset:
        call(b, "POST", "/api/reset", key=a.teacher_key)
        print("reset")
    puzzles = {p["id"]: p for p in call(b, "GET", "/api/coding/puzzles")}
    level = {p["level"]: p for p in puzzles.values()}

    print("ป.1 / ป.2: adding")
    worksheet(b, "s07", "p1-math-add-within-20")                       # Nam: all right
    worksheet(b, "s01", "p2-math-add-carry", wrong={1, 3})             # Fah: forgot to carry twice
    worksheet(b, "s03", "p2-math-add-carry", wrong={1}, blank={4})     # Mew
    worksheet(b, "s02", "p2-math-add-carry", wrong={2})                # Ton
    ask(b, "s03", "p2-math-add-carry", "ทำไมต้องทด")
    ask(b, "s08", "p1-math-add-within-20", "พรุ่งนี้ครูให้การบ้านไหม")      # only the teacher knows
    practise_to_mastery(b, "s02", "p2-math-add-carry")                 # Ton masters carrying

    print("ป.3 – ป.5")
    worksheet(b, "s09", "p3-math-3digit-add-sub", wrong={2})           # Baitoey: forgot to borrow
    worksheet(b, "s04", "p4-math-times-tables", wrong={2, 4})          # Beam: times tables
    worksheet(b, "s05", "p4-sci-plant-parts", wrong={3})               # Praew: multiple choice, tapped
    worksheet(b, "s06", "p5-math-long-division", wrong={5})            # Oat
    ask(b, "s04", None, "ภูเขาไฟเกิดจากอะไร")                            # Beam asks anything -> Wikipedia
    ask(b, "s05", "p4-sci-plant-parts", "รากมีหน้าที่อะไร")

    print("ม.1 / ม.2")
    worksheet(b, "s14", "m1-math-negative-numbers", wrong={1, 3})      # Baikhao: sign slips
    worksheet(b, "s16", "m2-math-two-step-equations", wrong={2})       # Chompoo

    print("coding (วิทยาการคำนวณ)")
    code(b, "s03", level[1])
    code(b, "s03", level[2])
    code(b, "s10", level[3], first_try=["R", "R", "R", "R"])           # Kla walks into a tree, then fixes it
    code(b, "s06", level[6])                                           # Oat fixes the debug level

    d = call(b, "GET", "/api/dashboard")
    stuck = {s["name_en"]: [k["skill"] for k in s["stuck_on"]] for s in d["students"] if s["stuck_on"]}
    print(f"\ndashboard: {len(d['feed'])} feed entries; stuck: {stuck}")
    print("mastered:", {s["name_en"]: [k["skill"] for k in s["mastered"]] for s in d["students"] if s["mastered"]})
    print("waiting for the teacher:", sum(f["needs_teacher"] for f in d["feed"]))


if __name__ == "__main__":
    main()

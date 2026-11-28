"""Elephant coding game (API.md D13): computing science (วิทยาการคำนวณ) on the box.

The child plans moves (U/D/L/R, and on loop puzzles {"repeat": n, "do": [...]} blocks) that walk the
elephant to the bananas around the trees. Code simulates the route and says exactly where it went
wrong; no model is involved, so it is always right and behaves the same in the mock.

The elephant stops as soon as it reaches the bananas (later moves are ignored). Malformed programs
(unknown move, a loop where loops aren't allowed, a nested loop, repeat outside 2-9, more than 30
items) are a 400 bad_program; a well-formed program that expands to more than 60 moves without
finishing first is a normal run with fail.reason "too_long".
"""
import json
from collections import deque
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
PUZZLES = ROOT / "content" / "coding" / "puzzles.json"
MOVES = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}
MAX_ITEMS, MAX_MOVES, MAX_W, MAX_H = 30, 60, 7, 5
CONCEPTS = ("sequence", "debug", "loop")
DIR_TH = {"U": "ขึ้นข้างบน", "D": "ลงข้างล่าง", "L": "ไปทางซ้าย", "R": "ไปทางขวา"}
DIR_EN = {"U": "up", "D": "down", "L": "left", "R": "right"}


class BadProgram(ValueError):
    pass


def _trees(p) -> set:
    return {tuple(t) for t in p["trees"]}


def _inside(p, x, y) -> bool:
    return 0 <= x < p["width"] and 0 <= y < p["height"]


def distances(p) -> dict:
    """Fewest moves from every reachable square to the bananas (BFS from the goal)."""
    trees, goal = _trees(p), tuple(p["goal"])
    dist, todo = {goal: 0}, deque([goal])
    while todo:
        x, y = todo.popleft()
        for dx, dy in MOVES.values():
            n = (x + dx, y + dy)
            if _inside(p, *n) and n not in trees and n not in dist:
                dist[n] = dist[(x, y)] + 1
                todo.append(n)
    return dist


def shortest(p) -> Optional[int]:
    return distances(p).get(tuple(p["start"]))


def expand(program, allow_loops: bool) -> list:
    """[(move, index of the program item it came from)] or BadProgram."""
    if not isinstance(program, list) or not program:
        raise BadProgram("the program is empty")
    if len(program) > MAX_ITEMS:
        raise BadProgram(f"at most {MAX_ITEMS} blocks")
    out = []
    for i, tok in enumerate(program):
        if isinstance(tok, str):
            if tok not in MOVES:
                raise BadProgram(f"unknown move {tok!r}")
            out.append((tok, i))
        elif isinstance(tok, dict):
            if not allow_loops:
                raise BadProgram("this puzzle doesn't use repeat blocks")
            n, body = tok.get("repeat"), tok.get("do")
            if set(tok) - {"repeat", "do"}:
                raise BadProgram("a repeat block has only 'repeat' and 'do'")
            if not isinstance(n, int) or isinstance(n, bool) or not 2 <= n <= 9:
                raise BadProgram("repeat 2 to 9 times")
            if not isinstance(body, list) or not body or len(body) > MAX_ITEMS:
                raise BadProgram("a repeat block needs some moves")
            for b in body:
                if not isinstance(b, str):
                    raise BadProgram("repeat blocks can't contain other repeat blocks")
                if b not in MOVES:
                    raise BadProgram(f"unknown move {b!r}")
            out.extend((b, i) for _ in range(n) for b in body)
        else:
            raise BadProgram("each block is a move or a repeat block")
    return out


def _turn_hint(p, x, y, avoid):
    """The best other move from (x, y): free, and closest to the bananas."""
    dist, trees = distances(p), _trees(p)
    options = []
    for m, (dx, dy) in MOVES.items():
        n = (x + dx, y + dy)
        if m != avoid and _inside(p, *n) and n not in trees and n in dist:
            options.append((dist[n], m))
    return min(options)[1] if options else None


def _stars(used: int, best: int) -> int:
    return 3 if used == best else 2 if used <= best + 2 else 1


def run(p: dict, program) -> dict:
    """Simulate a program on puzzle p. Raises BadProgram for malformed programs."""
    moves = expand(program, p["allow_loops"])
    trees, goal, best = _trees(p), tuple(p["goal"]), p["best"]
    x, y = p["start"]
    path = [[x, y]]
    fail = None
    for k, (m, item) in enumerate(moves[:MAX_MOVES], start=1):
        dx, dy = MOVES[m]
        nx, ny = x + dx, y + dy
        if not _inside(p, nx, ny):
            fail = {"step": k, "reason": "edge", "item": item, "move": m, "at": (x, y)}
            break
        if (nx, ny) in trees:
            fail = {"step": k, "reason": "tree", "item": item, "move": m, "at": (x, y)}
            break
        x, y = nx, ny
        path.append([x, y])
        if (x, y) == goal:
            stars = _stars(k, best)
            th, en = success_hint(stars, best)
            return {"success": True, "moves": k, "path": path, "fail": None, "stars": stars,
                    "hint_th": th, "hint_en": en}
    if fail is None:
        if len(moves) > MAX_MOVES:
            fail = {"step": MAX_MOVES + 1, "reason": "too_long", "item": moves[MAX_MOVES][1]}
        else:
            fail = {"step": len(moves) + 1, "reason": "short", "item": None}
    th, en = fail_hint(p, fail, (x, y))
    public = {k: fail[k] for k in ("step", "reason", "item")}
    return {"success": False, "moves": len(path) - 1, "path": path, "fail": public, "stars": 0,
            "hint_th": th, "hint_en": en}


def success_hint(stars: int, best: int):
    if stars == 3:
        return ("เก่งมาก! ช้างได้กินกล้วยแล้ว ใช้ก้าวน้อยที่สุดเลย",
                "Brilliant! The elephant got the bananas in the fewest moves.")
    if stars == 2:
        return (f"เก่งมาก! ช้างได้กินกล้วยแล้ว ลองใช้แค่ {best} ก้าวดูไหม",
                f"Well done, the elephant got the bananas! Can you do it in {best} moves?")
    return (f"ช้างได้กินกล้วยแล้ว! ทางที่สั้นที่สุดใช้แค่ {best} ก้าวนะ",
            f"You did it! The shortest way takes only {best} moves.")


def fail_hint(p: dict, fail: dict, end):
    k, reason = fail["step"], fail["reason"]
    if reason in ("tree", "edge"):
        alt = _turn_hint(p, *fail["at"], avoid=fail["move"])
        what_th = "ช้างชนต้นไม้" if reason == "tree" else "ช้างจะเดินตกขอบแผนที่"
        what_en = "the elephant walked into a tree" if reason == "tree" else "the elephant would walk off the map"
        if alt is None:
            return f"ก้าวที่ {k} {what_th} ลองหาทางอื่นดูนะ", f"At step {k} {what_en}. Try another way."
        when_th, when_en = ("ก่อน", "first") if reason == "tree" else ("แทน", "instead")
        return (f"ก้าวที่ {k} {what_th} ลอง{DIR_TH[alt]}{when_th}นะ",
                f"At step {k} {what_en}. Try going {DIR_EN[alt]} {when_en}.")
    if reason == "too_long":
        loops_th = " หรือใช้บล็อกทำซ้ำ" if p["allow_loops"] else ""
        loops_en = " or a repeat block" if p["allow_loops"] else ""
        return (f"โปรแกรมยาวเกินไป ลองใช้ก้าวให้น้อยลง{loops_th}นะ",
                f"That's too many steps. Try fewer steps{loops_en}.")
    gx, gy = p["goal"]
    dx, dy = gx - end[0], gy - end[1]
    parts_th, parts_en = [], []
    if dx:
        parts_th.append(f"{'ไปทางขวา' if dx > 0 else 'ไปทางซ้าย'}อีก {abs(dx)} ช่อง")
        parts_en.append(f"{abs(dx)} {'right' if dx > 0 else 'left'}")
    if dy:
        parts_th.append(f"{'ลงข้างล่าง' if dy > 0 else 'ขึ้นข้างบน'}อีก {abs(dy)} ช่อง")
        parts_en.append(f"{abs(dy)} {'down' if dy > 0 else 'up'}")
    return (f"ช้างหยุดก่อนถึงกล้วย ยังต้อง{' และ'.join(parts_th)}นะ",
            f"The elephant stopped before the bananas. It still needs to go {' and '.join(parts_en)}.")


def check(p: dict):
    """Raise ValueError if a puzzle is broken; otherwise fill in p["best"]."""
    where = f"puzzle {p.get('id')!r}"
    for f in ("id", "level", "concept", "title_th", "title_en", "story_th", "story_en", "width", "height",
              "start", "goal", "trees", "allow_loops"):
        if f not in p:
            raise ValueError(f"{where}: missing {f}")
    if p["concept"] not in CONCEPTS:
        raise ValueError(f"{where}: concept must be one of {CONCEPTS}")
    if not (1 <= p["width"] <= MAX_W and 1 <= p["height"] <= MAX_H):
        raise ValueError(f"{where}: grid must be at most {MAX_W}x{MAX_H}")
    trees = _trees(p)
    if not all(_inside(p, *t) for t in trees):
        raise ValueError(f"{where}: a tree is off the grid")
    for name in ("start", "goal"):
        if not _inside(p, *p[name]) or tuple(p[name]) in trees:
            raise ValueError(f"{where}: {name} must be on the grid and not on a tree")
    if tuple(p["start"]) == tuple(p["goal"]):
        raise ValueError(f"{where}: start and goal are the same square")
    best = shortest(p)
    if best is None:
        raise ValueError(f"{where}: the bananas can't be reached")
    p["best"] = best
    starter = p.get("starter")
    if p["concept"] == "debug":
        if not starter:
            raise ValueError(f"{where}: a debug puzzle needs a starter program")
        if run(p, starter)["success"]:
            raise ValueError(f"{where}: the starter program already works, so there's no bug to fix")
    elif starter:
        raise ValueError(f"{where}: only debug puzzles have a starter")


def load(path: Path = PUZZLES) -> dict:
    """{id: puzzle} sorted by level, each checked and with "best" computed. Raises on any problem."""
    puzzles = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for p in sorted(puzzles, key=lambda p: p["level"]):
        if p.get("id") in out:
            raise ValueError(f"duplicate puzzle id {p['id']!r}")
        p.setdefault("starter", None)
        check(p)
        out[p["id"]] = p
    return out


def public(p: dict) -> dict:
    keys = ("id", "level", "concept", "title_th", "title_en", "story_th", "story_en", "width", "height",
            "start", "goal", "trees", "starter", "allow_loops", "best")
    return {k: p.get(k) for k in keys}

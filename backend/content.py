"""Loads lesson packs and the class roster from content/ (format: API.md §4–5)."""
import json
from pathlib import Path

from . import marking

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"


def load_students() -> dict:
    students = json.loads((CONTENT / "students.json").read_text(encoding="utf-8"))
    return {s["id"]: s for s in students}


def load_lessons() -> dict:
    lessons = {}
    for path in sorted((CONTENT / "lessons").glob("*.json")):
        lesson = json.loads(path.read_text(encoding="utf-8"))
        if lesson["id"] != path.stem:
            raise ValueError(f"{path.name}: id {lesson['id']!r} must match the file name")
        skills = {s["id"] for s in lesson.get("skills", [])}
        ws = lesson.get("worksheet")
        for item in (ws or {}).get("items", []):
            p = marking.parse_question(item["question"])
            if p is None:
                raise ValueError(f"{path.name}: can't parse question {item['question']!r}")
            if str(p.answer) != str(item["answer"]).strip():
                raise ValueError(f"{path.name}: {item['question']} = {p.answer}, not {item['answer']}")
            if item.get("skill") not in skills:
                raise ValueError(f"{path.name}: item {item['n']} skill {item.get('skill')!r} not in skills")
        lessons[lesson["id"]] = lesson
    return lessons


def public_lesson(lesson: dict) -> dict:
    """The lesson as the kids' app sees it: no answers."""
    ws = lesson.get("worksheet")
    return {
        **{k: lesson[k] for k in ("id", "grade", "subject", "title_th", "title_en", "text_th", "text_en")},
        "suggested_questions": lesson.get("suggested_questions", []),
        "worksheet": None if not ws else {
            "id": ws["id"], "title_th": ws["title_th"], "title_en": ws["title_en"],
            "items": [{"n": i["n"], "question": i["question"]} for i in ws["items"]],
        },
    }

"""Loads lesson packs and the class roster from content/ (format: API.md §4–5)."""
import json
from pathlib import Path

from . import marking

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"


def load_students() -> dict:
    students = json.loads((CONTENT / "students.json").read_text(encoding="utf-8"))
    return {s["id"]: {"home_lang": "th", **s} for s in students}  # D8: home_lang defaults to Thai


def load_lessons() -> dict:
    lessons = {}
    for path in sorted((CONTENT / "lessons").glob("*.json")):
        lesson = json.loads(path.read_text(encoding="utf-8"))
        if lesson["id"] != path.stem:
            raise ValueError(f"{path.name}: id {lesson['id']!r} must match the file name")
        skills = {s["id"] for s in lesson.get("skills", [])}
        ws = lesson.get("worksheet")
        for item in (ws or {}).get("items", []):
            if item.get("skill") not in skills:
                raise ValueError(f"{path.name}: item {item['n']} skill {item.get('skill')!r} not in skills")
            if item.get("type", "math") == "choice":
                check_choice(path.name, lesson, item)
                continue
            p = marking.parse_question(item["question"])
            if p is None:
                raise ValueError(f"{path.name}: can't parse question {item['question']!r}")
            if str(p.answer) != str(item["answer"]).strip():
                raise ValueError(f"{path.name}: {item['question']} = {p.answer}, not {item['answer']}")
        lessons[lesson["id"]] = lesson
    return lessons


def check_choice(name: str, lesson: dict, item: dict):
    """A multiple-choice item (D6): 2-4 options keyed ก ข ค ง in order, the answer one of them,
    and evidence sentences copied word for word from the lesson text."""
    where = f"{name}: item {item['n']}"
    keys = [o.get("key") for o in item.get("options", [])]
    if not 2 <= len(keys) <= 4 or keys != marking.CHOICE_KEYS[:len(keys)]:
        raise ValueError(f"{where}: needs 2-4 options keyed {' '.join(marking.CHOICE_KEYS)} in order")
    if item.get("answer") not in keys:
        raise ValueError(f"{where}: answer {item.get('answer')!r} is not one of the option keys {keys}")
    if not (item.get("question_th") and item.get("question_en")):
        raise ValueError(f"{where}: needs question_th and question_en")
    if not all(o.get("th") and o.get("en") for o in item["options"]):
        raise ValueError(f"{where}: every option needs th and en")
    for lang in ("th", "en"):
        ev = item.get(f"evidence_{lang}")
        if not ev or ev not in lesson[f"text_{lang}"]:
            raise ValueError(f"{where}: evidence_{lang} must be copied word for word from text_{lang}")


def public_item(i: dict) -> dict:
    if i.get("type") == "choice":
        return {"n": i["n"], "type": "choice", "question": i["question_th"], "question_th": i["question_th"],
                "question_en": i["question_en"], "options": i["options"]}
    return {"n": i["n"], "question": i["question"]}


def public_lesson(lesson: dict) -> dict:
    """The lesson as the kids' app sees it: no answers."""
    ws = lesson.get("worksheet")
    return {
        **{k: lesson[k] for k in ("id", "grade", "subject", "title_th", "title_en", "text_th", "text_en")},
        "suggested_questions": lesson.get("suggested_questions", []),
        "worksheet": None if not ws else {
            "id": ws["id"], "title_th": ws["title_th"], "title_en": ws["title_en"],
            "items": [public_item(i) for i in ws["items"]],
        },
    }

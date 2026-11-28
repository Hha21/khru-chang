"""Answer a child's question from the lesson text only (POST /api/ask)."""
import unicodedata

from . import llm
from .store import grade_th

SCHEMA = {
    "type": "object",
    "properties": {
        "in_scope": {"type": "boolean"},
        "answer_th": {"type": "string"},
        "answer_en": {"type": "string"},
    },
    "required": ["in_scope", "answer_th", "answer_en"],
}

ASK_TEACHER = {
    "answer_th": "คำถามนี้ดีมาก แต่ไม่ได้อยู่ในบทเรียนวันนี้ ลองถามครูนะ",
    "answer_en": "That's a great question, but it isn't in today's lesson. Try asking your teacher!",
}


def system_prompt(lesson: dict) -> str:
    age = lesson["grade"] + 6
    return (
        "You are Khru Chang (ครูช้าง), a kind elephant teaching assistant in a small Thai school. "
        f"You are helping a {age}-year-old child in grade {lesson['grade']} ({grade_th(lesson['grade'])}).\n"
        "Rules:\n"
        "- Answer ONLY with facts from the lesson text below. Do not add anything that is not in it.\n"
        "- If the lesson text does not answer the question, set in_scope to false.\n"
        "- answer_th: simple, warm Thai for a young child, at most 2 short sentences, Thai script only.\n"
        "- answer_en: an English translation of answer_th.\n\n"
        f"Lesson: {lesson['title_th']}\n{lesson['text_th']}"
    )


def thai_ratio(text: str) -> float:
    letters = [c for c in text if unicodedata.category(c)[0] in "LM"]
    thai = [c for c in letters if 0x0E00 <= ord(c) <= 0x0E7F]
    return len(thai) / max(1, len(letters))


def answer(lesson: dict, question: str) -> dict:
    out, _ = llm.chat_json([{"role": "system", "content": system_prompt(lesson)},
                            {"role": "user", "content": question}],
                           SCHEMA, temperature=0.2, num_predict=300)
    if not out.get("in_scope") or not out.get("answer_th", "").strip():
        return {"in_scope": False, **ASK_TEACHER, "mood": "encouraging"}
    if thai_ratio(out["answer_th"]) < 0.8:  # wrong script or mixed languages: don't say it
        return {"in_scope": False, **ASK_TEACHER, "mood": "encouraging"}
    return {"in_scope": True, "answer_th": out["answer_th"].strip(),
            "answer_en": out.get("answer_en", "").strip(), "mood": "happy"}

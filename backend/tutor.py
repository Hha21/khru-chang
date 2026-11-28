"""Answer a child's question from the lesson text only (POST /api/ask)."""
import re
import unicodedata

from . import encyclopedia, llm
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


# general_knowledge after the keywords (verdict last): questions about this class, the teacher, homework,
# the school or the child's own life go to the teacher, not Wikipedia. Measured 10/10 on the box;
# before this, "พรุ่งนี้ครูให้การบ้านไหม" was answered from the Wikipedia article on homework.
KEYWORDS = {"type": "object", "properties": {"keywords": {"type": "array", "items": {"type": "string"}},
                                             "general_knowledge": {"type": "boolean"}},
            "required": ["keywords", "general_knowledge"]}
# Answer first, verdict last: with "found" first the model commits to "not found" before reading,
# then writes a good grounded answer anyway (measured on "ภูเขาไฟเกิดจากอะไร").
ENCYCLOPEDIA = {
    "type": "object",
    "properties": {"answer_th": {"type": "string"}, "answer_en": {"type": "string"},
                   "article": {"type": "integer"}, "found": {"type": "boolean"}},
    "required": ["answer_th", "answer_en", "article", "found"],
}


def from_lesson(lesson: dict, question: str):
    out, _ = llm.chat_json([{"role": "system", "content": system_prompt(lesson)},
                            {"role": "user", "content": question}],
                           SCHEMA, temperature=0.2, num_predict=300)
    if out.get("in_scope") and out.get("answer_th", "").strip() and thai_ratio(out["answer_th"]) >= 0.8:
        return {"in_scope": True, "answer_th": out["answer_th"].strip(),
                "answer_en": out.get("answer_en", "").strip(), "mood": "happy",
                "source": "lesson", "source_title": None}
    return None


# Topics a young child's question should go to the teacher for, not to the encyclopedia. A short,
# hand-written list checked by code on the question and on every article title found; it is a
# first line, not a complete filter (README "Limits and roadmap").
BLOCKED_TH = ("เพศสัมพันธ์", "ลามก", "โป๊", "ข่มขืน", "ยาเสพติด", "กัญชา", "ยาบ้า", "เหล้า", "บุหรี่",
              "การพนัน", "ฆ่าตัวตาย", "ฆาตกรรม", "อาวุธ", "ปืน", "ศพ")
BLOCKED_EN = re.compile(r"\b(sex\w*|porn\w*|rape|drugs?|cannabis|alcohol|cigarettes?|gambl\w*|suicide|"
                        r"murder\w*|kill\w*|weapons?|guns?|corpses?)\b", re.I)


def blocked(text: str) -> bool:
    return any(w in text for w in BLOCKED_TH) or bool(BLOCKED_EN.search(text))


def from_encyclopedia(question: str, grade: int):
    """Answer from offline Thai Wikipedia (D7), or None. The model only picks search words and
    then answers from the article text code found; it never answers from memory. Questions and
    articles on a blocked topic return None, so the child is sent to the teacher."""
    if not encyclopedia.available() or blocked(question):
        return None
    kw, _ = llm.chat_json([{"role": "user", "content":
                            "A Thai child asked this question:\n" + question + "\n\n"
                            "keywords: 1 to 3 short Thai Wikipedia article titles to look up, main topic first "
                            "(for example, for ช้างกินอะไร give [\"ช้าง\"]). Nouns only.\n"
                            "general_knowledge: true only if an encyclopedia could answer it (the world, nature, "
                            "science, animals, places, history, sport). False if it is about this class, the "
                            "teacher, homework or tests, the school, plans for today or tomorrow, or the child's "
                            "own life, family or feelings: only the teacher can answer those."}],
                          KEYWORDS, temperature=0, num_predict=80)
    if not kw.get("general_knowledge", True):
        return None  # -> "ask your teacher", flagged on the dashboard
    found = [(t, x) for t, x in encyclopedia.search(kw.get("keywords", [])[:3]) if not blocked(t)]
    if not found:
        return None
    docs = "\n\n".join(f"[{i}] {title}\n{text}" for i, (title, text) in enumerate(found))
    out, _ = llm.chat_json([{"role": "system", "content":
                             "You are Khru Chang (ครูช้าง), a kind elephant helping a "
                             f"{grade + 6}-year-old Thai child. Answer the child's question using ONLY facts "
                             "from the Wikipedia articles below. If the articles say anything that helps answer "
                             "it, even partly, set found to true and explain what they say. Set found to false "
                             "only if they have nothing relevant to the question.\n"
                             "answer_th: simple, warm Thai for a child, at most 3 short sentences. "
                             "answer_en: its English translation. article: the number of the article you used.\n\n"
                             + docs},
                            {"role": "user", "content": question}],
                           ENCYCLOPEDIA, temperature=0.2, num_predict=350)
    if not out.get("found") or thai_ratio(out.get("answer_th", "")) < 0.8 or not out.get("answer_th", "").strip():
        return None
    idx = out.get("article", 0)
    title = found[idx][0] if isinstance(idx, int) and 0 <= idx < len(found) else found[0][0]
    return {"in_scope": False, "answer_th": out["answer_th"].strip(), "answer_en": out.get("answer_en", "").strip(),
            "mood": "happy", "source": "encyclopedia", "source_title": title}


def answer(lesson, question: str, grade: int = 4) -> dict:
    """Lesson first, then offline Wikipedia, then "ask your teacher" (D7). lesson may be None.
    A question on a blocked topic goes straight to the teacher, before the model sees it."""
    if blocked(question):
        return {"in_scope": False, **ASK_TEACHER, "mood": "encouraging", "source": "none", "source_title": None}
    if lesson is not None:
        out = from_lesson(lesson, question)
        if out:
            return out
        grade = lesson["grade"]
    out = from_encyclopedia(question, grade)
    if out:
        return out
    return {"in_scope": False, **ASK_TEACHER, "mood": "encouraging", "source": "none", "source_title": None}

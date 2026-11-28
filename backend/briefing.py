"""The teacher's briefing (API.md D10): a short note for a teacher with several grades in one room.

Facts come from the box's own data (store.dashboard()). The small model only writes the wording;
code checks that every name and number in it is one of the facts, that the Thai is Thai, and
falls back to a template otherwise. Groups (who is stuck on what) are always built by code.
"""
import re
from datetime import datetime, timezone

from . import llm
from .tutor import thai_ratio

# A short classroom activity per kind of skill (template fallback, and a hint for the model).
ACTIVITIES = [
    (("carry",), "จับกลุ่ม 10 นาที ใช้มัดไม้ไอติมมัดละสิบ ฝึกการทด",
     "a 10-minute group with bundles of ten sticks to practise carrying"),
    (("borrow",), "จับกลุ่ม 10 นาที แกะมัดไม้ไอติมมัดละสิบ ฝึกการยืม",
     "a 10-minute group unbundling tens of sticks to practise borrowing"),
    (("add-within",), "จับกลุ่ม 10 นาที นับเพิ่มด้วยเม็ดถั่วหรือฝาขวด",
     "a 10-minute group counting on with beans or bottle tops"),
    (("times", "multiplication"), "เล่นเกมนับเพิ่มทีละเท่า ๆ กันและท่องสูตรคูณด้วยกัน 10 นาที",
     "10 minutes of skip-counting games and times-table chanting"),
    (("division",), "แบ่งเมล็ดถั่วใส่ถ้วยให้เท่า ๆ กัน 10 นาที",
     "10 minutes sharing beans equally into cups"),
    (("integer",), "วาดเส้นจำนวนบนพื้น ให้เด็กเดินไปทางบวกและทางลบ",
     "a number line on the floor to walk forwards and backwards"),
    (("eq",), "ใช้ตาชั่งสองแขนอธิบายว่าสมการต้องสมดุลทั้งสองข้าง",
     "a balance scale to show that both sides of an equation stay equal"),
]
GENERIC = ("จับกลุ่มทบทวนสั้น ๆ 10 นาที", "a short 10-minute review group")

SCHEMA = {
    "type": "object",
    "properties": {
        "text_th": {"type": "string"},
        "text_en": {"type": "string"},
        "groups": {"type": "array", "items": {"type": "object", "properties": {
            "skill": {"type": "string"}, "suggestion_th": {"type": "string"},
            "suggestion_en": {"type": "string"}}, "required": ["skill", "suggestion_th", "suggestion_en"]}},
    },
    "required": ["text_th", "text_en", "groups"],
}
# Capitalised words that aren't children's names.
ALLOWED_CAPS = {"I", "Khru", "Chang", "Thai", "English", "Wikipedia", "OK", "P", "M"}
# Ordinary words a note may start a sentence with. Anything else capitalised is treated as a name.
COMMON_WORDS = set("""a an and also all any as at both but by can could do each every everyone for from
good great hello here how if in is it its let lets maybe more morning most no nobody not of on one or
our perhaps please some still that the their them then there these they this three today together try
two we well what when while who why with would yes you your consider plan group groups start remember
quick quickly short note questions question children kids students teacher teachers dear after before
next first now great as hi""".split())


def activity(skill: str) -> tuple:
    for keys, th, en in ACTIVITIES:
        if any(k in skill for k in keys):
            return th, en
    return GENERIC


def facts(dash: dict) -> dict:
    """Groups of students who share a stuck_on skill, plus the waiting questions."""
    by_skill, labels = {}, {}
    for s in dash["students"]:
        for sk in s.get("stuck_on", []):
            by_skill.setdefault(sk["skill"], []).append(s)
            labels[sk["skill"]] = sk
    groups = []
    for skill, studs in sorted(by_skill.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        th, en = activity(skill)
        groups.append({"skill": skill, "label_th": labels[skill]["label_th"], "label_en": labels[skill]["label_en"],
                       "students": [s["id"] for s in studs],
                       "names_th": [s["name"] for s in studs], "names_en": [s["name_en"] for s in studs],
                       "suggestion_th": th, "suggestion_en": en})
    waiting = [f for f in dash["feed"] if f.get("needs_teacher")]
    en_of = {s["name"]: s["name_en"] for s in dash["students"]}
    return {"groups": groups, "questions_waiting": len(waiting),
            "waiting_names_th": sorted({f["student_name"] for f in waiting}),
            "waiting_names_en": sorted({en_of.get(f["student_name"], "") for f in waiting} - {""}),
            "roster_th": [s["name"] for s in dash["students"]],
            "roster_en": [s["name_en"] for s in dash["students"]]}


def _join(names, sep, last):
    return names[0] if len(names) == 1 else sep.join(names[:-1]) + last + names[-1]


def template(f: dict) -> tuple:
    th, en = [], []
    for g in f["groups"][:3]:
        th.append(f"{_join(g['names_th'], ' ', ' และ')} ยังติดเรื่อง{g['label_th']} ลอง{g['suggestion_th']}")
        en.append(f"{_join(g['names_en'], ', ', ' and ')} {'is' if len(g['names_en']) == 1 else 'are'} "
                  f"stuck on {g['label_en']}: try {g['suggestion_en']}.")
    q = f["questions_waiting"]
    if q:
        th.append(f"มีคำถาม {q} ข้อรอครูตอบอยู่")
        en.append(f"{q} question{'s' if q != 1 else ''} {'is' if q == 1 else 'are'} waiting for you.")
    if not th:
        th, en = ["วันนี้ยังไม่มีใครติดตรงไหน ทุกคนทำได้ดี"], ["Nobody is stuck on anything yet today. Everyone is doing well."]
    return " ".join(th), " ".join(en)


def _numbers(text: str) -> set:
    return set(re.findall(r"\d+", text))


def check(text_th: str, text_en: str, f: dict) -> bool:
    """Every number and name in the note must come from the facts."""
    allowed_nums = {str(f["questions_waiting"])} | {str(len(g["students"])) for g in f["groups"]}
    allowed_nums |= {"10"}  # the ten-minute activities and bundles of ten
    if not (_numbers(text_th) | _numbers(text_en)) <= allowed_nums:
        return False
    if thai_ratio(text_th) < 0.8:
        return False
    in_facts_th = {n for g in f["groups"] for n in g["names_th"]} | set(f["waiting_names_th"])
    in_facts_en = {n for g in f["groups"] for n in g["names_en"]} | set(f.get("waiting_names_en", []))
    roster_en = set(f["roster_en"])
    # a roster child who isn't in the facts must not be mentioned (in Thai or English)
    for name in f["roster_th"]:
        if name not in in_facts_th and name in text_th:
            return False
    # every capitalised English word must be a name from the facts or an ordinary English word
    # (an invented name, or a real child who isn't in the facts, fails; the template is used instead)
    for w in re.findall(r"\b[A-Z][a-z]*\b", text_en):
        if w in in_facts_en or w in ALLOWED_CAPS:
            continue
        if w in roster_en or w.lower() not in COMMON_WORDS:
            return False
    return True


def build(dash: dict, use_llm: bool) -> dict:
    f = facts(dash)
    groups = [{k: g[k] for k in ("skill", "label_th", "label_en", "students", "suggestion_th", "suggestion_en")}
              for g in f["groups"]]
    text_th, text_en = template(f)
    source = "template"
    if use_llm and (f["groups"] or f["questions_waiting"]):
        try:
            out = _ask_llm(f)
            if check(out["text_th"], out["text_en"], f):
                text_th, text_en, source = out["text_th"].strip(), out["text_en"].strip(), "llm"
                tips = {g.get("skill"): g for g in out.get("groups", [])}
                for g in groups:
                    t = tips.get(g["skill"])
                    if t and check(t.get("suggestion_th", ""), t.get("suggestion_en", ""), f):
                        g["suggestion_th"], g["suggestion_en"] = t["suggestion_th"].strip(), t["suggestion_en"].strip()
        except Exception:
            pass  # the template stands
    return {"text_th": text_th, "text_en": text_en, "groups": groups, "questions_waiting": f["questions_waiting"],
            "source": source, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _ask_llm(f: dict) -> dict:
    lines = []
    for g in f["groups"]:
        lines.append(f"- {', '.join(f'{th} ({en})' for th, en in zip(g['names_th'], g['names_en']))}: stuck on "
                     f"{g['label_th']} ({g['label_en']}). Idea: {g['suggestion_en']}.")
    lines.append(f"- Questions waiting for the teacher: {f['questions_waiting']}")
    prompt = (
        "You are Khru Chang, a teaching assistant in a small Thai school where one teacher teaches several "
        "grades in one room. Write the teacher a short, warm morning note (2-3 sentences) from these facts "
        "only. Use the children's names exactly as given and no other names. Do not add any numbers except "
        "the ones in the facts. Don't guess whether a child is a boy or a girl: use names, not he/she. "
        "text_th is natural Thai, text_en the same in English. For each skill, give a "
        "one-line classroom activity (suggestion_th / suggestion_en).\n\nFacts:\n" + "\n".join(lines) +
        "\n\nSkills: " + ", ".join(g["skill"] for g in f["groups"]))
    out, _ = llm.chat_json([{"role": "user", "content": prompt}], SCHEMA, temperature=0.3, num_predict=600)
    return out

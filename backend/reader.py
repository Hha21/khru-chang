"""Read a photographed worksheet with the vision model. Reading only: marking is marking.py."""
from . import llm

SCHEMA = {
    "type": "object",
    "properties": {
        "readable": {"type": "boolean"},
        "answers": {"type": "array", "items": {
            "type": "object",
            "properties": {"n": {"type": "integer"},
                           "box_has_handwriting": {"type": "boolean"},
                           "answer": {"type": ["string", "null"]}},
            "required": ["n", "box_has_handwriting", "answer"]}},
    },
    "required": ["readable", "answers"],
}


def printed_line(item: dict) -> str:
    """The item as it appears on the printed worksheet (content/worksheets/build.py)."""
    if item.get("type") == "choice":  # D6: ก) ข) ค) ง), each with a circle
        opts = "   ".join(f"( ) {o['key']}) {o['th']}" for o in item["options"])
        return f"{item['n']})  {item['question_th']}\n      {opts}"
    q = item["question"].replace("-", "−")
    if "=" in item["question"]:
        return f"{item['n']})  {q}      x = [ box ]"
    if item.get("story_th"):
        return f"{item['n']})  {item['story_th']}  {q} = [ box ]"
    return f"{item['n']})  {q} = [ box ]"


CHOICE_PROMPT = (
    "For each question, look at the circles in front of its options and find the ONE circle the child "
    "coloured in, ticked or crossed. answer is the Thai letter of that option exactly: ก, ข, ค or ง. "
    "Never pick the answer yourself: report only what the child marked, even if it is wrong.\n"
    "box_has_handwriting is whether any circle of that question is marked. If none is marked, or "
    "more than one is, answer is null.\n"
    "If this is not that worksheet, or the photo is too blurry to read, set readable to false."
)


def prompt_for(worksheet: dict) -> str:
    lines = "\n".join(printed_line(i) for i in worksheet["items"])
    if any(i.get("type") == "choice" for i in worksheet["items"]):
        return (f"This is a photo of a child's multiple-choice worksheet ({worksheet['id']}). "
                f"Its printed questions are:\n{lines}\n\n" + CHOICE_PROMPT)
    return (
        f"This is a photo of a child's maths worksheet ({worksheet['id']}). Its printed questions are:\n"
        f"{lines}\n\n"
        "For each question, read the number the child HANDWROTE in the answer box (blue or pencil).\n"
        "Copy exactly what the child wrote, digit by digit, even if it is wrong. Never correct it and "
        "never work out the answer yourself. Keep a minus sign if the child wrote one (e.g. -3).\n"
        "Some boxes may be EMPTY. For each box, first decide box_has_handwriting: is there any "
        "handwriting inside that box? If not, answer is null. Do not fill in empty boxes.\n"
        "If this is not that worksheet, or the photo is too blurry to read, set readable to false."
    )


def read_worksheet(photo: bytes, worksheet: dict):
    """Returns (status, [(n, question, child_answer_or_None)], seconds).

    status is "ok" or "unclear" (unreadable, wrong page, or nothing read at all)."""
    out, secs = llm.chat_json(
        [{"role": "user", "content": prompt_for(worksheet), "images": [llm.prepare_image(photo)]}],
        SCHEMA, num_predict=400)
    by_n = {}
    for a in out.get("answers", []):
        try:
            n = int(a.get("n"))
        except (TypeError, ValueError):
            continue
        ans = a.get("answer") if a.get("box_has_handwriting", True) else None
        ans = None if ans is None or str(ans).strip() in ("", "null", "-") else str(ans).strip()
        by_n[n] = ans
    items = [(i["n"], i.get("question") or i["question_th"], by_n.get(i["n"])) for i in worksheet["items"]]
    if not out.get("readable", True) or all(a is None for _, _, a in items):
        return "unclear", [], secs
    return "ok", items, secs

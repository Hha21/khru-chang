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


def prompt_for(worksheet: dict) -> str:
    lines = "\n".join(f"{i['n']})  {i['question']} = [ box ]" for i in worksheet["items"])
    return (
        f"This is a photo of a child's maths worksheet ({worksheet['id']}). Its printed questions are:\n"
        f"{lines}\n\n"
        "For each question, read the number the child HANDWROTE in the answer box (blue or pencil).\n"
        "Copy exactly what the child wrote, digit by digit, even if it is wrong. Never correct it and "
        "never work out the answer yourself.\n"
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
    items = [(i["n"], i["question"], by_n.get(i["n"])) for i in worksheet["items"]]
    if not out.get("readable", True) or all(a is None for _, _, a in items):
        return "unclear", [], secs
    return "ok", items, secs

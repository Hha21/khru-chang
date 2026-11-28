"""Read a photographed worksheet with the vision model. Reading only: marking is marking.py.

Maths worksheets: code finds the answer boxes and decides which are blank (boxes.py); the model
reads only a strip of cut-out boxes, never the questions, so it has nothing to solve. If the
boxes don't match the worksheet, it falls back to reading the whole page.
"""
import base64

from . import boxes, llm

LAST = {"method": None}  # which path the last read took ("boxes" or "page"), for the benchmark

STRIP_SCHEMA = {
    "type": "object",
    "properties": {"answers": {"type": "array", "items": {
        "type": "object", "properties": {"n": {"type": "integer"}, "answer": {"type": "string"}},
        "required": ["n", "answer"]}}},
    "required": ["answers"],
}
STRIP_PROMPT = (
    "These are answer boxes cut out of a photo of a child's maths worksheet. Each row starts with a "
    "question number printed in black, then the box with what the child HANDWROTE. For each row, copy "
    "exactly what the child wrote: the digits, a minus sign if there is one, or 'x = ...' if they wrote "
    "that. Do not calculate or correct anything."
)


def _read_boxes(found, items):
    inked = [(item, box) for item, box, ok in zip(items, found["boxes"], found["inked"]) if ok]
    if not inked:
        return "unclear", [], 0.0
    img = boxes.strip(found["img"], [b for _, b in inked], [i["n"] for i, _ in inked])
    out, secs = llm.chat_json([{"role": "user", "content": STRIP_PROMPT,
                                "images": [base64.b64encode(img).decode()]}], STRIP_SCHEMA, num_predict=300)
    by_n = {}
    for a in out.get("answers", []):
        try:
            ans = str(a.get("answer") or "").strip()
            by_n[int(a.get("n"))] = ans if ans not in ("", "null", "-") else None
        except (TypeError, ValueError):
            continue
    written = {i["n"] for i, _ in inked}
    return "ok", [(i["n"], i.get("question") or i["question_th"], by_n.get(i["n"]) if i["n"] in written else None)
                  for i in items], secs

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

    status is "ok" or "unclear" (unreadable, wrong page, or nothing read at all).

    Maths sheets are read only through the cut-out boxes. If the box count doesn't match the sheet
    the photo is "unclear" (retake it): the whole-page reader was measured filling empty boxes with
    the right answer because it could see the printed questions (f4ba629), so it is not a fallback."""
    if not any(i.get("type") == "choice" for i in worksheet["items"]):
        try:
            found = boxes.analyse(photo, len(worksheet["items"]))
        except Exception:
            found = None
        if found:
            LAST["method"] = "boxes"
            return _read_boxes(found, worksheet["items"])
        LAST["method"] = "none"
        return "unclear", [], 0.0
    LAST["method"] = "page"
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

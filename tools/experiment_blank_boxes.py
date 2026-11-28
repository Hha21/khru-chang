"""Experiment: stop the model filling empty answer boxes with the correct answer.

    python3 tools/experiment_blank_boxes.py ~/khru-testdata/synthetic2
Variant A: the prompt lists only item numbers (no question text to tempt it into solving).
Variant B: today's prompt, plus a second call that only asks which boxes are empty.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import content, llm, marking, reader  # noqa: E402

EMPTY_SCHEMA = {"type": "object", "properties": {"boxes": {"type": "array", "items": {
    "type": "object", "properties": {"n": {"type": "integer"}, "empty": {"type": "boolean"}},
    "required": ["n", "empty"]}}}, "required": ["boxes"]}


def numbers_only_prompt(ws):
    ns = ", ".join(str(i["n"]) for i in ws["items"])
    return ("This is a photo of a child's maths worksheet. Each numbered question has an answer box.\n"
            f"For each question number ({ns}), first decide box_has_handwriting: is there any handwriting "
            "inside its answer box? If not, answer is null. If there is, copy exactly what the child "
            "HANDWROTE in the box, character by character, including any minus sign. "
            "Do NOT solve the questions yourself. Do not fill in empty boxes.\n"
            "If this is not a worksheet, or it is too blurry to read, set readable to false.")


def empty_boxes(img, ws):
    ns = ", ".join(str(i["n"]) for i in ws["items"])
    chk, _ = llm.chat_json([{"role": "user", "images": [img], "content":
                             "Look only at the rectangular answer boxes on this worksheet, not the printed "
                             f"questions. For each question number ({ns}), is its answer box EMPTY "
                             "(no handwriting at all inside the box)?"}], EMPTY_SCHEMA, num_predict=200)
    return {str(b.get("n")) for b in chk.get("boxes", []) if b.get("empty")}


def read(photo, ws, variant):
    img = llm.prepare_image(photo)
    prompt = numbers_only_prompt(ws) if variant == "A" else reader.prompt_for(ws)
    out, _ = llm.chat_json([{"role": "user", "content": prompt, "images": [img]}], reader.SCHEMA, num_predict=400)
    got = {str(a.get("n")): (a.get("answer") if a.get("box_has_handwriting", True) else None)
           for a in out.get("answers", [])}
    if variant == "B":
        for n in empty_boxes(img, ws):
            got[n] = None
    return got


def main(d):
    d = Path(d)
    lessons = content.load_lessons()
    truth = json.loads((d / "truth.json").read_text(encoding="utf-8"))
    for variant in sys.argv[2:] or ["A", "B"]:
        right = total = 0
        misses = []
        t0 = time.time()
        for case in truth:
            ws = lessons[case["lesson_id"]]["worksheet"]
            got = read((d / case["file"]).read_bytes(), ws, variant)
            for n, want in case["answers"].items():
                ok = marking.parse_answer(got.get(n)) == marking.parse_answer(want)
                right += ok
                total += 1
                if not ok:
                    misses.append(f"{case['file'][3:-4]} Q{n}: read {got.get(n)!r}, wrote {want!r}")
        print(f"variant {variant}: {right}/{total} ({100 * right / total:.0f}%), "
              f"{(time.time() - t0) / len(truth):.1f}s per sheet", flush=True)
        for m in misses:
            print("   ", m, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])

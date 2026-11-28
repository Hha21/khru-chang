"""Benchmark worksheet reading against ground truth (from make_test_worksheets.py or real photos).

    KC_MODEL=gemma4:e2b-it-qat python3 tools/bench_reader.py path/to/dir_with_truth.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import content, llm, marking, reader  # noqa: E402


def main(d):
    d = Path(d)
    lessons = content.load_lessons()
    truth = json.loads((d / "truth.json").read_text(encoding="utf-8"))
    right = exact = total = 0
    times = []
    for case in truth:
        ws = lessons[case["lesson_id"]]["worksheet"]
        status, items, secs = reader.read_worksheet((d / case["file"]).read_bytes(), ws)
        times.append(secs)
        got = {str(n): a for n, _, a in items}
        marks = []
        for n, want in case["answers"].items():
            item = next(i for i in ws["items"] if str(i["n"]) == n)
            if item.get("type") == "choice":  # option keys: "ข" == "ข)" == "(ข)"
                keys = [o["key"] for o in item["options"]]
                ok = marking.parse_choice(got.get(n), keys) == marking.parse_choice(want, keys)
            else:  # the value marking will see: "x = 4" == "4", "−3" == "-3"
                ok = marking.parse_answer(got.get(n)) == marking.parse_answer(want)
            right += ok
            exact += got.get(n) == want
            total += 1
            marks.append(f"{n}:{got.get(n)!s:>6}{'' if ok else '✗(' + str(want) + ')'}")
        print(f"{case['file']:45} {status:7} {reader.LAST['method'] or '':5} {secs:5.1f}s  " + "  ".join(marks), flush=True)
    print(f"\nmodel {llm.MODEL}: {right}/{total} answers read correctly "
          f"({100 * right / max(1, total):.0f}%; {exact} character-for-character), "
          f"mean {sum(times) / len(times):.1f}s per worksheet "
          f"(first includes model load: {times[0]:.1f}s)")


if __name__ == "__main__":
    main(sys.argv[1])

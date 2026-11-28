"""What identifies the sheet on the maths box path: the lesson the child picked plus the box count.

The printed worksheet id is not read on this path (README, Limits). These tests pin that down so the
docs stay honest: a box-count mismatch falls back to whole-page reading, and a matching count goes
straight to the box reader whatever sheet it is."""
import os

os.environ.setdefault("KC_MOCK", "1")
os.environ["KC_MOCK_DELAY"] = "0"
os.environ.setdefault("KC_DISPLAY", "0")

from backend import boxes, llm, reader  # noqa: E402

WS = {"id": "ws-test", "items": [{"n": 1, "question": "27 + 15"}, {"n": 2, "question": "38 + 4"}]}


def test_box_count_mismatch_falls_back_to_page_reading(monkeypatch):
    seen = []
    monkeypatch.setattr(boxes, "analyse", lambda photo, n: seen.append(n))  # None: count didn't match
    monkeypatch.setattr(llm, "prepare_image", lambda b: "img")
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: ({"readable": False, "answers": []}, 0.1))
    assert reader.read_worksheet(b"x", WS)[0] == "unclear"
    assert seen == [2] and reader.LAST["method"] == "page"


def test_matching_box_count_goes_to_box_reader_without_an_id_check(monkeypatch):
    monkeypatch.setattr(boxes, "analyse", lambda photo, n: ["found"])
    monkeypatch.setattr(reader, "_read_boxes", lambda found, items: ("ok", [(1, "27 + 15", "42")], 0.1))
    assert reader.read_worksheet(b"any page with two boxes", WS)[0] == "ok"
    assert reader.LAST["method"] == "boxes"

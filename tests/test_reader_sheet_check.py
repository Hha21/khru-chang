"""What identifies the sheet on the maths box path: the lesson the child picked plus the box count.

The printed worksheet id is not read on this path (README, Limits). These tests pin that down so the
docs stay honest: a box-count mismatch asks for a retake (no whole-page guess), and a matching count goes
straight to the box reader whatever sheet it is."""
import os

os.environ.setdefault("KC_MOCK", "1")
os.environ["KC_MOCK_DELAY"] = "0"
os.environ.setdefault("KC_DISPLAY", "0")

from backend import boxes, llm, reader  # noqa: E402

WS = {"id": "ws-test", "items": [{"n": 1, "question": "27 + 15"}, {"n": 2, "question": "38 + 4"}]}


def test_box_count_mismatch_asks_for_a_retake_without_the_model(monkeypatch):
    seen, calls = [], []
    monkeypatch.setattr(boxes, "analyse", lambda photo, n: seen.append(n))  # None: count didn't match
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: calls.append(a) or ({"readable": True, "answers": [
        {"n": 1, "box_has_handwriting": True, "answer": "42"}]}, 0.1))
    status, items, _ = reader.read_worksheet(b"x", WS)
    assert status == "unclear" and items == []
    assert seen == [2] and calls == [] and reader.LAST["method"] == "none"


def test_matching_box_count_goes_to_box_reader_without_an_id_check(monkeypatch):
    monkeypatch.setattr(boxes, "analyse", lambda photo, n: ["found"])
    monkeypatch.setattr(reader, "_read_boxes", lambda found, items: ("ok", [(1, "27 + 15", "42")], 0.1))
    assert reader.read_worksheet(b"any page with two boxes", WS)[0] == "ok"
    assert reader.LAST["method"] == "boxes"

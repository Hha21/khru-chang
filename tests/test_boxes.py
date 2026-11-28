"""boxes.py: find the answer boxes and tell blank from written, on a drawn page."""
import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

from backend import boxes  # noqa: E402


def page(written):
    img = np.full((1600, 1100, 3), 245, np.uint8)
    cv2.rectangle(img, (700, 60), (980, 110), (0, 0, 0), 3)               # worksheet id badge: a distractor
    cv2.rectangle(img, (80, 150), (1000, 210), (0, 0, 0), 2)              # instructions bar: a distractor
    for k, w in enumerate(written):
        y = 300 + k * 220
        cv2.putText(img, f"{k + 1})  27 + 15 =", (80, y + 60), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 4)
        cv2.rectangle(img, (700, y), (980, y + 110), (0, 0, 0), 5)
        if w:
            cv2.putText(img, w, (740, y + 85), cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, 2.4, (160, 60, 30), 4)  # blue ink
    rot = cv2.getRotationMatrix2D((550, 800), 4, 1.0)                     # a crooked photo
    img = cv2.warpAffine(img, rot, (1100, 1600), borderValue=(90, 80, 70))
    return cv2.imencode(".jpg", img)[1].tobytes()


def test_finds_boxes_in_order_and_blank_ones():
    found = boxes.analyse(page(["42", "-5", None, "x = 4", "61"]), 5)
    assert found is not None
    assert found["inked"] == [True, True, False, True, True]


def test_wrong_box_count_falls_back():
    assert boxes.analyse(page(["42", "62"]), 5) is None


def test_strip_is_an_image():
    found = boxes.analyse(page(["42", None]), 2)
    jpg = boxes.strip(found["img"], found["boxes"][:1], [1])
    assert jpg[:3] == b"\xff\xd8\xff"


def test_real_hand_drawn_sheet_with_open_boxes():
    """A real phone photo of a hand-drawn ws-p2-add-1 (open corners, short side bars), Q2 left blank."""
    from pathlib import Path
    photo = (Path(__file__).parent / "fixtures" / "handdrawn-ws-p2-add-1.jpg").read_bytes()
    found = boxes.analyse(photo, 5)
    assert found is not None and found["kind"] == "drawn"
    assert found["inked"] == [True, False, True, True, True]

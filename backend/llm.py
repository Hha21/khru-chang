"""Minimal Ollama client (standard library only)."""
import base64
import io
import json
import os
import time
import urllib.request

OLLAMA = os.environ.get("KC_OLLAMA", "http://127.0.0.1:11435")
MODEL = os.environ.get("KC_MODEL", "gemma4:e2b-it-qat")
MAX_IMAGE_SIDE = 1024


def prepare_image(data: bytes) -> str:
    """Downscale (memory on the Jetson is tight) and return base64 JPEG."""
    try:
        from PIL import Image, ImageOps
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        img.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=88)
        data = buf.getvalue()
    except Exception:
        pass  # send the original; Ollama will cope or fail loudly
    return base64.b64encode(data).decode()


def chat(messages, fmt=None, temperature=0.0, num_predict=512, timeout=180):
    """Returns (content, seconds). `messages` may carry "images": [base64, ...]."""
    body = {"model": MODEL, "messages": messages, "stream": False, "think": False, "keep_alive": -1,
            "options": {"temperature": temperature, "num_predict": num_predict}}
    if fmt is not None:
        body["format"] = fmt
    req = urllib.request.Request(f"{OLLAMA}/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.load(r)
    return out["message"]["content"], time.time() - t0


def chat_json(messages, schema, **kw):
    content, secs = chat(messages, fmt=schema, **kw)
    return json.loads(content), secs

"""Thai text-to-speech on the box (sherpa-onnx + Meta MMS Thai voice, CPU).

Speech is built from sentence segments. Each segment is synthesized once and cached by its
text, and the clip for a response is the cached segments joined together. Worksheet feedback
only uses sentences that can be known in advance (the explanation depends only on the question
and the kind of mistake), so precompute() makes them at startup and feedback plays instantly.

Synthesis runs in background threads; GET /audio/{id}.wav waits for the matching job (app.py).
"""
import hashlib
import os
import threading
import wave
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from .thai_speech import to_speech

MODEL_DIR = Path(os.environ.get("KC_TTS_DIR", str(Path.home() / "khru-models" / "vits-mms-tha")))
SPEED = float(os.environ.get("KC_TTS_SPEED", "0.9"))  # a little slower for young children
GAP_S = 0.25  # pause between segments

CACHE_DIR = Path(__file__).resolve().parent.parent / "runtime" / "tts_cache"
_engine = None
_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=1)           # requests
_background = ThreadPoolExecutor(max_workers=1)     # precompute (interleaves via _lock)
jobs = {}  # rid -> Future


def available() -> bool:
    try:
        import sherpa_onnx  # noqa: F401
    except ImportError:
        return False
    return (MODEL_DIR / "model.onnx").exists()


def _get_engine():
    global _engine
    with _lock:
        if _engine is None:
            import sherpa_onnx
            cfg = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
                vits=sherpa_onnx.OfflineTtsVitsModelConfig(model=str(MODEL_DIR / "model.onnx"),
                                                           tokens=str(MODEL_DIR / "tokens.txt")),
                num_threads=4, provider="cpu"))
            _engine = sherpa_onnx.OfflineTts(cfg)
    return _engine


def _segment(text_th: str):
    """(pcm16 bytes, sample_rate) for one sentence, from the cache if possible."""
    spoken = to_speech(text_th)
    path = CACHE_DIR / (hashlib.sha1(f"{SPEED}|{spoken}".encode()).hexdigest() + ".wav")
    if path.exists():
        with wave.open(str(path), "rb") as w:
            return w.readframes(w.getnframes()), w.getframerate()
    engine = _get_engine()
    with _lock:
        audio = engine.generate(spoken, sid=0, speed=SPEED)
    pcm = bytearray()
    for s in audio.samples:
        pcm += int(max(-1.0, min(1.0, s)) * 32767).to_bytes(2, "little", signed=True)
    _write(path, bytes(pcm), audio.sample_rate)
    return bytes(pcm), audio.sample_rate


def _write(path: Path, pcm: bytes, rate: int):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    tmp.replace(path)


def synthesize(segments, path: Path) -> Path:
    parts, rate = [], 16000
    for text in segments:
        if text and text.strip():
            pcm, rate = _segment(text)
            parts.append(pcm)
    gap = b"\x00\x00" * int(GAP_S * rate)
    _write(path, gap.join(parts), rate)
    return path


def schedule(segments, rid: str, audio_dir: Path) -> Future:
    fut = _pool.submit(synthesize, list(segments), audio_dir / f"{rid}.wav")
    jobs[rid] = fut
    return fut


def precompute(texts):
    """Cache sentences in the background (e.g. every worksheet explanation)."""
    if available():
        _background.submit(lambda: [_segment(t) for t in dict.fromkeys(texts) if t])


def warm_up():
    """Load the voice at startup so the first answer isn't slow."""
    if available():
        _background.submit(_get_engine)

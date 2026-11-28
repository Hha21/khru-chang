"""Home-language copies of child-facing text (D8): Malay, Burmese or English.

Translates from the English version (every child-facing text has one), in one model call per
response, then checks each translation with code: every number in the English must survive,
and Burmese must be in Myanmar script with nothing from other scripts mixed in (this morning's
test caught gemma3 slipping Chinese and Greek into Burmese). A failed check gives None, so the
app shows only the Thai: better nothing than a wrong number.
"""
import re
import threading
import unicodedata

from . import llm

LANG_NAME = {"ms": "Malay (Bahasa Melayu), simple words for a child",
             "my": "Burmese (in Myanmar script), simple words for a child",
             "en": "English"}
_cache = {}
_lock = threading.Lock()


def _digits(s: str) -> list:
    s = "".join(str(unicodedata.decimal(c)) if unicodedata.decimal(c, None) is not None else c for c in s)
    return sorted(re.findall(r"\d+", s.replace(",", "")))


def check(src_en: str, out: str, lang: str) -> bool:
    if not out or not out.strip():
        return False
    if _digits(src_en) != _digits(out):
        return False
    letters = [c for c in out if unicodedata.category(c)[0] in "LM"]
    if lang == "my":
        mm = [c for c in letters if 0x1000 <= ord(c) <= 0x109F or 0xAA60 <= ord(c) <= 0xAA7F]
        foreign = [c for c in letters if not c.isascii() and c not in mm]
        return not foreign and len(mm) >= 0.7 * max(1, len(letters))
    if lang == "ms":
        return all(c.isascii() or unicodedata.category(c)[0] != "L" for c in letters)
    return True


def to_home(texts_en: list, lang: str, mock: bool = False) -> list:
    """Home-language copies of texts_en (same order); None where unavailable or unchecked."""
    if lang in (None, "th") or not texts_en:
        return [None] * len(texts_en)
    if lang == "en":
        return list(texts_en)
    if mock:
        label = {"ms": "Melayu", "my": "မြန်မာ"}.get(lang, lang)
        return [f"[{label}] {t}" if t else None for t in texts_en]
    todo = [t for t in dict.fromkeys(texts_en) if t and (lang, t) not in _cache]
    if todo:
        schema = {"type": "object", "properties": {"translations": {"type": "array", "items": {"type": "string"}}},
                  "required": ["translations"]}
        lines = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(todo))
        try:  # a crash isn't cached (it can be retried); a failed check is
            out, _ = llm.chat_json([{"role": "user", "content":
                                     f"Translate each numbered sentence into {LANG_NAME[lang]}. Keep every "
                                     f"number exactly as it is. Give the translations in the same order, one per "
                                     f"sentence, without the numbering.\n\n{lines}"}],
                                   schema, temperature=0.1, num_predict=900)
            got = out.get("translations", [])
        except Exception:
            return [_cache.get((lang, t)) if t else None for t in texts_en]
        with _lock:
            for t, tr in zip(todo, got):
                tr = re.sub(r"^\s*\d+[.)]\s*", "", tr or "").strip()
                _cache[(lang, t)] = tr if check(t, tr, lang) else None
            for t in todo[len(got):]:
                _cache[(lang, t)] = None
    return [_cache.get((lang, t)) if t else None for t in texts_en]

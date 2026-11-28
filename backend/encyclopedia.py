"""Offline Thai Wikipedia on the box (D7): a Kiwix ZIM file read with libzim.

wikipedia_th_all_mini holds the opening section of every Thai Wikipedia article (599 MB, ~400k
entries). Search is by keywords (Thai has no spaces, so whole questions don't match); the
tutor asks the model for the topic words first, then answers only from what is found here.
"""
import html
import os
import re
import threading
from pathlib import Path

ZIM = Path(os.environ.get("KC_WIKI", str(Path.home() / "khru-models" / "wiki" / "wikipedia_th_all_mini_2026-09.zim")))
_archive = None
_lock = threading.Lock()
DISAMBIGUATION = ("อาจหมายถึง", "may refer to", "แก้ความกำกวม")


def available() -> bool:
    try:
        import libzim  # noqa: F401
    except ImportError:
        return False
    return ZIM.exists()


def _get():
    global _archive
    with _lock:
        if _archive is None:
            from libzim.reader import Archive
            _archive = Archive(str(ZIM))
    return _archive


def article(path: str, max_chars: int = 2200):
    """(title, plain text of the article's paragraphs) for a ZIM path."""
    a = _get()
    e = a.get_entry_by_path(path)
    if e.is_redirect:
        e = e.get_redirect_entry()
    raw = bytes(e.get_item().content).decode("utf-8", "replace")
    paras = re.findall(r"(?s)<p[^>]*>(.*?)</p>", raw)
    text = " ".join(re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", p))).strip() for p in paras)
    text = re.sub(r"\[\s*\d+\s*\]", "", text).strip()
    return e.title, text[:max_chars]


def _candidates(keyword: str, n: int = 4):
    from libzim.search import Query, Searcher
    from libzim.suggestion import SuggestionSearcher
    a = _get()
    paths = list(SuggestionSearcher(a).suggest(keyword).getResults(0, n))
    paths += list(Searcher(a).search(Query().set_query(keyword)).getResults(0, n))
    # an article whose title is exactly the keyword comes first
    paths.sort(key=lambda p: p.replace("_", " ") != keyword)
    return list(dict.fromkeys(paths))


def search(keywords, limit: int = 2):
    """Up to `limit` (title, text) articles for the keywords, best first; skips empty and
    disambiguation pages."""
    found, seen = [], set()
    for kw in keywords:
        kw = kw.strip()
        if not kw:
            continue
        for path in _candidates(kw):
            if path in seen:
                continue
            seen.add(path)
            try:
                title, text = article(path)
            except Exception:
                continue
            if len(text) < 60 or any(d in text[:300] for d in DISAMBIGUATION):
                continue
            found.append((title, text))
            break  # best article per keyword
        if len(found) >= limit:
            break
    return found

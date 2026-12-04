"""무료 한국어 번역 (키 없음) — 구글 번역 공개 웹 엔드포인트.

- 실패하면 원문을 그대로 돌려준다 (화면이 깨지지 않게).
- 같은 문장은 메모리 + 디스크(.translate_cache.json)에 저장해 다시 요청하지 않는다.
- 이미 한글이 많은 문장은 번역하지 않는다.
"""
from __future__ import annotations

import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE_FILE = ROOT / ".translate_cache.json"
URL = "https://translate.googleapis.com/translate_a/single"
_lock = threading.Lock()
_mem: dict[str, str] = {}
_loaded = [False]
_dirty = [0]
_HANGUL = re.compile(r"[가-힣]")


def _load():
    if _loaded[0]:
        return
    _loaded[0] = True
    try:
        _mem.update(json.loads(CACHE_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass


def _save(force: bool = False):
    if not force and _dirty[0] < 20:
        return
    try:
        with _lock:
            items = list(_mem.items())[-6000:]   # 최근 6천 문장만 보관
            tmp = CACHE_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(items), ensure_ascii=False), encoding="utf-8")
            tmp.replace(CACHE_FILE)
            _dirty[0] = 0
    except Exception:
        pass


def is_korean(text: str) -> bool:
    t = re.sub(r"\s+", "", text or "")
    return bool(t) and len(_HANGUL.findall(t)) / len(t) > 0.3


def ko(text: str | None, timeout: float = 6) -> str:
    """한 문장 번역. 실패 시 원문."""
    if not text or not text.strip() or is_korean(text):
        return text or ""
    _load()
    key = text.strip()[:1000]
    if key in _mem:
        return _mem[key]
    for attempt in range(2):
        try:
            r = requests.get(URL, params={"client": "gtx", "sl": "auto", "tl": "ko", "dt": "t", "q": key}, timeout=timeout,
                             headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 429:
                time.sleep(1.5 * (attempt + 1))
                continue
            r.raise_for_status()
            out = "".join(seg[0] for seg in r.json()[0] if seg and seg[0]).strip()
            if out:
                with _lock:
                    _mem[key] = out
                    _dirty[0] += 1
                _save()
                return out
        except Exception:
            time.sleep(0.4)
    return text


def ko_many(texts: list[str], workers: int = 8) -> list[str]:
    """여러 문장 병렬 번역 (캐시 우선)."""
    _load()
    todo = [t for t in dict.fromkeys(texts) if t and not is_korean(t) and t.strip()[:1000] not in _mem]
    if todo:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(ko, todo))
        _save(force=True)
    return [ko(t) for t in texts]

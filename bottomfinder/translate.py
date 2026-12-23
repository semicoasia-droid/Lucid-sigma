"""한국어 번역.

1순위: DeepL API (무료 키, 월 50만 자) — 키는 Streamlit 비밀설정 [deepl] api_key 또는 환경변수 DEEPL_API_KEY 에만 둔다 (GitHub 금지).
2순위: 구글 번역 공개 웹 엔드포인트 (키 없음) — 막히면(429) 10분 동안 쉬었다가 다시 시도.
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


# ── DeepL ──
DEEPL_DAILY_CHARS = 15000          # 하루 최대 사용 글자 수 (무료 월 50만 자 안에서 여유 있게)
_use = {"day": "", "chars": 0}
_g_block = [0.0]                   # 구글 엔드포인트가 막힌 시각 (이후 10분 쉼)
G_COOLDOWN = 600


def deepl_key() -> str | None:
    import os
    k = os.environ.get("DEEPL_API_KEY")
    if k:
        return k.strip()
    try:
        import streamlit as st
        sec = st.secrets.get("deepl") or {}
        k = sec.get("api_key") if hasattr(sec, "get") else None
        return str(k).strip() if k else None
    except Exception:
        return None


def deepl_status() -> dict:
    return {"on": bool(deepl_key()), "today_chars": _use["chars"] if _use["day"] == time.strftime("%Y-%m-%d") else 0,
            "daily_limit": DEEPL_DAILY_CHARS}


def _budget_ok(n: int) -> bool:
    day = time.strftime("%Y-%m-%d")
    if _use["day"] != day:
        _use["day"], _use["chars"] = day, 0
    return _use["chars"] + n <= DEEPL_DAILY_CHARS


def deepl_many(texts: list[str], timeout: float = 10) -> dict[str, str]:
    """DeepL 로 여러 문장을 한 번에 번역 (50개씩). 키가 없거나 한도를 넘으면 빈 dict. 성공한 것은 캐시에 저장."""
    key = deepl_key()
    if not key:
        return {}
    _load()
    todo = [t for t in dict.fromkeys(x.strip()[:1000] for x in texts if x and x.strip()) if t not in _mem and not is_korean(t)]
    out: dict[str, str] = {}
    host = "https://api-free.deepl.com" if key.endswith(":fx") else "https://api.deepl.com"
    for i in range(0, len(todo), 50):
        ch = todo[i:i + 50]
        n = sum(len(t) for t in ch)
        if not _budget_ok(n):
            break
        try:
            r = requests.post(f"{host}/v2/translate", headers={"Authorization": f"DeepL-Auth-Key {key}"},
                              json={"text": ch, "target_lang": "KO"}, timeout=timeout)
            if r.status_code != 200:            # 456 = 월 한도 초과 · 403 = 키 오류 · 429 = 잠시 과다
                break
            tr = [x.get("text", "") for x in r.json().get("translations", [])]
        except Exception:
            break
        _use["chars"] += n
        with _lock:
            for src, dst in zip(ch, tr):
                if dst and dst.strip():
                    _mem[src] = dst.strip()
                    out[src] = dst.strip()
                    _dirty[0] += 1
    if out:
        _save(force=True)
    return out


def google_ok() -> bool:
    return time.time() - _g_block[0] > G_COOLDOWN


def google_blocked():
    _g_block[0] = time.time()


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
    if deepl_key():
        got = deepl_many([key])
        if got.get(key):
            return got[key]
    if not google_ok():
        return text
    for attempt in range(2):
        try:
            r = requests.get(URL, params={"client": "gtx", "sl": "auto", "tl": "ko", "dt": "t", "q": key}, timeout=timeout,
                             headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 429:
                google_blocked()
                return text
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
    if todo and deepl_key():
        deepl_many(todo)
        todo = [t for t in todo if t.strip()[:1000] not in _mem]
    if todo and google_ok():
        with ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(ko, todo))
        _save(force=True)
    # 실패한 것은 원문 그대로 (예전엔 여기서 하나씩 다시 시도해, 번역 서버가 답이 없으면 제목 수 × 몇 초씩 화면이 멈췄음)
    return [t if not t or is_korean(t) else _mem.get(t.strip()[:1000], t) for t in texts]

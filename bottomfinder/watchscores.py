"""관심종목 점수 — 화면을 막지 않도록 백그라운드 스레드에서 계산하고 디스크에 저장해 다음에 바로 보여준다."""
from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import data as D
from . import scoring as S

FILE = Path(__file__).resolve().parent.parent / "watch_scores.json"
_lock = threading.Lock()
_mem: dict[str, dict] = {}
_running = {"on": False, "pending": set()}


def _load():
    global _mem
    if not _mem:
        try:
            _mem = json.loads(FILE.read_text(encoding="utf-8"))
        except Exception:
            _mem = {}


def _save():
    try:
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(_mem, ensure_ascii=False, default=float), encoding="utf-8")
        tmp.replace(FILE)
    except Exception:
        pass


def _score(t: str, sents: dict, regime) -> dict | None:
    m = D.market_of(t)
    a = S.analyze(t, sentiment_cache=sents.get(m), light=True, regime=regime)
    if a is None:
        return None
    tech = a.blocks["technical"].extra
    return {"name": a.name, "bottom": a.total, "top": a.top_total, "label": a.label, "rsi": float(tech["rsi"]),
            "trend": (a.trend or {}).get("text", ""),
            "sig": ("🟢B " if tech["signal_recent"] else "") + ("🔴T" if a.blocks["top"].extra["top_signal_recent"] else ""),
            "alerts": " / ".join(x for x in a.alerts if not x.startswith(("🟢", "🔴"))),
            "close": float(a.price), "dd52": float((a.price / a.px["close"].iloc[-252:].max() - 1) * 100), "ts": time.time()}


def _refresh(tickers: list[str]):
    try:
        regime = S.get_regime()
        markets = {D.market_of(t) for t in tickers}
        sents = {"us": S.market_sentiment_block()}
        if "kr" in markets:
            sents["kr"] = S.kr_sentiment_block()
        for m in markets & set(D.ASIA):
            sents[m] = S.asia_sentiment_block(m)

        def one(t):
            try:
                r = _score(t, sents, regime)
            except Exception:
                r = None
            with _lock:
                if r:
                    _mem[t] = r
                _running["pending"].discard(t)

        with ThreadPoolExecutor(max_workers=6) as ex:
            list(ex.map(one, tickers))
        with _lock:
            _save()
    finally:
        _running["on"] = False
        _running["pending"].clear()


def get(tickers: list[str], max_age_sec: float = 180) -> tuple[dict, set]:
    """(점수 dict, 계산 중인 티커 집합). 오래된 것은 백그라운드에서 다시 계산을 시작한다."""
    with _lock:
        _load()
        now = time.time()
        stale = [t for t in tickers if t not in _mem or now - _mem[t].get("ts", 0) > max_age_sec]
        if stale and not _running["on"]:
            _running["on"] = True
            _running["pending"] = set(stale)
            threading.Thread(target=_refresh, args=(stale,), daemon=True).start()
        return {t: _mem.get(t) for t in tickers}, set(_running["pending"])

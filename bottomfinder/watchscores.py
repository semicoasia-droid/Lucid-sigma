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
            "sig": " · ".join(x for x in (("바닥" if tech["signal_recent"] else ""), ("고점" if a.blocks["top"].extra["top_signal_recent"] else "")) if x),
            "alerts": " / ".join(x for x in a.alerts if not x.startswith(("🟢", "🔴"))),
            "close": float(a.price), "dd52": float((a.price / a.px["close"].iloc[-252:].max() - 1) * 100), "ts": time.time(),
            **key_stats(a)}


def _f(x):
    try:
        x = float(x)
        return x if x == x and abs(x) != float("inf") else None
    except Exception:  # noqa: BLE001
        return None


def key_stats(a) -> dict:
    """⭐ 관심종목 핵심 데이터 — 기간별 수익률 · 52주 위치 · 거래량 · 변동성 · PER · 30일 미니 차트 · 🧭 종합 한 줄."""
    out: dict = {"ks": 2}   # 형식 표시 — 계산이 중간에 실패해도 '새 형식'으로 보고 무한 재계산하지 않음
    try:
        px = a.px.dropna(subset=["close"])
        c = px["close"]
        p = float(a.price)
        ret = lambda n: _f((p / float(c.iloc[-1 - n]) - 1) * 100) if len(c) > n else None  # noqa: E731
        out.update(r1w=ret(5), r1m=ret(21), r3m=ret(63))
        yr = c[c.index.year == c.index[-1].year]
        prev = c[c.index.year < c.index[-1].year]
        out["ytd"] = _f((p / float(prev.iloc[-1]) - 1) * 100) if len(yr) and len(prev) else None
        w = px.iloc[-252:]
        hi, lo = float(w["high"].max()), float(w["low"].min())
        out["pos52"] = _f((p - lo) / (hi - lo) * 100) if hi > lo else None
        wc = c.iloc[-252:]
        hi_c = float(wc.max())
        out["dd52"] = _f((p / hi_c - 1) * 100)                                  # 52주 고점(종가) 대비
        out["up52"] = _f((p / float(wc.min()) - 1) * 100)                       # 52주 저점(종가) 대비
        out["hi_days"] = int(len(wc) - 1 - int(wc.values.argmax()))             # 52주 고점 뒤 지난 거래일
        out["ddall"] = _f((p / float(c.max()) - 1) * 100)                       # 받은 기간(최대 10년) 최고 종가 대비
        if len(c) >= 200:
            out["ma200"] = _f((p / float(c.iloc[-200:].mean()) - 1) * 100)      # 200일 평균선 위/아래 %
        if "volume" in px and px["volume"].iloc[-21:-1].mean() > 0:
            out["volx"] = _f(px["volume"].iloc[-1] / px["volume"].iloc[-21:-1].mean())
        tr = (px["high"] - px["low"]).combine((px["high"] - c.shift()).abs(), max).combine((px["low"] - c.shift()).abs(), max)
        out["atrp"] = _f(tr.iloc[-14:].mean() / p * 100)
        out["spark"] = [round(float(x), 6) for x in c.iloc[-30:]]
        info = (a.blocks.get("valuation").extra or {}).get("info") if a.blocks.get("valuation") else None
        if isinstance(info, dict):
            out["per"] = _f(info.get("trailingPE"))
        from . import tvrating as TVR
        df = px[[k for k in ("open", "high", "low", "close", "volume") if k in px]].tail(1500)
        tech = (TVR.multi(df).get("일봉") or {}).get("all")
        out["vd"], out["vdc"], _ = TVR.verdict(tech, a.total, a.top_total)
    except Exception:  # noqa: BLE001
        pass
    return out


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

        with ThreadPoolExecutor(max_workers=3) as ex:   # 동시에 3종목까지 (서버가 다른 요청에 답할 여유를 남김)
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
        stale = [t for t in tickers if t not in _mem or now - _mem[t].get("ts", 0) > max_age_sec
                 or _mem[t].get("ks", 0) < 2]   # 예전 형식(새 항목 없음)으로 저장된 것도 한 번 다시 계산
        if stale and not _running["on"] and now - _running.get("last", 0) > 30:   # 다시 계산은 최소 30초 간격 (서버 과부하 방지)
            _running["last"] = now
            _running["on"] = True
            _running["pending"] = set(stale)
            threading.Thread(target=_refresh, args=(stale,), daemon=True).start()
        return {t: _mem.get(t) for t in tickers}, set(_running["pending"])

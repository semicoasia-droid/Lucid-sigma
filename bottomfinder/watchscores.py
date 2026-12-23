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


_bench: dict[str, tuple[float, object]] = {}


def _bench_close(m: str):
    """지수 종가 (6개월 상대 강도용) — 10분 동안 다시 씀. 못 받으면 직전 값, 그것도 없으면 None."""
    sym = {"us": "SPY", "kr": "^KS11"}.get(m)
    if not sym:
        return None
    hit = _bench.get(m)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    try:
        c = D.history(sym, period="2y")["close"].dropna()
        if len(c) > 130:
            _bench[m] = (time.time(), c)
            return c
    except Exception:  # noqa: BLE001
        pass
    return hit[1] if hit else None


def _buy(a, m: str) -> dict:
    from . import watchrank as WR
    try:
        return WR.conditions(a.px, a.bf, _bench_close(m), m)
    except Exception:  # noqa: BLE001
        return {}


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
            "buy": _buy(a, m), **key_stats(a)}


def _f(x):
    try:
        x = float(x)
        return x if x == x and abs(x) != float("inf") else None
    except Exception:  # noqa: BLE001
        return None


def key_stats(a) -> dict:
    """⭐ 관심종목 핵심 데이터 — 기간별 수익률 · 52주 위치 · 거래량 · 변동성 · PER · 30일 미니 차트 · 🧭 종합 한 줄."""
    return price_stats(a.px, float(a.price), a)


def price_stats(px, p: float, a=None) -> dict:
    """가격만으로 계산하는 칸들 (빠름). a(전체 분석)가 있으면 PER · 종합 판단까지."""
    out: dict = {"ks": 2}   # 형식 표시 — 계산이 중간에 실패해도 '새 형식'으로 보고 무한 재계산하지 않음
    try:
        px = px.dropna(subset=["close"])
        c = px["close"]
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
        r = c.pct_change().iloc[-63:].dropna()                                  # 같이 움직이는 종목 찾기용 (날짜별 하루 수익률)
        out["ret3m"] = {str(k)[:10]: round(float(x), 4) for k, x in r.items()}
        if a is None:
            return out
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


def _quick(t: str) -> None:
    """1단계: 가격 자료만 받아 수익률 · 52주 위치 · 최고가대비 · 200일선 · 미니 차트를 먼저 채움 (종목당 1초 안팎).
    점수(바닥 · 고점 · 종합 판단)는 2단계 전체 분석에서 채워짐. 저장 시각(ts)은 건드리지 않아 2단계는 그대로 돎."""
    try:
        px = D.history(t, period="max" if D.market_of(t) == "crypto" else "10y")
        if px is None or px.empty:
            return
        if len(px) < 60:                                # 갓 상장 — 전체 분석도 안 되는 종목: 가격과 '자료 부족' 표시만
            with _lock:
                _mem[t] = {**(_mem.get(t) or {}), "close": float(px["close"].dropna().iloc[-1]), "buy": {"mk": D.market_of(t), "short": True},
                           "qs": time.time(), "ks": 2}
            return
        q = price_stats(px, float(px["close"].dropna().iloc[-1]))
        q["close"] = float(px["close"].dropna().iloc[-1])
        try:                                            # 🏅 등수는 가격만으로 정해지므로 무거운 분석을 기다리지 않고 바로
            from . import technical as T, watchrank as WR
            m = D.market_of(t)
            q["buy"] = WR.conditions(px, T.bottom_finder(px), _bench_close(m), m)
        except Exception:  # noqa: BLE001
            pass
        q["qs"] = time.time()
        with _lock:
            old = _mem.get(t) or {}
            _mem[t] = {**old, **{k: v for k, v in q.items() if v is not None}, "ts": old.get("ts", 0), "ks": old.get("ks", 0)}
    except Exception:  # noqa: BLE001
        pass


_quick_busy: set = set()


def _quick_many(tickers: list[str]) -> None:
    try:
        with ThreadPoolExecutor(max_workers=6) as ex:
            list(ex.map(_quick, tickers))
    finally:
        _quick_busy.difference_update(tickers)


def _refresh(tickers: list[str]):
    try:
        now = time.time()
        new = [t for t in tickers if not (_mem.get(t) or {}).get("buy") or ("ret3m" not in _mem[t] and not _mem[t].get("na")) or _mem[t].get("ks", 0) < 2
               or now - max(_mem[t].get("ts", 0), _mem[t].get("qs", 0)) > 300]
        if new:                                         # 처음 보거나 5분 넘게 묵은 종목은 가격 칸 · 등수부터 바로 (동시에 8개, 받은 일봉은 2단계가 다시 씀)
            with ThreadPoolExecutor(max_workers=8) as ex:
                list(ex.map(_quick, new))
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
                elif "bottom" not in (_mem.get(t) or {}):   # 점수를 낼 수 없는 종목(갓 상장 등) — 표시해 두지 않으면 쉬지 않고 전 종목을 다시 계산함
                    _mem[t] = {**(_mem.get(t) or {}), "ts": time.time(), "na": True}
                _running["pending"].discard(t)

        order = sorted(tickers, key=lambda t: "bottom" in (_mem.get(t) or {}))   # 점수가 아직 없는 종목부터
        with ThreadPoolExecutor(max_workers=4) as ex:   # 동시에 4종목까지 (대부분 자료 받기 대기라 서버 부담은 작음)
            list(ex.map(one, order))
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
        fresh = [t for t in tickers if t not in _mem and t not in _quick_busy]
        if fresh:                                       # 방금 추가한 종목: 다른 계산을 기다리지 않고 가격 칸부터 바로
            _quick_busy.update(fresh)
            threading.Thread(target=_quick_many, args=(fresh,), daemon=True).start()
        if stale and not _running["on"] and (now - _running.get("last", 0) > 30 or any(t not in _mem or ("bottom" not in _mem[t] and not _mem[t].get("na")) for t in stale)):   # 다시 계산은 최소 30초 간격 (서버 과부하 방지)
            _running["last"] = now
            _running["on"] = True
            _running["pending"] = set(stale)
            threading.Thread(target=_refresh, args=(stale,), daemon=True).start()
        return {t: _mem.get(t) for t in tickers}, set(_running["pending"])

"""야후 일봉의 빠진 날 메우기 + 묶음 시세.

야후는 장이 끝난 뒤 한동안(길면 하루 넘게) 그날 일봉의 종가를 비워 보낸다 (2026-12-22 미국 · 12-23 한국에서 확인).
그 줄이 버려지면 '어제'가 그저께가 되어 오늘 등락률 · ATR · 모든 지표가 틀어진다
(예: 2026-12-23 엔비디아 +0.7% 인데 −3.9% 로 표시). 그래서
  ① 같은 시장 대표 종목의 시간봉에는 있는데 일봉에는 없는 '끝난 거래일'을 찾아
  ② 그 종목의 시간봉(한국은 네이버 정규장 분봉 먼저)으로 시 · 고 · 저 · 거래량을, 거래소 공식 전일 종가로 종가를 채운다.
야후가 나중에 진짜 값을 주면 그 값이 쓰인다(여기서는 없는 날만 채움).
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

REF = {"us": "SPY", "kr": "005930.KS", "jp": "7203.T", "cn": "600519.SS", "hk": "0700.HK"}
_days: dict[str, tuple[float, list]] = {}
_bars: dict[tuple[str, str], tuple[float, dict | None]] = {}
_lock = threading.Lock()
_ref_lock = threading.Lock()


def _market(t: str) -> str | None:
    from . import data as D
    if t.startswith("^"):
        return "kr" if t in ("^KS11", "^KQ11", "^KS200") else "us" if t in ("^GSPC", "^IXIC", "^DJI", "^RUT", "^VIX", "^NDX", "^SOX") else None
    if "=" in t or t.endswith(("-USD", ".NYB")):
        return None
    m = D.market_of(t)
    return m if m in REF else None


def _hourly(t: str) -> tuple[dict, pd.DataFrame]:
    from . import daytrade_data as DT
    c = DT._yahoo_chart(t, "60m", "10d", prepost=False, timeout=8)  # noqa: SLF001
    df = c.get("df")
    return c.get("meta") or {}, df if df is not None else pd.DataFrame()


def _closed(meta: dict) -> bool:
    """지금 거래 시간(정규장)이 끝났는가."""
    end = ((meta.get("currentTradingPeriod") or {}).get("regular") or {}).get("end")
    return bool(end) and time.time() > float(end) + 900


def done_days(market: str) -> list[pd.Timestamp]:
    """최근 약 10거래일 중 이미 끝난 거래일 (30분 보관, 못 받으면 직전 값)."""
    hit = _days.get(market)
    if hit and time.time() - hit[0] < 1800:
        return hit[1]
    with _ref_lock:
        hit = _days.get(market)
        if hit and time.time() - hit[0] < 1800:
            return hit[1]
        meta, h = _hourly(REF[market])
        ds = sorted(set(h.index.normalize())) if len(h) else []
        if ds:
            today = pd.Timestamp.now(tz=meta.get("exchangeTimezoneName") or "UTC").tz_localize(None).normalize()
            if ds[-1] >= today and not _closed(meta):
                ds = ds[:-1]
        elif hit:
            ds = hit[1]
        _days[market] = (time.time() if ds else time.time() - 1740, ds)      # 실패하면 1분 뒤 다시
        return ds


def _fetch(t: str, market: str, days: list[pd.Timestamp]) -> dict[pd.Timestamp, dict]:
    out: dict = {}
    kr = {}
    if market == "kr" and not t.startswith("^"):
        try:
            from . import kr_gapdn as KG
            kr = KG._minute_days(t)  # noqa: SLF001 — 정규장 시 · 고 · 저 · 종 (동시호가 종가 포함)
        except Exception:  # noqa: BLE001
            kr = {}
    meta, h = _hourly(t)
    for d in days:
        g = h[h.index.normalize() == d] if len(h) else h
        vol = float(g["volume"].sum()) if len(g) else 0.0
        if d in kr:
            o, hi, lo, c = kr[d]
            out[d] = {"open": o, "high": hi, "low": lo, "close": c, "volume": vol}
            continue
        g = g.dropna(subset=["open", "high", "low", "close"]) if len(g) else g
        if not len(g):
            continue
        c = float(g["close"].iloc[-1])
        hd = sorted(set(h.index.normalize()))
        off = None                                      # 공식 종가: 지금 장의 '전일 종가' 또는 장이 끝난 마지막 날의 현재가
        if d == hd[-1] and _closed(meta):
            off = meta.get("regularMarketPrice")
        elif len(hd) > 1 and d == hd[-2]:
            q = quotes([t]).get(t) or {}
            off = q.get("prev")
        if off and abs(float(off) / c - 1) < 0.03:      # 값 단위가 다르거나 엉뚱하면 시간봉 종가를 그대로
            c = float(off)
        out[d] = {"open": float(g["open"].iloc[0]), "high": max(float(g["high"].max()), c), "low": min(float(g["low"].min()), c), "close": c, "volume": vol}
    return out


def repair(t: str, df: pd.DataFrame) -> pd.DataFrame:
    """일봉 df(소문자 열, 시간대 없는 날짜)에서 빠진 '끝난 거래일'을 채워 돌려준다. 문제가 생기면 받은 그대로."""
    try:
        if df is None or df.empty:
            return df
        mk = _market(t)
        if not mk:
            return df
        have = set(df.index.normalize())
        first = min(have)
        miss = [d for d in done_days(mk) if d > first and d not in have]
        if not miss:
            return df
        now = time.time()
        need = [d for d in miss if (hit := _bars.get((t, str(d.date())))) is None or (hit[1] is None and now - hit[0] > 600)]
        if need:
            got = _fetch(t, mk, need)
            with _lock:
                if len(_bars) > 8000:
                    _bars.clear()
                for d in need:
                    _bars[(t, str(d.date()))] = (now, got.get(d))
        add = {d: _bars[(t, str(d.date()))][1] for d in miss if _bars.get((t, str(d.date())), (0, None))[1]}
        if not add:
            return df
        tod = df.index[-1] - df.index[-1].normalize()   # 시각이 붙은 일봉(09:30)은 같은 시각으로
        x = pd.DataFrame.from_dict({d + tod: b for d, b in add.items()}, orient="index")
        x = x[[k for k in df.columns if k in x.columns]]
        out = pd.concat([df, x]).sort_index()
        out.index.name = df.index.name
        return out[~out.index.duplicated(keep="first")]
    except Exception:  # noqa: BLE001
        return df


def repair_many(frames: dict[str, pd.DataFrame], workers: int = 8) -> dict[str, pd.DataFrame]:
    """여러 종목 한꺼번에 (빠진 날이 있는 종목만 추가로 받음)."""
    if not frames:
        return frames
    for m in {m for m in map(_market, frames) if m}:
        done_days(m)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return dict(zip(frames, ex.map(lambda kv: repair(*kv), list(frames.items()))))


def quotes(tickers) -> dict[str, dict]:
    """{티커: {"price", "prev", "chg", "time"}} — 한 번의 가벼운 요청 (정규장 현재가 · 거래소 공식 전일 종가). 못 받은 종목은 빠진다."""
    from . import data as D
    out: dict = {}
    ts = [t for t in dict.fromkeys(tickers) if t]

    def put(sym, p, prev, tm):
        if p and prev and p > 0 and prev > 0:
            out[sym] = {"price": float(p), "prev": float(prev), "chg": (float(p) / float(prev) - 1) * 100, "time": tm}
    for i in range(0, len(ts), 50):
        try:
            from yfinance.data import YfData
            js = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(D.yh(t) for t in ts[i:i + 50])}, timeout=8)
            for q in (js.get("quoteResponse") or {}).get("result") or []:
                put(D.yh_back(q.get("symbol"), ts), q.get("regularMarketPrice"), q.get("regularMarketPreviousClose"), q.get("regularMarketTime"))
        except Exception:  # noqa: BLE001
            pass
    rest = [t for t in ts if t not in out]
    if rest:                                            # 막혔으면 다른 주소로
        try:
            from . import daytrade_data as DT
            for r in DT.spark_many(rest).to_dict("records"):
                put(r.get("ticker"), r.get("price"), r.get("prev_close"), r.get("time"))
        except Exception:  # noqa: BLE001
            pass
    return out

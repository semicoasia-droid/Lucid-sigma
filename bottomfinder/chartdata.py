"""차트용 데이터: 분봉~월봉 전 구간 + 이벤트(실적·배당·분할).

야후(yfinance) 무료 분봉 제공 한도
  1분 = 최근 7일 · 2/5/15/30분 = 최근 60일 · 1시간 = 최근 730일
2/3/4시간봉은 1시간봉을 묶어서 만든다(주식은 하루 장중 시간 안에서 묶고, 코인은 24시간 시계 기준).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data as D

# 표시 이름 → (야후 interval, 기간, 묶을 개수, 하루 봉 수 추정치용 분)
TIMEFRAMES: dict[str, tuple[str, str, int, int]] = {
    "1분": ("1m", "7d", 1, 1),
    "3분": ("1m", "7d", 3, 3),
    "5분": ("5m", "60d", 1, 5),
    "15분": ("15m", "60d", 1, 15),
    "30분": ("30m", "60d", 1, 30),
    "1시간": ("60m", "730d", 1, 60),
    "2시간": ("60m", "730d", 2, 120),
    "3시간": ("60m", "730d", 3, 180),
    "4시간": ("60m", "730d", 4, 240),
    "일": ("1d", "10y", 1, 1440),
    "주": ("1d", "max", 1, 7200),
    "월": ("1d", "max", 1, 30000),
}
INTRADAY = [k for k, v in TIMEFRAMES.items() if v[0] != "1d"]
LIMIT_NOTE = {"1분": "최근 7일", "3분": "최근 7일", "5분": "최근 60일", "15분": "최근 60일", "30분": "최근 60일",
              "1시간": "최근 2년", "2시간": "최근 2년", "3시간": "최근 2년", "4시간": "최근 2년"}
AGG = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}


def _group_intraday(df: pd.DataFrame, n: int, crypto: bool) -> pd.DataFrame:
    if n <= 1 or df.empty:
        return df
    if crypto:  # 24시간 시장: 시계 기준 n시간(또는 n분) 묶음
        step = (df.index[1] - df.index[0]) if len(df) > 1 else pd.Timedelta(minutes=60)
        return df.resample(step * n, origin="start_day").agg(AGG).dropna(subset=["close"])
    # 주식: 같은 날 안에서 앞에서부터 n개씩 (예: 미국 4시간봉 = 09:30, 13:30)
    day = df.index.normalize()
    k = df.groupby(day).cumcount() // n
    g = df.groupby([day, k])
    out = g.agg(AGG)
    out.index = g.apply(lambda x: x.index[0]).values
    return out.dropna(subset=["close"]).sort_index()


def frames(ticker: str, tf: str) -> pd.DataFrame:
    """선택한 봉의 OHLCV (index = 현지 시각, tz 없음). 실패하면 빈 DataFrame."""
    iv, period, n, _ = TIMEFRAMES.get(tf, TIMEFRAMES["일"])
    try:
        if iv == "1d":
            df = D.history(ticker, period=period)
            if df.empty and period == "max":
                df = D.history(ticker, period="10y")
            if tf in ("주", "월"):
                rule = "W-FRI" if tf == "주" else "ME"
                first = df.index.to_series().resample(rule).first()   # 봉 시각 = 그 주/달의 첫 거래일
                df = df.resample(rule).agg(AGG)
                df.index = first.reindex(df.index).values
                df = df[df.index.notna()].dropna(subset=["close"])
            return df
        df = D.intraday(ticker, iv, period)
        if df.empty and iv == "60m":
            df = D.intraday(ticker, iv, "180d")
        return _group_intraday(df, n, D.is_crypto(ticker))
    except Exception:
        return pd.DataFrame()


def bars_per_day(df: pd.DataFrame, tf: str) -> float:
    if tf == "주":
        return 1 / 5
    if tf == "월":
        return 1 / 21
    if tf == "일" or df.empty:
        return 1.0
    return max(1.0, len(df) / max(1, df.index.normalize().nunique()))


@D.ttl_cache(3600 * 6)
def events(ticker: str) -> list[dict]:
    """실적 발표(E) · 배당락(D) · 주식분할(S). [{date, kind, text}] — 실패하면 빈 목록."""
    out: list[dict] = []
    if D.is_crypto(ticker) or ticker.startswith("^"):
        return out
    try:
        import yfinance as yf
        t = yf.Ticker(ticker)
        try:
            ed = t.get_earnings_dates(limit=24)
            if ed is not None and not ed.empty:
                for ts, r in ed.iterrows():
                    est, rep = D.safe_float(r.get("EPS Estimate")), D.safe_float(r.get("Reported EPS"))
                    sp = D.safe_float(r.get("Surprise(%)"))
                    txt = "실적 발표" + (f" · EPS {rep:.2f} (예상 {est:.2f}, 서프라이즈 {sp:+.1f}%)" if rep is not None and est is not None and sp is not None
                                       else f" 예정 · 예상 EPS {est:.2f}" if est is not None and rep is None else "")
                    out.append({"date": pd.Timestamp(ts).tz_localize(None).normalize(), "kind": "E", "text": txt,
                                "surprise": sp})
        except Exception:
            pass
        try:
            dv = t.dividends
            if dv is not None and len(dv):
                for ts, v in dv.iloc[-24:].items():
                    out.append({"date": pd.Timestamp(ts).tz_localize(None).normalize(), "kind": "D", "text": f"배당락 · 주당 {v:g}"})
        except Exception:
            pass
        try:
            sp = t.splits
            if sp is not None and len(sp):
                for ts, v in sp.items():
                    out.append({"date": pd.Timestamp(ts).tz_localize(None).normalize(), "kind": "S", "text": f"주식분할 {v:g}:1"})
        except Exception:
            pass
    except Exception:
        return []
    return out


def align_compare(base: pd.DataFrame, other: pd.DataFrame) -> pd.Series:
    """비교 종목 종가를 기준 차트의 봉 시각에 맞춘다 (가장 가까운 이전 값)."""
    if other is None or other.empty or base.empty:
        return pd.Series(dtype=float)
    s = other["close"].sort_index()
    s = s[~s.index.duplicated()]
    return s.reindex(base.index, method="ffill").where(lambda x: base.index >= s.index[0])


def to_epoch(idx: pd.Index) -> np.ndarray:
    """벽시계 시각 그대로 보이도록 UTC 초로."""
    di = pd.DatetimeIndex(idx).tz_localize(None)
    return np.asarray((di - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1), dtype=np.int64)

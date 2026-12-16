"""[HG] Bottom Finder v1.0 (Pine Script) 의 Python 포팅.

원본과 동일한 6개 블록 / 같은 가중치:
  A 과매도 깊이 25 · B 가격 위치 15 · C 투매·소진 20 · D 다이버전스·감속 15 · E 반전 트리거 15 · F 상위TF(주봉) 10
일봉 데이터 기준. 점수가 높을수록 바닥에 가깝다.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C


# ---------------------------------------------------------------------------
# Pine ta.* 와 동일한 계산
# ---------------------------------------------------------------------------

def rma(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1.0 / n, adjust=False).mean()


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = rma(d.clip(lower=0), n)
    dn = rma((-d).clip(lower=0), n)
    rs = up / dn.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(100.0).where(dn.notna())


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return rma(tr, n)


def lin(x, a: float, b: float):
    """x 가 a 일 때 0, b 일 때 1, [0,1] 로 고정 (a>b 면 역방향). Pine lin() 과 동일."""
    r = (np.asarray(x, dtype=float) - a) / (b - a)
    r = np.nan_to_num(r, nan=0.0)
    return np.clip(r, 0.0, 1.0)


def lin1(x, a: float, b: float) -> float:
    if x is None:
        return np.nan
    return float(lin(np.array([x]), a, b)[0])


# ---------------------------------------------------------------------------
# Bottom Finder 본체
# ---------------------------------------------------------------------------

def _last_done_week(wk: pd.Series, idx: pd.Index) -> pd.Series:
    """주봉 값(금요일 표시) → 각 날짜에서 '마지막으로 끝난 주' 값. (예전엔 월~목에 2주 전 값을 써서 늦었음)
    하루 전 날짜로 찾으면: 금요일엔 지난주, 월~목엔 지난주 금요일 값 = 미래 정보 없음."""
    return pd.Series(wk.reindex(pd.DatetimeIndex(idx) - pd.Timedelta(days=1), method="ffill").values, index=idx)


def bottom_finder(df: pd.DataFrame, use_htf: bool = True) -> pd.DataFrame:
    """일봉 OHLCV → 바닥 점수/신호 시계열."""
    o, h, l, c, v = (df[k].astype(float) for k in ("open", "high", "low", "close", "volume"))
    out = pd.DataFrame(index=df.index)

    r = rsi(c, C.BF_RSI_LEN)
    ll14, hh14 = l.rolling(14).min(), h.rolling(14).max()
    stoch_k = (100 * (c - ll14) / (hh14 - ll14).replace(0, np.nan)).rolling(3).mean()
    basis = c.rolling(20).mean()
    dev = c.rolling(20).std(ddof=0)
    z = ((c - basis) / dev.replace(0, np.nan)).fillna(0.0)
    bb_lower = basis - 2 * dev

    ema50, ema200 = ema(c, 50), ema(c, 200)
    a = atr(df, 14)

    rng = (h - l).clip(lower=1e-9)
    lower_wick_ratio = (np.minimum(o, c) - l) / rng
    close_loc = (c - l) / rng

    vol_avg = v.rolling(20).mean()
    vol_ratio = (v / vol_avg.replace(0, np.nan)).fillna(1.0)

    macd_line = ema(c, 12) - ema(c, 26)
    macd_hist = macd_line - ema(macd_line, 9)
    flow_net = ema((close_loc * 2 - 1) * np.minimum(vol_ratio, 3.5), 10)

    # A. 과매도 깊이 (25)
    pts_a = lin(r, 50, 20) * 10 + lin(stoch_k, 50, 5) * 5 + lin(z, 0, -2.5) * 10

    # B. 가격 위치 (15)
    hh, ll = h.rolling(C.BF_LOOKBACK).max(), l.rolling(C.BF_LOOKBACK).min()
    range_pos = ((c - ll) / (hh - ll).replace(0, np.nan)).fillna(0.5)
    ext = ((ema50 - c) / a.replace(0, np.nan)).fillna(0)
    pts_b = lin(range_pos, 0.5, 0.0) * 7 + lin(ext, 0, 4) * 8

    # C. 투매·소진 (20)
    selling_vol = np.where((c < o) | (lower_wick_ratio >= 0.4), vol_ratio, 0.0)
    selling_vol = pd.Series(selling_vol, index=df.index)
    c_vol = lin(selling_vol.rolling(3).max(), 1.0, 3.0) * 8
    down = (c < c.shift(1)).astype(int)
    streak = down.groupby((down == 0).cumsum()).cumsum()
    c_streak = lin(streak.rolling(3).max(), 2, 7) * 5
    drop_atr = ((h.rolling(10).max() - l.rolling(3).min()) / a.replace(0, np.nan)).fillna(0)
    c_drop = lin(drop_atr, 2, 6) * 7
    pts_c = c_vol + c_streak + c_drop

    # D. 다이버전스·감속 (15)
    prev_low_min = l.rolling(C.BF_DIV_LOOKBACK).min().shift(1)
    prev_rsi_min = r.rolling(C.BF_DIV_LOOKBACK).min().shift(1)
    bull_div = (l < prev_low_min) & (r > prev_rsi_min + 3) & (prev_rsi_min < 40)
    div_recent = bull_div.astype(int).rolling(6, min_periods=1).max().astype(bool)
    pts_d = (np.where(div_recent, 8.0, 0.0)
             + np.where((macd_hist < 0) & (macd_hist > macd_hist.shift(1)), 4.0, 0.0)
             + np.where((flow_net < 0) & (flow_net > flow_net.shift(1)), 3.0, 0.0))

    # E. 반전 트리거 (15)
    hammer = (lower_wick_ratio >= 0.5) & (close_loc >= 0.5)
    engulf = (c > o) & (c.shift(1) < o.shift(1)) & (c >= o.shift(1)) & (o <= c.shift(1))
    rsi_hook = (r.rolling(3).min() < 35) & (r > r.shift(1))
    bb_reclaim = (c > bb_lower) & ((l < bb_lower) | (l.shift(1) < bb_lower.shift(1)))
    pts_e = np.minimum(15.0, hammer * 5.0 + engulf * 5.0 + rsi_hook * 3.0 + bb_reclaim * 2.0)

    # F. 주봉 RSI (10) — 직전 확정 주봉 기준 (리페인트 없음)
    if use_htf:
        wk = c.resample("W-FRI").last().dropna()
        htf = _last_done_week(rsi(wk, C.BF_RSI_LEN), df.index)
        pts_f = lin(htf, 50, 25) * 10
        max_pts = 100.0
    else:
        htf = pd.Series(np.nan, index=df.index)
        pts_f = np.zeros(len(df))
        max_pts = 90.0

    score = (pts_a + pts_b + pts_c + pts_d + pts_e + pts_f) / max_pts * 100

    out["rsi"], out["stoch_k"], out["z"] = r, stoch_k, z
    out["ema50"], out["ema200"], out["bb_lower"], out["bb_upper"] = ema50, ema200, bb_lower, basis + 2 * dev
    out["htf_rsi"] = htf
    out["A"], out["B"], out["C"], out["D"], out["E"], out["F"] = pts_a, pts_b, pts_c, pts_d, pts_e, pts_f
    out["score"] = score
    warm = min(200, max(len(df) - 30, 0))  # EMA200 워밍업 구간 제외 (짧은 이력이면 축소)
    out.iloc[:warm, out.columns.get_loc("score")] = np.nan
    out["score_sm"] = ema(out["score"], 3)
    out["bull_div"], out["hammer"], out["engulf"] = bull_div, hammer, engulf
    out["knife"] = (c < ema200) & (ema200 < ema200.shift(5)) & (ema50 < ema200)
    out["pullback"] = (c < ema50) & (ema50 > ema200) & (ema200 > ema200.shift(5))

    # 신호 (armed 상태 머신 — Pine 과 동일)
    setup_recent = out["score"].rolling(3).max() >= C.BF_SIGNAL_TH
    sig = np.zeros(len(df), dtype=bool)
    armed = True
    sc, sr, pe = out["score"].values, setup_recent.values, out["E"].values
    for i in range(len(df)):
        if sc[i] < C.BF_ZONE_TH - 10:
            armed = True
        if armed and sr[i] and pe[i] >= C.BF_MIN_TRIGGER:
            sig[i] = True
            armed = False
    out["signal"] = sig
    out["close"] = c
    return out


def top_finder(df: pd.DataFrame, use_htf: bool = True) -> pd.DataFrame:
    """Bottom Finder 의 거울상 — 고점(과열·분출·약세 다이버전스·하락 반전) 점수 0~100."""
    o, h, l, c, v = (df[k].astype(float) for k in ("open", "high", "low", "close", "volume"))
    out = pd.DataFrame(index=df.index)
    r = rsi(c, C.BF_RSI_LEN)
    ll14, hh14 = l.rolling(14).min(), h.rolling(14).max()
    stoch_k = (100 * (c - ll14) / (hh14 - ll14).replace(0, np.nan)).rolling(3).mean()
    basis = c.rolling(20).mean()
    dev = c.rolling(20).std(ddof=0)
    z = ((c - basis) / dev.replace(0, np.nan)).fillna(0.0)
    bb_upper = basis + 2 * dev
    ema50, ema200 = ema(c, 50), ema(c, 200)
    a = atr(df, 14)
    rng = (h - l).clip(lower=1e-9)
    upper_wick = (h - np.maximum(o, c)) / rng
    close_loc = (c - l) / rng
    vol_ratio = (v / v.rolling(20).mean().replace(0, np.nan)).fillna(1.0)
    macd_line = ema(c, 12) - ema(c, 26)
    macd_hist = macd_line - ema(macd_line, 9)

    pts_a = lin(r, 50, 80) * 10 + lin(stoch_k, 50, 95) * 5 + lin(z, 0, 2.5) * 10
    hh, ll = h.rolling(C.BF_LOOKBACK).max(), l.rolling(C.BF_LOOKBACK).min()
    range_pos = ((c - ll) / (hh - ll).replace(0, np.nan)).fillna(0.5)
    ext = ((c - ema50) / a.replace(0, np.nan)).fillna(0)
    ext200 = (c / ema200 - 1).fillna(0)
    pts_b = lin(range_pos, 0.5, 1.0) * 5 + lin(ext, 0, 5) * 5 + lin(ext200, 0.1, 0.5) * 5

    buy_vol = pd.Series(np.where((c > o) | (upper_wick >= 0.4), vol_ratio, 0.0), index=df.index)
    up = (c > c.shift(1)).astype(int)
    streak = up.groupby((up == 0).cumsum()).cumsum()
    rally = ((h.rolling(3).max() - l.rolling(10).min()) / a.replace(0, np.nan)).fillna(0)
    pts_c = lin(buy_vol.rolling(3).max(), 1.0, 3.0) * 8 + lin(streak.rolling(3).max(), 2, 7) * 5 + lin(rally, 2, 7) * 7

    prev_high_max = h.rolling(C.BF_DIV_LOOKBACK).max().shift(1)
    prev_rsi_max = r.rolling(C.BF_DIV_LOOKBACK).max().shift(1)
    bear_div = (h > prev_high_max) & (r < prev_rsi_max - 3) & (prev_rsi_max > 60)
    div_recent = bear_div.astype(int).rolling(6, min_periods=1).max().astype(bool)
    pts_d = np.where(div_recent, 8.0, 0.0) + np.where((macd_hist > 0) & (macd_hist < macd_hist.shift(1)), 4.0, 0.0) \
        + np.where((r > 60) & (r < r.shift(1)) & (c > c.shift(1)), 3.0, 0.0)

    star = (upper_wick >= 0.5) & (close_loc <= 0.5)
    bear_engulf = (c < o) & (c.shift(1) > o.shift(1)) & (c <= o.shift(1)) & (o >= c.shift(1))
    rsi_hook = (r.rolling(3).max() > 68) & (r < r.shift(1))
    bb_reject = (c < bb_upper) & ((h > bb_upper) | (h.shift(1) > bb_upper.shift(1)))
    pts_e = np.minimum(15.0, star * 5.0 + bear_engulf * 5.0 + rsi_hook * 3.0 + bb_reject * 2.0)

    if use_htf:
        wk = c.resample("W-FRI").last().dropna()
        htf = _last_done_week(rsi(wk, C.BF_RSI_LEN), df.index)
        pts_f, max_pts = lin(htf, 55, 78) * 10, 100.0
    else:
        pts_f, max_pts = np.zeros(len(df)), 90.0

    score = (pts_a + pts_b + pts_c + pts_d + pts_e + pts_f) / max_pts * 100
    out["top_score"] = score
    warm = min(200, max(len(df) - 30, 0))
    out.iloc[:warm, 0] = np.nan
    out["tA"], out["tB"], out["tC"], out["tD"], out["tE"], out["tF"] = pts_a, pts_b, pts_c, pts_d, pts_e, pts_f
    out["bear_div"] = bear_div

    setup = out["top_score"].rolling(3).max() >= C.TOP_SIGNAL_TH
    sig = np.zeros(len(df), dtype=bool)
    armed = True
    sc, sr, pe = out["top_score"].values, setup.values, out["tE"].values
    for i in range(len(df)):
        if sc[i] < C.TOP_SIGNAL_TH - 20:
            armed = True
        if armed and sr[i] and pe[i] >= C.BF_MIN_TRIGGER:
            sig[i] = True
            armed = False
    out["top_signal"] = sig
    return out


def volume_profile(df: pd.DataFrame, lookback: int = 250, bins: int = 40) -> pd.DataFrame:
    """가격대별 거래량 (매물대). 거래가 많이 쌓인 가격 = 지지/저항."""
    d = df.iloc[-lookback:]
    tp = (d["high"] + d["low"] + d["close"]) / 3
    edges = np.linspace(d["low"].min(), d["high"].max(), bins + 1)
    vol, _ = np.histogram(tp, bins=edges, weights=d["volume"])
    mid = (edges[:-1] + edges[1:]) / 2
    return pd.DataFrame({"price": mid, "volume": vol})


def support_levels(df: pd.DataFrame, price: float, n: int = 3) -> list[float]:
    """현재가 아래 매물대 상위 n 개 (가까운 순)."""
    vp = volume_profile(df)
    below = vp[vp["price"] < price * 0.995]
    if below.empty:
        return []
    top = below.nlargest(n * 2, "volume").sort_values("price", ascending=False)
    picked: list[float] = []
    for p in top["price"]:
        if all(abs(p / q - 1) > 0.03 for q in picked):
            picked.append(float(p))
        if len(picked) >= n:
            break
    return picked


def resistance_levels(df: pd.DataFrame, price: float, n: int = 3) -> list[float]:
    vp = volume_profile(df)
    above = vp[vp["price"] > price * 1.005]
    if above.empty:
        return []
    top = above.nlargest(n * 2, "volume").sort_values("price")
    picked: list[float] = []
    for p in top["price"]:
        if all(abs(p / q - 1) > 0.03 for q in picked):
            picked.append(float(p))
        if len(picked) >= n:
            break
    return picked


def seasonality(df: pd.DataFrame) -> pd.DataFrame:
    """월별 평균 수익률·상승 확률."""
    m = df["close"].resample("ME").last().pct_change().dropna() * 100
    g = m.groupby(m.index.month)
    return pd.DataFrame({"월": range(1, 13)}).assign(
        평균수익률=lambda x: x["월"].map(g.mean()).round(2),
        상승확률=lambda x: x["월"].map(g.apply(lambda s: (s > 0).mean() * 100)).round(0),
        표본=lambda x: x["월"].map(g.size()))


def hit_rate(bf: pd.DataFrame, bars: int = C.BF_EVAL_BARS) -> dict:
    """BOTTOM 신호 후 N봉 뒤 수익률 통계 (과거 검증)."""
    idx = np.where(bf["signal"].values)[0]
    c = bf["close"].values
    rets = [(c[i + bars] / c[i] - 1) * 100 for i in idx if i + bars < len(c)]
    rets20 = [(c[i + 20] / c[i] - 1) * 100 for i in idx if i + 20 < len(c)]
    rets60 = [(c[i + 60] / c[i] - 1) * 100 for i in idx if i + 60 < len(c)]

    def stat(x, n):
        base = (c[n:] / c[:-n] - 1) * 100 if len(c) > n else np.array([])
        return {"n": len(x), "win": float(np.mean(np.array(x) > 0) * 100) if x else None,
                "avg": float(np.mean(x)) if x else None,
                "base_win": float(np.mean(base > 0) * 100) if len(base) else None,
                "base_avg": float(np.mean(base)) if len(base) else None}

    return {f"{bars}봉": stat(rets, bars), "20봉": stat(rets20, 20), "60봉": stat(rets60, 60)}


def summarize(bf: pd.DataFrame) -> dict:
    last = bf.iloc[-1]
    recent_signal = bf["signal"].iloc[-5:].any()
    trend = "하락추세 ⚠ 칼날" if last["knife"] else "상승추세 눌림목" if last["pullback"] else "중립/횡보"
    return {
        "score": float(np.nan_to_num(last["score"])),
        "parts": {k: float(last[k]) for k in "ABCDEF"},
        "rsi": float(last["rsi"]),
        "htf_rsi": float(last["htf_rsi"]) if pd.notna(last["htf_rsi"]) else None,
        "z": float(last["z"]),
        "trend": trend,
        "knife": bool(last["knife"]),
        "signal_recent": bool(recent_signal),
        "last_signal_date": bf.index[bf["signal"]][-1] if bf["signal"].any() else None,
    }

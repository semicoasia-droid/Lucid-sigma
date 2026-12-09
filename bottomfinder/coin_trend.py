"""코인 추세 신호 — 일봉 종가가 N일 평균(기본 50일) 위면 보유, 아래면 현금. 코인 22개 + 시장 전체(온도 · 나눠 담기).

2026-12 야후 일봉(코인마다 2017~)으로 확인, 수수료 왕복 0.15%, 전날 종가 신호로 다음 날 보유:
  50일 규칙이 그냥 보유보다 나았던 코인 22/23 (전 기간). 최근 1년 중앙값: 규칙 −9% · 그냥 보유 −58%.
  22개 코인에 같은 돈을 나눠 코인마다 규칙대로 (2018~): 최대 낙폭 −55% (그냥 나눠 보유 −89%).
  같은 데이터로 고른 규칙이라 앞으로는 이보다 낮을 수 있다.
판정은 하루(UTC 0시 = 한국 오전 9시)가 끝난 종가로만 한다.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

FEE = 0.0015                    # 왕복 (사고팔 때 각각 절반)
PAPER_START = "2025-12-10"      # 모의 투자 기록 시작일 (고정)
PAPER_CASH = 1_000_000
NS = (20, 50, 100, 200)
# 코인 → (한글 이름, 야후 티커)
COINS = {"BTC": ("비트코인", "BTC-USD"), "ETH": ("이더리움", "ETH-USD"), "XRP": ("리플", "XRP-USD"), "BNB": ("바이낸스코인", "BNB-USD"),
         "SOL": ("솔라나", "SOL-USD"), "DOGE": ("도지코인", "DOGE-USD"), "TRX": ("트론", "TRX-USD"), "ADA": ("에이다", "ADA-USD"),
         "LINK": ("체인링크", "LINK-USD"), "AVAX": ("아발란체", "AVAX-USD"), "SUI": ("수이", "SUI20947-USD"), "XLM": ("스텔라루멘", "XLM-USD"),
         "BCH": ("비트코인캐시", "BCH-USD"), "LTC": ("라이트코인", "LTC-USD"), "HBAR": ("헤데라", "HBAR-USD"), "DOT": ("폴카닷", "DOT-USD"),
         "UNI": ("유니스왑", "UNI7083-USD"), "AAVE": ("에이브", "AAVE-USD"), "NEAR": ("니어", "NEAR-USD"), "APT": ("앱토스", "APT21794-USD"),
         "ETC": ("이더리움클래식", "ETC-USD"), "ATOM": ("코스모스", "ATOM-USD")}


def _today() -> pd.Timestamp:
    return pd.Timestamp.utcnow().tz_localize(None).normalize()


def load(coin: str) -> pd.DataFrame:
    """일봉 OHLC (UTC 날짜 인덱스, 마지막 행은 아직 안 끝난 오늘일 수 있음). 야후 10년 → 실패 시 바이낸스."""
    from . import daytrade_data as DT
    tk = COINS.get(coin, (coin, f"{coin}-USD"))[1]
    d = pd.DataFrame()
    try:
        d = DT._yahoo_chart(tk, "1d", "10y", timeout=12).get("df")  # noqa: SLF001
    except Exception:  # noqa: BLE001
        d = pd.DataFrame()
    if not isinstance(d, pd.DataFrame) or len(d) < 300:
        try:
            parts, s = [], int(pd.Timestamp("2017-08-17").timestamp() * 1000)
            for _ in range(5):
                p = DT._bn_klines(f"{coin}USDT", "1d", s, 1000)  # noqa: SLF001
                if p is None or p.empty:
                    break
                parts.append(p)
                s = int(p.index[-1].timestamp() * 1000) + 86_400_000
                if len(p) < 1000:
                    break
            d = pd.concat(parts) if parts else pd.DataFrame()
        except Exception:  # noqa: BLE001
            d = pd.DataFrame()
    if not len(d):
        return d
    d = d.copy()
    d.index = pd.to_datetime(d.index).normalize()
    d = d[~d.index.duplicated(keep="last")].sort_index()
    return d[d["close"] > 0]


def load_all(coins=None) -> dict[str, pd.DataFrame]:
    coins = list(coins or COINS)
    with ThreadPoolExecutor(8) as ex:
        out = dict(zip(coins, ex.map(load, coins)))
    return {k: v for k, v in out.items() if isinstance(v, pd.DataFrame) and len(v) > 250}


def _rule(closed: pd.Series, n: int):
    sma = closed.rolling(n).mean()
    hold = closed > sma
    ret = closed.pct_change().fillna(0)
    pos = hold.shift(1).fillna(False).astype(float)
    pos[sma.shift(1).isna()] = 0.0
    tr = pos.diff().abs().fillna(pos)
    return sma, hold, pos, pos * ret - tr * FEE / 2


def analyze(d: pd.DataFrame, n: int = 50) -> dict:
    today = _today()
    c = d["close"].astype(float)
    closed = c[c.index < today]                       # 끝난 날만
    price = float(c.iat[-1])
    sma, hold, pos, r = _rule(closed, n)
    state = bool(hold.iat[-1])
    flips = hold.ne(hold.shift()).cumsum()
    since = hold.index[flips == flips.iat[-1]][0]
    live_sma = float(pd.concat([closed.iloc[-(n - 1):], pd.Series([price])]).mean())
    ok = sma.shift(1).notna()
    rr, cc = r[ok], closed[ok]
    eq = (1 + rr).cumprod()
    bh = cc / cc.iat[0]
    full = {"total": float(eq.iat[-1] - 1), "dd": float((eq / eq.cummax() - 1).min()), "bh": float(bh.iat[-1] - 1),
            "bh_dd": float((bh / bh.cummax() - 1).min()), "in_pct": float(pos[ok].mean()), "eq": eq, "bh_eq": bh}
    yrs = {}
    for y, g in rr.groupby(rr.index.year):
        yc = cc[cc.index.year == y]
        prev = cc[cc.index < yc.index[0]]
        yrs[int(y)] = (float((1 + g).prod() - 1), float(yc.iat[-1] / (prev.iat[-1] if len(prev) else yc.iat[0]) - 1))
    # 매매 목록
    trades, buy = [], None
    for t, p in pos.items():
        if p and buy is None:
            buy = (t, float(closed.iat[closed.index.get_loc(t) - 1]))     # 전날 종가에 산 것으로 본다
        elif not p and buy is not None:
            sp = float(closed.iat[closed.index.get_loc(t) - 1])
            trades.append({"buy_d": buy[0], "buy": buy[1], "sell_d": t, "sell": sp, "pct": sp / buy[1] - 1 - FEE})
            buy = None
    open_tr = {"buy_d": buy[0], "buy": buy[1], "now": price, "pct": price / buy[1] - 1 - FEE / 2} if buy else None
    # 모의 투자 (PAPER_START 부터)
    ps = pd.Timestamp(PAPER_START)
    pr = r[r.index >= ps].copy()
    if len(pr) and pos[pos.index >= ps].iat[0]:
        pr.iat[0] -= FEE / 2
    peq = (1 + pr).cumprod() * PAPER_CASH
    pnow = float(peq.iat[-1]) * (price / float(closed.iat[-1]) if state else 1) if len(peq) else PAPER_CASH
    base = closed[closed.index < ps]
    last365 = closed.iloc[-366:]
    r1 = r.iloc[-365:]
    return {"n": n, "price": price, "sma": float(sma.iat[-1]), "live_sma": live_sma, "state": state, "since": since,
            "last_close": float(closed.iat[-1]), "last_day": closed.index[-1], "gap": float(closed.iat[-1] / sma.iat[-1] - 1),
            "live_gap": price / live_sma - 1, "chg30": float(price / closed.iat[-30] - 1) if len(closed) > 30 else None,
            "y1_rule": float((1 + r1).prod() - 1), "y1_hold": float(price / last365.iat[0] - 1),
            "full": full, "years": yrs, "start": closed.index[n], "trades": trades, "open": open_tr,
            "paper": {"eq": peq, "now": pnow, "trades": [t for t in trades if t["sell_d"] >= ps], "start": ps,
                      "bh": PAPER_CASH * price / float(base.iat[-1]) if len(base) else None},
            "ohlc": d[d.index < today + pd.Timedelta(days=1)], "closed": closed, "sma_s": sma, "hold_s": hold}


def market(data: dict[str, pd.DataFrame], n: int = 50) -> dict:
    """시장 온도(평균 위 코인 비율) · 22개 코인에 같은 돈을 나눠 코인마다 규칙대로 했을 때."""
    today = _today()
    P = pd.DataFrame({k: v["close"].astype(float) for k, v in data.items()}).sort_index()
    P = P[P.index < today]
    sma = P.rolling(n).mean()
    avail = P.notna() & sma.notna()
    above = (P > sma) & avail
    breadth = (above.sum(axis=1) / avail.sum(axis=1).replace(0, np.nan) * 100).dropna()
    R = P.pct_change().fillna(0)
    pos = above.shift(1).fillna(False).astype(float)
    tr = pos.diff().abs().fillna(pos)
    rr = pos * R - tr * FEE / 2
    w = avail.shift(1).fillna(False).astype(float)
    w = w.div(w.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    rule = (rr * w).sum(axis=1)
    hold = (R * w).sum(axis=1)
    m = w.sum(axis=1) > 0
    rule, hold = rule[m], hold[m]
    ps = pd.Timestamp(PAPER_START)

    def curve(x: pd.Series) -> dict:
        eq = (1 + x).cumprod()
        return {"eq": eq, "total": float(eq.iat[-1] - 1), "dd": float((eq / eq.cummax() - 1).min())}
    return {"breadth": breadth, "now": float(breadth.iat[-1]), "n_up": int(above.iloc[-1].sum()), "n_all": int(avail.iloc[-1].sum()),
            "rule": curve(rule[rule.index >= "2018-01-01"]), "hold": curve(hold[hold.index >= "2018-01-01"]),
            "paper_rule": curve(rule[rule.index >= ps]), "paper_hold": curve(hold[hold.index >= ps]), "paper_start": ps,
            "in_now": [k for k in above.columns if above[k].iat[-1]]}

"""비트코인 추세 신호 — 일봉 종가가 50일 평균 위면 보유, 아래면 현금.

2017-08~2026-12 바이낸스 일봉으로 확인 (수수료 왕복 0.15% 포함, 전날 종가 신호로 다음 날 보유):
  그냥 보유 +1,071%(최대 낙폭 −83%) · 50일 평균 규칙 +7,203%(최대 낙폭 −64%, 연 10회 남짓 매매).
  최근 1년: 그냥 보유 −46% · 50일 평균 규칙 +14%.
  같은 데이터로 고른 기간이라 앞으로는 이보다 낮을 수 있다.
판정은 하루(UTC 0시 = 한국 오전 9시)가 끝난 종가로만 한다. 장중 움직임은 참고.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

N = 50
FEE = 0.0015                    # 왕복 (사고팔 때 각각 절반)
PAPER_START = "2025-12-10"      # 모의 투자 기록 시작일 (고정 — 기록이 바뀌지 않게)
PAPER_CASH = 1_000_000


def load() -> pd.DataFrame:
    """BTC 일봉 (UTC 날짜 인덱스, 마지막 행은 아직 안 끝난 오늘일 수 있음). 야후 10년 → 실패 시 바이낸스."""
    from . import daytrade_data as DT
    try:
        d = DT._yahoo_chart("BTC-USD", "1d", "10y", timeout=12).get("df")  # noqa: SLF001
        if isinstance(d, pd.DataFrame) and len(d) > 400:
            d = d.copy()
            d.index = pd.to_datetime(d.index).normalize()
            return d[~d.index.duplicated(keep="last")]
    except Exception:  # noqa: BLE001
        pass
    try:
        parts, s = [], int(pd.Timestamp("2017-08-17").timestamp() * 1000)
        for _ in range(5):
            p = DT._bn_klines("BTCUSDT", "1d", s, 1000)  # noqa: SLF001
            if p is None or p.empty:
                break
            parts.append(p)
            s = int(p.index[-1].timestamp() * 1000) + 86_400_000
            if len(p) < 1000:
                break
        if parts:
            d = pd.concat(parts)
            return d[~d.index.duplicated(keep="last")]
    except Exception:  # noqa: BLE001
        pass
    return pd.DataFrame()


def analyze(d: pd.DataFrame, now_utc: pd.Timestamp | None = None) -> dict:
    now_utc = now_utc or pd.Timestamp.utcnow().tz_localize(None)
    today = now_utc.normalize()
    c = d["close"].astype(float)
    closed = c[c.index < today]                       # 끝난 날만
    price = float(c.iat[-1])
    sma = closed.rolling(N).mean()
    hold = (closed > sma)                             # 그 날 종가 기준 신호 → 다음 날 보유
    state = bool(hold.iat[-1])
    flips = hold.ne(hold.shift()).cumsum()
    since = hold.index[flips == flips.iat[-1]][0]
    live_sma = float(pd.concat([closed.iloc[-(N - 1):], pd.Series([price])]).mean())

    # 백테스트 (끝난 날만): 보유 = 전날 신호
    ret = closed.pct_change().fillna(0)
    pos = hold.shift(1).fillna(False).astype(float)
    pos[sma.shift(1).isna()] = 0.0
    tr = pos.diff().abs().fillna(pos)
    r = pos * ret - tr * FEE / 2
    def summ(rr: pd.Series, pp: pd.Series, cc: pd.Series) -> dict:
        eq = (1 + rr).cumprod()
        bh = cc / cc.iat[0]
        return {"total": float(eq.iat[-1] - 1), "dd": float((eq / eq.cummax() - 1).min()),
                "bh": float(bh.iat[-1] - 1), "bh_dd": float((bh / bh.cummax() - 1).min()),
                "in_pct": float(pp.mean()), "eq": eq, "bh_eq": bh}
    full = summ(r, pos, closed)
    yrs = {}
    for y, g in r.groupby(r.index.year):
        yc = closed[closed.index.year == y]
        yrs[int(y)] = (float((1 + g).prod() - 1), float(yc.iat[-1] / closed[closed.index < yc.index[0]].iat[-1] - 1)
                       if (closed.index < yc.index[0]).any() else float(yc.iat[-1] / yc.iat[0] - 1))

    # 매매 목록 (전 기간)
    trades, buy = [], None
    for t, p in pos.items():
        prev = buy is not None
        if p and not prev:
            i = closed.index.get_loc(t)
            buy = (t, float(closed.iat[i - 1]))      # 전날 종가에 산 것으로 본다
        elif not p and prev:
            i = closed.index.get_loc(t)
            sp = float(closed.iat[i - 1])
            trades.append({"buy_d": buy[0], "buy": buy[1], "sell_d": t, "sell": sp, "pct": sp / buy[1] - 1 - FEE})
            buy = None
    open_tr = {"buy_d": buy[0], "buy": buy[1], "now": price, "pct": price / buy[1] - 1 - FEE / 2} if buy else None

    # 모의 투자 (PAPER_START 부터 100만원)
    ps = pd.Timestamp(PAPER_START)
    m = r.index >= ps
    pr = r[m].copy()
    if len(pr):
        p0 = pos[m]
        if p0.iat[0]:                                  # 시작일에 이미 보유 구간이면 그 날 산 것으로
            pr.iat[0] -= FEE / 2
    peq = (1 + pr).cumprod() * PAPER_CASH
    if state and len(peq):                              # 오늘 진행 중인 하루 반영
        live = float(peq.iat[-1]) * (price / float(closed.iat[-1]))
    else:
        live = float(peq.iat[-1]) if len(peq) else PAPER_CASH
    ptr = [t for t in trades if t["sell_d"] >= ps]
    bh_paper = PAPER_CASH * price / float(closed[closed.index < ps].iat[-1]) if (closed.index < ps).any() else None
    return {"price": price, "sma": float(sma.iat[-1]), "live_sma": live_sma, "state": state, "since": since,
            "last_close": float(closed.iat[-1]), "last_day": closed.index[-1], "gap": float(closed.iat[-1] / sma.iat[-1] - 1),
            "live_gap": price / live_sma - 1, "full": full, "years": yrs, "start": closed.index[N],
            "trades": trades, "open": open_tr, "paper": {"eq": peq, "now": live, "trades": ptr, "bh": bh_paper,
                                                         "start": ps, "n": len(ptr) + (1 if open_tr and open_tr["buy_d"] >= ps else 0)},
            "closed": closed, "sma_s": sma}

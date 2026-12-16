"""매매 시스템: 바닥 분할매수 → 고점 분할매도 + 손절/추적손절. 과거 검증(백테스트)과 오늘의 매매 플랜.

규칙 (모두 다음 날 시가 체결 → 미래 참조 없음)
  진입 : BOTTOM 신호마다 1/N 씩 분할 매수 (최대 N회)
  손절 : 첫 진입 신호봉 저가 − ATR×k 를 종가가 하회하면 전량 매도
  익절 : TOP 신호 → 보유분 일부 매도, 수익 20% 이상부터는 최고 종가 − ATR×k 추적 손절
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import technical as T


def backtest(px: pd.DataFrame, bf: pd.DataFrame, tf: pd.DataFrame, regime_ok: pd.Series | None = None) -> dict:
    o, c, l = px["open"].values, px["close"].values, px["low"].values
    a = T.atr(px, 14).values
    buy_sig, sell_sig = bf["signal"].values, tf["top_signal"].values
    allow = regime_ok.reindex(px.index).fillna(True).values if regime_ok is not None else np.ones(len(px), bool)
    n = len(px)
    cash, units = 1.0, 0.0
    used = 0
    stop = trail = np.nan
    peak = 0.0
    avg_cost = 0.0
    equity = np.empty(n)
    held = np.zeros(n, dtype=bool)
    trades, open_trade = [], None
    fee = C.SYS_FEE
    pending = None  # ("buy"|"sell"|"sell_part", reason)

    for i in range(n):
        # 1) 전일 결정 체결 (오늘 시가)
        if pending:
            kind, why = pending
            price = o[i]
            if kind == "buy" and cash > 1e-9:
                spend = cash / max(C.SYS_TRANCHES - used, 1)
                q = spend * (1 - fee) / price
                avg_cost = (avg_cost * units + price * q) / (units + q) if units + q else price
                units += q
                cash -= spend
                used += 1
                if open_trade is None:
                    open_trade = {"진입일": px.index[i], "평균단가": price, "분할": 1}
                else:
                    open_trade["분할"] += 1
                open_trade["평균단가"] = avg_cost
            elif kind in ("sell", "sell_part") and units > 0:
                q = units if kind == "sell" else units * C.SYS_TOP_SELL
                cash += q * price * (1 - fee)
                units -= q
                if open_trade is not None:
                    open_trade.setdefault("매도", []).append((px.index[i], price, q, why))
                if units <= 1e-12:
                    units = 0.0
                    sells = open_trade["매도"]
                    proceeds = sum(p * qq for _, p, qq, _ in sells)
                    qty = sum(qq for _, _, qq, _ in sells)
                    exit_px = proceeds / qty
                    trades.append({"진입일": open_trade["진입일"].date(), "청산일": px.index[i].date(),
                                   "분할매수": open_trade["분할"], "평균단가": round(open_trade["평균단가"], 4),
                                   "평균매도가": round(exit_px, 4),
                                   "수익률%": round((exit_px * (1 - fee) / (open_trade["평균단가"] / (1 - fee)) - 1) * 100, 2),
                                   "보유일": (px.index[i] - open_trade["진입일"]).days,
                                   "청산사유": " → ".join(dict.fromkeys(s[3] for s in sells))})
                    open_trade, used, stop, trail, peak, avg_cost = None, 0, np.nan, np.nan, 0.0, 0.0
            pending = None

        equity[i] = cash + units * c[i]
        held[i] = units > 0

        # 2) 오늘 종가 기준 판단 → 내일 체결
        if units > 0:
            peak = max(peak, c[i])
            if c[i] < stop:
                pending = ("sell", "손절")
                continue
            if c[i] >= avg_cost * 1.2:
                trail = np.nanmax([trail, peak - C.SYS_TRAIL_ATR * a[i]])
                if c[i] < trail:
                    pending = ("sell", "추적손절")
                    continue
            if sell_sig[i]:
                pending = ("sell_part", "TOP 신호")
                continue
        if buy_sig[i] and used < C.SYS_TRANCHES and allow[i]:
            pending = ("buy", "BOTTOM")
            if used == 0:
                stop = l[i] - C.SYS_STOP_ATR * a[i]

    eq = pd.Series(equity, index=px.index)
    bh = pd.Series(c / c[0], index=px.index)
    years = max((px.index[-1] - px.index[0]).days / 365.25, 0.1)

    def mdd(s):
        return float((s / s.cummax() - 1).min() * 100)

    tdf = pd.DataFrame(trades)
    exposure = float(held.mean() * 100) if n else 0.0
    return {
        "equity": eq, "buy_hold": bh, "trades": tdf,
        "cagr": (eq.iloc[-1] ** (1 / years) - 1) * 100, "bh_cagr": (bh.iloc[-1] ** (1 / years) - 1) * 100,
        "mdd": mdd(eq), "bh_mdd": mdd(bh), "total": (eq.iloc[-1] - 1) * 100, "bh_total": (bh.iloc[-1] - 1) * 100,
        "win": float((tdf["수익률%"] > 0).mean() * 100) if len(tdf) else None,
        "avg": float(tdf["수익률%"].mean()) if len(tdf) else None, "n": len(tdf),
        "in_position": units > 0, "exposure": exposure,
    }


def backtest_trend(px: pd.DataFrame, bf: pd.DataFrame, tf: pd.DataFrame, exit_rule: str | None = None,
                   top_sell: float | None = None, trend_entry: bool = True, chand_k: float | None = None,
                   use_bottom: bool = True) -> dict:
    """추세 보유형: 바닥에서 분할 매수하되, 추세가 살아 있는 동안은 TOP 신호에도 일부만 팔고 계속 보유.

    진입 : ① BOTTOM 신호마다 자산의 1/N 매수  ② 상승추세 전환(종가>EMA200 & EMA50>EMA200 이 새로 성립) 시 남은 현금 전부 매수
    손절 : 아직 EMA200 위로 못 올라선 '바닥 매수' 단계에서만 — 첫 신호봉 저가 − ATR×2 이탈 시 전량
    추세 이탈(전량 매도) : EMA200 위에 한 번 올라선 뒤
          'ema200'     → 종가가 EMA200 아래로 2일 연속 + EMA50 하락
          'chandelier' → 종가 < 진입 후 최고 종가 − ATR×k
    익절 : TOP 신호 시 보유분의 top_sell 만큼만 매도 (나머지는 추세 끝까지)
    """
    exit_rule = exit_rule or C.TREND_EXIT
    top_sell = C.TREND_TOP_SELL if top_sell is None else top_sell
    chand_k = chand_k or C.TREND_CHAND_ATR
    o, c, l = px["open"].values, px["close"].values, px["low"].values
    a = T.atr(px, 14).values
    e50, e200 = bf["ema50"].values, bf["ema200"].values
    up = (c > e200) & (e50 > e200)
    up_new = up & ~np.r_[False, up[:-1]]
    buy_sig, sell_sig = bf["signal"].values & use_bottom, tf["top_signal"].values
    n, fee = len(px), C.SYS_FEE
    cash, units = 1.0, 0.0
    stop, armed, peak, below = np.nan, False, 0.0, 0
    equity, held = np.empty(n), np.zeros(n, bool)
    trades, cyc = [], None
    pending = None
    warm = 200

    def close_cycle(i):
        nonlocal cyc
        sells, buys = cyc["sells"], cyc["buys"]
        cost = sum(p * q for p, q in buys) / sum(q for _, q in buys)
        exit_px = sum(p * q for p, q, _ in sells) / sum(q for _, q, _ in sells)
        trades.append({"진입일": cyc["start"].date(), "청산일": px.index[i].date(), "매수횟수": len(buys), "평균단가": round(cost, 4),
                       "평균매도가": round(exit_px, 4), "수익률%": round((exit_px / cost * (1 - fee) ** 2 - 1) * 100, 2),
                       "보유일": (px.index[i] - cyc["start"]).days, "청산사유": " → ".join(dict.fromkeys(s[2] for s in sells))})
        cyc = None

    for i in range(n):
        if pending:
            kind, why, frac = pending
            p = o[i]
            if kind == "buy" and cash > 1e-6:
                spend = cash * frac
                q = spend * (1 - fee) / p
                units += q
                cash -= spend
                if cyc is None:
                    cyc = {"start": px.index[i], "buys": [], "sells": []}
                cyc["buys"].append((p, q))
            elif kind == "sell" and units > 0:
                q = units * frac
                cash += q * p * (1 - fee)
                units -= q
                cyc["sells"].append((p, q, why))
                if units <= 1e-12 or frac >= 0.999:
                    units = 0.0
                    close_cycle(i)
                    stop, armed, peak, below = np.nan, False, 0.0, 0
            pending = None

        equity[i] = cash + units * c[i]
        held[i] = units > 0
        if i < warm:
            continue
        eq = equity[i]

        if units > 0:
            peak = max(peak, c[i])
            if c[i] > e200[i]:
                armed = True
            below = below + 1 if c[i] < e200[i] else 0
            if not armed and c[i] < stop:
                pending = ("sell", "손절", 1.0)
                continue
            if armed:
                if exit_rule == "ema200" and below >= 2 and e50[i] < e50[i - 5]:
                    pending = ("sell", "추세 이탈(EMA200)", 1.0)
                    continue
                if exit_rule == "chandelier" and c[i] < peak - chand_k * a[i]:
                    pending = ("sell", "추세 이탈(샹들리에)", 1.0)
                    continue
            if sell_sig[i] and top_sell > 0:
                pending = ("sell", "TOP 부분익절", top_sell)
                continue
        if buy_sig[i] and cash > 0.02 * eq:
            pending = ("buy", "BOTTOM", min(1.0, (eq / C.SYS_TRANCHES) / cash))
            if units == 0:
                stop = l[i] - C.SYS_STOP_ATR * a[i]
        elif trend_entry and up_new[i] and cash > 0.02 * eq:
            pending = ("buy", "추세 전환", 1.0)
            if units == 0:
                armed = True

    eq_s = pd.Series(equity, index=px.index)
    bh = pd.Series(c / c[0], index=px.index)
    years = max((px.index[-1] - px.index[0]).days / 365.25, 0.1)
    mdd = lambda s: float((s / s.cummax() - 1).min() * 100)  # noqa: E731
    tdf = pd.DataFrame(trades)
    return {"equity": eq_s, "buy_hold": bh, "trades": tdf,
            "cagr": (eq_s.iloc[-1] ** (1 / years) - 1) * 100, "bh_cagr": (bh.iloc[-1] ** (1 / years) - 1) * 100,
            "mdd": mdd(eq_s), "bh_mdd": mdd(bh), "total": (eq_s.iloc[-1] - 1) * 100, "bh_total": (bh.iloc[-1] - 1) * 100,
            "win": float((tdf["수익률%"] > 0).mean() * 100) if len(tdf) else None,
            "avg": float(tdf["수익률%"].mean()) if len(tdf) else None, "n": len(tdf),
            "in_position": units > 0, "exposure": float(held.mean() * 100),
            "state": {"units": units, "armed": armed, "uptrend": bool(up[-1]), "stop": stop}}


def trend_status(px: pd.DataFrame, bf: pd.DataFrame) -> dict:
    """추세 보유형 규칙 기준 현재 상태와 오늘의 행동."""
    c, e50, e200 = bf["close"], bf["ema50"], bf["ema200"]
    up = (c > e200) & (e50 > e200)
    below = c < e200
    cond = below & below.shift(1, fill_value=False) & (e50 < e50.shift(5))
    new_up = bool(up.iloc[-1] and not up.iloc[-2])
    exit_now = bool(cond.iloc[-1] and not cond.iloc[-2])  # 청산 조건이 '오늘 처음' 성립한 날만
    lvl = float(e200.iloc[-1])
    price = float(c.iloc[-1])
    lv = f"{lvl:,.0f}" if lvl >= 1000 else f"{lvl:,.2f}" if lvl >= 1 else f"{lvl:.4g}"
    if new_up:
        txt, col = "🟢 오늘 상승 흐름으로 바뀜 — 남은 돈으로 사도 좋은 때", "#00C853"
    elif up.iloc[-1]:
        txt, col = (f"🟢 상승 흐름 이어지는 중 — 계속 들고 가세요. 종가가 장기 평균선({lv}) 아래로 "
                    "이틀 내려가면 모두 파는 게 원칙"), "#64DD17"
    elif exit_now:
        txt, col = "🔴 오늘 상승 흐름이 꺾임 — 가지고 있다면 모두 팔기", "#FF1744"
    elif cond.iloc[-1]:
        txt, col = "🟠 하락 흐름 — 현금으로 기다리고, 바닥 신호가 뜰 때만 3번에 나눠 사기", "#FF9100"
    else:
        txt, col = "⚪ 뚜렷한 흐름 없음 — 바닥 신호가 뜰 때만 3번에 나눠 사고, 손절가는 꼭 지키기", "#90A4AE"
    return {"uptrend": bool(up.iloc[-1]), "new_uptrend": new_up, "exit_now": exit_now, "ema200": lvl,
            "dist_ema200": price / lvl - 1, "text": txt, "color": col}


_KR_TICKS = ((2000, 1), (5000, 5), (20000, 10), (50000, 50), (200000, 100), (500000, 500))


def _kr_round(p, how: str = "near"):
    """한국 주식 호가 단위로 맞춤 (2,000원 미만 1원 … 50만원 이상 1,000원)."""
    if p is None or not np.isfinite(p) or p <= 0:
        return p
    t = next((tk for lim, tk in _KR_TICKS if p < lim), 1000)
    n = np.floor(p / t + 1e-9) if how == "down" else np.round(p / t)
    return float(max(n, 1) * t)


def trade_plan(px: pd.DataFrame, price: float, bottom_total: float | None, top_total: float | None,
               fair: dict | None = None, wma200: float | None = None, market: str | None = None) -> dict:
    """오늘 기준 분할 매수가 · 손절가 · 목표가 제안. 한국 주식은 실제 주문할 수 있는 호가 단위로 맞춘다."""
    a = float(T.atr(px, 14).iloc[-1])
    supports = T.support_levels(px, price)
    resist = T.resistance_levels(px, price)
    low52 = float(px["low"].iloc[-252:].min())
    high52 = float(px["high"].iloc[-252:].max())
    bb = px["close"].rolling(20).mean().iloc[-1] - 2 * px["close"].rolling(20).std(ddof=0).iloc[-1]

    cands = {"현재가": price, "볼린저 하단": bb, "52주 저가": low52}
    for i, s in enumerate(supports, 1):
        cands[f"매물대 지지 {i}"] = s
    if fair and fair.get("fair_bear"):
        cands["적정가(비관 PER)"] = fair["fair_bear"]
    if fair and fair.get("fair"):
        cands["적정가(중앙 PER)"] = fair["fair"]
    if wma200:
        cands["200주 이동평균"] = wma200
    below = sorted([(k, v) for k, v in cands.items() if v and v > 0 and v <= price * 1.001], key=lambda x: -x[1])
    # 서로 4% 이상 떨어진 3개 가격대
    entries = []
    for k, v in below:
        if all(abs(v / e[1] - 1) > 0.04 for e in entries):
            entries.append((k, v))
        if len(entries) == 3:
            break
    stop = min(e[1] for e in entries) - 1.5 * a if entries else price - 3 * a

    tcands = {"매물대 저항": resist[0] if resist else None, "52주 고가": high52,
              "적정가(중앙 PER)": (fair or {}).get("fair"), "적정가(낙관 PER)": (fair or {}).get("fair_bull")}
    targets = sorted([(k, v) for k, v in tcands.items() if v and v > price * 1.02], key=lambda x: x[1])[:3]
    avg_entry = np.mean([e[1] for e in entries]) if entries else price
    risk = avg_entry - stop
    tg = [{"구분": k, "가격": v, "평단 대비%": (v / avg_entry - 1) * 100, "손익비(R)": (v - avg_entry) / risk if risk > 0 else None}
          for k, v in targets]

    if market == "kr":   # 178,848원 같은 주문 불가 가격 → 호가 단위(178,800원)로
        entries = [(k, _kr_round(v)) for k, v in entries]
        stop = _kr_round(stop, "down")
        tg = [{**g, "가격": _kr_round(g["가격"])} for g in tg]
        for g in tg:
            g["평단 대비%"] = (g["가격"] / avg_entry - 1) * 100
            g["손익비(R)"] = (g["가격"] - avg_entry) / risk if risk > 0 else None

    # 1~3차 매도 — 매수와 같은 방식: 현재가보다 2% 이상 위의 저항 가격대 중 서로 4% 이상 떨어진 3개 (부족하면 ATR 배수로 채움)
    scands = {f"매물대 저항 {i}": v for i, v in enumerate(resist or [], 1)}
    scands.update({"52주 고가": high52, "적정가(중앙 PER)": (fair or {}).get("fair"), "적정가(낙관 PER)": (fair or {}).get("fair_bull")})
    above = sorted([(k, float(v)) for k, v in scands.items() if v and np.isfinite(v) and v > price * 1.02], key=lambda x: x[1])
    exits = []
    for k, v in above:
        if all(abs(v / e[1] - 1) > 0.04 for e in exits):
            exits.append((k, v))
        if len(exits) == 3:
            break
    m = 2
    while len(exits) < 3 and a and m <= 12:
        v = price + m * a
        if v > price * 1.02 and all(abs(v / e[1] - 1) > 0.04 for e in exits) and (not exits or v > exits[-1][1]):
            exits.append((f"변동폭(ATR) {m}배 위", v))
        m += 2
    if market == "kr":
        exits = [(k, _kr_round(v)) for k, v in exits]
    exit_rows = [{"차수": f"{i + 1}차", "근거": k, "가격": v, "현재가 대비%": (v / price - 1) * 100} for i, (k, v) in enumerate(exits)]

    b, t = bottom_total or 0, top_total or 0
    if b >= 70 and t < 40:
        action, color = "🟢 적극 분할 매수 구간", "#00C853"
    elif b >= 55 and t < 50:
        action, color = "🟢 분할 매수 시작 (1차)", "#64DD17"
    elif t >= 70 and b < 40:
        action, color = "🔴 분할 매도 / 이익 실현", "#FF1744"
    elif t >= 55:
        action, color = "🟠 신규 매수 금지 · 일부 익절 고려", "#FF9100"
    else:
        action, color = "⚪ 관망 (보유 유지)", "#90A4AE"
    return {"action": action, "color": color, "atr": a,
            "entries": [{"차수": f"{i + 1}차", "근거": k, "가격": v, "현재가 대비%": (v / price - 1) * 100} for i, (k, v) in enumerate(entries)],
            "stop": stop, "stop_pct": (stop / price - 1) * 100, "targets": tg, "exits": exit_rows, "supports": supports, "resistances": resist}

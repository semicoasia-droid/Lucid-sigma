"""단타 ✅ 확실 추천 모의 투자 — 정해진 돈으로 과거 1년 ✅ 신호를 그대로 따라 했다면?

규칙
  - 매번 같은 돈(capital)으로 시작한다. 번 돈은 따로 빼 두고 다시 넣지 않는다 (잃어도 다음 거래는 다시 capital).
  - 주식은 1주 단위로만 산다 (소수점 거래 없음): 살 수 있는 최대 주수 = ⌊ capital ÷ (1주 가격 + 수수료) ⌋.
    1주도 못 사면 그 거래는 '너무 비싸서 제외'.
  - 코인은 소수점으로 살 수 있으므로 capital 전부로 산다 (거래소 최소 주문 5,000원).
  - 한 시장에서 한 번에 한 종목만 들고 있다 — 보유 중에 새 신호가 나오면 건너뛴다.
  - 미국 주식·코인은 그 날 원/달러 환율로 원화로 바꿔 계산. 수수료·세금은 왕복 비용(DT.COST_PCT)을 매수 금액에 적용.
데이터: data/dt_sim_trades.json (data_raw/scripts/sim_export.py 로 생성 — 1분봉으로 다시 판정한 매수·매도 시각과 가격)
"""
from __future__ import annotations

import json
import math
from bisect import bisect_right
from pathlib import Path

from . import daytrade_data as DT

PATH = Path(__file__).resolve().parent.parent / "data" / "dt_sim_trades.json"
MIN_COIN_ORDER = 5000
_CACHE: dict = {"mtime": None, "data": None}


def load() -> dict:
    """{generated, fx: {날짜: 환율}, trades: [...], names: {티커: 이름}} — 파일이 바뀌면 다시 읽는다."""
    try:
        mt = PATH.stat().st_mtime
    except OSError:
        return {"fx": {}, "trades": [], "names": {}}
    if _CACHE["mtime"] != mt:
        _CACHE["data"] = json.loads(PATH.read_text(encoding="utf-8"))
        _CACHE["mtime"] = mt
    return _CACHE["data"]


def _fx_at(fx_days: list[str], fx: dict, day: str) -> float:
    """그 날(없으면 직전 거래일) 원/달러 환율."""
    if not fx_days:
        return 1400.0
    i = bisect_right(fx_days, day) - 1
    return float(fx[fx_days[max(i, 0)]])


def tickers(market: str) -> list[tuple[str, str, int]]:
    """[(티커, 이름, 거래 수)] — 거래 많은 순."""
    data = load()
    names = data.get("names") or {}
    cnt: dict[str, int] = {}
    for t in data.get("trades", []):
        if t["m"] == market:
            cnt[t["t"]] = cnt.get(t["t"], 0) + 1
    return sorted(((k, names.get(k, k), v) for k, v in cnt.items()), key=lambda x: -x[2])


def date_range(market: str) -> tuple[str, str] | None:
    ts = [t["buy_ts"][:10] for t in load().get("trades", []) if t["m"] == market]
    return (min(ts), max(ts)) if ts else None


def run(market: str, capital: float, d0: str | None = None, d1: str | None = None, ticker: str | None = None) -> dict:
    """모의 투자 실행. 반환:
    {trades: [체결된 거래], excluded: [너무 비싸 못 산 거래], skipped: [보유 중이라 건너뜀], summary: {...},
     daily: [{date, n, pnl, cum}], by_ticker: [{ticker, name, n, win, pnl, excluded}]}"""
    data = load()
    fx = data.get("fx") or {}
    fx_days = sorted(fx)
    names = data.get("names") or {}
    cost = DT.COST_PCT.get(market, 0.1) / 100
    rows = [t for t in data.get("trades", []) if t["m"] == market and (not ticker or t["t"] == ticker)
            and (not d0 or t["buy_ts"][:10] >= d0) and (not d1 or t["buy_ts"][:10] <= d1)]
    rows.sort(key=lambda t: t["buy_ts"])
    done, excluded, skipped = [], [], []
    busy_until = ""
    for t in rows:
        day = t["buy_ts"][:10]
        rate = 1.0 if market == "kr" else _fx_at(fx_days, fx, day)
        px_krw = t["buy"] * rate
        base = {**t, "name": names.get(t["t"], t["t"]), "rate": rate, "px_krw": px_krw}
        if t["buy_ts"] < busy_until:
            skipped.append(base)
            continue
        if market == "crypto":
            spend = capital / (1 + cost)
            if spend < MIN_COIN_ORDER:
                excluded.append(base)
                continue
            qty = spend / px_krw
        else:
            qty = math.floor(capital / (px_krw * (1 + cost)))
            if qty < 1:
                excluded.append(base)
                continue
        invested = qty * px_krw
        fee = invested * cost
        pnl = qty * (t["sell"] - t["buy"]) * rate - fee
        done.append({**base, "qty": qty, "invested": invested, "fee": fee, "pnl": pnl,
                     "pct": pnl / capital * 100, "pct_trade": pnl / invested * 100 if invested else 0.0})
        busy_until = t["sell_ts"]
    # 날짜별
    by_day: dict[str, dict] = {}
    for x in done:
        d = by_day.setdefault(x["buy_ts"][:10], {"date": x["buy_ts"][:10], "n": 0, "pnl": 0.0, "win": 0})
        d["n"] += 1
        d["pnl"] += x["pnl"]
        d["win"] += x["pnl"] > 0
    daily, cum, peak, mdd = [], 0.0, 0.0, 0.0
    for k in sorted(by_day):
        d = by_day[k]
        cum += d["pnl"]
        peak = max(peak, cum)
        mdd = min(mdd, cum - peak)
        daily.append({**d, "cum": cum, "pct": d["pnl"] / capital * 100})
    # 종목별
    tick: dict[str, dict] = {}
    for x in done:
        r = tick.setdefault(x["t"], {"ticker": x["t"], "name": x["name"], "n": 0, "win": 0, "pnl": 0.0, "excluded": 0, "skipped": 0})
        r["n"] += 1
        r["win"] += x["pnl"] > 0
        r["pnl"] += x["pnl"]
    for lst, key in ((excluded, "excluded"), (skipped, "skipped")):
        for x in lst:
            r = tick.setdefault(x["t"], {"ticker": x["t"], "name": x["name"], "n": 0, "win": 0, "pnl": 0.0, "excluded": 0, "skipped": 0})
            r[key] += 1
    by_ticker = sorted(tick.values(), key=lambda r: -r["pnl"])
    n = len(done)
    wins = sum(x["pnl"] > 0 for x in done)
    total = sum(x["pnl"] for x in done)
    summary = {"capital": capital, "n": n, "win": wins / n if n else None, "total": total, "ret_pct": total / capital * 100 if capital else 0,
               "fees": sum(x["fee"] for x in done), "excluded": len(excluded), "skipped": len(skipped), "mdd": mdd,
               "best": max(done, key=lambda x: x["pnl"]) if done else None, "worst": min(done, key=lambda x: x["pnl"]) if done else None,
               "days": len(daily), "from": d0 or (rows[0]["buy_ts"][:10] if rows else None),
               "to": d1 or (rows[-1]["buy_ts"][:10] if rows else None),
               "avg_win": (sum(x["pnl"] for x in done if x["pnl"] > 0) / wins) if wins else None,
               "avg_loss": (sum(x["pnl"] for x in done if x["pnl"] <= 0) / (n - wins)) if n - wins else None}
    return {"trades": done, "excluded": excluded, "skipped": skipped, "summary": summary, "daily": daily, "by_ticker": by_ticker}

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
from datetime import datetime
import math
from bisect import bisect_right
from pathlib import Path

from . import costs as CS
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


def no_overlap(trades: list[dict]) -> list[dict]:
    """같은 종목을 아직 들고 있는데 또 산 거래는 뺀다 (실제 계좌는 불가능 — 1년 재현에 미국 11건 · 코인 15건 있었음).
    판 뒤 다시 사는 것(순차 재진입)은 그대로 둔다."""
    last, out = {}, []
    for t in sorted(trades, key=lambda t: t["buy_ts"]):
        k = t.get("t")
        if k in last and t["buy_ts"] < last[k]:
            continue
        last[k] = t["sell_ts"]
        out.append(t)
    return out


def rule_stats(market: str, cs: dict | None = None) -> dict | None:
    """✅ 1년 재현 거래(비용 전 매수·매도가)에 '내 실제 비용'을 적용한 성적 {n, win, avg_pct, gross_avg, cost, breakeven}."""
    g = [(t["sell"] / t["buy"] - 1) * 100 for t in no_overlap([t for t in load().get("trades", []) if t.get("m") == market and t.get("buy")])]
    if not g:
        return None
    c = CS.pct(market, cs)
    n = [x - c for x in g]
    return {"n": len(n), "win": sum(x > 0 for x in n) / len(n), "avg_pct": sum(n) / len(n), "gross_avg": sum(g) / len(g),
            "cost": c, "breakeven": sum(g) / len(g), "gross": g}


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
    for t in data.get("trades", []) + live_rows(data):
        if market == "all" or t["m"] == market:
            cnt[t["t"]] = cnt.get(t["t"], 0) + 1
    return sorted(((k, names.get(k, k), v) for k, v in cnt.items()), key=lambda x: -x[2])


_TZ = {"kr": "Asia/Seoul", "us": "America/New_York", "crypto": "UTC"}


def to_kst(ts: str, market: str) -> str:
    """시장 현지 시각(한국=KST · 미국=뉴욕 · 코인=UTC) → 한국 시간 'YYYY-MM-DD HH:MM'."""
    if market == "kr":
        return ts[:16]
    import pandas as pd
    try:
        return str(pd.Timestamp(ts).tz_localize(_TZ[market]).tz_convert("Asia/Seoul").tz_localize(None))[:16]
    except Exception:  # noqa: BLE001
        return ts[:16]


def date_range(market: str) -> tuple[str, str] | None:
    ts = [(to_kst(t["buy_ts"], t["m"]) if market == "all" else t["buy_ts"])[:10]
          for t in load().get("trades", []) + live_rows() if market == "all" or t["m"] == market]
    return (min(ts), max(ts)) if ts else None


_LIVE = {"t": 0.0, "v": []}


def live_rows(data: dict | None = None) -> list[dict]:
    """앱이 실제로 낸 ✅ 추천 중 이미 정리된 거래 (실시간 기록) — 과거 재현 파일의 마지막 날 뒤 것만. 1분마다 다시 읽음."""
    import time
    if time.time() - _LIVE["t"] < 60:
        return _LIVE["v"]
    out = []
    try:
        from . import daytrade_track as TR
        data = data or load()
        last = {}
        for t in data.get("trades", []):
            last[t["m"]] = max(last.get(t["m"], ""), t["buy_ts"][:10])
        log = [x for x in TR.load_log() if x.get("sure")
               and (x.get("market") != "crypto" or (x.get("crowd") or 0) >= DT.CROWD_MIN)]   # 코인 = 여러 코인 동시 급등 때만
        names = data.setdefault("names", {})
        for mk in ("kr", "us", "crypto"):
            rows = rows_from_replay(mk, [x for x in log if x.get("market") == mk])
            for r in rows:
                if r["buy_ts"][:10] > last.get(mk, ""):
                    out.append({**r, "live": True})
            for x in log:
                if x.get("market") == mk and x.get("name") and x["ticker"] not in names:
                    names[x["ticker"]] = x["name"]
    except Exception:  # noqa: BLE001
        out = []
    _LIVE.update(t=time.time(), v=out)
    return out


def run(market: str, capital: float, d0: str | None = None, d1: str | None = None, ticker: str | None = None, slots: int = 1) -> dict:
    """모의 투자 실행. 반환:
    {trades: [체결된 거래], excluded: [너무 비싸 못 산 거래], skipped: [보유 중이라 건너뜀], summary: {...},
     daily: [{date, n, pnl, cum}], by_ticker: [{ticker, name, n, win, pnl, excluded}]}"""
    data = load()
    fx = data.get("fx") or {}
    fx_days = sorted(fx)
    names = data.get("names") or {}
    allm = market == "all"
    src = data.get("trades", []) + live_rows(data)      # 과거 재현 + 실시간 기록 (계속 이어 붙음)
    rows = [dict(t) for t in src if (allm or t["m"] == market) and (not ticker or t["t"] == ticker)]
    for t in rows:                                       # 시장마다 시각 기준이 달라 '전체'는 한국 시간으로 맞춘다
        t["kb"], t["ks"] = to_kst(t["buy_ts"], t["m"]), to_kst(t["sell_ts"], t["m"])
        t["day"] = t["kb"][:10] if allm else t["buy_ts"][:10]
    rows = [t for t in rows if (not d0 or t["day"] >= d0) and (not d1 or t["day"] <= d1)]
    rows.sort(key=lambda t: t["kb"])
    done, excluded, skipped = [], [], []
    cs = CS.settings()
    slots = max(1, int(slots or 1))
    per = capital / slots                                # 한 번에 slots 종목까지 · 돈은 똑같이 나눔
    active: list[str] = []
    for t in rows:
        mk = t["m"]
        cost = CS.pct(mk, cs) / 100                      # 내 실제 비용 (⚙️ 설정 · 미국은 수수료+SEC+미끄러짐+환전)
        rate = 1.0 if mk == "kr" else _fx_at(fx_days, fx, t["buy_ts"][:10])
        px_krw = t["buy"] * rate
        base = {**t, "name": names.get(t["t"], t["t"]), "rate": rate, "px_krw": px_krw}
        active = [e for e in active if e > t["kb"]]
        if len(active) >= slots:
            skipped.append(base)
            continue
        if mk == "crypto":
            spend = per / (1 + cost)
            if spend < MIN_COIN_ORDER:
                excluded.append(base)
                continue
            qty = spend / px_krw
        else:
            qty = math.floor(per / (px_krw * (1 + cost)))
            if qty < 1:
                excluded.append(base)
                continue
        invested = qty * px_krw
        fee = invested * cost
        pnl = qty * (t["sell"] - t["buy"]) * rate - fee
        done.append({**base, "qty": qty, "invested": invested, "fee": fee, "pnl": pnl,
                     "pct": pnl / capital * 100, "pct_trade": pnl / invested * 100 if invested else 0.0})
        active.append(t["ks"])
    # 날짜별
    by_day: dict[str, dict] = {}
    for x in done:
        d = by_day.setdefault(x["day"], {"date": x["day"], "n": 0, "pnl": 0.0, "win": 0})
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
               "days": len(daily), "day_win": (sum(d["pnl"] > 0 for d in daily) / len(daily)) if daily else None,
               "live_n": sum(1 for x in done if x.get("live")), "slots": slots, "from": d0 or (rows[0]["day"] if rows else None),
               "to": d1 or (rows[-1]["day"] if rows else None),
               "avg_win": (sum(x["pnl"] for x in done if x["pnl"] > 0) / wins) if wins else None,
               "avg_loss": (sum(x["pnl"] for x in done if x["pnl"] <= 0) / (n - wins)) if n - wins else None}
    return {"trades": done, "excluded": excluded, "skipped": skipped, "summary": summary, "daily": daily, "by_ticker": by_ticker}


# ---------------------------------------------------------------------------
# 매일 자동 갱신 (GitHub Actions dt-daily → dt_long.update 가 호출)
# ---------------------------------------------------------------------------

KEEP_DAYS = {"kr": 365, "us": 740, "crypto": 3500}   # dt_long.KEEP_DAYS 와 같게
KR_NAMES_FALLBACK: dict = {}


def rows_from_replay(market: str, trades: list[dict]) -> list[dict]:
    """TR._replay_one 결과 중 ✅ 확실 추천으로 체결·정리된 거래 → 모의 투자 행."""
    out = []
    for t in trades:
        if not t.get("sure") or t.get("side", "long") != "long" or not t.get("triggered"):
            continue
        if t.get("outcome") in (None, "open", "NOFILL") or t.get("fill_price") is None or t.get("exit_price") is None:
            continue
        sell_ts = t.get("exit_time") or t.get("trigger_time")
        out.append({"m": market, "t": t["ticker"], "buy_ts": str(t["trigger_time"])[:16], "sell_ts": str(sell_ts)[:16],
                    "buy": round(float(t["fill_price"]), 6), "sell": round(float(t["exit_price"]), 6),
                    "out": "T1" if t["outcome"] in ("T1", "T2") else t["outcome"], "r": t.get("r_multiple")})
    return out


def _fx_recent(days: int = 10) -> dict:
    try:
        import yfinance as yf
        h = yf.Ticker("KRW=X").history(period=f"{days}d")
        return {str(i.date()): round(float(v), 2) for i, v in h["Close"].items()}
    except Exception:  # noqa: BLE001
        return {}


def update_from(market: str, trades: list[dict], cut: str, names: dict | None = None, log=print) -> int:
    """cut(YYYY-MM-DD) 이후 그 시장의 모의 투자 행을 새 재현 결과로 교체 · 보관 기간(KEEP_DAYS) 넘은 행 삭제 · 환율·이름 보충. 추가된 행 수."""
    data = json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {"fx": {}, "trades": [], "names": {}}
    new = rows_from_replay(market, trades)
    keep = [x for x in data.get("trades", []) if not (x["m"] == market and x["buy_ts"][:10] >= cut)]
    rows = sorted(keep + new, key=lambda x: x["buy_ts"])
    if rows:
        import datetime as _dt
        oldest = (_dt.date.fromisoformat(rows[-1]["buy_ts"][:10]) - _dt.timedelta(days=KEEP_DAYS.get(market, 365))).isoformat()
        rows = [x for x in rows if x["m"] != market or x["buy_ts"][:10] >= oldest]
    fx = {**(data.get("fx") or {}), **_fx_recent()}
    nm = data.get("names") or {}
    for x in new:
        if x["t"] not in nm:
            nm[x["t"]] = (names or {}).get(x["t"]) or x["t"]
    data.update(generated=datetime.now().isoformat(timespec="seconds"), fx=fx, trades=rows, names=nm)
    PATH.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _CACHE["mtime"] = None
    log(f"모의 투자 {market}: 최근 ✅ {len(new)}건 반영 · 보관 {sum(x['m'] == market for x in rows)}건")
    return len(new)

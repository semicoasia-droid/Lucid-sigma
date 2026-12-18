"""한국 하락 출발 반등 — 모의투자 규칙 (2026-12-18)

근거: data_raw/scripts/gen11.py (kr) — 네이버 일봉 2014~2026 · 거래대금 상위 225종목 · 롱만.
      약 19만 가지 규칙을 2014~2022 로 고르고 2023~2024 로 확인 → 2025~2026 에서 한 번 시험.
      비슷한 '하락 출발 반등' 규칙 416개 중 98% 가 2025~26 에도 수익 · 99% 가 같은 시각 아무 종목이나 산 것(기준선)보다 나았음.
      거래당 (왕복 0.25% 뺀 값) 2014~22 +0.50% · 2023~24 +0.94% · 2025~26 +0.94% (기준선 -0.34%).
      ⚠️ 시가(09:00 동시호가)에 사야 함 — 1분봉 확인(393종목 1년, 비용 뺀 거래당): 09:00 +0.56% · 09:05 +0.48% · 09:15 +0.42% · 10:00 +0.10% (data_raw/kr_w1/_check.out). 지금 종목 목록이라 생존 편향이 조금 섞임.
규칙 (매일 09:00 시가에 한 번):
  ① 시가가 어제 종가보다 평소 하루 변동폭(ATR14)의 0.5배 넘게 낮게 시작 (하락 출발)
  ② 어제도 변동폭의 0.5배 넘게 떨어짐 · 어제 종가가 200일 평균 위 (큰 흐름은 상승)
  ③ 가격 1,000원 이상 · 최근 20일 하루 거래대금 50억 원 이상
  ④ 통과 종목 중 평소 변동폭(ATR ÷ 가격)이 가장 큰 1종목을 시가에 매수
  ⑤ 목표 = 매수가 + 1 ATR (닿으면 매도) · 못 닿으면 그날 종가(15:30)에 매도 — 당일 정리 · 손절 없음
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from . import daytrade_data as DT

RULE = {"z_max": -0.5, "yz_max": -0.5, "trend": 200, "price_min": 1000, "dv_min": 5e9, "top": 1, "tgt_atr": 1.0, "rank": "atrp"}
OUT = Path(__file__).resolve().parent.parent / "data" / "kr_gapdn.json"
NAME = "하락 출발 반등"
_CACHE: dict = {"mtime": None, "v": {}}


def load() -> dict:
    try:
        m = OUT.stat().st_mtime
        if _CACHE["mtime"] != m:
            _CACHE.update(mtime=m, v=json.loads(OUT.read_text(encoding="utf-8")))
    except Exception:  # noqa: BLE001
        return {}
    return _CACHE["v"]


def universe() -> list[str]:
    return list(load().get("universe") or [])


def rt() -> float:
    from . import costs as CS
    return float(CS.pct("kr"))


def stats(trades: list[dict], rt_: float) -> dict:
    from . import us_gap as UG
    return UG.stats(trades, rt_)


def account(trades: list[dict], rt_: float, slots: int = 1) -> dict:
    from . import us_gap as UG
    return UG.account(trades, rt_, slots)


def ok(trades: list[dict] | None = None, rt_: float | None = None) -> bool:
    trades = trades if trades is not None else load().get("trades", [])
    rt_ = rt() if rt_ is None else rt_
    s = stats(trades, rt_)
    rec = [t for t in trades if t["d"] >= str((pd.Timestamp.now() - pd.Timedelta(days=730)).date())]
    r = stats(rec, rt_)
    return bool(s.get("n") and s["avg"] > 0 and (not r.get("n") or r["avg"] > 0))


def sim_row(t: dict) -> dict:
    """💰 모의 투자 행 (R = 1 ATR · 시각은 한국 시각)."""
    c0 = DT.COST_PCT["kr"] / 100
    R = max(t["atr"], 1e-9)
    return {"m": "kr", "t": t["t"], "buy_ts": t["buy_ts"], "sell_ts": t["sell_ts"], "buy": t["buy"], "sell": t["sell"],
            "out": "T1" if t["out"] == "TARGET" else "TIME", "r": round(((t["sell"] - t["buy"]) - c0 * t["buy"]) / R, 3),
            "gapdn": True, **({"live": True} if t.get("live") else {})}


def _daily(t: str) -> pd.DataFrame:
    """네이버 일봉 약 2년 (11년 재현과 같은 출처 · Yahoo 한국 일봉은 종가가 다를 때가 있음)."""
    code = t.split(".")[0]
    d1 = DT.now_kst().strftime("%Y%m%d")
    d0 = (DT.now_kst() - pd.Timedelta(days=760)).strftime("%Y%m%d")
    js = DT._json(f"{DT.NAVER_CHART}/domestic/item/{code}/day?startDateTime={d0}0000&endDateTime={d1}2359", "https://m.stock.naver.com/", 10)  # noqa: SLF001
    if not js or not isinstance(js, list):
        return pd.DataFrame()
    df = pd.DataFrame(js)
    d = pd.DataFrame({"open": pd.to_numeric(df["openPrice"], errors="coerce").values, "high": pd.to_numeric(df["highPrice"], errors="coerce").values,
                      "low": pd.to_numeric(df["lowPrice"], errors="coerce").values, "close": pd.to_numeric(df["closePrice"], errors="coerce").values,
                      "volume": pd.to_numeric(df["accumulatedTradingVolume"], errors="coerce").values},
                     index=pd.to_datetime(df["localDate"].astype(str), format="%Y%m%d"))
    d = d.dropna()
    d = d[(d["open"] > 0) & (d["close"] > 0)]
    return d[~d.index.duplicated(keep="last")].sort_index()


def _feats(d: pd.DataFrame, day: pd.Timestamp) -> dict | None:
    x = d[d.index < day]
    if len(x) < RULE["trend"] + 2:
        return None
    pc = x["close"].shift(1)
    tr = pd.concat([x["high"] - x["low"], (x["high"] - pc).abs(), (x["low"] - pc).abs()], axis=1).max(axis=1)
    c = x["close"]
    return {"pc": float(c.iloc[-1]), "atr": float(tr.iloc[-14:].mean()), "sma": float(c.iloc[-RULE["trend"]:].mean()),
            "r1": float(c.iloc[-1] / c.iloc[-2] - 1), "dv": float((x["close"] * x["volume"]).iloc[-20:].mean())}


def pick_day(day: pd.Timestamp, fr: dict) -> dict:
    """그날 09:00 판정. fr = {티커: 일봉 (그날 시가 포함)}."""
    day = pd.Timestamp(day).normalize()
    cands = []
    for t, d in fr.items():
        if d is None or d.empty or day not in d.index:
            continue
        f = _feats(d, day)
        if not f or f["atr"] <= 0:
            continue
        o = float(d.loc[day, "open"])
        atrp = f["atr"] / f["pc"]
        gap = o / f["pc"] - 1
        z, yz = gap / atrp, f["r1"] / atrp
        okk = bool(z <= RULE["z_max"] and yz <= RULE["yz_max"] and f["pc"] > f["sma"] and o >= RULE["price_min"]
                   and f["dv"] >= RULE["dv_min"] and abs(gap) < 0.3)
        cands.append({"t": t, "gap": round(gap * 100, 2), "z": round(z, 2), "yz": round(yz, 2), "atrp": round(atrp * 100, 2), "atr": f["atr"], "o": o, "ok": okk})
    cands.sort(key=lambda x: (not x["ok"], -x["atrp"]))
    ok_ = [x for x in cands if x["ok"]]
    if not ok_:
        return {"day": str(day.date()), "cands": cands, "picks": [], "reason": "오늘은 쉼 — 조건에 맞게 하락 출발한 종목 없음"}
    return {"day": str(day.date()), "cands": cands, "picks": ok_[:RULE["top"]],
            "reason": " · ".join(f"{x['t']} (시가 {x['gap']:+.1f}%)" for x in ok_[:RULE["top"]]) + " 시가 매수"}


def trade(t: str, d: pd.DataFrame, day: pd.Timestamp, atr: float, done: bool = True) -> dict:
    """일봉으로: 시가 매수 → 고가가 목표(+1 ATR)에 닿으면 목표가 매도 · 아니면 종가. done=False 면 장중 (OPEN · 지금가)."""
    day = pd.Timestamp(day).normalize()
    r = d.loc[day]
    e = float(r["open"]); tg = e + RULE["tgt_atr"] * atr
    base = {"d": str(day.date()), "t": t, "buy_ts": f"{day.date()} 09:00", "buy": e, "tgt": round(tg, 2), "atr": round(atr, 2)}
    if float(r["high"]) >= tg:
        return {**base, "sell": tg, "sell_ts": f"{day.date()} 15:30", "out": "TARGET", "gross": round((tg / e - 1) * 100, 3)}
    px = float(r["close"])
    if not done:
        return {**base, "sell": px, "sell_ts": None, "out": "OPEN", "gross": round((px / e - 1) * 100, 3)}
    return {**base, "sell": px, "sell_ts": f"{day.date()} 15:30", "out": "TIME", "gross": round((px / e - 1) * 100, 3)}


def replay(days: int = 5, log=print) -> list[dict]:
    tick = universe()
    r, _ = DT.gather({t: (_daily, t) for t in tick}, 120)
    fr = {t: r.get(t) for t in tick}
    now = DT.now_kst().replace(tzinfo=None)
    alld = sorted({d for x in fr.values() if isinstance(x, pd.DataFrame) and len(x) for d in x.index[-days - 2:]})
    alld = [d for d in alld if d <= pd.Timestamp(now.date())][-days:]
    out = []
    for d in alld:
        s = pick_day(d, fr)
        fin = d < pd.Timestamp(now.date()) or now.hour * 100 + now.minute >= 1535
        for p in s["picks"]:
            x = trade(p["t"], fr[p["t"]], d, p["atr"], fin)
            out.append({**x, "gap": p["gap"], "z": p["z"], "live": True})
    log(f"한국 하락 출발 반등 최근 {len(alld)}일 재현: {len(out)}건")
    return out


def live(days: int = 2) -> dict:
    tr = replay(days, log=lambda *a: None)
    now = DT.now_kst()
    return {"open": [t for t in tr if t["out"] == "OPEN"], "today": [t for t in tr if t["d"] == str(now.date())],
            "done": [t for t in tr if t["out"] != "OPEN"][-3:], "now": now.strftime("%Y-%m-%d %H:%M")}


def update(days: int = 6, log=print) -> int:
    new = replay(days, log)
    js = load() or {"rule": RULE, "trades": []}
    js = {**js, "trades": list(js.get("trades", []))}
    bt_end = js.get("bt_end") or max((t["d"] for t in js["trades"] if not t.get("live")), default="")
    new = [t for t in new if t["d"] > bt_end and t["out"] != "OPEN"]
    cut = min((t["d"] for t in new), default=None)
    if cut:
        js["trades"] = sorted([t for t in js["trades"] if not (t.get("live") and t["d"] >= cut)] + new, key=lambda t: (t["d"], t["t"]))
        js["live_from"] = js.get("live_from") or cut
    js["asof"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    OUT.write_text(json.dumps(js, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _CACHE["mtime"] = None
    try:
        from . import dt_sim as SIM
        SIM.replace_rows("kr", [sim_row(t) for t in js["trades"] if t["out"] != "OPEN"], log=log, names=js.get("names"))
    except Exception as e:  # noqa: BLE001
        log(f"모의 투자 한국 갱신 실패: {e}")
    return len(new)


if __name__ == "__main__":
    update()

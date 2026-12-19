"""한국 깊은 하락 출발 반등 — 자동매매 규칙 (2026-12-19 · 예전 '하락 출발 반등' 225종목 규칙을 바꿈)

근거: data_raw/scripts/max_gapdn.py · max_check.py — 코스피·코스닥 전 종목 2014~2026 (상장폐지 373종목 포함 · 그날 기준 → 생존 편향 없음).
      1,728가지 변형을 2014~2022 로 고르고 2023~24 로 확인 → 2025~26 시험. 이웃 변형도 모든 시기에 좋았음.
      계좌(1종목 · 복리 · 왕복 0.25%): 2014~22 연 +83% (낙폭 36%) · 2023~24 +68% (27%) · 2025~26 +72% (29%) · 2014~2026 13년 모두 플러스.
      체결이 나빠도(매수 +0.2% · 손절 −0.5%) 연 +40~50%. 예전 규칙은 같은 조건에서 연 +1~27%.
규칙 (매일 09:00 시가에 한 번):
  ① 시가가 어제 종가보다 평소 하루 변동폭(ATR14)의 1배 넘게 낮게 시작 (깊은 하락 출발)
  ② 어제도 변동폭의 0.5배 넘게 떨어짐
  ③ 가격 1,000원 이상 · 최근 20일 하루 거래대금 50억 원 이상 (코스피·코스닥 전 종목, ETF 제외)
  ④ 통과 종목 중 가장 깊게 떨어져 시작한(변동폭 대비) 1종목을 시가에 매수
  ⑤ 목표 = 매수가 + 1.5 ATR · 손절 = 매수가 − 1.5 ATR · 둘 다 아니면 그날 종가(15:30)에 매도 — 당일 정리
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import daytrade_data as DT

RULE = {"z_max": -1.0, "yz_max": -0.5, "trend": 0, "price_min": 1000, "dv_min": 5e9, "top": 1, "tgt_atr": 1.5, "stop_atr": 1.5, "rank": "z",
        "universe": "all"}
OUT = Path(__file__).resolve().parent.parent / "data" / "kr_gapdn.json"
NAME = "깊은 하락 출발 반등"
HIST_DAYS = 90                     # 전 종목 일봉은 최근 90일만 (약 60거래일) (ATR14 · 거래대금 20일 · 200일선 조건 없음)
_LIST: dict = {"day": None, "v": {}}
_HIST: dict = {"day": None, "fr": {}}
_CACHE: dict = {"mtime": None, "v": {}}


def load() -> dict:
    try:
        m = OUT.stat().st_mtime
        if _CACHE["mtime"] != m:
            _CACHE.update(mtime=m, v=json.loads(OUT.read_text(encoding="utf-8")))
    except Exception:  # noqa: BLE001
        return {}
    return _CACHE["v"]


def market_list() -> dict[str, str]:
    """코스피 · 코스닥 전 종목 {티커(.KS/.KQ): 이름} — 네이버 공개 목록 (열쇠 없음 · ETF·ETN 제외). 하루 한 번만 받음."""
    today = DT.now_kst().date()
    if _LIST["day"] == today and _LIST["v"]:
        return _LIST["v"]
    out: dict[str, str] = {}
    for mk, sfx in (("KOSPI", "KS"), ("KOSDAQ", "KQ")):
        for pg in range(1, 40):
            js = DT._json(f"https://m.stock.naver.com/api/stocks/marketValue/{mk}?page={pg}&pageSize=100", "https://m.stock.naver.com/", 10)  # noqa: SLF001
            st = (js or {}).get("stocks") or [] if isinstance(js, dict) else []
            if not st:
                break
            for x in st:
                if x.get("stockEndType") == "stock" and x.get("itemCode"):
                    out[f"{x['itemCode']}.{sfx}"] = x.get("stockName") or x["itemCode"]
    if len(out) > 1000:
        _LIST.update(day=today, v=out)
        return out
    return _LIST["v"] or {t: (load().get("names") or {}).get(t, t) for t in (load().get("universe") or [])}


def universe() -> list[str]:
    return list(market_list())


def names() -> dict[str, str]:
    return {**(load().get("names") or {}), **market_list()}


def opens_now(tickers: list[str]) -> dict[str, dict]:
    """오늘 정규장 시가 · 고가 · 저가 · 현재가를 한 번에 (네이버 공개 실시간 · 열쇠 없음 · 100종목씩 묶어서).
    오늘 거래된 값만 (장 시작 전 · 휴장일이면 비어 있음). {티커: {open, high, low, price}}"""
    today = DT.now_kst().strftime("%Y-%m-%d")
    out: dict[str, dict] = {}
    by = {t.split(".")[0]: t for t in tickers}
    codes = list(by)
    def num(v) -> float:
        try:
            return float(str(v or 0).replace(",", "") or 0)
        except ValueError:                      # 거래 없으면 "-"
            return 0.0
    for i in range(0, len(codes), 100):
        js = DT._json("https://polling.finance.naver.com/api/realtime/domestic/stock/" + ",".join(codes[i:i + 100]), None, 8)  # noqa: SLF001
        for x in (js or {}).get("datas") or [] if isinstance(js, dict) else []:
            o = num(x.get("openPrice"))
            if o > 0 and str(x.get("localTradedAt", ""))[:10] == today and x.get("itemCode") in by:
                out[by[x["itemCode"]]] = {"open": o, "high": num(x.get("highPrice")), "low": num(x.get("lowPrice")), "price": num(x.get("closePrice"))}
    return out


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
            "out": {"TARGET": "T1", "STOP": "STOP"}.get(t["out"], "TIME"), "r": round(((t["sell"] - t["buy"]) - c0 * t["buy"]) / R, 3),
            "gapdn": True, **({"live": True} if t.get("live") else {})}


def _daily(t: str, days: int = HIST_DAYS) -> pd.DataFrame:
    """네이버 일봉 (재현과 같은 출처 · Yahoo 한국 일봉은 종가가 다를 때가 있음). 기본 최근 60일."""
    code = t.split(".")[0]
    d1 = DT.now_kst().strftime("%Y%m%d")
    d0 = (DT.now_kst() - pd.Timedelta(days=days)).strftime("%Y%m%d")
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
    if len(x) < max(RULE["trend"], 20) + 2:
        return None
    pc = x["close"].shift(1)
    tr = pd.concat([x["high"] - x["low"], (x["high"] - pc).abs(), (x["low"] - pc).abs()], axis=1).max(axis=1)
    c = x["close"]
    return {"pc": float(c.iloc[-1]), "atr": float(tr.iloc[-14:].mean()), "sma": float(c.iloc[-RULE["trend"]:].mean()) if RULE["trend"] else 0.0,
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
        okk = bool(z <= RULE["z_max"] and yz <= RULE["yz_max"] and (not RULE["trend"] or f["pc"] > f["sma"]) and o >= RULE["price_min"]
                   and f["dv"] >= RULE["dv_min"] and abs(gap) < 0.3)
        cands.append({"t": t, "gap": round(gap * 100, 2), "z": round(z, 2), "yz": round(yz, 2), "atrp": round(atrp * 100, 2), "atr": f["atr"], "o": o, "ok": okk})
    cands.sort(key=lambda x: (not x["ok"], x["z"] if RULE["rank"] == "z" else -x["atrp"]))
    ok_ = [x for x in cands if x["ok"]]
    if not ok_:
        return {"day": str(day.date()), "cands": cands, "picks": [], "reason": "오늘은 쉼 — 조건에 맞게 하락 출발한 종목 없음"}
    return {"day": str(day.date()), "cands": cands, "picks": ok_[:RULE["top"]],
            "reason": " · ".join(f"{x['t']} (시가 {x['gap']:+.1f}%)" for x in ok_[:RULE["top"]]) + " 시가 매수"}


def trade(t: str, d: pd.DataFrame, day: pd.Timestamp, atr: float, done: bool = True) -> dict:
    """일봉으로: 시가 매수 → 저가가 손절(−1.5 ATR)에 닿으면 손절 (같은 날 목표도 닿았으면 손절 먼저 · 보수적)
    · 고가가 목표(+1.5 ATR)에 닿으면 목표가 · 아니면 종가. done=False 면 장중 (OPEN · 지금가)."""
    day = pd.Timestamp(day).normalize()
    r = d.loc[day]
    e = float(r["open"]); tg = e + RULE["tgt_atr"] * atr; sp = e - RULE.get("stop_atr", 0) * atr if RULE.get("stop_atr") else None
    base = {"d": str(day.date()), "t": t, "buy_ts": f"{day.date()} 09:00", "buy": e, "tgt": round(tg, 2), "atr": round(atr, 2),
            **({"stop": round(sp, 2)} if sp else {})}
    if sp and float(r["low"]) <= sp:
        return {**base, "sell": round(sp, 2), "sell_ts": f"{day.date()} 15:30", "out": "STOP", "gross": round((sp / e - 1) * 100, 3)}
    if float(r["high"]) >= tg:
        return {**base, "sell": tg, "sell_ts": f"{day.date()} 15:30", "out": "TARGET", "gross": round((tg / e - 1) * 100, 3)}
    px = float(r["close"])
    if not done:
        return {**base, "sell": px, "sell_ts": None, "out": "OPEN", "gross": round((px / e - 1) * 100, 3)}
    return {**base, "sell": px, "sell_ts": f"{day.date()} 15:30", "out": "TIME", "gross": round((px / e - 1) * 100, 3)}


def history_all(log=print) -> dict:
    """전 종목 최근 60일 일봉 — 하루에 한 번만 받음 (약 2,500종목 · 네이버 공개 · 열쇠 없음)."""
    today = DT.now_kst().date()
    if _HIST["day"] == today and _HIST["fr"]:
        return _HIST["fr"]
    tick = universe()
    r, _ = DT.gather({t: (_daily, t) for t in tick}, 300)
    fr = {t: v for t, v in r.items() if isinstance(v, pd.DataFrame) and len(v)}
    log(f"전 종목 일봉 {len(fr)}/{len(tick)}")
    if len(fr) > 0.8 * len(tick):
        _HIST.update(day=today, fr=fr)
    return fr


def with_today(fr: dict, day: pd.Timestamp) -> dict:
    """오늘 일봉이 아직 없으면 (장중) 어제 조건을 통과한 후보만 네이버 실시간으로 오늘 시가 · 고가 · 저가 · 지금가를 붙임."""
    day = pd.Timestamp(day).normalize()
    pre = []
    for t, d in fr.items():
        if day in d.index:
            continue
        f = _feats(d, day)
        if f and f["atr"] > 0 and f["r1"] / (f["atr"] / f["pc"]) <= RULE["yz_max"] and f["dv"] >= RULE["dv_min"]:
            pre.append(t)
    if not pre:
        return fr
    now = opens_now(pre)
    out = dict(fr)
    for t, q in now.items():
        row = pd.DataFrame({"open": [q["open"]], "high": [q["high"]], "low": [q["low"]], "close": [q["price"]], "volume": [0.0]}, index=[day])
        out[t] = pd.concat([fr[t][fr[t].index < day], row])
    return out


def replay(days: int = 5, log=print) -> list[dict]:
    fr = history_all(log)
    now = DT.now_kst().replace(tzinfo=None)
    today = pd.Timestamp(now.date())
    if now.weekday() < 5 and now.hour * 100 + now.minute >= 900:
        fr = with_today(fr, today)
    alld = sorted({d for x in fr.values() for d in x.index[-days - 2:]})
    alld = [d for d in alld if d <= today][-days:]
    out = []
    for d in alld:
        s = pick_day(d, fr)
        fin = d < today or now.hour * 100 + now.minute >= 1535
        for p in s["picks"]:
            x = trade(p["t"], fr[p["t"]], d, p["atr"], fin)
            out.append({**x, "gap": p["gap"], "z": p["z"], "live": True})
    log(f"한국 깊은 하락 출발 반등 최근 {len(alld)}일 재현: {len(out)}건")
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
        try:
            nm = names()
            js["names"] = {**(js.get("names") or {}), **{t["t"]: nm.get(t["t"], t["t"]) for t in new}}
        except Exception:  # noqa: BLE001
            pass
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

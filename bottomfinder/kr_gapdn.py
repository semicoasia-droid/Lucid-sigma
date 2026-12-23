"""한국 깊은 하락 출발 반등 — 자동매매 규칙 (2026-12-19 · 예전 '하락 출발 반등' 225종목 규칙을 바꿈)

근거: data_raw/scripts/max_gapdn.py · max_check.py — 코스피·코스닥 전 종목 2014~2026 (상장폐지 373종목 포함 · 그날 기준 → 생존 편향 없음).
      1,728가지 변형을 2014~2022 로 고르고 2023~24 로 확인 → 2025~26 시험. 이웃 변형도 모든 시기에 좋았음.
      [바꾸기 전 1배 규칙 때 계산한 숫자] 계좌(1종목 · 복리 · 왕복 0.25%): 2014~22 연 +83% (낙폭 36%) · 2023~24 +68% (27%) · 2025~26 +72% (29%) · 2014~2026 13년 모두 플러스.
      체결이 나빠도(매수 +0.2% · 손절 −0.5%) 연 +40~50%. 예전 규칙은 같은 조건에서 연 +1~27%.
2026-12-23 바꿈 (data_raw/scripts/best/): ① 1배 → 1.25배 · ②-2 어제 거래대금이 평소(20일)의 1.2배 이하. 48만 8,880가지를 2022년까지로 고르고 2023~26 으로 확인.
      같은 조건(왕복 0.25% + 매수·종가 0.1% + 손절 0.3% 나쁜 체결)에서 연 +30% → +61%, 최대 낙폭 51% → 25%. 어제 거래가 많았던 쪽은 모든 시기에 손실.
규칙 (매일 09:00 시가에 한 번):
  ① 시가가 어제 종가보다 평소 하루 변동폭(ATR14)의 1.25배 넘게 낮게 시작 (깊은 하락 출발)
  ② 어제도 변동폭의 0.5배 넘게 떨어짐
  ②-2 어제 거래대금이 최근 20일 평균의 1.2배 이하 (거래가 터지며 떨어진 종목은 더 떨어지기 쉬움)
  ③ 가격 1,000원 이상 · 최근 20일 하루 거래대금 50억 원 이상 (코스피·코스닥 전 종목, ETF 제외)
  ④ 통과 종목 중 가장 깊게 떨어져 시작한(변동폭 대비) 1종목을 시가에 매수
  ④-2 어제보다 28% 넘게 빠져 시작한 종목(하한가 근처)은 안 사고 다음 순위 (2026-12-23 · 자동매매 설정 skip_limit_down 과 같음)
  ⑤ 목표 = 매수가 + 1.5 ATR · 손절 = 매수가 − 1.5 ATR · 둘 다 아니면 그날 종가(15:30)에 매도 — 당일 정리
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import daytrade_data as DT

RULE = {"z_max": -1.25, "rv_max": 1.2, "yz_max": -0.5, "trend": 0, "price_min": 1000, "dv_min": 5e9, "top": 1, "tgt_atr": 1.5, "stop_atr": 1.5, "rank": "z",
        "gap_min": -0.28, "universe": "all"}         # gap_min = 이보다 더 빠져 시작하면 안 삼 (하한가 근처 — 그날 못 팔 수 있음)
LOCK = -0.285                       # 종가가 어제보다 이만큼 넘게 빠졌고 그날 저가와 같으면 = 하한가에 묶여 못 팖
OUT = Path(__file__).resolve().parent.parent / "data" / "kr_gapdn.json"
NAME = "깊은 하락 출발 반등"
HIST_DAYS = 90                     # 전 종목 일봉은 최근 90일만 (약 60거래일) (ATR14 · 거래대금 20일 · 200일선 조건 없음)
_LIST: dict = {"day": None, "v": {}}
_HIST: dict = {"day": None, "fr": {}}
_CACHE: dict = {"mtime": None, "v": {}}
REG_FROM = pd.Timestamp("2026-09-14")   # 이날부터 16:00~20:00 애프터마켓 → 네이버 일봉의 종가 · 고가 · 저가에 저녁 값이 섞임 (정규장 값으로 고쳐 씀)
REG_NEED = 17                           # 판정에 쓰는 최근 거래일 (ATR14 + 어제 · 그제) — 이만큼은 꼭 정규장 값이어야 함
SESSION: dict = {"2026-11-19": ((10, 0), (16, 30)), "2027-01-04": ((10, 0), (15, 30))}   # 늦게 여는 날 (공지된 것)


def session(day) -> tuple[tuple[int, int], tuple[int, int]]:
    """그날 정규장 (여는 시각, 닫는 시각). 해마다 첫 거래일은 10시에 엶 · 그 밖의 특별한 날은 SESSION 에 적음."""
    d = pd.Timestamp(day)
    k = str(d.date())
    if k in SESSION:
        return SESSION[k]
    first = pd.bdate_range(f"{d.year}-01-02", periods=1)[0]
    return ((10, 0) if d.normalize() == first else (9, 0)), (15, 30)


def load() -> dict:
    """과거 성적 파일. 깨졌으면 예비 파일(.bak)을 씀."""
    try:
        m = OUT.stat().st_mtime
        if _CACHE["mtime"] != m:
            from . import us_gap as UG
            _CACHE.update(mtime=m, v=UG.read_results(OUT))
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
            for _ in range(3):
                js = DT._json(f"https://m.stock.naver.com/api/stocks/marketValue/{mk}?page={pg}&pageSize=100", "https://m.stock.naver.com/", 10)  # noqa: SLF001
                if js is not None:
                    break
                time.sleep(1)
            if js is None:                                  # 한 쪽을 못 받음 → 잘린 목록으로 고르지 않게
                if _LIST["v"]:
                    return _LIST["v"]
                raise RuntimeError("종목 목록을 다 받지 못함")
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
    try:
        live = market_list()
    except RuntimeError:
        live = {}
    return {**(load().get("names") or {}), **live}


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
                px, ch = num(x.get("closePrice")), num(x.get("compareToPreviousClosePriceRaw") or x.get("compareToPreviousClosePrice"))
                out[by[x["itemCode"]]] = {"open": o, "high": num(x.get("highPrice")), "low": num(x.get("lowPrice")), "price": px,
                                          "base": px - ch if px > 0 and x.get("compareToPreviousClosePrice") not in (None, "") else 0.0}   # base = 오늘 기준가 (어제 정규장 종가)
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


def _minute_days(t: str) -> dict:
    """네이버 1분봉 (최근 약 6거래일) → {날짜: (시, 고, 저, 종)} 정규장만. 종가 = 장 마감 동시호가 값."""
    now = DT.now_kst()
    d0 = (now - pd.Timedelta(days=14)).strftime("%Y%m%d")
    js = DT._json(f"{DT.NAVER_CHART}/domestic/item/{t.split('.')[0]}/minute?startDateTime={d0}0900&endDateTime={now:%Y%m%d}2000", "https://m.stock.naver.com/", 10)  # noqa: SLF001
    by: dict = {}
    for x in js if isinstance(js, list) else []:
        s = str(x.get("localDateTime", ""))
        by.setdefault(s[:8], []).append((int(s[8:12]), x.get("openPrice"), x.get("highPrice"), x.get("lowPrice"), x.get("currentPrice")))
    out = {}
    for d, v in by.items():
        day = pd.Timestamp(d)
        (h0, m0), (h1, m1) = session(day)
        if day.date() == now.date() and (now.hour, now.minute) <= (h1, m1):
            continue                                                   # 아직 장이 안 끝난 오늘은 뺌
        v = [r for r in v if h0 * 100 + m0 <= r[0] <= h1 * 100 + m1 and all(isinstance(z, (int, float)) and z > 0 for z in r[1:])]
        if v:
            v.sort(key=lambda r: r[0])
            out[day] = (float(v[0][1]), float(max(r[2] for r in v)), float(min(r[3] for r in v)), float(v[-1][4]))
    return out


def _yahoo_days(t: str) -> dict:
    """Yahoo 일봉 → {날짜: (시, 고, 저, 종)} — 한국 정규장 값 (2026-12 네이버 분봉과 모두 일치 확인)."""
    js = DT._json(f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?interval=1d&range=6mo", None, 10)  # noqa: SLF001
    out = {}
    try:
        r = js["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        for i, ts in enumerate(r["timestamp"]):
            v = [q[k][i] for k in ("open", "high", "low", "close")]
            if all(isinstance(z, (int, float)) and z > 0 for z in v):
                out[(pd.Timestamp(ts, unit="s") + pd.Timedelta(hours=9)).normalize()] = tuple(float(z) for z in v)
    except Exception:  # noqa: BLE001
        pass
    return out


def _derived_close(t: str) -> dict:
    """네이버 '전일 대비'를 거꾸로 계산한 정규장 종가 {날짜: 종가} (마지막 날은 없음) — Yahoo 가 안 될 때."""
    js = DT._json(f"https://m.stock.naver.com/api/stock/{t.split('.')[0]}/price?pageSize=60&page=1", "https://m.stock.naver.com/", 10)  # noqa: SLF001
    out = {}
    try:
        f = lambda s: float(str(s).replace(",", ""))  # noqa: E731
        for a, b in zip(js, js[1:]):
            out[pd.Timestamp(b["localTradedAt"][:10])] = f(a["closePrice"]) - f(a["compareToPreviousClosePrice"])
    except Exception:  # noqa: BLE001
        pass
    return out


def regular(t: str, d: pd.DataFrame) -> pd.DataFrame:
    """네이버 일봉 d 의 2026-09-14 뒤 값을 정규장 값으로 고침. 판정에 쓰는 최근 날을 하나라도 확인 못 하면 빈 표
    (틀린 종가로 사지 않게)."""
    now = DT.now_kst()
    today = pd.Timestamp(now.date())
    need = [x for x in d.index if x >= REG_FROM and not (x == today and (now.hour, now.minute) <= session(x)[1])]
    if not need:
        return d
    m = _minute_days(t)
    y = _yahoo_days(t) if any(x not in m for x in need) else {}
    c = _derived_close(t) if any(x not in m and x not in y for x in need[-REG_NEED:]) else {}
    d = d.astype(float).copy()
    bad = []
    for x in need:
        o = float(d.at[x, "open"])
        v = m.get(x) or y.get(x)
        if v and abs(v[0] / o - 1) > 0.03:                              # 액면분할 등으로 두 자료의 값 단위가 다름 → 안 믿음
            v = None
        if v:
            d.loc[x, ["high", "low", "close"]] = v[1:]
        elif c.get(x, 0) > 0:
            d.at[x, "close"] = c[x]
        else:
            bad.append(x)
    return pd.DataFrame() if set(bad) & set(need[-REG_NEED:]) else d


def _feats(d: pd.DataFrame, day: pd.Timestamp) -> dict | None:
    x = d[d.index < day]
    if len(x) < max(RULE["trend"], 20) + 2:
        return None
    pc = x["close"].shift(1)
    tr = pd.concat([x["high"] - x["low"], (x["high"] - pc).abs(), (x["low"] - pc).abs()], axis=1).max(axis=1)
    c = x["close"]
    dv = x["close"] * x["volume"]
    return {"pc": float(c.iloc[-1]), "atr": float(tr.iloc[-14:].mean()), "sma": float(c.iloc[-RULE["trend"]:].mean()) if RULE["trend"] else 0.0,
            "r1": float(c.iloc[-1] / c.iloc[-2] - 1), "dv": float(dv.iloc[-20:].mean()), "rv": float(dv.iloc[-1] / max(float(dv.iloc[-20:].mean()), 1e-9))}      # rv = 어제 거래대금 ÷ 20일 평균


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
                   and f["dv"] >= RULE["dv_min"] and f["rv"] <= RULE["rv_max"] and abs(gap) < 0.3 and gap > RULE["gap_min"])
        cands.append({"t": t, "gap": round(gap * 100, 2), "z": round(z, 2), "yz": round(yz, 2), "atrp": round(atrp * 100, 2), "atr": f["atr"], "o": o, "ok": okk, "_z": z, "_a": atrp})
    cands.sort(key=lambda x: (not x["ok"], x["_z"] if RULE["rank"] == "z" else -x["_a"]))      # 반올림 안 한 값으로 (동점 오판 방지 · 실전과 같은 순서)
    for x in cands:
        x.pop("_z"), x.pop("_a")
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


def unlock(x: dict, d: pd.DataFrame) -> dict:
    """종가 매도로 나온 거래 x 가 하한가에 묶인 날이면 실제처럼 고침: 그날은 못 팔고, 풀린 첫 거래일 시가에 판 것으로.
    아직 안 풀렸으면 OPEN (다음 갱신 때 다시 계산)."""
    day = pd.Timestamp(x["d"])
    prev = d[d.index < day]
    if x["out"] != "TIME" or prev.empty:
        return x
    r, pc = d.loc[day], float(prev["close"].iloc[-1])
    last = float(r["close"])
    if not (last <= float(r["low"]) * 1.0001 and last / pc - 1 <= LOCK):
        return x
    for k, q in d[d.index > day].iterrows():
        if not float(q["volume"]) > 0:                                     # 거래정지
            continue
        if float(q["high"]) <= float(q["low"]) * 1.0001 and float(q["close"]) / last - 1 <= LOCK:
            last = float(q["close"])                                      # 하루 종일 하한가 → 또 못 팖
            continue
        o = float(q["open"])
        return {**x, "sell": o, "sell_ts": f"{k.date()} 09:00", "gross": round((o / x["buy"] - 1) * 100, 3), "late": True}
    return {**x, "sell": last, "sell_ts": None, "out": "OPEN", "gross": round((last / x["buy"] - 1) * 100, 3), "late": True}


def _pmap(fn, jobs: dict, timeout: float) -> dict:
    """{이름: 인자들} 을 동시에 받아 {이름: 값} (실패 · 시간 초과는 빠짐 · 예전 값을 대신 쓰지 않음)."""
    from concurrent.futures import ThreadPoolExecutor, wait
    ex = ThreadPoolExecutor(max_workers=20, thread_name_prefix="krday")
    fs = {k: ex.submit(fn, *a) for k, a in jobs.items()}
    wait(list(fs.values()), timeout=timeout)
    ex.shutdown(wait=False, cancel_futures=True)
    return {k: f.result() for k, f in fs.items() if f.done() and not f.cancelled() and f.exception() is None}


def history_all(log=print) -> dict:
    """전 종목 최근 60일 일봉 — 하루에 한 번만 받음 (약 2,500종목 · 네이버 공개 · 열쇠 없음)."""
    now = DT.now_kst()
    today = (now.date(), (now.hour, now.minute) > session(now.date())[1])      # 장이 끝나면 오늘 값까지 다시 받음
    if _HIST["day"] != today:
        _HIST.update(day=today, fr={}, raw={}, fix={})
    if _HIST["fr"]:
        return _HIST["fr"]
    tick = universe()
    need = [t for t in tick if t not in _HIST["raw"]]
    if len(need) > 0.02 * len(tick):                        # 처음이거나 덜 받았으면 못 받은 것만 다시
        r = _pmap(_daily, {t: (t,) for t in need}, 300)
        fr = {**_HIST["raw"], **{t: v for t, v in r.items() if isinstance(v, pd.DataFrame) and len(v)}}
        log(f"전 종목 일봉 {len(fr)}/{len(tick)}")
        if len(fr) > 0.8 * len(tick):
            _HIST["raw"] = fr
    else:
        fr = _HIST["raw"]
    # 거래대금이 규칙에 닿을 만한 종목만 정규장 값으로 고침 (전 종목은 요청이 너무 많음 · 나머지는 어차피 후보가 안 됨)
    liq = [t for t, d in fr.items() if d.index[-1] >= REG_FROM and float((d["close"] * d["volume"]).rolling(20, min_periods=5).mean().iloc[-60:].max()) >= 0.6 * RULE["dv_min"]]
    todo = [t for t in liq if t not in _HIST["fix"]]
    r = _pmap(regular, {t: (t, fr[t]) for t in todo}, 240)
    _HIST["fix"].update({t: v for t, v in r.items() if isinstance(v, pd.DataFrame) and len(v)})
    miss = [t for t in liq if t not in _HIST["fix"]]
    log(f"정규장 값 확인 {len(liq) - len(miss)}/{len(liq)}종목")
    if len(miss) > 0.1 * max(len(liq), 1):
        log("⚠️ 정규장 종가를 확인하지 못한 종목이 많아 쓰지 않음")
        return {}
    skip = set(miss)
    out = {t: _HIST["fix"].get(t, d) for t, d in fr.items() if t not in skip}
    if len(out) > 0.9 * len(tick):                          # 덜 받은 채로 굳히지 않음 → 다시 부르면 빠진 것만 더 받음
        _HIST["fr"] = out
    return out


def with_today(fr: dict, day: pd.Timestamp) -> dict:
    """오늘 일봉이 아직 없으면 (장중) 어제 조건을 통과한 후보만 네이버 실시간으로 오늘 시가 · 고가 · 저가 · 지금가를 붙임."""
    day = pd.Timestamp(day).normalize()
    pre = []
    for t, d in fr.items():
        if day in d.index:
            continue
        f = _feats(d, day)
        if f and f["atr"] > 0 and f["r1"] / (f["atr"] / f["pc"]) <= RULE["yz_max"] and f["dv"] >= RULE["dv_min"] and f["rv"] <= RULE["rv_max"]:
            pre.append(t)
    if not pre:
        return fr
    now = opens_now(pre)
    out = dict(fr)
    for t, q in now.items():
        row = pd.DataFrame({"open": [q["open"]], "high": [q["high"]], "low": [q["low"]], "close": [q["price"]], "volume": [0.0]}, index=[day])
        out[t] = pd.concat([fr[t][fr[t].index < day], row])
    return out


def replay(days: int = 5, log=print, fr: dict | None = None) -> list[dict]:
    fr = history_all(log) if fr is None else fr
    now = DT.now_kst().replace(tzinfo=None)
    today = pd.Timestamp(now.date())
    if now.weekday() < 5 and now.hour * 100 + now.minute >= 900:
        fr = with_today(fr, today)
    alld = sorted({d for x in fr.values() for d in x.index[-days - 2:]})
    alld = [d for d in alld if d <= today][-days:]
    out, free = [], pd.Timestamp(0)                                       # free = 묶인 종목을 판 날 (그 전에는 새로 안 삼)
    for d in alld:
        if d < free:
            continue
        s = pick_day(d, fr)
        fin = d < today or now.hour * 100 + now.minute >= 1535
        for p in s["picks"]:
            x = trade(p["t"], fr[p["t"]], d, p["atr"], fin)
            if fin:
                x = unlock(x, fr[p["t"]])
                if x.get("late"):
                    free = pd.Timestamp(x["sell_ts"][:10]) if x["sell_ts"] else pd.Timestamp.max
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
    from . import us_gap as UG
    js = load() or {"rule": RULE, "trades": []}
    if not js.get("trades") and OUT.exists() and OUT.stat().st_size > 10:
        raise RuntimeError("과거 성적 파일을 읽을 수 없어 덮어쓰지 않음")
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
    UG.write_results(OUT, js)
    _CACHE["mtime"] = None
    try:
        from . import dt_sim as SIM
        SIM.replace_rows("kr", [sim_row(t) for t in js["trades"] if t["out"] != "OPEN"], log=log, names=js.get("names"))
    except Exception as e:  # noqa: BLE001
        log(f"모의 투자 한국 갱신 실패: {e}")
    return len(new)


if __name__ == "__main__":
    update()

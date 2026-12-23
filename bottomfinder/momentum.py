"""🚀 성장주 모멘텀 — '모든 점수가 좋고, 지금 사기 좋은 자리' 순위.

대상(성장주): 최근 분기 매출 증가율 10% 이상 + 시가총액 하한 (야후 스크리너)

세 기둥(각 0~100)
  성장·품질 (p_growth) : 매출 성장률 30 · EPS 성장률 25 · 성장 대비 PER(PEG 근사) 20 · 수익성(영업이익률·ROE) 25
  추세 강도 (p_trend)  : 12-1개월 수익률 25 · Clenow 기울기×R² 25 · 지수 대비 상대강도 15 (대상 안 백분위)
                         + 1년 중 200일선 위 비율 10 · EMA50>EMA200 & 둘 다 상승 15 · 1년 최대낙폭 작음 10
  매수 타이밍 (p_timing): 상승 추세 안의 '건강한 눌림·수렴'을 높게 친다 (신고가 돌파 직후의 과열은 낮게)
                         EMA20/50 근처(ATR 단위 거리) 30 · RSI 40~58 로 식음(직전엔 강했음) 20
                         52주 고점 −5~−20% 20 · 변동성 수축 12 · 눌림 중 거래량 감소 10 · 반등 신호 8
                         × 관문: 200일선 아래/하락이면 크게 깎고, EMA50 에서 너무 멀거나 RSI>70 이면 절반

최종 점수 = 성장 30% + 추세 35% + 타이밍 35% − 60점에 못 미치는 기둥의 부족분 × 0.4
라벨: ✅ 매수 적기(세 기둥 모두 ≥60) · ⏳ 눌림 대기 · 🔥 과열 — 기다림 · ⚠️ 추세 약화 · ➖ 관망
결과는 momentum_<시장>.json 에 저장 (6시간 지나면 새로 계산).

하위 호환: rows 의 ticker·name·mcap·fpe·eps_g·score·rank·r12_1·r6·r3·rs12·near_high … 필드는 그대로 유지
(views/screener.py 가 score/fpe/eps_g 를 읽는다). score 는 이제 '최종 점수'.
"""
from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from . import technical as T
from .marketcap import US_EXCHANGES

ROOT = Path(__file__).resolve().parent.parent
INFO_CACHE = ROOT / ".momentum_info_cache.json"
INFO_TTL = 3 * 86400          # 재무 지표는 천천히 변하므로 3일 캐시

MARKETS = {
    # 시장: (야후 region, 시총 하한(현지통화), 벤치마크, 통화)
    "us": ("us", 5e9, "SPY", "USD"),
    "kr": ("kr", 1e12, "^KS11", "KRW"),
    "jp": ("jp", 3e11, "^N225", "JPY"),
    "cn": ("cn", 2e10, "000300.SS", "CNY"),
    "hk": ("hk", 2e10, "^HSI", "HKD"),
}
PILLAR_W = {"p_growth": 30, "p_trend": 35, "p_timing": 35}
PASS = 60                      # 모든 기둥이 이 점수 이상이면 '매수 적기'
LABELS = {"buy": "✅ 매수 적기", "wait": "⏳ 눌림 대기", "hot": "🔥 과열 — 기다림", "weak": "⚠️ 추세 약화", "skip": "➖ 관망"}
LABEL_COLOR = {"buy": "#00E676", "wait": "#FFD600", "hot": "#FF9100", "weak": "#5B9CFF", "skip": "#8B90A0"}

_DL_LOCK = threading.Lock()    # yf.download 는 외부 스레드 동시 호출이 안전하지 않다
_RUN: dict[str, threading.Thread] = {}
_RUN_LOCK = threading.Lock()
_LAST_TRY: dict[str, float] = {}   # 백그라운드 계산이 실패해도 30분 안에는 다시 시도하지 않는다
RETRY_SEC = 1800


# ---------------------------------------------------------------------------
# 1. 대상 · 가격 · 재무
# ---------------------------------------------------------------------------

def universe(market: str, max_n: int = 600) -> list[dict]:
    region, mc, _, _ = MARKETS[market]
    q = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", region]), yf.EquityQuery("gt", ["intradaymarketcap", mc]),
                               yf.EquityQuery("gt", ["quarterlyrevenuegrowth.quarterly", 10])])
    out, seen = [], set()
    for offset in range(0, max_n, 250):
        r = None
        for attempt in range(3):  # 야후가 가끔 401/429 로 막는다 → 잠깐 쉬고 재시도
            try:
                r = yf.screen(q, sortField="intradaymarketcap", sortAsc=False, size=250, offset=offset)
                break
            except Exception:
                time.sleep(2 + 3 * attempt)
        if r is None:
            break
        qs = r.get("quotes", [])
        for x in qs:
            nm = x.get("longName") or x.get("shortName") or x.get("symbol")
            if nm in seen or x.get("quoteType") not in (None, "EQUITY"):
                continue
            if market == "us" and ("." in x.get("symbol", "") or x.get("exchange") not in US_EXCHANGES):
                continue  # 장외(OTC) 해외주 제외
            seen.add(nm)
            eps_f, eps_t = x.get("epsForward"), x.get("epsTrailingTwelveMonths")
            out.append({"ticker": x["symbol"].replace(".", "-") if market == "us" else x["symbol"], "name": nm,
                        "mcap": x.get("marketCap"), "fpe": x.get("forwardPE"),
                        "eps_g": (eps_f / eps_t - 1) * 100 if eps_f and eps_t and eps_t > 0 else None})
        if len(qs) < 250:
            break
    return out


def _download(tickers: list[str], period: str, chunk: int = 200) -> dict[str, pd.DataFrame]:
    """{티커: OHLCV(소문자 열)} — deepscan 가격 캐시와 같은 형식(auto_adjust=False)."""
    out: dict[str, pd.DataFrame] = {}
    for i in range(0, len(tickers), chunk):
        part = tickers[i:i + chunk]
        try:
            with _DL_LOCK:
                data = yf.download(part, period=period, interval="1d", group_by="ticker", progress=False, threads=24,
                                   auto_adjust=False)
        except Exception:
            data = None
        if data is None or data.empty:
            continue
        for t in part:
            try:
                df = data[t] if isinstance(data.columns, pd.MultiIndex) else data
                df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna(subset=["close"])
                df.index = pd.to_datetime(df.index).tz_localize(None)
                if len(df):
                    out[t] = df
            except Exception:
                pass
    from . import daygap as DG
    return DG.repair_many(out)                          # 야후가 종가를 비워 보낸 날을 메움


def _prices(tickers: list[str]) -> dict[str, pd.DataFrame]:
    """가격 캐시(.price_cache.pkl, 읽기 전용) 재사용: 캐시에 있으면 최근 10일만 받아 이어 붙이고,
    없거나 분할·배당 조정이 감지되면 2년치를 새로 받는다. 공용 캐시 파일은 건드리지 않는다."""
    try:
        from .views import _prices as P
        cache = P.prices()
    except Exception:
        cache = {}
    have = [t for t in tickers if t in cache and len(cache[t]) >= 260]
    recent = _download(have, "10d", 300) if have else {}
    out, refetch = {}, [t for t in tickers if t not in have]
    for t in have:
        old, new = cache[t], recent.get(t)
        if new is None or new.empty:
            refetch.append(t)
            continue
        common = old.index.intersection(new.index)[-3:]
        if len(common) == 0 or (abs(old.loc[common, "close"] / new.loc[common, "close"] - 1) > 0.002).any():
            refetch.append(t)
            continue
        out[t] = pd.concat([old[~old.index.isin(new.index)], new]).sort_index().iloc[-520:]
    if refetch:
        out.update(_download(refetch, "2y"))
    return out


_INFO_KEYS = ("revenueGrowth", "earningsGrowth", "earningsQuarterlyGrowth", "operatingMargins", "profitMargins",
              "returnOnEquity", "grossMargins", "trailingPegRatio", "sector")


def _info_one(t: str) -> dict | None:
    try:
        i = yf.Ticker(t).info or {}
    except Exception:
        return None
    if not i:
        return None
    return {k: i.get(k) for k in _INFO_KEYS} | {"_t": time.time()}


def fundamentals(tickers: list[str]) -> dict[str, dict]:
    """yfinance info 의 성장·수익성 지표 (3일 파일 캐시 + 16개 동시 요청)."""
    try:
        cache = json.loads(INFO_CACHE.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    now = time.time()
    need = [t for t in tickers if now - (cache.get(t) or {}).get("_t", 0) > INFO_TTL]
    if need:
        with ThreadPoolExecutor(16) as ex:
            for t, v in zip(need, ex.map(_info_one, need)):
                if v:
                    cache[t] = v
        try:
            INFO_CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    return {t: cache.get(t) or {} for t in tickers}


# ---------------------------------------------------------------------------
# 2. 지표 계산
# ---------------------------------------------------------------------------

def _clenow(c: pd.Series, n: int = 126) -> tuple[float, float]:
    y = np.log(c.iloc[-n:].values)
    x = np.arange(len(y))
    k, b = np.polyfit(x, y, 1)
    pred = k * x + b
    ss_res, ss_tot = ((y - pred) ** 2).sum(), ((y - y.mean()) ** 2).sum()
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0
    ann = (np.exp(k) ** 252 - 1) * 100
    return float(ann * r2), float(r2)


def _band(x: float, lo0: float, lo1: float, hi1: float, hi0: float) -> float:
    """사다리꼴: lo1~hi1 이면 1, lo0 이하/hi0 이상이면 0, 사이는 직선."""
    if x is None or not np.isfinite(x):
        return 0.0
    if x < lo1:
        return float(T.lin1(x, lo0, lo1))
    if x > hi1:
        return float(T.lin1(x, hi0, hi1))
    return 1.0


def _f(x) -> float | None:
    try:
        x = float(x)
        return x if np.isfinite(x) else None
    except Exception:
        return None


def _tech(df: pd.DataFrame) -> dict | None:
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["close"])
    if len(df) < 260:
        return None
    for k in ("open", "high", "low"):
        df[k] = df[k].fillna(df["close"])
    df["volume"] = df["volume"].fillna(0)
    c, h, lo, v = df["close"], df["high"], df["low"], df["volume"]
    e20, e50, e200 = T.ema(c, 20), T.ema(c, 50), T.ema(c, 200)
    atr = T.atr(df, 14)
    rsi = T.rsi(c, 14)
    px, a = float(c.iloc[-1]), float(atr.iloc[-1])
    if not a or not np.isfinite(a) or a <= 0:
        return None
    tr = pd.concat([h - lo, (h - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1)
    hi252 = float(c.iloc[-252:].max())
    cl, r2 = _clenow(c)
    sma200 = c.rolling(200).mean()
    above = c.iloc[-252:] > e200.iloc[-252:]
    # 눌림 중 거래량: 최근 10일 하락일 평균 거래량 ÷ 50일 평균
    v50 = float(v.iloc[-50:].mean()) or np.nan
    down = (c.diff() < 0).iloc[-10:]
    vdown = float(v.iloc[-10:][down].mean()) if down.any() else float(v.iloc[-10:].mean())
    below20_recent = bool((c.iloc[-6:-1] < e20.iloc[-6:-1]).any())
    return {
        "price": px,
        "r12_1": float(c.iloc[-22] / c.iloc[-252] - 1) * 100,
        "r12": float(c.iloc[-1] / c.iloc[-252] - 1) * 100,
        "r6": float(c.iloc[-1] / c.iloc[-126] - 1) * 100,
        "r3": float(c.iloc[-1] / c.iloc[-63] - 1) * 100,
        "r1": float(c.iloc[-1] / c.iloc[-22] - 1) * 100,
        "clenow": cl, "r2": r2,
        "above200": float(above.mean()) * 100,
        "near_high": (px / hi252 - 1) * 100,
        "vol": float(c.pct_change().iloc[-126:].std() * np.sqrt(252) * 100),
        "mdd": float((c.iloc[-252:] / c.iloc[-252:].cummax() - 1).min() * 100),
        "trend_ok": bool(px > sma200.iloc[-1] and sma200.iloc[-1] > sma200.iloc[-21]),
        "ema20": float(e20.iloc[-1]), "ema50": float(e50.iloc[-1]), "ema200": float(e200.iloc[-1]), "atr": a,
        "atr_pct": a / px * 100,
        "d20": (px - float(e20.iloc[-1])) / a, "d50": (px - float(e50.iloc[-1])) / a,
        "rsi": float(rsi.iloc[-1]), "rsi_max40": float(rsi.iloc[-40:].max()),
        "e200_up": bool(e200.iloc[-1] > e200.iloc[-21]), "e50_up": bool(e50.iloc[-1] > e50.iloc[-11]),
        "e50_up20": bool(e50.iloc[-1] > e50.iloc[-21]),
        "vr20": float(v.iloc[-1] / v.iloc[-20:].mean()) if float(v.iloc[-20:].mean()) > 0 else None,
        "e50_gt_200": bool(e50.iloc[-1] > e200.iloc[-1]),
        "vcp": float(tr.iloc[-10:].mean() / tr.iloc[-50:].mean()),
        "voldry": vdown / v50 if v50 and np.isfinite(v50) else 1.0,
        "bull_bar": bool(c.iloc[-1] > df["open"].iloc[-1] and c.iloc[-1] > c.iloc[-2]),
        "reclaim20": bool(px > e20.iloc[-1] and below20_recent),
        "swing_lo": float(lo.iloc[-20:].min()),
        # 오늘 종가가 하루 범위(저가~고가)의 어디서 끝났나: 0 = 저가 마감, 1 = 고가 마감 (✅ 미국 추세 눌림 조건)
        "ibs": float((c.iloc[-1] - lo.iloc[-1]) / (h.iloc[-1] - lo.iloc[-1])) if h.iloc[-1] > lo.iloc[-1] else 0.5,
        "spark": [round(float(x), 4) for x in c.iloc[-126::3].values],
    }


def _growth_score(r: dict) -> float:
    rev = r.get("rev_g")
    eps = r.get("eps_g") if r.get("eps_g") is not None else r.get("earn_g")
    s_rev = T.lin1(rev, 10, 50) if rev is not None else 0.4
    s_eps = T.lin1(eps, 5, 50) if eps is not None else 0.35
    fpe, peg = r.get("fpe"), r.get("peg")
    if peg is not None and peg > 0:
        s_val = T.lin1(peg, 2.5, 0.8)
    elif fpe and fpe > 0:
        s_val = 0.6 * T.lin1(fpe, 45, 15)       # 성장률 음수: PER 만으로 (최대 0.6)
    else:
        s_val = 0.25                             # 적자·데이터 없음
    om, roe = r.get("op_m"), r.get("roe")
    parts = [T.lin1(om, 5, 30) if om is not None else None, T.lin1(roe, 5, 30) if roe is not None else None]
    parts = [p for p in parts if p is not None]
    s_prof = float(np.mean(parts)) if parts else 0.4
    return 100 * (0.30 * s_rev + 0.25 * s_eps + 0.20 * s_val + 0.25 * s_prof)


def _timing(r: dict) -> tuple[float, dict]:
    d20, d50, rsi, dd = r["d20"], r["d50"], r["rsi"], r["near_high"]
    prox = max(_band(d20, -2.0, -0.75, 1.0, 2.5), _band(d50, -1.75, -0.75, 1.5, 3.0))
    s_rsi = _band(rsi, 30, 40, 58, 72) * (1.0 if r["rsi_max40"] >= 65 else 0.7)
    s_dd = _band(dd, -32, -20, -5, -1.0)
    s_dd = max(s_dd, 0.15) if dd > -1 else s_dd               # 신고가 바로 위: 거의 0
    s_vcp = T.lin1(r["vcp"], 1.25, 0.7)
    s_vol = T.lin1(r["voldry"], 1.3, 0.7)
    s_trig = 1.0 if r["reclaim20"] and r["bull_bar"] else 0.7 if r["reclaim20"] else 0.5 if (r["bull_bar"] and -0.5 < d20 < 1.0) else 0.0
    raw = 0.30 * prox + 0.20 * s_rsi + 0.20 * s_dd + 0.12 * s_vcp + 0.10 * s_vol + 0.08 * s_trig
    gate = 1.0
    if r["price"] < r["ema200"]:
        gate *= 0.35
    elif not r["e200_up"]:
        gate *= 0.65
    if d50 < -1.5:                                             # EMA50 을 크게 깨고 내려감
        gate *= 0.7
    hot = rsi > 70 or d50 > 3.5 or d20 > 2.5
    if hot:
        gate *= 0.5
    return 100 * raw * gate, {"prox": prox, "rsi": s_rsi, "dd": s_dd, "vcp": s_vcp, "vol": s_vol, "trig": s_trig, "hot": hot}


def _levels(r: dict) -> dict:
    a, px, e20, e50 = r["atr"], r["price"], r["ema20"], r["ema50"]
    hi = max(e20, e50) + 0.3 * a
    lo = min(e20, e50)
    if hi - lo > 3 * a:
        lo = hi - 3 * a
    stop = min(e50, r["swing_lo"]) - 0.5 * a
    if (px - stop) / px > 0.15 or stop >= px:                 # 너무 멀거나 이미 아래면 ATR 기준으로
        stop = px - 2.5 * a
    risk = px - stop
    high = px / (1 + r["near_high"] / 100)
    target = high if high >= px + risk else px + 2 * risk
    return {"entry_lo": lo, "entry_hi": hi, "stop": stop, "target": target,
            "risk_pct": risk / px * 100, "rr": (target - px) / risk if risk > 0 else None}


def _label(r: dict) -> str:
    if r["price"] < r["ema200"] or not r["e50_gt_200"] or r["p_trend"] < 40:
        return "weak"
    if r["_hot"]:
        return "hot"
    if min(r["p_growth"], r["p_trend"], r["p_timing"]) >= PASS and -2.0 <= r["d20"] <= 1.75 and r["rsi"] <= 65:
        return "buy"
    if r["p_trend"] >= PASS and r["p_growth"] >= 45:
        return "wait"
    return "skip"


def _pct_word(x: float | None, nd: int = 0) -> str:
    return "-" if x is None else f"{x:+.{nd}f}%"


def _reason(r: dict) -> str:
    bits = []
    if r.get("rev_g") is not None:
        bits.append(f"매출 {_pct_word(r['rev_g'])}")
    eg = r.get("eps_g") if r.get("eps_g") is not None else r.get("earn_g")
    if eg is not None and len(bits) < 2 and eg > 0:
        bits.append(f"EPS {_pct_word(eg)}")
    top = max(1, round(100 - r["trend_pct"]))
    bits.append(f"추세 상위 {top}%")
    lab = r["label_key"]
    if lab == "weak":
        bits.append("200일선 아래" if r["price"] < r["ema200"] else "EMA50<EMA200 데드크로스" if not r["e50_gt_200"] else "추세 점수 낮음")
    elif lab == "hot":
        bits.append(f"EMA50 +{r['d50']:.1f}ATR 과열 · RSI {r['rsi']:.0f}" if r["d50"] > 3.5 or r["rsi"] > 70
                    else f"EMA20 +{r['d20']:.1f}ATR 급등 · RSI {r['rsi']:.0f}")
    else:
        where = ("EMA20 눌림" if r["d20"] <= 0.75 else "EMA20 근처") if abs(r["d20"]) <= abs(r["d50"]) else "EMA50 지지"
        if r["d20"] > 1.5 and r["d50"] > 1.5:
            where = f"EMA20 +{r['d20']:.1f}ATR 위"
        bits.append(f"{where} RSI {r['rsi']:.0f}")
        bits.append(f"고점 {r['near_high']:.0f}%")
        if r["vcp"] < 0.8:
            bits.append("변동성 수축")
        if r["voldry"] < 0.8:
            bits.append("거래량 감소")
        if r["reclaim20"]:
            bits.append("EMA20 회복")
    return " · ".join(bits[:6])


# ---------------------------------------------------------------------------
# 3. 계산 · 저장 · 불러오기
# ---------------------------------------------------------------------------

def compute(market: str, progress=None) -> dict:
    t0 = time.time()
    say = progress or (lambda *_: None)
    say("성장주 목록 받는 중…")
    uni = universe(market)
    if not uni:  # 스크리너가 막혔으면 지난 결과의 종목 목록으로 대신 계산
        prev = (load(market) or {}).get("rows") or []
        uni = [{k: r.get(k) for k in ("ticker", "name", "mcap", "fpe", "eps_g")} for r in prev]
    _, _, bench, cur = MARKETS[market]
    tickers = [u["ticker"] for u in uni]
    say(f"{len(tickers)}개 성장주 가격 불러오는 중 (가격 캐시 재사용)…")
    t1 = time.time()
    px = _prices(tickers + [bench])
    t_px = time.time() - t1
    say("재무 지표(매출·이익 성장, 수익성) 불러오는 중…")
    t1 = time.time()
    fund = fundamentals(tickers)
    t_fu = time.time() - t1
    bdf = px.get(bench)
    bc = bdf["close"].dropna() if bdf is not None else pd.Series(dtype=float)
    b12 = float(bc.iloc[-1] / bc.iloc[-252] - 1) * 100 if len(bc) > 252 else 0.0
    b6 = float(bc.iloc[-1] / bc.iloc[-126] - 1) * 100 if len(bc) > 126 else None
    try:                                                        # ✅ 검증 조건용 시장 신호등
        from . import signals as SG
        light_sc = (SG.light(market) or {}).get("score")
    except Exception:  # noqa: BLE001
        light_sc = None
    say("점수 계산 중…")
    rows = []
    for u in uni:
        df = px.get(u["ticker"])
        if df is None:
            continue
        try:
            tch = _tech(df.copy())
        except Exception:
            tch = None
        if not tch:
            continue
        f = fund.get(u["ticker"]) or {}
        r = {**u, **tch, "rs12": tch["r12"] - b12, "sector": f.get("sector"),
             "rs6": (tch["r6"] - b6) / 100 if b6 is not None else None}
        r["fpe"] = _f(r.get("fpe"))
        r["fpe"] = r["fpe"] if r["fpe"] and r["fpe"] > 0 else None
        for k_out, k_in in (("rev_g", "revenueGrowth"), ("op_m", "operatingMargins"), ("roe", "returnOnEquity"),
                            ("gm", "grossMargins"), ("pm", "profitMargins")):
            x = _f(f.get(k_in))
            r[k_out] = x * 100 if x is not None else None
        eg = _f(f.get("earningsGrowth"))
        eg = eg if eg is not None else _f(f.get("earningsQuarterlyGrowth"))
        r["earn_g"] = eg * 100 if eg is not None else None
        g = r["eps_g"] if r.get("eps_g") is not None else r["earn_g"]
        r["peg"] = r["fpe"] / min(max(g, 5), 60) if r["fpe"] and g is not None and g > 0 else None
        rows.append(r)
    df = pd.DataFrame(rows)
    if df.empty:  # 야후 차단·네트워크 오류 — 이전 결과 파일은 덮어쓰지 않는다
        say("데이터를 받지 못했습니다 (이전 결과 유지)")
        return load(market) or {"time": datetime.now().isoformat(timespec="seconds"), "market": market, "currency": cur,
                                "bench": bench, "bench_r12": b12, "n_universe": len(uni), "rows": []}
    # 추세 강도: 상대(백분위) 65 + 절대 35
    pr = lambda k: df[k].rank(pct=True).fillna(0)
    align = (0.4 * df["e50_gt_200"] + 0.3 * df["e200_up"] + 0.3 * df["e50_up"]).astype(float)
    trend = 100 * (0.25 * pr("r12_1") + 0.25 * pr("clenow") + 0.15 * pr("rs12") + 0.10 * df["above200"] / 100
                   + 0.15 * align + 0.10 * pr("mdd"))
    trend = np.where(df["price"] < df["ema200"], np.minimum(trend, 45), trend)
    df["p_trend"] = np.round(trend, 1)
    df["trend_pct"] = df["p_trend"].rank(pct=True) * 100
    df["p_growth"] = [round(_growth_score(r), 1) for r in _recs(df)]
    tim = [_timing(r) for r in _recs(df)]
    df["p_timing"] = [round(t[0], 1) for t in tim]
    df["_hot"] = [t[1]["hot"] for t in tim]
    w = sum(PILLAR_W.values())
    base = sum(df[k] * v for k, v in PILLAR_W.items()) / w
    short = sum((PASS - df[k]).clip(lower=0) for k in PILLAR_W)
    df["score"] = (base - 0.4 * short).clip(0, 100).round(1)
    from . import edge as EG
    recs = _recs(df)
    for r in recs:
        r["label_key"] = _label(r)
        r["label"] = LABELS[r["label_key"]]
        r.update(_levels(r))
        r["reason"] = _reason(r)
        r["edge"] = bool(EG.pull_ok(market, r, light_sc))                   # ✅ 검증 조건 (edge.SWING)
        if r["edge"]:
            p = EG.plan("pull", market, r["price"], r["atr"]) or {}
            if market == "kr" and p:   # 한국은 실제 주문 가능한 호가 단위로 (손절은 내림 · 목표는 가까운 호가)
                from .system import _kr_round
                p = dict(p, stop=_kr_round(p["stop"], "down"), target=_kr_round(p["target"]))
            r.update(edge_stop=p.get("stop"), edge_target=p.get("target"), edge_hold=p.get("hold"))
        r["dd_high"] = r["near_high"]
    df = pd.DataFrame(recs).drop(columns=["_hot"])
    df = df.sort_values("score", ascending=False).reset_index(drop=True)
    df.insert(0, "rank", range(1, len(df) + 1))
    out = {"time": datetime.now().isoformat(timespec="seconds"), "market": market, "currency": cur, "bench": bench,
           "bench_r12": b12, "n_universe": len(uni), "elapsed": round(time.time() - t0),
           "timing": {"prices": round(t_px, 1), "fundamentals": round(t_fu, 1)},
           "counts": {k: int((df["label_key"] == k).sum()) for k in LABELS},
           "rows": json.loads(df.replace({np.nan: None}).to_json(orient="records", force_ascii=False))}
    _save(market, out)
    return out


def _recs(df: pd.DataFrame) -> list[dict]:
    """DataFrame → dict 목록 (NaN → None: 결측을 0 으로 오해하지 않도록)."""
    return [{k: (None if isinstance(v, float) and not np.isfinite(v) else v) for k, v in r.items()}
            for r in df.to_dict("records")]


def _save(market: str, out: dict):
    p = ROOT / f"momentum_{market}.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


_LOAD_CACHE: dict = {}


def load(market: str) -> dict | None:
    """파일이 바뀌었을 때만 다시 읽는다."""
    try:
        p = ROOT / f"momentum_{market}.json"
        mt = p.stat().st_mtime
        hit = _LOAD_CACHE.get(market)
        if hit and hit[0] == mt:
            return hit[1]
        val = json.loads(p.read_text(encoding="utf-8"))
        _LOAD_CACHE[market] = (mt, val)
        return val
    except Exception:
        return None


def age_hours(res: dict | None) -> float:
    if not res:
        return 1e9
    return (time.time() - datetime.fromisoformat(res["time"]).timestamp()) / 3600


def is_new_format(res: dict | None) -> bool:
    rows = (res or {}).get("rows") or []
    return bool(rows) and "p_timing" in rows[0]


def is_running(market: str) -> bool:
    th = _RUN.get(market)
    return bool(th and th.is_alive())


def compute_async(market: str) -> bool:
    """백그라운드 스레드로 다시 계산 (같은 시장이 이미 계산 중이면 아무것도 안 함). 시작했으면 True."""
    with _RUN_LOCK:
        if is_running(market) or time.time() - _LAST_TRY.get(market, 0) < RETRY_SEC:
            return False
        _LAST_TRY[market] = time.time()

        def _job():
            try:
                compute(market)
            except Exception:
                pass
        th = threading.Thread(target=_job, name=f"momentum-{market}", daemon=True)
        _RUN[market] = th
        th.start()
        return True


def compute_locked(market: str, progress=None) -> dict | None:
    """화면에서 직접 계산할 때: 백그라운드 계산이 돌고 있으면 그것을 기다린다."""
    th = _RUN.get(market)
    if th and th.is_alive():
        th.join(timeout=300)
        return load(market)
    with _RUN_LOCK:
        _RUN[market] = threading.current_thread()
    try:
        return compute(market, progress)
    finally:
        with _RUN_LOCK:
            if _RUN.get(market) is threading.current_thread():
                _RUN.pop(market, None)

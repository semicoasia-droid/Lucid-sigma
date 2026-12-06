"""📊 신호 성적표 · 🚦 시장 신호등 — 계산 모듈 (Streamlit 없음).

① 시장 신호등 (light)
   지수 추세 4가지 + 변동성 1가지로 0~100점 → 🟢 70 이상 · 🟡 40~69 · 🔴 40 미만.
     지수 > 200일선 35 · 50일선 > 200일선 20 · 50일선 상승(20일 전보다) 15 · 지수 > 50일선 15
     변동성: 미국 = VIX (<20 15 · <28 7 · 그 이상 0) / 한국·코인 = 20일 변동성 vs 1년 중앙값 (<1배 15 · <1.5배 7 · 그 이상 0)
   과거 재현(②)에서도 '그날까지의 데이터만'으로 똑같이 계산해, 신호등 색깔별 신호 성적을 비교한다.

② 과거 재현 (backtest) — python -m bottomfinder.signals backtest → data/sig_backtest.json
   미국·한국 주요 종목 약 10년 일봉에서 신호가 나온 날 '종가 판단 → 다음 날 시가 매수'로 결과를 잰다 (미래 참조 없음).
     bf   : 🔥 바닥 신호 (종목 분석 화면의 BOTTOM 신호와 같은 규칙)  손절 = 신호봉 저가 − ATR×1.5, 목표 = 2R
     pull : 🚀 추세 눌림 매수 (성장주 '매수 적기'의 차트 조건 + 6개월 지수 대비 강함)  손절·목표 = 모멘텀 화면과 같은 규칙
            (실제 '매수 적기'는 매출·이익 성장 점수도 보지만, 과거 재무 자료가 없어 차트 조건만 재현)
     any  : 아무 날이나 샀을 때 (비교 기준)
   결과: 5·20·60거래일 뒤 수익률, 상승 확률, 지수 대비 초과 수익, 손절·목표 중 먼저 닿은 쪽, 평균 R (비용 차감).

③ 실시간 추천 기록 (live log) — 화면에 실제로 낸 추천을 그날 바로 기록하고, 나중에 결과를 채운다.
     mom_buy : 🚀 성장주 매수 적기 (모멘텀 화면 · 홈 '오늘의 후보')
     bottom  : 🔥 바닥권 상위 (홈에 뜨는 바닥 점수 60 이상 상위 8)
   저장: userstore 의 시스템 사용자 "sys:siglog" (모든 기기가 같은 기록을 본다), 최근 3,000건.
   같은 종목·같은 신호는 10일 안에 다시 기록하지 않는다 (같은 신호를 매일 중복으로 세지 않도록).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import data as D
from . import userstore as US

ROOT = Path(__file__).resolve().parent.parent
BT_PATH = ROOT / "data" / "sig_backtest.json"
KST = timezone(timedelta(hours=9))
COST_PCT = {"kr": 0.25, "us": 0.10, "crypto": 0.15}      # 왕복 비용(세금·수수료·슬리피지) %
HORIZONS = (5, 20, 60)
MAX_HOLD = 60                                             # 손절·목표 판정 최대 보유 거래일

KIND_KO = {"bf": "🔥 바닥 신호", "pull": "🚀 추세 눌림 매수", "any": "아무 날이나 샀을 때",
           "mom_buy": "🚀 성장주 매수 적기", "bottom": "🔥 바닥권 상위"}
KIND_DESC = {"bf": "종목 분석 화면의 BOTTOM(바닥) 신호와 같은 규칙",
             "pull": "상승 추세 속 건강한 눌림 — 성장주 '매수 적기'의 차트 조건",
             "any": "신호 없이 아무 날이나 샀을 때 (비교 기준)",
             "mom_buy": "🚀 모멘텀 화면 · 홈 '오늘의 후보'에 뜬 종목",
             "bottom": "🔥 홈 '바닥권 상위'에 뜬 종목 (바닥 점수 60 이상, 상위 8)"}
# 과거 재현 신호 ↔ 실시간 신호 (같은 성격)
LIVE_TO_BT = {"mom_buy": "pull", "bottom": "bf"}

# ---------------------------------------------------------------------------
# ① 시장 신호등
# ---------------------------------------------------------------------------

LIGHT = {
    "g": {"emoji": "🟢", "name": "공격 가능", "color": "#00C853", "risk": 1.0, "expo": 100,
          "advice": "추세가 좋습니다. 신호대로 매매하되 손절가는 꼭 지키세요."},
    "y": {"emoji": "🟡", "name": "조심", "color": "#FFD600", "risk": 0.5, "expo": 50,
          "advice": "방향이 애매합니다. 한 번에 사는 금액을 절반으로 줄이고, 손익비가 좋은 신호만 고르세요."},
    "r": {"emoji": "🔴", "name": "쉬기", "color": "#FF1744", "risk": 0.25, "expo": 20,
          "advice": "하락 추세입니다. 추세를 따라 사는 신호(성장주 매수 적기)는 이런 때 성적이 크게 떨어지니 쉬세요. 바닥 신호만 적은 금액으로 나눠서."},
}
INDEX = {"us": ("SPY", "미국 (S&P500)", "^VIX"), "kr": ("^KS11", "한국 (코스피)", None), "crypto": ("BTC-USD", "코인 (비트코인)", None)}


def color_of(score: float) -> str:
    return "g" if score >= 70 else "y" if score >= 40 else "r"


def light_frame(close: pd.Series, vix: pd.Series | None = None) -> pd.DataFrame:
    """날짜별 신호등 점수(0~100)·항목. 그날까지의 데이터만 쓴다."""
    c = close.astype(float).dropna()
    s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
    f = pd.DataFrame(index=c.index)
    f["above200"] = c > s200
    f["golden"] = s50 > s200
    f["rising50"] = s50 > s50.shift(20)
    f["above50"] = c > s50
    if vix is not None and len(vix):
        v = vix.astype(float).reindex(c.index, method="ffill")
        f["vol_val"] = v
        f["vol_pts"] = np.where(v < 20, 15, np.where(v < 28, 7, 0))
        f.loc[v.isna(), "vol_pts"] = 7
    else:
        rv = np.log(c).diff().rolling(20).std() * math.sqrt(252)
        med = rv.rolling(252, min_periods=120).median()
        ratio = rv / med
        f["vol_val"] = ratio
        f["vol_pts"] = np.where(ratio < 1, 15, np.where(ratio < 1.5, 7, 0))
        f.loc[ratio.isna(), "vol_pts"] = 7
    f["score"] = 35 * f["above200"] + 20 * f["golden"] + 15 * f["rising50"] + 15 * f["above50"] + f["vol_pts"]
    f.loc[s200.isna(), "score"] = np.nan
    f["close"], f["s50"], f["s200"] = c, s50, s200
    return f


_light_cache: dict = {}


def light(market: str) -> dict | None:
    """지금 시장 신호등. 30분 캐시. 실패하면 None."""
    hit = _light_cache.get(market)
    if hit and time.time() - hit[0] < 1800:
        return hit[1]
    tk, label, vtk = INDEX[market]
    try:
        px = D.history(tk, period="3y")
        vix = D.history(vtk, period="3y")["close"] if vtk else None
        f = light_frame(px["close"], vix).dropna(subset=["score"])
        r = f.iloc[-1]
    except Exception:  # noqa: BLE001
        return hit[1] if hit else None
    sc = float(r["score"])
    col = color_of(sc)
    vol_txt = (f"VIX {r['vol_val']:.1f} ({'낮음' if r['vol_pts'] == 15 else '보통' if r['vol_pts'] == 7 else '높음 — 공포'})" if vtk
               else f"최근 변동성 평소의 {r['vol_val']:.1f}배 ({'안정' if r['vol_pts'] == 15 else '다소 큼' if r['vol_pts'] == 7 else '매우 큼'})")
    checks = [(bool(r["above200"]), "지수가 200일 평균선 위 (장기 상승 추세)"),
              (bool(r["golden"]), "50일선이 200일선 위 (중기 추세 양호)"),
              (bool(r["rising50"]), "50일선이 오르는 중"),
              (bool(r["above50"]), "지수가 50일 평균선 위 (최근 흐름 양호)"),
              (r["vol_pts"] >= 15, vol_txt)]
    prev = f["score"].iloc[-6] if len(f) > 6 else sc
    out = {"market": market, "label": label, "ticker": tk, "score": round(sc), **LIGHT[col], "code": col,
           "checks": checks, "chg5": round(sc - float(prev)), "asof": str(f.index[-1].date()), "close": float(r["close"])}
    _light_cache[market] = (time.time(), out)
    return out


# ---------------------------------------------------------------------------
# 공통: 신호 하나의 결과 재기 (다음 날 시가 매수)
# ---------------------------------------------------------------------------

def measure(o: np.ndarray, h: np.ndarray, lo: np.ndarray, c: np.ndarray, i: int, stop: float | None, target: float | None,
            market: str) -> dict | None:
    """i = 신호봉 위치. i+1 시가 매수. fwd 수익률(%)·손절/목표 결과. 데이터가 모자라면 그만큼만 (open)."""
    n = len(c)
    if i + 1 >= n:
        return None
    e = float(o[i + 1]) if o[i + 1] > 0 else float(c[i])
    if not e > 0:
        return None
    out: dict = {"entry": e}
    for H in HORIZONS:
        j = i + H
        out[f"r{H}"] = round((float(c[j]) / e - 1) * 100, 2) if j < n else None
    if stop is None or target is None or not stop < e < target:
        return out
    R = e - stop
    cost_r = COST_PCT.get(market, 0.1) / 100 * e / R
    res, exit_px, k_end = "open", None, min(n, i + 1 + MAX_HOLD)
    for k in range(i + 1, k_end):
        if lo[k] <= stop:                       # 같은 날 둘 다 닿으면 보수적으로 손절
            res, exit_px = "STOP", min(stop, float(o[k])) if k > i + 1 else stop
            break
        if h[k] >= target:
            res, exit_px = "TARGET", max(target, float(o[k])) if k > i + 1 else target
            break
    else:
        if i + MAX_HOLD < n:
            res, exit_px = "TIME", float(c[i + MAX_HOLD])
    out.update(stop=float(stop), target=float(target), outcome=res)
    if exit_px is not None:
        out["r_mult"] = round((exit_px - e) / R - cost_r, 3)
    return out


def stats(rows: list[dict]) -> dict:
    """건수 · 기간별 상승 확률/평균/중앙값 · 지수 대비 초과 · 목표/손절 먼저 · 평균 R."""
    out: dict = {"n": len(rows)}
    for H in HORIZONS:
        v = np.array([r[f"r{H}"] for r in rows if r.get(f"r{H}") is not None], dtype=float)
        if len(v):
            out[f"n{H}"] = int(len(v))
            out[f"win{H}"] = round(float((v > 0).mean()) * 100, 1)
            out[f"avg{H}"] = round(float(v.mean()), 2)
            out[f"med{H}"] = round(float(np.median(v)), 2)
        x = np.array([r[f"x{H}"] for r in rows if r.get(f"x{H}") is not None], dtype=float)
        if len(x):
            out[f"ex{H}"] = round(float(x.mean()), 2)
            out[f"beat{H}"] = round(float((x > 0).mean()) * 100, 1)
    rr = [r for r in rows if r.get("outcome") in ("STOP", "TARGET", "TIME") and r.get("r_mult") is not None]
    if rr:
        m = np.array([r["r_mult"] for r in rr], dtype=float)
        out.update(n_r=len(rr), tgt=round(sum(r["outcome"] == "TARGET" for r in rr) / len(rr) * 100, 1),
                   stp=round(sum(r["outcome"] == "STOP" for r in rr) / len(rr) * 100, 1),
                   avg_r=round(float(m.mean()), 3), pf=round(float(m[m > 0].sum() / -m[m < 0].sum()), 2) if (m < 0).any() else None)
    return out


# ---------------------------------------------------------------------------
# ② 과거 재현
# ---------------------------------------------------------------------------

# 미국 대형 50 · 코스피 대형 20 (백테스트 실험실과 같은 목록)
US_LARGE = ['AAPL', 'MSFT', 'NVDA', 'GOOGL', 'AMZN', 'META', 'AVGO', 'TSLA', 'BRK-B', 'JPM', 'LLY', 'V', 'UNH', 'XOM', 'MA', 'COST', 'HD', 'PG', 'JNJ', 'WMT', 'ABBV', 'NFLX', 'BAC', 'CRM', 'ORCL', 'KO', 'MRK', 'CVX', 'AMD', 'PEP', 'TMO', 'ADBE', 'LIN', 'ACN', 'MCD', 'CSCO', 'ABT', 'WFC', 'DHR', 'TXN', 'QCOM', 'INTU', 'PM', 'IBM', 'GE', 'AMGN', 'CAT', 'VZ', 'NOW', 'ISRG']
KR_LARGE = ['005930.KS', '000660.KS', '373220.KS', '207940.KS', '005380.KS', '000270.KS', '068270.KS', '105560.KS', '055550.KS', '035420.KS', '005490.KS', '012330.KS', '028260.KS', '051910.KS', '006400.KS', '035720.KS', '003550.KS', '032830.KS', '086790.KS', '015760.KS']


def _universe() -> dict[str, list[str]]:
    from .daytrade_track import KR_FALLBACK, US_BT
    us = list(dict.fromkeys(US_LARGE + US_BT))
    kr = list(dict.fromkeys(KR_LARGE + KR_FALLBACK))
    return {"us": us, "kr": kr}


def _events_one(df: pd.DataFrame, market: str, light_s: pd.Series, bench: pd.Series, any_every: int = 5) -> list[dict]:
    from . import technical as T
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["close"]).sort_index()
    if len(df) < 320:
        return []
    for k in ("open", "high", "low"):
        df[k] = df[k].where(df[k] > 0, df["close"])
    o, h, lo, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    atr = T.atr(df, 14).to_numpy(float)
    bf = T.bottom_finder(df)
    sig = bf["signal"].to_numpy(bool)
    cs = df["close"]
    e20, e50, e200 = T.ema(cs, 20).to_numpy(float), T.ema(cs, 50).to_numpy(float), T.ema(cs, 200).to_numpy(float)
    rsi = T.rsi(cs, 14)
    rsi_max40 = rsi.rolling(40).max().to_numpy(float)
    rsi = rsi.to_numpy(float)
    hi252 = df["high"].rolling(252, min_periods=120).max().to_numpy(float)
    lo20 = df["low"].rolling(20).min().to_numpy(float)
    lt = light_s.reindex(df.index, method="ffill").to_numpy(float)
    bz = bench.reindex(df.index, method="ffill").to_numpy(float)
    idx = df.index
    rows: list[dict] = []
    last_pull = -99

    def add(kind, i, stop=None, target=None):
        m = measure(o, h, lo, c, i, stop, target, market)
        if not m:
            return
        b0 = bz[i + 1] if i + 1 < len(bz) else np.nan
        for H in HORIZONS:
            j = i + H
            if m.get(f"r{H}") is not None and j < len(bz) and b0 > 0 and bz[j] > 0:
                m[f"x{H}"] = round(m[f"r{H}"] - (bz[j] / b0 - 1) * 100, 2)
        m.update(kind=kind, market=market, date=str(idx[i].date()), light=color_of(lt[i]) if lt[i] == lt[i] else None)
        rows.append(m)

    for i in range(260, len(df) - 1):
        a = atr[i]
        if not a > 0:
            continue
        if sig[i]:
            stop = lo[i] - 1.5 * a
            add("bf", i, stop, c[i] + 2 * (c[i] - stop))
        # 추세 눌림 (모멘텀 '매수 적기' 의 차트 조건 — momentum._timing/_label/_levels 와 같은 기준)
        d20 = (c[i] - e20[i]) / a
        near = (c[i] / hi252[i] - 1) * 100 if hi252[i] > 0 else 0
        if (c[i] > e200[i] and e50[i] > e200[i] and e50[i] > e50[i - 20] and -2.0 <= d20 <= 1.75 and 40 <= rsi[i] <= 65
                and rsi_max40[i] >= 60 and -25 <= near <= -3 and i - last_pull >= 10
                and bz[i - 126] > 0 and c[i] / c[i - 126] - bz[i] / bz[i - 126] > 0.10):   # 6개월 지수보다 10%p 이상 강함
            last_pull = i
            stop = min(e50[i], lo20[i]) - 0.5 * a
            if (c[i] - stop) / c[i] > 0.15 or stop >= c[i]:
                stop = c[i] - 2.5 * a
            risk = c[i] - stop
            tgt = hi252[i] if hi252[i] >= c[i] + risk else c[i] + 2 * risk
            add("pull", i, stop, tgt)
        if i % any_every == 0:
            add("any", i)
    return rows


def backtest(period: str = "10y", workers: int = 8, out_path: Path = BT_PATH, log=print) -> dict:
    t0 = time.time()
    uni = _universe()
    lights, benches = {}, {}
    for mk in ("us", "kr"):
        tk, _, vtk = INDEX[mk]
        b = D.history(tk, period=period)
        v = D.history(vtk, period=period)["close"] if vtk else None
        benches[mk] = b["close"]
        lights[mk] = light_frame(b["close"], v)["score"]
    rows: list[dict] = []
    n_used = {}
    for mk, tks in uni.items():
        with ThreadPoolExecutor(max_workers=workers) as ex:
            hist = dict(zip(tks, ex.map(lambda t: D.history(t, period=period), tks)))
        used = 0
        for t, df in hist.items():
            if df is None or df.empty:
                continue
            try:
                ev = _events_one(df, mk, lights[mk], benches[mk])
            except Exception as e:  # noqa: BLE001
                log(f"  {t}: {e}")
                continue
            used += 1
            for r in ev:
                r["ticker"] = t
            rows += ev
        n_used[mk] = used
        log(f"{mk}: {used}/{len(tks)} 종목")
    cut = str((pd.Timestamp.today() - pd.DateOffset(years=2)).date())
    kinds = {}
    for k in ("bf", "pull", "any"):
        rk = [r for r in rows if r["kind"] == k]
        kinds[k] = {"all": stats(rk), "recent": stats([r for r in rk if r["date"] >= cut]),
                    "by_light": {c: stats([r for r in rk if r.get("light") == c]) for c in ("g", "y", "r")},
                    "by_market": {m: stats([r for r in rk if r["market"] == m]) for m in ("us", "kr")}}
    dates = sorted(r["date"] for r in rows)
    out = {"time": datetime.now(KST).isoformat(timespec="seconds"), "period": [dates[0], dates[-1]] if dates else None,
           "recent_from": cut, "universe": n_used, "elapsed": round(time.time() - t0), "kinds": kinds,
           "sample": sorted([{k: r.get(k) for k in ("date", "ticker", "kind", "light", "entry", "r20", "outcome", "r_mult")}
                             for r in rows if r["kind"] != "any"], key=lambda r: r["date"])[-40:]}
    out_path.parent.mkdir(exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"저장: {out_path} ({len(rows)}건, {out['elapsed']}초)")
    return out


_bt_cache: dict = {"mt": None, "v": None}


def load_backtest() -> dict | None:
    try:
        mt = BT_PATH.stat().st_mtime
        if _bt_cache["mt"] != mt:
            _bt_cache.update(mt=mt, v=json.loads(BT_PATH.read_text(encoding="utf-8")))
        return _bt_cache["v"]
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# ③ 실시간 추천 기록
# ---------------------------------------------------------------------------

SYS_USER, FIELD, CAP, GAP_DAYS = "sys:siglog", "sig_log", 3000, 10
_lock = threading.Lock()
_cache: dict = {"t": 0.0, "v": None}
_logged_src: dict = {}
_last_resolve = [0.0]


def load_log(max_age: float = 60) -> list[dict]:
    if _cache["v"] is not None and time.time() - _cache["t"] < max_age:
        return list(_cache["v"])
    try:
        v = US._read(SYS_USER, FIELD, [])  # noqa: SLF001 — 현재 사용자를 바꾸지 않고 시스템 사용자로 직접
        v = v if isinstance(v, list) else []
    except Exception:  # noqa: BLE001
        v = _cache["v"] or []
    _cache.update(t=time.time(), v=v)
    return list(v)


def _save(items: list[dict]) -> bool:
    items = items[-CAP:]
    try:
        US._write(SYS_USER, FIELD, items)  # noqa: SLF001
        _cache.update(t=time.time(), v=items)
        return True
    except Exception:  # noqa: BLE001
        return False


def _market_of(t: str, hint: str | None = None) -> str:
    if hint in ("us", "kr", "crypto"):
        return hint
    if t.endswith((".KS", ".KQ")):
        return "kr"
    if t.endswith("-USD"):
        return "crypto"
    return "us"


def candidates_from_files() -> dict[str, tuple[str, list[dict]]]:
    """지금 화면에 뜨는 추천: {kind: (원본 계산 시각, [행])}."""
    from . import deepscan as DS
    from . import momentum as MO
    out: dict = {}
    mrows, mtime = [], []
    for mk in ("us", "kr"):
        res = MO.load(mk) or {}
        if res.get("time"):
            mtime.append(f"{mk}:{res['time']}")
        mrows += [dict(r, _mk=mk) for r in res.get("rows", []) if r.get("label_key") == "buy"]
    out["mom_buy"] = ("|".join(mtime), mrows)
    res = DS.load() or {}
    bots = sorted([r for r in res.get("rows", []) if r.get("total") is not None and r["total"] >= 60],
                  key=lambda r: -r["total"])[:8]      # 홈 '바닥권 상위'에 뜨는 그대로 (떨어지는 칼날 여부는 따로 기록)
    out["bottom"] = (str(res.get("time") or ""), bots)
    return out


def log_signals(force: bool = False) -> int:
    """화면에 뜬 추천을 기록 (원본 결과가 바뀐 경우에만 저장소를 읽고 쓴다). 추가된 개수."""
    try:
        cands = candidates_from_files()
        todo = {k: v for k, v in cands.items() if v[1] and (force or _logged_src.get(k) != v[0])}
        if not todo:
            return 0
        with _lock:
            items = load_log(0)
            today = datetime.now(KST).date()
            recent = {}
            for x in items:
                recent[(x["ticker"], x["kind"])] = max(recent.get((x["ticker"], x["kind"]), ""), x["date"])
            add = 0
            for kind, (src, rows) in todo.items():
                for r in rows:
                    t = r.get("ticker")
                    px = r.get("price")
                    if not t or not px:
                        continue
                    last = recent.get((t, kind))
                    if last and (today - date.fromisoformat(last)).days < GAP_DAYS:
                        continue
                    mk = _market_of(t, r.get("_mk") or r.get("market"))
                    rec = {"id": f"{today}|{t}|{kind}", "date": str(today), "logged_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
                           "kind": kind, "ticker": t, "name": r.get("name"), "market": mk, "price": float(px),
                           "score": round(float(r.get("score") if kind == "mom_buy" else r.get("total") or 0), 1),
                           "stop": r.get("stop"), "target": r.get("target"), "outcome": "open"}
                    if kind == "bottom":
                        rec["knife"] = bool(r.get("knife"))
                    items.append(rec)
                    recent[(t, kind)] = str(today)
                    add += 1
            ok = _save(items) if add else True
            if ok:
                for k, v in todo.items():
                    _logged_src[k] = v[0]
            return add
    except Exception:  # noqa: BLE001
        return 0


def _bars_after(t: str, mk: str, d: date) -> pd.DataFrame:
    df = D.history(t, period="1y")
    if df is None or df.empty:
        return pd.DataFrame()
    df = df[~df.index.duplicated(keep="last")].sort_index()
    # 기록한 날(한국 시간) 이후 첫 거래일 시가에 산 것으로 본다. 미국은 한국 날짜가 하루 앞서므로 그 날짜부터.
    return df[df.index.date >= d] if mk == "us" else df[df.index.date > d]


def resolve_open(force: bool = False, min_gap: float = 3 * 3600) -> int:
    """열린 기록의 결과(5·20·60일 수익률, 손절/목표)를 채운다. 3시간 간격 제한."""
    if not force and time.time() - _last_resolve[0] < min_gap:
        return 0
    _last_resolve[0] = time.time()
    try:
        with _lock:
            items = load_log(0)
            opens = [x for x in items if x.get("outcome") == "open"]
            if not opens:
                return 0
            bench = {mk: D.history(INDEX[mk][0], period="1y") for mk in ("us", "kr", "crypto")}
            done = 0
            for x in opens:
                d = date.fromisoformat(x["date"])
                try:
                    b = _bars_after(x["ticker"], x["market"], d)
                except Exception:  # noqa: BLE001
                    continue
                if b.empty:
                    if (datetime.now(KST).date() - d).days > 20:
                        x["outcome"] = "nodata"
                        done += 1
                    continue
                # 신호봉 = 첫 거래일 바로 앞 → measure 는 i+1 에서 사므로 앞에 가짜 봉 하나를 붙인다
                o = np.concatenate([[np.nan], b["open"].to_numpy(float)])
                h = np.concatenate([[np.nan], b["high"].to_numpy(float)])
                lo = np.concatenate([[np.nan], b["low"].to_numpy(float)])
                c = np.concatenate([[x["price"]], b["close"].to_numpy(float)])
                st_, tg = x.get("stop"), x.get("target")
                m = measure(o, h, lo, c, 0, st_, tg, x["market"]) or {}
                bz = bench.get(x["market"])
                if bz is not None and not bz.empty:
                    bb = bz[bz.index >= b.index[0]]["close"].to_numpy(float)
                    for H in HORIZONS:
                        if m.get(f"r{H}") is not None and len(bb) >= H and bb[0] > 0:
                            m[f"x{H}"] = round(m[f"r{H}"] - (bb[H - 1] / bb[0] - 1) * 100, 2)
                m.pop("stop", None)
                m.pop("target", None)
                x.update({k: v for k, v in m.items() if k != "outcome"})
                x["days"] = int(len(b))
                x["last_ret"] = round((float(b["close"].iloc[-1]) / m["entry"] - 1) * 100, 2) if m.get("entry") else None
                rr_done = m.get("outcome") in ("STOP", "TARGET", "TIME") or not (st_ and tg)
                if rr_done:
                    x["rr_outcome"] = m.get("outcome")
                if m.get("r60") is not None and rr_done:
                    x["outcome"] = "done"
                    x["resolved_at"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
                    done += 1
            _save(items)
            return done
    except Exception:  # noqa: BLE001
        return 0


def resolve_async():
    if time.time() - _last_resolve[0] < 3 * 3600:
        return
    threading.Thread(target=resolve_open, daemon=True).start()


def live_summary(items: list[dict] | None = None) -> dict:
    items = load_log() if items is None else items
    out = {"n": len(items), "first": min((x["date"] for x in items), default=None), "kinds": {}}
    for k in ("mom_buy", "bottom"):
        rk = [dict(x, outcome=x.get("rr_outcome")) for x in items if x.get("kind") == k]
        out["kinds"][k] = {"logged": len(rk), **stats(rk)}
    return out


def track_note(kind: str) -> str:
    """홈 카드에 붙일 한 줄 성적: 과거 재현 20일 기준 (+ 실시간 기록이 쌓였으면 그것도)."""
    bt = load_backtest() or {}
    k = LIVE_TO_BT.get(kind, kind)
    s = ((bt.get("kinds") or {}).get(k) or {}).get("all") or {}
    base = ((bt.get("kinds") or {}).get("any") or {}).get("all") or {}
    if not s.get("n20"):
        return ""
    txt = f"과거 {s['n20']:,}번 중 20일 뒤 오른 비율 {s['win20']:.0f}% · 평균 {s['avg20']:+.1f}%"
    if base.get("win20") is not None:
        txt += f" (아무 날이나 샀을 때 {base['win20']:.0f}% · {base['avg20']:+.1f}%)"
    return txt


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["backtest", "resolve"])
    ap.add_argument("--period", default="10y")
    a = ap.parse_args(argv)
    if a.cmd == "backtest":
        backtest(a.period)
    else:
        print("판정:", resolve_open(force=True))


if __name__ == "__main__":
    sys.exit(main())

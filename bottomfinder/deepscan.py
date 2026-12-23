"""바닥권 종목 전수 스캔.

1단계 (빠름) : S&P500 + 나스닥100 + 주요 ETF + 코스피 상위 200 + 코스닥 상위 150 + 코인 20 — 약 900종목의
              2년 일봉을 묶음 다운로드 → Bottom Finder 차트 점수·과매도·낙폭 계산
2단계 (정밀) : 1단계 후보 상위 N개만 종합 분석(밸류·리비전·심리·수급·온체인·매크로) → 최종 바닥 점수
결과는 deepscan_results.json 에 저장되어 대시보드 '🔥 바닥권 종목' 에서 바로 열린다.
"""
from __future__ import annotations

import io
import json
import time
import os
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from . import data as D
from . import technical as T

ROOT = Path(__file__).resolve().parent.parent
RESULT = ROOT / "deepscan_results.json"
PROGRESS = ROOT / "deepscan_progress.json"
UNIVERSE_CACHE = ROOT / ".universe_cache.json"

ETFS = ["SPY", "QQQ", "IWM", "DIA", "SMH", "SOXX", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU", "XLRE", "XLC",
        "ARKK", "TLT", "GLD", "SLV", "EEM", "EWY", "EWJ", "FXI", "KWEB", "IBIT", "TQQQ", "SOXL", "XBI", "KRE", "ITB", "JETS", "URA"]
# 야후의 TON-USD·APT-USD·SUI-USD 는 다른 토큰이거나 데이터가 없어 제외
CRYPTO = [f"{c}-USD" for c in ("BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "ADA", "AVAX", "LINK", "DOT", "TRX", "LTC", "BCH",
                               "NEAR", "HBAR", "XLM", "ATOM", "ETC", "UNI", "AAVE")]


def _wiki(url: str, col: str) -> list[str]:
    r = D._get(url, timeout=20)
    if r is None:
        return []
    try:
        for t in pd.read_html(io.StringIO(r.text)):
            if col in t.columns:
                return t[col].astype(str).str.replace(".", "-", regex=False).tolist()
    except Exception:
        pass
    return []


def _naver_top(market: str, n: int) -> list[tuple[str, str]]:
    out = []
    for page in range(1, n // 100 + 2):
        r = D._get(f"https://m.stock.naver.com/api/stocks/marketValue/{market}?page={page}&pageSize=100", timeout=15)
        try:
            for s in r.json().get("stocks", []):
                if s.get("stockEndType") == "stock":
                    out.append((f"{s['itemCode']}.{'KQ' if market == 'KOSDAQ' else 'KS'}", s.get("stockName")))
        except Exception:
            break
        if len(out) >= n:
            break
    return out[:n]


def universe(refresh: bool = False) -> dict[str, dict]:
    """{티커: {name, market}} — 7일 캐시."""
    if not refresh and UNIVERSE_CACHE.exists() and time.time() - UNIVERSE_CACHE.stat().st_mtime < 7 * 86400:
        u = json.loads(UNIVERSE_CACHE.read_text(encoding="utf-8"))
        u = {k: v for k, v in u.items() if v["market"] != "crypto"}
        u.update({t: {"name": t.split("-")[0], "market": "crypto", "group": "Crypto"} for t in CRYPTO})
        if not any(v["market"] in ("jp", "cn", "hk") for v in u.values()):
            u.update(_asia_universe())
            UNIVERSE_CACHE.write_text(json.dumps(u, ensure_ascii=False), encoding="utf-8")
        return u
    u: dict[str, dict] = {}
    for t in _wiki("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", "Symbol"):
        u[t] = {"name": "", "market": "us", "group": "S&P500"}
    for t in _wiki("https://en.wikipedia.org/wiki/Nasdaq-100", "Ticker"):
        u.setdefault(t, {"name": "", "market": "us", "group": "Nasdaq100"})
    for t in ETFS:
        u.setdefault(t, {"name": "", "market": "us", "group": "ETF"})
    for t, nm in _naver_top("KOSPI", 200):
        u[t] = {"name": nm, "market": "kr", "group": "KOSPI200"}
    for t, nm in _naver_top("KOSDAQ", 150):
        u[t] = {"name": nm, "market": "kr", "group": "KOSDAQ150"}
    for t in CRYPTO:
        u[t] = {"name": t.split("-")[0], "market": "crypto", "group": "Crypto"}
    u.update(_asia_universe())
    UNIVERSE_CACHE.write_text(json.dumps(u, ensure_ascii=False), encoding="utf-8")
    return u


def _asia_universe() -> dict[str, dict]:
    """일본 · 중국 본토 · 홍콩 시가총액 상위 100씩."""
    from . import marketcap as MC
    out = {}
    for m, grp in (("jp", "Japan100"), ("cn", "China100"), ("hk", "HK100")):
        df = MC.asia_top(m, 100)
        for r in df.itertuples():
            out[r.ticker] = {"name": r.name, "market": m, "group": grp}
    return out


def _progress(stage: str, done: int, total: int, msg: str = ""):
    PROGRESS.write_text(json.dumps({"stage": stage, "done": done, "total": total, "msg": msg, "time": time.time(),
                                    "running": stage != "완료"}, ensure_ascii=False), encoding="utf-8")


def _screen_one(t: str, df: pd.DataFrame) -> dict | None:
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna(subset=["close"])
    if len(df) < 260 or df["close"].iloc[-1] <= 0:
        return None
    df.index = pd.to_datetime(df.index).tz_localize(None)
    bf = T.bottom_finder(df)
    last = bf.iloc[-1]
    c = df["close"]
    hi52 = c.iloc[-252:].max()
    sig_idx = np.where(bf["signal"].values)[0]
    days_since = (len(bf) - 1 - sig_idx[-1]) if len(sig_idx) else None
    up = bool(last["close"] > last["ema200"] and last["ema50"] > last["ema200"])
    return {
        "ticker": t, "price": float(c.iloc[-1]), "chg1d": float(c.iloc[-1] / c.iloc[-2] - 1) * 100,
        "tech": float(np.nan_to_num(last["score"])), "tech_max5": float(np.nan_to_num(bf["score"].iloc[-5:].max())),
        "rsi": float(last["rsi"]), "wrsi": None if pd.isna(last["htf_rsi"]) else float(last["htf_rsi"]),
        "dd52": float(c.iloc[-1] / hi52 - 1) * 100, "dist200": float(c.iloc[-1] / last["ema200"] - 1) * 100,
        "z": float(last["z"]), "signal_days": None if days_since is None else int(days_since),
        "knife": bool(last["knife"]), "uptrend": up,
        # ✅ 검증 조건 판정용 (오늘 종가 기준 · edge.bf_ok)
        "bf_sc": None if pd.isna(last["score_sm"]) else float(last["score_sm"]),
        "bf_trig": bool(last["hammer"] or last["engulf"] or last["bull_div"] or last["pullback"]),
        "atr": float(np.nan_to_num(T.atr(df, 14).iloc[-1])),
        "near252": float(c.iloc[-1] / df["high"].iloc[-252:].max() - 1) * 100,
        "spark": [round(float(x), 4) for x in c.iloc[-60:].values],
    }


def _screen_batch(items: list[tuple[str, pd.DataFrame]]) -> list[dict]:
    out = []
    for t, df in items:
        try:
            r = _screen_one(t, df)
        except Exception:
            r = None
        if r:
            out.append(r)
    return out


PRICE_CACHE = ROOT / ".price_cache.pkl"
FULL_REFRESH_DAYS = 7      # 일주일마다 2년치 전체 재다운로드 (배당·분할 조정 반영)
DL_THREADS = 32            # yfinance 내부 동시 다운로드 수
STAGE2_WORKERS = 8         # 2단계 동시 분석 수


def _download(tickers: list[str], period: str, chunk: int, quiet: bool = False) -> dict[str, pd.DataFrame]:
    """{티커: OHLCV}. yf.download 는 전역 상태를 공유해 외부 스레드 동시 호출이 안전하지 않으므로
    묶음은 순차로, 묶음 안에서 yfinance 자체 스레드(DL_THREADS개)로 병렬 다운로드한다."""
    parts = [tickers[i:i + chunk] for i in range(0, len(tickers), chunk)]
    out: dict[str, pd.DataFrame] = {}
    for k, part in enumerate(parts):
        if not quiet:
            _progress(f"1단계 가격 다운로드 ({period})", k, len(parts), part[0])
        try:
            data = yf.download([D.yh(t) for t in part], period=period, interval="1d", group_by="ticker", progress=False, threads=DL_THREADS,
                               auto_adjust=False)
        except Exception:
            data = None
        if data is None or data.empty:
            continue
        for t in part:
            try:
                df = data[D.yh(t)] if isinstance(data.columns, pd.MultiIndex) else data
                df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna(subset=["close"])
                df.index = pd.to_datetime(df.index).tz_localize(None)
                if len(df):
                    out[t] = df
            except Exception:
                pass
    from . import daygap as DG
    return DG.repair_many(out)                          # 야후가 종가를 비워 보낸 날을 메움


def load_prices(tickers: list[str], chunk: int = 120, quiet: bool = False) -> dict[str, pd.DataFrame]:
    """증분 가격 캐시: 평소엔 최근 7일만 받아 이어 붙이고, 일주일마다(또는 분할·배당 조정이 감지되면) 2년치 전체를 새로 받는다.
    결과 데이터는 매번 2년치 전체를 새로 받는 것과 같다."""
    import pickle
    cache, full_time = {}, 0.0
    try:
        with PRICE_CACHE.open("rb") as fp:
            blob = pickle.load(fp)
        cache, full_time = blob["prices"], blob["full_time"]
    except Exception:
        pass
    if not cache or time.time() - full_time > FULL_REFRESH_DAYS * 86400:
        prices = _download(tickers, "2y", chunk, quiet)
        full_time = time.time()
    else:
        recent = _download(tickers, "7d", chunk * 2, quiet)
        prices, refetch = {}, []
        for t in tickers:
            old, new = cache.get(t), recent.get(t)
            if old is None or new is None or old.empty:
                refetch.append(t)
                continue
            common = old.index.intersection(new.index)[-3:]
            # 겹치는 날 종가가 다르면 분할·배당으로 과거 가격이 조정된 것 → 그 종목만 전체 재다운로드
            if len(common) == 0 or (abs(old.loc[common, "close"] / new.loc[common, "close"] - 1) > 0.002).any():
                refetch.append(t)
                continue
            merged = pd.concat([old[~old.index.isin(new.index)], new]).sort_index()
            prices[t] = merged.iloc[-520:]
        if refetch:
            prices.update(_download(refetch, "2y", chunk, quiet))
    try:
        with PRICE_CACHE.open("wb") as fp:
            pickle.dump({"prices": {**cache, **prices}, "full_time": full_time}, fp)
    except Exception:
        pass
    return prices


# ---------- 가격 캐시 자동 준비 (스캔 버튼을 누르지 않아도) ----------
# 시장 체력 · RS 순위 · 모멘텀 화면이 쓰는 .price_cache.pkl 은 원래 스캔할 때만 만들어져서, 서버가 다시 켜지면 비어 있었다.
# 서버 미리 데우기(5분마다)와 그 화면들이 아래를 부르면, 없거나 하루 넘게 묵은 경우에만 뒤에서 가격만 받아 둔다 (점수 계산 없음).
PREP_THREAD = "bf-price-prep"   # 같은 이름의 스레드가 살아 있으면 새로 시작하지 않음 (모듈을 다시 읽어도 중복 없음)
PREP_MAX_AGE = 86400


def prices_age() -> float | None:
    """가격 캐시 나이(초) — 없으면 None."""
    try:
        return time.time() - PRICE_CACHE.stat().st_mtime
    except OSError:
        return None


def preparing() -> bool:
    import threading
    return any(t.name == PREP_THREAD and t.is_alive() for t in threading.enumerate())


def prepare_prices_async(max_age: float = PREP_MAX_AGE) -> str:
    """'ready'(쓸 만한 캐시 있음) · 'preparing'(뒤에서 받는 중) — 화면을 막지 않는다."""
    import threading
    age = prices_age()
    if age is not None and age < max_age:
        return "ready"
    if preparing():
        return "preparing"

    def job():
        import gc
        try:
            load_prices(list(universe()), chunk=100, quiet=True)   # 결과는 파일에만 — 돌려받은 큰 dict 는 바로 버림
        except Exception as e:  # noqa: BLE001
            try:
                from . import errlog as EL
                EL.note("가격 캐시 자동 준비", e)
            except Exception:
                pass
        finally:
            gc.collect()
    threading.Thread(target=job, daemon=True, name=PREP_THREAD).start()
    return "ready" if age is not None else "preparing"   # 묵은 캐시라도 있으면 그걸로 먼저 보여 줌


def run(stage2_n: int = 40, chunk: int = 300, refresh_universe: bool = False) -> dict:
    t0 = time.time()
    _progress("종목 목록 수집", 0, 1)
    u = universe(refresh_universe)
    tickers = list(u)
    t1 = time.time()
    prices = load_prices(tickers, chunk)
    t_dl = time.time() - t1
    rows: list[dict] = []
    items = [(t, prices[t]) for t in tickers if t in prices]
    # 차트 점수 계산은 CPU 작업 → 여러 프로세스로 나눠 계산 (계산식은 동일)
    workers = max(1, min(8, (os.cpu_count() or 2) - 1))
    batches = [items[i::workers * 4] for i in range(workers * 4)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for k, res in enumerate(ex.map(_screen_batch, batches)):
            _progress("1단계 차트 계산", k + 1, len(batches))
            for r in res:
                r.update(u[r["ticker"]])
                rows.append(r)
    t_s1 = time.time() - t1
    _progress("1단계 차트 계산", len(tickers), len(tickers))

    # ✅ 검증 조건 (edge.SWING) — 시장 신호등은 시장별로 한 번만
    from . import edge as EG
    from . import signals as SG
    lights = {}
    for m in ("us", "kr"):
        try:
            lights[m] = (SG.light(m) or {}).get("score")
        except Exception:  # noqa: BLE001
            lights[m] = None
    for r in rows:
        m = r.get("market")
        ok = m in lights and EG.bf_ok(m, r.get("bf_sc"), r.get("bf_trig"), r.get("near252"), lights.get(m))
        r["edge"] = bool(ok)
        if ok:
            p = EG.plan("bf", m, r["price"], r.get("atr") or 0) or {}
            r.update(edge_stop=p.get("stop"), edge_target=p.get("target"), edge_hold=p.get("hold"))

    df = pd.DataFrame(rows)
    # 후보: 차트 점수 상위 + 최근 BOTTOM 신호 + 깊은 낙폭·과매도
    df["pre"] = df["tech_max5"] + np.where(df["signal_days"].fillna(99) <= 5, 15, 0) + np.clip(-df["dd52"] - 20, 0, 30) * 0.3 \
        + np.clip(35 - df["rsi"], 0, 15)
    cand = df.sort_values("pre", ascending=False).head(stage2_n)["ticker"].tolist()
    cand += [t for t in df.loc[df["edge"], "ticker"] if t not in cand]       # 검증 조건 통과 종목은 항상 정밀 분석

    from . import scoring as S  # 지연 import (무거움)
    regime = S.get_regime()
    sents = {"us": S.market_sentiment_block(), "kr": S.kr_sentiment_block()}
    for m in ("jp", "cn", "hk"):
        if any(u[t]["market"] == m for t in cand):
            sents[m] = S.asia_sentiment_block(m)
    detail = {}
    t2 = time.time()

    def one(t):
        try:
            a = S.analyze(t, sentiment_cache=sents.get(D.market_of(t)), light=True, regime=regime)
        except Exception:
            return t, None
        if a is None:
            return t, None
        return t, {"name": a.name, "total": a.total, "raw_total": a.raw_total, "top": a.top_total, "label": a.label,
                   "blocks": {k: a.blocks[k].score for k in a.weights}, "alerts": a.alerts, "warnings": a.warnings,
                   "trend_text": a.trend["text"] if a.trend else ""}

    # 종목별 분석은 대부분 네트워크 대기 → 스레드 병렬 (분석 내용은 순차 실행과 동일)
    with ThreadPoolExecutor(max_workers=STAGE2_WORKERS) as ex:
        futs = [ex.submit(one, t) for t in cand]
        for j, fu in enumerate(as_completed(futs)):
            t, d = fu.result()
            _progress("2단계 종합 분석", j + 1, len(cand), t)
            if d:
                detail[t] = d
    t_s2 = time.time() - t2
    df["total"] = df["ticker"].map(lambda t: detail.get(t, {}).get("total"))
    df["top"] = df["ticker"].map(lambda t: detail.get(t, {}).get("top"))
    df["label"] = df["ticker"].map(lambda t: detail.get(t, {}).get("label"))
    df["alerts"] = df["ticker"].map(lambda t: detail.get(t, {}).get("alerts", []))
    df["blocks"] = df["ticker"].map(lambda t: detail.get(t, {}).get("blocks", {}))
    df["trend_text"] = df["ticker"].map(lambda t: detail.get(t, {}).get("trend_text", ""))
    df["name"] = [detail.get(t, {}).get("name") or n or t for t, n in zip(df["ticker"], df["name"])]
    out = {"time": datetime.now().isoformat(timespec="seconds"), "elapsed": round(time.time() - t0), "n_universe": len(tickers),
           "timing": {"download": round(t_dl), "stage1": round(t_s1), "stage2": round(t_s2)},
           "n_screened": len(df), "regime": regime.label, "multiplier": regime.multiplier,
           "rows": json.loads(df.replace({np.nan: None}).to_json(orient="records", force_ascii=False))}
    RESULT.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    _progress("완료", 1, 1, f"{len(df)}종목 · {round(time.time() - t0)}초")
    return out


_LOAD_CACHE: dict = {}


def load() -> dict | None:
    """스캔 결과 (1MB 넘는 파일) — 파일이 바뀌었을 때만 다시 읽는다."""
    try:
        mt = RESULT.stat().st_mtime
        hit = _LOAD_CACHE.get("r")
        if hit and hit[0] == mt:
            return hit[1]
        val = json.loads(RESULT.read_text(encoding="utf-8"))
        _LOAD_CACHE["r"] = (mt, val)
        return val
    except Exception:
        return None


def progress() -> dict | None:
    try:
        return json.loads(PROGRESS.read_text(encoding="utf-8"))
    except Exception:
        return None


if __name__ == "__main__":
    import sys
    r = run(stage2_n=int(sys.argv[1]) if len(sys.argv) > 1 else 40)
    print(f"완료: {r['n_screened']}종목, {r['elapsed']}초  (단계별: {r['timing']})")

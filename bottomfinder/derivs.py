"""코인 파생 · 주문 흐름 데이터 — 코인글래스(CoinGlass) 같은 전문가 차트 지표용. 모두 무료 · 키 필요 없음.

출처
- 미결제약정(OI) · 테이커 매수/매도 · 롱숏 계정비 · 상위 트레이더 롱숏(계정·포지션) : OKX rubik 통계 (USDT 무기한)
- 펀딩비 : OKX funding-rate-history (8시간마다)
- 코인베이스 프리미엄 : 코인베이스 USD 종가 ÷ OKX USDT 종가 − 1  (미국 큰손 매수세)
- 김치 프리미엄 : 업비트 원화 종가 ÷ (OKX USDT 종가 × 원/달러) − 1  (모든 코인 차트)
- 공포·탐욕 지수 : alternative.me (하루 1번)

OKX 통계는 2초에 5번까지라 순서대로 천천히 부른다. 화면은 기다리지 않는다(swr 로 뒤에서 받음).
공개 함수는 예외를 던지지 않는다.
"""
from __future__ import annotations

import threading
import time

import numpy as np
import pandas as pd
import requests

from . import data as D

OKX = "https://www.okx.com"
# 차트 봉 → OKX 통계 주기 (1·3분은 5분 값을 씀 · 3시간은 1시간 값)
PER = {"1분": "5m", "3분": "5m", "5분": "5m", "15분": "15m", "30분": "30m", "1시간": "1H", "2시간": "2H", "3시간": "1H",
       "4시간": "4H", "일": "1D", "주": "1W", "월": "1M"}
CANDLE = {"5m": "5m", "15m": "15m", "30m": "30m", "1H": "1H", "2H": "2H", "4H": "4H", "1D": "1Dutc", "1W": "1Wutc", "1M": "1Mutc"}
OK_FOR_CB = {"5m": "5m", "15m": "15m", "30m": "15m", "1H": "1H", "2H": "1H", "4H": "1H", "1D": "1D", "1W": "1D", "1M": "1D"}
UPBIT = {"5m": "minutes/5", "15m": "minutes/15", "30m": "minutes/30", "1H": "minutes/60", "2H": "minutes/60", "4H": "minutes/240",
         "1D": "days", "1W": "days", "1M": "days"}
CB_GRAN = {"5m": 300, "15m": 900, "30m": 900, "1H": 3600, "2H": 3600, "4H": 3600, "1D": 86400, "1W": 86400, "1M": 86400}
_locks: dict = {}                    # 주소마다 2초에 5번 (OKX 한도는 주소별) → 주소끼리는 동시에
_glock = threading.Lock()
_UA = {"User-Agent": "Mozilla/5.0 (Lucid-sigma chart)"}


def coin_of(ticker: str) -> str | None:
    """코인 차트면 'BTC' 같은 코인 이름, 아니면 None."""
    try:
        return ticker.split("-")[0].upper() if D.is_crypto(ticker) else None
    except Exception:  # noqa: BLE001
        return None


def _okx(path: str, params: dict) -> list:
    with _glock:
        lk = _locks.setdefault(path, [threading.Lock(), 0.0])
    with lk[0]:                                        # 같은 주소는 2초에 5번 이하
        w = 0.42 - (time.time() - lk[1])
        if w > 0:
            time.sleep(w)
        lk[1] = time.time()
    try:
        r = requests.get(OKX + path, params=params, timeout=8, headers=_UA)
        j = r.json()
        return (j.get("data") or []) if str(j.get("code")) == "0" else []
    except Exception:  # noqa: BLE001
        return []


def _pages(path: str, params: dict, pages: int) -> list:
    out, end = [], None
    for _ in range(pages):
        d = _okx(path, {**params, "limit": 100, **({"end": end} if end else {})})
        if not d:
            break
        out += d
        end = int(d[-1][0]) - 1
        if len(d) < 100:
            break
    return out


def _ser(rows: list, col: int) -> pd.Series:
    if not rows:
        return pd.Series(dtype=float)
    idx = pd.to_datetime([int(r[0]) for r in rows], unit="ms")
    s = pd.Series([float(r[col]) for r in rows], index=idx, dtype=float).sort_index()
    return s[~s.index.duplicated(keep="last")]


def _funding(inst: str, n: int) -> list:
    fr, after = [], None
    for _ in range(n):
        d = _okx("/api/v5/public/funding-rate-history", {"instId": inst, "limit": 100, **({"after": after} if after else {})})
        if not d:
            break
        fr += [[x["fundingTime"], x.get("realizedRate") or x.get("fundingRate")] for x in d]
        after = d[-1]["fundingTime"]
        if len(d) < 100:
            break
    return fr


def fetch(coin: str, per: str, pages: int = 4) -> dict:
    """{oi, tb, ts, ls, ta, tp, fr} pd.Series (UTC). 이 코인이 OKX 무기한에 없으면 {}. 여섯 가지를 동시에 받음."""
    from concurrent.futures import ThreadPoolExecutor
    inst = f"{coin}-USDT-SWAP"
    q = {"instId": inst, "period": per}
    R = "/api/v5/rubik/stat/"
    with ThreadPoolExecutor(6) as ex:
        f = {k: ex.submit(_pages, R + path, {**q, **extra}, pages) for k, path, extra in (
            ("oi", "contracts/open-interest-history", {}), ("tk", "taker-volume-contract", {"unit": 2}),
            ("ls", "contracts/long-short-account-ratio-contract", {}),
            ("ta", "contracts/long-short-account-ratio-contract-top-trader", {}),
            ("tp", "contracts/long-short-position-ratio-contract-top-trader", {}))}
        f_fr = ex.submit(_funding, inst, 4 if per in ("1D", "1W", "1M") else 2)
        oi = _ser(f["oi"].result(), 3)
        if oi.empty:
            return {}
        tk = f["tk"].result()
        out = {"oi": oi, "ts": _ser(tk, 1), "tb": _ser(tk, 2), "ls": _ser(f["ls"].result(), 1),
               "ta": _ser(f["ta"].result(), 1), "tp": _ser(f["tp"].result(), 1), "fr": _ser(f_fr.result(), 1) * 100}   # 펀딩비 %
    return {k: v for k, v in out.items() if not v.empty}


def _okx_close(coin: str, per: str, pages: int = 3) -> pd.Series:
    rows = []
    after = None
    for _ in range(pages):
        d = _okx("/api/v5/market/history-candles", {"instId": f"{coin}-USDT", "bar": CANDLE.get(per, "1H"), "limit": 100,
                                                      **({"after": after} if after else {})})
        if not d:
            break
        rows += d
        after = d[-1][0]
        if len(d) < 100:
            break
    return _ser(rows, 4)


def cb_premium(coin: str, per: str) -> pd.Series:
    """코인베이스 프리미엄 % (코인베이스에 USD 마켓이 있는 코인만)."""
    try:
        r = requests.get(f"https://api.exchange.coinbase.com/products/{coin}-USD/candles",
                         params={"granularity": CB_GRAN.get(per, 3600)}, timeout=8, headers=_UA)
        js = r.json() if r.ok else []
        if not isinstance(js, list) or not js:
            return pd.Series(dtype=float)
        cb = pd.Series({pd.Timestamp(int(x[0]), unit="s"): float(x[4]) for x in js}).sort_index()
        ok = _okx_close(coin, OK_FOR_CB.get(per, "1H"), 3)   # 코인베이스 봉과 같은 길이의 봉끼리 비교
        if ok.empty:
            return pd.Series(dtype=float)
        ok = ok.reindex(cb.index, method="ffill")
        return ((cb / ok - 1) * 100).dropna().iloc[:-1]   # 마지막(진행 중) 봉은 두 거래소 시각이 달라 튀므로 뺌
    except Exception:  # noqa: BLE001
        return pd.Series(dtype=float)


@D.ttl_cache(3 * 3600)
def fng() -> pd.Series:
    """코인 공포·탐욕 지수 (0 극단 공포 ~ 100 극단 탐욕), 하루 단위."""
    try:
        js = requests.get("https://api.alternative.me/fng/", params={"limit": 0, "format": "json"}, timeout=10, headers=_UA).json()
        s = pd.Series({pd.Timestamp(int(x["timestamp"]), unit="s"): float(x["value"]) for x in js.get("data", [])}).sort_index()
        return s
    except Exception:  # noqa: BLE001
        return pd.Series(dtype=float)


def upbit_close(coin: str, per: str, pages: int = 2) -> pd.Series:
    """업비트 원화 종가 (UTC 봉 시작 시각)."""
    rows, to = {}, None
    for _ in range(pages):
        try:
            r = requests.get(f"https://api.upbit.com/v1/candles/{UPBIT.get(per, 'minutes/60')}",
                             params={"market": f"KRW-{coin}", "count": 200, **({"to": to} if to else {})}, timeout=8, headers=_UA)
            js = r.json() if r.ok else []
        except Exception:  # noqa: BLE001
            break
        if not isinstance(js, list) or not js:
            break
        for x in js:
            rows[pd.Timestamp(x["candle_date_time_utc"])] = float(x["trade_price"])
        to = js[-1]["candle_date_time_utc"].replace("T", " ")
        if len(js) < 200:
            break
    return pd.Series(rows, dtype=float).sort_index()


def kimchi(coin: str, per: str) -> pd.Series:
    """김치 프리미엄 % = 업비트 원화 ÷ (OKX USDT × 원/달러) − 1."""
    up = upbit_close(coin, per)
    if up.empty:
        return pd.Series(dtype=float)
    ok = _okx_close(coin, OK_FOR_CB.get(per, "1H") if UPBIT.get(per) != "minutes/240" else "4H", 4)
    fx = usdkrw()
    if ok.empty or fx.empty:
        return pd.Series(dtype=float)
    ok = ok.reindex(up.index, method="ffill")
    f = fx.reindex(up.index, method="ffill")
    return ((up / (ok * f) - 1) * 100).dropna()


@D.ttl_cache(3 * 3600)
def usdkrw() -> pd.Series:
    try:
        s = D.history("KRW=X", period="2y")["close"]
        s.index = pd.DatetimeIndex(s.index).tz_localize(None)
        return s.dropna()
    except Exception:  # noqa: BLE001
        return pd.Series(dtype=float)


def raw(ticker: str, tf: str) -> dict:
    """차트 1개에 필요한 모든 파생 데이터 (뒤에서 한 번에 받음)."""
    coin = coin_of(ticker)
    if not coin:
        return {}
    per = PER.get(tf, "1D")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        f_cb = ex.submit(cb_premium, coin, per)
        f_kp = ex.submit(kimchi, coin, per)
        out = fetch(coin, per)
        if not out:
            return {"none": True}
        cbp = f_cb.result()
        kp = f_kp.result()
    if not cbp.empty:
        out["cbp"] = cbp
    if not kp.empty:
        out["kp"] = kp
    f = fng()
    if not f.empty:
        out["fng"] = f
    return out


def _pack(vals: list) -> list:
    """앞쪽 빈칸(null)을 빼고 [시작 위치, 값들] 로 (차트에 보내는 크기를 줄임)."""
    i = next((j for j, v in enumerate(vals) if v is not None), len(vals))
    return [i, vals[i:]]


def align(rw: dict, px: pd.DataFrame) -> dict:
    """받아 둔 데이터를 차트 봉 시각에 맞춘 배열로 → {이름: [시작 위치, 값들]} (없는 칸은 null)."""
    if not rw or px is None or px.empty:
        return {}
    if rw.get("none"):
        return {"none": 1}
    idx = pd.DatetimeIndex(px.index).tz_localize(None)

    def al(s: pd.Series, nd: int):
        s = s.sort_index()
        s = s[~s.index.duplicated(keep="last")]
        a = s.reindex(idx, method="ffill").where(idx >= s.index[0])   # 받은 범위보다 옛날은 비움
        return _pack([None if pd.isna(v) else round(float(v), nd) for v in a.values])

    out = {}
    for k, nd in (("oi", 0), ("tb", 0), ("ts", 0), ("ls", 3), ("ta", 3), ("tp", 3), ("cbp", 4), ("fng", 0), ("fr", 5), ("kp", 3)):
        if k in rw and not rw[k].empty:
            out[k] = al(rw[k], nd)
    return out

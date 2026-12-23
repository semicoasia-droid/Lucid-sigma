"""비트코인 온체인 · 파생 · 수급 데이터 (무료 공개 API).

- 미결제약정(OI), 롱숏비율 : 바이낸스 선물 (실패 시 바이빗)
- MVRV                 : Coin Metrics 커뮤니티 API (실현가치 대비 시가총액)
- 해시레이트             : blockchain.info → Hash Ribbons (채굴자 항복)
- 스테이블코인 공급        : DefiLlama (대기 매수 자금)
- 코인베이스 프리미엄      : 코인베이스(미국 기관) vs 바이낸스 가격 차
"""
from __future__ import annotations

import pandas as pd

from . import data as D


@D.ttl_cache(600)
def open_interest(symbol: str = "BTCUSDT", period: str = "1d", limit: int = 30) -> pd.Series:
    """미결제약정 (USD). 바이낸스는 최근 30일만 제공."""
    r = D._get(f"https://fapi.binance.com/futures/data/openInterestHist?symbol={symbol}&period={period}&limit={limit}")
    if r is not None:
        try:
            return pd.Series({pd.to_datetime(x["timestamp"], unit="ms"): float(x["sumOpenInterestValue"]) for x in r.json()}).sort_index()
        except Exception:
            pass
    iv = {"1d": "1d", "4h": "4h", "1h": "1h"}.get(period, "1d")
    r = D._get(f"https://api.bybit.com/v5/market/open-interest?category=linear&symbol={symbol}&intervalTime={iv}&limit={min(limit, 200)}")
    if r is not None:
        try:
            px = D.last_close(symbol.replace("USDT", "-USD")) or 1
            return pd.Series({pd.to_datetime(int(x["timestamp"]), unit="ms"): float(x["openInterest"]) * px
                              for x in r.json()["result"]["list"]}).sort_index()
        except Exception:
            pass
    return pd.Series(dtype=float)


@D.ttl_cache(600)
def long_short_ratio(symbol: str = "BTCUSDT") -> pd.Series:
    r = D._get(f"https://fapi.binance.com/futures/data/globalLongShortAccountRatio?symbol={symbol}&period=1d&limit=30")
    if r is None:
        return pd.Series(dtype=float)
    try:
        return pd.Series({pd.to_datetime(x["timestamp"], unit="ms"): float(x["longShortRatio"]) for x in r.json()}).sort_index()
    except Exception:
        return pd.Series(dtype=float)


@D.ttl_cache(3600 * 6)
def mvrv(asset: str = "btc") -> pd.Series:
    url = (f"https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets={asset}"
           f"&metrics=CapMVRVCur&frequency=1d&start_time=2011-01-01&page_size=10000")
    out = {}
    for _ in range(3):
        r = D._get(url, timeout=30)
        if r is None:
            break
        try:
            js = r.json()
        except Exception:
            break
        for x in js.get("data", []):
            if x.get("CapMVRVCur"):
                out[pd.to_datetime(x["time"][:10])] = float(x["CapMVRVCur"])
        url = js.get("next_page_url")
        if not url:
            break
    return pd.Series(out).sort_index()


@D.ttl_cache(3600 * 6)
def hashrate() -> pd.Series:
    r = D._get("https://api.blockchain.info/charts/hash-rate?timespan=3years&format=json&sampled=false", timeout=30)
    if r is None:
        return pd.Series(dtype=float)
    try:
        return pd.Series({pd.to_datetime(v["x"], unit="s"): v["y"] for v in r.json()["values"]}).sort_index()
    except Exception:
        return pd.Series(dtype=float)


def hash_ribbons(hr: pd.Series) -> dict | None:
    """30일선 < 60일선 = 채굴자 항복. 30일선이 60일선을 다시 상향 돌파 = 역사적 매수 신호."""
    if len(hr) < 90:
        return None
    s = hr.resample("D").mean().interpolate()
    m30, m60 = s.rolling(30).mean(), s.rolling(60).mean()
    capit = m30 < m60
    recovered = (~capit) & capit.shift(1, fill_value=False)
    last_rec = recovered[recovered].index.max() if recovered.any() else None
    days_since = (s.index[-1] - last_rec).days if last_rec is not None else None
    return {"m30": m30, "m60": m60, "capitulation": bool(capit.iloc[-1]),
            "capit_days": int(capit.iloc[::-1].cumprod().sum()), "recovery_date": last_rec, "days_since_recovery": days_since}


@D.ttl_cache(3600 * 6)
def stablecoin_supply() -> pd.Series:
    r = D._get("https://stablecoins.llama.fi/stablecoincharts/all", timeout=30)
    if r is None:
        return pd.Series(dtype=float)
    try:
        return pd.Series({pd.to_datetime(int(x["date"]), unit="s"): sum((x.get("totalCirculatingUSD") or {}).values())
                          for x in r.json()}).sort_index()
    except Exception:
        return pd.Series(dtype=float)


@D.ttl_cache(60)
def coinbase_premium(coin: str = "BTC") -> float | None:
    a = D._get(f"https://api.exchange.coinbase.com/products/{coin}-USD/ticker")
    b = D._get(f"https://api.binance.com/api/v3/ticker/price?symbol={coin}USDT")
    try:
        return float(a.json()["price"]) / float(b.json()["price"]) - 1
    except Exception:
        return None


_BN_DOWN = [0.0]


@D.ttl_cache(15)
def live_price(coin: str = "BTC") -> dict:
    """실시간 시세: 바이낸스 USDT, 업비트 KRW."""
    import time
    out = {}
    if time.time() - _BN_DOWN[0] > 600:                 # 사이트 서버(미국)에서는 바이낸스가 막힘 → 막혔으면 10분 동안 묻지 않음
        b = D._get(f"https://api.binance.com/api/v3/ticker/24hr?symbol={coin}USDT", timeout=8)
        try:
            j = b.json()
            if time.time() * 1000 - float(j.get("closeTime") or 0) < 3_600_000:     # 거래가 끝난 코인은 멈춘 옛 값을 주므로 (TON → GRAM) 버림
                out["usd"], out["chg24h"] = float(j["lastPrice"]), float(j["priceChangePercent"])
        except Exception:
            if b is None:
                _BN_DOWN[0] = time.time()
    if not out.get("usd"):
        from . import daygap as DG
        q = DG.quotes([f"{coin}-USD"]).get(f"{coin}-USD")
        if q:
            out["usd"], out["chg24h"] = q["price"], q["chg"]
    out["krw"] = D.upbit_price(f"KRW-{coin}")
    return out


def derivatives_capitulation(coin: str = "BTC") -> dict:
    """OI 급감 + 펀딩비 음전환이 동시에 = 레버리지 롱 강제청산 완료(진바닥 확률 최고)."""
    oi = open_interest(f"{coin}USDT")
    fr = D.funding_rate(f"{coin}USDT")
    out = {"oi": oi, "funding": fr}
    if len(oi) >= 8:
        out["oi_chg_3d"] = float(oi.iloc[-1] / oi.iloc[-4] - 1)
        out["oi_chg_7d"] = float(oi.iloc[-1] / oi.iloc[-8] - 1)
        out["oi_from_peak"] = float(oi.iloc[-1] / oi.max() - 1)
    if len(fr) >= 3:
        out["funding_now"] = float(fr.iloc[-3:].mean())
        out["funding_min_7d"] = float(fr.iloc[-21:].min())
    flush = out.get("oi_chg_7d", 0) <= -0.10 or out.get("oi_from_peak", 0) <= -0.20
    neg = out.get("funding_min_7d", 1) < 0
    out["flush"], out["negative_funding"] = flush, neg
    out["capitulation"] = flush and neg
    return out

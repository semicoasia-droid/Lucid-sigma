"""⚡ 단타 · 실시간 데이터 (Streamlit 없음 — 모든 공개 함수는 실패해도 예외 대신 None / {} / 빈 DataFrame).

출처와 실제 지연 (2026-12 확인)
- 한국 주식 시세·분봉·분 단위 체결 : 네이버 증권 (polling.finance.naver.com · api.stock.naver.com ·
  stock.naver.com intraday-prices) — 거래소 실시간(delayTime 0), NXT 프리/애프터 포함
- 한국 호가 : 네이버 askingPrice(10단계)를 먼저 시도 — 2026-12 현재 비로그인 공개 API 는 잔량을 0 으로만 내려줘서
  다음 금융 quotes 의 최우선 매수1/매도1 호가로 대체 (잔량 없음)
- 한국 거래원 외국계 추정, 시장 투자자별 순매수(분 단위), 외국인 선물  : stock.naver.com (장중 잠정치)
- 한국 순위 (거래대금·상승률·하락률·거래량 급증)                     : stock.naver.com /api/domestic/market/stock/ranking
- 미국 주식 시세(정규장·프리/애프터)                                 : 네이버 해외주식 polling (delayTime 0 = 실시간 표기)
- 미국 1분봉(프리·애프터 포함) · 일봉 · 5분봉 이력                    : Yahoo chart API (지연은 마지막 봉 시각으로 직접 측정)
- 미국 스캐너                                                        : Yahoo 사전정의 스크리너 (exchangeDataDelayedBy 필드 그대로 표기, 보통 0~15분)
- 지수·선물·VIX·DXY·금리                                             : Yahoo spark (CME 선물 약 10분, CBOE 지수 약 15분 지연)
- 코인 시세·1분봉(테이커 매수량 포함)·호가·체결·펀딩·미결제약정      : 바이낸스 공개 REST (실패 시 OKX → 바이빗/업비트)
- 코인 청산                                                          : pro_data.crypto_liquidations (OKX)
"""
from __future__ import annotations

import functools
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote as _q

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter

from . import data as D

KST = timezone(timedelta(hours=9))
UTC = timezone.utc
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
       "Chrome/131.0 Safari/537.36")
NAVER_M = "https://m.stock.naver.com/api"
NAVER_S = "https://stock.naver.com"
NAVER_POLL = "https://polling.finance.naver.com/api/realtime"
NAVER_CHART = "https://api.stock.naver.com/chart"
YH = "https://query1.finance.yahoo.com"
BN, BNF = "https://api.binance.com", "https://fapi.binance.com"
BN_PUBLIC = "https://data-api.binance.vision"   # 공개 시세 전용 (미국에서도 열림)

COIN_SET = {"BTC", "ETH", "SOL", "XRP", "DOGE", "BNB", "ADA", "AVAX", "LINK", "DOT", "TRX", "SUI", "TON", "LTC",
            "BCH", "NEAR", "HBAR", "XLM", "ATOM", "ETC", "UNI", "AAVE", "SHIB", "PEPE"}
_BARE_COINS = {"BTC", "ETH", "SOL", "XRP", "DOGE", "BNB", "ADA", "AVAX", "SUI", "PEPE", "SHIB", "TRX"}
COIN_KO = {"비트코인": "BTC", "이더리움": "ETH", "솔라나": "SOL", "리플": "XRP", "도지코인": "DOGE", "도지": "DOGE",
           "에이다": "ADA", "아발란체": "AVAX", "체인링크": "LINK", "폴카닷": "DOT", "트론": "TRX", "수이": "SUI"}

# ---------------------------------------------------------------------------
# HTTP — 연결 재사용(keep-alive)으로 1회 요청을 수백 ms 줄인다. 출처별 응답시간 기록.
# ---------------------------------------------------------------------------

_S = requests.Session()
_S.mount("https://", HTTPAdapter(pool_connections=24, pool_maxsize=48, max_retries=0))
_S.mount("http://", HTTPAdapter(pool_connections=8, pool_maxsize=16, max_retries=0))
STATS: dict[str, dict] = {}          # host → {"ms", "ok", "ts", "n_fail"}
_STATS_LOCK = threading.Lock()


def _host(url: str) -> str:
    try:
        return url.split("/")[2]
    except Exception:  # noqa: BLE001
        return url


def _record(url: str, ms: float, ok: bool):
    h = _host(url)
    with _STATS_LOCK:
        s = STATS.setdefault(h, {"ms": None, "ok": None, "ts": 0.0, "n_fail": 0})
        s["ms"], s["ok"], s["ts"] = round(ms), ok, time.time()
        s["n_fail"] = 0 if ok else s["n_fail"] + 1


def _json(url: str, referer: str | None = None, timeout: float = 6.0):
    h = {"User-Agent": _UA, "Accept": "application/json, text/plain, */*"}
    if referer:
        h["Referer"] = referer
    t0 = time.perf_counter()
    try:
        r = _S.get(url, headers=h, timeout=timeout)
        r.raise_for_status()
        js = r.json()
        _record(url, (time.perf_counter() - t0) * 1000, True)
        return js
    except Exception:  # noqa: BLE001
        _record(url, (time.perf_counter() - t0) * 1000, False)
        return None


def _n(x) -> float | None:
    """'1,234' / '+5.2' / 1234 → float. '-', '', None, 숫자 아님 → None."""
    if x is None:
        return None
    if isinstance(x, (int, float, np.floating, np.integer)):
        f = float(x)
        return None if math.isnan(f) or math.isinf(f) else f
    s = str(x).replace(",", "").replace("+", "").strip()
    if not s or s == "-":
        return None
    try:
        f = float(s)
        return None if math.isnan(f) or math.isinf(f) else f
    except ValueError:
        return None


def _safe(default):
    """예외를 기본값으로 바꾸는 장식자 (default 가 callable 이면 호출해서 새 객체)."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **k):
            try:
                return fn(*a, **k)
            except Exception:  # noqa: BLE001
                return default() if callable(default) else default
        return wrapper
    return deco


def _empty(v) -> bool:
    if v is None:
        return True
    if isinstance(v, (pd.DataFrame, pd.Series, dict, list, tuple)):
        return len(v) == 0
    return False


_MEMO_MAX = 160


def _keep(seconds: int):
    """긴 TTL 캐시 — 실패(빈 값)는 저장하지 않고, 새로 받기 실패 시 지난 값을 돌려준다."""
    def deco(fn):
        store: dict = {}
        lock = threading.Lock()

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            key = (args, tuple(sorted(kwargs.items())))
            hit = store.get(key)
            if hit and time.time() - hit[0] < seconds:
                return hit[1]
            try:
                val = fn(*args, **kwargs)
            except Exception:  # noqa: BLE001
                val = None
            if not _empty(val):
                with lock:
                    store[key] = (time.time(), val)
                    if len(store) > _MEMO_MAX:   # 종목마다 쌓여 메모리가 끝없이 늘지 않게 — 가장 오래된 것부터
                        for k, _ in sorted(store.items(), key=lambda kv: kv[1][0])[:len(store) - _MEMO_MAX * 3 // 4]:
                            store.pop(k, None)
                return val
            return hit[1] if hit else val

        wrapper.cache_clear = store.clear  # type: ignore[attr-defined]
        return wrapper
    return deco


# ---------------------------------------------------------------------------
# 병렬 수집 — 느린 출처 하나가 화면을 막지 않게. 시간 안에 못 오면 '마지막 정상 값'(나이 표시)을 쓴다.
# ---------------------------------------------------------------------------

_POOL = ThreadPoolExecutor(max_workers=24, thread_name_prefix="daytrade")
_LAST: dict = {}                     # (이름, 인자) → (시각, 값)


def gather(jobs: dict, timeout: float = 4.0) -> tuple[dict, dict]:
    """{이름: (함수, 인자...)} 동시 실행 → ({이름: 값}, {이름: 값의 나이(초) — 0 이면 이번에 받은 값}).
    시간 초과 작업은 백그라운드에서 계속 받아 _LAST 에 저장 → 다음 갱신 때 바로 보인다."""
    futs = {}
    for name, spec in jobs.items():
        key = (spec[0].__name__, spec[1:])

        def run(fn=spec[0], args=spec[1:], key=key):
            v = fn(*args)
            if not _empty(v):
                _LAST[key] = (time.time(), v)
                if len(_LAST) > 300:
                    for k, _ in sorted(list(_LAST.items()), key=lambda kv: kv[1][0])[:100]:
                        _LAST.pop(k, None)
            return v
        futs[name] = (_POOL.submit(run), key)
    wait([f for f, _ in futs.values()], timeout=timeout)
    out, age = {}, {}
    for name, (f, key) in futs.items():
        v = None
        if f.done():
            try:
                v = f.result()
            except Exception:  # noqa: BLE001
                v = None
        if _empty(v) and key in _LAST:
            ts, v = _LAST[key]
            age[name] = time.time() - ts
        else:
            age[name] = 0.0
        out[name] = v
    return out, age


# ---------------------------------------------------------------------------
# 시간 · 세션
# ---------------------------------------------------------------------------

def now_kst() -> datetime:
    return datetime.now(KST)


def _now_tz(tz: str) -> datetime:
    return pd.Timestamp.now(tz=tz).to_pydatetime()


def us_session(now: datetime | None = None) -> str:
    """'pre' 04:00–09:30 · 'reg' 09:30–16:00 · 'post' 16:00–20:00 · 'closed' (ET, 공휴일은 모름)."""
    n = now or _now_tz("America/New_York")
    if n.weekday() >= 5:
        return "closed"
    hm = n.hour * 100 + n.minute
    return "pre" if 400 <= hm < 930 else "reg" if 930 <= hm < 1600 else "post" if 1600 <= hm < 2000 else "closed"


def kr_session(now: datetime | None = None) -> str:
    """'pre' NXT 08:00–08:50 · 'auction' 08:50–09:00 · 'reg' 09:00–15:30 · 'post' NXT 15:30–20:00 · 'closed'."""
    n = now or now_kst()
    if n.weekday() >= 5:
        return "closed"
    hm = n.hour * 100 + n.minute
    if 800 <= hm < 850:
        return "pre"
    if 850 <= hm < 900:
        return "auction"
    if 900 <= hm < 1530:
        return "reg"
    if 1530 <= hm < 2000:
        return "post"
    return "closed"


SESSION_KO = {"pre": "프리마켓", "auction": "동시호가", "reg": "정규장", "post": "애프터마켓", "closed": "장 마감",
              "24h": "24시간"}

MARKET_META = {
    "us": {"tz": "America/New_York", "open": (9, 30), "close": (16, 0), "cur": "USD"},
    "kr": {"tz": "Asia/Seoul", "open": (9, 0), "close": (15, 30), "cur": "KRW"},
    "crypto": {"tz": "UTC", "open": (0, 0), "close": (24, 0), "cur": "USD"},
}


def session_of(market: str) -> str:
    if market == "us":
        return us_session()
    if market == "kr":
        return kr_session()
    if market == "crypto":
        return "24h"
    return "closed"


# ---------------------------------------------------------------------------
# 종목 해석
# ---------------------------------------------------------------------------

def _coin_base(s: str) -> str | None:
    u = re.sub(r"[\s/_\-:]", "", s.upper()).replace(".P", "")
    for pre in ("BINANCE", "UPBIT", "BYBIT", "OKX"):
        if u.startswith(pre):
            u = u[len(pre):]
    if u.startswith("KRW") and len(u) > 3:
        u = u[3:]
    for suf in ("USDT", "USDC", "FDUSD", "USD", "KRW", "PERP"):
        if u.endswith(suf) and len(u) > len(suf):
            u = u[: -len(suf)]
            break
    return u if u in COIN_SET else None


@_keep(3600 * 6)
def _naver_us_code(ticker: str) -> str | None:
    """'NVDA' → 'NVDA.O' (네이버 해외주식 reutersCode). 못 찾으면 None."""
    t = ticker.upper().replace("-", ".")
    js = _json(f"https://ac.stock.naver.com/ac?q={_q(t)}&target=stock", "https://m.stock.naver.com/", 5)
    for it in (js or {}).get("items", []):
        if it.get("nationCode") == "USA" and str(it.get("code", "")).upper() == t:
            return it.get("reutersCode") or t
    return None


@_safe(lambda: {"ticker": "SPY", "market": "us", "name": "SPY", "currency": "USD", "tz": "America/New_York"})
@D.ttl_cache(1800)
def resolve(sym: str) -> dict:
    """'삼성전자' / '005930' / 'NVDA' / 'BTC' / 'BTCUSDT' / 'KRW-ETH' → 공통 종목 정보.
    {"ticker"(yfinance 형식), "market": us|kr|crypto|other, "name", "code"(한국), "coin", "currency", "tz"}"""
    s = (sym or "").strip() or "SPY"
    if s in COIN_KO:
        s = COIN_KO[s]
    coin = None
    if not re.search(r"[가-힣]", s):
        u = s.upper()
        if u in _BARE_COINS or (u not in ("SPY",) and re.search(r"(USDT|-USD|USDC|PERP|^KRW-)", u) and _coin_base(u)):
            coin = _coin_base(u) or u
    if coin:
        return {"ticker": f"{coin}-USD", "market": "crypto", "name": coin, "coin": coin, "currency": "USD", "tz": "Asia/Seoul"}
    if re.search(r"[가-힣]", s) or re.fullmatch(r"\d{6}(\.K[SQ])?", s.upper()):
        from . import korea as K
        t = K.resolve(s)
    else:
        t = s.upper()
    mk = D.market_of(t)
    if mk == "crypto":
        c = t.split("-")[0]
        return {"ticker": t, "market": "crypto", "name": c, "coin": c, "currency": "USD", "tz": "Asia/Seoul"}
    if mk == "kr":
        code = t.split(".")[0]
        return {"ticker": t, "market": "kr", "name": code, "code": code, "currency": "KRW", "tz": "Asia/Seoul"}
    if mk == "us" and not t.startswith("^") and "=" not in t:
        return {"ticker": t, "market": "us", "name": t, "currency": "USD", "tz": "America/New_York"}
    return {"ticker": t, "market": "other", "name": t, "currency": "", "tz": "UTC"}


# ---------------------------------------------------------------------------
# Yahoo chart 공통
# ---------------------------------------------------------------------------

def _yahoo_chart(ticker: str, interval: str, rng: str, prepost: bool = False, timeout: float = 6.0) -> dict:
    js = _json(f"{YH}/v8/finance/chart/{_q(D.yh(ticker))}?interval={interval}&range={rng}"
               f"&includePrePost={'true' if prepost else 'false'}", "https://finance.yahoo.com/", timeout)
    try:
        res = js["chart"]["result"][0]
    except Exception:  # noqa: BLE001
        return {}
    meta = res.get("meta") or {}
    ts = res.get("timestamp") or []
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    if not ts or not q:
        return {"meta": meta, "df": pd.DataFrame()}
    off = int(meta.get("gmtoffset") or 0)
    tzname = meta.get("exchangeTimezoneName")
    try:
        idx = pd.to_datetime(ts, unit="s", utc=True).tz_convert(tzname).tz_localize(None) if tzname else \
            pd.to_datetime(np.asarray(ts) + off, unit="s")
    except Exception:  # noqa: BLE001
        idx = pd.to_datetime(np.asarray(ts) + off, unit="s")
    df = pd.DataFrame({k: pd.to_numeric(pd.Series(q.get(k) or [None] * len(ts)), errors="coerce").values
                       for k in ("open", "high", "low", "close", "volume")}, index=idx)
    df = df.dropna(subset=["close"])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["volume"] = df["volume"].fillna(0.0)
    if interval == "1d":                                # 야후가 종가를 비워 보낸 날을 메움
        from . import daygap as DG
        df = DG.repair(ticker, df)
    return {"meta": meta, "df": df}


def _tag_us(df: pd.DataFrame) -> pd.DataFrame:
    hm = df.index.hour * 100 + df.index.minute
    df = df.copy()
    df["session"] = np.where(hm < 930, "pre", np.where(hm < 1600, "reg", "post"))
    return df


def _tag_kr(df: pd.DataFrame) -> pd.DataFrame:
    hm = df.index.hour * 100 + df.index.minute
    df = df.copy()
    df["session"] = np.where(hm < 900, "pre", np.where(hm < 1530, "reg", "post"))
    return df


# ---------------------------------------------------------------------------
# 1. 실시간 시세
# ---------------------------------------------------------------------------

def _dt(s) -> datetime | None:
    try:
        t = pd.Timestamp(s)
        return (t if t.tzinfo else t.tz_localize(KST)).to_pydatetime()
    except Exception:  # noqa: BLE001
        return None


def _naver_poll_quote(d: dict, cur: str) -> dict:
    price = _n(d.get("closePriceRaw")) or _n(d.get("closePrice"))
    chg = _n(d.get("compareToPreviousClosePriceRaw"))
    if chg is None:
        chg = _n(d.get("compareToPreviousClosePrice"))
    code = str((d.get("compareToPreviousPrice") or {}).get("code") or "")
    if chg is not None and code in ("4", "5") and chg > 0:      # 하락/하한가인데 부호 없이 오는 경우
        chg = -chg
    vol = _n(d.get("accumulatedTradingVolumeRaw")) or _n(d.get("accumulatedTradingVolume"))
    val = _n(d.get("accumulatedTradingValueRaw"))
    out ={"price": price, "change": chg, "chg_pct": _n(d.get("fluctuationsRatioRaw")) or _n(d.get("fluctuationsRatio")),
           "open": _n(d.get("openPriceRaw")) or _n(d.get("openPrice")), "high": _n(d.get("highPriceRaw")) or _n(d.get("highPrice")),
           "low": _n(d.get("lowPriceRaw")) or _n(d.get("lowPrice")), "volume": vol, "value": val,
           "prev_close": (price - chg) if (price is not None and chg is not None) else None,
           "state": d.get("marketStatus"), "asof": _dt(d.get("localTradedAt")), "name": d.get("stockName"),
           "currency": cur}
    if out["chg_pct"] is not None and code in ("4", "5") and out["chg_pct"] > 0:
        out["chg_pct"] = -out["chg_pct"]
    om = d.get("overMarketPriceInfo") or {}
    if om.get("overPrice"):
        ext_chg = _n(om.get("fluctuationsRatio"))
        if ext_chg is not None and str((om.get("compareToPreviousPrice") or {}).get("code")) in ("4", "5") and ext_chg > 0:
            ext_chg = -ext_chg
        out["ext"] = {"session": {"PRE_MARKET": "pre", "AFTER_MARKET": "post"}.get(om.get("tradingSessionType"), "ext"),
                      "status": om.get("overMarketStatus"), "price": _n(om.get("overPrice")), "chg_pct": ext_chg,
                      "high": _n(om.get("highPrice")), "low": _n(om.get("lowPrice")),
                      "volume": _n(om.get("accumulatedTradingVolumeRaw")) or _n(om.get("accumulatedTradingVolume")),
                      "asof": _dt(om.get("localTradedAt"))}
    return out


@_safe(dict)
def _quote_kr(code: str) -> dict:
    js = _json(f"{NAVER_POLL}/domestic/stock/{code}", "https://m.stock.naver.com/")
    d = ((js or {}).get("datas") or [None])[0]
    if not d:
        return {}
    q = _naver_poll_quote(d, "KRW")
    q.update(source="네이버 증권 (KRX 실시간)", delay="실시간", delay_s=0)
    return q


@_safe(dict)
def _quote_us(ticker: str) -> dict:
    rc = _naver_us_code(ticker)
    if rc:
        js = _json(f"{NAVER_POLL}/worldstock/stock/{_q(rc)}", "https://m.stock.naver.com/")
        d = ((js or {}).get("datas") or [None])[0]
        if d and _n(d.get("closePrice")) is not None:
            q = _naver_poll_quote(d, "USD")
            dl = int(_n((d.get("stockExchangeType") or {}).get("delayTime")) or 0)
            q.update(source="네이버 해외주식", delay="실시간" if dl == 0 else f"약 {dl}분 지연", delay_s=dl * 60,
                     value=(q["price"] * q["volume"]) if q.get("price") and q.get("volume") else None)
            return q
    return _quote_yahoo(ticker)


@_safe(dict)
def _quote_yahoo(ticker: str) -> dict:
    c = _yahoo_chart(ticker, "1m", "1d", prepost=True)
    m = c.get("meta") or {}
    px = _n(m.get("regularMarketPrice"))
    if px is None:
        return {}
    pc = _n(m.get("previousClose")) or _n(m.get("chartPreviousClose"))
    df = c.get("df")
    asof = datetime.fromtimestamp(int(m.get("regularMarketTime") or time.time()), UTC)
    vol = _n(m.get("regularMarketVolume"))
    q = {"price": px, "prev_close": pc, "change": px - pc if pc else None, "chg_pct": (px / pc - 1) * 100 if pc else None,
         "high": _n(m.get("regularMarketDayHigh")), "low": _n(m.get("regularMarketDayLow")), "volume": vol,
         "value": px * vol if vol else None, "open": float(df["open"].iloc[0]) if isinstance(df, pd.DataFrame) and len(df) else None,
         "asof": asof, "name": m.get("shortName") or ticker, "currency": m.get("currency") or "",
         "source": "Yahoo Finance", "delay": "Yahoo (지연 가능)", "delay_s": None, "state": None}
    return q


_BN_SYM = lambda coin: f"{coin}USDT"  # noqa: E731


@_safe(dict)
def _quote_crypto(coin: str) -> dict:
    js = _json(f"{BN}/api/v3/ticker/24hr?symbol={_BN_SYM(coin)}", timeout=4)
    if js and js.get("lastPrice"):
        px = _n(js["lastPrice"])
        return {"price": px, "change": _n(js.get("priceChange")), "chg_pct": _n(js.get("priceChangePercent")),
                "open": _n(js.get("openPrice")), "high": _n(js.get("highPrice")), "low": _n(js.get("lowPrice")),
                "prev_close": _n(js.get("openPrice")), "volume": _n(js.get("volume")), "value": _n(js.get("quoteVolume")),
                "bid": _n(js.get("bidPrice")), "ask": _n(js.get("askPrice")), "bid_sz": _n(js.get("bidQty")),
                "ask_sz": _n(js.get("askQty")), "asof": datetime.fromtimestamp(int(js.get("closeTime", time.time() * 1000)) / 1000, UTC),
                "name": coin, "currency": "USDT", "state": "24h", "window": "24시간",
                "source": "바이낸스 현물 (BTCUSDT 등)", "delay": "실시간", "delay_s": 0}
    js = _json(f"https://www.okx.com/api/v5/market/ticker?instId={coin}-USDT", timeout=4)
    try:
        d = js["data"][0]
        px, op = _n(d["last"]), _n(d.get("open24h"))
        return {"price": px, "change": px - op if op else None, "chg_pct": (px / op - 1) * 100 if op else None,
                "open": op, "high": _n(d.get("high24h")), "low": _n(d.get("low24h")), "prev_close": op,
                "volume": _n(d.get("vol24h")), "value": _n(d.get("volCcy24h")), "bid": _n(d.get("bidPx")),
                "ask": _n(d.get("askPx")), "bid_sz": _n(d.get("bidSz")), "ask_sz": _n(d.get("askSz")),
                "asof": datetime.fromtimestamp(int(d["ts"]) / 1000, UTC), "name": coin, "currency": "USDT",
                "state": "24h", "window": "24시간", "source": "OKX 현물", "delay": "실시간", "delay_s": 0}
    except Exception:  # noqa: BLE001
        pass
    js = _json(f"https://api.upbit.com/v1/ticker?markets=KRW-{coin}", timeout=4)
    try:
        d = js[0]
        return {"price": _n(d["trade_price"]), "change": _n(d.get("signed_change_price")),
                "chg_pct": (_n(d.get("signed_change_rate")) or 0) * 100, "open": _n(d.get("opening_price")),
                "high": _n(d.get("high_price")), "low": _n(d.get("low_price")), "prev_close": _n(d.get("prev_closing_price")),
                "volume": _n(d.get("acc_trade_volume_24h")), "value": _n(d.get("acc_trade_price_24h")),
                "asof": datetime.fromtimestamp(int(d["trade_timestamp"]) / 1000, UTC), "name": coin, "currency": "KRW",
                "state": "24h", "window": "업비트 일간(09시 기준)", "source": "업비트 KRW", "delay": "실시간", "delay_s": 0}
    except Exception:  # noqa: BLE001
        return {}


@_safe(dict)
@D.ttl_cache(2)
def quote(ticker: str) -> dict:
    """실시간 시세. {price, change, chg_pct, open, high, low, prev_close, volume, value(거래대금), bid, ask, bid_sz,
    ask_sz, state, asof(aware datetime), name, currency, source, delay(표시용), delay_s, ext{session,price,chg_pct,...}}"""
    info = resolve(ticker)
    mk = info["market"]
    if mk == "kr":
        q = _quote_kr(info["code"])
    elif mk == "us":
        q = _quote_us(info["ticker"])
    elif mk == "crypto":
        q = _quote_crypto(info["coin"])
    else:
        q = _quote_yahoo(info["ticker"])
    if q:
        q.setdefault("market", mk)
        q["fetched"] = datetime.now(UTC)
    return q or {}


# ---------------------------------------------------------------------------
# 2. 분봉 (오늘 + 직전 거래일)
# ---------------------------------------------------------------------------

def _naver_minutes(kind: str, code: str, d0: date, d1: date | None = None, h0: str = "0800", h1: str = "2000") -> pd.DataFrame:
    d1 = d1 or d0
    js = _json(f"{NAVER_CHART}/domestic/{kind}/{code}/minute?startDateTime={d0:%Y%m%d}{h0}&endDateTime={d1:%Y%m%d}{h1}",
               "https://m.stock.naver.com/", 6)
    if not js or not isinstance(js, list):
        return pd.DataFrame()
    df = pd.DataFrame(js)
    if df.empty or "localDateTime" not in df:
        return pd.DataFrame()
    idx = pd.to_datetime(df["localDateTime"].astype(str), format="%Y%m%d%H%M%S", errors="coerce")
    out = pd.DataFrame({"open": pd.to_numeric(df.get("openPrice"), errors="coerce").values,
                        "high": pd.to_numeric(df.get("highPrice"), errors="coerce").values,
                        "low": pd.to_numeric(df.get("lowPrice"), errors="coerce").values,
                        "close": pd.to_numeric(df.get("currentPrice"), errors="coerce").values,
                        "volume": pd.to_numeric(df.get("accumulatedTradingVolume"), errors="coerce").fillna(0).values},
                       index=idx)
    out = out[out.index.notna()].dropna(subset=["close"])
    for c in ("open", "high", "low"):
        out[c] = out[c].fillna(out["close"])
    return out[~out.index.duplicated(keep="last")].sort_index()


def _prev_weekdays(d: date, n: int = 6):
    x = d
    for _ in range(n):
        x -= timedelta(days=1)
        while x.weekday() >= 5:
            x -= timedelta(days=1)
        yield x


@_keep(600)
def _kr_prev_day_bars(code: str, before: date) -> pd.DataFrame:
    for d in _prev_weekdays(before, 7):
        df = _naver_minutes("item", code, d)
        if len(df) and (df.index.hour * 100 + df.index.minute >= 900).any():
            return _tag_kr(df)
    return pd.DataFrame()


@_keep(600)
def _yahoo_prev_day_bars(ticker: str, before: date, prepost: bool) -> pd.DataFrame:
    c = _yahoo_chart(ticker, "1m", "5d", prepost=prepost)
    df = c.get("df")
    if not isinstance(df, pd.DataFrame) or df.empty:
        return pd.DataFrame()
    days = sorted({d for d in df.index.date if d < before})
    if not days:
        return pd.DataFrame()
    return df[df.index.date == days[-1]]


def _bn_klines(symbol: str, interval: str, start_ms: int | None = None, limit: int = 1000, futures: bool = False) -> pd.DataFrame:
    base = f"{BNF}/fapi/v1/klines" if futures else f"{BN}/api/v3/klines"
    url = f"{base}?symbol={symbol}&interval={interval}&limit={limit}" + (f"&startTime={start_ms}" if start_ms else "")
    js = _json(url, timeout=5)
    if (not js or not isinstance(js, list)) and not futures:
        # 미국 서버(Streamlit 배포)에서는 api.binance.com 이 막힘(451) → 같은 자료를 주는 공개 주소로 다시
        js = _json(url.replace(BN, BN_PUBLIC, 1), timeout=6)
    if not js or not isinstance(js, list):
        return pd.DataFrame()
    a = np.array([[float(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5]), float(x[9])] for x in js])
    idx = pd.to_datetime(a[:, 0], unit="ms")
    return pd.DataFrame({"open": a[:, 1], "high": a[:, 2], "low": a[:, 3], "close": a[:, 4], "volume": a[:, 5],
                         "buy_vol": a[:, 6]}, index=idx)


def _okx_candles(coin: str, bar: str = "1m", limit: int = 300) -> pd.DataFrame:
    js = _json(f"https://www.okx.com/api/v5/market/candles?instId={coin}-USDT&bar={bar}&limit={limit}", timeout=5)
    try:
        rows = js["data"]
    except Exception:  # noqa: BLE001
        return pd.DataFrame()
    if not rows:
        return pd.DataFrame()
    a = np.array([[float(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5])] for x in rows])
    df = pd.DataFrame({"open": a[:, 1], "high": a[:, 2], "low": a[:, 3], "close": a[:, 4], "volume": a[:, 5]},
                      index=pd.to_datetime(a[:, 0], unit="ms"))
    return df.sort_index()


@_safe(dict)
@D.ttl_cache(3)
def bars(ticker: str) -> dict:
    """오늘(최근 거래일) 1분봉 + 직전 거래일 1분봉.
    반환 {"df": DataFrame[open,high,low,close,volume,(buy_vol),session], "prev": DataFrame(직전 거래일),
          "session_date": date, "tz": 표시 시간대, "source", "delay", "last_bar": Timestamp(현지), "lag_s": 마지막 봉 지연(초)}
    인덱스는 거래소 현지 시각(tz 없음). 코인은 UTC 하루(= KST 09:00 시작)."""
    info = resolve(ticker)
    mk = info["market"]
    if mk == "kr":
        today = now_kst().date()
        while today.weekday() >= 5:
            today -= timedelta(days=1)
        df = _naver_minutes("item", info["code"], today)
        if df.empty and kr_session() in ("reg", "post", "closed") and now_kst().hour >= 10:
            prev = _kr_prev_day_bars(info["code"], today)          # 휴장일 → 최근 거래일을 오늘로
            if len(prev):
                d0 = prev.index[-1].date()
                return {"df": prev, "prev": _kr_prev_day_bars(info["code"], d0), "session_date": d0, "tz": "Asia/Seoul",
                        "source": "네이버 증권 1분봉", "delay": "실시간", "last_bar": prev.index[-1], "lag_s": None,
                        "holiday": True}
        df = _tag_kr(df) if len(df) else df
        lag = (now_kst().replace(tzinfo=None) - df.index[-1].to_pydatetime()).total_seconds() if len(df) else None
        return {"df": df, "prev": _kr_prev_day_bars(info["code"], today), "session_date": today, "tz": "Asia/Seoul",
                "source": "네이버 증권 1분봉 (KRX+NXT)", "delay": "실시간", "last_bar": df.index[-1] if len(df) else None,
                "lag_s": lag}
    if mk == "crypto":
        sym = _BN_SYM(info["coin"])
        now = datetime.now(UTC)
        d0 = datetime(now.year, now.month, now.day, tzinfo=UTC)
        start = int(d0.timestamp() * 1000)
        mins = int((now - d0).total_seconds() // 60) + 1
        parts = [_bn_klines(sym, "1m", start, 1000)]
        if mins > 1000:
            parts.append(_bn_klines(sym, "1m", start + 1000 * 60000, 1000))
        df = pd.concat([p for p in parts if len(p)]) if any(len(p) for p in parts) else pd.DataFrame()
        src = "바이낸스 1분봉 (테이커 매수량 포함)"
        prev = _bn_prev_day(sym, d0.date())
        if df.empty:
            df = _okx_candles(info["coin"], "1m", 300)
            src = "OKX 1분봉"
            if len(df):
                df = df[df.index >= pd.Timestamp(d0.replace(tzinfo=None))]
        if len(df):
            df = df[~df.index.duplicated(keep="last")].sort_index()
            df["session"] = "reg"
        lag = (now.replace(tzinfo=None) - df.index[-1].to_pydatetime()).total_seconds() - 60 if len(df) else None
        return {"df": df, "prev": prev, "session_date": d0.date(), "tz": "UTC", "source": src, "delay": "실시간",
                "last_bar": df.index[-1] if len(df) else None, "lag_s": max(0.0, lag) if lag is not None else None}
    # us / other — Yahoo
    pp = mk == "us"
    c = _yahoo_chart(info["ticker"], "1m", "1d", prepost=pp, timeout=6)
    df = c.get("df") if isinstance(c.get("df"), pd.DataFrame) else pd.DataFrame()
    meta = c.get("meta") or {}
    if df.empty:
        return {}
    sd = df.index[-1].date()
    df = df[df.index.date == sd]
    df = _tag_us(df) if mk == "us" else df.assign(session="reg")
    prev = _yahoo_prev_day_bars(info["ticker"], sd, pp)
    if len(prev):
        prev = _tag_us(prev) if mk == "us" else prev.assign(session="reg")
    tzname = meta.get("exchangeTimezoneName") or info.get("tz") or "UTC"
    try:
        nloc = pd.Timestamp.now(tz=tzname).tz_localize(None)
        lag = (nloc - df.index[-1]).total_seconds() - 60
    except Exception:  # noqa: BLE001
        lag = None
    return {"df": df, "prev": prev, "session_date": sd, "tz": tzname, "source": "Yahoo 1분봉" + (" (프리·애프터 포함)" if pp else ""),
            "delay": "준실시간 (마지막 봉 시각 참고)", "last_bar": df.index[-1], "lag_s": max(0.0, lag) if lag is not None else None,
            "meta": {k: meta.get(k) for k in ("regularMarketPrice", "previousClose", "chartPreviousClose", "currentTradingPeriod")}}


@_keep(900)
def _bn_prev_day(sym: str, today: date) -> pd.DataFrame:
    d0 = datetime(today.year, today.month, today.day, tzinfo=UTC) - timedelta(days=1)
    s = int(d0.timestamp() * 1000)
    parts = [_bn_klines(sym, "1m", s, 1000), _bn_klines(sym, "1m", s + 1000 * 60000, 440)]
    parts = [p for p in parts if len(p)]
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df[df.index.date == d0.date()]
    return df.assign(session="reg")


def merge_live(b: dict, q: dict, market: str) -> dict:
    """분봉 출처가 1~2분 늦을 때(네이버·Yahoo) 실시간 시세로 마지막 1분봉을 갱신/추가 (거래량은 건드리지 않음).
    정규장 시세가 분봉보다 새로울 때만. 원본은 바꾸지 않고 새 dict 를 돌려준다."""
    try:
        if not b or not q or market not in ("kr", "us") or not _ok_num(q.get("price")) or q.get("asof") is None:
            return b
        df = b.get("df")
        if not isinstance(df, pd.DataFrame) or df.empty:
            return b
        if market == "kr" and kr_session() != "reg":
            return b
        if market == "us" and us_session() != "reg":
            return b
        tz = "Asia/Seoul" if market == "kr" else "America/New_York"
        t = pd.Timestamp(q["asof"]).tz_convert(tz).tz_localize(None).floor("min")
        last = df.index[-1]
        if t.date() != last.date() or t < last:
            return b
        p = float(q["price"])
        df = df.copy()
        if t == last:
            df.loc[last, "close"] = p
            df.loc[last, "high"] = max(df.loc[last, "high"], p)
            df.loc[last, "low"] = min(df.loc[last, "low"], p)
        elif (t - last) <= pd.Timedelta(minutes=5):
            row = {"open": p, "high": p, "low": p, "close": p, "volume": 0.0, "session": "reg"}
            if "buy_vol" in df:
                row["buy_vol"] = 0.0
            df = pd.concat([df, pd.DataFrame([row], index=pd.DatetimeIndex([t]))])
        else:
            return b
        return {**b, "df": df, "live_merged": True}
    except Exception:  # noqa: BLE001
        return b


def _ok_num(x) -> bool:
    return isinstance(x, (int, float)) and math.isfinite(x)


RULE = {"1m": None, "3m": "3min", "5m": "5min", "15m": "15min"}


def resample(df: pd.DataFrame, interval: str) -> pd.DataFrame:
    """1분봉 → 3/5/15분봉 (세션 시작 정렬 — 09:00/09:30/00:00 은 모두 15분의 배수)."""
    rule = RULE.get(interval)
    if df is None or df.empty or not rule:
        return df if df is not None else pd.DataFrame()
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    if "buy_vol" in df:
        agg["buy_vol"] = "sum"
    if "session" in df:
        agg["session"] = "first"
    try:
        out = df.resample(rule, label="left", closed="left").agg(agg)
        return out.dropna(subset=["close"])
    except Exception:  # noqa: BLE001
        return df


# ---------------------------------------------------------------------------
# 3. 일봉 · 거래량 이력 (RVOL)
# ---------------------------------------------------------------------------

@_keep(600)
def daily(ticker: str) -> pd.DataFrame:
    """일봉 약 3개월 (오늘 진행 중인 봉 포함일 수 있음 — levels 에서 세션 날짜 이전만 사용)."""
    info = resolve(ticker)
    mk = info["market"]
    if mk == "kr":
        js = _json(f"{NAVER_M}/stock/{info['code']}/price?pageSize=60&page=1", "https://m.stock.naver.com/")
        rows = []
        for x in js or []:
            rows.append({"date": pd.to_datetime(x.get("localTradedAt"), errors="coerce"), "open": _n(x.get("openPrice")),
                         "high": _n(x.get("highPrice")), "low": _n(x.get("lowPrice")), "close": _n(x.get("closePrice")),
                         "volume": _n(x.get("accumulatedTradingVolume"))})
        for r, nxt in zip(rows[1:], (js or [])):          # 표의 종가에는 저녁(~20:00) 거래가 섞임 → 다음 날의 '전일 대비'로 거꾸로 구한 정규장 종가로 (최신 순)
            a, b = _n(nxt.get("closePrice")), _n(nxt.get("compareToPreviousClosePrice"))
            if a and b is not None and r["close"] and abs((a - b) / r["close"] - 1) <= 0.15:
                r["close"] = a - b
        df = pd.DataFrame(rows).dropna(subset=["date", "close"])
        if len(df):
            return df.set_index("date").sort_index().astype(float)
    if mk == "crypto":
        df = _bn_klines(_BN_SYM(info["coin"]), "1d", None, 90)
        if len(df):
            df.index = df.index.normalize()
            return df[["open", "high", "low", "close", "volume"]]
    c = _yahoo_chart(info["ticker"], "1d", "6mo")
    df = c.get("df")
    if isinstance(df, pd.DataFrame) and len(df):
        df.index = df.index.normalize()
        return df[["open", "high", "low", "close", "volume"]]
    return pd.DataFrame()


@_keep(1800)
def volume_history(ticker: str) -> dict:
    """RVOL 기준 — 과거 약 10~20 거래일의 장중 봉. {"df", "step_min", "source"}"""
    info = resolve(ticker)
    mk = info["market"]
    if mk == "crypto":
        df = _bn_klines(_BN_SYM(info["coin"]), "15m", None, 1000)
        if len(df):
            return {"df": df[["volume"]], "step_min": 15, "source": "바이낸스 15분봉 약 10일"}
        df = _okx_candles(info["coin"], "15m", 300)
        return {"df": df[["volume"]], "step_min": 15, "source": "OKX 15분봉 약 3일"} if len(df) else {}
    c = _yahoo_chart(info["ticker"], "5m", "1mo", prepost=False, timeout=8)
    df = c.get("df")
    if isinstance(df, pd.DataFrame) and len(df):
        return {"df": df[["volume"]], "step_min": 5, "source": "Yahoo 5분봉 약 20거래일"}
    return {}


def _session_start(market: str) -> tuple[int, int]:
    return MARKET_META.get(market, MARKET_META["us"])["open"]


def compute_rvol(today_reg: pd.DataFrame, hist: dict, market: str, session_date: date, now_local: pd.Timestamp | None,
                 n_days: int = 20) -> dict:
    """같은 시각까지의 누적 거래량 ÷ 과거 n일 같은 시각 누적 평균. {"rvol", "today", "avg_same_time", "avg_day", "days"}"""
    try:
        if not hist or today_reg is None or today_reg.empty:
            return {}
        h = hist["df"]
        step = int(hist["step_min"])
        oh, om = _session_start(market)
        h = h[h.index.date < session_date]
        if h.empty:
            return {}
        start_min = oh * 60 + om
        if market == "crypto":
            sess_len = 1440
        else:
            ch, cm = MARKET_META[market]["close"]
            sess_len = ch * 60 + cm - start_min
        last = today_reg.index[-1]
        e = (last.hour * 60 + last.minute + 1) - start_min       # 마지막 1분봉 끝까지 경과 분
        if now_local is not None and now_local.date() == session_date:
            e = min(e, now_local.hour * 60 + now_local.minute + now_local.second / 60 - start_min)
        e = float(max(1.0, min(e, sess_len)))
        mins = (h.index.hour * 60 + h.index.minute - start_min).to_numpy()
        hh = h.assign(_d=h.index.date, _m=mins)
        hh = hh[(hh["_m"] >= 0) & (hh["_m"] < sess_len)]
        per_day = []
        tot_day = []
        for d, g in hh.groupby("_d"):
            v = g["volume"].to_numpy(dtype=float)
            m = g["_m"].to_numpy(dtype=float)
            full = v[m + step <= e].sum()
            part = v[(m < e) & (m + step > e)]
            if len(part):
                m0 = m[(m < e) & (m + step > e)][0]
                # 첫 봉은 시가 단일가(동시호가) 거래량이 몰려 있어 시간 비례로 자르면 RVOL 이 부풀려진다 → 첫 봉은 통째로 비교
                frac = 1.0 if m0 == 0 and market != "crypto" else (e - m0) / step
                full += part[0] * frac
            per_day.append(full)
            tot_day.append(v.sum())
        per_day, tot_day = per_day[-n_days:], tot_day[-n_days:]
        if not per_day:
            return {}
        avg = float(np.mean(per_day))
        today = float(today_reg["volume"].sum())
        return {"rvol": today / avg if avg > 0 else None, "today": today, "avg_same_time": avg,
                "avg_day": float(np.mean(tot_day)), "days": len(per_day), "elapsed_min": e, "source": hist.get("source")}
    except Exception:  # noqa: BLE001
        return {}


def atr(daily_df: pd.DataFrame, n: int = 14) -> float | None:
    try:
        d = daily_df.dropna(subset=["high", "low", "close"])
        if len(d) < n + 1:
            return None
        pc = d["close"].shift(1)
        tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
        return float(tr.ewm(alpha=1 / n, adjust=False).mean().iloc[-1])
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# 4. 핵심 가격대 (VWAP 밴드 · 시가 범위 · 피벗 · 전일/프리마켓)
# ---------------------------------------------------------------------------

def vwap_bands(df: pd.DataFrame) -> pd.DataFrame:
    """세션 누적 VWAP 과 거래량 가중 표준편차 밴드 (±1σ, ±2σ)."""
    if df is None or df.empty:
        return pd.DataFrame()
    tp = (df["high"] + df["low"] + df["close"]) / 3
    v = df["volume"].clip(lower=0).astype(float)
    if v.sum() <= 0:
        v = pd.Series(1.0, index=df.index)
    cv = v.cumsum().replace(0, np.nan)
    vw = (tp * v).cumsum() / cv
    var = ((tp ** 2) * v).cumsum() / cv - vw ** 2
    sd = np.sqrt(var.clip(lower=0))
    return pd.DataFrame({"vwap": vw, "u1": vw + sd, "l1": vw - sd, "u2": vw + 2 * sd, "l2": vw - 2 * sd}, index=df.index)


def pivots(h: float, l: float, c: float) -> dict:
    p = (h + l + c) / 3
    r = h - l
    return {"classic": {"P": p, "R1": 2 * p - l, "S1": 2 * p - h, "R2": p + r, "S2": p - r, "R3": h + 2 * (p - l), "S3": l - 2 * (h - p)},
            "camarilla": {"R1": c + r * 1.1 / 12, "R2": c + r * 1.1 / 6, "R3": c + r * 1.1 / 4, "R4": c + r * 1.1 / 2,
                          "S1": c - r * 1.1 / 12, "S2": c - r * 1.1 / 6, "S3": c - r * 1.1 / 4, "S4": c - r * 1.1 / 2}}


def compute_levels(b: dict, daily_df: pd.DataFrame, q: dict, or_min: int = 15, market: str = "us") -> dict:
    """bars() · daily() · quote() → 단타 핵심 가격대와 현재 위치.
    반환 {"price", "prev": {h,l,c,date}, "pm": {h,l}, "or": {h,l,min,done}, "vwap": {...마지막 값}, "vw_series",
          "pivot": {...}, "hod", "lod", "atr", "atr_used", "gap_pct", "levels": [{name, price, kind, dist_pct}], "status": {...}}"""
    out: dict = {}
    try:
        df = b.get("df") if b else None
        if df is None:
            df = pd.DataFrame()
        sd = b.get("session_date") if b else None
        reg = df[df["session"] == "reg"] if len(df) and "session" in df else df
        pre = df[df["session"] == "pre"] if len(df) and "session" in df else pd.DataFrame()
        price = (q or {}).get("price")
        if price is None and len(df):
            price = float(df["close"].iloc[-1])
        out["price"] = price
        # 전일
        dd = daily_df if isinstance(daily_df, pd.DataFrame) else pd.DataFrame()
        if len(dd) and sd is not None:
            dd = dd[dd.index.date < sd]
        prev = None
        if len(dd):
            r = dd.iloc[-1]
            prev = {"h": float(r["high"]), "l": float(r["low"]), "c": float(r["close"]), "date": dd.index[-1].date()}
        elif b and isinstance(b.get("prev"), pd.DataFrame) and len(b["prev"]):
            p = b["prev"]
            p = p[p["session"] == "reg"] if "session" in p else p
            if len(p):
                prev = {"h": float(p["high"].max()), "l": float(p["low"].min()), "c": float(p["close"].iloc[-1]),
                        "date": p.index[-1].date()}
        if prev and market == "crypto" and b and isinstance(b.get("prev"), pd.DataFrame) and len(b["prev"]):
            p = b["prev"]                                         # 코인은 UTC 일봉과 1분봉이 같은 기준
            prev = {"h": float(p["high"].max()), "l": float(p["low"].min()), "c": float(p["close"].iloc[-1]), "date": p.index[-1].date()}
        out["prev"] = prev
        out["atr"] = atr(dd) if len(dd) else None
        out["pm"] = {"h": float(pre["high"].max()), "l": float(pre["low"].min()), "n": len(pre)} if len(pre) else None
        # 시가 범위
        if len(reg):
            t0 = reg.index[0]
            oh, om = _session_start(market)
            t_open = pd.Timestamp(t0.date()) + pd.Timedelta(hours=oh, minutes=om)
            win = reg[reg.index < t_open + pd.Timedelta(minutes=or_min)]
            last_t = reg.index[-1]
            done = last_t + pd.Timedelta(minutes=1) >= t_open + pd.Timedelta(minutes=or_min)
            if len(win):
                out["or"] = {"h": float(win["high"].max()), "l": float(win["low"].min()), "min": or_min, "done": bool(done),
                             "start": t_open, "end": t_open + pd.Timedelta(minutes=or_min)}
            vb = vwap_bands(reg)
            out["vw_series"] = vb
            if len(vb):
                last = vb.iloc[-1]
                out["vwap"] = {k: float(last[k]) for k in vb.columns}
            out["hod"], out["lod"] = float(reg["high"].max()), float(reg["low"].min())
            out["open"] = float(reg["open"].iloc[0])
        if q:
            if q.get("high") is not None and market != "crypto":
                out["hod"] = max(out.get("hod") or -np.inf, q["high"])
            if q.get("low") is not None and market != "crypto":
                out["lod"] = min(out.get("lod") or np.inf, q["low"])
            if out.get("open") is None and q.get("open") and market != "crypto":
                out["open"] = q["open"]
        if prev and out.get("open") and market != "crypto":          # 24시간 시장은 갭 개념 없음
            out["gap_pct"] = (out["open"] / prev["c"] - 1) * 100
        if out.get("atr") and out.get("hod") is not None and out.get("lod") is not None:
            out["atr_used"] = (out["hod"] - out["lod"]) / out["atr"] * 100
        if prev:
            out["pivot"] = pivots(prev["h"], prev["l"], prev["c"])
        # 표
        lv = []

        def add(name, p, kind):
            if p is not None and np.isfinite(p):
                lv.append({"name": name, "price": float(p), "kind": kind,
                           "dist_pct": (price / p - 1) * 100 if price else None})
        if out.get("hod") is not None:
            add("당일 고가 HOD", out["hod"], "hl")
            add("당일 저가 LOD", out["lod"], "hl")
        if out.get("vwap"):
            v = out["vwap"]
            add("VWAP", v["vwap"], "vwap")
            add("VWAP +1σ", v["u1"], "band")
            add("VWAP −1σ", v["l1"], "band")
            add("VWAP +2σ", v["u2"], "band")
            add("VWAP −2σ", v["l2"], "band")
        if out.get("or"):
            add(f"OR{or_min} 고가", out["or"]["h"], "or")
            add(f"OR{or_min} 저가", out["or"]["l"], "or")
        if prev:
            add("전일 고가 PDH", prev["h"], "prev")
            add("전일 저가 PDL", prev["l"], "prev")
            add("전일 종가 PDC", prev["c"], "prev")
        if out.get("pm"):
            add("프리마켓 고가" if market == "us" else "NXT 프리 고가", out["pm"]["h"], "pm")
            add("프리마켓 저가" if market == "us" else "NXT 프리 저가", out["pm"]["l"], "pm")
        if out.get("pivot"):
            for k, p in out["pivot"]["classic"].items():
                add(f"피벗 {k}", p, "pivot")
            for k in ("R3", "R4", "S3", "S4"):
                add(f"카마릴라 {k}", out["pivot"]["camarilla"][k], "cam")
        out["levels"] = sorted(lv, key=lambda x: -x["price"])
        # 상태
        stt = {}
        if price and out.get("vwap"):
            v = out["vwap"]
            stt["vwap"] = "above" if price >= v["vwap"] else "below"
            sd_ = (v["u1"] - v["vwap"]) or None
            stt["vwap_sigma"] = (price - v["vwap"]) / sd_ if sd_ else None
        if price and out.get("or"):
            o = out["or"]
            stt["or"] = "forming" if not o["done"] else "break_up" if price > o["h"] else "break_down" if price < o["l"] else "inside"
        if price and prev:
            stt["vs_pdh"] = "above" if price > prev["h"] else "below_pdl" if price < prev["l"] else "inside"
        out["status"] = stt
    except Exception:  # noqa: BLE001
        pass
    return out


# ---------------------------------------------------------------------------
# 5. 주문 흐름
# ---------------------------------------------------------------------------

def _book_summary(bids: list, asks: list, mid: float | None = None) -> dict:
    """bids/asks = [(가격, 수량)] (최우선부터). 상위 N 호가 잔량 불균형."""
    out = {"bids": bids, "asks": asks}
    if bids and asks:
        bb, ba = bids[0][0], asks[0][0]
        out.update(best_bid=bb, best_ask=ba, spread=ba - bb, spread_bp=(ba - bb) / ((ba + bb) / 2) * 1e4)
    for n in (5, 10, 20):
        b = sum(q for _, q in bids[:n])
        a = sum(q for _, q in asks[:n])
        out[f"imb{n}"] = (b - a) / (b + a) if (b + a) > 0 else None
        out[f"bid{n}"], out[f"ask{n}"] = b, a
    if bids:
        out["bid_wall"] = max(bids[:20], key=lambda x: x[1])
    if asks:
        out["ask_wall"] = max(asks[:20], key=lambda x: x[1])
    return out


def _depth_bands(b: list, a: list, step_bp: float = 5.0, n_bkt: int = 10) -> dict:
    """중간가 기준 ±0.1/0.5/1% 안의 매수·매도 잔량(달러) 불균형 + step_bp 단위로 묶은 호가 사다리."""
    if not b or not a:
        return {}
    mid = (b[0][0] + a[0][0]) / 2
    out = {"mid": mid}
    for pc in (0.1, 0.5, 1.0):
        lo, hi = mid * (1 - pc / 100), mid * (1 + pc / 100)
        bv = sum(p * q for p, q in b if p >= lo)
        av = sum(p * q for p, q in a if p <= hi)
        out[f"band{pc}"] = {"bid_usd": bv, "ask_usd": av, "imb": (bv - av) / (bv + av) if (bv + av) > 0 else None,
                            "covered": (b[-1][0] <= lo) and (a[-1][0] >= hi)}
    step = mid * step_bp / 1e4
    bb = [0.0] * n_bkt
    ab = [0.0] * n_bkt
    for p, q in b:
        i = int((mid - p) // step)
        if 0 <= i < n_bkt:
            bb[i] += q
    for p, q in a:
        i = int((p - mid) // step)
        if 0 <= i < n_bkt:
            ab[i] += q
    out["bkt_bids"] = [(mid - (i + 1) * step, bb[i]) for i in range(n_bkt)]
    out["bkt_asks"] = [(mid + (i + 1) * step, ab[i]) for i in range(n_bkt)]
    out["step_bp"] = step_bp
    return out


@_safe(dict)
@D.ttl_cache(2)
def crypto_orderbook(coin: str, depth: int = 20) -> dict:
    """코인 호가. 바이낸스 500단계 → OKX 400 → 바이빗 200 → 업비트(KRW 15단계).
    {bids/asks(상위 depth), imb5/10/20, best_bid/ask, spread, band0.1/0.5/1.0{bid_usd,ask_usd,imb}, bkt_bids/bkt_asks(5bp 묶음)}"""
    coin = coin.upper().replace("-USD", "")

    def pack(b, a, src):
        return {**_book_summary(b[:depth], a[:depth]), **_depth_bands(b, a), "source": src, "unit": coin,
                "levels": len(b), "asof": datetime.now(UTC)}
    js = _json(f"{BN}/api/v3/depth?symbol={_BN_SYM(coin)}&limit=500", timeout=4)
    if js and js.get("bids"):
        return pack([(float(p), float(q)) for p, q in js["bids"]], [(float(p), float(q)) for p, q in js["asks"]], "바이낸스 현물 호가 500단계")
    js = _json(f"https://www.okx.com/api/v5/market/books?instId={coin}-USDT&sz=400", timeout=4)
    try:
        d = js["data"][0]
        return pack([(float(x[0]), float(x[1])) for x in d["bids"]], [(float(x[0]), float(x[1])) for x in d["asks"]], "OKX 현물 호가 400단계")
    except Exception:  # noqa: BLE001
        pass
    js = _json(f"https://api.bybit.com/v5/market/orderbook?category=spot&symbol={coin}USDT&limit=200", timeout=4)
    try:
        d = js["result"]
        return pack([(float(x[0]), float(x[1])) for x in d["b"]], [(float(x[0]), float(x[1])) for x in d["a"]], "바이빗 현물 호가 200단계")
    except Exception:  # noqa: BLE001
        pass
    js = _json(f"https://api.upbit.com/v1/orderbook?markets=KRW-{coin}", timeout=4)
    try:
        u = js[0]["orderbook_units"]
        b = [(float(x["bid_price"]), float(x["bid_size"])) for x in u]
        a = [(float(x["ask_price"]), float(x["ask_size"])) for x in u]
        return {**_book_summary(b, a), "source": "업비트 KRW 호가 (15단계)", "unit": coin, "asof": datetime.now(UTC)}
    except Exception:  # noqa: BLE001
        return {}


@_safe(dict)
@D.ttl_cache(2)
def crypto_trades(coin: str, n: int = 500) -> dict:
    """최근 체결 (테이프). side = buy(매수 주도, 테이커 매수) / sell. {"df": time,price,qty,usd,side, "buy_usd_1m", ...}"""
    coin = coin.upper().replace("-USD", "")
    rows, src = [], None
    js = _json(f"{BN}/api/v3/aggTrades?symbol={_BN_SYM(coin)}&limit={min(n, 1000)}", timeout=4)
    if isinstance(js, list) and js:
        rows = [(int(x["T"]), float(x["p"]), float(x["q"]), "sell" if x.get("m") else "buy") for x in js]
        src = "바이낸스 현물 체결"
    if not rows:
        js = _json(f"https://www.okx.com/api/v5/market/trades?instId={coin}-USDT&limit={min(n, 500)}", timeout=4)
        try:
            rows = [(int(x["ts"]), float(x["px"]), float(x["sz"]), x["side"]) for x in js["data"]]
            src = "OKX 현물 체결"
        except Exception:  # noqa: BLE001
            rows = []
    if not rows:
        js = _json(f"https://api.upbit.com/v1/trades/ticks?market=KRW-{coin}&count={min(n, 500)}", timeout=4)
        try:
            rows = [(int(x["timestamp"]), float(x["trade_price"]), float(x["trade_volume"]),
                     "buy" if x["ask_bid"] == "BID" else "sell") for x in js]
            src = "업비트 KRW 체결"
        except Exception:  # noqa: BLE001
            rows = []
    if not rows:
        return {}
    df = pd.DataFrame(rows, columns=["ts", "price", "qty", "side"]).sort_values("ts")
    df["time"] = pd.to_datetime(df["ts"], unit="ms", utc=True).dt.tz_convert("Asia/Seoul").dt.tz_localize(None)
    df["usd"] = df["price"] * df["qty"]
    now_ms = int(time.time() * 1000)
    out = {"df": df.reset_index(drop=True), "source": src, "asof": datetime.now(UTC)}
    for lab, sec in (("1m", 60), ("5m", 300)):
        w = df[df["ts"] >= now_ms - sec * 1000]
        bu, se = w.loc[w["side"] == "buy", "usd"].sum(), w.loc[w["side"] == "sell", "usd"].sum()
        out[f"buy_{lab}"], out[f"sell_{lab}"] = float(bu), float(se)
        out[f"delta_{lab}"] = float(bu - se)
    span = (df["ts"].iloc[-1] - df["ts"].iloc[0]) / 1000
    out["span_s"] = float(span)
    big = df["usd"].quantile(0.98) if len(df) > 50 else None
    out["big_usd"] = float(big) if big else None
    return out


@_safe(dict)
@D.ttl_cache(5)
def crypto_derivs(coin: str) -> dict:
    """무기한 선물: 마크/인덱스 가격, 현재 펀딩비(8h), 다음 펀딩 시각, 미결제약정."""
    coin = coin.upper().replace("-USD", "")
    out = {}
    js = _json(f"{BNF}/fapi/v1/premiumIndex?symbol={_BN_SYM(coin)}", timeout=4)
    if js and js.get("markPrice"):
        out = {"mark": _n(js["markPrice"]), "index": _n(js.get("indexPrice")), "funding": _n(js.get("lastFundingRate")),
               "next_funding": datetime.fromtimestamp(int(js.get("nextFundingTime", 0)) / 1000, UTC) if js.get("nextFundingTime") else None,
               "source": "바이낸스 USDT-M 선물"}
        oi = _json(f"{BNF}/fapi/v1/openInterest?symbol={_BN_SYM(coin)}", timeout=4)
        if oi and oi.get("openInterest"):
            out["oi"] = _n(oi["openInterest"])
            out["oi_usd"] = out["oi"] * out["mark"] if out.get("mark") else None
    else:
        js = _json(f"https://www.okx.com/api/v5/public/funding-rate?instId={coin}-USDT-SWAP", timeout=4)
        try:
            d = js["data"][0]
            out = {"funding": _n(d.get("fundingRate")), "next_funding": datetime.fromtimestamp(int(d["fundingTime"]) / 1000, UTC),
                   "source": "OKX USDT 무기한"}
        except Exception:  # noqa: BLE001
            return {}
        mk = _json(f"https://www.okx.com/api/v5/public/mark-price?instType=SWAP&instId={coin}-USDT-SWAP", timeout=4)
        try:
            out["mark"] = _n(mk["data"][0]["markPx"])
        except Exception:  # noqa: BLE001
            pass
        oi = _json(f"https://www.okx.com/api/v5/public/open-interest?instType=SWAP&instId={coin}-USDT-SWAP", timeout=4)
        try:
            out["oi_usd"] = _n(oi["data"][0].get("oiUsd"))
        except Exception:  # noqa: BLE001
            pass
    if out.get("mark") and out.get("index"):
        out["basis_bp"] = (out["mark"] / out["index"] - 1) * 1e4
    out["asof"] = datetime.now(UTC)
    return out


@_safe(dict)
def crypto_liquidations(coin: str) -> dict:
    """pro_data.crypto_liquidations 재사용 (OKX, 처음엔 몇 시간치 → 백그라운드로 24h)."""
    from . import pro_data as P
    return P.crypto_liquidations(coin.upper().replace("-USD", "")) or {}


def tick_flow(df: pd.DataFrame) -> pd.DataFrame:
    """분봉 매수/매도 추정. buy_vol 열(코인 테이커 매수량)이 있으면 정확값, 없으면 업틱/다운틱 규칙(추정).
    반환 [buy, sell, delta, cvd]"""
    if df is None or df.empty:
        return pd.DataFrame()
    v = df["volume"].astype(float)
    if "buy_vol" in df and df["buy_vol"].notna().any():
        buy = df["buy_vol"].astype(float).clip(lower=0)
        sell = (v - buy).clip(lower=0)
    else:
        d = df["close"].diff()
        sgn = np.sign(d).replace(0, np.nan).ffill().fillna(0)
        buy = v.where(sgn > 0, 0.0) + v.where(sgn == 0, 0.0) / 2
        sell = v.where(sgn < 0, 0.0) + v.where(sgn == 0, 0.0) / 2
    delta = buy - sell
    return pd.DataFrame({"buy": buy, "sell": sell, "delta": delta, "cvd": delta.cumsum()}, index=df.index)


@_safe(dict)
@D.ttl_cache(2)
def kr_orderbook(code: str) -> dict:
    """한국 호가 10단계 (네이버 m.stock askingPrice → stock.naver order-book)."""
    js = _json(f"{NAVER_M}/stock/{code}/askingPrice", "https://m.stock.naver.com/", 4)
    b = [(_n(x.get("price")), _n(x.get("count"))) for x in (js or {}).get("buyInfos") or []]
    a = [(_n(x.get("price")), _n(x.get("count"))) for x in (js or {}).get("sellInfo") or []]
    b = [(p, q) for p, q in b if p and q is not None]
    a = [(p, q) for p, q in a if p and q is not None]
    src = "네이버 증권 호가 (KRX 실시간)"
    if not b and not a:
        js2 = _json(f"{NAVER_S}/api/stockSecurity/items/v2/domestic/{code}/order-book", f"{NAVER_S}/domestic/stock/{code}/price", 4)
        b = [(_n(x.get("price")), _n(x.get("volume") or x.get("quantity"))) for x in (js2 or {}).get("bidLevels") or []]
        a = [(_n(x.get("price")), _n(x.get("volume") or x.get("quantity"))) for x in (js2 or {}).get("askLevels") or []]
        b = [(p, q) for p, q in b if p and q is not None]
        a = [(p, q) for p, q in a if p and q is not None]
        src = "네이버 증권 호가"
        js = js2 or {}
    if not b and not a:
        # 2026-12 확인: 네이버 10단계 호가는 비로그인 공개 API 에서 0 으로만 내려온다 → 다음 금융 최우선 호가(매수1/매도1)로 대체
        dq = _json(f"https://finance.daum.net/api/quotes/A{code}?summary=false&changeStatistics=true",
                   f"https://finance.daum.net/quotes/A{code}", 4)
        bb, ba = _n((dq or {}).get("bidPrice")), _n((dq or {}).get("askPrice"))
        if bb and ba:
            return {"bids": [], "asks": [], "best_bid": bb, "best_ask": ba, "spread": ba - bb,
                    "spread_bp": (ba - bb) / ((ba + bb) / 2) * 1e4, "top_only": True, "unit": "주",
                    "source": "다음 금융 최우선 호가 (매수1·매도1만 — 10단계 잔량은 무료 공개 출처 없음)",
                    "asof": datetime.now(UTC)}
        return {}
    b.sort(key=lambda x: -x[0])
    a.sort(key=lambda x: x[0])
    out = _book_summary(b, a)
    out.update(total_bid=_n(js.get("totalBuy")) or _n(js.get("totalBidVolume")),
               total_ask=_n(js.get("totalSell")) or _n(js.get("totalAskVolume")), source=src, unit="주",
               asof=datetime.now(UTC))
    return out


@_safe(dict)
@D.ttl_cache(3)
def kr_ticks(code: str, day: str | None = None) -> dict:
    """분 단위 체결 (네이버 '시간별 체결가') → 매수/매도 체결 추정, 체결강도(추정).
    분류: 체결가 ≥ 매도1호가 → 매수 주도, ≤ 매수1호가 → 매도 주도, 그 사이는 직전 분 대비 업/다운틱."""
    day = day or f"{now_kst():%Y-%m-%d}"
    ref = f"{NAVER_S}/domestic/stock/{code}/price"
    first = _json(f"{NAVER_S}/api/stockSecurity/items/v2/domestic/{code}/intraday-prices/paged?tradedDate={day}&pageSize=200", ref, 5)
    items = list((first or {}).get("items") or [])
    total = int(_n((first or {}).get("totalCount")) or 0)
    if total > len(items) and items:
        pages = range(2, min(5, math.ceil(total / 200)) + 1)
        futs = [_POOL.submit(_json, f"{NAVER_S}/api/stockSecurity/items/v2/domestic/{code}/intraday-prices/paged?tradedDate={day}"
                             f"&pageSize=200&page={p}", ref, 5) for p in pages]
        for f in futs:
            try:
                items += list((f.result(timeout=5) or {}).get("items") or [])
            except Exception:  # noqa: BLE001
                pass
    if not items:
        return {}
    df = pd.DataFrame([{"time": pd.Timestamp(x.get("localTradedAt")).tz_localize(None) if x.get("localTradedAt") else None,
                        "price": _n(x.get("currentPrice")), "vol": _n(x.get("executedVolume")) or 0.0,
                        "ask": _n(x.get("askPrice")), "bid": _n(x.get("bidPrice")), "cum": _n(x.get("tradingVolume"))}
                       for x in items]).dropna(subset=["time", "price"])
    df = df.drop_duplicates("time").sort_values("time").reset_index(drop=True)
    tick = np.sign(df["price"].diff()).replace(0, np.nan).ffill().fillna(0)
    side = np.where(df["ask"].notna() & (df["price"] >= df["ask"]), 1,
                    np.where(df["bid"].notna() & (df["price"] <= df["bid"]), -1, tick))
    df["side"] = side
    df["buy"] = np.where(side > 0, df["vol"], np.where(side == 0, df["vol"] / 2, 0.0))
    df["sell"] = np.where(side < 0, df["vol"], np.where(side == 0, df["vol"] / 2, 0.0))
    hm = df["time"].dt.hour * 100 + df["time"].dt.minute
    reg = df[(hm >= 900) & (hm < 1530)]
    b, s = reg["buy"].sum(), reg["sell"].sum()
    last30 = reg.tail(30)
    b30, s30 = last30["buy"].sum(), last30["sell"].sum()
    return {"df": df, "strength": b / s * 100 if s > 0 else None, "strength_30m": b30 / s30 * 100 if s30 > 0 else None,
            "buy": float(b), "sell": float(s), "source": "네이버 증권 시간별 체결가 (분 단위 · 매수/매도 구분은 추정)",
            "asof": datetime.now(UTC)}


@_safe(dict)
@D.ttl_cache(10)
def kr_broker(code: str) -> dict:
    """거래원 상위 · 외국계 추정 매수/매도 (장중 잠정, 거래소 거래원 집계)."""
    js = _json(f"{NAVER_S}/api/stockSecurity/items/v2/domestic/{code}/broker-trades", f"{NAVER_S}/domestic/stock/{code}/price", 5)
    if not js:
        return {}
    fe = js.get("foreignEstimate") or {}
    items = [{"name": x.get("brokerDisplayName") or x.get("brokerName"), "buy": _n(x.get("bidVolume")),
              "sell": _n(x.get("askVolume")), "net": _n(x.get("netVolume"))} for x in js.get("items") or []]
    return {"date": js.get("tradingDateKst"), "foreign_buy": _n(fe.get("bidVolume")), "foreign_sell": _n(fe.get("askVolume")),
            "foreign_net": _n(fe.get("netVolume")), "brokers": items, "source": "네이버 증권 거래원 (외국계 추정 · 잠정)"}


@_safe(lambda: pd.DataFrame())
def kr_market_flow(market: str = "KOSPI") -> pd.DataFrame:
    """시장 전체 분 단위 누적 순매수 (원) — smartmoney_data.kr_flow_intraday 재사용 (60초 캐시)."""
    from . import smartmoney_data as M
    return M.kr_flow_intraday(market)


# ---------------------------------------------------------------------------
# 6. 스캐너
# ---------------------------------------------------------------------------

US_SCR = {"gainers": "day_gainers", "losers": "day_losers", "actives": "most_actives", "smallcap": "small_cap_gainers"}


def _us_elapsed_frac() -> float:
    n = _now_tz("America/New_York")
    if us_session(n) != "reg":
        return 1.0
    e = (n.hour * 60 + n.minute - 570)
    return float(min(1.0, max(0.03, e / 390)))


@_safe(lambda: pd.DataFrame())
@D.ttl_cache(30)
def us_screener(kind: str = "gainers", count: int = 100) -> pd.DataFrame:
    """Yahoo 사전정의 스크리너. 열: ticker,name,price,chg,volume,avg_vol,rvol(시간 비례 단순 RVOL),dollar_vol,gap,ext_chg,
    mcap,state,delay_min. attrs 대신 열 'delay_min' 에 거래소 지연(분)."""
    scr = US_SCR.get(kind, kind)
    js = _json(f"{YH}/v1/finance/screener/predefined/saved?scrIds={scr}&count={count}", "https://finance.yahoo.com/", 8)
    try:
        quotes = js["finance"]["result"][0]["quotes"]
    except Exception:  # noqa: BLE001
        return pd.DataFrame()
    frac = _us_elapsed_frac()
    rows = []
    for q in quotes:
        px, vol = _n(q.get("regularMarketPrice")), _n(q.get("regularMarketVolume")) or 0.0
        if not px:
            continue
        avg = _n(q.get("averageDailyVolume10Day")) or _n(q.get("averageDailyVolume3Month"))
        pc, op = _n(q.get("regularMarketPreviousClose")), _n(q.get("regularMarketOpen"))
        st_ = q.get("marketState")
        ext = _n(q.get("preMarketChangePercent")) if st_ in ("PRE", "PREPRE") else _n(q.get("postMarketChangePercent"))
        rows.append({"ticker": str(q.get("symbol")).replace(".", "-"), "name": q.get("shortName") or q.get("longName") or q.get("symbol"),
                     "price": px, "chg": _n(q.get("regularMarketChangePercent")), "volume": vol, "avg_vol": avg,
                     "rvol": (vol / (avg * frac)) if avg else None, "dollar_vol": px * vol,
                     "gap": (op / pc - 1) * 100 if (op and pc) else None, "ext_chg": ext,
                     "mcap": _n(q.get("marketCap")), "state": st_, "delay_min": _n(q.get("exchangeDataDelayedBy")),
                     "high": _n(q.get("regularMarketDayHigh")), "low": _n(q.get("regularMarketDayLow"))})
    return pd.DataFrame(rows)


US_UNIVERSE = ["SPY", "QQQ", "IWM", "DIA", "SMH", "SOXL", "TQQQ", "SQQQ", "TLT", "GLD", "XLF", "XLE", "ARKK", "UVXY",
               "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "AMD", "NFLX", "PLTR", "SMCI", "COIN", "MSTR",
               "ARM", "INTC", "MU", "ORCL", "CRM", "UBER", "SHOP", "SNOW", "HOOD", "SOFI", "RIVN", "LCID", "NIO", "BABA",
               "PDD", "JD", "BA", "DIS", "JPM", "BAC", "WFC", "GS", "C", "XOM", "CVX", "OXY", "PFE", "MRNA", "LLY", "UNH",
               "WMT", "COST", "TGT", "HD", "NKE", "SBUX", "MCD", "KO", "PEP", "V", "MA", "PYPL", "SQ", "AFRM", "UPST",
               "RBLX", "DKNG", "ABNB", "DASH", "CRWD", "PANW", "ZS", "NET", "DDOG", "MDB", "TSM", "ASML", "QCOM", "TXN",
               "AMAT", "LRCX", "KLAC", "MRVL", "ON", "DELL", "HPE", "ANET", "VRT", "IONQ", "RGTI", "QUBT", "SOUN", "BBAI",
               "RKLB", "ASTS", "LUNR", "OKLO", "SMR", "CCJ", "MARA", "RIOT", "CLSK", "APP", "CVNA", "TTD", "ROKU", "SNAP",
               "PINS", "GME", "AMC", "F", "GM", "CAT", "DE", "GE", "LMT", "RTX"]


@_safe(lambda: pd.DataFrame())
def _spark(symbols: list[str], rng: str = "1d", interval: str = "5m") -> pd.DataFrame:
    js = _json(f"{YH}/v7/finance/spark?symbols={_q(','.join(map(D.yh, symbols)), safe=',')}&range={rng}&interval={interval}",
               "https://finance.yahoo.com/", 8)
    rows = []
    for r in ((js or {}).get("spark") or {}).get("result") or []:
        try:
            resp = r["response"][0]
            m = resp.get("meta") or {}
            closes = [c for c in ((resp.get("indicators") or {}).get("quote") or [{}])[0].get("close") or [] if c is not None]
            px = _n(m.get("regularMarketPrice"))
            pc = _n(m.get("previousClose")) or _n(m.get("chartPreviousClose"))
            rows.append({"ticker": D.yh_back(r.get("symbol"), symbols), "name": m.get("shortName") or m.get("longName") or r.get("symbol"),
                         "price": px, "prev_close": pc, "chg": (px / pc - 1) * 100 if px and pc else None,
                         "high": _n(m.get("regularMarketDayHigh")), "low": _n(m.get("regularMarketDayLow")),
                         "volume": _n(m.get("regularMarketVolume")), "time": _n(m.get("regularMarketTime")),
                         "spark": closes[-60:], "first": closes[0] if closes else None})
        except Exception:  # noqa: BLE001
            continue
    return pd.DataFrame(rows)


def spark_many(symbols: list[str], rng: str = "1d", interval: str = "5m") -> pd.DataFrame:
    chunks = [symbols[i:i + 20] for i in range(0, len(symbols), 20)]
    futs = [_POOL.submit(_spark, c, rng, interval) for c in chunks]
    wait(futs, timeout=9)
    parts = []
    for f in futs:
        try:
            if f.done():
                parts.append(f.result())
        except Exception:  # noqa: BLE001
            pass
    parts = [p for p in parts if isinstance(p, pd.DataFrame) and len(p)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


@_safe(lambda: pd.DataFrame())
@D.ttl_cache(30)
def us_hod_scan() -> pd.DataFrame:
    """유동성 상위 약 130종목 중 당일 고가 근처(신고가 갱신 중) / 저가 근처. hod_dist = 고가 대비 %."""
    df = spark_many(US_UNIVERSE)
    if df.empty:
        return df
    df = df.dropna(subset=["price"])
    df["hod_dist"] = (df["price"] / df["high"] - 1) * 100
    df["lod_dist"] = (df["price"] / df["low"] - 1) * 100
    df["range_pos"] = (df["price"] - df["low"]) / (df["high"] - df["low"]).replace(0, np.nan) * 100
    return df


KR_RANK = {"value": "tradingValueDesc", "up": "changeRateDescUpAll", "down": "changeRateDescDownAll",
           "volume": "tradingVolumeDesc", "surge": "tradingVolumeIncreaseRateDesc"}


@_safe(lambda: pd.DataFrame())
@D.ttl_cache(20)
def kr_rank(kind: str = "value", market: str = "KOSPI", size: int = 50) -> pd.DataFrame:
    """네이버 순위 (KRX). kind: value 거래대금 · up 상승률 · down 하락률 · volume 거래량 · surge 거래량 급증(전일 대비).
    열: ticker,code,name,price,chg,volume,value(원),prev_volume,vol_rate(%),mcap"""
    lt = KR_RANK.get(kind, kind)
    js = _json(f"{NAVER_S}/api/domestic/market/stock/ranking?exchangeType=krx&index=0&size={size}&listingType={lt}"
               f"&marketType={market}", f"{NAVER_S}/market/stock/kr/stocklist/up", 6)
    rows = []
    for x in (js or {}).get("items") or []:
        k = x.get("krx") or {}
        code = x.get("itemCode")
        if not code:
            continue
        chg = _n(k.get("changeRate"))
        if chg is not None and str(k.get("priceMovement") or "").lower() in ("falling", "lowerlimit") and chg > 0:
            chg = -chg
        rows.append({"ticker": f"{code}.{'KQ' if market == 'KOSDAQ' else 'KS'}", "code": code, "name": x.get("itemName"),
                     "price": _n(k.get("currentPrice")), "chg": chg, "volume": _n(k.get("tradingVolume")),
                     "value": _n(k.get("tradingValue")),                       # 원
                     "prev_volume": _n(x.get("prevTradingVolume")), "vol_rate": _n(x.get("tradingVolumeIncreaseRate")),
                     "mcap": _n(k.get("marketCap")), "etf": x.get("stockEndType") not in (None, "stock"),
                     "logo": x.get("itemLogoPngUrl")})
    return pd.DataFrame(rows)


CRYPTO_UNIVERSE = ["BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "ADA", "AVAX", "LINK", "DOT", "TRX", "SUI", "TON", "LTC", "BCH",
                   "NEAR", "HBAR", "XLM", "ATOM", "ETC", "UNI", "AAVE", "SHIB", "PEPE", "APT", "ARB", "OP", "INJ", "FIL",
                   "SEI", "TIA", "WLD", "ENA", "ONDO", "RENDER", "FET", "BONK", "WIF", "JUP", "TAO"]


@_safe(lambda: pd.DataFrame())
@D.ttl_cache(15)
def crypto_scan() -> pd.DataFrame:
    """코인 24시간 등락·거래대금 (바이낸스 USDT → 실패 시 업비트 KRW)."""
    syms = "[" + ",".join(f'"{c}USDT"' for c in CRYPTO_UNIVERSE) + "]"
    js = _json(f"{BN}/api/v3/ticker/24hr?symbols={_q(syms)}", timeout=6)
    rows = []
    if isinstance(js, list) and js:
        for x in js:
            c = str(x.get("symbol", "")).replace("USDT", "")
            px, hi, lo = _n(x.get("lastPrice")), _n(x.get("highPrice")), _n(x.get("lowPrice"))
            rows.append({"ticker": f"{c}-USD", "name": c, "price": px, "chg": _n(x.get("priceChangePercent")),
                         "value": _n(x.get("quoteVolume")), "high": hi, "low": lo,
                         "range_pos": (px - lo) / (hi - lo) * 100 if px and hi and lo and hi > lo else None,
                         "source": "바이낸스"})
        return pd.DataFrame(rows)
    js = _json("https://api.upbit.com/v1/ticker/all?quote_currencies=KRW", timeout=6)
    for x in js or []:
        c = str(x.get("market", "")).replace("KRW-", "")
        if c not in CRYPTO_UNIVERSE:
            continue
        px, hi, lo = _n(x.get("trade_price")), _n(x.get("high_price")), _n(x.get("low_price"))
        rows.append({"ticker": f"{c}-USD", "name": c, "price": px, "chg": (_n(x.get("signed_change_rate")) or 0) * 100,
                     "value": _n(x.get("acc_trade_price_24h")), "high": hi, "low": lo,
                     "range_pos": (px - lo) / (hi - lo) * 100 if px and hi and lo and hi > lo else None, "source": "업비트(KRW)"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 7. 시장 내부 지표
# ---------------------------------------------------------------------------

INTERNALS_US = [("ES=F", "S&P500 선물"), ("NQ=F", "나스닥100 선물"), ("RTY=F", "러셀2000 선물"), ("^VIX", "VIX"),
                ("^VIX9D", "VIX9D"), ("DX-Y.NYB", "달러인덱스"), ("^TNX", "미 10년물(%)"), ("BTC-USD", "비트코인"),
                ("SPY", "SPY"), ("QQQ", "QQQ")]
INTERNAL_DELAY = {"ES=F": "CME 약 10분 지연", "NQ=F": "CME 약 10분 지연", "RTY=F": "CME 약 10분 지연",
                  "^VIX": "CBOE 약 15분 지연", "^VIX9D": "CBOE 약 15분 지연", "DX-Y.NYB": "ICE 지연", "^TNX": "지연 가능",
                  "BTC-USD": "준실시간", "SPY": "준실시간", "QQQ": "준실시간"}


@_safe(dict)
@D.ttl_cache(10)
def internals_us() -> dict:
    df = _spark([s for s, _ in INTERNALS_US], "1d", "5m")
    out = {}
    names = dict(INTERNALS_US)
    for _, r in df.iterrows() if len(df) else []:
        t = r["ticker"]
        out[t] = {"name": names.get(t, t), "price": r["price"], "chg": r["chg"], "spark": r["spark"],
                  "time": datetime.fromtimestamp(r["time"], UTC) if r.get("time") else None, "delay": INTERNAL_DELAY.get(t, "")}
    return out


@_safe(dict)
@D.ttl_cache(10)
def internals_kr() -> dict:
    """코스피·코스닥·코스피200 선물 (네이버 실시간) + 외국인 선물 순매수 + 시장 투자자 순매수."""
    out = {}
    js = _json(f"{NAVER_POLL}/domestic/index/KOSPI,KOSDAQ,FUT", "https://m.stock.naver.com/", 5)
    for d in (js or {}).get("datas") or []:
        code = d.get("itemCode")
        q = _naver_poll_quote(d, "")
        out[code] = {"name": {"KOSPI": "코스피", "KOSDAQ": "코스닥", "FUT": "코스피200 선물"}.get(code, code),
                     "price": q.get("price"), "chg": q.get("chg_pct"), "state": q.get("state"), "asof": q.get("asof")}
    if "FUT" not in out:
        b = _json(f"{NAVER_M}/index/FUT/basic", "https://m.stock.naver.com/", 5) or {}
        if b.get("closePrice"):
            q = _naver_poll_quote(b, "")
            out["FUT"] = {"name": "코스피200 선물", "price": q.get("price"), "chg": q.get("chg_pct"), "state": q.get("state")}
    fut = _json(f"{NAVER_S}/api/domestic/market/trend/time?tradeType=KRX&marketType=FUTURES&bizdate={now_kst():%Y%m%d}"
                f"&startIdx=0&pageSize=1", f"{NAVER_S}/market/stock/kr/trend/trader", 5)
    try:
        x = fut["content"][0]
        v = {str(a.get("investorGubun")): _n(a.get("diffValue")) or 0.0 for a in x.get("netAmounts") or []}
        t = str(x.get("time") or "")
        out["fut_flow"] = {"외국인": v.get("9000", 0.0) + v.get("9001", 0.0), "개인": v.get("8000", 0.0),
                           "기관": sum(v.get(c, 0.0) for c in ("1000", "2000", "3000", "3100", "4000", "5000", "6000", "7000")),
                           "date": str(x.get("bizdate")), "time": f"{t[:2]}:{t[2:4]}" if len(t) >= 4 else ""}
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import smartmoney_data as M
        now = M.kr_flow_now("KOSPI")
        if now:
            out["kospi_flow"] = now
    except Exception:  # noqa: BLE001
        pass
    for code in ("KOSPI", "KOSDAQ"):
        try:
            d0 = now_kst().date()
            m = _naver_minutes("index", code, d0, h0="0900", h1="1530")
            if code in out and len(m):
                out[code]["spark"] = m["close"].iloc[::5].tolist()[-80:]
        except Exception:  # noqa: BLE001
            pass
    return out


def vwap_state(ticker: str) -> dict:
    """SPY/QQQ 등 정규장 VWAP 대비 위치."""
    try:
        b = bars(ticker)
        df = b.get("df") if b else None
        if df is None or df.empty:
            return {}
        reg = df[df["session"] == "reg"]
        if reg.empty:
            return {}
        vb = vwap_bands(reg)
        px = float(df["close"].iloc[-1])
        vw = float(vb["vwap"].iloc[-1])
        return {"price": px, "vwap": vw, "dist_pct": (px / vw - 1) * 100, "above": px >= vw, "asof": reg.index[-1]}
    except Exception:  # noqa: BLE001
        return {}


# ---------------------------------------------------------------------------
# 8. 한 번에 — 화면 1회 갱신에 필요한 것
# ---------------------------------------------------------------------------

def live_bundle(ticker: str, timeout: float = 4.0) -> tuple[dict, dict]:
    """시세 · 분봉 · 일봉 · RVOL 이력 · 주문 흐름을 병렬로. ({이름: 값}, {이름: 나이초})"""
    info = resolve(ticker)
    mk = info["market"]
    jobs = {"quote": (quote, info["ticker"]), "bars": (bars, info["ticker"]), "daily": (daily, info["ticker"]),
            "hist": (volume_history, info["ticker"])}
    slow = {}
    if mk == "crypto":
        c = info["coin"]
        jobs.update(book=(crypto_orderbook, c, 20), trades=(crypto_trades, c, 500), derivs=(crypto_derivs, c))
        slow["liq"] = (crypto_liquidations, c)          # 첫 호출이 수 초 걸림 → 기다리지 않고 다음 갱신 때 표시
    elif mk == "kr":
        jobs.update(book=(kr_orderbook, info["code"]), ticks=(kr_ticks, info["code"]), broker=(kr_broker, info["code"]),
                    mflow=(kr_market_flow, "KOSDAQ" if info["ticker"].endswith(".KQ") else "KOSPI"))
    if slow:
        s_out, s_age = gather(slow, 0.05)
    d, age = gather(jobs, timeout)
    if slow:
        for k in slow:
            d[k], age[k] = s_out.get(k), s_age.get(k, 0.0)
            if d[k] is None and (slow[k][0].__name__, slow[k][1:]) in _LAST:
                ts, d[k] = _LAST[(slow[k][0].__name__, slow[k][1:])]
                age[k] = time.time() - ts
    return d, age


def source_status() -> list[dict]:
    """최근 요청 기준 출처별 응답시간 · 성공 여부."""
    now = time.time()
    return [{"host": h, "ms": s["ms"], "ok": s["ok"], "ago": now - s["ts"], "fails": s["n_fail"]}
            for h, s in sorted(STATS.items())]


# ===========================================================================
# 9. 🎯 지금 단타 추천 — 프로 단타 셋업 엔진 (규칙 기반 참고용)
#    후보(스캐너) → 오늘 1분봉 병렬 수집(최대 ~25종목) → 셋업 판정(ORB · VWAP 지지/재탈환 · 갭앤고 · 고가 돌파/불플래그 ·
#    레드투그린, 미국·코인은 숏 관점 별도) → 하드 필터(RVOL·유동성·VWAP·과열·시간대·시장 방향) → 진입/손절/목표/점수
# ===========================================================================

# 과거 재현으로 정한 보정 규칙 (in-sample 로 결정, hold-out 으로 확인 — 성적표 탭 참고)
COST_PCT = {"kr": 0.25, "us": 0.05, "crypto": 0.15}      # 왕복 비용 가정 (%) — daytrade_track 와 공유
MAX_COST_R = 0.2                                          # 비용이 손절폭(1R)의 20% 를 넘으면 거래하지 않음
# 청산 규칙 — 시장별. 원칙: 수수료를 빼고도 손익비(목표폭 ÷ 손절폭) ≥ 1 인 거래만 (목표가 항상 손절보다 멀다).
#   그 안에서 승률이 가장 높고, 앞 2/3(학습)·뒤 1/3(검증)·4분기 모두 수수료 뺀 평균이 + 인 조합 (1분봉 재현 탐색).
#   tgt  = 목표: 셋업 기준폭(R0)의 몇 배에서 전량 익절
#   sw   = 손절: R0 의 몇 배
#   hold = 최대 보유(분) — 지나면 남은 물량 정리
EXIT = {"crypto": {"tgt": 2.0, "sw": 1.25, "hold": 30},     # 코인 1년 실제 1분봉 · 4분기 모두 수익
        "us": {"tgt": 2.0, "sw": 1.5, "hold": 120},         # 미국 1년 실제 1분봉 (Polygon) · 4분기 모두 수익
        "kr": {"tgt": 2.0, "sw": 1.25, "hold": 120}}        # 한국 1년 실제 1분봉 (한국투자증권) · 4분기 모두 수익
STOP_MULT = {k: v["sw"] for k, v in EXIT.items()}
# ✅ 확실 추천 전용 청산 — '작게 먹고 넓게 버티기' (승률 우선). 1년 실제 1분봉에서 앞 2/3·뒤 1/3·4분기 모두 확인.
# ✅ 매도 신호 청산 (목표가 · 보유 시간 없음) — 미국 · 코인.
#   매수 후 5분봉이 마감될 때 '종가 < 당일 VWAP' 이고 수수료를 빼고도 수익이면 → 그 종가에 매도.
#   손해 중에는 신호를 따르지 않고 손절가(진입가 − sw×R0)만 지킨다. 주식은 장 마감에 정리 · 코인은 최대 48시간(안전장치).
#   1년 1분봉 재현 (✅ 거래 · 수수료 뺌): 미국 71회 승률 66% · 거래당 +0.68% (예전 방식 90% · +0.25%)
#                                        코인 147회 승률 64% · 거래당 +1.54% (예전 방식 75% · +0.26%)
#   한국은 매도 신호 방식이 최근 구간에서 더 나빠서 예전 방식(목표 작게 · 손절 넓게) 유지.
# 매도 신호(VWAP) 청산 — 2026-12-11 하루 기준·한 종목씩 모의 투자로 다시 보니 목표가 방식이 더 나아 끔 (코드는 남겨 둠)
SIG_EXIT: dict = {}
SIG_TEXT = "5분봉 종가가 VWAP 아래로 내려가면 매도 (수익일 때만) · 손해 중엔 손절가만 지킴"
SURE_EXIT = {"us": {"tgt": 0.75, "sw": 1.5, "hold": 390},       # 미국: 목표 = 손절폭의 1/2 · 장 마감까지
             "crypto": {"tgt": 1.0, "sw": 3.0, "hold": 1440},   # 코인: 목표 = 손절폭의 1/3 · 하루(24시간) 안에 정리
             "kr": {"tgt": 0.5, "sw": 2.0, "hold": 390},        # 한국 ① 당일 고가 돌파: 장 마감까지
             # 한국 ② VWAP 눌림 (2026-12-12 수익 우선 탐색 · data_raw/scripts/profit_search.py · profit_rank.py):
             #   목표 3×R0 · 손절 3×R0 · 최대 4시간. 1년 91회 · 승률 53% · 비용(0.25%) 뺀 거래당 +0.61%
             #   (학습 8개월 +0.57% · 검증 4개월 +0.70% · 목표 2~6R · 손절 2~3R · 2~4시간 이웃 조합 모두 +).
             "kr_vw": {"tgt": 3.0, "sw": 3.0, "hold": 240}}
# ✅ 손절폭(매수가 대비 %) 대표값 — 1년 재현 거래의 기본 손절폭 중앙값 × sw (한국 2.39% · 미국 1.36% · 코인 1.19%).
#    과거 성적(R 단위)을 '100만원씩 샀다면 몇 원'으로 바꿀 때만 쓴다 (실제 기록은 실제 매수·매도가로 계산).
SURE_RISK_PCT = {"kr": 5.5, "us": 2.0, "crypto": 3.6}   # 한국 ①2×R0 · ②3×R0 섞임(1년 ✅ 중앙값) · 미국 1.5×R0 · 코인 3×R0
ALLOW_SHORT = False                                      # 숏(공매도) 추천 제외 — 롱(매수)만
MIN_NET_RR = 1.0                                          # 수수료 뺀 손익비 최소값
# ✅ 확실 조건 (롱만)
SURE_RULE = {"crypto": {"text": "거래량 평소의 3배 이상 + 시장 순풍 + 여러 코인 동시 급등(지난 30분 안에 거래량 폭발 코인 3개 이상) · 목표는 작게(손절폭의 1/3) · 하루(24시간) 안에 정리",
                        "win": 0.944, "avg_r": 0.231, "n": 72},
             "us": {"text": "거래량 평소의 5배 이상 + 시장 순풍 + VWAP에서 너무 멀지 않음(5분 ATR 1.5배 이내) + 뉴욕 오전 10:30 전 · 목표는 손절폭의 1/2 · 장 마감까지 보유",
                    "win": 0.838, "avg_r": 0.224, "n": 68},
             "kr": {"text": "거래량 평소의 2배 이상 + ① 당일 고가 돌파(VWAP에서 5분 ATR 1.5배 이내) → 목표 작게(손절폭의 1/4) · 장 마감까지, "
                          "또는 ② 상승 추세 VWAP 눌림 지지 + 시장 순풍 → 목표 = 손절폭과 같게 · 최대 4시간",
                    "win": 0.625, "avg_r": 0.078, "n": 136}}


def sure_plan(market: str, entry: float, r0: float, kind: str | None = None) -> dict:
    """✅ 확실 추천의 청산 계획 (앱 추천 · 1년 재현 · 모의 투자가 같은 것을 쓴다). kind = sure_kind() (한국은 셋업마다 청산이 다름)."""
    if market in SIG_EXIT:
        sx = SIG_EXIT[market]
        return {"entry": entry, "stop": round_px(entry - r0 * sx["sw"], market, up=False), "t1": None, "t2": None,
                "side": "long", "hold": sx["hold"], "exit": sx["sig"]}
    sx = SURE_EXIT.get(kind or market) or SURE_EXIT[market]
    t = round_px(entry + r0 * sx["tgt"], market, up=True)
    return {"entry": entry, "stop": round_px(entry - r0 * sx["sw"], market, up=False), "t1": t, "t2": t, "side": "long", "hold": sx["hold"]}


def exit_rule(market: str) -> dict:
    return EXIT.get(market) or {"tgt": 1.0, "sw": 1.5, "hold": 120}


def hold_short(market: str, hold: int | None = None) -> str:
    h = int(hold or exit_rule(market)["hold"])
    if market in ("us", "kr") and h >= 390:
        return "장 마감까지"
    return f"{h // 60}시간" if h % 60 == 0 else f"{h}분"


def hold_text(market: str, hold: int | None = None) -> str:
    h = int(hold or exit_rule(market)["hold"])
    if market in ("us", "kr") and h >= 390:
        return "장 마감 때"
    return (f"진입 후 {h // 60}시간이 지나면" if h % 60 == 0 else f"진입 후 {h}분이 지나면")


# 코인 ✅ = '여러 코인 동시 급등' 때만: 지난 30분 안에 거래량이 평소 3배 이상 터진 코인이 3개 이상 (2026-12-11 · 하루 기준으로 혼자 튀는 신호는 손해)
CROWD_MIN, CROWD_WIN_MIN, CROWD_RVOL = 3, 30, 3.0
_CROWD: dict = {}          # 실시간: {티커: [(봉 시각 epoch초, rvol), ...]} — 코인을 계산할 때마다 쌓임


def crowd_note(ts_epoch: float, ticker: str, rvol: float | None) -> int:
    """실시간 코인 계산 때 호출 → 지난 30분 안에 거래량 폭발(rvol ≥ 3)한 서로 다른 코인 수."""
    lst = _CROWD.setdefault(ticker, [])
    lst.append((ts_epoch, float(rvol or 0)))
    lo = ts_epoch - CROWD_WIN_MIN * 60
    for k in list(_CROWD):
        _CROWD[k] = [x for x in _CROWD[k] if x[0] >= lo - 600]
        if not _CROWD[k]:
            del _CROWD[k]
    return sum(1 for v in _CROWD.values() if any(lo <= t <= ts_epoch and r >= CROWD_RVOL for t, r in v))


def crowd_counts(recs: list[dict]) -> list[int]:
    """기록 목록(ts·ticker·rvol) → 각 기록 시각 기준 지난 30분 안 거래량 폭발 코인 수 (그 시각까지의 기록만 = 미래 정보 없음)."""
    import bisect
    hot = sorted((pd.Timestamp(r["ts"]).value // 10**9, r["ticker"]) for r in recs if (r.get("rvol") or 0) >= CROWD_RVOL and r.get("ts"))
    keys = [h[0] for h in hot]
    out = []
    for r in recs:
        t = pd.Timestamp(r["ts"]).value // 10**9 if r.get("ts") else None
        if t is None:
            out.append(0)
            continue
        a, b = bisect.bisect_left(keys, t - CROWD_WIN_MIN * 60), bisect.bisect_right(keys, t)
        out.append(len({hot[i][1] for i in range(a, b)}))
    return out


def is_sure(market: str, side: str, rvol: float | None, bias: str | None, vw_slope: float | None, status: str,
            ext: float | None = None, trend: float | None = None, chg: float | None = None, net_rr: float | None = None,
            setup: str | None = None, hm: int | None = None, crowd: int | None = None) -> bool:
    return sure_kind(market, side, rvol, bias, vw_slope, status, ext, trend, chg, net_rr, setup, hm, crowd) is not None


def sure_kind(market: str, side: str, rvol: float | None, bias: str | None, vw_slope: float | None, status: str,
              ext: float | None = None, trend: float | None = None, chg: float | None = None, net_rr: float | None = None,
              setup: str | None = None, hm: int | None = None, crowd: int | None = None) -> str | None:
    """✅ 이면 그 청산 규칙 이름(SURE_EXIT 의 키), 아니면 None."""
    """setup = 셋업 이름(setup_key) · ext = |현재가 − VWAP| ÷ 5분 ATR · trend = 전일 종가 > 20일 평균(1/0) · chg = 진입가 ÷ 전일 종가 − 1 · net_rr = 수수료 뺀 손익비."""
    if status not in ("go", "wait") or not SURE_RULE.get(market) or side != "long":
        return None
    if market not in SURE_EXIT and net_rr is not None and net_rr < MIN_NET_RR:
        return None
    rv = rvol or 0
    if market == "crypto":
        return "crypto" if rv >= 3 and bias == "tail" and (crowd or 0) >= CROWD_MIN else None
    if market == "us":   # 🇺🇸 옛 ✅(거래량 5배 + 순풍 + 10:30 전)은 비용 뺀 수익이 없어 중단 → 🤖 ORB 자동매매(us_orb.py)
        return None
    if market == "kr":
        k = setup_key(setup)
        if rv >= 2 and k == "당일 고가(HOD) 돌파" and ext is not None and ext <= 1.5:
            return "kr"
        if rv >= 2 and bias == "tail" and k == "VWAP 눌림 지지 (상승 추세)":
            return "kr_vw"
    return None


_LOSER_CACHE: dict = {"t": 0.0, "data": None}


def _loser(market: str, ticker: str) -> bool:
    """dt_long 기록(최근 1년)으로 판정 · 기록은 10분마다 다시 읽음. 실패하면 제외하지 않음."""
    try:
        import time as _t
        from . import dt_long as _L
        if market not in _L.SKIP_LOSERS:
            return False
        if _LOSER_CACHE["data"] is None or _t.time() - _LOSER_CACHE["t"] > 600:
            _LOSER_CACHE["data"], _LOSER_CACHE["t"] = _L.load(), _t.time()
        return _L.is_loser(market, ticker, _LOSER_CACHE["data"])
    except Exception:  # noqa: BLE001
        return False


def net_rr(market: str, entry: float, t1: float, stop: float) -> float | None:
    """수수료(왕복)를 뺀 손익비 = (목표폭 − 비용) ÷ (손절폭 + 비용)."""
    c = COST_PCT.get(market, 0.1) / 100 * entry
    risk = abs(entry - stop)
    return (abs(t1 - entry) - c) / (risk + c) if risk else None


KR_LAST_ENTRY = 1000                                      # 한국: 10:00 이후 신규 단타 신호 없음

STATUS_KO = {"go": "🟢 지금 진입 가능", "wait": "🟡 트리거 대기", "run": "🔵 진행 중 (추격 금지)", "void": "⚪ 무효"}
STATUS_RANK = {"go": 0, "wait": 1, "run": 2, "void": 3}
_KR_TICKS = ((2000, 1), (5000, 5), (20000, 10), (50000, 50), (200000, 100), (500000, 500))


def kr_tick(p: float) -> float:
    for lim, t in _KR_TICKS:
        if p < lim:
            return t
    return 1000


def _tick(p: float, market: str) -> float:
    if market == "kr":
        return kr_tick(p)
    if p >= 1:
        return 0.01
    return 10 ** (math.floor(math.log10(max(p, 1e-12))) - 3)


def round_px(p: float | None, market: str, up: bool) -> float | None:
    """호가 단위로 반올림 (매수가·목표는 올림, 손절은 내림 — 숏은 반대로 호출)."""
    if p is None or not math.isfinite(p) or p <= 0:
        return p
    t = _tick(p, market)
    v = math.ceil(p / t - 1e-9) * t if up else math.floor(p / t + 1e-9) * t
    return round(v, 8)


def _fmt(p: float | None, market: str) -> str:
    if p is None or not math.isfinite(p):
        return "-"
    if market == "kr" or p >= 10000:
        return f"{p:,.0f}"
    if p >= 1:
        return f"{p:,.2f}"
    if p <= 0:
        return f"{p}"
    return f"{p:.{max(4, -math.floor(math.log10(p)) + 3)}f}"


@_safe(dict)
@D.ttl_cache(10)
def today_bars(ticker: str) -> dict:
    """추천 엔진용 가벼운 오늘 1분봉 (직전 거래일 없음). {"df", "session_date", "tz", "lag_s", "source"}"""
    info = resolve(ticker)
    mk = info["market"]
    if mk == "kr":
        d0 = now_kst().date()
        while d0.weekday() >= 5:
            d0 -= timedelta(days=1)
        df = _naver_minutes("item", info["code"], d0)
        if df.empty:
            return {}
        df = _tag_kr(df)
        lag = (now_kst().replace(tzinfo=None) - df.index[-1].to_pydatetime()).total_seconds() - 60
        return {"df": df, "session_date": d0, "tz": "Asia/Seoul", "lag_s": max(0.0, lag), "source": "네이버 1분봉"}
    if mk == "crypto":
        sym = _BN_SYM(info["coin"])
        now = datetime.now(UTC)
        d0 = datetime(now.year, now.month, now.day, tzinfo=UTC)
        start = int(d0.timestamp() * 1000)
        parts = [_bn_klines(sym, "1m", start, 1000)]
        if (now - d0).total_seconds() / 60 > 1000:
            parts.append(_bn_klines(sym, "1m", start + 1000 * 60000, 1000))
        parts = [p for p in parts if len(p)]
        if not parts:
            return {}
        df = pd.concat(parts)
        df = df[~df.index.duplicated(keep="last")].sort_index().assign(session="reg")
        return {"df": df, "session_date": d0.date(), "tz": "UTC", "lag_s": 0.0, "source": "바이낸스 1분봉"}
    c = _yahoo_chart(info["ticker"], "1m", "1d", prepost=(mk == "us"), timeout=6)
    df = c.get("df") if isinstance(c.get("df"), pd.DataFrame) else pd.DataFrame()
    if df.empty:
        return {}
    sd = df.index[-1].date()
    df = df[df.index.date == sd]
    df = _tag_us(df) if mk == "us" else df.assign(session="reg")
    tzname = (c.get("meta") or {}).get("exchangeTimezoneName") or "America/New_York"
    try:
        lag = (pd.Timestamp.now(tz=tzname).tz_localize(None) - df.index[-1]).total_seconds() - 60
    except Exception:  # noqa: BLE001
        lag = None
    return {"df": df, "session_date": sd, "tz": tzname, "lag_s": max(0.0, lag) if lag is not None else None,
            "source": "Yahoo 1분봉"}


def _elapsed(market: str, now_local: pd.Timestamp) -> float:
    oh, om = _session_start(market)
    return now_local.hour * 60 + now_local.minute + now_local.second / 60 - (oh * 60 + om)


def trade_window(market: str) -> dict:
    """{"ok": 신규 진입 가능 시간인지, "text": 배너 문구, "session"}. 장 초반 1~2분 · 장 마감 직전 10분(한국은 15:20 단일가) 관망."""
    if market == "crypto":
        return {"ok": True, "text": "", "session": "24h"}
    if market == "kr":
        s = kr_session()
        n = pd.Timestamp(now_kst().replace(tzinfo=None))
        e = _elapsed("kr", n)
        if s != "reg":
            return {"ok": False, "session": s, "text": f"한국 정규장이 아닙니다 ({SESSION_KO.get(s, s)}) — 아래는 마지막 데이터 기준 복기·관찰용입니다."}
        if e < 2:
            return {"ok": False, "session": s, "text": "관망 시간 — 장 시작 직후 1~2분은 시가 단일가 체결로 변동이 커서 진입하지 않습니다."}
        if n.hour * 100 + n.minute >= KR_LAST_ENTRY:
            return {"ok": False, "session": s, "text": "관망 — 10:00 이후 한국 단타 신규 진입 신호는 과거 재현에서 성과가 나빠 내지 않습니다 "
                    "(카드는 '왜 빠졌나'에 사유와 함께 표시). 보유분 관리만 하세요."}
        if n.hour * 100 + n.minute >= 1520:
            return {"ok": False, "session": s, "text": "관망 시간 — 15:20 이후 종가 단일가 구간. 신규 단타 진입 금지, 보유분 정리 시간입니다."}
        return {"ok": True, "session": s, "text": ""}
    s = us_session()
    n = pd.Timestamp.now(tz="America/New_York").tz_localize(None)
    e = _elapsed("us", n)
    if s == "pre":
        return {"ok": False, "session": s, "text": "미국 프리마켓 — 정규장(한국시간 23:30, 서머타임 22:30) 시작 전 갭 종목 관찰 목록입니다. 진입은 개장 후 트리거 확인 뒤."}
    if s != "reg":
        return {"ok": False, "session": s, "text": f"미국 정규장이 아닙니다 ({SESSION_KO.get(s, s)}) — 마지막 거래일 데이터 기준 복기·관찰용입니다."}
    if e < 2:
        return {"ok": False, "session": s, "text": "관망 시간 — 개장 직후 1~2분은 변동이 커서 진입하지 않습니다."}
    if e > 380:
        return {"ok": False, "session": s, "text": "관망 시간 — 마감 10분 전. 신규 진입 금지, 보유분 정리 시간입니다."}
    return {"ok": True, "session": s, "text": ""}


INDEX_PROXY = {"kr": [("069500.KS", "코스피200(KODEX200)"), ("229200.KS", "코스닥150(KODEX)")],
               "us": [("SPY", "SPY"), ("QQQ", "QQQ")], "crypto": [("BTC-USD", "BTC")]}


@_safe(dict)
@D.ttl_cache(15)
def market_filter(market: str) -> dict:
    """지수(ETF) 가 VWAP 위/아래 — 롱은 순풍일 때 유리. {"items": [{name, above, dist_pct}], "bias": tail|head|mixed, "text"}"""
    items = []
    for t, nm in INDEX_PROXY.get(market, []):
        b = today_bars(t)
        df = b.get("df") if b else None
        if df is None or df.empty:
            continue
        reg = df[df["session"] == "reg"]
        if reg.empty:
            continue
        vw = float(vwap_bands(reg)["vwap"].iloc[-1])
        p = float(reg["close"].iloc[-1])
        items.append({"name": nm, "above": p >= vw, "dist_pct": (p / vw - 1) * 100, "price": p, "vwap": vw})
    if not items:
        return {}
    up = sum(i["above"] for i in items)
    bias = "tail" if up == len(items) else "head" if up == 0 else "mixed"
    text = {"tail": "시장 순풍 (지수 VWAP 위) — 롱 우선", "head": "시장 역풍 (지수 VWAP 아래) — 롱은 보수적으로, 크기 축소",
            "mixed": "시장 혼조 — 강한 종목만 선별"}[bias]
    return {"items": items, "bias": bias, "text": text}


def _atr_bars(df: pd.DataFrame, n: int = 14) -> float | None:
    if df is None or len(df) < 3:
        return None
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1).dropna()
    return float(tr.tail(n).mean()) if len(tr) else None


def _plan(side: str, entry: float, stop: float, res_levels: list, market: str, atr5: float, max_risk_pct: float) -> dict | None:
    """진입·손절 → 1R/2R 목표 (다음 저항이 1.5R~3R 사이면 그 가격), 손익비."""
    long = side == "long"
    entry = round_px(entry, market, up=long)
    stop = round_px(stop, market, up=not long)
    if not entry or not stop:
        return None
    r = (entry - stop) if long else (stop - entry)
    if r <= 0:
        return None
    if r / entry * 100 < 0.12:                                       # 손절이 너무 좁으면 노이즈에 털림 → 최소 0.4 ATR5
        r = max(r, 0.4 * atr5)
        stop = round_px(entry - r if long else entry + r, market, up=not long)
        r = (entry - stop) if long else (stop - entry)
    risk_pct = r / entry * 100
    t1 = entry + r if long else entry - r
    cand = sorted([lv for lv in res_levels if lv and math.isfinite(lv) and ((lv >= entry + 1.5 * r) if long else (lv <= entry - 1.5 * r))
                   and abs(lv - entry) <= 3 * r], key=lambda x: abs(x - entry))
    t2 = cand[0] if cand else (entry + 2 * r if long else entry - 2 * r)
    t1, t2 = round_px(t1, market, up=long), round_px(t2, market, up=long)
    return {"entry": entry, "stop": stop, "t1": t1, "t2": t2, "risk": r, "risk_pct": risk_pct,
            "rr": abs(t2 - entry) / r, "too_wide": risk_pct > max_risk_pct}


def evaluate(ticker: str, name: str, market: str, tb: dict, daily_df: pd.DataFrame | None, hist: dict | None,
             mf: dict | None, live_price: float | None = None, value_today: float | None = None,
             asof: pd.Timestamp | None = None, rvol_override: dict | None = None) -> dict:
    """한 종목의 오늘 1분봉으로 프로 단타 셋업을 판정해 가장 좋은 계획 1개를 돌려준다.
    반환 {"ticker","name","market","setup","side","status","entry","stop","t1","t2","rr","risk_pct","score","grade",
          "cond","trail","time_stop","reasons":[...],"fails":[...], "price","chg","rvol","vwap","atr5", ...} 또는 {"skip": 사유}"""
    try:
        df = tb.get("df") if tb else None
        if df is None or df.empty:
            return {"skip": "분봉 없음"}
        sd = tb.get("session_date")
        reg = df[df["session"] == "reg"]
        pre = df[df["session"] == "pre"]
        tz = tb.get("tz") or "UTC"
        # asof: 과거 재현(백테스트)에서 '그 시각' 기준으로 평가 — 그 시각까지의 봉만 넘겨받는다 (미래 정보 없음)
        now_local = pd.Timestamp(asof) if asof is not None else pd.Timestamp.now(tz=tz).tz_localize(None)
        live = now_local.date() == sd
        dd = daily_df if isinstance(daily_df, pd.DataFrame) else pd.DataFrame()
        if len(dd) and sd is not None:
            dd = dd[dd.index.date < sd]
        pc = float(dd["close"].iloc[-1]) if len(dd) else None
        pdh = float(dd["high"].iloc[-1]) if len(dd) else None
        pdl = float(dd["low"].iloc[-1]) if len(dd) else None
        atr_d = atr(dd) if len(dd) else None
        piv = pivots(pdh, pdl, pc)["classic"] if (pc and pdh and pdl) else {}
        allow_short = ALLOW_SHORT and market in ("us", "crypto")
        max_risk = {"kr": 4.0, "us": 4.0, "crypto": 3.0}.get(market, 4.0)

        # ── 프리마켓 전용 (미국 개장 전): 갭 종목의 개장 후 계획
        if reg.empty:
            if market == "us" and len(pre) >= 10 and pc:
                p = float(pre["close"].iloc[-1])
                gap = (p / pc - 1) * 100
                pmh, pml = float(pre["high"].max()), float(pre["low"].min())
                pvw = float(vwap_bands(pre)["vwap"].iloc[-1])
                atr5 = _atr_bars(resample(pre, "5m")) or (atr_d or p * 0.02) / 8
                if abs(gap) < 3:
                    return {"skip": "프리마켓 갭 3% 미만"}
                long = gap > 0
                if long:
                    pl = _plan("long", pmh + _tick(pmh, market), max(pvw, pmh - 1.2 * atr5), [pdh, piv.get("R1"), piv.get("R2")], market, atr5, max_risk)
                else:
                    pl = _plan("short", pml - _tick(pml, market), min(pvw, pml + 1.2 * atr5), [pdl, piv.get("S1"), piv.get("S2")], market, atr5, max_risk)
                if not pl:
                    return {"skip": "계획 불가"}
                pv = float((pre["close"] * pre["volume"]).sum())
                return {"ticker": ticker, "name": name, "market": market, "side": "long" if long else "short",
                        "setup": "갭앤고 대기 (프리마켓)" if long else "갭다운 이어가기 대기 (프리마켓) · 숏 관점",
                        "status": "wait", **pl, "price": p, "chg": gap, "rvol": None, "vwap": pvw, "atr5": atr5,
                        "cond": (f"개장 후 5분봉이 프리마켓 고가 {_fmt(pmh, market)} 위에서 마감하면 매수" if long else
                                 f"개장 후 5분봉이 프리마켓 저가 {_fmt(pml, market)} 아래에서 마감하면 숏(매도)"),
                        "trail": "1차 목표에서 절반 익절 → 손절을 본전으로, 나머지는 1분 9EMA 이탈 시 청산",
                        "time_stop": "개장 후 15분 안에 트리거가 안 나오면 계획 폐기",
                        "reasons": [f"프리마켓 갭 {gap:+.1f}%", f"프리마켓 거래대금 ${pv / 1e6:,.1f}M",
                                    f"프리마켓 고/저 {_fmt(pmh, market)} / {_fmt(pml, market)}"],
                        "fails": [], "score": int(min(80, 45 + min(20, abs(gap) * 2) + min(10, pv / 2e6))), "live": False,
                        "chart_levels": {}}
            return {"skip": "정규장 데이터 없음"}
        if len(reg) < 6:
            return {"skip": "장 초반 데이터 부족 (6분 미만)"}

        price = float(live_price) if live_price else float(reg["close"].iloc[-1])
        vb = vwap_bands(reg)
        vw = float(vb["vwap"].iloc[-1])
        sd_ = float(vb["u1"].iloc[-1] - vw) or 1e-9
        vw_slope = vw - float(vb["vwap"].iloc[-min(30, len(vb))])
        r5 = resample(reg, "5m")
        atr5 = _atr_bars(r5) or (atr_d / 8 if atr_d else price * 0.004)
        atr5 = max(atr5, price * 0.0008)
        ema9 = reg["close"].ewm(span=9, adjust=False).mean()
        e = _elapsed(market, now_local) if live else 9999
        n_or = 15 if (len(reg) >= 15) else 5
        oh, om = _session_start(market)
        t_open = pd.Timestamp(reg.index[0].date()) + pd.Timedelta(hours=oh, minutes=om)
        orw = reg[reg.index < t_open + pd.Timedelta(minutes=n_or)]
        orh, orl = float(orw["high"].max()), float(orw["low"].min())
        or_done = reg.index[-1] >= t_open + pd.Timedelta(minutes=n_or)
        hod, lod = float(reg["high"].max()), float(reg["low"].min())
        hod_age = len(reg) - 1 - int(np.argmax(reg["high"].to_numpy()))
        op = float(reg["open"].iloc[0])
        gap = (op / pc - 1) * 100 if pc else None
        chg = (price / pc - 1) * 100 if pc else None
        pmh = float(pre["high"].max()) if len(pre) else None
        rv = rvol_override if rvol_override is not None else compute_rvol(reg, hist or {}, market, sd, now_local if live else None)
        rvol = rv.get("rvol") if rv else None
        val = value_today if value_today else float((reg["close"] * reg["volume"]).sum())
        tk = _tick(price, market)
        sig = (price - vw) / sd_
        ext = (price - vw) / atr5
        last10 = reg.tail(10)
        last8 = reg.tail(8)
        res_up = [hod, pdh, piv.get("R1"), piv.get("R2"), pmh, float(vb["u2"].iloc[-1])]
        res_dn = [lod, pdl, piv.get("S1"), piv.get("S2"), float(vb["l2"].iloc[-1])]
        cands = []

        def add(setup, side, status, entry, stop, cond, base, why):
            # 프로식 타이트 손절: 진입가에서 최대 1.5 ATR(5분)
            stop = max(stop, entry - 1.5 * atr5) if side == "long" else min(stop, entry + 1.5 * atr5)
            pl = _plan(side, entry, stop, res_up if side == "long" else res_dn, market, atr5, max_risk)
            if pl:
                cands.append({"setup": setup, "side": side, "status": status, **pl, "cond": cond, "base": base, "why": why})

        # 1) ORB — 시가범위 돌파
        if or_done and len(r5) >= 2:
            closed = r5.iloc[:-1]
            after = closed[closed.index >= t_open + pd.Timedelta(minutes=n_or)]
            avg5 = float(r5["volume"].mean()) or 1
            up_brk = after[after["close"] > orh]
            if price > vw and orh - price <= 1.0 * atr5:
                stop = (orh + orl) / 2 if (orh - orl) > 1.2 * atr5 else orl
                stop = min(stop, orh - 0.3 * atr5)
                vc = float(up_brk["volume"].iloc[0]) / avg5 if len(up_brk) else None
                d = (price - orh) / atr5
                if len(up_brk) and 0 <= d <= 0.6:
                    st_, cond = "go", f"5분봉이 OR{n_or} 고가 {_fmt(orh, market)} 위에서 마감 — 그 위 유지 시 매수 (OR 고가 재이탈 시 취소)"
                elif len(up_brk) and d > 0.6:
                    st_, cond = "run", f"이미 돌파 후 상승 중 — 추격 말고 OR 고가 {_fmt(orh, market)} 근처 눌림 지지 시 매수"
                else:
                    st_, cond = "wait", f"5분봉이 OR{n_or} 고가 {_fmt(orh, market)} 위에서 마감하면 매수 (현재 {_fmt(price, market)})"
                if vc is None:
                    why = [f"OR{n_or} 고가 {_fmt(orh, market)}까지 {(orh - price) / price * 100:+.2f}%"]
                elif vc >= 1.2:
                    why = [f"OR{n_or} 돌파 거래량 {vc:.1f}배"]
                else:
                    why = [f"돌파 거래량 약함 ({vc:.1f}배) — 가짜 돌파 주의"]
                add(f"ORB 시가범위 돌파 (OR{n_or})", "long", st_, orh + tk, stop, cond,
                    62 + (6 if vc and vc >= 1.5 else -6 if vc is not None and vc < 1.0 else 0), why)
            if allow_short:
                dn_brk = after[after["close"] < orl]
                if price < vw and price - orl <= 1.0 * atr5:
                    stop = (orh + orl) / 2 if (orh - orl) > 1.2 * atr5 else orh
                    stop = max(stop, orl + 0.3 * atr5)
                    d = (orl - price) / atr5
                    if len(dn_brk) and 0 <= d <= 0.6:
                        st_, cond = "go", f"5분봉이 OR{n_or} 저가 {_fmt(orl, market)} 아래 마감 — 그 아래 유지 시 숏"
                    elif len(dn_brk) and d > 0.6:
                        st_, cond = "run", f"이미 이탈 후 하락 중 — OR 저가 {_fmt(orl, market)} 되돌림 실패 시 숏"
                    else:
                        st_, cond = "wait", f"5분봉이 OR{n_or} 저가 {_fmt(orl, market)} 아래에서 마감하면 숏(매도)"
                    add(f"ORB 하단 이탈 (OR{n_or}) · 숏 관점", "short", st_, orl - tk, stop, cond, 58, [f"OR{n_or} 저가 이탈"])

        # 2) VWAP 지지(눌림) / 재탈환
        if price >= vw and vw_slope >= 0 and float(ema9.iloc[-1]) >= vw:
            touch = float(last8["low"].min()) <= vw + max(0.35 * sd_, 0.25 * atr5)
            if touch and ext <= 1.2:
                entry = float(reg["high"].tail(3).max()) + tk
                stop = min(float(last8["low"].min()), vw) - 0.15 * atr5
                st_ = "wait" if price < entry - tk else ("go" if price <= entry + 0.5 * atr5 else "run")
                cond = {"wait": f"VWAP {_fmt(vw, market)} 지지 확인 후 1분봉이 {_fmt(entry, market)} 를 넘으면 매수",
                        "go": f"VWAP 지지 후 직전 고점 {_fmt(entry, market)} 돌파 — 지금 매수 구간 (VWAP 이탈 시 취소)",
                        "run": f"이미 반등 진행 — 추격 말고 {_fmt(entry, market)}~VWAP {_fmt(vw, market)} 재눌림 시 매수"}[st_]
                add("VWAP 눌림 지지 (상승 추세)", "long", st_, entry, stop, cond, 64, ["VWAP 위 상승 추세에서 VWAP 까지 눌림 후 지지"])
        below = (reg["close"].tail(30) < vb["vwap"].tail(30)).sum()
        if below >= 12 and (reg["close"].tail(2) > vb["vwap"].tail(2)).all() and 0 <= ext <= 0.6:
            stop = float(reg["low"].tail(5).min()) - 0.1 * atr5
            add("VWAP 재탈환", "long", "go", price, min(stop, vw - 0.2 * atr5),
                f"30분 중 {below}분을 VWAP 아래 있다가 2봉 연속 VWAP {_fmt(vw, market)} 위 마감 — 매수 (VWAP 재이탈 시 손절)", 58,
                [f"VWAP 재탈환 ({below}분 아래 → 위)"])
        if allow_short and price < vw and vw_slope <= 0 and float(ema9.iloc[-1]) <= vw:
            if float(last8["high"].max()) >= vw - max(0.35 * sd_, 0.25 * atr5) and ext >= -1.2:
                entry = float(reg["low"].tail(3).min()) - tk
                stop = max(float(last8["high"].max()), vw) + 0.15 * atr5
                st_ = "go" if price <= entry + tk else "wait"
                add("VWAP 저항 실패 · 숏 관점", "short", st_, entry, stop,
                    f"VWAP {_fmt(vw, market)} 되돌림 실패 후 1분봉이 {_fmt(entry, market)} 아래로 가면 숏", 56, ["하락 추세에서 VWAP 저항"])

        # 3) 갭앤고
        if gap is not None and gap >= 3 and e <= 120 and price > vw and market != "crypto":
            key = max(x for x in (pmh, float(reg[reg.index < t_open + pd.Timedelta(minutes=5)]["high"].max())) if x)
            d = (price - key) / atr5
            stop = vw - 0.1 * atr5 if vw < key - 0.3 * atr5 else key - 1.0 * atr5
            lab = "프리마켓 고가" if (pmh and key == pmh) else "시가 5분 고가"
            if 0 <= d <= 0.6:
                st_, cond = "go", f"갭 상승 후 {lab} {_fmt(key, market)} 위 유지 — 매수 (그 아래로 밀리면 취소)"
            elif d > 0.6:
                st_, cond = "run", f"갭앤고 진행 중 — {lab} {_fmt(key, market)}/VWAP 눌림에서만 매수"
            elif d >= -1.0:
                st_, cond = "wait", f"1분봉이 {lab} {_fmt(key, market)} 를 넘으면 매수"
            else:
                st_ = None
            if st_:
                add("갭앤고 (Gap & Go)", "long", st_, key + tk, stop, cond, 63 + min(8, gap), [f"갭 {gap:+.1f}% 유지 · VWAP 위"])

        # 4) 고가 돌파 / 불플래그
        rng10 = float(last10["high"].max() - last10["low"].min())
        tight = rng10 <= 1.0 * atr5 and float(last10["low"].min()) > vw
        if price > vw and hod - price <= 0.5 * atr5 and (hod_age >= 4 or price >= hod) and len(reg) >= 15:
            d = (price - hod) / atr5
            stop = (float(last10["low"].min()) - 0.1 * atr5) if tight else max(vw, hod - 1.2 * atr5)
            if price >= hod and d <= 0.4 and hod_age <= 1:
                st_, cond = "go", f"당일 고가 {_fmt(hod, market)} 돌파 직후 — 매수 (다시 고가 아래로 1분봉 마감 시 취소)"
            elif price >= hod:
                st_, cond = "run", "고가 갱신 진행 중 — 추격 말고 첫 눌림(1분 9EMA) 지지 시 매수"
            else:
                st_, cond = "wait", f"당일 고가 {_fmt(hod, market)} 를 거래량 실어 넘으면 매수 (현재 {_fmt(price, market)})"
            add("고가 돌파 · 불플래그" if tight else "당일 고가(HOD) 돌파", "long", st_, hod + tk, stop, cond,
                64 + (6 if tight else 0), [f"고가 아래 {len(last10)}분 횡보 폭 {rng10 / atr5:.1f} ATR5 (타이트)" if tight else "당일 고가 근접"])
        if allow_short and price < vw and price - lod <= 0.5 * atr5 and len(reg) >= 15:
            stop = min(vw, lod + 1.2 * atr5)
            st_ = "go" if price <= lod and (lod - price) / atr5 <= 0.4 else ("run" if price <= lod else "wait")
            add("당일 저가(LOD) 이탈 · 숏 관점", "short", st_, lod - tk, stop,
                f"당일 저가 {_fmt(lod, market)} 아래로 1분봉 마감 시 숏", 55, ["당일 저가 근접 · VWAP 아래"])

        # 5) 레드투그린
        if pc and op < pc and lod < pc and market != "crypto" and price > vw:
            d = (price - pc) / atr5
            stop = vw - 0.1 * atr5 if vw < pc - 0.3 * atr5 else pc - 1.0 * atr5
            if 0 <= d <= 0.5:
                st_, cond = "go", f"전일 종가 {_fmt(pc, market)} 위로 전환(빨강→초록) — 매수 (종가 아래로 다시 밀리면 취소)"
            elif -0.6 <= d < 0:
                st_, cond = "wait", f"전일 종가 {_fmt(pc, market)} 를 넘어 플러스 전환하면 매수"
            else:
                st_ = None
            if st_:
                add("레드투그린 (전일 종가 회복)", "long", st_, pc + tk, stop, cond, 58, ["마이너스 출발 후 전일 종가 회복 시도"])

        # ── 하드 필터
        fails = []
        thr = (1.3 if market == "crypto" else 2.0 if e < 30 else 1.5)
        if rvol is not None and rvol < thr:
            fails.append(f"RVOL {rvol:.1f}배 < {thr}")
        if rvol is None:
            fails.append("RVOL 계산 불가")
        floor = {"kr": max(1.5e9, 2e10 * min(1.0, max(e, 1) / 120)), "us": max(5e6, 3e7 * min(1.0, max(e, 1) / 120)),
                 "crypto": 0}.get(market, 0)
        if floor and val < floor:
            fails.append(f"거래대금 부족 ({_fmt(val / (1e8 if market == 'kr' else 1e6), 'us')}{'억' if market == 'kr' else 'M$'})")
        late_kr = market == "kr" and (now_local.hour * 100 + now_local.minute) >= KR_LAST_ENTRY
        if late_kr:
            fails.append("10:00 이후 한국 신규 진입 제외 (과거 재현 성과 부진)")
        if not cands:
            return {"skip": "유효 셋업 없음", "ticker": ticker, "name": name, "price": price, "rvol": rvol, "vwap": vw, "fails": fails}

        bias = (mf or {}).get("bias")
        out = []
        for c in cands:
            long = c["side"] == "long"
            f = list(fails)
            st_ = c["status"]
            if c["too_wide"]:
                f.append(f"손절폭 {c['risk_pct']:.1f}% 과다")
            cost_r = COST_PCT.get(market, 0.1) / max(c["risk_pct"], 1e-9)
            if cost_r > MAX_COST_R:
                f.append(f"손절폭 {c['risk_pct']:.2f}% 가 왕복 비용 대비 좁음 (비용 {cost_r:.2f}R)")
            xt = ext if long else -ext
            if xt > 2.5:
                st_ = "run"
                f.append(f"VWAP 에서 {xt:.1f} ATR5 과열 — 추격 금지")
            if long and price < vw and "레드투그린" not in c["setup"]:
                f.append("VWAP 아래")
            if c["rr"] < 1.5:
                f.append(f"손익비 {c['rr']:.1f} 부족")
            hard = [x for x in f if not x.startswith("VWAP 에서")]
            if hard:
                st_ = "void"
            sc = c["base"] - 12                                          # A(80+) 는 드물게 나오도록 보정
            if rvol:
                sc += min(15, math.log2(max(rvol, 1.0)) * 6)
            sc += min(8, (c["rr"] - 1.5) * 5)
            sc += {"go": 8, "wait": 2, "run": -6, "void": -30}[st_]
            if bias == ("tail" if long else "head"):
                sc += 8
            elif bias == ("head" if long else "tail"):
                sc -= 10
            if long and 0 <= sig <= 1.5:
                sc += 4
            sc -= max(0, xt - 1.5) * 6
            if market == "kr" and val > 0:
                sc += min(6, math.log10(max(val, 1e9) / 1e9) * 3)
            sc = int(max(0, min(100, round(sc))))
            if st_ == "run":                                            # 추격 금지 상태는 최대 B
                sc = min(sc, 69)
            elif st_ == "void":
                sc = min(sc, 49)
            reasons = []
            if rvol:
                reasons.append(f"RVOL {rvol:.1f}배 (평소 같은 시각 대비)")
            reasons += c["why"]
            reasons.append(f"VWAP {'위' if price >= vw else '아래'} {sig:+.1f}σ")
            if gap is not None and abs(gap) >= 2 and "갭" not in " ".join(reasons):
                reasons.append(f"갭 {gap:+.1f}%")
            if mf and mf.get("items"):
                nm = mf["items"][0]["name"]
                reasons.append({"tail": f"{nm} VWAP 위 = 시장 순풍", "head": f"{nm} VWAP 아래 = 시장 역풍",
                                "mixed": "지수 혼조"}[bias])
            out.append({**c, "status": st_, "score": sc, "fails": f, "reasons": reasons[:5]})
        best = sorted(out, key=lambda x: (STATUS_RANK[x["status"]] == 3, -x["score"]))[0]
        best.pop("base", None)
        best.pop("why", None)
        long = best["side"] == "long"
        ex_ = exit_rule(market)                                         # 시장별 목표·손절·보유 (EXIT)
        sw, r0 = ex_["sw"], best["risk"]
        best["stop"] = round_px(best["entry"] - r0 * sw if long else best["entry"] + r0 * sw, market, up=not long)
        best["t1"] = round_px(best["entry"] + r0 * ex_["tgt"] if long else best["entry"] - r0 * ex_["tgt"], market, up=long)
        best["t2"] = best["t1"]
        best["hold"] = ex_["hold"]
        best["risk"] = abs(best["entry"] - best["stop"])
        best["risk_pct"] = best["risk"] / best["entry"] * 100
        best["rr"] = abs(best["t1"] - best["entry"]) / best["risk"] if best["risk"] else 0
        best["ext"] = abs(price - vw) / atr5 if atr5 else None
        best["trend"] = (float(pc > float(dd["close"].iloc[-20:].mean())) if pc and len(dd) >= 20 else None)
        best["chg"] = best["entry"] / pc - 1 if pc else None
        best["net_rr"] = net_rr(market, best["entry"], best["t1"], best["stop"])
        _bt = reg.index[-1]
        best["hm"] = int(_bt.hour * 100 + _bt.minute)
        if market == "crypto":
            best["crowd"] = crowd_note(_bt.timestamp(), ticker, rvol)
        best["sure_kind"] = sure_kind(market, best["side"], rvol, bias, vw_slope, best["status"], best["ext"], best["trend"], best["chg"],
                                      best["net_rr"], best.get("setup"), best["hm"], best.get("crowd"))
        best["sure"] = best["sure_kind"] is not None
        if best["sure"] and _loser(market, ticker):          # 안전장치: 과거 ✅ 신호에서 평균 손해 본 종목은 ✅ 제외
            best["sure"], best["sure_block"] = False, "이 종목은 최근 1년 ✅ 신호에서 평균 손해 → 확실 추천에서 제외"
        if best["sure"] and market in SIG_EXIT:               # ✅ 미국 · 코인: 매도 신호 + 손절 (목표가 없음)
            sx = SIG_EXIT[market]
            best["stop"] = round_px(best["entry"] - r0 * sx["sw"], market, up=False)
            best["t1"] = best["t2"] = None
            best["exit"], best["hold"] = sx["sig"], sx["hold"]
            best["risk"] = abs(best["entry"] - best["stop"])
            best["risk_pct"] = best["risk"] / best["entry"] * 100
            best["rr"], best["net_rr"] = 0, None
        elif best["sure"] and market in SURE_EXIT:            # ✅ 청산: 규칙마다 (한국 ① 돌파 = 작게 먹기 · ② 눌림 = 3R 목표 · 4시간)
            sx = SURE_EXIT.get(best["sure_kind"]) or SURE_EXIT[market]
            best["stop"] = round_px(best["entry"] - r0 * sx["sw"], market, up=False)
            best["t1"] = best["t2"] = round_px(best["entry"] + r0 * sx["tgt"], market, up=True)
            best["hold"] = sx["hold"]
            best["risk"] = abs(best["entry"] - best["stop"])
            best["risk_pct"] = best["risk"] / best["entry"] * 100
            best["rr"] = abs(best["t1"] - best["entry"]) / best["risk"] if best["risk"] else 0
            best["net_rr"] = net_rr(market, best["entry"], best["t1"], best["stop"])
        best["vw_slope"], best["bias"] = vw_slope, bias
        best.update(ticker=ticker, name=name, market=market, price=price, chg=chg, rvol=rvol, vwap=vw, atr5=atr5, hod=hod, lod=lod,
                    value=val, gap=gap, live=live, n_setups=len(out), bar_time=str(reg.index[-1]),
                    why=_why_now(best, price, rvol, market),
                    grade="A" if best["score"] >= 80 else "B" if best["score"] >= 65 else "C" if best["score"] >= 50 else "D",
                    trail=(SIG_TEXT if best.get("exit") else "목표가에 닿으면 전량 매도 (나눠 팔지 않음)" if long else "목표가에 닿으면 전량 환매 (나눠 사지 않음)"),
                    time_stop=(("장 마감 때 남아 있으면 정리" if market != "crypto" else "신호가 안 나오면 최대 48시간 뒤 정리") if best.get("exit")
                               else f"시간 손절 없음 — 단, {hold_text(market, best.get('hold'))} 남은 물량 정리"),
                    others=[{"setup": x["setup"], "status": x["status"], "score": x["score"]} for x in out if x is not best][:3])
        return best
    except Exception as ex:  # noqa: BLE001
        return {"skip": f"계산 오류: {ex}"}


def _why_now(p: dict, price: float, rvol: float | None, market: str) -> str:
    """카드 맨 위 한 줄 — '왜 지금?'"""
    st_, e = p.get("status"), p.get("entry")
    rv = f" · 거래량 평소의 {rvol:.1f}배" if rvol else ""
    if st_ == "go":
        return f"방금 트리거 충족 — 진입가 {_fmt(e, market)} 근처{rv}"
    if st_ == "wait" and e and price:
        d = abs(e / price - 1) * 100
        return f"트리거까지 {d:.2f}% — {_fmt(e, market)} {'돌파' if p.get('side') == 'long' else '이탈'} 시 진입{rv}"
    if st_ == "run":
        return f"이미 출발 — 추격 말고 눌림 대기{rv}"
    return "조건 미달 — 참고만"


def _candidates(market: str, n: int = 40) -> tuple[list[dict], dict]:
    """스캐너 → 평가 후보 [{ticker, name, price(실시간 가능), value}], 메타."""
    out: list[dict] = []
    if market == "kr":
        jobs = {f"{k}_{m}": (kr_rank, k, m, 40) for k in ("value", "up", "surge") for m in ("KOSPI", "KOSDAQ")}
        r, _ = gather(jobs, 6)
        parts = [v for v in r.values() if isinstance(v, pd.DataFrame) and len(v)]
        if not parts:
            return [], {"n_scanned": 0}
        df = pd.concat(parts).drop_duplicates("ticker")
        df = df[(~df["etf"]) & df["chg"].notna() & df["value"].notna()]
        df = df[~df["name"].astype(str).str.contains(r"우$|우B$|우\(|스팩|ETN", regex=True)]
        df = df[(df["chg"] > -3) & (df["chg"] < 27)]                 # 상한가 근처(≥27%)는 매수 불가에 가까움
        top_val = df.sort_values("value", ascending=False).head(24)
        top_chg = df[df["value"] >= 3e9].sort_values("chg", ascending=False).head(14)
        top_surge = df[df["value"] >= 3e9].sort_values("vol_rate", ascending=False).head(8)
        sel = pd.concat([top_val, top_chg, top_surge]).drop_duplicates("ticker").head(n)
        out = [{"ticker": x.ticker, "name": x.name, "price": x.price, "value": x.value, "chg": x.chg} for x in sel.itertuples()]
        return out, {"n_scanned": len(df), "source": "네이버 순위 (거래대금·상승률·거래량 급증, 코스피+코스닥)"}
    if market == "us":
        r, _ = gather({"a": (us_screener, "actives", 250), "g": (us_screener, "gainers", 100), "l": (us_screener, "losers", 60)}, 9)
        parts = [v for v in r.values() if isinstance(v, pd.DataFrame) and len(v)]
        if not parts:
            return [], {"n_scanned": 0}
        df = pd.concat(parts).drop_duplicates("ticker")
        df = df[(df["price"] >= 3) & (df["mcap"].fillna(0) >= 5e8) & (df["volume"] >= 3e5)]
        df = df[~df["ticker"].isin(["SPY", "QQQ", "IWM", "DIA"])]
        pre = df["state"].isin(["PRE", "PREPRE"]).any()
        if pre:
            df = df.assign(_m=df["ext_chg"].abs())
            sel = df.sort_values("_m", ascending=False).head(n)
        else:
            a = df.sort_values("rvol", ascending=False).head(18)
            g = df.sort_values("chg", ascending=False).head(12)
            dv = df.sort_values("dollar_vol", ascending=False).head(8)
            lo = df.sort_values("chg").head(5)
            sel = pd.concat([a, g, dv, lo]).drop_duplicates("ticker").head(n)
        dl = df["delay_min"].dropna()
        out = [{"ticker": x.ticker, "name": x.name, "price": None, "value": None, "chg": x.chg} for x in sel.itertuples()]
        return out, {"n_scanned": len(df), "source": "Yahoo 스크리너 (거래 활발 250 · 상승 100 · 하락 60)",
                     "scr_delay": int(dl.max()) if len(dl) else None}
    df = crypto_scan()
    if df is None or df.empty:
        return [], {"n_scanned": 0}
    df = df[df["value"].fillna(0) >= 3e7] if df["source"].iloc[0] == "바이낸스" else df
    v = df.sort_values("value", ascending=False).head(20)
    m = df.assign(_a=df["chg"].abs()).sort_values("_a", ascending=False).head(14)
    sel = pd.concat([v, m]).drop_duplicates("ticker").head(min(n, 30))
    out = [{"ticker": x.ticker, "name": x.name, "price": None, "value": None, "chg": x.chg} for x in sel.itertuples()]
    return out, {"n_scanned": len(df), "source": "바이낸스 24h 거래대금·등락 상위"}


@_safe(dict)
@D.ttl_cache(12)
def day_picks(market: str = "kr", n: int = 40) -> dict:
    """🎯 지금 단타 추천. {"picks": [평가 결과 — 유효(무효 아님) 먼저 점수순], "void": [무효], "skipped": {사유: 개수},
    "window": trade_window, "mf": market_filter, "n_scanned", "n_eval", "delay_note", "delayed": bool, "ms", "asof"}"""
    t0 = time.perf_counter()
    cands, meta = _candidates(market, n)
    win = trade_window(market)
    jobs = {}
    for c in cands:
        t = c["ticker"]
        jobs[f"b|{t}"] = (today_bars, t)
        jobs[f"d|{t}"] = (daily, t)
        jobs[f"h|{t}"] = (volume_history, t)
    jobs["mf"] = (market_filter, market)
    r, _ = gather(jobs, 12) if jobs else ({}, {})
    mf = r.get("mf") or {}
    res, skipped, lags = [], {}, []
    for c in cands:
        t = c["ticker"]
        tb = r.get(f"b|{t}")
        if not tb:
            skipped["데이터 대기"] = skipped.get("데이터 대기", 0) + 1
            continue
        if tb.get("lag_s") is not None:
            lags.append(tb["lag_s"])
        lp = c.get("price") if (market == "kr" and win.get("session") == "reg") else None
        ev = evaluate(t, c["name"], market, tb, r.get(f"d|{t}"), r.get(f"h|{t}"), mf, live_price=lp,
                      value_today=c.get("value") if market == "kr" else None)
        if "skip" in ev:
            skipped[ev["skip"]] = skipped.get(ev["skip"], 0) + 1
            continue
        if not win["ok"] and ev["status"] == "go":
            ev["status"] = "wait"
            ev["cond"] = "⏸ " + (win["text"].split("—")[0].strip()) + " · " + ev["cond"]
        _apply_backtest(ev)
        res.append(ev)
    # 과거 재현 성적 기반 로깅 (실시간 세션에서 🟢/🟡 계획만 — 성적표용, 백그라운드)
    if win.get("session") in ("reg", "24h"):
        to_log = [x for x in res if x["status"] in ("go", "wait") and x.get("live")]
        if to_log:
            try:
                from . import daytrade_track as TR
                _POOL.submit(TR.log_picks, to_log)
            except Exception:  # noqa: BLE001
                pass
    # 지금 행동 가능한 것(🟢·🟡) 먼저, 그 안에서 점수순 — 🔵(이미 진행)은 뒤로
    good = sorted([x for x in res if x["status"] != "void"],
                  key=lambda x: (0 if x.get("sure") else 1, 0 if x["status"] in ("go", "wait") else 1, -(x["score"] + (4 if x["status"] == "go" else 0))))
    void = sorted([x for x in res if x["status"] == "void"], key=lambda x: -x["score"])
    med_lag = float(np.median(lags)) if lags else None
    delayed = False
    if market == "us":
        live_sess = us_session() == "reg"
        delayed = bool(live_sess and med_lag is not None and med_lag > 300)
        note = ("⚠️ 미국 분봉이 약 {:.0f}분 지연되어 들어옵니다 — 신호는 모니터링용이며 실제 진입은 증권사 실시간 시세로 확인하세요."
                .format(med_lag / 60) if delayed else
                f"Yahoo 1분봉 (측정 지연 중앙값 {med_lag:.0f}초) · 스크리너 시세는 거래소별 최대 {meta.get('scr_delay') or 15}분 지연 — "
                "모니터링 후 증권사 실시간 시세로 확인 후 진입" if med_lag is not None else "Yahoo 데이터 — 지연 가능")
    elif market == "kr":
        note = "네이버 실시간 시세 + 1분봉(1~2분 늦음 → 현재가로 마지막 봉 보정)" + (f" · 분봉 지연 중앙값 {med_lag:.0f}초" if med_lag is not None else "")
    else:
        note = "바이낸스 실시간 1분봉 · 하루 기준 UTC 00:00 (KST 09:00)" + (f" · 분봉 지연 중앙값 {med_lag:.0f}초" if med_lag is not None else "")
    return {"picks": good, "void": void, "skipped": skipped, "window": win, "mf": mf, "n_scanned": meta.get("n_scanned", 0),
            "n_eval": len(cands), "source": meta.get("source", ""), "delay_note": note, "delayed": delayed, "lag_s": med_lag,
            "ms": (time.perf_counter() - t0) * 1000, "asof": datetime.now(UTC), "market": market}


def pick_for(ticker: str, mf: dict | None = None) -> dict:
    """스캐너에서 고른 임의 종목 1개 평가 (추천 목록에 없을 때)."""
    info = resolve(ticker)
    mk = info["market"]
    r, _ = gather({"b": (today_bars, info["ticker"]), "d": (daily, info["ticker"]), "h": (volume_history, info["ticker"]),
                   "q": (quote, info["ticker"])}, 6)
    q = r.get("q") or {}
    lp = q.get("price") if (mk == "kr" and kr_session() == "reg") else None
    return evaluate(info["ticker"], q.get("name") or info.get("name") or ticker, mk, r.get("b") or {}, r.get("d"), r.get("h"),
                    mf if mf is not None else market_filter(mk), live_price=lp, value_today=q.get("value") if mk == "kr" else None)


def default_pick_market() -> str:
    if kr_session() in ("reg", "auction"):
        return "kr"
    if us_session() in ("reg", "pre"):
        return "us"
    return "crypto"


# ===========================================================================
# 10. 🔔 감시 종목 알림 — 진입 트리거 / T1 / T2 / STOP 교차를 한 번씩만
# ===========================================================================

PRICE_OVERRIDE: dict[str, float] = {}      # 테스트용: {티커: 가짜 현재가} — 비어 있으면 실제 시세
WATCH_LEVELS = (("entry", "진입 트리거 도달"), ("t1", "1차 목표(T1) 도달"), ("t2", "2차 목표(T2) 도달"), ("stop", "손절선(STOP) 이탈"))
WATCH_LABEL = dict(WATCH_LEVELS)


def vwap_sell_times(bars: pd.DataFrame) -> set:
    """1분봉 → '5분봉 종가 < 당일 VWAP' 인 5분봉의 마지막 1분 시각 집합 (매도 신호 판단 시각)."""
    if bars is None or bars.empty or "volume" not in bars:
        return set()
    b = bars.resample("5min", label="left", closed="left").agg({"high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna(subset=["close"])
    if b.empty:
        return set()
    v = b["volume"].fillna(0)
    day = b.index.normalize()
    tp = (b["high"] + b["low"] + b["close"]) / 3
    vw = (tp * v).groupby(day).cumsum() / v.groupby(day).cumsum().replace(0, np.nan)
    hit = b.index[(b["close"] < vw).to_numpy()]
    return set(hit + pd.Timedelta(minutes=4))


def watch_prices(tickers: list[str], timeout: float = 3.0) -> dict[str, dict]:
    """감시 종목 현재가 (quote 2초 캐시 재사용, 병렬). {티커: {"price", "asof", "source", "delay"}}"""
    out: dict[str, dict] = {}
    tickers = list(dict.fromkeys(t for t in tickers if t))
    if tickers:
        r, _ = gather({t: (quote, t) for t in tickers}, timeout)
        for t in tickers:
            q = r.get(t) or {}
            if q.get("price") is not None:
                out[t] = {"price": float(q["price"]), "asof": q.get("asof"), "source": q.get("source"), "delay": q.get("delay"),
                          "chg_pct": q.get("chg_pct")}
    for t, p in PRICE_OVERRIDE.items():
        if t in tickers:
            out[t] = {"price": float(p), "asof": datetime.now(UTC), "source": "테스트 주입", "delay": "", "chg_pct": None}
    return out


def crossed(item: dict, level: str, price: float) -> bool:
    v = item.get(level)
    if v is None or price is None:
        return False
    long = item.get("side", "long") == "long"
    if level == "stop":
        return price <= v if long else price >= v
    return price >= v if long else price <= v


def new_watch(p: dict) -> dict:
    """추천 1건 → 감시 항목. 등록 시점에 이미 넘은 레벨은 '이미 지남' 으로 표시해 알림을 보내지 않는다."""
    item = {k: p.get(k) for k in ("ticker", "name", "market", "setup", "entry", "stop", "t1", "t2", "side", "exit")}
    item["side"] = item.get("side") or "long"
    item["created"] = now_kst().strftime("%Y-%m-%d %H:%M:%S")
    item["fired"] = []
    price = p.get("price")
    if price is not None:
        for lv, _ in WATCH_LEVELS:
            if crossed(item, lv, float(price)):
                item["fired"].append({"level": lv, "price": float(price), "at": item["created"], "silent": True})
    return item


def check_watch(items: list[dict], prices: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """레벨을 처음 넘은 순간만 이벤트. 반환 (갱신된 items, 새 이벤트 [{ticker,name,level,label,price,target,text,tag,...}])."""
    events = []
    now = now_kst().strftime("%Y-%m-%d %H:%M:%S")
    for it in items:
        q = prices.get(it.get("ticker"))
        if not q:
            continue
        p = q["price"]
        done = {f.get("level") for f in it.get("fired") or []}
        for lv, label in WATCH_LEVELS:
            one_tgt = it.get("t2") == it.get("t1")                       # 목표 1개(전량 익절) 계획
            if lv in ("t1", "t2") and it.get("t1") is None:
                continue
            if lv in done or (lv == "t2" and one_tgt) or not crossed(it, lv, p):
                continue
            it.setdefault("fired", []).append({"level": lv, "price": p, "at": now})
            mk = it.get("market", "")
            side = "" if it.get("side", "long") == "long" else " (숏)"
            tgt = it.get(lv)
            if lv == "t1" and one_tgt:
                label = "목표가 도달"
            text = (f"🔔 {it.get('name') or it['ticker']}{side} — {label}\n현재 {_fmt(p, mk)} · 기준 {_fmt(tgt, mk)} · {it.get('setup', '')}")
            if lv == "t1":
                text += "\n→ 전량 익절" if one_tgt else "\n→ 절반 익절, 남은 물량 손절을 본전으로"
            elif lv == "stop":
                text += "\n→ 계획대로 손절 정리"
            elif lv == "entry":
                text += "\n→ 봉 마감 조건 확인 후 진입"
            events.append({"ticker": it["ticker"], "name": it.get("name"), "market": mk, "level": lv, "label": label,
                           "price": p, "target": tgt, "text": text, "tag": f"dt-{it['ticker']}-{lv}", "at": now})
    return items, events


def watch_state(item: dict, price: float | None) -> str:
    """감시 항목의 현재 단계 (표시용)."""
    done = {f.get("level") for f in item.get("fired") or []}
    if "stop" in done:
        return "⛔ 손절선 이탈"
    if "t2" in done:
        return "🏁 2차 목표 도달"
    if "sig" in done:
        return "✅ 매도 신호 — 정리"
    if "t1" in done:
        return "✅ 목표가 도달 — 전량 익절" if item.get("t2") == item.get("t1") else "✅ 1차 목표 도달 — 본전 손절"
    if "entry" in done:
        return "🟢 진입 구간"
    return "🟡 트리거 대기"


def restatus(p: dict, price: float | None) -> dict:
    """빠른 갱신(5초)용: 전체 재계산 없이 현재가만으로 상태 갱신 (봉 마감 확인은 다음 전체 스캔에서)."""
    if price is None or "entry" not in p:
        return p
    q = dict(p)
    q["price"] = price
    long = p.get("side", "long") == "long"
    a = p.get("atr5") or abs(p["entry"]) * 0.004
    beyond = (price - p["entry"]) if long else (p["entry"] - price)
    if (price <= p["stop"]) if long else (price >= p["stop"]):
        q["status"], q["cond"] = "void", "손절선 이탈 — 이 계획은 무효"
    elif p["status"] == "wait" and 0 <= beyond <= 0.5 * a:
        q["status"] = "go"
        q["cond"] = "트리거 가격 도달 (현재가 기준) — 봉 마감 조건 확인 후 진입 · " + p["cond"]
    elif p["status"] in ("go", "wait") and beyond > 0.5 * a:
        q["status"] = "run"
    return q


# ===========================================================================
# 11. 과거 재현(백테스트) 결과 연결 — data/dt_backtest.json (daytrade_track.backtest 로 생성)
# ===========================================================================

def setup_key(name: str | None) -> str:
    """'ORB 시가범위 돌파 (OR15)' → 'ORB 시가범위 돌파' (OR 길이 차이는 같은 셋업으로 묶음)."""
    return re.sub(r"\s*\(OR\d+\)", "", str(name or "")).strip()


@_keep(600)
def backtest_stats() -> dict:
    try:
        import json as _js
        from pathlib import Path as _P
        p = _P(__file__).resolve().parent.parent / "data" / "dt_backtest.json"
        return _js.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:  # noqa: BLE001
        return {}


def long_period(market: str) -> str:
    """성적표 재현 기간 글자 ('과거 2년' 등) — dt_backtest_long.json 의 그 시장 period."""
    return ((backtest_long().get("markets") or {}).get(market) or {}).get("period") or "과거 1년"


def backtest_long() -> dict:
    """긴 기간 재현 결과 (코인 1년 실제 1분봉 · 한국/미국 60일 5분봉 근사) — data/dt_backtest_long.json."""
    try:
        import json as _js
        from pathlib import Path as _P
        p = _P(__file__).resolve().parent.parent / "data" / "dt_backtest_long.json"
        return _js.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:  # noqa: BLE001
        return {}


def bt_line(market: str, setup: str | None) -> dict:
    """카드용 과거 성적 {"n","win","avg_r","days","flag","small","text"} 또는 {}."""
    bt = backtest_stats()
    m = ((bt.get("markets") or {}).get(market) or {})
    st_ = ((m.get("by_setup") or {}).get(setup_key(setup)) or {})
    a = st_.get("all") or {}
    if not a or not a.get("n"):
        return {}
    days = m.get("n_days")
    small = a["n"] < 30
    text = (f"이 셋업 과거 {days}거래일 재현: 승률 {a['win'] * 100:.0f}% · 평균 {a['avg_r']:+.2f}R · {a['n']}회"
            + (" (표본 적음)" if small else ""))
    return {**a, "days": days, "flag": bool(st_.get("flag")), "flag_reason": st_.get("flag_reason"), "small": small, "text": text}


def _apply_backtest(ev: dict):
    """과거 재현에서 기대값이 음수로 판정된 셋업은 경고 + 점수 감점 (in-sample 기준으로 정한 flag)."""
    try:
        b = bt_line(ev.get("market", ""), ev.get("setup"))
        if not b:
            return
        ev["bt"] = b
        if b.get("flag"):
            ev["score"] = max(0, ev["score"] - 15)
            ev["grade"] = "A" if ev["score"] >= 80 else "B" if ev["score"] >= 65 else "C" if ev["score"] >= 50 else "D"
            ev["reasons"] = ["⚠️ 과거 성과 부진 — 참고만"] + list(ev.get("reasons") or [])
    except Exception:  # noqa: BLE001
        pass

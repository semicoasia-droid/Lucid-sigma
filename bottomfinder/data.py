"""데이터 수집 계층. 모든 함수는 실패해도 예외 대신 None / 빈 DataFrame 을 돌려준다.

출처 (모두 무료, API 키 불필요)
- 가격·재무·애널리스트·내부자 : Yahoo Finance (yfinance)
- CNN Fear & Greed (+ 풋콜비율 등 하위지표) : production.dataviz.cnn.io
- 크립토 공포탐욕 : alternative.me
- 하이일드 스프레드, 장단기 금리차 : FRED (CSV)
- 슈퍼인베스터 13F 포트폴리오 : dataroma.com
- 업비트 BTC 원화가 (김치 프리미엄), 바이낸스/바이빗 펀딩비
"""
from __future__ import annotations

import functools
from pathlib import Path
import io
import re
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests
import requests.adapters
import yfinance as yf
from bs4 import BeautifulSoup

from .config import HTTP_HEADERS

# ---------------------------------------------------------------------------
# 간단 TTL 캐시 (Streamlit 밖에서 스캐너가 돌 때도 중복 호출 방지)
# ---------------------------------------------------------------------------

def _is_empty(v) -> bool:
    if v is None:
        return True
    try:
        if isinstance(v, (pd.DataFrame, pd.Series)):
            return v.empty
        if isinstance(v, (dict, list, tuple, str)):
            return len(v) == 0
    except Exception:
        return False
    return False


MEMO_MAX = 160   # 함수 하나가 기억하는 결과 수 (종목 · 봉마다 쌓여 메모리가 끝없이 늘지 않게)


def _memo_trim(store: dict, locks: dict | None = None, keep: int = MEMO_MAX) -> None:
    """만료된 것부터, 그래도 많으면 가장 오래 전에 받은 것부터 지운다. store 값은 (받은 시각, 값, ...) 꼴."""
    now = time.time()
    try:
        items = list(store.items())
        drop = [k for k, v in items if len(v) > 2 and now - v[0] >= v[2]]
        if len(items) - len(drop) > keep:
            rest = sorted((kv for kv in items if kv[0] not in set(drop)), key=lambda kv: kv[1][0])
            drop += [k for k, _ in rest[:len(rest) - keep * 3 // 4]]
        for k in drop:
            store.pop(k, None)
            if locks is not None:
                locks.pop(k, None)
    except Exception:  # noqa: BLE001
        pass


def ttl_cache(seconds: int):
    def deco(fn):
        store: dict = {}
        locks: dict = {}
        import threading
        guard = threading.Lock()

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            key = (args, tuple(sorted(kwargs.items())))
            hit = store.get(key)
            now = time.time()
            if hit and now - hit[0] < hit[2]:
                return hit[1]
            # 같은 값을 다른 곳(뒤에서 미리 받기 등)이 지금 받는 중이면 새로 받지 않고 그 결과를 기다림
            with guard:
                lk = locks.setdefault(key, threading.RLock())
            with lk:
                hit = store.get(key)
                now = time.time()
                if hit and now - hit[0] < hit[2]:
                    return hit[1]
                val = fn(*args, **kwargs)
                # 실패·빈 결과(일시적 차단 등)는 오래 붙잡지 않고 1분 뒤 다시 시도
                store[key] = (time.time(), val, min(seconds, 60) if _is_empty(val) else seconds)
            if len(store) > MEMO_MAX:
                with guard:
                    _memo_trim(store, locks)
            return val

        wrapper.cache_clear = store.clear  # type: ignore[attr-defined]
        return wrapper

    return deco


def _new_session() -> requests.Session:
    """같은 서버에 여러 번 요청할 때 연결(TLS)을 다시 맺지 않고 재사용 → 요청마다 0.3~1초 절약."""
    ss = requests.Session()
    ad = requests.adapters.HTTPAdapter(pool_connections=32, pool_maxsize=32, max_retries=0)
    ss.mount("https://", ad)
    ss.mount("http://", ad)
    return ss


_SESSION = _new_session()


def _get(url: str, timeout: int = 15, headers: dict | None = None, **kw) -> requests.Response | None:
    try:
        r = _SESSION.get(url, headers=HTTP_HEADERS if headers is None else headers, timeout=timeout, **kw)
        r.raise_for_status()
        return r
    except Exception as e:  # noqa: BLE001
        from . import errlog as EL
        from urllib.parse import urlsplit
        EL.note(f"인터넷 · {urlsplit(url).netloc}", e)
        return None


# ---------------------------------------------------------------------------
# 가격
# ---------------------------------------------------------------------------

_YF_CACHE_RESET = [False]


def _reset_yf_cache():
    """yfinance 의 로컬 캐시(sqlite)가 여러 프로세스 동시 사용으로 깨지면 새 폴더로 바꿔 계속 동작하게 한다."""
    if _YF_CACHE_RESET[0]:
        return
    _YF_CACHE_RESET[0] = True
    try:
        import tempfile
        d = Path(tempfile.gettempdir()) / f"lucid_yf_cache_{int(time.time())}"
        d.mkdir(parents=True, exist_ok=True)
        yf.set_tz_cache_location(str(d))
    except Exception:
        pass


def prefetch(pairs, workers: int = 10) -> None:
    """[(티커, 기간), …] 을 한꺼번에 병렬로 받아 캐시에 넣어 둔다 → 화면에서 하나씩 부를 때 바로 나옴."""
    from concurrent.futures import ThreadPoolExecutor

    def one(p):
        try:
            history(p[0], period=p[1])
        except Exception:  # noqa: BLE001
            pass
    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, dict.fromkeys(pairs)))


@ttl_cache(90)
def history(ticker: str, period: str = "5y", interval: str = "1d") -> pd.DataFrame:
    df = None
    for attempt in range(2):
        try:
            df = yf.Ticker(yh(ticker)).history(period=period, interval=interval, auto_adjust=False)
            break
        except Exception as e:  # noqa: BLE001
            if attempt == 0 and ("malformed" in str(e) or "database" in str(e).lower()):
                _reset_yf_cache()
                continue
            from . import errlog as EL
            EL.note("시세(야후)", e)
            return pd.DataFrame()
    if df is None or df.empty:
        from . import errlog as EL
        EL.note("시세(야후) · 빈 데이터", f"{period}/{interval} 데이터가 비어 있음 (상장폐지·잘못된 티커이거나 야후 연결 문제)", level="info")
        return pd.DataFrame()
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna(subset=["close"])
    df.index = pd.to_datetime(df.index).tz_localize(None)
    if interval == "1d":                                # 야후가 종가를 비워 보낸 날을 메움 (안 메우면 '어제'가 그저께가 됨)
        from . import daygap as DG
        df = DG.repair(ticker, df)
    return df


@ttl_cache(900)
def last_close(ticker: str) -> float | None:
    df = history(ticker, period="1mo")
    return float(df["close"].iloc[-1]) if not df.empty else None


# ---------------------------------------------------------------------------
# 기업 정보 / 재무
# ---------------------------------------------------------------------------

@ttl_cache(3600)
def info(ticker: str) -> dict:
    try:
        return yf.Ticker(ticker).info or {}
    except Exception:
        return {}


def _eps_live(ticker: str, period: str, s: pd.Series) -> pd.Series:
    """미국 종목: 야후 EPS 에 SEC 공식 보고서 · 실적 발표 속보의 더 새로운 기간 EPS 를 이어 붙인다 (fundamentals_live)."""
    if not ticker or any(ch in ticker for ch in ".^=") or ticker.endswith("-USD"):
        return s
    try:
        from . import fundamentals_live as FL
        base = pd.DataFrame({"eps": s.values, "date": s.index}) if len(s) else pd.DataFrame()
        df = FL.latest(ticker, period, base)
        if df is None or df.empty or "eps" not in df:
            return s
        out = pd.Series(df["eps"].values, index=pd.to_datetime(df["date"].values), dtype=float).dropna()
        return out.sort_index() if len(out) >= len(s) else s
    except Exception:  # noqa: BLE001
        return s


@ttl_cache(1800)
def annual_eps(ticker: str) -> pd.Series:
    """연간 희석 EPS (회계연도 말 기준). 최근 4~5년."""
    try:
        inc = yf.Ticker(ticker).income_stmt
    except Exception:
        return pd.Series(dtype=float)
    if inc is None or inc.empty:
        return pd.Series(dtype=float)
    for row in ("Diluted EPS", "Basic EPS"):
        if row in inc.index:
            s = inc.loc[row].dropna().astype(float)
            s.index = pd.to_datetime(s.index)
            return _eps_live(ticker, "annual", s.sort_index())
    # 일본·중국·홍콩 종목은 EPS 행이 없는 경우가 많다 → 순이익 ÷ 발행주식수, 재무통화가 거래통화와 다르면 환산
    for row in ("Net Income Common Stockholders", "Net Income"):
        if row in inc.index:
            inf = info(ticker)
            shares = safe_float(inf.get("sharesOutstanding"))
            if not shares:
                break
            fx = fx_rate(inf.get("financialCurrency"), inf.get("currency"))
            if fx is None:
                break
            s = inc.loc[row].dropna().astype(float) / shares * fx
            s.index = pd.to_datetime(s.index)
            return s.sort_index()
    return pd.Series(dtype=float)


@ttl_cache(3600 * 6)
def fx_rate(src: str | None, dst: str | None) -> float | None:
    """src 통화 1단위 = dst 통화 몇 단위. 같은 통화면 1."""
    if not src or not dst or src == dst:
        return 1.0
    for tk, inv in ((f"{src}{dst}=X", False), (f"{dst}{src}=X", True)):
        h = history(tk, period="1mo")
        if not h.empty:
            v = float(h["close"].iloc[-1])
            return 1 / v if inv else v
    return None


@ttl_cache(1800)
def quarterly_eps(ticker: str) -> pd.Series:
    try:
        inc = yf.Ticker(ticker).quarterly_income_stmt
    except Exception:
        inc = None
    if inc is None or inc.empty:
        return _eps_live(ticker, "quarter", pd.Series(dtype=float))
    for row in ("Diluted EPS", "Basic EPS"):
        if row in inc.index:
            s = inc.loc[row].dropna().astype(float)
            s.index = pd.to_datetime(s.index)
            return _eps_live(ticker, "quarter", s.sort_index())
    return _eps_live(ticker, "quarter", pd.Series(dtype=float))   # 야후 표에 EPS 행이 없을 때 (2026-12 확인) → SEC · 속보


@ttl_cache(3600)
def insider_purchases(ticker: str) -> pd.DataFrame:
    try:
        df = yf.Ticker(ticker).insider_purchases
        return df if df is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


@ttl_cache(3600)
def insider_transactions(ticker: str) -> pd.DataFrame:
    try:
        df = yf.Ticker(ticker).insider_transactions
        return df if df is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


# ---------------------------------------------------------------------------
# 시장 심리 / 매크로
# ---------------------------------------------------------------------------

@ttl_cache(1800)
def cnn_fear_greed() -> dict | None:
    """CNN Fear & Greed 지수 + 7개 하위지표 (풋콜비율, 시장폭, 정크본드 수요 등)."""
    start = (datetime.now(timezone.utc) - pd.Timedelta(days=400)).strftime("%Y-%m-%d")
    r = _get(f"https://production.dataviz.cnn.io/index/fearandgreed/graphdata/{start}")
    if r is None:
        return None
    try:
        return r.json()
    except Exception:
        return None


def cnn_history(js: dict | None) -> pd.Series:
    if not js:
        return pd.Series(dtype=float)
    pts = js.get("fear_and_greed_historical", {}).get("data", [])
    if not pts:
        return pd.Series(dtype=float)
    s = pd.Series({pd.to_datetime(p["x"], unit="ms"): p["y"] for p in pts}).sort_index()
    return s


def cnn_sub_series(js: dict | None, key: str) -> pd.Series:
    if not js or key not in js:
        return pd.Series(dtype=float)
    pts = js[key].get("data", [])
    return pd.Series({pd.to_datetime(p["x"], unit="ms"): p["y"] for p in pts}).sort_index()


@ttl_cache(1800)
def crypto_fear_greed(limit: int = 730) -> pd.Series:
    r = _get(f"https://api.alternative.me/fng/?limit={limit}")
    if r is None:
        return pd.Series(dtype=float)
    try:
        data = r.json()["data"]
        s = pd.Series({pd.to_datetime(int(d["timestamp"]), unit="s"): float(d["value"]) for d in data})
        return s.sort_index()
    except Exception:
        return pd.Series(dtype=float)


@ttl_cache(3600 * 6)
def fred(series_id: str) -> pd.Series:
    # FRED 는 브라우저 User-Agent 를 막는다 → 기본 UA 로 요청
    r = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}", timeout=30,
             headers={"User-Agent": "bottomfinder/1.0"})
    if r is None:
        return pd.Series(dtype=float)
    try:
        df = pd.read_csv(io.StringIO(r.text))
        df.columns = ["date", "value"]
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        return df.dropna().set_index("date")["value"]
    except Exception:
        return pd.Series(dtype=float)


# ---------------------------------------------------------------------------
# 크립토 전용
# ---------------------------------------------------------------------------

@ttl_cache(600)
def funding_rate(symbol: str = "BTCUSDT") -> pd.Series:
    """무기한 선물 펀딩비 (8시간 단위, 소수). 바이낸스 → 바이빗 → OKX 순으로 시도."""
    r = _get(f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={symbol}&limit=90")
    if r is not None:
        try:
            d = r.json()
            return pd.Series({pd.to_datetime(x["fundingTime"], unit="ms"): float(x["fundingRate"]) for x in d}).sort_index()
        except Exception:
            pass
    r = _get(f"https://api.bybit.com/v5/market/funding/history?category=linear&symbol={symbol}&limit=90")
    if r is not None:
        try:
            d = r.json()["result"]["list"]
            return pd.Series({pd.to_datetime(int(x["fundingRateTimestamp"]), unit="ms"): float(x["fundingRate"]) for x in d}).sort_index()
        except Exception:
            pass
    inst = symbol.replace("USDT", "-USDT-SWAP")
    r = _get(f"https://www.okx.com/api/v5/public/funding-rate-history?instId={inst}&limit=90")
    if r is not None:
        try:
            d = r.json()["data"]
            return pd.Series({pd.to_datetime(int(x["fundingTime"]), unit="ms"): float(x["realizedRate"] or x["fundingRate"]) for x in d}).sort_index()
        except Exception:
            pass
    return pd.Series(dtype=float)


@ttl_cache(300)
def upbit_price(market: str = "KRW-BTC") -> float | None:
    r = _get(f"https://api.upbit.com/v1/ticker?markets={market}")
    if r is None:
        return None
    try:
        return float(r.json()[0]["trade_price"])
    except Exception:
        return None


def kimchi_premium(coin: str = "BTC") -> float | None:
    krw = upbit_price(f"KRW-{coin}")
    usd = last_close(f"{coin}-USD")
    fx = last_close("KRW=X")
    if not (krw and usd and fx):
        return None
    return krw / (usd * fx) - 1.0


# ---------------------------------------------------------------------------
# 슈퍼인베스터 (Dataroma — 13F 기반, 분기 공시라 최대 45일 지연)
# ---------------------------------------------------------------------------

DATAROMA = "https://www.dataroma.com/m"


def _num(txt: str) -> float | None:
    txt = (txt or "").replace(",", "").replace("$", "").replace("%", "").strip()
    try:
        return float(txt)
    except ValueError:
        return None


@ttl_cache(3600 * 6)
def dataroma_managers() -> pd.DataFrame:
    r = _get(f"{DATAROMA}/managers.php")
    if r is None:
        return pd.DataFrame()
    soup = BeautifulSoup(r.text, "lxml")
    rows = []
    for a in soup.select("table#grid a[href*='holdings.php?m=']"):
        code = re.search(r"m=([^&]+)", a["href"]).group(1)
        name = a.get_text(" ", strip=True)
        if name:
            rows.append({"code": code, "name": name})
    return pd.DataFrame(rows).drop_duplicates("code")


@ttl_cache(3600 * 6)
def dataroma_holdings(manager_code: str) -> pd.DataFrame:
    r = _get(f"{DATAROMA}/holdings.php?m={manager_code}")
    if r is None:
        return pd.DataFrame()
    soup = BeautifulSoup(r.text, "lxml")
    table = soup.select_one("table#grid")
    if table is None:
        return pd.DataFrame()
    rows = []
    for tr in table.select("tbody tr"):
        tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(tds) < 9:
            continue
        stock = tds[1]
        m = re.match(r"([A-Z0-9.\-]+)\s*-\s*(.*)", stock)
        rows.append({
            "ticker": m.group(1) if m else stock,
            "name": m.group(2) if m else "",
            "pct_portfolio": _num(tds[2]),
            "activity": tds[3],
            "shares": _num(tds[4]),
            "reported_price": _num(tds[5]),
            "value": _num(tds[6]),
            "current_price": _num(tds[8]) if len(tds) > 8 else None,
            "chg_vs_reported": _num(tds[9]) if len(tds) > 9 else None,
            "low_52w": _num(tds[10]) if len(tds) > 10 else None,
            "high_52w": _num(tds[11]) if len(tds) > 11 else None,
        })
    return pd.DataFrame(rows)


@ttl_cache(3600 * 6)
def dataroma_stock(ticker: str) -> dict:
    """해당 종목을 보유한 슈퍼인베스터 목록과 최근 분기 매매 동향."""
    sym = ticker.replace("-", ".")
    r = _get(f"{DATAROMA}/stock.php?sym={sym}")
    out = {"holders": pd.DataFrame(), "n_holders": 0}
    if r is None:
        return out
    soup = BeautifulSoup(r.text, "lxml")
    table = soup.select_one("table#grid")
    if table is None:
        return out
    rows = []
    for tr in table.select("tbody tr"):
        tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(tds) < 6:
            continue
        # 열: ≡ | Portfolio Manager | % of portfolio | Recent activity | Shares | Value
        rows.append({
            "manager": tds[1],
            "pct_portfolio": _num(tds[2]),
            "activity": tds[3],
            "shares": _num(tds[4]),
            "value": _num(tds[5]),
        })
    df = pd.DataFrame(rows)
    out["holders"] = df
    out["n_holders"] = len(df)
    return out


@ttl_cache(3600 * 6)
def dataroma_grand_portfolio() -> pd.DataFrame:
    """슈퍼인베스터들이 가장 많이 보유한 종목 (보유 대가 수 순)."""
    r = _get(f"{DATAROMA}/g/portfolio.php")
    if r is None:
        return pd.DataFrame()
    soup = BeautifulSoup(r.text, "lxml")
    table = soup.select_one("table#grid")
    if table is None:
        return pd.DataFrame()
    rows = []
    for tr in table.select("tbody tr"):
        tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(tds) < 9:
            continue
        # 열: Symbol | Stock | % | Ownership count | Hold Price | Max % | Current | 52w Low | % Above Low | 52w High
        rows.append({
            "ticker": tds[0],
            "name": tds[1],
            "pct_all_portfolios": _num(tds[2]),
            "n_owners": _num(tds[3]),
            "hold_price": _num(tds[4]),
            "max_pct": _num(tds[5]),
            "current_price": _num(tds[6]),
            "low_52w": _num(tds[7]),
            "pct_above_low": _num(tds[8]),
            "high_52w": _num(tds[9]) if len(tds) > 9 else None,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# SEC Form 4 내부자 거래 (OpenInsider — 공시 후 수 분 내 반영, 13F 의 45일 지연 보완)
# ---------------------------------------------------------------------------

_OI_DOWN_UNTIL = [0.0]  # OpenInsider 가 느릴 때 10분간 건너뛰는 서킷브레이커


def _openinsider_table(url: str) -> pd.DataFrame:
    if time.time() < _OI_DOWN_UNTIL[0]:
        return pd.DataFrame()
    r = _get(url, timeout=4, headers={"User-Agent": "Mozilla/5.0"})   # 느리면 4초에 포기 (야후 자료로 대체)
    if r is None:
        _OI_DOWN_UNTIL[0] = time.time() + 1800
        return pd.DataFrame()
    soup = BeautifulSoup(r.text, "lxml")
    t = soup.select_one("table.tinytable")
    if t is None:
        return pd.DataFrame()
    hdr = [th.get_text(" ", strip=True).replace("\xa0", " ") for th in t.select("thead th")]
    rows = [[td.get_text(" ", strip=True) for td in tr.find_all("td")] for tr in t.select("tbody tr")]
    df = pd.DataFrame([r_ for r_ in rows if len(r_) == len(hdr)], columns=hdr)
    if df.empty:
        return df
    df = df.drop(columns=[c for c in ("X", "1d", "1w", "1m", "6m") if c in df.columns])
    for c in ("Price", "Qty", "Owned", "Value"):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c].str.replace(r"[$,+]", "", regex=True), errors="coerce")
    for c in ("Filing Date", "Trade Date"):
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


@ttl_cache(1800)
def openinsider(ticker: str, days: int = 365) -> pd.DataFrame:
    """해당 종목의 내부자 장내 매수(P)·매도(S) 내역. OpenInsider 실패 시 야후(SEC Form 4)로 대체."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as ex:   # OpenInsider 와 야후를 동시에 받아, OpenInsider 가 느리거나 막혀도 기다리지 않게
        f_oi = ex.submit(_openinsider_table, f"http://openinsider.com/screener?s={ticker}&fd={days}&xp=1&xs=1&cnt=200")
        f_yt = ex.submit(insider_transactions, ticker)
        df = f_oi.result()
        if not df.empty:
            df.attrs["source"] = "OpenInsider"
            return df
        yt = f_yt.result()
    if yt is None or yt.empty or "Text" not in yt.columns:
        return pd.DataFrame()
    txt = yt["Text"].fillna("")
    kind = np.where(txt.str.contains("Purchase", case=False), "P - Purchase",
                    np.where(txt.str.contains("Sale", case=False), "S - Sale", ""))
    out = pd.DataFrame({
        "Trade Date": pd.to_datetime(yt.get("Start Date"), errors="coerce"),
        "Insider Name": yt.get("Insider"), "Title": yt.get("Position"), "Trade Type": kind,
        "Qty": pd.to_numeric(yt.get("Shares"), errors="coerce"), "Value": pd.to_numeric(yt.get("Value"), errors="coerce"),
        "Text": txt,
    })
    out = out[out["Trade Type"] != ""]
    out = out[out["Trade Date"] >= pd.Timestamp.today() - pd.Timedelta(days=days)]
    out.attrs["source"] = "Yahoo (SEC Form 4)"
    return out.reset_index(drop=True)


@ttl_cache(1800)
def openinsider_cluster_buys() -> pd.DataFrame:
    """최근 여러 내부자가 동시에 자사주를 산 종목 (클러스터 매수)."""
    return _openinsider_table("http://openinsider.com/latest-cluster-buys")


@ttl_cache(1800)
def openinsider_top_buys() -> pd.DataFrame:
    """최근 1주일 금액 기준 상위 내부자 매수 (임원 직접 매수만)."""
    return _openinsider_table("http://openinsider.com/screener?fd=7&xp=1&vl=100&isofficer=1&iscob=1&isceo=1&ispres=1&iscfo=1&sortcol=12&cnt=100")


# ---------------------------------------------------------------------------
# 애널리스트 EPS 추정치 변화 (어닝 리비전)
# ---------------------------------------------------------------------------

@ttl_cache(3600)
def eps_trend(ticker: str) -> pd.DataFrame:
    try:
        df = yf.Ticker(ticker).eps_trend
        return df if df is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


@ttl_cache(3600)
def eps_revisions(ticker: str) -> pd.DataFrame:
    try:
        df = yf.Ticker(ticker).eps_revisions
        return df if df is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


@ttl_cache(1800)
def yahoo_news(ticker: str) -> list[dict]:
    try:
        out = []
        for n in (yf.Ticker(ticker).news or [])[:12]:
            c = n.get("content", n)
            out.append({"time": c.get("pubDate") or c.get("providerPublishTime"), "title": c.get("title"),
                        "source": (c.get("provider") or {}).get("displayName") if isinstance(c.get("provider"), dict) else c.get("publisher"),
                        "url": ((c.get("canonicalUrl") or {}).get("url") if isinstance(c.get("canonicalUrl"), dict) else c.get("link"))})
        return out
    except Exception:
        return []


@ttl_cache(60)
def intraday(ticker: str, interval: str = "60m", period: str = "60d") -> pd.DataFrame:
    return history.__wrapped__(ticker, period=period, interval=interval)  # type: ignore[attr-defined]


# 야후는 이름이 겹치는 코인에 번호를 붙인다: TON-USD 는 전혀 다른 코인(0.001달러)이고 진짜 톤코인은 2026-12 에 GRAM-USD 로 이름이 바뀜, SUI-USD 는 아예 없음.
# 앱 안에서는 늘 짧은 이름(TON-USD)을 쓰고, 야후에 물을 때만 바꾼다. (2026-12-24 코인게코 시세와 3% 안으로 맞는 것만 넣음)
COIN_YH = {
    "HYPE-USD": "HYPE32196-USD", "CC-USD": "CC37263-USD", "UNI-USD": "UNI7083-USD", "USDE-USD": "USDE29470-USD", "USDS-USD": "USDS33039-USD",
    "USDG-USD": "USDG33793-USD", "USDY-USD": "USDY29256-USD", "SUI-USD": "SUI20947-USD", "USD1-USD": "USD136148-USD", "TAO-USD": "TAO22974-USD",
    "U-USD": "U39120-USD", "USDF-USD": "USDF35721-USD", "PEPE-USD": "PEPE24478-USD", "VVV-USD": "VVV35509-USD", "M-USD": "M35491-USD",
    "RAIN-USD": "RAIN38341-USD", "MORPHO-USD": "MORPHO34104-USD", "SKY-USD": "SKY33038-USD", "ASTER-USD": "ASTER36341-USD",
    "PUMP-USD": "PUMP36507-USD", "ARB-USD": "ARB11841-USD", "JUP-USD": "JUP29210-USD", "PI-USD": "PI35697-USD", "PEARL-USD": "PEARL41876-USD",
    "LIT-USD": "LIT39125-USD", "BTW-USD": "BTW39158-USD", "TON-USD": "GRAM-USD", "POL-USD": "POL28321-USD", "MNT-USD": "MNT27075-USD",
    "APT-USD": "APT21794-USD", "STX-USD": "STX4847-USD", "WLFI-USD": "WLFI33251-USD", "TRUMP-USD": "TRUMP35336-USD", "AERO-USD": "AERO29270-USD",
    "IMX-USD": "IMX10603-USD", "PENGU-USD": "PENGU34466-USD", "STRK-USD": "STRK22691-USD", "GRT-USD": "GRT6719-USD", "S-USD": "S32684-USD",
}
_COIN_BACK = {v: k for k, v in COIN_YH.items() if any(c.isdigit() for c in v)}      # GRAM 은 스스로도 쓰는 이름이라 되돌리지 않음


def yh(ticker: str) -> str:
    """앱 종목 이름 → 야후에 물을 이름."""
    return COIN_YH.get(ticker, ticker)


def yh_back(sym: str, asked=()) -> str:
    """야후 이름 → 앱 종목 이름 (asked = 이번에 물은 종목들: 그중에 맞는 이름이 있으면 그 이름으로)."""
    return next((t for t in asked if yh(t) == sym), None) or _COIN_BACK.get(sym, sym)


def is_crypto(ticker: str) -> bool:
    t = ticker.upper()
    return t.endswith(("-USD", "-KRW"))                 # 정해 둔 24개만 코인으로 보던 것을 고침 (HYPE · TAO 등이 '미국 주식'으로 분석됨)


def is_us(ticker: str) -> bool:
    return "." not in ticker and not is_crypto(ticker) and not ticker.startswith("^")


ASIA = {"jp": "일본", "cn": "중국", "hk": "홍콩"}


def market_of(ticker: str) -> str:
    """us · kr · jp · cn · hk · crypto · other"""
    t = ticker.upper()
    if is_crypto(t):
        return "crypto"
    if t.endswith((".KS", ".KQ")):
        return "kr"
    if t.endswith(".T"):
        return "jp"
    if t.endswith((".SS", ".SZ")):
        return "cn"
    if t.endswith(".HK"):
        return "hk"
    return "us"


def safe_float(x) -> float | None:
    try:
        f = float(x)
        return None if np.isnan(f) or np.isinf(f) else f
    except (TypeError, ValueError):
        return None

"""🏆 시가총액 TOP 100 — 6개 시장(한국 · 미국 · 일본 · 중국 · 홍콩 · 코인)을 같은 화면 구성으로.

화면 구성
  시장 선택(+ 한국은 통합/코스피/코스닥) → 요약 카드 4개 → 보기 탭
    🗺 히트맵      : finviz 스타일 트리맵 (섹터 → 종목, 칸 크기 = 시총, 색 = 1일/1주/1개월/52주 고점대비/바닥 점수)
    🏆 순위표      : ☆ · 순위 · 로고 · 현재가 · 1일/1주/1개월 · 시가총액(현지 통화 또는 원화) · 52주 위치 · 바닥 점수 · 60일 추이
    📊 섹터 요약   : 섹터별 시총 비중 · 평균/중앙값 등락 · 상승/하락 수 · 최고/최저 종목
    🔥 오늘의 움직임 : 상승 TOP · 하락 TOP · 거래대금 TOP

데이터 (모두 캐시)
  순위·시세   : 미국/일본/중국/홍콩 = 야후 스크리너, 한국 = 네이버 증권, 코인 = CoinGecko        (5분)
  섹터        : 야후 섹터별 스크리너 + 빠진 종목은 야후 종목 정보, 한국 = 네이버 업종, 코인 = 내장 분류 (6~24시간)
  1주·1개월·52주·추이 : 야후 1년 일봉 묶음 다운로드                                          (30분)
  바닥 점수   : deepscan_results.json (바닥권 스캔 결과에 있는 종목만)

공개 함수
  render(live_quotes=None)   — live_quotes 는 app.py 호환용(현재 목록 자체가 실시간 시세라 쓰지 않음)
  dataset(market, kr_sub="통합") -> (DataFrame, 오류 메시지 | None)   — 화면 없이 데이터만 (점검용)
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf

from .. import common as C
from .. import data as D
from .. import deepscan as DS
from .. import marketcap as MC
from .. import ui as UI
from .. import watchlist as W

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

BG, BG2, BORDER, TEXT, MUTED = "#131722", "#0E1117", "#23283A", "#D1D4DC", "#8B90A0"
from .. import theme as _TH
UP, DOWN = _TH.UP, _TH.DOWN          # 한국식: 오름·수익 빨강, 내림·손실 파랑 (theme.py 한곳에서 관리)
TM_UP, TM_DN, TM_MID = "#E53935", "#1E63D6", "#2B2F3A"

MARKETS = {"한국": "kr", "미국": "us", "일본": "jp", "중국": "cn", "홍콩": "hk", "코인": "crypto"}
CUR = {"us": "USD", "kr": "KRW", "jp": "JPY", "cn": "CNY", "hk": "HKD", "crypto": "USD"}
YH = {  # 야후 스크리너: (region, 거래소, 최소 시총)
    "us": ("us", MC.US_EXCHANGES, 10_000_000_000),
    "jp": ("jp", {"JPX"}, 1_000_000_000),
    "cn": ("cn", {"SHH", "SHZ"}, 1_000_000_000),
    "hk": ("hk", {"HKG"}, 1_000_000_000),
}
SECTORS_KO = MC.SECTORS_KO
FX_FALLBACK = {"USD": 1400.0, "JPY": 9.3, "CNY": 195.0, "HKD": 180.0, "KRW": 1.0}
CUR_KO = {"USD": "달러", "KRW": "원", "JPY": "엔", "CNY": "위안", "HKD": "홍콩달러"}

# 색 기준: (열, 범위, 단위)
METRICS = {"1일 등락": ("chg", 3, "%"), "1주": ("chg1w", 8, "%"), "1개월": ("chg1m", 15, "%"),
           "52주 고점대비": ("dd52", 40, "%"), "바닥 점수": ("bottom", None, "점")}

# 코인 분류 (CoinGecko 카테고리는 코인마다 따로 불러야 해서 대표 코인만 내장)
_COIN_CAT = {
    "비트코인": "BTC BCH BSV",
    "스테이블코인": "USDT USDC DAI FDUSD TUSD USDE USDS PYUSD BUSD USDD USD1 FRAX RLUSD SUSDE BSC-USD USDTB USDX GHO USDF USDG BUIDL USYC",
    "래핑·스테이킹": "WBTC STETH WSTETH WETH WEETH CBBTC RETH METH LBTC SOLVBTC BTCB CLBTC JITOSOL MSOL BNSOL EZETH RSETH WBETH "
                     "CBETH SWETH OSETH LSETH TBTC JUPSOL BBSOL WBNB SAVAX KHYPE",
    "거래소 토큰": "BNB OKB LEO CRO GT KCS BGB HT WBT MX BEST",
    "레이어1": "ETH SOL XRP ADA AVAX TRX DOT TON SUI APT NEAR ICP HBAR XLM LTC ETC ATOM ALGO KAS SEI XMR VET EGLD XTZ EOS "
               "HYPE INJ S FTM KAIA IOTA NEO FLOW MINA BERA CORE XDC ZEC DASH ROSE CFX TIA PI XCN",
    "레이어2·확장": "POL MATIC ARB OP MNT IMX STX STRK ZK MERL",
    "DeFi": "UNI AAVE MKR SKY LDO ENA JUP CRV PENDLE RAY CAKE COMP SNX DYDX JTO MORPHO ETHFI AERO 1INCH SYRUP JST SUN",
    "밈코인": "DOGE SHIB PEPE BONK WIF FLOKI TRUMP FARTCOIN SPX PENGU BRETT POPCAT MOG",
    "AI·인프라": "LINK FET RENDER TAO GRT FIL AR THETA WLD VIRTUAL AKT QNT PYTH IP KAITO BTT",
    "RWA": "ONDO PLUME OM",
    "게임·메타버스": "SAND MANA AXS GALA APE",
}
COIN_CAT = {s: cat for cat, syms in _COIN_CAT.items() for s in syms.split()}


# ---------------------------------------------------------------------------
# 1. 데이터
# ---------------------------------------------------------------------------

def _num(x):
    try:
        v = float(str(x).replace(",", ""))
        return None if np.isnan(v) else v
    except (TypeError, ValueError):
        return None


@st.cache_data(ttl=300, show_spinner=False, max_entries=16)
def _yahoo_list(market: str, n: int = 100) -> pd.DataFrame:
    region, exchanges, floor = YH[market]
    q = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", region]),
                               yf.EquityQuery("gt", ["intradaymarketcap", floor])])
    r = yf.screen(q, sortField="intradaymarketcap", sortAsc=False, size=250)
    rows, seen = [], set()
    for x in r.get("quotes", []):
        nm = x.get("longName") or x.get("shortName") or x.get("symbol")
        if x.get("exchange") not in exchanges or nm in seen or not x.get("marketCap"):
            continue
        seen.add(nm)
        px, hi, lo = x.get("regularMarketPrice"), x.get("fiftyTwoWeekHigh"), x.get("fiftyTwoWeekLow")
        sym = x["symbol"].replace(".", "-") if market == "us" else x["symbol"]
        rows.append({"ticker": sym, "name": nm, "price": px, "chg": x.get("regularMarketChangePercent"),
                     "mcap": x.get("marketCap"), "value": (px or 0) * (x.get("regularMarketVolume") or 0) or None,
                     "hi52": hi, "lo52": lo, "fpe": x.get("forwardPE"), "exchange": x.get("fullExchangeName") or x.get("exchange"),
                     "logo": None})
        if len(rows) >= n:
            break
    return pd.DataFrame(rows)


def _naver_list(market: str, n: int = 100) -> list[dict]:
    r = D._get(f"https://m.stock.naver.com/api/stocks/marketValue/{market}?page=1&pageSize={n}", timeout=15)
    try:
        stocks = r.json().get("stocks", []) if r is not None else []
    except Exception:
        stocks = []
    out = []
    for s in stocks:
        tv = _num(s.get("accumulatedTradingValueRaw")) or ((_num(s.get("accumulatedTradingValue")) or 0) * 1e6)
        mv = _num(s.get("marketValueRaw")) or ((_num(s.get("marketValue")) or 0) * 1e8)
        out.append({"ticker": f"{s['itemCode']}.{'KQ' if market == 'KOSDAQ' else 'KS'}", "code": s["itemCode"],
                    "name": s.get("stockName"), "price": _num(s.get("closePrice")), "chg": _num(s.get("fluctuationsRatio")),
                    "mcap": mv or None, "value": tv or None, "exchange": "코스피" if market == "KOSPI" else "코스닥",
                    "logo": s.get("itemLogoPngUrl") or s.get("itemLogoUrl"), "etf": s.get("stockEndType") not in (None, "stock")})
    return out


@st.cache_data(ttl=300, show_spinner=False, max_entries=16)
def _kr_list() -> pd.DataFrame:
    """코스피 100 + 코스닥 100 (두 요청 동시에)."""
    with ThreadPoolExecutor(max_workers=2) as ex:
        a, b = ex.map(_naver_list, ["KOSPI", "KOSDAQ"])
    return pd.DataFrame(a + b)


@st.cache_data(ttl=300, show_spinner=False, max_entries=16)
def _crypto_list(n: int = 100) -> pd.DataFrame:
    r = D._get(f"https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page={n}&page=1"
               f"&sparkline=true&price_change_percentage=24h,7d,30d", timeout=20)
    try:
        data = r.json() if r is not None else []
        if not isinstance(data, list):
            data = []
    except Exception:
        data = []
    rows = []
    for x in data:
        sym = (x.get("symbol") or "").upper()
        spark = (x.get("sparkline_in_7d") or {}).get("price") or []
        rows.append({"ticker": f"{sym}-USD", "sym": sym, "name": x.get("name"), "price": x.get("current_price"),
                     "chg": x.get("price_change_percentage_24h"), "chg1w": x.get("price_change_percentage_7d_in_currency"),
                     "chg1m": x.get("price_change_percentage_30d_in_currency"), "mcap": x.get("market_cap"),
                     "value": x.get("total_volume"), "dd_ath": x.get("ath_change_percentage"), "logo": x.get("image"),
                     "spark7": spark[::4], "stable": sym.lower() in MC.STABLES, "exchange": "코인"})
    if not rows:  # CoinGecko 요청 제한 등 → 기존 모듈 캐시로 대체
        try:
            old = MC.crypto_top(n)
            if len(old):
                old = old.rename(columns={"chg7d": "chg1w", "spark": "spark7"})
                old["sym"] = old["ticker"].str.replace("-USD", "", regex=False)
                old["value"] = None
                return old.drop(columns=["rank"], errors="ignore")
        except Exception:
            pass
    return pd.DataFrame(rows)


# --- 섹터 메타데이터 -------------------------------------------------------------

_meta_lock = threading.Lock()
_meta: dict[str, tuple[float, str | None]] = {}   # 티커 → (시각, 섹터) — 순위가 조금 바뀌어도 새 종목만 조회
META_TTL = 24 * 3600


_META_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "sector_meta.json")
META_DISK_TTL = 30 * 24 * 3600   # 업종은 거의 안 바뀜 — 파일에 보관된 업종은 30일 동안 그대로 사용


def _meta_load():
    """앱이 새로 켜져도(서버 재시작) 업종을 처음부터 다시 조회하지 않도록 파일에서 읽어 둔다."""
    try:
        with open(_META_FILE, encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return
    now = time.time()
    with _meta_lock:
        for t, (ts, v) in raw.items():
            if v and now - ts < META_DISK_TTL:
                _meta.setdefault(t, (ts, v))


def _meta_save():
    try:
        with _meta_lock:
            snap = {t: [round(ts), v] for t, (ts, v) in _meta.items() if v}
        old = {}
        try:
            with open(_META_FILE, encoding="utf-8") as f:
                old = json.load(f)
        except Exception:
            pass
        old.update(snap)
        tmp = _META_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, _META_FILE)
    except Exception:
        pass


_meta_load()


def _meta_get(tickers: list[str]) -> tuple[dict, list]:
    now = time.time()
    with _meta_lock:
        # 섹터를 찾은 종목은 30일(파일 보관), 못 찾은 종목은 1시간 뒤 다시 조회
        hit = {t: _meta[t][1] for t in tickers if t in _meta and now - _meta[t][0] < (META_DISK_TTL if _meta[t][1] else 3600)}
    return hit, [t for t in tickers if t not in hit]


def _meta_put(d: dict):
    now = time.time()
    with _meta_lock:
        for t, v in d.items():
            _meta[t] = (now, v)
    if any(d.values()):
        _meta_save()


@st.cache_data(ttl=6 * 3600, show_spinner=False, max_entries=16)
def _yahoo_sector_screen(market: str) -> dict[str, str]:
    """섹터마다 스크리너를 한 번씩(11번 동시에) 돌려 {티커: 섹터} 를 만든다."""
    region, exchanges, floor = YH[market]

    def one(sector):
        q = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", region]), yf.EquityQuery("eq", ["sector", sector]),
                                   yf.EquityQuery("gt", ["intradaymarketcap", floor / 2])])
        for i in range(2):   # 요청 제한이면 한 번 더
            try:
                return sector, yf.screen(q, sortField="intradaymarketcap", sortAsc=False, size=250).get("quotes", [])
            except Exception:
                time.sleep(1.5 * (i + 1))
        return sector, None

    out, failed = {}, 0
    with ThreadPoolExecutor(max_workers=4) as ex:
        for sector, quotes in ex.map(one, list(SECTORS_KO)):
            if quotes is None:
                failed += 1
                continue
            for x in quotes:
                if x.get("exchange") in exchanges:
                    out[x["symbol"].replace(".", "-") if market == "us" else x["symbol"]] = SECTORS_KO[sector]
    if failed:   # 일부 섹터를 못 받았으면 캐시하지 않도록 예외 (받은 만큼은 _sector_partial 로 임시 사용)
        _sector_partial[market] = out
        raise RuntimeError(f"sector screen: {failed} failed")
    return out


_sector_partial: dict[str, dict] = {}


def _yahoo_info_sector(t: str) -> str | None:
    try:
        info = yf.Ticker(t.replace("-", ".") if "-" in t and not t.endswith("-USD") else D.yh(t)).info or {}
        s = info.get("sector")
        return SECTORS_KO.get(s, s) if s else None
    except Exception:
        return None


_ind_names: dict = {"t": 0.0, "map": {}}


def _naver_industries() -> dict[str, str]:
    """네이버 업종 번호 → 업종명 (약 80개, 24시간 보관)."""
    if _ind_names["map"] and time.time() - _ind_names["t"] < META_TTL:
        return _ind_names["map"]
    out: dict[str, str] = {}
    for page in range(1, 4):
        r = D._get(f"https://m.stock.naver.com/api/stocks/industry?page={page}&pageSize=100", timeout=15)
        try:
            groups = r.json().get("groups", []) if r is not None else []
        except Exception:
            groups = []
        out.update({str(g["no"]): g["name"] for g in groups if g.get("no") is not None})
        if len(groups) < 100:
            break
    if out:
        _ind_names.update(t=time.time(), map=out)
    return out or _ind_names["map"]


def _naver_industry_code(code: str) -> str | None:
    r = D._get(f"https://m.stock.naver.com/api/stock/{code}/integration", timeout=10)
    try:
        return str(r.json().get("industryCode") or "") or None if r is not None else None
    except Exception:
        return None


def _sector_meta(market: str, tickers: tuple) -> dict[str, str]:
    """{티커: 섹터(한글)}. 한국 = 네이버 업종, 나머지 = 야후 섹터. 느린 부분은 스레드로 병렬 조회.
    결과는 종목별로 _meta 에 보관(24시간) — 순위가 바뀌어도 새로 들어온 종목만 조회한다."""
    tickers = list(tickers)
    hit, miss = _meta_get(tickers)
    if market == "kr" and miss:
        names = _naver_industries()
        with ThreadPoolExecutor(max_workers=12) as ex:
            codes = list(ex.map(lambda t: _naver_industry_code(t.split(".")[0]), miss))
        new = {t: names.get(c) if c else None for t, c in zip(miss, codes)}
        if names:   # 업종명 목록을 못 받았으면 보관하지 않음 (다음에 다시 시도)
            _meta_put(new)
        hit.update(new)
    elif market in YH and miss:
        try:
            scr = _yahoo_sector_screen(market)
        except Exception:
            part = _sector_partial.get(market, {})   # 이번엔 받은 만큼만 쓰고 보관하지 않음 → 다음 갱신 때 다시
            return {t: (hit.get(t) or part.get(t) or "기타") for t in tickers}
        new = {t: scr[t] for t in miss if t in scr}
        rest = [t for t in miss if t not in new]
        if 0 < len(rest) <= 40:   # 스크리너에 없는 소수 종목만 개별 조회
            with ThreadPoolExecutor(max_workers=8) as ex:
                new.update(dict(zip(rest, ex.map(_yahoo_info_sector, rest))))
        _meta_put(new)
        hit.update(new)
    return {t: (v or "기타") for t, v in hit.items()}


# --- 가격 이력 · 환율 · 바닥 점수 ------------------------------------------------

# --- 쿠키·crumb 가 필요 없는 야후 spark 묶음 시세 (클라우드 서버에서도 열리는 경로) -------------------

_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
       "Accept": "application/json, text/plain, */*", "Referer": "https://finance.yahoo.com/"}


def _spark_chunk(symbols: list[str], rng: str) -> dict:
    js = None
    for host in ("query1", "query2"):
        try:
            r = requests.get(f"https://{host}.finance.yahoo.com/v7/finance/spark", headers=_UA, timeout=12,
                             params={"symbols": ",".join(map(D.yh, symbols)), "range": rng, "interval": "1d"})
            if r.status_code == 200:
                js = r.json()
                break
        except Exception:
            continue
    out = {}
    for res in ((js or {}).get("spark") or {}).get("result") or []:
        try:
            resp = res["response"][0]
            m = resp.get("meta") or {}
            off = int(m.get("gmtoffset") or 0)
            ts = resp.get("timestamp") or []
            cl = ((resp.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
            c = pd.Series(cl, index=pd.to_datetime([t + off for t in ts], unit="s"), dtype=float).dropna()
            c.index = c.index.normalize()
            c = c[~c.index.duplicated(keep="last")]
            px = m.get("regularMarketPrice")
            prev = None
            if len(c):
                rmt = pd.to_datetime(int(m.get("regularMarketTime") or 0) + off, unit="s").normalize()
                prev = float(c.iloc[-2]) if c.index[-1] == rmt and len(c) > 1 else float(c.iloc[-1])
            out[D.yh_back(res["symbol"], symbols)] = {"close": c, "price": px, "prev": prev, "hi52": m.get("fiftyTwoWeekHigh"),
                                  "lo52": m.get("fiftyTwoWeekLow"), "volume": m.get("regularMarketVolume"),
                                  "name": m.get("longName") or m.get("shortName")}
        except Exception:
            continue
    return out


def _spark(symbols: list[str], rng: str = "1y") -> dict:
    """{티커: {close(일봉 종가 Series), price, prev, hi52, lo52, volume, name}} — 20개씩 나눠 동시에."""
    chunks = [symbols[i:i + 20] for i in range(0, len(symbols), 20)]
    out: dict = {}
    if not chunks:
        return out
    with ThreadPoolExecutor(max_workers=min(8, len(chunks))) as ex:
        for part in ex.map(lambda c: _spark_chunk(c, rng), chunks):
            out.update(part)
    return out


SNAP_DIR = DS.ROOT / "data"
SNAP_EVERY = 6 * 3600
_snap_saved: dict[str, float] = {}


def _snap_path(market: str):
    return SNAP_DIR / f"mcap_snapshot_{market}.json"


def _save_snapshot(market: str, df: pd.DataFrame):
    """정상으로 받은 TOP 100(티커·이름·시총·가격·섹터)을 저장 — 야후 순위 서버가 막힌 환경의 대체 목록."""
    if time.time() - _snap_saved.get(market, 0) < SNAP_EVERY:
        return
    _snap_saved[market] = time.time()
    try:
        p = _snap_path(market)
        if p.exists() and time.time() - p.stat().st_mtime < SNAP_EVERY:
            return
        rows = [{"ticker": r["ticker"], "name": r["name"], "mcap": r["mcap"], "price": r["price"], "sector": r["sector"],
                 "exchange": r.get("exchange")} for r in df.to_dict("records") if r.get("mcap") and r.get("price")]
        SNAP_DIR.mkdir(exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"time": datetime.now().isoformat(timespec="seconds"), "market": market, "rows": rows},
                                  ensure_ascii=False), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass


def _file_candidates(market: str) -> dict[str, dict]:
    """저장된 파일의 후보 종목 {티커: {name, mcap, price, sector}} — 시총 스냅샷이 성장주 모멘텀 결과보다 우선."""
    srcs = []
    for path, kind in ((DS.ROOT / f"momentum_{market}.json", "mo"), (_snap_path(market), "snap")):
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            srcs.append((kind == "snap", str(d.get("time") or ""), d.get("rows") or []))
        except Exception:
            continue
    srcs.sort(key=lambda x: (x[0], x[1]))   # 뒤에 오는 것이 덮어씀
    out: dict[str, dict] = {}
    for _, _, rows in srcs:
        for r in rows:
            t, mc, px = r.get("ticker"), _num(r.get("mcap")), _num(r.get("price"))
            if not t or not mc or not px:
                continue
            sec = r.get("sector")
            out[t] = {"name": r.get("name") or t, "mcap": mc, "price": px,
                      "sector": SECTORS_KO.get(sec, sec) if sec else None, "exchange": r.get("exchange")}
    return out


@st.cache_data(ttl=60, show_spinner=False, max_entries=16)
def _fallback_list(market: str, n: int = 100) -> pd.DataFrame:
    """야후 스크리너가 막혔을 때: 저장된 시총 목록 + spark 실시간 시세. 시총 = 파일 시총 × (현재가 / 파일 가격) 근사."""
    cand = _file_candidates(market)
    if not cand:
        return pd.DataFrame()
    seen, pick = set(), []
    for t, r in sorted(cand.items(), key=lambda kv: -kv[1]["mcap"]):
        if r["name"] in seen:              # GOOGL/GOOG 같은 중복 클래스는 첫 번째만
            continue
        seen.add(r["name"])
        pick.append((t, r))
        if len(pick) >= int(n * 1.6):
            break
    sp = _spark([t for t, _ in pick], "1y")
    rows, now = [], time.time()
    for t, r in pick:
        q = sp.get(t) or {}
        px = q.get("price")
        ratio = px / r["price"] if px and r["price"] else 1.0
        prev = q.get("prev")
        rows.append({"ticker": t, "name": r["name"] or q.get("name"), "price": px or r["price"],
                     "chg": (px / prev - 1) * 100 if px and prev else None, "mcap": r["mcap"] * ratio,
                     "value": (px * q["volume"]) if px and q.get("volume") else None,
                     "hi52": q.get("hi52"), "lo52": q.get("lo52"), "fpe": None, "exchange": r.get("exchange"),
                     "logo": None, "sector0": r.get("sector")})
        c = q.get("close")
        if c is not None and len(c) >= 5:   # 1주·1개월·추이 계산용 이력으로 보관 (따로 내려받지 않게)
            with _hist_lock:
                _hist[t] = (now, pd.DataFrame({"Close": c, "High": c, "Low": c}))
    df = pd.DataFrame(rows).sort_values("mcap", ascending=False).head(n).reset_index(drop=True)
    df.attrs["live_n"] = int(sum(1 for t in df["ticker"] if t in sp))
    return df


_yh_down: dict[str, tuple[float, str]] = {}   # 시장 → (막힌 것을 확인한 시각, 오류) — 60초 동안은 곧장 대체 경로로
YH_RETRY = 60


_hist_lock = threading.Lock()
_hist: dict[str, tuple[float, object]] = {}   # 티커 → (시각, 1년 일봉 | None)
HIST_TTL = 1800


def _download_hist(tickers: list[str]) -> dict[str, pd.DataFrame]:
    try:
        raw = yf.download([D.yh(t) for t in tickers], period="1y", interval="1d", group_by="ticker", progress=False,
                          threads=True, auto_adjust=False)
    except Exception:
        return {}
    out = {}
    for t in tickers:
        try:
            df = raw[D.yh(t)] if isinstance(raw.columns, pd.MultiIndex) else raw
            df = df[["Close", "High", "Low"]].dropna(subset=["Close"])
            if len(df) >= 5:
                df.index = pd.to_datetime(df.index).tz_localize(None)
                out[t] = df.rename(columns=str.lower)
        except Exception:
            pass
    from .. import daygap as DG                         # 야후가 종가를 비워 보낸 날을 메움
    return {t: d.rename(columns=str.capitalize) for t, d in DG.repair_many(out).items()}


def _history(tickers: tuple) -> dict[str, pd.DataFrame]:
    """1년 일봉(종가·고가·저가). 종목별 30분 보관 — 순위가 바뀌어도 새로 들어온 종목만 한 번의 묶음 요청으로 받는다."""
    now = time.time()
    with _hist_lock:
        have = {t: _hist[t][1] for t in tickers if t in _hist and now - _hist[t][0] < HIST_TTL}
    miss = [t for t in tickers if t not in have]
    if miss:
        got = _download_hist(miss)
        rest = [t for t in miss if t not in got and not t.endswith("-USD")]
        if rest and len(got) < len(miss) * 0.5:   # 묶음 다운로드가 막혔으면 crumb 없는 spark 로
            for t, q in _spark(rest, "1y").items():
                c = q.get("close")
                if c is not None and len(c) >= 5:
                    got[t] = pd.DataFrame({"Close": c, "High": c, "Low": c})
        ok = len(got) >= len(miss) * 0.5      # 절반 이상 받았을 때만 '없음'도 보관 (요청 제한일 땐 다음에 다시)
        with _hist_lock:
            for t in miss:
                if t in got or ok:
                    _hist[t] = (now, got.get(t))
        have.update(got)
    return {t: v for t, v in have.items() if v is not None}


@st.cache_data(ttl=3600, show_spinner=False, max_entries=16)
def _fx() -> dict[str, float]:
    """1 단위 통화 → 원."""
    pairs = {"USD": "KRW=X", "JPY": "JPYKRW=X", "CNY": "CNYKRW=X", "HKD": "HKDKRW=X"}
    out = dict(FX_FALLBACK)
    try:
        raw = yf.download(list(pairs.values()), period="5d", interval="1d", progress=False, auto_adjust=False)["Close"]
        for c, p in pairs.items():
            s = raw[p].dropna() if p in raw else pd.Series(dtype=float)
            if len(s):
                out[c] = float(s.iloc[-1])
    except Exception:
        pass
    if all(out[c] == FX_FALLBACK[c] for c in pairs):   # 다운로드가 막혔으면 spark 로
        sp = _spark(list(pairs.values()), "5d")
        for c, p in pairs.items():
            if (sp.get(p) or {}).get("price"):
                out[c] = float(sp[p]["price"])
    return out


@st.cache_data(ttl=300, show_spinner=False, max_entries=4)
def _bottom_map(mtime: float) -> dict[str, float]:
    res = DS.load() or {}
    out = {}
    for r in res.get("rows", []):
        v = r.get("total") if r.get("total") is not None else r.get("tech_max5")
        if v is not None:
            out[r["ticker"]] = float(v)
    return out


def _ds_mtime() -> float:
    try:
        return DS.RESULT.stat().st_mtime
    except Exception:
        return 0.0


def _ref_close(c: pd.Series, days: int) -> float | None:
    """오늘로부터 days 일 전(또는 그 이전 가장 가까운 거래일) 종가."""
    if c is None or c.empty:
        return None
    cut = pd.Timestamp(datetime.now().date() - timedelta(days=days))
    s = c[c.index <= cut]
    return float(s.iloc[-1]) if len(s) else None


def _enrich(df: pd.DataFrame, hist: dict, crypto: bool = False) -> pd.DataFrame:
    chg1w, chg1m, hi52, lo52, spark = [], [], [], [], []
    for r in df.itertuples():
        h = hist.get(r.ticker)
        px = r.price
        if h is None or not px:
            chg1w.append(None), chg1m.append(None), hi52.append(None), lo52.append(None), spark.append(None)
            continue
        c = h["Close"]
        w, m = _ref_close(c, 7), _ref_close(c, 30)
        chg1w.append((px / w - 1) * 100 if w else None)
        chg1m.append((px / m - 1) * 100 if m else None)
        hi52.append(max(float(h["High"].max()), px))
        lo52.append(min(float(h["Low"].min()), px))
        spark.append([round(float(v), 6) for v in c.iloc[-60:]])
    df = df.copy()
    if not crypto:
        df["chg1w"], df["chg1m"] = chg1w, chg1m
    else:  # 코인은 CoinGecko 7일/30일이 더 정확 — 비어 있는 것만 채움
        df["chg1w"], df["chg1m"] = df["chg1w"].astype(float), df["chg1m"].astype(float)
        df["chg1w"] = df["chg1w"].where(df["chg1w"].notna(), pd.Series(chg1w, index=df.index, dtype=float))
        df["chg1m"] = df["chg1m"].where(df["chg1m"].notna(), pd.Series(chg1m, index=df.index, dtype=float))
    h52, l52 = pd.Series(hi52, index=df.index, dtype=float), pd.Series(lo52, index=df.index, dtype=float)
    if "hi52" in df:   # 스크리너 값 우선
        h52 = df["hi52"].astype(float).where(df["hi52"].notna(), h52)
        l52 = df["lo52"].astype(float).where(df["lo52"].notna(), l52)
    df["hi52"], df["lo52"] = h52, l52
    df["spark"] = spark
    if crypto:
        df["spark"] = [s if s else (s7 or None) for s, s7 in zip(df["spark"], df["spark7"])]
    px = df["price"].astype(float)
    df["dd52"] = (px / df["hi52"] - 1) * 100
    rng = df["hi52"] - df["lo52"]
    df["pos52"] = ((px - df["lo52"]) / rng * 100).where(rng > 0)
    return df


def _short(name: str) -> str:
    n = re.sub(r"[,.]?\s*(Incorporated|Inc\.?|Corporation|Corp\.?|Co\.?,?\s*Ltd\.?|Company|Limited|Ltd\.?|Holdings?|Group|"
               r"plc|PLC|N\.V\.|S\.A\.|AG|SE|Class [A-Z]|\(The\))\s*$", "", str(name or "")).strip()
    n = re.sub(r"[,.]?\s*(Co\.?,?\s*Ltd\.?|Inc\.?|Corporation|Limited|Holdings?)\s*$", "", n).strip()
    return n or str(name or "")


_last_good: dict[str, tuple[float, pd.DataFrame]] = {}   # 시장 → (시각, 마지막 정상 목록)


def dataset(market: str, kr_sub: str = "통합") -> tuple[pd.DataFrame, str | None]:
    """시장 하나의 TOP 100 표. 반환 (표, 오류 메시지)."""
    err, fallback = None, None
    try:
        if market in YH:
            try:
                if os.environ.get("LS_FORCE_MCAP_FALLBACK") == "1":
                    raise RuntimeError("forced fallback (LS_FORCE_MCAP_FALLBACK=1)")
                down = _yh_down.get(market)
                if down and time.time() - down[0] < YH_RETRY:
                    raise RuntimeError(down[1])
                df = _yahoo_list(market)
                if df is None or len(df) < 50:
                    raise RuntimeError(f"too few rows ({0 if df is None else len(df)})")
                _yh_down.pop(market, None)
            except Exception as e1:  # noqa: BLE001  1단계 실패 → 저장 목록 + spark 시세
                if market not in _yh_down or time.time() - _yh_down[market][0] >= YH_RETRY:
                    _yh_down[market] = (time.time(), f"{type(e1).__name__}: {e1}"[:200])
                df = _fallback_list(market)
                if not len(df):
                    raise RuntimeError(_yh_down[market][1])
                fallback = {"live_n": df.attrs.get("live_n", 0)}
        elif market == "kr":
            df = _kr_list()
        else:
            df = _crypto_list()
    except Exception as e:  # noqa: BLE001
        df = None
        err = ("야후 파이낸스 요청이 잠시 제한되었습니다 (1~2분 뒤 자동으로 다시 시도합니다)." if "RateLimit" in type(e).__name__
               else f"순위 데이터를 불러오지 못했습니다 ({type(e).__name__}).")
    if df is None or df.empty:
        old = _last_good.get(market)
        if old is None:
            return pd.DataFrame(), err or "순위 데이터를 불러오지 못했습니다. 데이터 제공처가 잠시 응답하지 않는 것 같습니다."
        df = old[1]   # 마지막으로 받은 목록으로 대신 보여 줌
        stale = old[0]
    else:
        _last_good[market] = (time.time(), df)
        stale = None
    if market == "kr":
        if kr_sub == "코스피":
            df = df[df["exchange"] == "코스피"]
        elif kr_sub == "코스닥":
            df = df[df["exchange"] == "코스닥"]
        df = df.sort_values("mcap", ascending=False).head(100)
    df = df.reset_index(drop=True)
    df.insert(0, "rank", range(1, len(df) + 1))
    tickers = tuple(df["ticker"])

    # 섹터 메타 · 1년 이력 동시에 (둘 다 캐시)
    def _meta():
        if market == "crypto":
            return {t: ("스테이블코인" if s else COIN_CAT.get(sym, "기타"))
                    for t, sym, s in zip(df["ticker"], df["sym"], df["stable"])}
        try:
            return _sector_meta(market, tickers)
        except Exception:
            return {}

    def _hist():
        try:
            hist_t = tuple(t for t, s in zip(df["ticker"], df.get("stable", [False] * len(df))) if not s)
            return _history(hist_t)
        except Exception:
            return {}

    def _meta_fb():   # 대체 경로: 야후 섹터 스크리너도 막혀 있으므로 보관된 섹터 + 파일의 섹터만
        return _meta_get(list(tickers))[0]

    with ThreadPoolExecutor(max_workers=2) as ex:
        f_meta, f_hist = ex.submit(_meta_fb if fallback else _meta), ex.submit(_hist)
        meta, hist = f_meta.result(), f_hist.result()

    s0 = list(df["sector0"]) if "sector0" in df else [None] * len(df)
    df["sector"] = [meta.get(t) if meta.get(t) and meta.get(t) != "기타" else (s or "기타")
                    for t, s in zip(df["ticker"], s0)]
    if market == "kr" and "etf" in df:
        df.loc[df["etf"].fillna(False).astype(bool), "sector"] = "ETF·기타"
    df = _enrich(df, hist, crypto=market == "crypto")
    bm = _bottom_map(_ds_mtime())
    df["bottom"] = df["ticker"].map(bm)
    cur = CUR[market]
    fx = _fx().get(cur, 1.0)
    df["mcap_krw"] = df["mcap"].astype(float) * fx
    df["value_krw"] = df["value"].astype(float) * fx if "value" in df else np.nan
    df["short"] = df["name"].map(_short)
    df["sym"] = df["sym"] if "sym" in df else df["ticker"]
    if "stable" not in df:
        df["stable"] = False
    df.attrs["stale"] = stale
    df.attrs["fallback"] = fallback
    if market in YH and not fallback and not stale:
        _save_snapshot(market, df)
    return df, None


# ---------------------------------------------------------------------------
# 2. 형식
# ---------------------------------------------------------------------------

def fmt_cap(v, cur: str, krw: bool = False) -> str:
    """시가총액·거래대금. krw=True 면 원화 금액(v 는 이미 원)."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "-"
    if krw or cur == "KRW":
        jo = v / 1e12
        return (f"{jo:,.1f}조원" if jo >= 1 else f"{v / 1e8:,.0f}억원") if krw else (f"{jo:,.1f}조" if jo >= 1 else f"{v / 1e8:,.0f}억")
    if cur == "USD":
        for unit, d in (("T", 1e12), ("B", 1e9), ("M", 1e6)):
            if v >= d:
                return f"${v / d:,.2f}{unit}"
        return f"${v:,.0f}"
    return MC.fmt_mcap(v, False, cur)


def _pct(v, d=2) -> str:
    return "-" if v is None or pd.isna(v) else f"{v:+.{d}f}%"


def _cc(v) -> str:
    return MUTED if v is None or pd.isna(v) or v == 0 else (UP if v > 0 else DOWN)


def _esc(s) -> str:
    return str(s if s is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


_CSS = f"""<style>
.mc-grid {{display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; margin:4px 0 12px;}}
.mc-card {{background:linear-gradient(160deg,#171B26 0%,{BG} 100%); border:1px solid {BORDER}; border-radius:14px; padding:12px 14px; min-width:0;}}
.mc-card .h {{font-size:12px; color:{MUTED}; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.mc-card .v {{font-size:22px; font-weight:800; color:#fff; line-height:1.25; margin-top:2px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.mc-card .s {{font-size:12px; color:{MUTED}; margin-top:2px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.mc-adbar {{height:6px; border-radius:3px; overflow:hidden; display:flex; margin-top:6px; background:#1E2230;}}
.mc-sec {{display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px;}}
.mc-sc {{background:{BG}; border:1px solid {BORDER}; border-radius:12px; padding:10px 12px; min-width:0;}}
.mc-sc .t {{display:flex; justify-content:space-between; gap:6px; font-weight:800; color:#fff; font-size:14px;}}
.mc-sc .t span:first-child {{overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}}
.mc-sc .w {{height:4px; border-radius:2px; background:#1E2230; margin:6px 0; overflow:hidden;}} .mc-sc .w i {{display:block; height:100%; background:#5C6BC0;}}
.mc-sc .r {{font-size:12px; color:{MUTED}; line-height:1.6; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.mc-sc b {{color:{TEXT}; font-weight:700;}}
.mc-live {{font-size:12px; color:{MUTED}; text-align:right;}}
@media (max-width: 900px) {{ .mc-grid, .mc-sec {{grid-template-columns:repeat(2,minmax(0,1fr));}} .mc-card .v {{font-size:20px;}} }}
</style>"""


# ---------------------------------------------------------------------------
# 3. 화면 조각
# ---------------------------------------------------------------------------

def _summary_cards(df: pd.DataFrame, cur: str, krw: bool):
    tot = df["mcap_krw"].sum() if krw else df["mcap"].sum()
    alt = fmt_cap(df["mcap_krw"].sum(), cur, True) if cur != "KRW" and not krw else ""
    chg = df["chg"].astype(float)
    up, dn = int((chg > 0).sum()), int((chg < 0).sum())
    flat = len(df) - up - dn
    avg = chg.mean()
    w = df["mcap"].astype(float).fillna(0)
    wavg = float(np.average(chg.fillna(0), weights=w)) if w.sum() > 0 else np.nan
    mv = df.loc[chg.abs().idxmax()] if chg.notna().any() else None
    upw = up / max(1, len(df)) * 100
    dnw = dn / max(1, len(df)) * 100
    cards = [
        f"<div class='mc-card'><div class='h'>TOP {len(df)} 시가총액 합계</div><div class='v'>{fmt_cap(tot, cur, krw)}</div>"
        f"<div class='s'>{('≈ ' + alt) if alt else CUR_KO.get(cur, '') + ' 기준'}</div></div>",
        f"<div class='mc-card'><div class='h'>상승 / 하락</div><div class='v'><span style='color:{UP}'>{up}</span>"
        f" <span style='color:{MUTED};font-size:16px'>/</span> <span style='color:{DOWN}'>{dn}</span></div>"
        f"<div class='mc-adbar'><i style='width:{upw:.0f}%;background:{UP}'></i><i style='width:{100 - upw - dnw:.0f}%;background:#3A3F50'></i>"
        f"<i style='width:{dnw:.0f}%;background:{DOWN}'></i></div><div class='s'>보합 {flat}</div></div>",
        f"<div class='mc-card'><div class='h'>평균 등락 (단순)</div><div class='v' style='color:{_cc(avg)}'>{_pct(avg)}</div>"
        f"<div class='s'>시총 가중 <span style='color:{_cc(wavg)}'>{_pct(wavg)}</span></div></div>",
    ]
    if mv is not None:
        cards.append(f"<div class='mc-card'><div class='h'>가장 크게 움직인 종목</div>"
                     f"<div class='v' style='color:{_cc(mv['chg'])}'>{_pct(mv['chg'], 1)}</div>"
                     f"<div class='s'>{_esc(mv['short'])} · {_esc(mv['sector'])}</div></div>")
    st.markdown(_CSS + "<div class='mc-grid'>" + "".join(cards) + "</div>", unsafe_allow_html=True)


def _tm_scale(metric: str, crypto: bool):
    col, rng, unit = METRICS[metric]
    if rng and crypto and metric != "52주 고점대비":
        rng *= 2
    if crypto and metric == "52주 고점대비":
        rng = 70
    if metric == "바닥 점수":
        return col, unit, [[0, "#263238"], [0.4, "#455A64"], [0.6, "#9E9D24"], [0.75, "#2E7D32"], [1, "#00E676"]], 0, 85, None
    if metric == "52주 고점대비":
        return col, unit, [[0, TM_DN], [0.5, TM_MID], [1, TM_UP]], -rng, 0, None
    return col, unit, [[0, TM_DN], [0.5, TM_MID], [1, TM_UP]], -rng, rng, 0


def _wavg(v: pd.Series, w: pd.Series) -> float:
    m = v.notna() & w.notna() & (w > 0)
    return float(np.average(v[m], weights=w[m])) if m.any() else np.nan


def _heatmap(df: pd.DataFrame, market: str, title: str, cur: str, krw: bool):
    c1, c2 = st.columns([3, 1.3])
    metric = c1.segmented_control("색 기준", list(METRICS), default="1일 등락", key="mc2_metric") or "1일 등락"
    size = c2.segmented_control("크기", ["작게", "보통", "크게"], default="보통", key="mc2_tmsize") or "보통"
    height = {"작게": 460, "보통": 640, "크게": 860}[size]
    col, unit, scale, cmin, cmax, cmid = _tm_scale(metric, market == "crypto")
    d = df[df["mcap"].notna() & (df["mcap"] > 0)].copy()
    if col not in d or d[col].notna().sum() == 0:
        st.info(f"이 시장은 아직 '{metric}' 값이 없습니다. 다른 색 기준을 골라 보세요."
                + (" (바닥 점수는 '바닥권 스캔'에 포함된 종목만 있습니다)" if metric == "바닥 점수" else ""))
        if metric != "1일 등락":
            col, unit, scale, cmin, cmax, cmid = _tm_scale("1일 등락", market == "crypto")
            metric = "1일 등락"
    raw = d[col].astype(float)
    d["v"] = raw.clip(cmin, cmax).fillna(0 if metric != "바닥 점수" else cmin)
    sec = d.groupby("sector", sort=False)["mcap"].sum().sort_values(ascending=False)
    secv = {s: _wavg(raw[d["sector"] == s].clip(cmin, cmax), d.loc[d["sector"] == s, "mcap"]) for s in sec.index}
    lab_col = "ticker" if market == "us" else "sym" if market == "crypto" else "short"
    mfmt = (lambda v: fmt_cap(v, cur, True)) if krw else (lambda v: fmt_cap(v, cur))
    mcol = "mcap_krw" if krw else "mcap"

    def lab(name, v):
        name = str(name)
        name = name if len(name) <= 14 else name[:13] + "…"
        if pd.isna(v):
            return f"<b>{_esc(name)}</b>"
        return f"<b>{_esc(name)}</b><br>{v:.0f}점" if metric == "바닥 점수" else f"<b>{_esc(name)}</b><br>{v:+.2f}%"

    ids = ["root"] + [f"s:{s}" for s in sec.index] + list(d["ticker"])
    labels = [title] + [f"{s}" for s in sec.index] + [lab(n, v) for n, v in zip(d[lab_col], raw)]
    parents = [""] + ["root"] * len(sec) + [f"s:{s}" for s in d["sector"]]
    values = [float(d["mcap"].sum())] + [float(x) for x in sec.values] + [float(x) for x in d["mcap"]]
    colors = [0] + [0 if np.isnan(secv[s]) else secv[s] for s in sec.index] + list(d["v"])
    custom = [["", title, "", "", "", ""]] + \
        [["", s, "", _pct(secv[s]) if metric != "바닥 점수" else "", mfmt(d.loc[d["sector"] == s, mcol].sum()),
          f"{int((d['sector'] == s).sum())}종목"] for s in sec.index] + \
        [[t, n, C.fmt(p), _pct(c), mfmt(m), s] for t, n, p, c, m, s in
         zip(d["ticker"], d["name"], d["price"], d["chg"], d[mcol], d["sector"])]
    fig = go.Figure(go.Treemap(
        ids=ids, labels=labels, parents=parents, values=values, branchvalues="total", customdata=custom, sort=True,
        marker=dict(colors=colors, colorscale=scale, cmin=cmin, cmax=cmax, cmid=cmid, line=dict(width=1, color=BG2),
                    showscale=True, colorbar=dict(thickness=8, len=0.55, title=dict(text=unit, side="right"),
                                                  tickfont=dict(color=MUTED, size=10))),
        textfont=dict(color="#FFFFFF", family="Pretendard, sans-serif"), textposition="middle center",
        hovertemplate="<b>%{customdata[1]}</b> %{customdata[0]}<br>현재가 %{customdata[2]} · 1일 %{customdata[3]}<br>"
                      "시가총액 %{customdata[4]} · %{customdata[5]}<extra></extra>",
        pathbar=dict(visible=True, thickness=22), tiling=dict(pad=1), root=dict(color=BG2)))
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=26, b=0), paper_bgcolor=BG2, uirevision=f"mc2_{market}",
                      font=dict(color=TEXT))
    st.caption("섹터 칸 클릭 = 확대 · 위쪽 경로 클릭 = 되돌아가기 · 종목 칸 클릭 = 상세 분석")
    r = UI.treemap(f"mc2_tm_{market}", fig.to_json(), height=height)
    if getattr(r, "open", None):
        t = r.open.split("|")[0]
        row = d[d["ticker"] == t]
        if len(row) and bool(row["stable"].iloc[0]):
            st.info(f"{row['name'].iloc[0]}은(는) 스테이블코인이라 상세 분석 대상이 아닙니다.")
        else:
            C.goto(t)


def _star_open(res, df: pd.DataFrame):
    if getattr(res, "star", None):
        t = res.star.split("|")[0]
        nm = next(iter(df.loc[df["ticker"] == t, "name"]), t)
        on = W.toggle(t, nm, want=W.want(res.star))
        st.toast(f"⭐ {nm} 관심종목 등록" if on else f"{nm} 관심종목 해제")
    if getattr(res, "open", None):
        t = res.open.split("|")[0]
        row = df[df["ticker"] == t]
        if len(row) and bool(row["stable"].iloc[0]):
            st.info(f"{row['name'].iloc[0]}은(는) 스테이블코인이라 바닥/고점 분석 대상이 아닙니다.")
        else:
            C.goto(t)


def _table(df: pd.DataFrame, market: str, cur: str, krw: bool):
    c1, c2, c3 = st.columns([2, 1.6, 0.8])
    q = c1.text_input("검색", key=f"mc2_q_{market}", placeholder="종목명 · 티커 검색", label_visibility="collapsed")
    secs = ["전체 섹터"] + list(df.groupby("sector")["mcap"].sum().sort_values(ascending=False).index)
    sec = c2.selectbox("섹터", secs, key=f"mc2_sec_{market}", label_visibility="collapsed")
    d = df
    if q:
        ql = q.strip().lower()
        d = d[d["name"].str.lower().str.contains(ql, regex=False, na=False)
              | d["ticker"].str.lower().str.contains(ql, regex=False, na=False)]
    if sec and sec != "전체 섹터":
        d = d[d["sector"] == sec]
    with c3:
        C.csv_button(d.drop(columns=[c for c in ("spark", "spark7", "logo") if c in d]), f"시가총액_{market}", key=f"mc2_csv_{market}")
    if d.empty:
        st.info("조건에 맞는 종목이 없습니다.")
        return
    wl = {t.upper() for t in W.tickers()}
    has_logo = "logo" in d and d["logo"].notna().any()
    cols = [{"k": "s", "l": "", "t": "star"}, {"k": "rank", "l": "#", "t": "num", "d": 0}]
    if has_logo:
        cols.append({"k": "logo", "l": "", "t": "logo"})
    cols += [{"k": "name", "l": "종목", "t": "name"}, {"k": "ticker", "l": "티커", "t": "tk"},
             {"k": "sector", "l": "섹터", "t": "text"},
             {"k": "price", "l": "현재가", "t": "price"}, {"k": "chg", "l": "1일", "t": "pct"},
             {"k": "chg1w", "l": "1주", "t": "pct", "d": 1}, {"k": "chg1m", "l": "1개월", "t": "pct", "d": 1},
             {"k": "mcap_s", "l": "시가총액" + (" (원)" if krw else ""), "t": "text", "a": "r", "sk": "mcap"},
             {"k": "pos52", "l": "52주 위치", "t": "num", "d": 0}, {"k": "dd52", "l": "52주 고점대비", "t": "pct", "d": 0}]
    if market == "crypto":
        cols.append({"k": "dd_ath", "l": "역대 고점대비", "t": "pct", "d": 0})
    cols += [{"k": "bottom", "l": "바닥 점수", "t": "score"}, {"k": "spark", "l": "추이 (60일)", "t": "spark"}]
    rows = []
    for r in d.to_dict("records"):
        r["mcap_s"] = fmt_cap(r.get("mcap_krw"), cur, True) if krw else fmt_cap(r.get("mcap"), cur)
        r["_t"], r["_star"] = r["ticker"], r["ticker"].upper() in wl
        rows.append({k: r.get(k) for k in [c["k"] for c in cols] + ["_t", "_star", "mcap"]})
    res = UI.stock_table(f"mc2_tbl_{market}", cols, rows, height=min(720, 60 + 38 * len(rows)),
                         hint="☆ = 관심종목 등록/해제 · 행 더블클릭 = 상세 분석 · 머리글 클릭 = 정렬 · 52주 위치 = 0(저점)~100(고점)")
    _star_open(res, df)


def _sector_summary(df: pd.DataFrame, cur: str, krw: bool):
    tot = df["mcap"].sum()
    rows = []
    for s, g in df.groupby("sector"):
        c = g["chg"].astype(float)
        best = g.loc[c.idxmax()] if c.notna().any() else None
        worst = g.loc[c.idxmin()] if c.notna().any() else None
        rows.append({"sector": s, "n": len(g), "mcap": g["mcap"].sum(), "mcap_krw": g["mcap_krw"].sum(),
                     "w": g["mcap"].sum() / tot * 100 if tot else 0,
                     "wchg": _wavg(c, g["mcap"].astype(float)), "avg": c.mean(), "med": c.median(),
                     "avg1m": g["chg1m"].astype(float).mean(), "up": int((c > 0).sum()), "dn": int((c < 0).sum()),
                     "best": best, "worst": worst})
    sm = pd.DataFrame(rows).sort_values("mcap", ascending=False)

    view = st.segmented_control("보기", ["카드", "막대그래프"], default="카드", key="mc2_secview") or "카드"
    if view == "막대그래프":
        metric = st.segmented_control("값", ["1일 (시총가중)", "1일 평균", "1일 중앙값", "1개월 평균", "시총 비중"],
                                      default="1일 (시총가중)", key="mc2_secbar") or "1일 (시총가중)"
        k = {"1일 (시총가중)": "wchg", "1일 평균": "avg", "1일 중앙값": "med", "1개월 평균": "avg1m", "시총 비중": "w"}[metric]
        b = sm.sort_values(k, ascending=True)
        vals = b[k].fillna(0)
        colors = ["#5C6BC0"] * len(b) if k == "w" else [UP if v > 0 else DOWN if v < 0 else MUTED for v in vals]
        fig = go.Figure(go.Bar(x=vals, y=b["sector"], orientation="h", marker_color=colors,
                               text=[f"{v:.1f}%" if k == "w" else f"{v:+.2f}%" for v in vals], textposition="outside",
                               customdata=np.stack([b["n"], b["up"], b["dn"]], axis=-1),
                               hovertemplate="<b>%{y}</b><br>%{text}<br>%{customdata[0]}종목 · 상승 %{customdata[1]} / "
                                             "하락 %{customdata[2]}<extra></extra>"))
        fig.update_layout(height=max(320, 30 * len(b) + 80), margin=dict(l=10, r=40, t=10, b=10), paper_bgcolor=BG2,
                          plot_bgcolor=BG2, font=dict(color=TEXT), showlegend=False,
                          xaxis=dict(gridcolor=BORDER, zerolinecolor="#3A3F50", ticksuffix="%"), yaxis=dict(gridcolor=BG2))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key="mc2_secbar_fig")
        return

    def nm(r):
        return _esc(r["short"])[:12] if r is not None else "-"

    html = []
    for r in sm.itertuples():
        cap = fmt_cap(r.mcap_krw, cur, True) if krw else fmt_cap(r.mcap, cur)
        html.append(
            f"<div class='mc-sc'><div class='t'><span>{_esc(r.sector)}</span><span style='color:{_cc(r.wchg)}'>{_pct(r.wchg)}</span></div>"
            f"<div class='w'><i style='width:{min(100, r.w):.1f}%'></i></div>"
            f"<div class='r'>비중 <b>{r.w:.1f}%</b> · {cap} · {r.n}종목</div>"
            f"<div class='r'>평균 <b style='color:{_cc(r.avg)}'>{_pct(r.avg)}</b> · 중앙값 <b style='color:{_cc(r.med)}'>{_pct(r.med)}</b>"
            f" · 1개월 <b style='color:{_cc(r.avg1m)}'>{_pct(r.avg1m, 1)}</b></div>"
            f"<div class='r'>상승 <b style='color:{UP}'>{r.up}</b> · 하락 <b style='color:{DOWN}'>{r.dn}</b></div>"
            f"<div class='r'>▲ {nm(r.best)} <b style='color:{_cc(r.best['chg'] if r.best is not None else None)}'>"
            f"{_pct(r.best['chg'] if r.best is not None else None, 1)}</b></div>"
            f"<div class='r'>▼ {nm(r.worst)} <b style='color:{_cc(r.worst['chg'] if r.worst is not None else None)}'>"
            f"{_pct(r.worst['chg'] if r.worst is not None else None, 1)}</b></div></div>")
    st.caption("제목 옆 숫자 = 시가총액 가중 1일 등락 · 막대 = 시총 비중")
    st.markdown(_CSS + "<div class='mc-sec'>" + "".join(html) + "</div>", unsafe_allow_html=True)


def _movers(df: pd.DataFrame, market: str, cur: str, krw: bool):
    n = st.segmented_control("개수", [5, 10, 20], default=10, key="mc2_mvn", format_func=lambda x: f"{x}개") or 10
    wl = {t.upper() for t in W.tickers()}
    d = df[~df["stable"].astype(bool)] if market == "crypto" else df
    vcol = "value_krw" if krw else "value"

    def rows_of(sub):
        out = []
        for r in sub.to_dict("records"):
            out.append({"_t": r["ticker"], "_star": r["ticker"].upper() in wl, "name": r["short"], "ticker": r["ticker"],
                        "chg": r["chg"], "price": r["price"], "val_s": fmt_cap(r.get(vcol), cur, krw), "val": r.get(vcol)})
        return out

    base = [{"k": "s", "l": "", "t": "star"}, {"k": "name", "l": "종목", "t": "name"}, {"k": "price", "l": "현재가", "t": "price"},
            {"k": "chg", "l": "1일", "t": "pct"}]
    lists = [("🔺 상승 TOP", d[d["chg"] > 0].nlargest(n, "chg"), base),
             ("🔻 하락 TOP", d[d["chg"] < 0].nsmallest(n, "chg"), base)]
    has_val = "value" in d and d["value"].notna().any()
    if has_val:
        lists.append(("💰 거래대금 TOP", d[d["value"].notna()].nlargest(n, "value"),
                      [base[0], base[1], {"k": "chg", "l": "1일", "t": "pct"},
                       {"k": "val_s", "l": "거래대금" + (" (원)" if krw else ""), "t": "text", "a": "r", "sk": "val"}]))
    cols = st.columns(len(lists))
    for i, (col, (title, sub, tcols)) in enumerate(zip(cols, lists)):
        with col:
            st.markdown(f"**{title}**")
            if sub.empty:
                st.caption("해당 종목이 없습니다.")
                continue
            res = UI.stock_table(f"mc2_mv_{market}_{i}", tcols, rows_of(sub), height=60 + 38 * len(sub))
            _star_open(res, df)
    if not has_val:
        st.caption("이 시장은 거래대금 데이터가 없어 상승/하락만 보여 줍니다.")
    st.caption("☆ = 관심종목 · 행 더블클릭 = 상세 분석 · 대상은 이 시장의 시가총액 TOP 100 안에서만입니다.")


# ---------------------------------------------------------------------------
# 4. 페이지
# ---------------------------------------------------------------------------

def _live_on() -> bool:
    return bool(st.session_state.get("live", True))


def _dataset_ok(market: str, kr_sub: str = "통합"):
    """dataset 과 같음 · 하나도 못 받았으면 None (실패를 기억하지 않게)."""
    df, err = dataset(market, kr_sub)
    return None if err or not len(df) else (df, None)


def render(live_quotes=None):  # noqa: ARG001  (app.py 호환용 인자)
    st.markdown("## :material/emoji_events: 시가총액 TOP 100")
    mk = st.segmented_control("시장", list(MARKETS), default="한국", key="mc2_market") or "한국"
    market = MARKETS[mk]
    kr_sub = "통합"
    c1, c2 = st.columns([2, 1])
    with c1:
        if market == "kr":
            kr_sub = st.pills("구분", ["통합", "코스피", "코스닥"], default="통합", key="mc2_krsub",
                              label_visibility="collapsed") or "통합"
    cur = CUR[market]
    krw = False
    if cur != "KRW":
        krw = c2.toggle("시가총액 원화로 보기", key="mc2_krw", help="최근 환율로 원화 환산 (1시간마다 갱신)")

    @st.fragment(run_every=60 if _live_on() else None)
    def _body():
        from .. import lazy as LZ
        got, pending = LZ.gather(f"mc|{market}|{kr_sub}", {"d": (f"mcap|{market}|{kr_sub}", lambda: _dataset_ok(market, kr_sub), 60, 1800)}, wait=1.0)
        if pending:       # 처음 한 번만 — 지난 결과가 있으면 그걸 바로 보여 주고 뒤에서 새로 받음
            st.info(f"{mk} 시가총액 순위를 받는 중이에요. 다 되면 저절로 보여요. (보통 10초 안)")
            return
        df, err = (got["d"][0].copy(), None) if got["d"] else dataset(market, kr_sub)
        if err:
            st.warning(f"⚠️ {mk}: {err} 잠시 후 다시 시도하거나 다른 시장을 먼저 보세요.")
            return
        title = {"us": "미국 시총 TOP 100", "kr": f"한국 {kr_sub if kr_sub != '통합' else '코스피+코스닥'} TOP 100",
                 "jp": "일본 시총 TOP 100", "cn": "중국 본토 시총 TOP 100", "hk": "홍콩 시총 TOP 100",
                 "crypto": "코인 시총 TOP 100"}[market]
        live = (f"<span class='live-dot'></span>LIVE · {datetime.now():%H:%M:%S} (1분마다)" if _live_on()
                else f"{datetime.now():%H:%M:%S} 기준 · 실시간 꺼짐")
        nsec = df["sector"].nunique()
        src = {"us": "야후", "jp": "야후", "cn": "야후", "hk": "야후", "kr": "네이버 증권 · 업종", "crypto": "CoinGecko"}[market]
        st.markdown(f"<div class='mc-live'>{live} · {src} · {nsec}개 {'분류' if market == 'crypto' else '섹터'}</div>",
                    unsafe_allow_html=True)
        if df.attrs.get("fallback"):
            st.caption(f"ℹ️ 야후 순위 서버 접속이 막혀 저장된 시가총액 목록 + 실시간 시세로 표시 · 시총은 근사값 "
                       f"(실시간 시세 {df.attrs['fallback'].get('live_n', 0)}/{len(df)}종목)")
        if df.attrs.get("stale"):
            st.info(f"지금은 새 순위를 받지 못해 {datetime.fromtimestamp(df.attrs['stale']):%H:%M} 에 받은 목록을 보여 줍니다. "
                    "잠시 후 자동으로 다시 시도합니다.")
        _summary_cards(df, cur, krw)

        tabs = st.tabs([":material/map: 히트맵", ":material/emoji_events: 순위표", ":material/bar_chart: 섹터 요약", ":material/local_fire_department: 오늘의 움직임"], key="mc2_view", on_change="rerun")
        views = [lambda: _heatmap(df, market, title, cur, krw), lambda: _table(df, market, cur, krw),
                 lambda: _sector_summary(df, cur, krw), lambda: _movers(df, market, cur, krw)]
        for tab, fn in zip(tabs, views):
            if getattr(tab, "open", True) is False:   # 선택된 탭만 계산 (on_change="rerun")
                continue
            with tab:
                try:
                    fn()
                except Exception as e:  # noqa: BLE001  화면 한 칸이 실패해도 나머지는 보이게
                    st.warning(f"이 보기를 그리는 중 문제가 생겼습니다 ({type(e).__name__}). 잠시 후 다시 시도해 주세요.")
    _body()
    st.caption("시가총액은 현지 통화 기준(원화 보기 = 최근 환율 환산). 1주·1개월·52주 값은 일봉 기준으로 30분마다 갱신, "
               "바닥 점수는 최근 '🔥 바닥권 스캔'에 포함된 종목만 표시됩니다. 투자 권유가 아닙니다.")

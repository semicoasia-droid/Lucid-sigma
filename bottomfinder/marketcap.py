"""시가총액 TOP 100 — 미국(야후 스크리너) · 한국(네이버, 코스피/코스닥) · 코인(CoinGecko)."""
from __future__ import annotations

import pandas as pd
import yfinance as yf

from . import data as D

US_EXCHANGES = {"NMS", "NYQ", "NGM", "NCM", "ASE", "PCX", "BTS", "NAS", "NYS"}
STABLES = {"usdt", "usdc", "dai", "fdusd", "tusd", "usde", "usds", "pyusd", "busd", "usdd", "usd1", "frax", "rlusd", "susde", "bsc-usd"}


@D.ttl_cache(55)
def us_top(n: int = 100) -> pd.DataFrame:
    try:
        q = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", "us"]),
                                   yf.EquityQuery("gt", ["intradaymarketcap", 10_000_000_000])])
        r = yf.screen(q, sortField="intradaymarketcap", sortAsc=False, size=250)
    except Exception:
        return pd.DataFrame()
    rows, seen = [], set()
    for x in r.get("quotes", []):
        nm = x.get("longName") or x.get("shortName") or x.get("symbol")
        # 장외(OTC) 해외주 제외, GOOGL/GOOG 같은 중복 클래스는 첫 번째만
        if x.get("exchange") not in US_EXCHANGES or nm in seen:
            continue
        seen.add(nm)
        lo, hi, px = x.get("fiftyTwoWeekLow"), x.get("fiftyTwoWeekHigh"), x.get("regularMarketPrice")
        rows.append({"ticker": x.get("symbol").replace(".", "-"), "name": nm, "price": px,
                     "chg": x.get("regularMarketChangePercent"), "mcap": x.get("marketCap"),
                     "pos52": (px - lo) / (hi - lo) * 100 if lo and hi and px and hi > lo else None,
                     "dd52": (px / hi - 1) * 100 if hi and px else None, "fpe": x.get("forwardPE"),
                     "exchange": x.get("fullExchangeName") or x.get("exchange"), "logo": None})
        if len(rows) >= n:
            break
    df = pd.DataFrame(rows)
    if len(df):
        df.insert(0, "rank", range(1, len(df) + 1))
    return df


@D.ttl_cache(55)
def kr_top(market: str = "KOSPI", n: int = 100) -> pd.DataFrame:
    rows = []
    r = D._get(f"https://m.stock.naver.com/api/stocks/marketValue/{market}?page=1&pageSize={n}", timeout=15)
    try:
        stocks = r.json().get("stocks", []) if r is not None else []
    except Exception:
        stocks = []
    for s in stocks:
        def num(k):
            try:
                return float(str(s.get(k)).replace(",", ""))
            except (TypeError, ValueError):
                return None
        rows.append({"ticker": f"{s['itemCode']}.{'KQ' if market == 'KOSDAQ' else 'KS'}", "name": s.get("stockName"),
                     "price": num("closePrice"), "chg": num("fluctuationsRatio"),
                     "mcap": (num("marketValue") or 0) * 1e8,  # 억원 → 원
                     "pos52": None, "dd52": None, "fpe": None, "exchange": market,
                     "logo": s.get("itemLogoPngUrl") or s.get("itemLogoUrl"), "etf": s.get("stockEndType") != "stock"})
    df = pd.DataFrame(rows)
    if len(df):
        df.insert(0, "rank", range(1, len(df) + 1))
    return df


@D.ttl_cache(55)
def crypto_top(n: int = 100) -> pd.DataFrame:
    r = D._get(f"https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page={n}&page=1"
               f"&sparkline=true&price_change_percentage=24h,7d", timeout=20)
    try:
        data = r.json() if r is not None else []
    except Exception:
        data = []
    rows = []
    for x in data:
        sym = (x.get("symbol") or "").upper()
        spark = (x.get("sparkline_in_7d") or {}).get("price") or []
        hi, px = x.get("ath"), x.get("current_price")
        rows.append({"rank": x.get("market_cap_rank"), "ticker": f"{sym}-USD", "name": x.get("name"), "price": px,
                     "chg": x.get("price_change_percentage_24h"), "chg7d": x.get("price_change_percentage_7d_in_currency"),
                     "mcap": x.get("market_cap"), "dd_ath": x.get("ath_change_percentage"),
                     "logo": x.get("image"), "spark": spark[::4], "stable": x.get("symbol", "").lower() in STABLES,
                     "exchange": "CRYPTO"})
    return pd.DataFrame(rows)


SECTORS_KO = {
    "Technology": "기술", "Financial Services": "금융", "Consumer Cyclical": "경기소비재", "Communication Services": "커뮤니케이션",
    "Healthcare": "헬스케어", "Industrials": "산업재", "Consumer Defensive": "필수소비재", "Energy": "에너지",
    "Utilities": "유틸리티", "Basic Materials": "소재", "Real Estate": "부동산",
}


@D.ttl_cache(120)
def us_top500_by_sector(n: int = 500) -> pd.DataFrame:
    """S&P500 이 아니라 '미국 상장사 시가총액 상위 500' 을 섹터별로. (finviz 섹터 지도용)"""
    from concurrent.futures import ThreadPoolExecutor

    def one(sector):
        try:
            q = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", "us"]), yf.EquityQuery("eq", ["sector", sector]),
                                       yf.EquityQuery("gt", ["intradaymarketcap", 2_000_000_000])])
            return sector, yf.screen(q, sortField="intradaymarketcap", sortAsc=False, size=250).get("quotes", [])
        except Exception:
            return sector, []

    rows, seen = [], set()
    with ThreadPoolExecutor(max_workers=6) as ex:
        for sector, quotes in ex.map(one, list(SECTORS_KO)):
            for x in quotes:
                nm = x.get("longName") or x.get("shortName") or x.get("symbol")
                if x.get("exchange") not in US_EXCHANGES or nm in seen or not x.get("marketCap"):
                    continue
                seen.add(nm)
                rows.append({"ticker": x["symbol"].replace(".", "-"), "name": nm, "sector": sector, "sector_ko": SECTORS_KO[sector],
                             "mcap": x.get("marketCap"), "price": x.get("regularMarketPrice"),
                             "chg": x.get("regularMarketChangePercent"), "chg52": x.get("fiftyTwoWeekChangePercent"),
                             "vs50": x.get("fiftyDayAverageChangePercent"), "vs200": x.get("twoHundredDayAverageChangePercent"),
                             "dd52": x.get("fiftyTwoWeekHighChangePercent"), "fpe": x.get("forwardPE")})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values("mcap", ascending=False).head(n).reset_index(drop=True)
    for c in ("vs50", "vs200", "dd52"):  # 야후는 이 값들을 비율(0.05)로 준다 → %
        if c in df and df[c].abs().max() < 5:
            df[c] = df[c] * 100
    df.insert(0, "rank", range(1, len(df) + 1))
    return df


ASIA_REGION = {"jp": ("jp", {"JPX"}, "JPY"), "cn": ("cn", {"SHH", "SHZ"}, "CNY"), "hk": ("hk", {"HKG"}, "HKD")}


@D.ttl_cache(55)
def asia_top(market: str, n: int = 100) -> pd.DataFrame:
    """일본(도쿄) · 중국 본토(상해·심천) · 홍콩 시총 순위. 시총은 현지 통화."""
    region, exchanges, _ = ASIA_REGION[market]
    try:
        q = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", region]),
                                   yf.EquityQuery("gt", ["intradaymarketcap", 1_000_000_000])])
        r = yf.screen(q, sortField="intradaymarketcap", sortAsc=False, size=250)
    except Exception:
        return pd.DataFrame()
    rows, seen = [], set()
    for x in r.get("quotes", []):
        nm = x.get("longName") or x.get("shortName") or x.get("symbol")
        if x.get("exchange") not in exchanges or nm in seen:
            continue
        seen.add(nm)
        lo, hi, px = x.get("fiftyTwoWeekLow"), x.get("fiftyTwoWeekHigh"), x.get("regularMarketPrice")
        rows.append({"ticker": x.get("symbol"), "name": nm, "price": px, "chg": x.get("regularMarketChangePercent"),
                     "mcap": x.get("marketCap"), "dd52": (px / hi - 1) * 100 if hi and px else None, "fpe": x.get("forwardPE"),
                     "exchange": x.get("fullExchangeName") or x.get("exchange"), "currency": x.get("currency"), "logo": None})
        if len(rows) >= n:
            break
    df = pd.DataFrame(rows)
    if len(df):
        df.insert(0, "rank", range(1, len(df) + 1))
    return df


_CUR_KO = {"JPY": "엔", "CNY": "위안", "HKD": "홍콩달러"}


def fmt_mcap(v: float | None, krw: bool = False, currency: str | None = None) -> str:
    if v is None or pd.isna(v):
        return "-"
    if currency in _CUR_KO:  # 아시아 현지 통화: 조/억 단위 + 통화명
        jo = v / 1e12
        return (f"{jo:,.1f}조" if jo >= 1 else f"{v / 1e8:,.0f}억") + _CUR_KO[currency]
    if krw:
        jo = v / 1e12
        return f"{jo:,.1f}조" if jo >= 1 else f"{v / 1e8:,.0f}억"
    for unit, d in (("T", 1e12), ("B", 1e9), ("M", 1e6)):
        if v >= d:
            return f"${v / d:,.2f}{unit}"
    return f"${v:,.0f}"

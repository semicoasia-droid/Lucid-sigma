"""🧾 실적·재무 탭 — 종목 분석 화면의 탭 본문.

render(a)          : a = scoring.Analysis
next_earnings(tk)  : {"date": "YYYY-MM-DD", "days": int, "eps_est": float|None} 또는 None  (실적 D-N 배지·알림용)

데이터
  - 한국(.KS/.KQ) : korea.finance(네이버 재무, 억원 단위·컨센서스 열 'E'), korea.key_stats(PER·PBR·동종업종)
  - 그 밖의 주식   : yfinance (quarterly_income_stmt, income_stmt, cashflow, earnings_dates, calendar, info)
  - 코인           : 재무 데이터 없음
모든 섹션은 try/except 로 감싸서 실패하면 "데이터 없음"만 표시한다.
"""
from __future__ import annotations

import datetime as dt
import time
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf
from plotly.subplots import make_subplots

from .. import data as D
from .. import korea as K
from ..common import DOWN, UP, card, csv_button, disclaimer, fmt, fmt_px

NA = "데이터 없음"
MUTED = "#8B90A0"
EST_UP, EST_DOWN = "rgba(239,83,80,0.40)", "rgba(91,156,255,0.40)"
MARKET_TZ = {"us": ("America/New_York", 16.0), "kr": ("Asia/Seoul", 15.5), "jp": ("Asia/Tokyo", 15.5),
             "cn": ("Asia/Shanghai", 15.0), "hk": ("Asia/Hong_Kong", 16.0)}
METRICS = [("revenue", "매출"), ("op", "영업이익"), ("net", "순이익"), ("eps", "EPS")]

# 미국 업종 → 대표 종목 (yfinance info 'industryKey'). 없으면 yf.Industry 상위 기업으로 대체.
PEERS_US = {
    "consumer-electronics": ["AAPL", "SONY", "DELL", "HPQ", "GRMN", "LOGI", "SONO"],
    "semiconductors": ["NVDA", "AVGO", "AMD", "QCOM", "INTC", "TXN", "MU", "ADI", "MRVL"],
    "semiconductor-equipment-materials": ["ASML", "AMAT", "LRCX", "KLAC", "TER", "ENTG"],
    "software-infrastructure": ["MSFT", "ORCL", "PANW", "CRWD", "SNOW", "NET", "PLTR"],
    "software-application": ["CRM", "ADBE", "INTU", "NOW", "SAP", "WDAY", "UBER"],
    "internet-content-information": ["GOOGL", "META", "RDDT", "PINS", "SNAP", "BIDU"],
    "internet-retail": ["AMZN", "BABA", "PDD", "JD", "MELI", "EBAY", "CPNG"],
    "auto-manufacturers": ["TSLA", "TM", "GM", "F", "STLA", "HMC", "RIVN"],
    "banks-diversified": ["JPM", "BAC", "WFC", "C", "HSBC", "MUFG"],
    "drug-manufacturers-general": ["LLY", "JNJ", "ABBV", "MRK", "PFE", "NVO", "AZN", "BMY"],
    "oil-gas-integrated": ["XOM", "CVX", "SHEL", "TTE", "BP"],
    "discount-stores": ["WMT", "COST", "TGT", "DG", "DLTR"],
    "credit-services": ["V", "MA", "AXP", "PYPL", "COF"],
    "entertainment": ["NFLX", "DIS", "WBD", "SPOT", "ROKU"],
}
# 일본 업종 → 대표 종목
PEERS_JP = {
    "auto-manufacturers": ["7203.T", "7267.T", "7201.T", "7270.T", "7269.T", "7261.T"],
    "consumer-electronics": ["6758.T", "6752.T", "6753.T", "6971.T"],
    "semiconductor-equipment-materials": ["8035.T", "6857.T", "6920.T", "7735.T", "4063.T"],
    "banks-diversified": ["8306.T", "8316.T", "8411.T"],
    "banks-regional": ["8306.T", "8316.T", "8411.T"],
}


# ---------------------------------------------------------------------------
# 공용 도우미
# ---------------------------------------------------------------------------

def _f(x) -> float | None:
    return D.safe_float(x)


def _na(msg: str = NA):
    st.markdown(f"<div style='color:{MUTED};padding:6px 0'>{msg}</div>", unsafe_allow_html=True)


def _section(title: str):
    st.markdown(f"#### {title}")


def _is_kr(ticker: str) -> bool:
    return ticker.upper().endswith((".KS", ".KQ"))


def _pct(x, d=1, sign=True) -> str:
    x = _f(x)
    if x is None:
        return "-"
    return f"{x * 100:+.{d}f}%" if sign else f"{x * 100:.{d}f}%"


def _big(x, cur: str = "") -> str:
    """큰 금액을 조/억(원) 또는 T/B/M 으로."""
    x = _f(x)
    if x is None:
        return "-"
    a, s = abs(x), "-" if x < 0 else ""
    if cur == "KRW":
        if a >= 1e12:
            return f"{s}{a / 1e12:,.1f}조"
        if a >= 1e8:
            return f"{s}{a / 1e8:,.0f}억"
        return f"{s}{a:,.0f}"
    if a >= 1e12:
        return f"{s}{a / 1e12:,.2f}T"
    if a >= 1e9:
        return f"{s}{a / 1e9:,.2f}B"
    if a >= 1e6:
        return f"{s}{a / 1e6:,.1f}M"
    return f"{s}{a:,.0f}"


def _yoy(df: pd.DataFrame, col: str) -> pd.Series:
    """같은 열의 1년 전(±25일) 값 대비 증가율. 기준 값이 음수면 계산하지 않는다."""
    out = pd.Series(np.nan, index=df.index, dtype=float)
    if col not in df or "date" not in df:
        return out
    dates = pd.to_datetime(df["date"])
    for i, d in zip(df.index, dates):
        prev = df[(dates - (d - pd.DateOffset(years=1))).abs() <= pd.Timedelta(days=25)]
        if prev.empty:
            continue
        p, c = _f(prev[col].iloc[0]), _f(df.at[i, col])
        if p and c is not None and p > 0:
            out[i] = c / p - 1
    return out


# ---------------------------------------------------------------------------
# 손익 데이터 (표준 형식: 행=기간, 열=date·revenue·gross·op·net·eps·est)
# ---------------------------------------------------------------------------

def _row(inc: pd.DataFrame, names) -> pd.Series | None:
    for n in names:
        if n in inc.index:
            s = pd.to_numeric(inc.loc[n], errors="coerce")
            if s.notna().any():
                return s
    return None


@st.cache_data(ttl=3600, show_spinner=False, max_entries=32)
def _yf_income(ticker: str, period: str) -> pd.DataFrame:
    try:
        t = yf.Ticker(ticker)
        inc = t.quarterly_income_stmt if period == "quarter" else t.income_stmt
    except Exception:
        return pd.DataFrame()
    if inc is None or inc.empty:
        return pd.DataFrame()
    cols = {
        "revenue": _row(inc, ["Total Revenue", "Operating Revenue"]),
        "gross": _row(inc, ["Gross Profit"]),
        "op": _row(inc, ["Operating Income", "Total Operating Income As Reported", "EBIT"]),
        "net": _row(inc, ["Net Income Common Stockholders", "Net Income"]),
        "eps": _row(inc, ["Diluted EPS", "Basic EPS"]),
    }
    df = pd.DataFrame({k: v for k, v in cols.items() if v is not None})
    if df.empty:
        return df
    if "eps" not in df and "net" in df:            # 일본·홍콩 등: 순이익 ÷ 주식수 (재무통화→거래통화 환산)
        inf = D.info(ticker)
        sh = _f(inf.get("sharesOutstanding"))
        fx = D.fx_rate(inf.get("financialCurrency"), inf.get("currency"))
        if sh and fx:
            df["eps"] = df["net"] / sh * fx
    df.index = pd.to_datetime(df.index)
    df = df.sort_index()
    df = df.dropna(how="all")
    df["date"] = df.index
    fmt_lbl = (lambda d: f"{d.year}.{d.month:02d}")
    df.index = [fmt_lbl(d) for d in df.index]
    df["est"] = False
    return df


@st.cache_data(ttl=3600, show_spinner=False, max_entries=32)
def _kr_income(code: str, period: str) -> pd.DataFrame:
    try:
        f = K.finance(code, "quarter" if period == "quarter" else "annual")
    except Exception:
        return pd.DataFrame()
    if f is None or f.empty:
        return pd.DataFrame()

    def g(*names):
        for n in names:
            if n in f.index and f.loc[n].notna().any():
                return pd.to_numeric(f.loc[n], errors="coerce")
        return None

    m = {"revenue": g("매출액"), "op": g("영업이익"), "net": g("지배주주순이익", "당기순이익"), "eps": g("EPS")}
    df = pd.DataFrame({k: v for k, v in m.items() if v is not None})
    if df.empty:
        return df
    for k in ("revenue", "op", "net"):              # 네이버 단위: 억원 → 원
        if k in df:
            df[k] = df[k] * 1e8
    df["est"] = [str(c).endswith("E") for c in df.index]
    dates = []
    for c in df.index:
        try:
            y, mo = str(c).rstrip("E").split(".")[:2]
            dates.append(pd.Timestamp(int(y), int(mo), 1) + pd.offsets.MonthEnd(0))
        except Exception:
            dates.append(pd.NaT)
    df["date"] = dates
    df = df[df["date"].notna()]
    return df


@st.cache_data(ttl=900, show_spinner=False, max_entries=32)
def _us_income_live(ticker: str, period: str) -> pd.DataFrame:
    """미국 종목: 야후 재무제표 + SEC 공식 보고서 + 실적 발표 속보 (15분마다 다시 확인)."""
    from .. import fundamentals_live as FL
    base = _yf_income(ticker, period)
    try:
        return FL.latest(ticker, period, base)
    except Exception as e:  # noqa: BLE001
        __import__("bottomfinder.errlog", fromlist=["note"]).note("실적 최신화(SEC·속보)", e)
        return base


def income(ticker: str, period: str) -> tuple[pd.DataFrame, str]:
    """(표준 손익표, 통화). period = 'quarter' | 'annual'."""
    if _is_kr(ticker):
        return _kr_income(K.code_of(ticker), period), "KRW"
    inf = D.info(ticker)
    cur = inf.get("financialCurrency") or inf.get("currency") or ""
    if cur == "USD" and "." not in ticker:
        return _us_income_live(ticker, period), cur
    return _yf_income(ticker, period), cur


# ---------------------------------------------------------------------------
# 실적 발표일 · 서프라이즈
# ---------------------------------------------------------------------------

_NQ_DOWN = [0.0]      # 나스닥 서버가 응답이 없던 시각 — 10분 동안은 묻지 않음 (종목마다 12초씩 기다리지 않게)


def _yahoo_earnings_dates(tickers) -> dict:
    """{ticker: {date, eps_est, when, guess}} — 야후에 한 번에 물어봄. 날짜는 그 나라(거래소) 기준."""
    out = {}
    tks = [t for t in dict.fromkeys(tickers) if D.market_of(t) != "crypto"]
    for i in range(0, len(tks), 50):
        try:
            from yfinance.data import YfData
            js = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(tks[i:i + 50])}, timeout=10)
            for q in (js.get("quoteResponse") or {}).get("result") or []:
                z = ZoneInfo(q.get("exchangeTimezoneName") or "UTC")
                ds = sorted({dt.datetime.fromtimestamp(q[k], z) for k in ("earningsTimestamp", "earningsTimestampStart") if q.get(k)})
                fut = [d for d in ds if d.date() >= dt.datetime.now(z).date()]
                if fut:
                    us = D.market_of(q["symbol"]) == "us"
                    out[q["symbol"]] = {"date": fut[0].date().isoformat(), "eps_est": None, "guess": bool(q.get("isEarningsDateEstimate")),
                                        "when": "" if not us else "after" if fut[0].hour >= 16 else "before" if 6 <= fut[0].hour < 10 else ""}
        except Exception:  # noqa: BLE001
            continue
    return out


def _nasdaq_earnings(ticker: str) -> dict | None:
    """나스닥(Zacks) 실적 예정일 — 미국 종목용. 클라우드에서도 잘 막히지 않는다."""
    import re
    sym = ticker.upper().replace("-", ".")
    if time.time() - _NQ_DOWN[0] < 600:
        return None
    try:
        r = D._SESSION.get(f"https://api.nasdaq.com/api/analyst/{sym}/earnings-date",  # noqa: SLF001
                           headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, timeout=5)
        txt = ((r.json() or {}).get("data") or {}).get("reportText") or ""
    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
        _NQ_DOWN[0] = time.time()
        return None
    except Exception:
        return None
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", txt)
    if not m:
        return None
    try:
        d = dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    except ValueError:
        return None
    if d < dt.date.today():
        return None
    low = txt.lower()
    when = "after" if "after market close" in low else "before" if "before market open" in low else ""
    e = re.search(r"forecast for the quarter is \$(-?\d+(?:\.\d+)?)", txt)
    return {"date": d.isoformat(), "eps_est": float(e.group(1)) if e else None, "when": when,
            "guess": ("estimated" in low or "algorithm" in low)}


def _next_earnings_raw(ticker: str) -> dict | None:
    """캐시 없는 원본 (스레드에서 써도 안전). 미국 종목은 나스닥 먼저, 없으면 야후."""
    mk = D.market_of(ticker)
    if mk == "crypto":
        return None
    if mk == "us":
        r = _nasdaq_earnings(ticker)
        if r:
            return r
    y = _yahoo_earnings_dates([ticker]).get(ticker)
    if y:
        try:
            y["eps_est"] = _f((yf.Ticker(ticker).calendar or {}).get("Earnings Average"))
        except Exception:
            pass
        return y
    today = dt.date.today()
    date, eps = None, None
    try:
        cal = yf.Ticker(ticker).calendar or {}
        ds = cal.get("Earnings Date") or []
        ds = [d for d in ds if isinstance(d, (dt.date, dt.datetime))]
        ds = sorted(d.date() if isinstance(d, dt.datetime) else d for d in ds)
        fut = [d for d in ds if d >= today]
        if fut:
            date = fut[0]
        eps = _f(cal.get("Earnings Average"))
    except Exception:
        pass
    if date is None:
        try:
            ts = _f(D.info(ticker).get("earningsTimestamp"))
            if ts:
                d = dt.datetime.fromtimestamp(ts, ZoneInfo(MARKET_TZ.get(mk, MARKET_TZ["us"])[0])).date()      # 발표하는 나라의 날짜
                if d >= today:
                    date = d
        except Exception:
            pass
    if date is None:
        return None
    return {"date": date.isoformat(), "eps_est": eps}


@st.cache_data(ttl=3600 * 6, show_spinner=False, max_entries=64)
def _next_earnings_cached(ticker: str) -> dict | None:
    return _next_earnings_raw(ticker)


def _with_days(r: dict | None) -> dict | None:
    if not r:
        return None
    try:
        days = (dt.date.fromisoformat(r["date"]) - dt.date.today()).days
    except Exception:
        return None
    if days < 0:
        return None
    return {"date": r["date"], "days": days, "eps_est": r.get("eps_est"), "when": r.get("when", ""),
            "guess": bool(r.get("guess"))}


def next_earnings(ticker: str) -> dict | None:
    """다음 실적 발표일. {"date": "YYYY-MM-DD", "days": int, "eps_est": float|None} 또는 None. 6시간 캐시."""
    try:
        return _with_days(_next_earnings_cached(ticker))
    except Exception:
        return None


class _NoEarnings(Exception):
    """전부 실패 — 캐시에 남기지 않도록 예외로 빠져나간다."""


@st.cache_data(ttl=3600 * 6, show_spinner=False, max_entries=8)
def _earnings_bulk_cached(tickers: tuple[str, ...]) -> dict:
    out = {}
    tks = [t for t in dict.fromkeys(tickers) if t]
    if not tks:
        return out
    with ThreadPoolExecutor(max_workers=6) as ex:
        fy = ex.submit(_yahoo_earnings_dates, tks)
        nq = dict(zip(tks, ex.map(lambda x: _safe(_nasdaq_earnings, x) if D.market_of(x) == "us" else None, tks)))
        ya = _safe(fy.result) or {}
        for t in tks:
            out[t] = nq.get(t) or ya.get(t)
        if not ya:            # 한 번에 받기가 막혔을 때만 종목마다 따로
            rest = [t for t in tks if out[t] is None]
            out.update(zip(rest, ex.map(lambda x: _safe(_next_earnings_raw, x), rest)))
    if tks and all(r is None for r in out.values()):
        raise _NoEarnings
    return out


def next_earnings_bulk(tickers: tuple[str, ...]) -> dict:
    """여러 종목을 병렬로. {ticker: raw dict|None} (days 는 호출 시점에 next_earnings 형식으로 변환).
    전부 실패한 결과는 6시간 캐시에 남기지 않는다(다음에 다시 시도)."""
    try:
        return _earnings_bulk_cached(tickers)
    except _NoEarnings:
        return {}


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception:
        return None


@st.cache_data(ttl=3600 * 6, show_spinner=False, max_entries=32)
def _earnings_dates(ticker: str) -> pd.DataFrame:
    """yfinance 실적 발표 이력: index=발표 시각(tz), 열 est·actual·surprise(%)."""
    try:
        ed = yf.Ticker(ticker).get_earnings_dates(limit=16)
    except Exception:
        return pd.DataFrame()
    if ed is None or ed.empty:
        return pd.DataFrame()
    ed = ed.rename(columns={"EPS Estimate": "est", "Reported EPS": "actual", "Surprise(%)": "surprise"})
    return ed[[c for c in ("est", "actual", "surprise") if c in ed]]


def _reaction_day(ts, market: str, idx: pd.DatetimeIndex) -> int | None:
    """발표 뒤 처음으로 반영되는 거래일의 위치."""
    tzname, close_h = MARKET_TZ.get(market, MARKET_TZ["us"])
    t = pd.Timestamp(ts)
    if t.tzinfo is not None:
        t = t.tz_convert(ZoneInfo(tzname)).tz_localize(None)
    day = t.normalize()
    after_close = (t.hour + t.minute / 60) >= close_h
    pos = idx.searchsorted(day, side="right" if after_close else "left")
    return int(pos) if pos < len(idx) else None


def surprise_table(ticker: str, market: str, px: pd.DataFrame) -> pd.DataFrame:
    ed = _earnings_dates(ticker)
    if ed.empty:
        return pd.DataFrame()
    ed = ed[ed["actual"].notna()] if "actual" in ed else ed.iloc[0:0]
    if ed.empty:
        return pd.DataFrame()
    close = px["close"].dropna() if px is not None and not px.empty and "close" in px else pd.Series(dtype=float)
    idx = pd.DatetimeIndex(close.index).tz_localize(None) if len(close) else pd.DatetimeIndex([])
    rows = []
    for ts, r in ed.sort_index(ascending=False).iterrows():
        est, act = _f(r.get("est")), _f(r.get("actual"))
        sur = _f(r.get("surprise"))
        if sur is None and est and act is not None:
            sur = (act - est) / abs(est) * 100
        r1 = r5 = None
        if len(idx):
            p = _reaction_day(ts, market, idx)
            if p is not None and p >= 1:
                base = close.iloc[p - 1]
                r1 = close.iloc[p] / base - 1
                if p + 4 < len(close):
                    r5 = close.iloc[p + 4] / base - 1
        rows.append({"발표일": pd.Timestamp(ts).strftime("%Y-%m-%d"), "예상 EPS": est, "실제 EPS": act,
                     "서프라이즈 %": sur, "1일 반응 %": None if r1 is None else r1 * 100,
                     "5일 반응 %": None if r5 is None else r5 * 100})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 밸류에이션 · 동종업종
# ---------------------------------------------------------------------------

def valuation(ticker: str) -> dict:
    """PER·선행PER·PBR·PSR·EV/EBITDA·FCF 수익률."""
    inf = D.info(ticker) or {}
    v = {"per": _f(inf.get("trailingPE")), "fper": _f(inf.get("forwardPE")), "pbr": _f(inf.get("priceToBook")),
         "psr": _f(inf.get("priceToSalesTrailing12Months")), "ev_ebitda": _f(inf.get("enterpriseToEbitda")),
         "fcf_yield": None, "mcap": _f(inf.get("marketCap")), "currency": inf.get("currency"),
         "industry": inf.get("industry"), "industryKey": inf.get("industryKey"), "sector": inf.get("sector")}
    fcf, mcap = _f(inf.get("freeCashflow")), v["mcap"]
    if fcf is not None and mcap:
        fx = D.fx_rate(inf.get("financialCurrency"), inf.get("currency")) or 1.0
        v["fcf_yield"] = fcf * fx / mcap
    if _is_kr(ticker):
        try:
            ks = K.key_stats(K.code_of(ticker))
            v["per"] = ks.get("per") or v["per"]
            v["pbr"] = ks.get("pbr") or v["pbr"]
            v["fper"] = ks.get("cnsPer") or v["fper"]
            v["div"] = ks.get("dividendYieldRatio")
        except Exception:
            pass
    return v


def _peer_row_yf(t: str) -> dict:
    inf = D.info(t) or {}
    fcf, mcap = _f(inf.get("freeCashflow")), _f(inf.get("marketCap"))
    fx = (D.fx_rate(inf.get("financialCurrency"), inf.get("currency")) or 1.0) if fcf is not None else 1.0
    return {"티커": t, "종목": inf.get("shortName") or inf.get("longName") or t, "통화": inf.get("currency"),
            "시가총액": mcap, "PER": _f(inf.get("trailingPE")), "선행PER": _f(inf.get("forwardPE")),
            "PBR": _f(inf.get("priceToBook")), "PSR": _f(inf.get("priceToSalesTrailing12Months")),
            "EV/EBITDA": _f(inf.get("enterpriseToEbitda")),
            "FCF수익률%": (fcf * fx / mcap * 100) if (fcf is not None and mcap) else None,
            "매출성장%": (_f(inf.get("revenueGrowth")) or 0) * 100 if _f(inf.get("revenueGrowth")) is not None else None,
            "영업이익률%": _f(inf.get("operatingMargins")) * 100 if _f(inf.get("operatingMargins")) is not None else None}


def _peer_row_kr(code: str, name: str | None = None) -> dict:
    ks = K.key_stats(code)
    mv = _f(ks.get("marketValue"))
    return {"티커": code, "종목": ks.get("name") or name or code, "통화": "KRW",
            "시가총액": mv * 1e8 if mv else None, "PER": ks.get("per"), "선행PER": ks.get("cnsPer"), "PBR": ks.get("pbr"),
            "배당수익률%": ks.get("dividendYieldRatio")}


@st.cache_data(ttl=3600 * 6, show_spinner=False, max_entries=32)
def peer_table(ticker: str) -> tuple[pd.DataFrame, str]:
    """(동종업종 비교표, 설명). 첫 행은 본 종목."""
    try:
        if _is_kr(ticker):
            code = K.code_of(ticker)
            peers = (K.key_stats(code) or {}).get("peers") or []
            codes = [code] + [p.get("itemCode") for p in peers if p.get("itemCode") and p.get("itemCode") != code][:9]
            with ThreadPoolExecutor(max_workers=8) as ex:
                rows = list(ex.map(lambda c: _safe(_peer_row_kr, c), codes))
            df = pd.DataFrame([r for r in rows if r])
            return df, "네이버 증권 동일 업종 비교 종목"
        v = valuation(ticker)
        key = v.get("industryKey") or ""
        m = D.market_of(ticker)
        src = PEERS_JP.get(key) if m == "jp" else None
        note = f"업종: {v.get('industry') or '-'}"
        if not src:
            src = PEERS_US.get(key)
            if src and m != "us":
                note += " · 미국 상장 동종 업종 대표 기업"
        if not src and key:
            try:
                top = yf.Industry(key).top_companies
                src = list(top.index[:9]) if top is not None and not top.empty else None
                note += " · 야후 업종 상위 기업" + (" (미국 상장)" if m != "us" else "")
            except Exception:
                src = None
        if not src:
            return pd.DataFrame(), note
        tks = [ticker] + [t for t in src if t.upper() != ticker.upper()][:9]
        with ThreadPoolExecutor(max_workers=8) as ex:
            rows = list(ex.map(lambda t: _safe(_peer_row_yf, t), tks))
        return pd.DataFrame([r for r in rows if r]), note
    except Exception:
        return pd.DataFrame(), ""


def per_band(ticker: str, px: pd.DataFrame) -> pd.Series:
    """일별 PER(종가 ÷ 직전 확정 연간 EPS, 결산 후 60일 뒤 반영). 최근 5년."""
    if px is None or px.empty:
        return pd.Series(dtype=float)
    eps = K.annual_eps_series(K.code_of(ticker)) if _is_kr(ticker) else D.annual_eps(ticker)
    if eps is None or eps.empty:
        return pd.Series(dtype=float)
    eps = eps.copy()
    eps.index = pd.to_datetime(eps.index).tz_localize(None) + pd.Timedelta(days=60)
    close = px["close"].copy()
    close.index = pd.DatetimeIndex(close.index).tz_localize(None)
    e = eps.reindex(close.index.union(eps.index)).sort_index().ffill().reindex(close.index)
    per = (close / e).where(e > 0)
    per = per[per.index >= close.index[-1] - pd.DateOffset(years=5)]
    return per.dropna()


# ---------------------------------------------------------------------------
# DCF
# ---------------------------------------------------------------------------

@st.cache_data(ttl=3600 * 6, show_spinner=False, max_entries=32)
def dcf_inputs(ticker: str) -> dict:
    """현금흐름 할인용 기초값 (모두 거래통화 기준)."""
    inf = D.info(ticker) or {}
    fx = D.fx_rate(inf.get("financialCurrency"), inf.get("currency")) or 1.0
    out = {"fcf": None, "net": None, "shares": _f(inf.get("sharesOutstanding")), "cash": None, "debt": None,
           "growth_hint": None}
    fcf = _f(inf.get("freeCashflow"))
    if fcf is None:
        try:
            cf = yf.Ticker(ticker).cashflow
            if cf is not None and "Free Cash Flow" in cf.index:
                fcf = _f(cf.loc["Free Cash Flow"].dropna().iloc[0])
        except Exception:
            pass
    out["fcf"] = fcf * fx if fcf is not None else None
    ni = _f(inf.get("netIncomeToCommon"))
    out["net"] = ni * fx if ni is not None else None
    for k, src in (("cash", "totalCash"), ("debt", "totalDebt")):
        x = _f(inf.get(src))
        out[k] = x * fx if x is not None else None
    g = _f(inf.get("earningsGrowth")) or _f(inf.get("revenueGrowth"))
    out["growth_hint"] = g
    return out


def dcf_value(base: float, shares: float, g: float, r: float, tg: float, years: int = 5, net_cash: float = 0.0) -> float | None:
    """주당 적정가. base=현재 연간 현금흐름, g=초기 성장률(연), r=할인율, tg=영구성장률."""
    if not base or not shares or r <= tg:
        return None
    pv, cf = 0.0, base
    for y in range(1, years + 1):
        cf *= 1 + g
        pv += cf / (1 + r) ** y
    tv = cf * (1 + tg) / (r - tg)
    pv += tv / (1 + r) ** years
    return (pv + (net_cash or 0.0)) / shares


# ---------------------------------------------------------------------------
# 화면
# ---------------------------------------------------------------------------

def _bar_yoy(df: pd.DataFrame, col: str, title: str, cur: str, key: str):
    s = df[col] if col in df else None
    if s is None or s.dropna().empty:
        st.markdown(f"**{title}**")
        _na()
        return
    yoy = _yoy(df, col) * 100
    est = df["est"] if "est" in df else pd.Series(False, index=df.index)
    colors = [(EST_UP if e else UP) if (v or 0) >= 0 else (EST_DOWN if e else DOWN) for v, e in zip(s, est)]
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    hover = [_big(v, cur) if col != "eps" else fmt(v) for v in s]
    fig.add_trace(go.Bar(x=list(df.index), y=s, marker_color=colors, name=title, text=hover,
                         hovertemplate="%{x}<br>%{text}<extra></extra>", textposition="none"), secondary_y=False)
    if yoy.notna().any():
        fig.add_trace(go.Scatter(x=list(df.index), y=yoy, mode="lines+markers", name="전년 대비 %",
                                 line=dict(color="#FFB74D", width=2), connectgaps=False,
                                 hovertemplate="%{x}<br>YoY %{y:+.1f}%<extra></extra>"), secondary_y=True)
    fig.update_layout(height=260, margin=dict(l=10, r=10, t=35, b=10), title=dict(text=title, font=dict(size=14)),
                      showlegend=False, bargap=0.3)
    fig.update_yaxes(showgrid=False, ticksuffix="%", secondary_y=True)
    fig.update_xaxes(type="category")
    st.plotly_chart(fig, width="stretch", key=key)


def _sec_income(a):
    _section("📊 매출·이익·EPS")
    per = st.segmented_control("기간", ["분기", "연간"], default="분기", key=f"fin_per_{a.ticker}",
                               label_visibility="collapsed") or "분기"
    period = "quarter" if per == "분기" else "annual"
    df, cur = income(a.ticker, period)
    if df.empty:
        _na()
        return None
    for i in range(0, len(METRICS), 2):
        cols = st.columns(2)
        for c, (k, lbl) in zip(cols, METRICS[i:i + 2]):
            with c:
                try:
                    _bar_yoy(df, k, lbl, cur, f"fin_{k}_{period}_{a.ticker}")
                except Exception:
                    st.markdown(f"**{lbl}**")
                    _na()
    cap = "막대=실적, 주황선=전년 동기 대비 증가율."
    if df.get("est", pd.Series(dtype=bool)).any():
        cap += " 흐린 막대는 컨센서스(추정치)."
    if _is_kr(a.ticker):
        cap += " 출처: 네이버 증권(지배주주 순이익)."
    elif "src" in df.columns:
        from .. import fundamentals_live as FL
        cap += f" 출처: SEC 공식 보고서 + 야후 · 15분마다 확인. {FL.asof_text(df, period)}."
        if df.get("flash", pd.Series(dtype=bool)).any():
            cap += " 마지막 분기는 실적 발표 속보라 매출 · 순이익만 있고 EPS 는 순이익 ÷ 주식 수(약)예요 — 공식 보고서가 나오면 자동으로 채워져요."
    else:
        cap += f" 출처: yfinance · 재무통화 {cur or '-'}."
    st.caption(cap)
    with st.expander("표로 보기"):
        show = df.drop(columns=["date"], errors="ignore").copy()
        show["est"] = show["est"].map({True: "추정", False: ""})
        if "src" in show.columns:
            show["est"] = [("속보" if s_ == "flash" else "SEC" if s_ == "sec" else "") or e_ for s_, e_ in zip(show["src"], show["est"])]
            show = show.drop(columns=["src", "flash", "filed"], errors="ignore")
        show = show.rename(columns={"revenue": "매출", "gross": "매출총이익", "op": "영업이익", "net": "순이익", "eps": "EPS",
                                    "est": "구분"})
        st.dataframe(show, width="stretch")
        csv_button(show.reset_index(names="기간"), f"{a.ticker}_재무_{period}", key=f"fin_csv_{period}_{a.ticker}")
    return df


def _sec_margins(a):
    _section("📈 이익률 추이")
    tabs_data = []
    for period, lbl in (("quarter", "분기"), ("annual", "연간")):
        df, _ = income(a.ticker, period)
        if df.empty or "revenue" not in df:
            continue
        rev = df["revenue"].where(df["revenue"] > 0)
        m = pd.DataFrame(index=df.index)
        if "gross" in df:
            m["매출총이익률"] = df["gross"] / rev * 100
        if "op" in df:
            m["영업이익률"] = df["op"] / rev * 100
        if "net" in df:
            m["순이익률"] = df["net"] / rev * 100
        m = m.dropna(how="all", axis=1).dropna(how="all")
        if not m.empty:
            tabs_data.append((lbl, m, period))
    if not tabs_data:
        _na()
        return
    colors = {"매출총이익률": "#26A69A", "영업이익률": "#FFB74D", "순이익률": "#AB47BC"}
    cols = st.columns(len(tabs_data))
    for c, (lbl, m, period) in zip(cols, tabs_data):
        with c:
            fig = go.Figure()
            for k in m.columns:
                fig.add_trace(go.Scatter(x=list(m.index), y=m[k], mode="lines+markers", name=k,
                                         line=dict(color=colors.get(k), width=2),
                                         hovertemplate="%{x}<br>" + k + " %{y:.1f}%<extra></extra>"))
            fig.update_layout(height=260, margin=dict(l=10, r=10, t=35, b=10), title=dict(text=lbl, font=dict(size=14)),
                              legend=dict(orientation="h", y=-0.2))
            fig.update_yaxes(ticksuffix="%")
            fig.update_xaxes(type="category")
            st.plotly_chart(fig, width="stretch", key=f"fin_margin_{period}_{a.ticker}")
    if _is_kr(a.ticker):
        st.caption("네이버 재무에는 매출총이익이 없어 매출총이익률은 데이터 없음.")


def _sec_surprise(a):
    _section("🎯 실적 서프라이즈 이력")
    tb = surprise_table(a.ticker, a.market, a.px)
    if tb.empty:
        _na()
        return
    tb = tb.head(12)
    beats = (tb["서프라이즈 %"].dropna() > 0)
    r1 = tb["1일 반응 %"].dropna()
    items = [("예상 상회", f"{int(beats.sum())}/{len(beats)}회" if len(beats) else "-", "최근 발표 기준", "#E6E8EE"),
             ("평균 서프라이즈", f"{tb['서프라이즈 %'].dropna().mean():+.1f}%" if len(beats) else "-", "", "#E6E8EE"),
             ("발표 다음날 평균", f"{r1.mean():+.1f}%" if len(r1) else "-", "1일 주가 반응",
              UP if len(r1) and r1.mean() >= 0 else DOWN)]
    cols = st.columns(3)
    for c, it in zip(cols, items):
        c.markdown(card(*it), unsafe_allow_html=True)

    try:
        ch = tb.iloc[::-1]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=ch["발표일"], y=ch["예상 EPS"], mode="markers", name="예상 EPS",
                                 marker=dict(color=MUTED, size=11, symbol="circle-open", line=dict(width=2))))
        cc = [UP if (s or 0) >= 0 else DOWN for s in ch["서프라이즈 %"]]
        fig.add_trace(go.Scatter(x=ch["발표일"], y=ch["실제 EPS"], mode="markers", name="실제 EPS",
                                 marker=dict(color=cc, size=11)))
        fig.update_layout(height=240, margin=dict(l=10, r=10, t=35, b=10), title=dict(text="예상 vs 실제 EPS", font=dict(size=14)),
                          legend=dict(orientation="h", y=-0.25))
        fig.update_xaxes(type="category")
        st.plotly_chart(fig, width="stretch", key=f"fin_surprise_{a.ticker}")
    except Exception:
        pass

    def colr(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return ""
        return f"color:{UP}" if v > 0 else f"color:{DOWN}" if v < 0 else ""

    sty = tb.style.format({"예상 EPS": lambda v: fmt(v), "실제 EPS": lambda v: fmt(v),
                           "서프라이즈 %": "{:+.1f}", "1일 반응 %": "{:+.1f}", "5일 반응 %": "{:+.1f}"}, na_rep="-")
    try:
        sty = sty.map(colr, subset=["서프라이즈 %", "1일 반응 %", "5일 반응 %"])
    except Exception:
        pass
    st.dataframe(sty, width="stretch", hide_index=True)
    st.caption("주가 반응 = 발표가 처음 반영된 거래일 종가 ÷ 직전 거래일 종가 (장 마감 후 발표면 다음 거래일). 출처: yfinance.")


def _sec_estimates(a):
    _section("🔁 애널리스트 EPS 추정치 변화")
    shown = False
    try:
        tr = D.eps_trend(a.ticker)
        if tr is not None and not tr.empty and "current" in tr:
            lbl = {"0q": "이번 분기", "+1q": "다음 분기", "0y": "올해", "+1y": "내년"}
            rows = []
            for p, r in tr.iterrows():
                cur = _f(r.get("current"))
                row = {"기간": lbl.get(p, p), "현재 추정 EPS": cur}
                for k, n in (("7daysAgo", "7일"), ("30daysAgo", "30일"), ("60daysAgo", "60일"), ("90daysAgo", "90일")):
                    old = _f(r.get(k))
                    row[f"{n} 변화 %"] = (cur / old - 1) * 100 if (cur is not None and old) else None
                rows.append(row)
            rv = D.eps_revisions(a.ticker)
            if rv is not None and not rv.empty:
                for row, p in zip(rows, tr.index):
                    if p in rv.index:
                        x = rv.loc[p]
                        row["30일 상향"] = _f(x.get("upLast30days"))
                        row["30일 하향"] = _f(x.get("downLast30days"))
            df = pd.DataFrame(rows)

            def colr(v):
                return "" if v is None or pd.isna(v) else (f"color:{UP}" if v > 0 else f"color:{DOWN}" if v < 0 else "")

            pcols = [c for c in df.columns if c.endswith("변화 %")]
            sty = df.style.format({c: "{:+.2f}" for c in pcols} | {"현재 추정 EPS": lambda v: fmt(v),
                                                                     "30일 상향": "{:.0f}", "30일 하향": "{:.0f}"}, na_rep="-")
            try:
                sty = sty.map(colr, subset=pcols)
            except Exception:
                pass
            st.dataframe(sty, width="stretch", hide_index=True)
            st.caption("변화 % = 현재 추정치 ÷ N일 전 추정치 − 1. 상향/하향 = 최근 30일 추정치를 올린/내린 애널리스트 수. 출처: yfinance.")
            shown = True
    except Exception:
        pass
    if _is_kr(a.ticker):
        try:
            code = K.code_of(a.ticker)
            f = K.finance(code, "annual")
            if not f.empty and "EPS" in f.index:
                e = f.loc[["EPS"] + [r for r in ("PER",) if r in f.index]].copy()
                e.index = ["EPS(원)", "PER(배)"][:len(e)]
                st.markdown("**연간 EPS (E = 컨센서스)**")
                st.dataframe(e, width="stretch")
                shown = True
            ks = K.key_stats(code)
            tone = K.research_tone(ks.get("researches") or [])
            if tone.get("n"):
                st.caption(f"최근 90일 증권사 리포트 {tone['n']}건 — 제목 기준 상향 키워드 {tone['up']}건 · 하향 키워드 {tone['down']}건 (네이버)")
                shown = True
        except Exception:
            pass
    if not shown:
        _na()


def _sec_next(a):
    _section("🗓️ 다음 실적 발표")
    ne = next_earnings(a.ticker)
    if not ne:
        _na("예정된 실적 발표일 데이터 없음")
        return
    d = ne["days"]
    dd = "D-DAY" if d == 0 else f"D-{d}"
    color = "#EF5350" if d <= 2 else "#FFB74D" if d <= 7 else "#E6E8EE"
    items = [("발표 예정일", ne["date"], "야후 파이낸스 기준 (변경될 수 있음)", "#E6E8EE"), ("남은 기간", dd, "", color),
             ("컨센서스 EPS", fmt(ne["eps_est"]) if ne.get("eps_est") is not None else "-", "애널리스트 평균", "#E6E8EE")]
    cols = st.columns(3)
    for c, it in zip(cols, items):
        c.markdown(card(*it), unsafe_allow_html=True)


def _sec_valuation(a):
    _section("💰 밸류에이션")
    v = valuation(a.ticker)

    def x(k, suf="배"):
        return f"{v[k]:.1f}{suf}" if v.get(k) is not None else "-"

    row1 = [("PER", x("per"), f"선행 {x('fper')}", "#E6E8EE"), ("PBR", x("pbr"), "", "#E6E8EE")]
    row2 = [("PSR", x("psr"), "", "#E6E8EE"), ("EV/EBITDA", x("ev_ebitda"), "", "#E6E8EE"),
            ("FCF 수익률", _pct(v.get("fcf_yield"), 1, sign=False), "잉여현금흐름 ÷ 시가총액",
             UP if (v.get("fcf_yield") or 0) > 0 else DOWN if v.get("fcf_yield") is not None else "#E6E8EE")]
    c = st.columns(2)
    for col, it in zip(c, row1):
        col.markdown(card(*it), unsafe_allow_html=True)
    c = st.columns(3)
    for col, it in zip(c, row2):
        col.markdown(card(*it), unsafe_allow_html=True)

    try:
        per = per_band(a.ticker, a.px)
        if len(per) > 60:
            lo, hi, med, now = per.min(), per.max(), per.median(), per.iloc[-1]
            pos = (now - lo) / (hi - lo) * 100 if hi > lo else 50
            fig = go.Figure()
            fig.add_hrect(y0=per.quantile(0.2), y1=per.quantile(0.8), fillcolor="rgba(139,144,160,0.12)", line_width=0)
            fig.add_trace(go.Scatter(x=per.index, y=per, mode="lines", line=dict(color="#5B9CFF", width=1.6), name="PER",
                                     hovertemplate="%{x|%Y-%m-%d}<br>PER %{y:.1f}<extra></extra>"))
            fig.add_hline(y=med, line=dict(color=MUTED, dash="dot"), annotation_text=f"중앙값 {med:.1f}",
                          annotation_position="top left")
            fig.update_layout(height=250, margin=dict(l=10, r=10, t=35, b=10), showlegend=False,
                              title=dict(text=f"PER 5년 밴드 — 현재 {now:.1f}배, 범위 내 위치 {pos:.0f}%", font=dict(size=14)))
            st.plotly_chart(fig, width="stretch", key=f"fin_perband_{a.ticker}")
            st.caption(f"과거 PER = 종가 ÷ 직전 확정 연간 EPS(결산 60일 뒤 반영). 5년 범위 {lo:.1f}~{hi:.1f}배, 음영 = 20~80% 구간.")
        else:
            _na("PER 5년 밴드: 데이터 없음 (적자 또는 EPS 이력 부족)")
    except Exception:
        _na("PER 5년 밴드: 데이터 없음")

    st.markdown("**동종 업종 비교**")
    try:
        with st.spinner("동종 업종 불러오는 중…"):
            pt, note = peer_table(a.ticker)
        if pt.empty:
            _na()
        else:
            show = pt.copy()
            if "시가총액" in show:
                show["시가총액"] = [_big(m, c) for m, c in zip(show["시가총액"], show.get("통화", [""] * len(show)))]
            num = [c for c in show.columns if c not in ("티커", "종목", "통화", "시가총액")]
            sty = show.style.format({c: "{:.1f}" for c in num}, na_rep="-")
            try:
                sty = sty.apply(lambda r: ["background-color:rgba(41,98,255,0.18)" if r.name == 0 else "" for _ in r], axis=1)
            except Exception:
                pass
            st.dataframe(sty, width="stretch", hide_index=True)
            meds = {c: pd.to_numeric(pt[c], errors="coerce").iloc[1:].median() for c in ("PER", "PBR") if c in pt}
            txt = " · ".join(f"동종 {k} 중앙값 {m:.1f}배" for k, m in meds.items() if pd.notna(m))
            st.caption((note + (" · " + txt if txt else "")).strip(" ·"))
            csv_button(pt, f"{a.ticker}_동종업종", key=f"fin_peer_csv_{a.ticker}")
    except Exception:
        _na()


def _sec_dcf(a):
    _section("🧮 간단 DCF 계산기")
    try:
        inp = dcf_inputs(a.ticker)
    except Exception:
        inp = {}
    shares = inp.get("shares")
    opts = []
    if inp.get("fcf") and inp["fcf"] > 0:
        opts.append("잉여현금흐름(FCF)")
    if inp.get("net") and inp["net"] > 0:
        opts.append("순이익")
    if not shares or not opts:
        _na("DCF: 데이터 없음 (양(+)의 현금흐름·주식수 필요)")
        return
    basis = st.radio("기준 현금흐름", opts, horizontal=True, key=f"fin_dcf_basis_{a.ticker}")
    base = inp["fcf"] if basis.startswith("잉여") else inp["net"]
    hint = inp.get("growth_hint")
    g0 = float(np.clip(round((hint if hint is not None else 0.08) * 100), -5, 25))
    c1, c2, c3 = st.columns(3)
    g = c1.slider("5년 성장률 %", -10.0, 30.0, g0, 0.5, key=f"fin_dcf_g_{a.ticker}")
    r = c2.slider("할인율 %", 5.0, 15.0, 9.0, 0.5, key=f"fin_dcf_r_{a.ticker}")
    tg = c3.slider("영구성장률 %", 0.0, 4.0, 2.5, 0.25, key=f"fin_dcf_tg_{a.ticker}")
    use_cash = st.checkbox("순현금(현금−부채) 반영", value=True, key=f"fin_dcf_cash_{a.ticker}")
    nc = ((inp.get("cash") or 0) - (inp.get("debt") or 0)) if use_cash else 0.0
    if r <= tg:
        st.warning("할인율이 영구성장률보다 커야 계산됩니다.")
        return
    fair = dcf_value(base, shares, g / 100, r / 100, tg / 100, 5, nc)
    if fair is None or fair <= 0:
        _na("DCF: 계산 결과가 의미 없음 (순부채가 기업가치보다 큼 등)")
        return
    gap = fair / a.price - 1 if a.price else None
    items = [("적정가(추정)", fmt_px(fair), f"기준 {_big(base)} · 주식수 {_big(shares)}", "#E6E8EE"),
             ("현재가", fmt_px(a.price), "", "#E6E8EE"),
             ("괴리", _pct(gap), "적정가 대비 현재가 할인(+)/할증(−)", UP if (gap or 0) >= 0 else DOWN)]
    cols = st.columns(3)
    for c, it in zip(cols, items):
        c.markdown(card(*it), unsafe_allow_html=True)
    try:
        sens = []
        for rr in (r - 1, r, r + 1):
            row = {"할인율": f"{rr:.1f}%"}
            for gg in (g - 5, g, g + 5):
                fv = dcf_value(base, shares, gg / 100, rr / 100, tg / 100, 5, nc) if rr > tg else None
                row[f"성장 {gg:.1f}%"] = fmt_px(fv) if fv and fv > 0 else "-"
            sens.append(row)
        with st.expander("민감도 표 (할인율 × 성장률)"):
            st.dataframe(pd.DataFrame(sens), width="stretch", hide_index=True)
    except Exception:
        pass
    st.caption("5년 동안 입력한 성장률로 늘어난 뒤 영구성장률로 이어진다고 가정한 단순 모형입니다. 입력값에 따라 결과가 크게 달라지는 참고용 계산입니다.")


def render(a):
    """🧾 실적·재무 탭 본문."""
    if a is None:
        _na()
        return
    if a.market == "crypto" or D.market_of(a.ticker) == "crypto":
        st.info("코인은 재무 데이터가 없습니다. 온체인·선물 지표는 다른 탭을 참고하세요.")
        return
    for fn in (_sec_next, _sec_income, _sec_margins, _sec_surprise, _sec_estimates, _sec_valuation, _sec_dcf):
        try:
            fn(a)
        except Exception:
            _na()
        st.divider()
    disclaimer()

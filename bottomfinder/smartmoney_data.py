"""스마트머니 데이터 — "누가 · 무엇을 · 얼마나 · 지금" 사고 있는가.

출처 (모두 무료, API 키 불필요) · 모든 함수는 실패해도 예외 대신 빈 DataFrame / {} 를 돌려준다.
- 한국 시장 투자자별 순매수 (외국인/기관/개인, 장중 분 단위)  : stock.naver.com /api/domestic/market/trend/{time,daily}
- 한국 외국인·기관 순매수/순매도 상위 종목 (장중 잠정치 포함)  : stock.naver.com /api/domestic/market/trend/trendForeignOrg
- 종목별 일별 외국인·기관 순매수 (연속 순매수 계산)            : m.stock.naver.com /api/stock/{code}/trend (korea.investor_trend)
- 미국 내부자 매수 (SEC Form 4, 공시 후 수 분)                 : OpenInsider (data.py 서킷브레이커 그대로 사용)
- 미국 13F 슈퍼인베스터 매수/매도/신규 (분기, 최대 45일 지연)  : Dataroma
- 미국 오늘 거래대금·거래량 급증 대형주                         : Yahoo Finance 사전정의 스크리너 (most_actives)

※ 예전 finance.naver.com sise_deal_rank / investorDealTrendDay 페이지는 2026년 서비스 종료(HTTP 410).
"""
from __future__ import annotations

import functools
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
from bs4 import BeautifulSoup

from . import data as D
from . import korea as K

NAVER_STOCK = "https://stock.naver.com"
KST = timezone(timedelta(hours=9))
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
       "Chrome/131.0 Safari/537.36")

# 네이버 투자자 구분 코드
INST_CODES = ("1000", "2000", "3000", "3100", "4000", "5000", "6000", "7000")   # 합계 = 기관계
FOREIGN_CODES = ("9000", "9001")                                              # 외국인 + 기타외국인
INDIVIDUAL = "8000"
SUB_NAMES = {"1000": "금융투자", "2000": "보험", "3000": "투신", "3100": "사모", "4000": "은행",
             "5000": "기타금융", "6000": "연기금", "7100": "기타법인"}


# ---------------------------------------------------------------------------
# 캐시 — 실패(빈 결과)는 저장하지 않아 다음 호출에서 바로 재시도
# ---------------------------------------------------------------------------

def _empty(v) -> bool:
    if v is None:
        return True
    if isinstance(v, (pd.DataFrame, pd.Series, dict, list, tuple)):
        return len(v) == 0
    return False


def cache(seconds: int):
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
                    if len(store) > 160:   # 종목마다 쌓여 메모리가 끝없이 늘지 않게 — 가장 오래된 것부터
                        for k, _ in sorted(store.items(), key=lambda kv: kv[1][0])[:40]:
                            store.pop(k, None)
            elif hit:                      # 새로 받기 실패 → 지난 값이라도
                return hit[1]
            return val

        wrapper.cache_clear = store.clear  # type: ignore[attr-defined]
        return wrapper
    return deco


def _json(url: str, referer: str = NAVER_STOCK + "/", timeout: float = 8):
    try:
        r = D._SESSION.get(url, headers={"User-Agent": _UA, "Referer": referer, "Accept": "application/json"},
                         timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def _f(x) -> float | None:
    if x is None:
        return None
    try:
        return float(str(x).replace(",", "").replace("+", ""))
    except (TypeError, ValueError):
        return None


def now_kst() -> datetime:
    return datetime.now(KST)


def kr_session() -> str:
    """'장중' | '장 시작 전' | '장 마감' | '휴장' (주말·공휴일)."""
    n = now_kst()
    from . import market_hours as MH
    if not MH.is_trading_day("kr", n.date()):
        return "휴장"
    hm = n.hour * 100 + n.minute
    if hm < 900:
        return "장 시작 전"
    if hm <= 1530:
        return "장중"
    return "장 마감"


# ---------------------------------------------------------------------------
# 🇰🇷 1. 시장 전체 투자자별 순매수
# ---------------------------------------------------------------------------

def _agg(net_amounts: list[dict]) -> dict:
    v = {str(x.get("investorGubun")): _f(x.get("diffValue")) or 0.0 for x in (net_amounts or [])}
    out = {"외국인": sum(v.get(c, 0.0) for c in FOREIGN_CODES),
           "기관": sum(v.get(c, 0.0) for c in INST_CODES),
           "개인": v.get(INDIVIDUAL, 0.0)}
    for c, nm in SUB_NAMES.items():
        out[nm] = v.get(c, 0.0)
    return out


def _trend_url(kind: str, market: str, page_size: int, start: int = 0) -> str:
    """start = 페이지 번호(0부터) — 네이버 API 의 startIdx 는 오프셋이 아니라 페이지."""
    return (f"{NAVER_STOCK}/api/domestic/market/trend/{kind}?tradeType=KRX&marketType={market}"
            f"&bizdate={now_kst():%Y%m%d}&startIdx={start}&pageSize={page_size}")


@cache(60)
def kr_flow_now(market: str = "KOSPI") -> dict:
    """가장 최근(장중이면 지금) 시장 전체 순매수. 금액 단위 원.
    {"date": 'YYYY-MM-DD', "time": 'HH:MM', "외국인", "기관", "개인", "연기금", ...}"""
    js = _json(_trend_url("time", market, 1), NAVER_STOCK + "/market/stock/kr/trend/trader")
    rows = (js or {}).get("content") or []
    if not rows:
        js = _json(_trend_url("daily", market, 1))
        rows = (js or {}).get("content") or []
    if not rows:
        return {}
    x = rows[0]
    out = _agg(x.get("netAmounts"))
    d, t = str(x.get("bizdate") or ""), str(x.get("time") or "")
    out["date"] = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else d
    out["time"] = f"{t[:2]}:{t[2:4]}" if len(t) >= 4 else ""
    out["market"] = market
    return out


@cache(300)
def kr_flow_daily(market: str = "KOSPI", days: int = 20) -> pd.DataFrame:
    """일별 시장 전체 순매수 (원). index = 날짜(오름차순), 열 = 외국인/기관/개인/연기금/금융투자…"""
    js = _json(_trend_url("daily", market, min(max(days, 1), 200)))
    rows = []
    for x in (js or {}).get("content") or []:
        d = pd.to_datetime(str(x.get("bizdate")), format="%Y%m%d", errors="coerce")
        if pd.isna(d):
            continue
        rows.append({"date": d, **_agg(x.get("netAmounts"))})
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).drop_duplicates("date").set_index("date").sort_index()


@cache(60)
def kr_flow_intraday(market: str = "KOSPI") -> pd.DataFrame:
    """가장 최근 거래일의 분 단위 누적 순매수 (원). index = 시각, 열 = 외국인/기관/개인."""
    urls = [_trend_url("time", market, 200, s) for s in (0, 1, 2, 3)]   # startIdx = 페이지 번호
    with ThreadPoolExecutor(4) as ex:
        pages = list(ex.map(lambda u: _json(u, NAVER_STOCK + "/market/stock/kr/trend/trader"), urls))
    rows, day = [], None
    for js in pages:
        for x in (js or {}).get("content") or []:
            d, t = str(x.get("bizdate") or ""), str(x.get("time") or "")
            day = day or d
            if d != day or len(t) < 4:
                continue
            a = _agg(x.get("netAmounts"))
            ts = pd.to_datetime(d + t[:4], format="%Y%m%d%H%M", errors="coerce")
            if pd.notna(ts):
                rows.append({"time": ts, "외국인": a["외국인"], "기관": a["기관"], "개인": a["개인"]})
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).drop_duplicates("time").set_index("time").sort_index()
    return df[(df.index.hour * 100 + df.index.minute) <= 1535]      # 정규장(시간외 제외)


# ---------------------------------------------------------------------------
# 🇰🇷 2. 외국인 · 기관 순매수/순매도 상위 종목
# ---------------------------------------------------------------------------

_INV = {"외국인": "FOREIGNER", "기관": "ORGANIZATION"}
_PERIOD = {"오늘": "DAY", "1주": "WEEK", "1개월": "MONTH", "3개월": "THREE_MONTH"}


def _rank_rows(lst: list[dict], market: str) -> pd.DataFrame:
    rows = []
    for x in lst or []:
        code = str(x.get("itemcode") or "")
        if not code:
            continue
        rows.append({
            "code": code, "ticker": f"{code}.{'KQ' if market == 'KOSDAQ' else 'KS'}", "name": x.get("itemname") or code,
            "amount": _f(x.get("accTradeAmount")), "qty": _f(x.get("accTradeVolume")),
            "price": _f(x.get("nowPrice")), "chg": _f(x.get("prevChangeRate")),
            "day_volume": _f(x.get("dailyTradeVolume")), "etf": (x.get("type") or "ST") != "ST",
            "from": x.get("bizdateFrom"), "to": x.get("bizdateTo"), "estimated": bool(x.get("estimated")),
            "market": market,
        })
    df = pd.DataFrame(rows)
    if len(df):
        # 장중 잠정치는 금액이 0 으로 오고 수량만 온다 → 수량 × 현재가로 금액을 어림한다
        miss = (df["amount"].fillna(0) == 0) & df["qty"].notna() & df["price"].notna()
        df.loc[miss, "amount"] = df.loc[miss, "qty"] * df.loc[miss, "price"]
    if len(df) and df["day_volume"].notna().any():
        dv = df["day_volume"].where(df["day_volume"] != df["qty"].abs())   # 잠정치는 거래량 칸에 순매수 수량이 그대로 옴 → 비율 계산 안 함
        df["share_of_vol"] = (df["qty"].abs() / dv.replace(0, pd.NA) * 100).astype(float)
    return df


@cache(90)
def kr_rank(investor: str = "외국인", market: str = "KOSPI", period: str = "오늘", n: int = 40) -> dict:
    """{"buy": DataFrame, "sell": DataFrame, "from", "to", "estimated"}  금액(amount) 단위 원 (매도는 음수)."""
    inv, per = _INV.get(investor, investor), _PERIOD.get(period, period)
    buy, sell = [], []
    for start in range(0, max(n, 20), 20):
        js = _json(f"{NAVER_STOCK}/api/domestic/market/trend/trendForeignOrg?investorType={inv}&tradeType=KRX"
                   f"&marketType={market}&startIdx={start // 20}&pageSize=20&periodType={per}",
                   NAVER_STOCK + "/market/stock/kr/trend/" + ("foreigner" if inv == "FOREIGNER" else "organization"))
        sec = (js or {}).get("sections") or {}
        b, s = sec.get("buyRankList") or [], sec.get("sellRankList") or []
        buy += b
        sell += s
        if len(b) < 20 and len(s) < 20:
            break
    if not buy and not sell:
        return {}
    first = (buy or sell)[0]
    bdf, sdf = _rank_rows(buy, market), _rank_rows(sell, market)
    if len(bdf):
        bdf = bdf.drop_duplicates("code").head(n)
    if len(sdf):
        sdf = sdf.drop_duplicates("code").head(n)
    return {"buy": bdf, "sell": sdf, "from": first.get("bizdateFrom"), "to": first.get("bizdateTo"),
            "estimated": bool(first.get("estimated"))}


def kr_double_buy(market: str = "KOSPI", period: str = "오늘") -> pd.DataFrame:
    """외국인 · 기관이 함께 순매수한 종목 (쌍끌이). amount_f / amount_i / amount_sum (원)."""
    f, i = kr_rank("외국인", market, period, 100), kr_rank("기관", market, period, 100)
    fb, ib = f.get("buy", pd.DataFrame()), i.get("buy", pd.DataFrame())
    if fb is None or ib is None or fb.empty or ib.empty:
        return pd.DataFrame()
    m = fb.merge(ib[["code", "amount"]], on="code", suffixes=("_f", "_i"))
    if m.empty:
        return m
    m["amount_sum"] = m["amount_f"] + m["amount_i"]
    return m.sort_values("amount_sum", ascending=False).reset_index(drop=True)


@cache(1800)
def _streak_one(code: str) -> dict:
    tr = K.investor_trend(code, 20)
    if tr is None or tr.empty:
        return {}
    tr = tr.sort_index(ascending=False)

    def run(col):
        n = 0
        for v in tr[col]:
            if v is not None and v == v and v > 0:
                n += 1
            else:
                break
        return n

    fq = tr["foreign"].head(5).fillna(0).sum()
    iq = tr["institution"].head(5).fillna(0).sum()
    close = tr["close"].dropna()
    return {"code": code, "f_streak": run("foreign"), "i_streak": run("institution"),
            "f_5d_qty": fq, "i_5d_qty": iq, "close": float(close.iloc[0]) if len(close) else None,
            "last_date": tr.index[0].strftime("%m-%d")}


def kr_streaks(candidates: pd.DataFrame, workers: int = 12) -> pd.DataFrame:
    """candidates: code/name/ticker 열. 외국인·기관 연속 순매수 일수(일별 확정치 기준)."""
    if candidates is None or candidates.empty:
        return pd.DataFrame()
    cand = candidates.drop_duplicates("code")
    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(_streak_one, cand["code"].tolist()))
    df = pd.DataFrame([r for r in res if r])
    if df.empty:
        return df
    df = df.merge(cand[["code", "name", "ticker"] + [c for c in ("chg", "price") if c in cand]], on="code", how="left")
    df["both"] = df[["f_streak", "i_streak"]].min(axis=1)
    return df.sort_values(["both", "f_streak", "i_streak"], ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 🇺🇸 3. 내부자 매수 (OpenInsider — data.py 의 서킷브레이커 · 캐시 사용)
# ---------------------------------------------------------------------------

def _norm_insider(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    d = df.copy()
    ren = {"Filing Date": "filed", "Trade Date": "traded", "Ticker": "ticker", "Company Name": "company",
           "Industry": "industry", "Ins": "n_insiders", "Insider Name": "insider", "Title": "title",
           "Trade Type": "type", "Price": "price", "Qty": "qty", "Owned": "owned", "ΔOwn": "own_chg", "Value": "value"}
    d = d.rename(columns={k: v for k, v in ren.items() if k in d.columns})
    if "type" in d:
        d = d[d["type"].astype(str).str.startswith("P")]
    if "n_insiders" in d:
        d["n_insiders"] = pd.to_numeric(d["n_insiders"], errors="coerce")
    if "ticker" in d:
        d["ticker"] = d["ticker"].astype(str).str.strip().str.replace(".", "-", regex=False)
    return d.reset_index(drop=True)


def us_cluster_buys() -> pd.DataFrame:
    """여러 내부자가 함께 산 종목 (최신 공시순). value = 매수 금액($)."""
    return _norm_insider(D.openinsider_cluster_buys())


_OI_TOP_URL = ("http://openinsider.com/screener?fd=7&xp=1&vl=100&isofficer=1&iscob=1&isceo=1&ispres=1&iscfo=1"
               "&sortcol=12&cnt=100")


@cache(1800)
def _oi_top_retry() -> pd.DataFrame:
    return D._openinsider_table(_OI_TOP_URL)   # 서킷브레이커가 열려 있으면 즉시 빈 표


def us_insider_top_buys() -> pd.DataFrame:
    """최근 7일 임원(CEO/CFO/사장/이사회의장) 장내 매수, 금액순.
    data.py 캐시가 한 번의 실패(빈 표)를 30분 동안 들고 있을 수 있어, 비어 있으면 서킷브레이커를 지키며 한 번 더 받는다."""
    raw = D.openinsider_top_buys()
    if raw is None or raw.empty:
        raw = _oi_top_retry()
    d = _norm_insider(raw)
    return d.sort_values("value", ascending=False).reset_index(drop=True) if "value" in d else d


TITLE_KO = [("CEO", "CEO"), ("CFO", "CFO"), ("COO", "COO"), ("Pres", "사장"), ("COB", "이사회의장"),
            ("Chairman", "회장"), ("Dir", "이사"), ("10%", "10%+ 대주주"), ("GC", "법무책임자"), ("VP", "부사장"),
            ("Founder", "창업자"), ("Officer", "임원")]


def title_ko(t: str | None) -> str:
    if not t:
        return ""
    out = []
    for k, v in TITLE_KO:
        if k.lower() in str(t).lower() and v not in out:
            out.append(v)
    return " · ".join(out) or str(t)


# ---------------------------------------------------------------------------
# 🇺🇸 4. 13F 슈퍼인베스터 (Dataroma)
# ---------------------------------------------------------------------------

def _dataroma_soup(path: str):
    r = D._get(f"{D.DATAROMA}/{path}", timeout=12)
    return BeautifulSoup(r.text, "lxml") if r is not None else None


def _parse_buysell(soup, col: str) -> pd.DataFrame:
    t = soup.select_one("table#grid") if soup is not None else None
    if t is None:
        return pd.DataFrame()
    rows = []
    for tr in t.select("tbody tr") or t.select("tr")[1:]:
        tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(tds) < 6:
            continue
        rows.append({"ticker": tds[0].replace(".", "-"), "name": tds[1], "pct_all": D._num(tds[2]),
                     col: D._num(tds[3]), "hold_price": D._num(tds[4]), "price": D._num(tds[5]),
                     "low_52w": D._num(tds[6]) if len(tds) > 6 else None,
                     "above_low": D._num(tds[7]) if len(tds) > 7 else None,
                     "high_52w": D._num(tds[8]) if len(tds) > 8 else None})
    df = pd.DataFrame(rows)
    if len(df):
        df["vs_hold"] = (df["price"] / df["hold_price"] - 1) * 100
    return df


@cache(3600 * 3)
def dataroma_most_bought() -> pd.DataFrame:
    """이번 분기 가장 많은 대가가 매수한 종목. n_buys = 매수한 대가 수."""
    return _parse_buysell(_dataroma_soup("g/portfolio_b.php?q=q&o=c"), "n_buys")


@cache(3600 * 3)
def dataroma_most_sold() -> pd.DataFrame:
    return _parse_buysell(_dataroma_soup("g/portfolio_s.php?q=q&o=c"), "n_sells")


@cache(3600 * 3)
def dataroma_activity() -> pd.DataFrame:
    """대가별 최근 분기 상위 10개 매매. action ∈ 신규/추가/축소/전량매도, pct = 지분 변화%, port = 포트폴리오 영향%."""
    soup = _dataroma_soup("allact.php?typ=a")
    t = soup.select_one("table#grid") if soup is not None else None
    if t is None:
        return pd.DataFrame()
    rows = []
    for tr in t.select("tr"):
        firm = tr.select_one("td.firm")
        if firm is None:
            continue
        mgr = firm.get_text(" ", strip=True)
        per = tr.select_one("td.period")
        period = per.get_text(" ", strip=True) if per else ""
        for td in tr.select("td.sym"):
            a = td.find("a")
            div = td.find("div")
            if a is None or div is None:
                continue
            parts = [s.strip() for s in div.get_text("\n").split("\n") if s.strip()]
            act_txt = next((p for p in parts if re.match(r"(Buy|Add|Reduce|Sell)\b", p)), "")
            port = next((D._num(p.split(":")[-1]) for p in parts if p.startswith("Change to portfolio")), None)
            m = re.search(r"(-?[\d.]+)%", act_txt)
            kind = act_txt.split(" ")[0] if act_txt else ""
            rows.append({"manager": mgr, "period": period, "ticker": a.get_text(strip=True).replace(".", "-"),
                         "name": parts[0] if parts else "", "action_en": kind,
                         "action": {"Buy": "신규 매수", "Add": "추가 매수", "Reduce": "일부 매도", "Sell": "전량 매도"}.get(kind, kind),
                         "pct": float(m.group(1)) if m else None, "port": port,
                         "side": "buy" if kind in ("Buy", "Add") else "sell"})
    return pd.DataFrame(rows)


def dataroma_new_buys(top: int = 20) -> pd.DataFrame:
    """이번 분기 신규 편입 — 신규 매수한 대가 수 · 포트폴리오 영향 합계."""
    a = dataroma_activity()
    if a is None or a.empty:
        return pd.DataFrame()
    b = a[a["action_en"] == "Buy"]
    if b.empty:
        return pd.DataFrame()
    g = b.groupby("ticker").agg(name=("name", "first"), n=("manager", "nunique"), port=("port", "sum"),
                                managers=("manager", lambda s: ", ".join(dict.fromkeys(s))))
    return g.sort_values(["n", "port"], ascending=False).head(top).reset_index()


def dataroma_big_adds(top: int = 20) -> pd.DataFrame:
    """포트폴리오 비중을 가장 크게 늘린 매수 (신규+추가), 포트폴리오 영향% 순."""
    a = dataroma_activity()
    if a is None or a.empty:
        return pd.DataFrame()
    b = a[a["side"] == "buy"].dropna(subset=["port"])
    return b.sort_values("port", ascending=False).head(top).reset_index(drop=True)


def dataroma_grand() -> pd.DataFrame:
    return D.dataroma_grand_portfolio()


# ---------------------------------------------------------------------------
# 🇺🇸 5. 오늘 큰 돈이 몰린 종목 (야후 most_actives — 거래대금 · 평소 대비 거래량)
# ---------------------------------------------------------------------------

@cache(120)
def us_big_money(min_mcap: float = 5e9) -> pd.DataFrame:
    """ticker/name/price/chg/volume/avg_vol/vol_ratio/dollar_vol/mcap/state/time.
    vol_ratio = 오늘 거래량 ÷ 3개월 평균, dollar_vol = 가격 × 거래량."""
    js = _json("https://query1.finance.yahoo.com/v1/finance/screener/predefined/saved?scrIds=most_actives&count=250",
               "https://finance.yahoo.com/", timeout=10)
    try:
        quotes = js["finance"]["result"][0]["quotes"]
    except Exception:
        return pd.DataFrame()
    rows = []
    for q in quotes:
        px, vol = q.get("regularMarketPrice"), q.get("regularMarketVolume")
        avg = q.get("averageDailyVolume3Month") or q.get("averageDailyVolume10Day")
        mcap = q.get("marketCap") or 0
        if not px or not vol or mcap < min_mcap or q.get("quoteType", "EQUITY") != "EQUITY":
            continue
        rows.append({"ticker": str(q.get("symbol")).replace(".", "-"), "name": q.get("shortName") or q.get("longName"),
                     "price": px, "chg": q.get("regularMarketChangePercent"), "volume": vol, "avg_vol": avg,
                     "vol_ratio": vol / avg if avg else None, "dollar_vol": px * vol, "mcap": mcap,
                     "state": q.get("marketState"), "time": q.get("regularMarketTime")})
    df = pd.DataFrame(rows)
    return df.sort_values("dollar_vol", ascending=False).reset_index(drop=True) if len(df) else df


# ---------------------------------------------------------------------------
# 병렬 수집 — 느린 출처 하나가 화면 전체를 막지 않도록
# ---------------------------------------------------------------------------

_POOL = ThreadPoolExecutor(max_workers=16, thread_name_prefix="smartmoney")


def gather(jobs: dict, timeout: float = 10) -> dict:
    """{이름: (함수, 인자...)} 를 동시에 실행. timeout 안에 못 끝난 것은 None (백그라운드에서 계속 받아 캐시에 저장)."""
    futs = {name: _POOL.submit(spec[0], *spec[1:]) for name, spec in jobs.items()}
    wait(list(futs.values()), timeout=timeout)
    out = {}
    for name, f in futs.items():
        try:
            out[name] = f.result() if f.done() else None
        except Exception:  # noqa: BLE001
            out[name] = None
    return out


def kr_snapshot(timeout: float = 8) -> dict:
    jobs = {}
    for mk in ("KOSPI", "KOSDAQ"):
        jobs[f"now_{mk}"] = (kr_flow_now, mk)
        jobs[f"daily_{mk}"] = (kr_flow_daily, mk, 20)
        for inv in ("외국인", "기관"):
            jobs[f"rank_{inv}_{mk}"] = (kr_rank, inv, mk, "오늘", 40)
    return gather(jobs, timeout)


def us_insider_both() -> dict:
    """OpenInsider 는 동시 요청에 약해 한 작업 안에서 순서대로 받는다."""
    return {"cluster": us_cluster_buys(), "top": us_insider_top_buys()}


def us_snapshot(timeout: float = 10) -> dict:
    return gather({"insider": (us_insider_both,),
                   "bought": (dataroma_most_bought,), "sold": (dataroma_most_sold,),
                   "activity": (dataroma_activity,), "grand": (dataroma_grand,),
                   "big": (us_big_money,)}, timeout)

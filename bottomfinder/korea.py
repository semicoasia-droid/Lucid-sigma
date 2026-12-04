"""한국 주식 데이터 (네이버 증권 모바일 API).

- 종목 검색/코드 변환 (삼성전자 → 005930.KS)
- 실시간 시세, PER/PBR/EPS/추정EPS/배당, 컨센서스 목표가
- 연간·분기 실적 (EPS 이력 + 컨센서스)
- 외국인·기관·개인 순매수 수급, 외국인 보유율
- 증권사 리포트 제목(상향/하향 키워드), 공시, 뉴스
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import data as D

NAVER = "https://m.stock.naver.com/api"


def _n(s) -> float | None:
    if s is None:
        return None
    s = re.sub(r"[^0-9.\-+]", "", str(s).replace(",", ""))
    try:
        return float(s)
    except ValueError:
        return None


def is_korean_code(t: str) -> bool:
    return bool(re.fullmatch(r"[0-9A-Z]{6}", t)) and any(ch.isdigit() for ch in t[:3])


def code_of(ticker: str) -> str:
    return ticker.split(".")[0]


@D.ttl_cache(3600 * 12)
def search(query: str) -> list[dict]:
    r = D._get(f"https://ac.stock.naver.com/ac?q={query}&target=stock")
    if r is None:
        return []
    try:
        return [x for x in r.json().get("items", []) if x.get("nationCode") == "KOR"]
    except Exception:
        return []


@D.ttl_cache(3600 * 12)
def resolve(user_input: str) -> str:
    """'삼성전자' / '005930' / '005930.KS' → yfinance 티커 ('005930.KS'). 해외 티커는 그대로."""
    t = user_input.strip()
    if not t:
        return t
    if re.search(r"[가-힣]", t):
        items = search(t)
        if not items:
            return t
        it = items[0]
        return f"{it['code']}.{'KQ' if it.get('typeCode') == 'KOSDAQ' else 'KS'}"
    u = t.upper()
    if is_korean_code(u):
        b = basic(u)
        sosok = (b or {}).get("sosok", "0")
        return f"{u}.{'KQ' if str(sosok) == '1' else 'KS'}"
    return u


def is_korean(ticker: str) -> bool:
    return ticker.upper().endswith((".KS", ".KQ"))


@D.ttl_cache(60)
def basic(code: str) -> dict:
    r = D._get(f"{NAVER}/stock/{code}/basic")
    try:
        return r.json() if r is not None else {}
    except Exception:
        return {}


def live_price(code: str) -> float | None:
    return _n(basic(code).get("closePrice"))


@D.ttl_cache(1800)
def integration(code: str) -> dict:
    r = D._get(f"{NAVER}/stock/{code}/integration")
    try:
        return r.json() if r is not None else {}
    except Exception:
        return {}


def key_stats(code: str) -> dict:
    j = integration(code)
    out = {"name": j.get("stockName")}
    for x in j.get("totalInfos", []):
        out[x["code"]] = _n(x.get("value"))
    ci = j.get("consensusInfo") or {}
    out["target_mean"] = _n(ci.get("priceTargetMean"))
    out["recomm_mean"] = _n(ci.get("recommMean"))
    out["researches"] = j.get("researches") or []
    out["peers"] = j.get("industryCompareInfo") or []
    return out


@D.ttl_cache(3600 * 6)
def finance(code: str, period: str = "annual") -> pd.DataFrame:
    """행=항목(매출액, 영업이익, EPS, PER …), 열=기간. 컨센서스 열은 이름 끝에 'E'."""
    r = D._get(f"{NAVER}/stock/{code}/finance/{period}")
    if r is None:
        return pd.DataFrame()
    try:
        fi = r.json()["financeInfo"]
    except Exception:
        return pd.DataFrame()
    cols = [(t["key"], t["title"].rstrip(".") + ("E" if t["isConsensus"] == "Y" else "")) for t in fi["trTitleList"]]
    rows = {}
    for row in fi["rowList"]:
        rows[row["title"]] = {title: _n(row["columns"].get(key, {}).get("value")) for key, title in cols}
    return pd.DataFrame(rows).T[[c[1] for c in cols]]


@D.ttl_cache(1800)
def investor_trend(code: str, days: int = 60) -> pd.DataFrame:
    """일별 외국인/기관/개인 순매수 수량, 외국인 보유율."""
    rows = []
    for page in range(1, (days // 20) + 2):
        r = D._get(f"{NAVER}/stock/{code}/trend?pageSize=20&page={page}")
        if r is None:
            break
        try:
            js = r.json()
        except Exception:
            break
        if not js:
            break
        for x in js:
            rows.append({
                "date": pd.to_datetime(x["bizdate"]),
                "foreign": _n(x.get("foreignerPureBuyQuant")),
                "institution": _n(x.get("organPureBuyQuant")),
                "individual": _n(x.get("individualPureBuyQuant")),
                "foreign_ratio": _n(x.get("foreignerHoldRatio")),
                "close": _n(x.get("closePrice")),
                "volume": _n(x.get("accumulatedTradingVolume")),
            })
        if len(rows) >= days:
            break
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).drop_duplicates("date").set_index("date").sort_index()


@D.ttl_cache(1800)
def disclosures(code: str, n: int = 15) -> pd.DataFrame:
    r = D._get(f"{NAVER}/stock/{code}/disclosure?pageSize={n}&page=1")
    try:
        return pd.DataFrame(r.json())[["datetime", "title"]] if r is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


@D.ttl_cache(1800)
def news(code: str, n: int = 15) -> pd.DataFrame:
    r = D._get(f"{NAVER}/news/stock/{code}?pageSize={n}&page=1")
    if r is None:
        return pd.DataFrame()
    try:
        rows = []
        for grp in r.json():
            for it in grp.get("items", []):
                rows.append({"datetime": it["datetime"], "source": it.get("officeName"), "title": it.get("titleFull") or it.get("title"),
                             "url": it.get("mobileNewsUrl")})
        return pd.DataFrame(rows)
    except Exception:
        return pd.DataFrame()


@D.ttl_cache(600)
def kospi_flow() -> dict:
    out = {}
    for idx in ("KOSPI", "KOSDAQ"):
        r = D._get(f"{NAVER}/index/{idx}/trend")
        try:
            j = r.json()
            out[idx] = {"개인": _n(j.get("personalValue")), "외국인": _n(j.get("foreignValue")), "기관": _n(j.get("institutionalValue"))}
        except Exception:
            pass
    return out


# ---------------------------------------------------------------------------
# 파생 지표
# ---------------------------------------------------------------------------

UP_WORDS = ("상향", "서프라이즈", "호실적", "최대 실적", "사상 최대", "턴어라운드", "저평가", "매수 기회", "세일", "반등", "재평가", "개선")
DOWN_WORDS = ("하향", "쇼크", "부진", "둔화", "악화", "실망", "감익", "피크아웃", "눈높이 낮", "적자")


def research_tone(researches: list[dict], days: int = 90) -> dict:
    """최근 증권사 리포트 제목의 상향/하향 키워드 → 어닝 리비전 대용 지표."""
    cut = pd.Timestamp.today() - pd.Timedelta(days=days)
    up = down = n = 0
    for r in researches:
        try:
            d = pd.to_datetime(r.get("wdt"))
        except Exception:
            continue
        if d < cut:
            continue
        n += 1
        t = r.get("tit", "")
        up += any(w in t for w in UP_WORDS)
        down += any(w in t for w in DOWN_WORDS)
    return {"n": n, "up": up, "down": down}


def annual_eps_series(code: str) -> pd.Series:
    """실적 확정 연도의 EPS (컨센서스 제외). 인덱스 = 회계연도 말."""
    f = finance(code, "annual")
    if f.empty or "EPS" not in f.index:
        return pd.Series(dtype=float)
    s = f.loc["EPS"]
    s = s[[c for c in s.index if not c.endswith("E")]].dropna()
    s.index = pd.to_datetime([c.replace(".", "-") + "-28" for c in s.index])
    return s.sort_index()


def flow_summary(tr: pd.DataFrame) -> dict | None:
    if tr.empty or len(tr) < 10:
        return None
    vol20 = tr["volume"].iloc[-20:].sum() or np.nan
    f5, f20 = tr["foreign"].iloc[-5:].sum(), tr["foreign"].iloc[-20:].sum()
    i5, i20 = tr["institution"].iloc[-5:].sum(), tr["institution"].iloc[-20:].sum()
    smart20 = (f20 + i20) / vol20
    px_chg20 = tr["close"].iloc[-1] / tr["close"].iloc[-min(20, len(tr))] - 1
    return {"f5": f5, "f20": f20, "i5": i5, "i20": i20, "smart20_ratio": smart20, "px_chg20": px_chg20,
            "foreign_ratio": tr["foreign_ratio"].iloc[-1],
            "foreign_ratio_chg": tr["foreign_ratio"].iloc[-1] - tr["foreign_ratio"].iloc[0]}

"""전문가 지표 데이터 — 금리 확률(FedWatch 방식) · 한국 증시 자금 · 심리/경기 · 상대강도 · F-스코어 · 코인 청산.

모든 공개 함수는 예외를 던지지 않는다. 실패하면 None / 빈 dict / 빈 DataFrame 을 돌려준다. Streamlit 을 쓰지 않는다.

출처 (모두 무료, API 키 불필요)
- 연방기금 30일 선물 (ZQ*.CBT)      : Yahoo Finance — 내재금리 = 100 − 가격, CME FedWatch 계산법(회의 달 일수 가중)
- 기준금리 목표 범위 · 실효금리       : FRED DFEDTARU / DFEDTARL / DFF
- FOMC 일정                          : data/econ_calendar.json (kind == "fomc")
- 고객예탁금 · 신용융자 잔고          : stock.naver.com /api/domestic/market/trendDeposit (금융투자협회 집계, 단위 억원, 하루 늦게 반영)
- 공매도                              : KRX 정보데이터시스템 — 2025년부터 로그인 필수가 되어 무료·무로그인 조회 불가(시도 후 None)
- AAII 개인투자자 심리                : aaii.com/sentimentsurvey/sent_results (주간, 목요일 발표, 최근 약 20주)
- 구리/금 · 미 10년물 · MOVE · VIX    : Yahoo Finance (HG=F, GC=F, ^TNX, ^MOVE, ^VIX)
- 상대강도(RS) 등급                   : deepscan 가격 캐시(.price_cache.pkl, 약 1,200종목 2년 일봉) — 인터넷 없이 계산
- 피오트로스키 F-스코어               : Yahoo Finance 연간 손익·재무상태·현금흐름표
- 코인 청산 · 롱숏비율 · 미결제약정   : OKX 공개 API (청산 내역, rubik 통계) · 바이낸스 롱숏비율(접속되면)
"""
from __future__ import annotations

import calendar
import io
import json
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from . import data as D

ROOT = Path(__file__).resolve().parent.parent
CALENDAR = ROOT / "data" / "econ_calendar.json"
KST = timezone(timedelta(hours=9))
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
       "Chrome/131.0 Safari/537.36")
_YF_LOCK = threading.Lock()          # yf.download 은 전역 상태를 공유 → 동시에 한 번만


def _json(url: str, referer: str | None = None, timeout: float = 10, headers: dict | None = None):
    try:
        h = {"User-Agent": _UA, "Accept": "application/json"}
        if referer:
            h["Referer"] = referer
        if headers:
            h.update(headers)
        r = requests.get(url, headers=h, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception:  # noqa: BLE001
        return None


def _f(x) -> float | None:
    if x is None:
        return None
    try:
        v = float(str(x).replace(",", "").replace("%", "").replace("+", ""))
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) or math.isinf(v) else v


def _empty(v) -> bool:
    if v is None:
        return True
    if isinstance(v, (pd.DataFrame, pd.Series, dict, list, tuple)):
        return len(v) == 0
    return False


def _safe(fn):
    """예외 → None. (캐시 데코레이터 안쪽에 둔다)"""
    def wrapper(*a, **k):
        try:
            return fn(*a, **k)
        except Exception:  # noqa: BLE001
            return None
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    wrapper.__wrapped__ = fn
    return wrapper


def _retry_empty(cached):
    """인자 없는 캐시 함수: 결과가 비면 캐시를 비워 다음 호출에서 바로 다시 받는다."""
    def wrapper(*a, **k):
        v = cached(*a, **k)
        if _empty(v):
            try:
                cached.cache_clear()
            except Exception:  # noqa: BLE001
                pass
        return v
    wrapper.__name__ = getattr(cached, "__name__", "f")
    wrapper.__doc__ = getattr(cached, "__doc__", "")
    wrapper.cache_clear = getattr(cached, "cache_clear", lambda: None)
    return wrapper


def _series_last(s: pd.Series | None) -> tuple[float | None, pd.Timestamp | None]:
    if s is None or len(s) == 0:
        return None, None
    s = s.dropna()
    if s.empty:
        return None, None
    return float(s.iloc[-1]), pd.Timestamp(s.index[-1])


# ===========================================================================
# 1. FedWatch 방식 금리 확률
# ===========================================================================

_MONTH_CODE = "FGHJKMNQUVXZ"


def _zq_ticker(y: int, m: int) -> str:
    return f"ZQ{_MONTH_CODE[m - 1]}{y % 100:02d}.CBT"


def fomc_meetings(after: date | None = None, n: int = 8) -> list[date]:
    """다가오는 FOMC 금리 결정일 (econ_calendar.json, kind == 'fomc'). 오늘 회의도 포함."""
    after = after or datetime.now(KST).date()
    try:
        ev = json.loads(CALENDAR.read_text(encoding="utf-8")).get("events", [])
    except Exception:  # noqa: BLE001
        return []
    out = set()
    for e in ev:
        kind, title = str(e.get("kind", "")), str(e.get("title", ""))
        if kind != "fomc" and not ("FOMC" in title and "의사록" not in title and kind != "fomc_minutes"):
            continue
        try:
            d = date.fromisoformat(str(e.get("date"))[:10])
        except ValueError:
            continue
        if d >= after:
            out.add(d)
    return sorted(out)[:n]


@D.ttl_cache(900)
@_safe
def _zq_prices(months: tuple) -> dict:
    """{(y, m): (price, last_date)} — 야후 연방기금 선물 종가."""
    import yfinance as yf
    tks = {_zq_ticker(y, m): (y, m) for y, m in months}
    with _YF_LOCK:
        df = yf.download(list(tks), period="10d", interval="1d", progress=False, auto_adjust=False, threads=True)
    if df is None or df.empty:
        return {}
    close = df["Close"] if isinstance(df.columns, pd.MultiIndex) else df[["Close"]].rename(columns={"Close": list(tks)[0]})
    out = {}
    for tk, ym in tks.items():
        if tk not in close:
            continue
        s = close[tk].dropna()
        if len(s):
            out[ym] = (float(s.iloc[-1]), pd.Timestamp(s.index[-1]).tz_localize(None) if pd.Timestamp(s.index[-1]).tzinfo
                       else pd.Timestamp(s.index[-1]))
    return out


def _add_month(y: int, m: int, k: int = 1) -> tuple[int, int]:
    m2 = m - 1 + k
    return y + m2 // 12, m2 % 12 + 1


def _step_dist(delta_steps: float) -> dict[int, float]:
    """기대 변화(25bp 단위) → 인접 두 칸 확률 (CME 이진 분해)."""
    k = math.floor(delta_steps + 1e-9)
    f = delta_steps - k
    if f < 1e-6:
        return {k: 1.0}
    return {k: 1 - f, k + 1: f}


def _convolve(a: dict[int, float], b: dict[int, float]) -> dict[int, float]:
    out: dict[int, float] = {}
    for i, p in a.items():
        for j, q in b.items():
            out[i + j] = out.get(i + j, 0.0) + p * q
    return {k: v for k, v in out.items() if v > 1e-6}


@D.ttl_cache(900)
def fedwatch(n_meetings: int = 4) -> dict | None:
    """다음 FOMC 회의별 인하/동결/인상 확률과 시장 내재 금리 경로.

    반환 {
      "target": (하단, 상단), "effr": 실효금리, "effr_date": Timestamp, "asof": 선물 종가 날짜,
      "meetings": [{"date": date, "exp_change_bp": 이번 회의 기대 변화(bp), "implied_effr": 회의 후 내재 실효금리,
                    "implied_mid": 내재 목표 중간값, "cut": %, "hold": %, "hike": %  (현재 목표 대비 누적),
                    "move": {스텝: 확률%}  (이번 회의만), "dist": {스텝: 확률%} (현재 대비 누적),
                    "top": (하단, 상단, 확률%)  가장 가능성 큰 목표 범위}],
      "path": DataFrame[month, implied_rate, ticker] 월별 내재금리, "source": str }
    선물을 못 받으면 None.
    """
    try:
        return _fedwatch(n_meetings)
    except Exception:  # noqa: BLE001
        return None


def _fedwatch(n_meetings: int) -> dict | None:
    today = datetime.now(KST).date()
    upper, ud = _series_last(D.fred("DFEDTARU"))
    lower, _ = _series_last(D.fred("DFEDTARL"))
    effr, ed = _series_last(D.fred("DFF"))
    if upper is None or lower is None:
        return None
    mid = (upper + lower) / 2
    if effr is None:
        effr = mid + 0.08
    meets = fomc_meetings(today, 10)
    months = [_add_month(today.year, today.month, k) for k in range(0, 15)]
    px = _zq_prices(tuple(months)) or {}
    if not px:
        return None
    rate = {ym: 100.0 - p for ym, (p, _) in px.items()}
    asof = max(d for _, d in px.values())
    meet_months = {(d.year, d.month) for d in meets}

    pre = effr
    cum: dict[int, float] = {0: 1.0}
    rows = []
    for d in meets:
        ym = (d.year, d.month)
        if ym not in rate:
            break
        n_days = calendar.monthrange(d.year, d.month)[1]
        d1 = d.day                    # 결정일까지는 이전 금리 (다음 날부터 적용)
        d2 = n_days - d1
        nxt = _add_month(d.year, d.month)
        if nxt in rate and nxt not in meet_months:
            post = rate[nxt]          # 다음 달에 회의가 없으면 다음 달 계약이 회의 후 금리 그대로
        elif d2 >= 1:
            post = (rate[ym] - pre * d1 / n_days) / (d2 / n_days)
        elif nxt in rate:
            post = rate[nxt]
        else:
            break
        delta = post - pre
        move = _step_dist(delta / 0.25)
        cum = _convolve(cum, move)
        cut = sum(p for s, p in cum.items() if s < 0)
        hike = sum(p for s, p in cum.items() if s > 0)
        hold = cum.get(0, 0.0)
        s_top = max(cum, key=cum.get)
        rows.append({"date": d, "exp_change_bp": delta * 100, "implied_effr": post,
                     "implied_mid": post - (effr - mid), "cut": cut * 100, "hold": hold * 100, "hike": hike * 100,
                     "move": {k: v * 100 for k, v in sorted(move.items())},
                     "dist": {k: v * 100 for k, v in sorted(cum.items())},
                     "top": (lower + 0.25 * s_top, upper + 0.25 * s_top, cum[s_top] * 100)})
        pre = post
        if len(rows) >= n_meetings:
            break
    if not rows:
        return None
    path = pd.DataFrame([{"month": pd.Timestamp(y, m, 1), "implied_rate": rate[(y, m)], "ticker": _zq_ticker(y, m)}
                         for (y, m) in sorted(rate)])
    return {"target": (lower, upper), "effr": effr, "effr_date": ed, "target_date": ud, "asof": asof,
            "meetings": rows, "path": path,
            "source": "Yahoo Finance 연방기금 30일 선물(ZQ) · FRED 목표금리/실효금리 · CME FedWatch 계산법"}


# ===========================================================================
# 2. 한국 증시 자금 — 고객예탁금 · 신용융자 · 공매도
# ===========================================================================

NAVER_STOCK = "https://stock.naver.com"


def _deposit_page(page: int, size: int = 100) -> list:
    js = _json(f"{NAVER_STOCK}/api/domestic/market/trendDeposit?startIdx={page}&pageSize={size}",
               NAVER_STOCK + "/market/stock/kr/deposit")
    return (js or {}).get("content") or [] if isinstance(js, dict) else []


@D.ttl_cache(1800)
@_safe
def _kr_deposit(pages: int) -> pd.DataFrame:
    with ThreadPoolExecutor(min(pages, 6)) as ex:
        res = list(ex.map(_deposit_page, range(pages)))
    rows = []
    for lst in res:
        for x in lst:
            d = pd.to_datetime(str(x.get("bizdate")), format="%Y%m%d", errors="coerce")
            dep, cr = _f(x.get("customerDeposit")), _f(x.get("creditLoan"))
            if pd.isna(d) or not dep:
                continue
            rows.append({"date": d, "deposit": dep * 1e8, "credit": (cr or 0) * 1e8,
                         "fund_stock": (_f(x.get("beneficiaryCertificateStock")) or 0) * 1e8})
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).drop_duplicates("date").set_index("date").sort_index()
    df["ratio"] = df["credit"] / df["deposit"] * 100
    return df


def kr_deposit(pages: int = 3) -> pd.DataFrame:
    """일별 고객예탁금·신용융자 잔고 (원) + ratio = 신용/예탁금(%). pages×100 거래일 (기본 약 1.2년).
    index = 날짜(오름차순). 실패 시 빈 DataFrame."""
    v = _kr_deposit(pages)
    if _empty(v):
        try:
            _kr_deposit.cache_clear()
        except Exception:  # noqa: BLE001
            pass
        return pd.DataFrame()
    return v


def kr_money_summary() -> dict | None:
    """{"date", "deposit", "credit", "ratio", "deposit_chg_20d"(%), "credit_chg_20d"(%), "ratio_pct_rank"(0~100, 기간 내 위치),
        "ratio_min", "ratio_max", "level": '과열'|'주의'|'보통'|'위축', "text": 한 줄 해석, "source"}"""
    df = kr_deposit()
    if df is None or df.empty or len(df) < 25:
        return None
    last = df.iloc[-1]
    r = df["ratio"]
    rank = float((r < r.iloc[-1]).mean() * 100)
    dchg = (df["deposit"].iloc[-1] / df["deposit"].iloc[-21] - 1) * 100
    cchg = (df["credit"].iloc[-1] / df["credit"].iloc[-21] - 1) * 100
    if rank >= 85:
        level, text = "과열", "빚투(신용) 비중이 1년 중 최상단 — 급락 시 반대매매 위험"
    elif rank >= 60:
        level, text = "주의", "신용 비중이 평균보다 높은 편 — 레버리지 쏠림 주의"
    elif rank >= 20:
        level, text = "보통", "신용 비중이 1년 평균 수준"
    else:
        level, text = "위축", "신용 비중이 1년 중 최하단 — 레버리지 정리, 과열과는 거리"
    if dchg > 5 and level in ("보통", "위축"):
        text += " · 예탁금 유입 증가(대기자금 ↑)"
    elif dchg < -5:
        text += " · 예탁금 감소(대기자금 이탈)"
    return {"date": df.index[-1], "deposit": float(last["deposit"]), "credit": float(last["credit"]),
            "ratio": float(last["ratio"]), "deposit_chg_20d": float(dchg), "credit_chg_20d": float(cchg),
            "ratio_pct_rank": rank, "ratio_min": float(r.min()), "ratio_max": float(r.max()),
            "level": level, "text": text, "n_days": len(df),
            "source": "네이버페이 증권 증시자금동향 (금융투자협회 집계, 전 영업일 기준)"}


# --- 공매도 (KRX) ----------------------------------------------------------
# KRX 정보데이터시스템(data.krx.co.kr)은 2025년부터 통계 조회에 로그인을 요구한다 ("LOGOUT" 응답).
# 무료·무로그인 대체 출처(네이버/다음/FnGuide)를 찾지 못해, KRX 를 한 번 시도하고 실패하면 1시간 동안 건너뛴다.

_KRX = "https://data.krx.co.kr"
_KRX_DOWN_UNTIL = [0.0]
_KRX_STATUS = {"reason": ""}


def _krx(bld: str, **params) -> list | None:
    if time.time() < _KRX_DOWN_UNTIL[0]:
        return None
    try:
        r = requests.post(f"{_KRX}/comm/bldAttendant/getJsonData.cmd", data={"bld": bld, **params},
                          headers={"User-Agent": _UA, "Referer": f"{_KRX}/contents/MDC/MDI/mdiLoader/index.cmd",
                                   "X-Requested-With": "XMLHttpRequest"}, timeout=6)
        txt = r.text.strip()
        if r.status_code != 200 or txt.upper().startswith("LOGOUT"):
            _KRX_STATUS["reason"] = "KRX 정보데이터시스템이 로그인을 요구합니다 (무료 무로그인 조회 불가)"
            _KRX_DOWN_UNTIL[0] = time.time() + 3600
            return None
        js = r.json()
    except Exception:  # noqa: BLE001
        _KRX_STATUS["reason"] = "KRX 접속 실패"
        _KRX_DOWN_UNTIL[0] = time.time() + 900
        return None
    for k in ("OutBlock_1", "output", "block1"):
        if isinstance(js.get(k), list):
            return js[k]
    return None


def krx_status() -> str:
    """공매도 데이터를 못 받은 이유 (화면 안내용)."""
    return _KRX_STATUS["reason"] or "KRX 공매도 통계는 로그인이 필요해 무료로 받을 수 없습니다"


@D.ttl_cache(1800)
@_safe
def kr_short_market() -> dict | None:
    """시장별 공매도 거래대금·비중. {"KOSPI": {"date", "short_value", "total_value", "ratio"}, "KOSDAQ": {...}} 또는 None.
    (현재 KRX 로그인 필수로 대부분 None — krx_status() 로 이유 확인)"""
    end = datetime.now(KST)
    start = end - timedelta(days=14)
    out = {}
    for mk, mid in (("KOSPI", "STK"), ("KOSDAQ", "KSQ")):
        rows = _krx("dbms/MDC/STAT/srt/MDCSTAT30401", mktId=mid, strtDd=f"{start:%Y%m%d}", endDd=f"{end:%Y%m%d}")
        if not rows:
            continue
        x = rows[0]
        sv = _f(x.get("CVSRTSELL_TRDVAL") or x.get("SRTSELL_TRDVAL"))
        tv = _f(x.get("ACC_TRDVAL") or x.get("TRDVAL"))
        out[mk] = {"date": x.get("TRD_DD"), "short_value": sv, "total_value": tv,
                   "ratio": _f(x.get("TRDVAL_WT")) or (sv / tv * 100 if sv and tv else None)}
    return out or None


@D.ttl_cache(1800)
@_safe
def _isin(code: str) -> str | None:
    js = _json(f"{NAVER_STOCK}/api/stockSecurity/items/v2/domestic/{code}/profile", NAVER_STOCK + "/")
    return (js or {}).get("isinCode")


@D.ttl_cache(1800)
@_safe
def kr_short(ticker: str) -> dict | None:
    """종목별 최근 공매도. {"ticker", "date", "short_qty", "short_value", "short_ratio"(거래대금 대비 %),
    "balance_qty", "balance_value", "balance_ratio"(시총 대비 %), "history": DataFrame, "source"} 또는 None.
    한국 종목(.KS/.KQ/6자리)만. 현재 KRX 로그인 필수로 대부분 None — krx_status() 참고."""
    code = str(ticker).split(".")[0].upper()
    if not re.fullmatch(r"[0-9A-Z]{6}", code):
        return None
    if time.time() < _KRX_DOWN_UNTIL[0]:
        return None
    isin = _isin(code)
    if not isin:
        return None
    end = datetime.now(KST)
    start = end - timedelta(days=45)
    rows = _krx("dbms/MDC/STAT/srt/MDCSTAT30102", isuCd=isin, strtDd=f"{start:%Y%m%d}", endDd=f"{end:%Y%m%d}")
    if not rows:
        return None
    hist = pd.DataFrame([{"date": pd.to_datetime(x.get("TRD_DD"), errors="coerce"),
                          "short_qty": _f(x.get("CVSRTSELL_TRDVOL")), "short_value": _f(x.get("CVSRTSELL_TRDVAL")),
                          "short_ratio": _f(x.get("TRDVAL_WT") or x.get("TRDVOL_WT"))} for x in rows]).dropna(subset=["date"])
    if hist.empty:
        return None
    hist = hist.set_index("date").sort_index()
    bal = _krx("dbms/MDC/STAT/srt/MDCSTAT30502", isuCd=isin, strtDd=f"{start:%Y%m%d}", endDd=f"{end:%Y%m%d}") or []
    b0 = bal[0] if bal else {}
    last = hist.iloc[-1]
    return {"ticker": ticker, "date": hist.index[-1], "short_qty": last["short_qty"], "short_value": last["short_value"],
            "short_ratio": last["short_ratio"], "balance_qty": _f(b0.get("BAL_QTY")), "balance_value": _f(b0.get("BAL_AMT")),
            "balance_ratio": _f(b0.get("BAL_RTO")), "history": hist, "source": "KRX 정보데이터시스템"}


# ===========================================================================
# 3. 심리 · 경기 — AAII · 구리/금 · MOVE
# ===========================================================================

AAII_HIST = {"bull": 37.5, "neutral": 31.5, "bear": 31.0}   # AAII 1987년~ 장기 평균 (%)


@D.ttl_cache(3600 * 3)
@_safe
def _aaii() -> dict | None:
    r = D._get("https://www.aaii.com/sentimentsurvey/sent_results", timeout=15, headers={"User-Agent": _UA})
    if r is None:
        return None
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(r.text, "lxml")
    raw = []
    for table in soup.find_all("table"):
        if "Bullish" not in table.get_text(" "):
            continue
        for tr in table.find_all("tr"):
            tds = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
            if len(tds) >= 4 and re.match(r"^[A-Z][a-z]{2}\s+\d{1,2}$", tds[0]):
                raw.append(tds[:4])
        if raw:
            break
    if not raw:
        return None
    rows, today = [], datetime.now(KST).date()
    year, prev_m = today.year, None
    for tds in raw:
        x = {"bullish": tds[1], "neutral": tds[2], "bearish": tds[3]}
        txt = tds[0].strip()
        try:
            dt = datetime.strptime(f"{txt} {year}", "%b %d %Y").date()
        except ValueError:
            continue
        if prev_m is not None and dt.month > prev_m:          # 표는 최신순 → 달이 커지면 전년도
            year -= 1
            dt = dt.replace(year=year)
        if dt > today + timedelta(days=2):
            year -= 1
            dt = dt.replace(year=year)
        prev_m = dt.month
        rows.append({"date": pd.Timestamp(dt), "bull": _f(x.get("bullish")), "neutral": _f(x.get("neutral")),
                     "bear": _f(x.get("bearish"))})
    df = pd.DataFrame(rows).dropna()
    if df.empty:
        return None
    df = df.drop_duplicates("date").set_index("date").sort_index()
    df["spread"] = df["bull"] - df["bear"]
    return {"history": df}


def aaii() -> dict | None:
    """{"date", "bull", "neutral", "bear", "spread", "spread_avg"(장기평균 6.5), "spread_chg"(전주 대비),
        "level", "text", "history": DataFrame[bull, neutral, bear, spread], "hist": 장기평균 dict, "source"}"""
    v = _aaii()
    if not v:
        try:
            _aaii.cache_clear()
        except Exception:  # noqa: BLE001
            pass
        return None
    df = v["history"]
    last = df.iloc[-1]
    sp = float(last["spread"])
    avg = AAII_HIST["bull"] - AAII_HIST["bear"]
    if sp >= 20 or last["bull"] >= 50:
        level, text = "과도한 낙관", "개인 강세 쏠림 — 역발상으로는 단기 경계 신호"
    elif sp >= avg + 5:
        level, text = "낙관", "강세 응답이 평균보다 많음"
    elif sp > -10:
        level, text = "중립", "강세·약세가 평균 범위"
    elif sp > -20:
        level, text = "비관", "약세 응답 우세 — 역발상 관점에선 긍정적으로 바뀌는 구간"
    else:
        level, text = "극단적 비관", "개인 공포 극단 — 역사적으로 중기 반등이 잦았던 구간"
    return {"date": df.index[-1], "bull": float(last["bull"]), "neutral": float(last["neutral"]),
            "bear": float(last["bear"]), "spread": sp, "spread_avg": avg,
            "spread_chg": float(sp - df["spread"].iloc[-2]) if len(df) > 1 else None,
            "level": level, "text": text, "history": df, "hist": AAII_HIST,
            "source": "AAII Sentiment Survey (주간, 목요일 발표)"}


@D.ttl_cache(1800)
@_safe
def copper_gold() -> dict | None:
    """구리/금 비율(×1000) 2년 + 미 10년물 금리.
    {"ratio", "ratio_chg_3m"(%), "trend": '상승'|'하락'|'횡보', "corr"(10년물과 60일 상관), "tnx", "tnx_chg_3m"(%p),
     "level", "text", "history": DataFrame[ratio, tnx, ratio_ma50], "date", "source"}"""
    hg, gc, tnx = D.history("HG=F", "2y"), D.history("GC=F", "2y"), D.history("^TNX", "2y")
    if hg.empty or gc.empty:
        return None
    df = pd.DataFrame({"hg": hg["close"], "gc": gc["close"]}).dropna()
    df["ratio"] = df["hg"] / df["gc"] * 1000
    if not tnx.empty:
        df = df.join(tnx["close"].rename("tnx"), how="left")
        df["tnx"] = df["tnx"].ffill()
    else:
        df["tnx"] = np.nan
    df["ratio_ma50"] = df["ratio"].rolling(50).mean()
    if len(df) < 70:
        return None
    r = df["ratio"]
    chg = (r.iloc[-1] / r.iloc[-64] - 1) * 100
    above = r.iloc[-1] > df["ratio_ma50"].iloc[-1]
    trend = "상승" if chg > 3 and above else "하락" if chg < -3 and not above else "횡보"
    tnx_last = _f(df["tnx"].iloc[-1])
    tnx_chg = _f(df["tnx"].iloc[-1] - df["tnx"].iloc[-64]) if df["tnx"].notna().sum() > 64 else None
    corr = _f(df["ratio"].pct_change().iloc[-60:].corr(df["tnx"].diff().iloc[-60:]))
    if trend == "상승":
        level, text = "경기 낙관", "구리(경기)가 금(안전)보다 강함 — 성장 기대 ↑, 금리 상승 압력"
    elif trend == "하락":
        level, text = "경기 비관", "금(안전)이 구리(경기)보다 강함 — 경기 둔화·위험회피 신호"
    else:
        level, text = "중립", "구리/금 비율 뚜렷한 방향 없음"
    if tnx_chg is not None and trend != "횡보":
        same = (trend == "상승") == (tnx_chg > 0)
        text += " · 10년물도 같은 방향" if same else " · 10년물과 엇갈림(금리 방향 재점검)"
    return {"ratio": float(r.iloc[-1]), "ratio_chg_3m": float(chg), "trend": trend, "corr": corr, "tnx": tnx_last,
            "tnx_chg_3m": tnx_chg, "level": level, "text": text, "history": df[["ratio", "ratio_ma50", "tnx"]],
            "date": df.index[-1], "source": "Yahoo Finance (HG=F 구리, GC=F 금, ^TNX 미 10년물)"}


@D.ttl_cache(900)
@_safe
def move_index() -> dict | None:
    """MOVE(채권 변동성)·VIX(주식 변동성) 1년.
    {"move", "move_chg_1m"(%), "move_pct_1y"(0~100), "vix", "move_vix"(비율), "level", "text",
     "history": DataFrame[move, vix], "date", "source"}"""
    mv, vx = D.history("^MOVE", "2y"), D.history("^VIX", "2y")
    if mv.empty:
        return None
    df = pd.DataFrame({"move": mv["close"]})
    if not vx.empty:
        df = df.join(vx["close"].rename("vix"), how="outer")
    else:
        df["vix"] = np.nan
    df = df.ffill().dropna(subset=["move"])
    df = df[df.index >= df.index[-1] - pd.Timedelta(days=370)]
    m = float(df["move"].iloc[-1])
    v = _f(df["vix"].iloc[-1])
    chg = float((m / df["move"].iloc[-22] - 1) * 100) if len(df) > 22 else None
    pct = float((df["move"] < m).mean() * 100)
    if m >= 130:
        level, text = "채권 공포", "국채 변동성 급등 — 신용경색·유동성 위험, 주식에도 부담"
    elif m >= 100:
        level, text = "불안", "채권 변동성 평균 이상 — 금리 급변 경계"
    elif m >= 80:
        level, text = "보통", "채권 시장 변동성 평이"
    else:
        level, text = "안정", "채권 변동성 낮음 — 위험자산에 우호적"
    ratio = m / v if v else None
    if ratio is not None and ratio > 6:
        text += " · 채권 불안이 주식(VIX)보다 큼"
    return {"move": m, "move_chg_1m": chg, "move_pct_1y": pct, "vix": v, "move_vix": ratio, "level": level,
            "text": text, "history": df, "date": df.index[-1], "source": "Yahoo Finance (^MOVE, ^VIX)"}


# ===========================================================================
# 4. 상대강도 (IBD/오닐식 RS 등급 1~99)
# ===========================================================================

RS_W = ((63, 0.4), (126, 0.2), (189, 0.2), (252, 0.2))
MARKET_KO = {"us": "미국", "kr": "한국", "jp": "일본", "cn": "중국", "hk": "홍콩", "crypto": "코인"}


def _rs_from_close(c: pd.Series) -> dict | None:
    c = c.dropna()
    c = c[c > 0]
    if len(c) < 130:
        return None
    last = float(c.iloc[-1])
    rets = {}
    for n, _ in RS_W:
        k = min(n, len(c) - 1)
        rets[n] = last / float(c.iloc[-1 - k]) - 1
    # 1년치가 없으면 있는 기간 가중치를 다시 나눈다
    avail = [(n, w) for n, w in RS_W if len(c) - 1 >= n] or [(63, 1.0)]
    wsum = sum(w for _, w in avail)
    score = sum(rets[n] * w for n, w in avail) / wsum
    return {"weighted": score, "ret_3m": rets[63] * 100, "ret_6m": rets[126] * 100, "ret_9m": rets[189] * 100,
            "ret_12m": rets[252] * 100, "price": last, "spark": [round(float(x), 4) for x in c.iloc[-60:].values]}


@D.ttl_cache(3600)
@_safe
def _rs_universe() -> dict:
    """{market: DataFrame[ticker, name, group, weighted, ret_*, price, spark, rating]} (가격 캐시 기반, 1시간 캐시)."""
    from .views import _prices as P
    prices, uni = P.prices(), P.universe()
    rows = []
    asof = None
    for t, df in prices.items():
        meta = uni.get(t)
        if not meta or df is None or df.empty or "close" not in df:
            continue
        c = df["close"]
        c = c[~c.index.duplicated(keep="last")]
        r = _rs_from_close(c)
        if r is None:
            continue
        d = c.index[-1]
        asof = d if asof is None or d > asof else asof
        rows.append({"ticker": t, "name": meta.get("name") or t, "market": meta.get("market", "us"),
                     "group": meta.get("group", ""), "last_date": d, **r})
    if not rows:
        return {}
    all_df = pd.DataFrame(rows)
    out = {}
    for mk, g in all_df.groupby("market"):
        g = g.copy()
        # 1년 넘게 멈춘 종목(상장폐지 등)은 제외
        g = g[g["last_date"] >= g["last_date"].max() - pd.Timedelta(days=10)]
        base = g[g["group"] != "ETF"]["weighted"].to_numpy() if (g["group"] != "ETF").sum() >= 20 else g["weighted"].to_numpy()
        srt = np.sort(base)
        g["rating"] = [_rating(srt, w) for w in g["weighted"]]
        g = g.sort_values("weighted", ascending=False).reset_index(drop=True)
        out[mk] = {"df": g, "dist": srt, "asof": g["last_date"].max()}
    return out


def _rating(sorted_vals: np.ndarray, w: float) -> int:
    n = len(sorted_vals)
    if n == 0:
        return 50
    below = np.searchsorted(sorted_vals, w, side="left")
    equal = np.searchsorted(sorted_vals, w, side="right") - below
    pct = (below + 0.5 * equal) / n
    return int(min(99, max(1, round(1 + 98 * pct))))


def _market_key(ticker: str) -> str:
    try:
        return D.market_of(ticker)
    except Exception:  # noqa: BLE001
        return "us"


@D.ttl_cache(1800)
def rs_rating(ticker: str) -> dict | None:
    """IBD 식 RS 등급. 가중수익률 = 40%×3개월 + 20%×6/9/12개월, 같은 시장(us/kr/jp/cn/hk/crypto) 가격 캐시 종목 대비 백분위.
    반환 {"ticker", "rating": 1~99, "market", "market_ko", "universe_n", "rank"(시장 내 순위, 캐시 종목일 때),
          "weighted"(%), "ret_3m", "ret_6m", "ret_9m", "ret_12m"(%), "asof": Timestamp, "in_universe": bool,
          "text": 한 줄 해석} — 실패 시 None."""
    try:
        t = str(ticker).strip().upper()
        if not t:
            return None
        uni = _rs_universe() or {}
        mk = _market_key(t)
        bucket = uni.get(mk)
        if not bucket:
            return None
        g = bucket["df"]
        hit = g[g["ticker"] == t]
        if len(hit):
            x = hit.iloc[0].to_dict()
            rank = int((bucket["dist"] > float(x["weighted"])).sum()) + 1   # 비교 모집단(ETF 제외) 안 순위
            in_u = True
        else:
            h = D.history(t, "2y")
            if h is None or h.empty:
                return None
            r = _rs_from_close(h["close"])
            if r is None:
                return None
            x = {**r, "rating": _rating(bucket["dist"], r["weighted"])}
            rank, in_u = int((bucket["dist"] > r["weighted"]).sum()) + 1, False
        rating = int(x["rating"])
        if rating >= 90:
            text = "시장 상위 10% 주도주 — 오닐식 매수 후보 기준(80+) 충족"
        elif rating >= 80:
            text = "강한 상대강도 — 시장보다 확실히 강함"
        elif rating >= 50:
            text = "시장 평균 이상"
        elif rating >= 30:
            text = "시장보다 약함"
        else:
            text = "하위권 — 추세 약세, 바닥 확인 전 신중"
        return {"ticker": t, "rating": rating, "market": mk, "market_ko": MARKET_KO.get(mk, mk),
                "universe_n": int(len(bucket["dist"])), "rank": rank, "weighted": float(x["weighted"]) * 100,
                "ret_3m": float(x["ret_3m"]), "ret_6m": float(x["ret_6m"]), "ret_9m": float(x["ret_9m"]),
                "ret_12m": float(x["ret_12m"]), "asof": bucket["asof"], "in_universe": in_u, "text": text}
    except Exception:  # noqa: BLE001
        return None


def rs_table(market: str = "us", exclude_etf: bool = True) -> pd.DataFrame:
    """시장별 RS 등급 표 (등급 내림차순). 열: ticker, name, group, rating, weighted(소수), ret_3m, ret_6m, ret_9m, ret_12m(%),
    price, spark(최근 60일 종가 list), last_date. market ∈ us/kr/jp/cn/hk/crypto. 실패 시 빈 DataFrame."""
    try:
        b = (_rs_universe() or {}).get(market)
        if not b:
            return pd.DataFrame()
        df = b["df"]
        if exclude_etf:
            df = df[df["group"] != "ETF"]
        return df.drop(columns=["market"], errors="ignore").reset_index(drop=True).copy()
    except Exception:  # noqa: BLE001
        return pd.DataFrame()


# ===========================================================================
# 5. 피오트로스키 F-스코어
# ===========================================================================

def _row(df: pd.DataFrame, names: tuple, col) -> float | None:
    if df is None or df.empty or col not in df.columns:
        return None
    for n in names:
        if n in df.index:
            v = _f(df.at[n, col])
            if v is not None:
                return v
    return None


@D.ttl_cache(3600 * 6)
def f_score(ticker: str) -> dict | None:
    """피오트로스키 F-스코어 (최근 회계연도 vs 직전 연도, 야후 연간 재무).
    반환 {"ticker", "score": 0~9, "max": 9, "n_avail": 판정 가능한 항목 수, "fiscal_year": 'YYYY-MM',
          "grade": '강함'|'보통'|'약함', "text", "criteria": [{"key", "label", "group", "pass": bool|None, "detail"}],
          "source"} — 재무가 2개 연도 미만이거나 6개 항목 넘게 판정 불가면 None."""
    try:
        return _f_score(str(ticker).strip().upper())
    except Exception:  # noqa: BLE001
        return None


def _f_score(t: str) -> dict | None:
    import yfinance as yf
    if not t or D.is_crypto(t) or t.startswith("^"):
        return None
    tk = yf.Ticker(t)
    inc, bs, cf = tk.income_stmt, tk.balance_sheet, tk.cashflow
    if inc is None or bs is None or cf is None or inc.empty or bs.empty or cf.empty:
        return None
    cols = sorted(set(inc.columns) & set(bs.columns) & set(cf.columns), reverse=True)
    if len(cols) < 2:
        return None
    c0, c1 = cols[0], cols[1]
    bcols = sorted(bs.columns, reverse=True)
    c2 = next((c for c in bcols if c < c1), None)       # 직전 연도의 기초 자산용

    ni = lambda c: _row(inc, ("Net Income", "Net Income Common Stockholders", "Net Income From Continuing Operation Net Minority Interest"), c)  # noqa: E731
    ta = lambda c: _row(bs, ("Total Assets",), c)  # noqa: E731
    cfo = lambda c: _row(cf, ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"), c)  # noqa: E731
    ltd = lambda c: _row(bs, ("Long Term Debt", "Long Term Debt And Capital Lease Obligation"), c)  # noqa: E731
    ca = lambda c: _row(bs, ("Current Assets",), c)  # noqa: E731
    cl = lambda c: _row(bs, ("Current Liabilities",), c)  # noqa: E731
    sh = lambda c: _row(bs, ("Ordinary Shares Number", "Share Issued"), c)  # noqa: E731
    rev = lambda c: _row(inc, ("Total Revenue", "Operating Revenue"), c)  # noqa: E731
    gp = lambda c: _row(inc, ("Gross Profit",), c)  # noqa: E731

    def div(a, b):
        return a / b if a is not None and b not in (None, 0) else None

    # 자산은 기초(전년 말) 기준, 없으면 기말
    ta0_base = ta(c1) or ta(c0)
    ta1_base = (ta(c2) if c2 is not None else None) or ta(c1)
    roa0, roa1 = div(ni(c0), ta0_base), div(ni(c1), ta1_base)
    cfo0 = cfo(c0)
    cfo_a0 = div(cfo0, ta0_base)
    lev0 = div(ltd(c0) or 0.0, ((ta(c0) or 0) + (ta(c1) or 0)) / 2 or None) if ta(c0) else None
    lev1 = div(ltd(c1) or 0.0, ((ta(c1) or 0) + (ta(c2) or ta(c1) or 0)) / 2 or None) if ta(c1) else None
    cr0, cr1 = div(ca(c0), cl(c0)), div(ca(c1), cl(c1))
    s0, s1 = sh(c0), sh(c1)
    gm0, gm1 = div(gp(c0), rev(c0)), div(gp(c1), rev(c1))
    at0, at1 = div(rev(c0), ta0_base), div(rev(c1), ta1_base)

    def p(v):
        return f"{v * 100:.1f}%" if v is not None else "-"

    def cmp(a, b, better="up"):
        if a is None or b is None:
            return None
        return a > b if better == "up" else a < b

    crit = [
        ("roa", "ROA 흑자 (순이익 > 0)", "수익성", None if roa0 is None else roa0 > 0, f"ROA {p(roa0)}"),
        ("cfo", "영업현금흐름 흑자", "수익성", None if cfo0 is None else cfo0 > 0,
         f"영업CF/자산 {p(cfo_a0)}"),
        ("droa", "ROA 개선 (전년 대비)", "수익성", cmp(roa0, roa1), f"{p(roa1)} → {p(roa0)}"),
        ("accrual", "이익의 질 (영업CF > 순이익)", "수익성",
         None if cfo_a0 is None or roa0 is None else cfo_a0 > roa0, f"CF {p(cfo_a0)} vs ROA {p(roa0)}"),
        ("dlev", "장기부채 비율 감소", "재무안정",
         True if (lev0 == 0 and lev1 == 0) else cmp(lev0, lev1, "down"), f"{p(lev1)} → {p(lev0)}"),
        ("dcr", "유동비율 개선", "재무안정", cmp(cr0, cr1),
         f"{cr1:.2f} → {cr0:.2f}" if cr0 is not None and cr1 is not None else "-"),
        ("dilution", "신주 발행 없음 (주식 수 미증가)", "재무안정",
         None if s0 is None or s1 is None else s0 <= s1 * 1.005,
         f"{s1 / 1e6:,.1f}M → {s0 / 1e6:,.1f}M주" if s0 and s1 else "-"),
        ("dgm", "매출총이익률 개선", "효율성", cmp(gm0, gm1), f"{p(gm1)} → {p(gm0)}"),
        ("dat", "자산회전율 개선", "효율성", cmp(at0, at1),
         f"{at1:.2f} → {at0:.2f}" if at0 is not None and at1 is not None else "-"),
    ]
    n_avail = sum(1 for c in crit if c[3] is not None)
    if n_avail < 6:
        return None
    score = sum(1 for c in crit if c[3])
    if score >= 7:
        grade, text = "강함", "재무 체력 상위 — 수익성·안정성·효율이 함께 개선"
    elif score >= 4:
        grade, text = "보통", "재무 체력 보통 — 개선과 악화가 섞임"
    else:
        grade, text = "약함", "재무 체력 약함 — 수익성/재무구조 악화 신호"
    if n_avail < 9:
        text += f" (9개 중 {n_avail}개 항목만 판정)"
    return {"ticker": t, "score": int(score), "max": 9, "n_avail": n_avail, "fiscal_year": pd.Timestamp(c0).strftime("%Y-%m"),
            "prev_year": pd.Timestamp(c1).strftime("%Y-%m"), "grade": grade, "text": text,
            "criteria": [{"key": k, "label": lb, "group": g, "pass": (None if ok is None else bool(ok)), "detail": dt}
                         for k, lb, g, ok, dt in crit],
            "source": "Yahoo Finance 연간 재무제표"}


# ===========================================================================
# 6. 코인 청산 (OKX 공개 API)
# ===========================================================================

OKX = "https://www.okx.com"
_LIQ: dict[str, dict] = {}
_LIQ_LOCK = threading.Lock()


@D.ttl_cache(86400)
@_safe
def _ct_val(coin: str) -> float | None:
    js = _json(f"{OKX}/api/v5/public/instruments?instType=SWAP&instId={coin}-USDT-SWAP", timeout=8)
    try:
        return float(js["data"][0]["ctVal"])
    except Exception:  # noqa: BLE001
        return None


def _liq_page(coin: str, after: str | None = None) -> list[dict] | None:
    u = f"{OKX}/api/v5/public/liquidation-orders?instType=SWAP&uly={coin}-USDT&state=filled&limit=100"
    if after:
        u += f"&after={after}"
    js = _json(u, timeout=8)
    if not isinstance(js, dict) or str(js.get("code")) != "0":
        return None
    data = js.get("data") or []
    return (data[0].get("details") or []) if data else []


def _liq_events(det: list[dict], ct: float) -> dict:
    out = {}
    for x in det:
        try:
            ts = int(x.get("ts") or x.get("time"))
            px, sz = float(x["bkPx"]), float(x["sz"])
        except (TypeError, ValueError, KeyError):
            continue
        ps = str(x.get("posSide") or "").lower()
        side = ps if ps in ("long", "short") else ("long" if str(x.get("side")) == "sell" else "short")
        out[(ts, x.get("bkPx"), x.get("sz"), ps, x.get("side"))] = (ts, side, sz * ct * px)
    return out


def _liq_backfill(coin: str, hours: float = 24, max_pages: int = 80):
    """오래된 쪽으로 페이지를 넘기며 24시간을 채운다 (백그라운드, OKX 호출 한도 준수)."""
    st = _LIQ.get(coin)
    if not st:
        return
    try:
        ct = _ct_val(coin) or 0.01
        cutoff = int((time.time() - hours * 3600) * 1000)
        for _ in range(max_pages):
            with st["lock"]:
                oldest = st["cov_start"]
            if oldest is None or oldest <= cutoff:
                break
            det = _liq_page(coin, str(oldest))
            if det is None:
                break
            if not det:
                with st["lock"]:
                    st["exhausted"] = True
                break
            ev = _liq_events(det, ct)
            if not ev:
                break
            with st["lock"]:
                if st["cov_start"] is None:
                    break
                st["events"].update(ev)
                st["cov_start"] = min(st["cov_start"], min(e[0] for e in ev.values()))
            time.sleep(0.25)
    finally:
        st["filling"] = False


def _liq_refresh(coin: str) -> dict | None:
    with _LIQ_LOCK:
        st = _LIQ.setdefault(coin, {"events": {}, "cov_start": None, "newest": 0, "lock": threading.Lock(),
                                    "filling": False, "exhausted": False, "t": 0.0})
    if time.time() - st["t"] < 60 and st["events"]:
        return st
    ct = _ct_val(coin) or (0.01 if coin == "BTC" else 0.1 if coin == "ETH" else None)
    if not ct:
        return None
    new, after, linked = {}, None, False
    newest = st["newest"]
    for _ in range(10 if newest else 3):
        det = _liq_page(coin, after)
        if det is None:
            break
        if not det:
            linked = True
            break
        ev = _liq_events(det, ct)
        new.update(ev)
        oldest = min(e[0] for e in ev.values()) if ev else None
        if oldest is None or (newest and oldest <= newest):
            linked = bool(newest)
            break
        after = str(oldest)
    if not new and not st["events"]:
        return None
    with st["lock"]:
        if newest and not linked:          # 중간이 비었다 → 새 묶음부터 다시
            st["events"] = {}
            st["cov_start"] = None
        st["events"].update(new)
        if new:
            st["newest"] = max(st["newest"], max(e[0] for e in new.values()))
            mn = min(e[0] for e in new.values())
            st["cov_start"] = mn if st["cov_start"] is None else min(st["cov_start"], mn)
        cut = int((time.time() - 25 * 3600) * 1000)
        st["events"] = {k: v for k, v in st["events"].items() if v[0] >= cut}
        if st["cov_start"] is not None and st["cov_start"] < cut:
            st["cov_start"] = cut
        st["t"] = time.time()
    if not st["filling"] and not st["exhausted"]:
        st["filling"] = True
        threading.Thread(target=_liq_backfill, args=(coin,), daemon=True, name=f"liq-{coin}").start()
    return st


def _sum_window(events: list[tuple], since_ms: int) -> dict:
    lo = [e for e in events if e[0] >= since_ms]
    lg = sum(e[2] for e in lo if e[1] == "long")
    sh = sum(e[2] for e in lo if e[1] == "short")
    return {"long": lg, "short": sh, "total": lg + sh, "n": len(lo),
            "long_pct": lg / (lg + sh) * 100 if lg + sh else None}


@D.ttl_cache(300)
@_safe
def _okx_stats(coin: str) -> dict:
    out = {}
    js = _json(f"{OKX}/api/v5/rubik/stat/contracts/long-short-account-ratio?ccy={coin}&period=1H", timeout=8)
    try:
        out["ls_okx"] = float(js["data"][0][1])
    except Exception:  # noqa: BLE001
        pass
    js = _json(f"{OKX}/api/v5/rubik/stat/contracts/open-interest-volume?ccy={coin}&period=1H", timeout=8)
    try:
        d = js["data"]
        out["oi_usd"] = float(d[0][1])
        if len(d) > 24:
            out["oi_chg_24h"] = (float(d[0][1]) / float(d[24][1]) - 1) * 100
    except Exception:  # noqa: BLE001
        pass
    js = _json(f"https://fapi.binance.com/futures/data/globalLongShortAccountRatio?symbol={coin}USDT&period=1h&limit=1",
               timeout=6)
    try:
        out["ls_binance"] = float(js[-1]["longShortRatio"])
        out["long_acct_binance"] = float(js[-1]["longAccount"]) * 100
    except Exception:  # noqa: BLE001
        pass
    return out


def crypto_liquidations(coin: str = "BTC") -> dict:
    """최근 청산 (OKX USDT 무기한, 달러 환산).
    반환 {"coin", "h1": {long, short, total, n, long_pct}, "h24": {... , "covered_h": 실제 집계된 시간},
          "covered_h", "complete_24h": bool, "hourly": DataFrame[long, short] (시간별, 달러),
          "ls_okx"(롱/숏 계정비), "ls_binance", "long_acct_binance"(%), "oi_usd", "oi_chg_24h"(%),
          "level", "text", "asof": datetime(UTC), "source"}
    처음 호출 때는 최근 몇 시간만 있고, 백그라운드로 24시간을 채운다(covered_h 로 확인). 실패 시 {}."""
    try:
        coin = str(coin).upper().replace("-USD", "").replace("USDT", "")
        st = _liq_refresh(coin)
        stats = _okx_stats(coin) or {}
        if not st:
            return {"coin": coin, **stats} if stats else {}
        with st["lock"]:
            events = list(st["events"].values())
            cov = st["cov_start"]
            exhausted = st["exhausted"]
        now_ms = int(time.time() * 1000)
        cov_h = (now_ms - cov) / 3.6e6 if cov else 0.0
        h1 = _sum_window(events, now_ms - 3600 * 1000)
        h24 = _sum_window(events, now_ms - 24 * 3600 * 1000)
        h24["covered_h"] = min(24.0, cov_h)
        hourly = pd.DataFrame()
        if events:
            ev = pd.DataFrame(events, columns=["ts", "side", "usd"])
            ev["hour"] = pd.to_datetime(ev["ts"], unit="ms").dt.floor("h")
            hourly = ev.pivot_table(index="hour", columns="side", values="usd", aggfunc="sum").fillna(0.0)
            for c in ("long", "short"):
                if c not in hourly:
                    hourly[c] = 0.0
            hourly = hourly[["long", "short"]].sort_index()
        lp = h24.get("long_pct")
        if lp is None:
            level, text = "조용", "최근 청산 거의 없음"
        elif lp >= 70:
            level, text = "롱 청산 우세", "하락에 롱(매수) 포지션이 강제 정리 — 투매·바닥 탐색 구간일 수 있음"
        elif lp <= 30:
            level, text = "숏 청산 우세", "상승에 숏(매도)이 강제 정리 — 숏스퀴즈, 과열 주의"
        else:
            level, text = "균형", "롱·숏 청산이 비슷 — 방향성 약함"
        return {"coin": coin, "h1": h1, "h24": h24, "covered_h": min(24.0, cov_h),
                "complete_24h": cov_h >= 23.9 or exhausted, "hourly": hourly, **stats,
                "level": level, "text": text, "asof": datetime.now(timezone.utc),
                "source": "OKX 공개 API (USDT 무기한 청산 내역 · 롱숏 계정비 · 미결제약정)"
                          + (" · 바이낸스 롱숏비" if "ls_binance" in stats else "")}
    except Exception:  # noqa: BLE001
        return {}


# ===========================================================================
# 병렬 수집
# ===========================================================================

_POOL = ThreadPoolExecutor(max_workers=12, thread_name_prefix="pro")


def gather(jobs: dict, timeout: float = 12) -> dict:
    """{이름: (함수, 인자...)} 동시 실행. timeout 안에 못 끝난 것은 None (백그라운드에서 계속 받아 캐시에 저장)."""
    futs = {name: _POOL.submit(spec[0], *spec[1:]) for name, spec in jobs.items()}
    wait(list(futs.values()), timeout=timeout)
    out = {}
    for name, f in futs.items():
        try:
            out[name] = f.result() if f.done() else None
        except Exception:  # noqa: BLE001
            out[name] = None
    return out


def snapshot(timeout: float = 12) -> dict:
    """전문가 지표 화면에 필요한 것을 한 번에 (병렬)."""
    return gather({"fed": (fedwatch, 4), "kr": (kr_money_summary,), "kr_df": (kr_deposit,),
                   "short": (kr_short_market,), "aaii": (aaii,), "cg": (copper_gold,), "move": (move_index,),
                   "liq_btc": (crypto_liquidations, "BTC"), "liq_eth": (crypto_liquidations, "ETH"),
                   "rs": (_rs_universe,)}, timeout)


def clear_caches():
    for fn in (fedwatch, _zq_prices, _kr_deposit, kr_short_market, _aaii, copper_gold, move_index, _okx_stats):
        try:
            fn.cache_clear()
        except Exception:  # noqa: BLE001
            pass
    for st in _LIQ.values():
        st["t"] = 0.0

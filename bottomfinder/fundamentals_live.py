"""📑 미국 주식 실적(매출 · 매출총이익 · 영업이익 · 순이익 · EPS)을 가장 최신으로.

야후의 재무제표 표(quarterly_income_stmt)는 실적 발표 뒤 몇 주~몇 달 늦게 바뀐다 (2026-12-12 확인:
NVDA 11/17 발표 · CRM 12/2 발표 · COST 12/10 발표가 모두 빠져 있었음). 그래서 세 곳을 합친다.

  1) 야후 재무제표 표           — 기본 (오래된 분기 · 항목이 가장 많음)
  2) SEC EDGAR (미국 금융당국)   — 공식 분기 보고서(10-Q · 10-K) 숫자. 회사가 보고서를 내는 날 바로 반영
  3) 야후 실적 요약(earnings)    — 실적 발표 몇 시간 안에 매출 · 순이익이 들어옴 (공식 보고서 나오기 전 '속보')
     → 이 분기는 flash=True 로 표시. EPS 는 순이익 ÷ 발행주식수 (약).

뒤에 있는 것이 앞의 같은 분기를 덮어쓴다 (2 → 1, 3 은 2 에 없는 새 분기만 더함).
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pandas as pd
import requests

from . import data as D

UA = {"User-Agent": "Lucid-sigma/1.0 (personal research app)", "Accept-Encoding": "gzip, deflate"}
COLS = ("revenue", "gross", "op", "net", "eps")
TAGS = {   # 회사마다 쓰는 이름이 달라 여러 개를 차례로 본다
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet"],
    "gross": ["GrossProfit"],
    "op": ["OperatingIncomeLoss"],
    "net": ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"],
    "eps": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"],
}
_MEM: dict = {}


def _memo(key, ttl, fn):
    hit = _MEM.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    v = fn()
    _MEM[key] = (time.time(), v)
    return v


def _cik(ticker: str) -> int | None:
    """SEC 회사 번호(CIK). 야후의 SEC 공시 링크(…/sec-filing/NVDA/0001045810-26-000101_1045810)에서 읽는다
    (SEC 본 사이트의 종목 목록은 연락처를 요구해 쓰지 않음)."""
    def load():
        import re
        import yfinance as yf
        for x in (yf.Ticker(ticker).sec_filings or [])[:10]:
            m = re.search(r"_(\d+)$", str(x.get("edgarUrl", "")))
            if m:
                return int(m.group(1))
        return None
    try:
        return _memo(("cik", ticker), 86400 * 7, load)
    except Exception:  # noqa: BLE001
        return None


def _days(a: str, b: str) -> int:
    return (pd.Timestamp(b) - pd.Timestamp(a)).days


def _sec_facts(ticker: str) -> dict | None:
    cik = _cik(ticker)
    if not cik:
        return None
    r = requests.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", headers=UA, timeout=30)
    if r.status_code != 200:
        return None
    return (r.json().get("facts") or {}).get("us-gaap") or {}


def sec_table(ticker: str) -> dict[str, pd.DataFrame]:
    """{"quarter": df, "annual": df} — 행 = 기간 끝 날짜, 열 = COLS + filed(제출일). 실패하면 빈 표."""
    def build():
        empty = {"quarter": pd.DataFrame(), "annual": pd.DataFrame()}
        try:
            f = _sec_facts(ticker)
        except Exception:  # noqa: BLE001
            return empty
        if not f:
            return empty
        q: dict = {}   # (end) → {col: (filed, val)}
        a: dict = {}
        ytd: dict = {}  # 회계연도 안의 누적값 (4분기 계산용): (col, fy_end) …
        for col, tags in TAGS.items():
            for tag in tags:
                if tag not in f:
                    continue
                units = f[tag].get("units") or {}
                rows = units.get("USD/shares" if col == "eps" else "USD") or next(iter(units.values()), [])
                for x in rows:
                    if not x.get("start") or not x.get("end") or x.get("form") not in ("10-Q", "10-K", "10-Q/A", "10-K/A", "20-F", "40-F"):
                        continue
                    d = _days(x["start"], x["end"])
                    tgt = q if 80 <= d <= 120 else a if 350 <= d <= 380 else None     # 분기: 12~16주 회계(코스트코 등) 포함
                    if tgt is None:
                        if 245 <= d <= 290:   # 9개월(36~39주) 누적 → 4분기 = 1년 − 9개월
                            ytd[(col, x["end"])] = (x["start"], float(x["val"]))
                        continue
                    cur = tgt.setdefault(x["end"], {}).get(col)
                    if cur is None or x.get("filed", "") > cur[0]:   # 같은 기간은 가장 최근 제출(정정 포함) · 같으면 앞 이름 우선
                        tgt[x["end"]][col] = (x.get("filed", ""), float(x["val"]), 0)
        # 4분기(10-K 에는 1년치만 있는 경우가 많음) = 1년 − 9개월 누적 (금액 항목만 · EPS 는 1년 − 1~3분기 합 근사)
        for end, cols in a.items():
            if end in q:
                continue
            row = {}
            for col in ("revenue", "gross", "op", "net"):
                if col not in cols:
                    continue
                nine = [v for (c, e9), v in ytd.items() if c == col and 0 < _days(e9, end) <= 125]
                if nine:
                    row[col] = (cols[col][0], cols[col][1] - nine[0][1], 9)
            if "eps" in cols:
                qs = sorted([e for e in q if 0 < _days(e, end) < 295 and "eps" in q[e]])
                if len(qs) == 3:
                    row["eps"] = (cols["eps"][0], cols["eps"][1] - sum(q[e]["eps"][1] for e in qs), 9)
            if row:
                q[end] = row

        def to_df(m):
            if not m:
                return pd.DataFrame()
            recs = []
            for end, cols in m.items():
                rec = {c: v[1] for c, v in cols.items()}
                rec["filed"] = max(v[0] for v in cols.values())
                rec["end"] = pd.Timestamp(end)
                recs.append(rec)
            return pd.DataFrame(recs).set_index("end").sort_index()
        return {"quarter": to_df(q), "annual": to_df(a)}
    return _memo(("sec", ticker), 1800, build)


def yahoo_flash(ticker: str) -> pd.DataFrame:
    """야후 실적 요약 — 발표 직후 분기의 매출 · 순이익 (공식 보고서 전). 행 = 분기 끝 날짜."""
    def build():
        try:
            import yfinance as yf
            tk = yf.Ticker(ticker)
            j = tk._data.get_raw_json(f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{ticker}",  # noqa: SLF001
                                      params={"modules": "earnings"})
            e = j["quoteSummary"]["result"][0]["earnings"]
            fin = {x["date"]: x for x in e["financialsChart"]["quarterly"]}
            recs = []
            for x in e["earningsChart"]["quarterly"]:
                pe = (x.get("periodEndDate") or {}).get("fmt")
                fx = fin.get(x["date"])
                if not pe or not fx:
                    continue
                recs.append({"end": pd.Timestamp(pe), "revenue": (fx.get("revenue") or {}).get("raw"),
                             "net": (fx.get("earnings") or {}).get("raw"), "eps_adj": (x.get("actual") or {}).get("raw")})
            return pd.DataFrame(recs).set_index("end").sort_index() if recs else pd.DataFrame()
        except Exception:  # noqa: BLE001
            return pd.DataFrame()
    return _memo(("flash", ticker), 900, build)


def latest(ticker: str, period: str, base: pd.DataFrame) -> pd.DataFrame:
    """financials 의 표(행 라벨 'YYYY.MM', 열 COLS + date + est)에 SEC · 속보를 합쳐 돌려준다. 미국 종목만."""
    if not ticker or "." in ticker or "^" in ticker or "=" in ticker or ticker.endswith("-USD"):
        return base
    with ThreadPoolExecutor(2) as ex:
        fs = ex.submit(sec_table, ticker)
        ff = ex.submit(yahoo_flash, ticker) if period == "quarter" else None
        sec = fs.result().get(period, pd.DataFrame())
        flash = ff.result() if ff else pd.DataFrame()
    rows: dict = {}
    if base is not None and not base.empty:
        for _, r in base.iterrows():
            d = pd.Timestamp(r["date"]).normalize()
            rows[d] = {c: r.get(c) for c in COLS if c in base.columns and pd.notna(r.get(c))}
            rows[d]["src"] = "yahoo"

    def near(d):   # 회계 분기 끝이 며칠~3주 다른 경우 (52주 회계연도 · 12/16주 분기) 같은 분기로 본다
        for k in rows:
            if abs((k - d).days) <= 25:
                return k
        return None
    first_yahoo = min(rows) if rows else None
    # 겹치는 기간의 EPS 가 야후와 같으면(분할 없음) 야후보다 오래된 SEC EPS 도 믿을 수 있다
    _ratios = []
    for d, r in sec.iterrows():
        k = near(d)
        if k is not None and rows[k].get("eps") and pd.notna(r.get("eps")) and r.get("eps"):
            _ratios.append(rows[k]["eps"] / float(r["eps"]))
    eps_ok_old = bool(_ratios) and all(abs(x - 1) < 0.03 for x in _ratios)
    for d, r in sec.iterrows():
        k = near(d) or d
        cur = rows.setdefault(k, {})
        for c in COLS:
            if c in r and pd.notna(r[c]):
                if c == "eps" and cur.get("eps") is not None:
                    continue        # EPS 는 야후(주식 분할 반영) 우선 — SEC 옛 보고서 EPS 는 분할 전 숫자일 수 있음
                if c == "eps" and first_yahoo is not None and k < first_yahoo and not eps_ok_old:
                    continue        # 야후보다 오래된 기간의 SEC EPS 는 분할 반영 여부를 알 수 없어 뺌
                cur[c] = float(r[c])
        cur["src"] = "sec"
        cur["filed"] = r.get("filed")
    if not flash.empty:
        newest = max(rows) if rows else pd.Timestamp("1900-01-01")
        for d, r in flash.iterrows():
            if d <= newest + pd.Timedelta(days=25) or near(d):
                continue
            rec = {"revenue": r.get("revenue"), "net": r.get("net"), "src": "flash"}
            try:   # EPS = 순이익 ÷ 발행주식수 (약) — 야후 요약의 EPS 는 '조정' 값이라 쓰지 않음
                sh = D.safe_float(D.info(ticker).get("sharesOutstanding"))
                if sh and r.get("net") is not None:
                    rec["eps"] = float(r["net"]) / sh
            except Exception:  # noqa: BLE001
                pass
            rows[d] = rec
    if not rows:
        return base
    df = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    df = df.iloc[-12:] if period == "quarter" else df.iloc[-6:]
    df["date"] = df.index
    df["flash"] = df.get("src", pd.Series(index=df.index, dtype=object)).eq("flash")
    df.index = [f"{d.year}.{d.month:02d}" for d in df.index]
    df["est"] = False
    return df


def asof_text(df: pd.DataFrame, period: str = "quarter") -> str:
    """'최신 분기 2026.11 (실적 발표 속보)' 같은 한 줄."""
    if df is None or df.empty:
        return ""
    last = df.iloc[-1]
    src = {"flash": "실적 발표 속보 · 공식 보고서 전", "sec": "SEC 공식 보고서", "yahoo": "야후"}.get(str(last.get("src")), "")
    filed = f" · 제출 {last.get('filed')}" if last.get("src") == "sec" and last.get("filed") else ""
    return f"최신 {'분기' if period == 'quarter' else '연도'} {df.index[-1]}" + (f" ({src}{filed})" if src else "") + f" · 확인 {datetime.now(timezone.utc).astimezone().strftime('%m/%d %H:%M')}"

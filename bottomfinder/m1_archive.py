"""1분봉 보관소 — 무료 출처는 한국·미국 1분봉을 약 30일까지만 주므로, 매일 받아 쌓아서 1년치 단타 검증 데이터를 만든다.

저장: <root>/<시장>/<종목>/<YYYY-MM>.csv.gz  (KST/현지 시각 index, open/high/low/close/volume/session)
매일 최근 7일을 다시 받아 합치므로 하루 이틀 빠져도 자동으로 채워진다.
GitHub Actions(.github/workflows/m1_archive.yml)가 'm1-archive' 브랜치에 저장 — 앱(main)은 가볍게 유지.

python -m bottomfinder.m1_archive [--root data/m1] [--days 7]
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from . import daytrade_data as DT
from . import daytrade_track as TR


def universe() -> dict[str, list[str]]:
    """고정 목록(매일 같은 종목 → 연속된 1년치) + 그날 거래대금 상위(한국)."""
    kr = list(dict.fromkeys(TR.KR_FALLBACK + [t for t, _ in TR._universe("kr")] + [p[0] for p in TR.PROXY["kr"]]))  # noqa: SLF001
    us = list(dict.fromkeys(TR.US_BT + [p[0] for p in TR.PROXY["us"]]))
    return {"kr": kr, "us": us}


def _merge(path: Path, new: pd.DataFrame) -> int:
    if path.exists():
        old = pd.read_csv(path, index_col=0, parse_dates=True)
        new = pd.concat([old, new])
    new = new[~new.index.duplicated(keep="last")].sort_index()
    path.parent.mkdir(parents=True, exist_ok=True)
    new.to_csv(path, compression="gzip", float_format="%.6g")
    return len(new)


def save_one(root: Path, market: str, ticker: str, days: int) -> int:
    df = TR._yahoo_1m_history(ticker, days, prepost=(market == "us"))  # noqa: SLF001
    if df is None or df.empty:
        return 0
    df = DT._tag_us(df) if market == "us" else DT._tag_kr(df)  # noqa: SLF001
    cols = [c for c in ("open", "high", "low", "close", "volume", "session") if c in df]
    df = df[cols].dropna(subset=["close"])
    n = 0
    for ym, g in df.groupby(df.index.strftime("%Y-%m")):
        _merge(root / market / ticker / f"{ym}.csv.gz", g)
        n += len(g)
    return n


def load(root: Path, market: str, ticker: str) -> pd.DataFrame:
    """보관된 1분봉 전부 (재현용)."""
    files = sorted((root / market / ticker).glob("*.csv.gz"))
    if not files:
        return pd.DataFrame()
    df = pd.concat(pd.read_csv(f, index_col=0, parse_dates=True) for f in files)
    return df[~df.index.duplicated(keep="last")].sort_index()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="data/m1")
    ap.add_argument("--days", type=int, default=7)
    a = ap.parse_args(argv)
    root = Path(a.root)
    t0 = time.time()
    for mk, tickers in universe().items():
        with ThreadPoolExecutor(6) as ex:
            got = list(ex.map(lambda t: (t, save_one(root, mk, t, a.days)), tickers))
        ok = sum(1 for _, n in got if n)
        print(f"{mk}: {ok}/{len(tickers)}종목 · {sum(n for _, n in got):,}봉 · {time.time() - t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

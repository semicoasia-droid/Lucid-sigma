"""조건 검색·시장 체력 화면이 함께 쓰는 '가격 캐시 읽기 전용' 도우미.

deepscan.py 가 만든 .price_cache.pkl(약 1,200종목 2년 일봉)을 내려받기 없이 그대로 읽는다.
파일이 바뀌면(수정 시각) 다시 읽고, 그 전까지는 메모리에 한 벌만 둔다. 반환 값은 읽기 전용으로 다룰 것.
"""
from __future__ import annotations

import json
import pickle
import threading

import pandas as pd

from .. import deepscan as DS

_lock = threading.Lock()
_mem: dict = {"mtime": None, "prices": {}}


def cache_mtime() -> float:
    try:
        return DS.PRICE_CACHE.stat().st_mtime
    except Exception:
        return 0.0


def prices() -> dict[str, pd.DataFrame]:
    """{티커: OHLCV(소문자 열)} — 실패하면 빈 dict."""
    mt = cache_mtime()
    if _mem["mtime"] == mt and _mem["prices"]:
        return _mem["prices"]
    with _lock:
        if _mem["mtime"] == mt and _mem["prices"]:
            return _mem["prices"]
        try:
            with DS.PRICE_CACHE.open("rb") as fp:
                blob = pickle.load(fp)
            p = blob.get("prices", {}) if isinstance(blob, dict) else {}
        except Exception:
            p = {}
        _mem.update(mtime=mt, prices=p)
        return p


def universe() -> dict[str, dict]:
    """{티커: {name, market, group}} — 저장된 목록 파일만 읽는다(인터넷 접속 없음)."""
    try:
        u = json.loads(DS.UNIVERSE_CACHE.read_text(encoding="utf-8"))
    except Exception:
        u = {}
    for t in DS.CRYPTO:
        u.setdefault(t, {"name": t.split("-")[0], "market": "crypto", "group": "Crypto"})
    for t in DS.ETFS:
        u.setdefault(t, {"name": t, "market": "us", "group": "ETF"})
    return u


def closes(tickers: list[str], min_len: int = 30) -> pd.DataFrame:
    """종가 넓은 표 (날짜 × 티커). 없는 티커는 빠진다."""
    p = prices()
    cols = {}
    for t in tickers:
        df = p.get(t)
        if df is None or df.empty or "close" not in df:
            continue
        c = df["close"].dropna()
        if len(c) >= min_len:
            cols[t] = c[~c.index.duplicated(keep="last")]
    if not cols:
        return pd.DataFrame()
    return pd.DataFrame(cols).sort_index()

"""조건 검색·시장 체력 화면이 함께 쓰는 '가격 캐시 읽기 전용' 도우미.

deepscan.py 가 만든 .price_cache.pkl(약 1,200종목 2년 일봉)을 내려받기 없이 그대로 읽는다.
파일이 바뀌면(수정 시각) 다시 읽고, 그 전까지는 메모리에 한 벌만 둔다. 반환 값은 읽기 전용으로 다룰 것.
"""
from __future__ import annotations

import json
import pickle
import threading
import time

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


def ensure_or_wait(what: str = "시장 데이터") -> bool:
    """가격 캐시가 있으면 True. 없으면 뒤에서 준비를 시작(이미 하는 중이면 그대로)하고,
    '준비 중' 안내를 보여 주며 몇 초마다 확인하다가 준비되면 화면을 저절로 다시 그린다 → False (사용자는 아무것도 누르지 않아도 됨)."""
    import streamlit as st
    try:
        DS.prepare_prices_async()
    except Exception:  # noqa: BLE001
        pass
    if prices():
        return True
    t0 = st.session_state.setdefault("_px_wait_t0", time.time())

    @st.fragment(run_every=5)
    def _wait():
        if cache_mtime() and prices():
            st.session_state.pop("_px_wait_t0", None)
            st.rerun(scope="app")
        try:
            DS.prepare_prices_async()   # 서버가 중간에 다시 켜졌어도 이어서
        except Exception:  # noqa: BLE001
            pass
        sec = int(time.time() - t0)
        pct = min(95, 5 + sec * 90 // 120)   # 보통 1~2분 — 대략적인 진행 막대
        st.markdown(f"<div style='background:#131722;border:1px solid #23283A;border-radius:12px;padding:14px 16px;margin:6px 0 12px'>"
                    f"<div style='font-weight:800;color:#F2F4F8;font-size:15px'>⏳ {what}를 준비하고 있어요</div>"
                    f"<div style='color:#9AA0B4;font-size:13px;line-height:1.6;margin-top:4px'>약 1,200종목의 2년 가격을 받는 중이에요. "
                    f"처음 한 번만 1~2분 걸리고, 끝나면 이 화면이 저절로 채워져요. ({sec}초)</div></div>", unsafe_allow_html=True)
        st.progress(pct / 100)
    _wait()
    return False

"""Lucid-sigma — Streamlit 대시보드.

실행:  run.bat  (또는  .venv\\Scripts\\streamlit run app.py)
"""
from __future__ import annotations

import functools
import json
import os
from pathlib import Path

import subprocess
import sys
import time
_T_SCRIPT = time.time()
if os.environ.get("TZ") != "Asia/Seoul" and hasattr(time, "tzset"):      # 사이트 서버 시계는 UTC → 한국 시각으로 (0~9시에 날짜가 하루 전으로 나오던 것 방지)
    os.environ["TZ"] = "Asia/Seoul"
    time.tzset()
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
from plotly.subplots import make_subplots


def _bf_retire(m) -> None:
    """모듈을 다시 읽기 직전에, 옛 모듈이 들고 있던 스레드 묶음은 끄고 기억해 둔 결과는 비운다.
    (그냥 다시 읽으면 옛 스레드 · 캐시가 그대로 남아, 새 버전을 올릴 때마다 메모리가 계속 늘었다)"""
    from concurrent.futures import ThreadPoolExecutor as _TPE
    for v in list(vars(m).values()):
        try:
            if isinstance(v, _TPE):
                v.shutdown(wait=False, cancel_futures=True)
            elif callable(v) and isinstance(getattr(getattr(v, "cache_clear", None), "__self__", None), dict):
                v.cache_clear()
        except Exception:  # noqa: BLE001
            pass


def _bf_hot_reload():
    """새 버전을 올렸을 때 서버가 옛 모듈을 계속 쓰는 문제 막기.
    스트림릿 클라우드는 코드를 받아 와도 app.py 만 새로 읽고, 이미 불러온 bottomfinder 모듈(CSS · 차트 · 리포트 등)은
    서버가 다시 켜질 때까지 옛것을 쓴다 → 휴대폰 메뉴 CSS 가 옛 버전으로 남아 메뉴가 세로로 쌓였다.
    파일이 모듈을 불러온 뒤에 바뀌었으면 다시 읽는다. 로그인 · 저장소 · 백그라운드 작업처럼 상태를 가진 모듈은 건드리지 않는다."""
    import importlib
    import sys as _sys
    keep = {"userstore", "watchlist", "swr", "realtime", "errlog", "health", "notify", "level_alerts", "config"}
    try:
        import os as _os
        born = _os.stat(f"/proc/{_os.getpid()}").st_ctime   # 서버 프로세스가 켜진 시각 (리눅스 · 클라우드)
    except Exception:  # noqa: BLE001
        born = None                                           # 내 PC(윈도우)는 스트림릿이 알아서 다시 읽음
    # 상태를 가진 모듈: 다시 읽지 않고, 새 파일의 '함수'만 바꿔 끼움 (저장된 값 · 캐시 · 잠금은 그대로).
    # 예전에는 아예 건너뛰어서, watchlist 에 고친 함수가 서버 재시작 전까지 안 들어가 관심종목 추가가 계속 오류였다.
    for n, m in list(_sys.modules.items()):
        if not (n.startswith("bottomfinder.") and getattr(m, "__file__", None) and n.rsplit(".", 1)[-1] in keep):
            continue
        try:
            mt = _os.path.getmtime(m.__file__)
            loaded = getattr(m, "__bf_loaded__", born)
            if loaded is None or mt <= loaded + 1:
                continue
            import types as _types
            src = open(m.__file__, encoding="utf-8").read()
            ns = {"__name__": n, "__file__": m.__file__, "__package__": m.__package__}
            exec(compile(src, m.__file__, "exec"), ns)               # noqa: S102 — 우리 저장소의 자기 파일
            for k, v in ns.items():
                if isinstance(v, _types.FunctionType) and v.__module__ == n:
                    m.__dict__[k] = _types.FunctionType(v.__code__, m.__dict__, k, v.__defaults__, v.__closure__)
                    m.__dict__[k].__kwdefaults__ = v.__kwdefaults__
                    m.__dict__[k].__doc__ = v.__doc__
                elif k not in m.__dict__:
                    m.__dict__[k] = v                                 # 새로 생긴 값만 추가
            print(f"[reload-fn] {n}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[reload-fn] {n} 실패: {e}", flush=True)
        m.__bf_loaded__ = time.time()
    mods = [(n, m) for n, m in list(_sys.modules.items())
            if n.startswith("bottomfinder.") and getattr(m, "__file__", None) and n.rsplit(".", 1)[-1] not in keep]
    mods.sort(key=lambda x: (".views." in x[0], x[0]))   # 계산 모듈 먼저, 화면 모듈 나중
    for n, m in mods:
        try:
            mt = _os.path.getmtime(m.__file__)
        except Exception:  # noqa: BLE001
            continue
        loaded = getattr(m, "__bf_loaded__", born)
        if loaded is None or mt <= loaded + 1:
            continue
        try:
            _bf_retire(m)
            importlib.reload(m)
            print(f"[reload] {n}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[reload] {n} 실패: {e}", flush=True)
        m.__bf_loaded__ = time.time()


@st.cache_resource(show_spinner=False)
def _mem_guard() -> bool:
    """🧹 서버(리눅스) 메모리 정리 — 1분마다 쓰레기 정리 후, 파이썬이 다 쓴 메모리를 운영체제에 돌려준다.
    스레드가 많으면 리눅스 메모리 관리자(glibc)가 스레드마다 메모리 덩어리를 따로 잡아, 다 쓴 뒤에도
    프로세스 메모리가 줄지 않고 계속 커진다 → 덩어리 수를 2개로 제한하고 주기적으로 malloc_trim."""
    import ctypes
    import gc
    import sys as _sys
    import threading
    if not _sys.platform.startswith("linux"):
        return False
    try:
        libc = ctypes.CDLL("libc.so.6")
        libc.mallopt(-8, 2)               # M_ARENA_MAX = 2
    except Exception:  # noqa: BLE001
        return False

    def loop():
        while True:
            time.sleep(60)
            try:
                gc.collect()
                libc.malloc_trim(0)
            except Exception:  # noqa: BLE001
                pass

    threading.Thread(target=loop, daemon=True, name="bf-memtrim").start()
    return True


try:
    _mem_guard()
except Exception:  # noqa: BLE001
    pass

try:
    _bf_hot_reload()
except Exception:  # noqa: BLE001
    pass

from bottomfinder import ai as AI
from bottomfinder import autoreport as AR
from bottomfinder import config as C
from bottomfinder import crypto as CR
from bottomfinder import marketcap as MC
from bottomfinder import data as D
from bottomfinder import deepscan as DS
from bottomfinder import korea as K
from bottomfinder import macro as M
from bottomfinder import momentum as MO
from bottomfinder import watchscores as WS
from bottomfinder import watchrank as WR
from bottomfinder import watchnotes as WN
from bottomfinder import scoring as S
from bottomfinder import search as SR
from bottomfinder import technical as T
from bottomfinder import errlog as EL
from bottomfinder import app_assets as AS   # 화면 꾸밈(CSS) · 브라우저 스크립트 · 로고 — 글자만 있는 큰 덩어리는 따로
from bottomfinder import tvchart as TV
from bottomfinder import chartdata as CD
from bottomfinder import userstore as US
from bottomfinder import translate as TR
from bottomfinder import pro_data as PD
from bottomfinder import lwline as LW
from bottomfinder import ui as UI
from bottomfinder.views import alerts_center as V_AL
from bottomfinder.views import calendar as V_CAL
from bottomfinder.views import compare as V_CMP
from bottomfinder.views import financials as V_FIN
from bottomfinder.views import overview as V_OV
from bottomfinder.views import settings as V_SET
from bottomfinder import watchlist as W
import streamlit.components.v1 as components

ROOT = Path(__file__).parent
st.set_page_config(page_title="Lucid-sigma", page_icon=str(Path(__file__).parent / "static" / "favicon.png"), layout="wide", initial_sidebar_state="auto")
from bottomfinder import splash as _SPLASH   # noqa: E402
_SPLASH.show()   # 앱을 켤 때 반도체 칩 시작 화면 (맨 처음 요소 → 한 번만 재생)

# --- Plotly 다크 템플릿 (TradingView 톤) ---
_tpl = go.layout.Template(pio.templates["plotly_dark"])
_tpl.layout.update(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#131722", font=dict(family="Pretendard, sans-serif", color="#B2B5BE", size=12),
                   xaxis=dict(gridcolor="#1E2230", zerolinecolor="#2A2E39", linecolor="#2A2E39"),
                   yaxis=dict(gridcolor="#1E2230", zerolinecolor="#2A2E39", linecolor="#2A2E39"),
                   hoverlabel=dict(bgcolor="#1E222D", bordercolor="#363A45", font=dict(color="#D1D4DC")),
                   legend=dict(bgcolor="rgba(0,0,0,0)"))
pio.templates["hg"] = _tpl
pio.templates.default = "hg"


# 휴대폰에서는 차트를 끌어도 확대되지 않게: 손가락으로 끌면 화면이 스크롤되고, 누르면 값만 표시.
# (PC 는 기존처럼 드래그 확대 · 더블클릭 원래대로)
_orig_plotly_chart = getattr(st.plotly_chart, "_ls_orig", st.plotly_chart)   # 재실행 때마다 겹겹이 감싸지 않도록 원본 보관


def _is_mobile() -> bool:
    try:
        ua = (st.context.headers.get("User-Agent") or "")
    except Exception:
        return False
    return any(k in ua for k in ("Mobi", "Android", "iPhone", "iPad"))


def _plotly_chart(fig, *args, **kwargs):
    try:
        cfg = dict(kwargs.pop("config", None) or {})
        if _is_mobile():
            fig.update_layout(dragmode=False, hovermode="closest" if fig.layout.hovermode in (None, False) else fig.layout.hovermode)
            fig.update_xaxes(fixedrange=True)
            fig.update_yaxes(fixedrange=True)
            cfg.update(scrollZoom=False, displayModeBar=False, doubleClick=False, staticPlot=False)
        else:
            cfg.setdefault("scrollZoom", False)
            cfg.setdefault("displaylogo", False)
        kwargs["config"] = cfg
    except Exception:
        pass
    return _orig_plotly_chart(fig, *args, **kwargs)


_plotly_chart._ls_orig = _orig_plotly_chart
st.plotly_chart = _plotly_chart

st.markdown(AS.APP_CSS, unsafe_allow_html=True)

SEARCH_STYLE = {
    "searchbox": {
        "control": {"backgroundColor": "#131722", "borderColor": "#2A2E39", "borderRadius": "12px", "minHeight": "48px",
                    "boxShadow": "none", "fontSize": "16px"},
        "input": {"color": "#D1D4DC"}, "singleValue": {"color": "#D1D4DC"}, "placeholder": {"color": "#6B7085"},
        "menuList": {"backgroundColor": "#131722", "border": "1px solid #2A2E39", "borderRadius": "10px", "maxHeight": "420px"},
        "option": {"color": "#D1D4DC", "backgroundColor": "#131722", "highlightColor": "#1E2A4A"},
    },
    "dropdown": {"fill": "#6B7085"},
    "clear": {"width": 18, "height": 18, "icon": "cross", "clearable": "always"},
}


# ---------------------------------------------------------------------------
# 캐시
# ---------------------------------------------------------------------------

@st.cache_data(ttl=900, show_spinner=False, max_entries=16)
def cached_regime():
    return M.regime()


@st.cache_data(ttl=900, show_spinner=False, max_entries=16)
def cached_us_sent():
    return S.market_sentiment_block()


@st.cache_data(ttl=900, show_spinner=False, max_entries=16)
def cached_kr_sent():
    return S.kr_sentiment_block()


@st.cache_data(ttl=600, show_spinner=False, max_entries=24)
def cached_analyze(ticker: str, light: bool = False):
    tk = K.resolve(ticker)
    m = D.market_of(tk)
    sent = {"kr": cached_kr_sent, "us": cached_us_sent}.get(m, lambda: None)()
    if m in D.ASIA:
        sent = cached_asia_sent(m)
    out = S.analyze(tk, sentiment_cache=sent, light=light, regime=cached_regime())
    if not light:
        _READY[("an", ticker)] = time.time()
    return out


# ── 차트를 빨리 띄우기 ─────────────────────────────────────────────
# 전체 분석(특히 미국 종목의 기관·펀드 보유 자료)은 10초 넘게 걸리지만 차트에는 가격만 있으면 된다.
# → 처음 보는 종목은 가격 차트부터 바로 그리고, 전체 분석 · 실적/배당 일정은 뒤에서 받아 다 되면 한 번 조용히 바꿔 끼운다.
@st.cache_resource(show_spinner=False)
def _bg_store() -> dict:
    """화면을 다시 그려도 남는 저장소: (종류, 티커) → 계산이 끝난 시각 · 뒤에서 계산 중인 목록."""
    return {"ready": {}, "run": set()}


_READY = _bg_store()["ready"]
_BG_RUN = _bg_store()["run"]
_READY_TTL = {"an": 590, "ev": 3600 * 6 - 60}


def _is_ready(kind: str, key: str) -> bool:
    t = _READY.get((kind, key))
    return bool(t) and time.time() - t < _READY_TTL[kind]


def _warm(kind: str, key: str):
    """전체 분석(an) · 실적/배당 일정(ev) 을 뒤에서 미리 계산해 캐시에 넣는다."""
    if _is_ready(kind, key) or (kind, key) in _BG_RUN:
        return
    _BG_RUN.add((kind, key))

    def job():
        try:
            (cached_analyze if kind == "an" else chart_events)(key)
        except Exception:  # noqa: BLE001
            pass
        finally:
            _BG_RUN.discard((kind, key))
    import threading
    threading.Thread(target=job, daemon=True).start()


@st.cache_data(ttl=600, show_spinner=False, max_entries=32)
def quick_chart(ticker: str, name: str = ""):
    """차트에 필요한 것만 (가격 · 바닥/고점 점수) — 1~2초. 매수·손절 선은 전체 분석이 끝나면 붙는다."""
    from types import SimpleNamespace
    tk = K.resolve(ticker)
    market = D.market_of(tk)
    px = D.history(tk, period="max" if market == "crypto" else "10y")
    if px is None or px.empty or len(px) < 60:
        return None
    px = px.copy()
    if market == "kr":
        try:
            lp = K.live_price(K.code_of(tk))
            if lp and px.index[-1].date() == pd.Timestamp.today().date():
                px.iloc[-1, px.columns.get_loc("close")] = lp
        except Exception:  # noqa: BLE001
            pass
    return SimpleNamespace(ticker=tk, name=name or tk, market=market, px=px, bf=T.bottom_finder(px), tf=T.top_finder(px), plan=None)


def _wait_dx(k: str):
    """코인 파생 데이터가 뒤에서 다 받아지면 차트를 한 번 다시 그린다 (최대 약 40초)."""
    st.session_state["_dx_n"] = 0

    @st.fragment(run_every=2)
    def _poll():
        from bottomfinder import swr as SW
        n = st.session_state.get("_dx_n", 0) + 1
        st.session_state["_dx_n"] = n
        if n > 20:
            return
        if SW.age(k) is not None:
            st.session_state["_dx_n"] = 99
            st.rerun(scope="app")
    _poll()


def _wait_full(raw: str | None, tk: str):
    """뒤에서 계산 중인 전체 분석 · 일정이 끝나면 화면을 한 번만 다시 그린다 (최대 약 60초 기다림)."""
    st.session_state["_wf_n"] = 0

    @st.fragment(run_every=1.5)
    def _poll():
        n = st.session_state.get("_wf_n", 0) + 1
        st.session_state["_wf_n"] = n
        if n > 40:
            return
        if (raw is None or _is_ready("an", raw)) and _is_ready("ev", tk):
            st.session_state["_wf_n"] = 0
            st.rerun(scope="app")
    _poll()


@st.cache_data(ttl=900, show_spinner=False, max_entries=16)
def cached_asia_sent(market: str):
    return S.asia_sentiment_block(market)


def score_color(s):
    return S.grade(s)[1]


def top_color(s):
    if s is None:
        return "#78909C"
    return "#FF1744" if s >= 70 else "#FF9100" if s >= 55 else "#FFD600" if s >= 40 else "#78909C"


def fmt(x, d=2):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    if d >= 2 and 0 < abs(x) < 1:
        d = 4 if abs(x) >= 0.01 else 8
    elif d == 2 and abs(x) >= 1000:   # 151,510.37 → 151,510 (원화·큰 가격에 소수점은 읽기만 어려움)
        d = 0
    return f"{x:,.{d}f}"


def gauge(value, title, color=None, height=210):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=value if value is not None else 0, number={"font": {"size": 38}},
        title={"text": title, "font": {"size": 14}},
        gauge={"axis": {"range": [0, 100]}, "bar": {"color": color or score_color(value)},
               "steps": [{"range": [0, 40], "color": "rgba(120,144,156,.15)"}, {"range": [40, 60], "color": "rgba(255,214,0,.15)"},
                         {"range": [60, 85], "color": "rgba(0,200,83,.18)"}, {"range": [85, 100], "color": "rgba(255,23,68,.18)"}]}))
    fig.update_layout(height=height, margin=dict(l=20, r=20, t=45, b=5))
    return fig


def block_table(block: S.Block):
    rows = [{"지표": it.name, "현재값": it.value,
             "신호": None if it.score is None or np.isnan(it.score) else round(it.score * 100),
             "가중치": round(it.weight, 1), "해설": it.note}
            for it in block.items if not (it.weight == 0 and it.score is None)]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config={
        "신호": st.column_config.ProgressColumn("신호 강도", min_value=0, max_value=100, format="%d")})
    if block.cap is not None:
        st.error(f"🪤 가치 함정 상한 적용: 이 블록 점수는 최대 {block.cap:.0f}점")


def lw_line(series: pd.Series, title: str, hlines=(), height=290, color="#42A5F5", *, key: str,
            default_range: str = "1Y", name: str = "", area: bool = False):
    """확대/축소 가능한 시계열 선 차트 (TradingView Lightweight Charts). 현재 컨테이너에 바로 그린다."""
    return LW.render([{"name": name, "data": series, "color": color, "area": area}], title=title, height=height, key=key,
                     hlines=[(y, c, f"{y:g}") for y, c in hlines], default_range=default_range)


def line(series: pd.Series, title: str, hlines=(), height=260, color="#42A5F5"):
    fig = go.Figure(go.Scatter(x=series.index, y=series.values, line=dict(color=color, width=2)))
    for y, c in hlines:
        fig.add_hline(y=y, line=dict(color=c, dash="dot"))
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=35, b=10), title=title)
    return fig


# ---------------------------------------------------------------------------
# 차트
# ---------------------------------------------------------------------------

def price_chart(a: S.Analysis, days: int = 500, show_plan: bool = True):
    px, bf, tf = a.px.iloc[-days:], a.bf.iloc[-days:], a.tf.iloc[-days:]
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.6, 0.12, 0.28], vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(x=px.index, open=px["open"], high=px["high"], low=px["low"], close=px["close"], name="가격",
                                 increasing_line_color="#ef5350", decreasing_line_color="#2962ff"), 1, 1)
    fig.add_trace(go.Scatter(x=bf.index, y=bf["ema50"], name="EMA50", line=dict(color="#FF9800", width=1)), 1, 1)
    fig.add_trace(go.Scatter(x=bf.index, y=bf["ema200"], name="EMA200", line=dict(color="#AB47BC", width=1.5)), 1, 1)
    fig.add_trace(go.Scatter(x=bf.index, y=bf["bb_lower"], name="BB 하단", line=dict(color="gray", width=1, dash="dot")), 1, 1)
    sig = bf[bf["signal"]]
    fig.add_trace(go.Scatter(x=sig.index, y=px.loc[sig.index, "low"] * 0.97, mode="markers+text", name="BOTTOM",
                             marker=dict(symbol="triangle-up", size=13, color="#00E676"), text=["B"] * len(sig), textposition="bottom center"), 1, 1)
    ts = tf[tf["top_signal"]]
    fig.add_trace(go.Scatter(x=ts.index, y=px.loc[ts.index, "high"] * 1.03, mode="markers+text", name="TOP",
                             marker=dict(symbol="triangle-down", size=13, color="#FF1744"), text=["T"] * len(ts), textposition="top center"), 1, 1)
    if show_plan and a.plan:
        for e in a.plan["entries"]:
            fig.add_hline(y=e["가격"], line=dict(color="#00C853", dash="dash", width=1), annotation_text=f"{e['차수']} {e['근거']}",
                          annotation_position="left", row=1, col=1)
        fig.add_hline(y=a.plan["stop"], line=dict(color="#FF1744", width=1.5), annotation_text="손절", annotation_position="left", row=1, col=1)
        for t in a.plan["targets"]:
            fig.add_hline(y=t["가격"], line=dict(color="#FF9100", dash="dash", width=1), annotation_text=f"목표 {t['구분']}",
                          annotation_position="left", row=1, col=1)
    colors = np.where(px["close"] >= px["open"], "rgba(239,83,80,.5)", "rgba(41,98,255,.5)")
    fig.add_trace(go.Bar(x=px.index, y=px["volume"], marker_color=colors, name="거래량", showlegend=False), 2, 1)
    fig.add_trace(go.Scatter(x=bf.index, y=bf["score_sm"], name="바닥 점수", line=dict(color="#00E676", width=2), fill="tozeroy",
                             fillcolor="rgba(0,230,118,.12)"), 3, 1)
    fig.add_trace(go.Scatter(x=tf.index, y=tf["top_score"].ewm(span=3).mean(), name="고점 점수", line=dict(color="#FF1744", width=1.5)), 3, 1)
    fig.add_hline(y=C.BF_SIGNAL_TH, line=dict(color="#00E676", dash="dot", width=1), row=3, col=1)
    fig.update_layout(height=780, xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=30, b=10),
                      legend=dict(orientation="h", y=1.03), hovermode="x unified")
    fig.update_yaxes(range=[0, 100], row=3, col=1, title_text="점수")
    if a.plan:
        lo = min([px["low"].min(), a.plan["stop"]])
        hi = max([px["high"].max()] + [t["가격"] for t in a.plan["targets"] if t["가격"] < px["high"].max() * 1.6])
        fig.update_yaxes(range=[lo * 0.95, hi * 1.03], row=1, col=1)
    return fig


@st.cache_data(ttl=60, show_spinner=False, max_entries=48)
def chart_frames(ticker: str, tf: str):
    """봉 종류별 OHLCV + 바닥/고점 점수. 데이터가 너무 적으면 None."""
    df = CD.frames(ticker, tf)
    if df is None or df.empty or len(df) < 30:
        return None
    try:
        return df, T.bottom_finder(df, use_htf=tf == "일"), T.top_finder(df, use_htf=tf == "일")
    except Exception:
        empty = pd.DataFrame(index=df.index)
        return df, empty, empty


@st.cache_data(ttl=3600 * 6, show_spinner=False, max_entries=48)
def chart_events(ticker: str):
    out = CD.events(ticker)
    _READY[("ev", ticker)] = time.time()
    return out


BENCH = {"us": "SPY", "kr": "^KS11", "jp": "^N225", "cn": "000001.SS", "hk": "^HSI", "crypto": "BTC-USD"}
TF_DEFAULT_DAYS = {"1분": 1, "3분": 1, "5분": 5, "15분": 5, "30분": 31, "1시간": 31, "2시간": 92, "3시간": 92, "4시간": 92,
                   "일": 366, "주": 1827, "월": 0}


def _chart_extra(tfs: list, page: bool) -> dict:
    """차트 전체보기용: 봉 목록 · 관심종목 · 아래 메뉴."""
    try:
        watch = [{"t": d.get("ticker", ""), "n": d.get("name", "") or ""} for d in W.load() if d.get("ticker")][:80]
    except Exception:  # noqa: BLE001
        watch = []
    return {"tfs": tfs, "watch": watch, "menus": CHART_MENUS}


def _lvl_bus():
    """차트(iframe)가 숨은 입력칸에 적어 보낸 가격 알림 추가/삭제를 저장한다."""
    import json as _js
    from bottomfinder import level_alerts as LA
    try:
        m = _js.loads(st.session_state.get("chart_alert_bus") or "{}")
        if m.get("op") == "add":
            r = LA.add(m["t"], m.get("n") or m["t"], float(m["lo"]), float(m["hi"]), m.get("id"))
            st.toast(f"🔔 {r['name']} {LA.describe(r)} — 지날 때마다 알려 드릴게요")
        elif m.get("op") == "del":
            LA.delete(m["id"])
            st.toast("🔕 가격 알림을 지웠어요")
    except Exception as e:  # noqa: BLE001
        st.toast(f"알림 저장 실패: {e}")


# 차트 아래 '표시 설명' — 신호 화살표 · 이벤트 점이 정확히 무엇인지
CHART_KEY_HTML = AS.CHART_KEY_HTML


def _events_now(tk: str) -> list:
    """실적·배당 일정: 이미 받아 둔 것이 있으면 바로, 없으면 뒤에서 받고 지금은 빈 목록 (차트를 먼저 띄움)."""
    if _is_ready("ev", tk):
        return chart_events(tk)
    _warm("ev", tk)
    return []


def render_tv_chart(a: S.Analysis, key: str = "an", height: int = 720, page: bool = False):
    tfs = list(CD.TIMEFRAMES)
    tfsel = st.segmented_control("봉", tfs, default=US.setting("chart_tf", "일") if US.setting("chart_tf", "일") in tfs else "일",
                                 key=f"tf_{key}_{a.ticker}", label_visibility="collapsed") or "일"
    if tfsel != US.setting("chart_tf", "일"):
        US.set_setting("chart_tf", tfsel)
    cur = {"kr": "KRW", "jp": "JPY", "cn": "CNY", "hk": "HKD"}.get(a.market, "USD")
    intraday = tfsel in CD.INTRADAY
    if tfsel == "일":
        px, bf, tf = a.px, a.bf, a.tf
    else:
        fr = chart_frames(a.ticker, tfsel)   # 같은 화면 안 · '불러오는 중' 표시 없이 (이전 차트를 그대로 두었다 바꿈)
        if fr is None:
            st.info(f"이 종목은 {tfsel}봉 데이터를 받지 못해 일봉으로 표시합니다. (무료 분봉 제공 범위: {CD.LIMIT_NOTE.get(tfsel, '')})")
            px, bf, tf, tfsel, intraday = a.px, a.bf, a.tf, "일", False
        else:
            px, bf, tf = fr
    note = f" · 무료 분봉 제공 범위 {CD.LIMIT_NOTE[tfsel]}" if tfsel in CD.LIMIT_NOTE else ""
    _extra = _chart_extra(tfs, page)
    _rb = _tech_badge(a)
    if _rb:
        _extra["rating"] = _rb
    if US.setting("easy_mode", False):
        _extra["easy"] = 1
    _dxk = None
    try:   # 🪙 코인: 파생·주문흐름 지표(미결제약정 · 펀딩비 · 롱숏 · 테이커 · 프리미엄 · 청산 히트맵)용 데이터 — 뒤에서 받고 화면은 안 기다림
        from bottomfinder import derivs as DX, swr as SW
        _coin = DX.coin_of(a.ticker)
        if _coin:
            _dxk = f"dx|{a.ticker}|{tfsel}"
            _rw = SW.get(_dxk, lambda: DX.raw(a.ticker, tfsel), fresh=180, stale=3600, block=False)
            _extra["coin"] = _coin
            _extra["dx"] = DX.align(_rw, px) if _rw else {"wait": 1}
            if _rw:
                _dxk = None
    except Exception:  # noqa: BLE001
        _dxk = None
    if page:   # 📍 가격 알림: 저장 통로(숨은 입력칸) + 이 종목 알림 목록
        @st.fragment
        def _bus():   # 조각 안에 두어 알림을 저장해도 이 칸만 다시 그림 (화면 전체가 다시 계산되지 않아 로딩 표시 · 차트 새로 고침 없음)
            st.text_input("bus", key="chart_alert_bus", on_change=_lvl_bus, label_visibility="collapsed")
        _bus()
        st.markdown("<style>.st-key-chart_alert_bus{position:absolute!important;left:-9999px!important;height:0!important;overflow:hidden!important}</style>",
                    unsafe_allow_html=True)
        sk = f"_lvl_snap_{a.ticker}"
        if True:
            try:
                from bottomfinder import level_alerts as LA
                st.session_state[sk] = LA.for_ticker(a.ticker)
            except Exception:  # noqa: BLE001
                st.session_state[sk] = []
        _extra["alerts"] = st.session_state[sk]
    html = TV.build(px, bf, tf, a.plan, key=a.ticker, tf_name=tfsel, intraday=intraday, bars_per_day=CD.bars_per_day(px, tfsel),
                    currency=cur, events=_events_now(a.ticker) if not intraday or tfsel in ("1시간", "2시간", "3시간", "4시간") else [],
                    default_days=TF_DEFAULT_DAYS.get(tfsel), height=height, page=page, name=a.name or "", extra=_extra)
    components.html(html, height=height + 4)
    if _dxk:
        _wait_dx(_dxk)
    if not page and not _is_ready("ev", a.ticker):
        _wait_full(None, a.ticker)
    st.markdown(CHART_KEY_HTML + (f"<div class='small' style='margin-top:4px'>{note.lstrip(' ·')}</div>" if note else ""), unsafe_allow_html=True)


def pe_chart(band: dict):
    pe = band["pe"]
    fig = go.Figure(go.Scatter(x=pe.index, y=pe, name="PER", line=dict(color="#42A5F5", width=2)))
    for q, nm, col in ((0.1, "하위10%", "#00C853"), (0.25, "하위25%", "#64DD17"), (0.5, "중앙", "#FFD600"), (0.75, "상위25%", "#FF9100"),
                       (0.9, "상위10%", "#FF1744")):
        fig.add_hline(y=band["q"].loc[q], line=dict(color=col, dash="dash"), annotation_text=f"{nm} {band['q'].loc[q]:.1f}")
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), title="과거 PER 밴드 (5년)")
    return fig


def equity_chart(bt: dict, bt2: dict | None, btt: dict | None = None):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=bt["buy_hold"].index, y=bt["buy_hold"], name="단순 보유(Buy&Hold)", line=dict(color="gray")))
    if btt:
        fig.add_trace(go.Scatter(x=btt["equity"].index, y=btt["equity"], name="📈 추세 보유형", line=dict(color="#FF9100", width=2.5)))
    fig.add_trace(go.Scatter(x=bt["equity"].index, y=bt["equity"], name="🔁 스윙형", line=dict(color="#00C853", width=1.5)))
    if bt2:
        fig.add_trace(go.Scatter(x=bt2["equity"].index, y=bt2["equity"], name="스윙형 + 유동성 필터", line=dict(color="#2979FF", width=1, dash="dot")))
    fig.update_yaxes(type="log", title="자산 (시작=1)")
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=1.08))
    return fig


# ---------------------------------------------------------------------------
# 페이지: 종목 분석
# ---------------------------------------------------------------------------

def _search_fn(q: str):
    try:
        return [(SR.label(x), x["symbol"]) for x in SR.search(q)]
    except Exception:
        return []


@st.fragment
def symbol_search(key: str = "sym_search", mode: str = "open",
                  placeholder: str = "종목명 · 티커 · 코인 검색"):
    """TradingView 스타일 검색창. 각 결과 앞 ☆ = 관심종목 등록, 줄 클릭/Enter = 열기(mode='open') 또는 추가(mode='add').
    타이핑 중엔 이 부분만 다시 그린다."""
    qk, ck = f"{key}_q", f"{key}_clear"
    q = st.session_state.get(qk, "")
    found = SR.search(q) if q else []
    results = [{"symbol": x["symbol"], "name": x["name"], "type": x["type"], "exchange": x["exchange"],
                "region": SR._REGION.get(x["flag"], "")} for x in found]
    res = UI.search_box(key, results, q, placeholder, clear=st.session_state.get(ck, 0), mode=mode, starred=W.tickers())
    newq = getattr(res, "query", None)
    if newq is not None and newq != q:
        st.session_state[qk] = newq
        st.rerun(scope="fragment")
    star = getattr(res, "star", None)
    if star:
        parts = star.split("|")
        sym = parts[0]
        nm = next((r["name"] for r in results if r["symbol"] == sym), sym)
        want = parts[1] == "1" if len(parts) >= 3 else not W.has(sym)   # 화면에 보이는 별 상태 그대로 저장
        if want:
            W.add(sym, nm)
        else:
            W.remove(sym)
        st.toast(f"⭐ {nm} 관심종목 등록" if want else f"{nm} 관심종목 해제")
    pick = getattr(res, "pick", None)
    if pick:
        nm = next((r["name"] for r in results if r["symbol"] == pick), pick)
        st.session_state[qk] = ""
        st.session_state[ck] = st.session_state.get(ck, 0) + 1
        if mode == "add":
            W.add(pick, nm)
            st.toast(f"⭐ {nm} 관심종목에 추가했습니다")
        else:
            st.session_state["ticker"] = pick
        st.rerun(scope="app")


# ---------------------------------------------------------------------------
# 실시간 갱신
# ---------------------------------------------------------------------------

def live_on() -> bool:
    return bool(st.session_state.get("live", True))


WATCH_SEC = 60                 # 관심종목 등수 · 가격 칸을 다시 계산하는 간격 (바닥 · 고점 점수는 5분 — watchscores.FULL_SEC)
PRICE_SEC, SCORE_SEC = 2, 10   # 시세는 2초마다, 점수는 10초마다 (선택 상자 없이 늘 실시간)


def price_every() -> int | None:
    return PRICE_SEC if live_on() else None


def recalc_every() -> int:
    return SCORE_SEC


def live_hero(a: S.Analysis, mkt: str):
    """종목 히어로 (이름 · 실시간 시세 · 52주 위치 · 핵심 지표) — N초마다 이 부분만 다시 그림."""
    @st.fragment(run_every=price_every())
    def _hero():
        q = {}
        if live_on():   # 서버 공용 캐시: 2초마다 새로 받고, 받는 동안엔 직전 시세를 바로 보여 줌
            from bottomfinder import swr as SWR
            q = SWR.get(("q1", a.ticker), lambda: live_quote(a.ticker), PRICE_SEC, 120,
                        block=("q1", a.ticker) not in SWR._store) or {}   # noqa: SLF001
        V_OV.hero(a, mkt, q, live_on())
    _hero()


def _kst_now():
    """한국 시각 (사이트 서버는 UTC 라 datetime.now() 를 쓰면 9시간 틀림)."""
    from datetime import timedelta, timezone
    return datetime.now(timezone(timedelta(hours=9)))


def _score_key(a) -> tuple:
    r = lambda v: None if v is None else round(float(v), 1)  # noqa: E731
    return (r(a.total), r(a.top_total), a.label)


def auto_recalc(key: str, a=None):
    """실시간: 10초마다 점수를 뒤에서 새로 계산해 보고, 점수가 바뀌었을 때만 화면 전체를 새로 그린다.
    (새 데이터가 들어와야 점수가 바뀌므로, 값이 같으면 화면을 건드리지 않아 깜빡이지 않음)"""
    if not live_on() or a is None:
        return
    from bottomfinder import swr as SWR
    shown = _score_key(a)
    tk = a.ticker

    def _fresh():
        sent = {"kr": cached_kr_sent, "us": cached_us_sent}.get(a.market, lambda: None)()
        if a.market in D.ASIA:
            sent = cached_asia_sent(a.market)
        return S.analyze(tk, sentiment_cache=sent, light=False, regime=cached_regime())

    @st.fragment(run_every=SCORE_SEC)
    def _timer():
        new = SWR.get(("an", tk), _fresh, SCORE_SEC, 600, block=False)
        if new is not None and _score_key(new) != shown:
            for _x in {tk, (st.session_state.get("ticker") or "").strip()} - {""}:   # 이 종목만 비움 (다른 사람 · 다른 종목 계산은 그대로)
                try:
                    cached_analyze.clear(_x)
                except Exception:  # noqa: BLE001
                    cached_analyze.clear()
            st.rerun(scope="app")
        st.markdown("<div class='small' style='text-align:right;margin:-6px 4px 6px 0'><span class='lv-dot'></span>실시간 · 시세 2초 · 점수 10초</div>"
                    "<style>.lv-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#00E676;margin-right:6px;"
                    "box-shadow:0 0 0 0 rgba(0,230,118,.6);animation:lvp 1.6s infinite}@keyframes lvp{70%{box-shadow:0 0 0 6px rgba(0,230,118,0)}"
                    "100%{box-shadow:0 0 0 0 rgba(0,230,118,0)}}</style>", unsafe_allow_html=True)
    _timer()


def _prefetch_frames(raw: str):
    """차트를 열 때 보던 봉(주·월·분봉)의 데이터를 뒤에서 미리 받아 둔다 — 가격(일봉)과 동시에 받아 처음 열리는 시간을 줄임."""
    try:
        tk = K.resolve(raw)
        tf = st.session_state.get(f"tf_pg_{tk}") or US.setting("chart_tf", "일")
        if not tf or tf == "일" or tf not in CD.TIMEFRAMES or ("pf", tk, tf) in _BG_RUN:
            return
        _BG_RUN.add(("pf", tk, tf))

        def job():
            try:
                CD.frames(tk, tf)   # 결과는 data.py 의 짧은 캐시에 남아, 곧바로 부르는 chart_frames 가 기다리지 않음
            except Exception:  # noqa: BLE001
                pass
            finally:
                _BG_RUN.discard(("pf", tk, tf))
        import threading
        threading.Thread(target=job, daemon=True).start()
    except Exception:  # noqa: BLE001
        pass


def page_chart():
    """📉 차트 — 분석과 같은 차트를 그리기 도구 · 지표 추가가 켜진 채로 크게 본다."""
    nav = UI.nav_channel()
    pk = getattr(nav, "pick", None)
    if pk:
        st.session_state["ticker"] = pk.split("|")[0]
        st.session_state["sym_search_q"] = ""
    symbol_search()
    raw = (st.session_state.get("ticker") or "").strip()
    if not raw:   # 종목을 안 골랐으면 최근 본 종목 → 없으면 삼성전자로 바로 연다 (차트 안 왼쪽 아래에서 검색해 바꿀 수 있음)
        rec = US.get("recent", []) or []
        raw = rec[0]["t"] if rec and rec[0].get("t") else "005930.KS"
        st.session_state["ticker"] = raw
    if not raw:
        st.markdown("<div class='hero'><span class='sym'>어떤 차트를 볼까요?</span><br>"
                    "<span class='small'>위 검색창에서 종목을 고르세요. 왼쪽 도구로 선·피보나치·손익비를 그리고, ƒx 지표로 지표를 마음껏 추가할 수 있어요.</span></div>",
                    unsafe_allow_html=True)
        quick = [("005930.KS", "삼성전자"), ("000660.KS", "SK하이닉스"), ("NVDA", "엔비디아"), ("AAPL", "애플"), ("TSLA", "테슬라"), ("BTC-USD", "비트코인")]
        cols = st.columns(6)
        for i, (t, nm) in enumerate(quick):
            if cols[i].button(nm + "\n\n" + t, key=f"cq_{t}", width="stretch"):
                st.session_state["ticker"] = t
                st.rerun()
        return
    full = _is_ready("an", raw)
    _prefetch_frames(raw)   # 일봉이 아닌 봉(주·월·분)을 보던 사람: 그 봉 데이터를 동시에 받기 시작 (차례로 받으면 1~2초 더 걸림)
    if full:
        a = cached_analyze(raw)
    else:   # 처음 보는 종목: 가격 차트부터 바로 → 전체 분석은 뒤에서
        nm = ""
        try:
            for r in (US.get("recent", []) or []) + [{"t": d.get("ticker"), "n": d.get("name")} for d in W.load()]:
                if r.get("t") == raw and r.get("n"):
                    nm = r["n"]
                    break
        except Exception:  # noqa: BLE001
            pass
        a = quick_chart(raw, nm)
        if a is not None:
            _warm("an", raw)
    if a is None:
        EL.note("종목 데이터 없음", "분석/차트에 필요한 가격 데이터를 받지 못함")
        _no_data(raw)
        return
    if not full or not _is_ready("ev", a.ticker):
        _wait_full(raw, a.ticker)
    if full and st.session_state.get("_recent_last") != a.ticker:   # 차트에서 본 종목도 '최근 본 종목' 맨 앞으로 → 다음에 차트를 열면 이 종목부터
        st.session_state["_recent_last"] = a.ticker
        US.push_recent(a.ticker, a.name)
    px = a.px["close"].dropna()
    chg = (px.iloc[-1] / px.iloc[-2] - 1) * 100 if len(px) > 1 else 0
    st.markdown(f"<div style='display:flex;align-items:baseline;gap:10px;flex-wrap:wrap'><span style='font-size:1.25rem;font-weight:800'>{__import__('html').escape(a.name or a.ticker)}</span>"
                f"<span class='small'>{a.ticker}</span><span style='font-weight:800;color:{'#ef5350' if chg >= 0 else '#5B9CFF'}'>{chg:+.2f}%</span></div>",
                unsafe_allow_html=True)
    render_tv_chart(a, key="pg", height=800, page=True)


@st.cache_data(ttl=900, show_spinner=False, max_entries=64)
def _tv_rating(ticker: str, last: str, df: pd.DataFrame) -> dict:
    from bottomfinder import tvrating as TVR
    return TVR.multi(df)


def _tech_badge(a) -> dict | None:
    """🧭 차트 위쪽 버튼 — 한 줄 종합 (추세 + 바닥/고점 점수) · 누르면 기술 등급(트레이딩뷰 방식) 자세히."""
    try:
        from bottomfinder import tvrating as TVR
        df = a.px[[c for c in ("open", "high", "low", "close", "volume") if c in a.px]].dropna(subset=["close"]).tail(1500)
        m = _tv_rating(a.ticker, str(df.index[-1]), df)
        b = TVR.chart_badge(m)
        if not b:
            return None
        tech = (m.get("일봉") or {}).get("all")
        short, col, why = TVR.verdict(tech, a.total, a.top_total)
        b["html"] = (f"<div style='margin-bottom:10px;font-size:13px'><b style='color:{col}'>종합: {short}</b><br>{why}<br>"
                     f"<span style='color:#9AA0B4'>추세(기술 등급) {b['short']} · 바닥 점수 {a.total or 0:.0f} · 고점 점수 {a.top_total or 0:.0f}</span></div>"
                     + b["html"])
        b.update(short=short, color=col, lead="종합")
        return b
    except Exception:  # noqa: BLE001
        return None


ANX_CSS = AS.ANX_CSS
_ANX_POP = [("005930.KS", "삼성전자"), ("000660.KS", "SK하이닉스"), ("^KS11", "코스피"), ("NVDA", "엔비디아"), ("AAPL", "애플"), ("TSLA", "테슬라"),
            ("SMH", "반도체 ETF"), ("QQQ", "나스닥100"), ("SPY", "S&P500"), ("BTC-USD", "비트코인"), ("ETH-USD", "이더리움"), ("SOL-USD", "솔라나")]


def _anx_badge(t: str, nm: str) -> str:
    import html as _h
    h = sum(ord(c) * (i + 7) for i, c in enumerate(t)) % 360
    ch = (str(nm or t).lstrip("^").strip() or "?")[0].upper()
    return f"<span class='anx-lg' style='background:linear-gradient(135deg,hsl({h},58%,46%),hsl({(h + 40) % 360},62%,34%))'>{_h.escape(ch)}</span>"


def _anx_sub(t: str) -> str:
    mk = {"kr": "한국", "us": "미국", "crypto": "코인", "jp": "일본", "cn": "중국", "hk": "홍콩"}.get(D.market_of(t), "")
    if t.startswith("^"):
        mk = "지수"
    return f"{t.replace('.KS', '').replace('.KQ', '').replace('-USD', '').lstrip('^')}{' · ' + mk if mk else ''}"


def _anx_px(t: str, q: dict | None) -> str:
    if not q or q.get("가격") is None:
        return ("<span class='anx-px' aria-label='가격 불러오는 중'><i class='skel' style='width:64px;height:14px'></i>"   # 고장처럼 보이는 '—' 대신 반짝이는 자리표시
                "<i class='skel' style='width:42px;height:11px;margin-top:4px'></i></span>")
    p, c = float(q["가격"]), float(q.get("등락%") or 0)
    mk = D.market_of(t)
    ps = f"{p:,.0f}" if mk == "kr" or (p >= 1000 and not t.startswith("^")) else f"{p:,.2f}"
    cls = "anx-up" if c > 0 else "anx-dn" if c < 0 else "anx-fl"
    return f"<span class='anx-px'><b>{ps}</b><small class='{cls}'>{c:+.2f}%</small></span>"


def _anx_row(t: str, nm: str, right: str) -> str:
    import html as _h
    return (f"<div class='anx-r' data-bfnav='{_h.escape(t)}'>{_anx_badge(t, nm)}<span class='anx-nm'><b>{_h.escape(nm)}</b>"
            f"<small>{_h.escape(_anx_sub(t))}</small></span>{right}</div>")


@st.fragment(run_every=6)
def _anx_popular():
    q = live_quotes(tuple(t for t, _ in _ANX_POP), block=False) or {}
    st.markdown("<div class='anx-sec'>인기 종목<span>한국 · 미국 · 코인</span></div><div class='anx-list'>"
                + "".join(_anx_row(t, nm, _anx_px(t, q.get(t))) for t, nm in _ANX_POP) + "</div>", unsafe_allow_html=True)


def _no_data(raw: str) -> None:
    """시세가 없는 종목: 친절한 안내 (검색 목록에는 있지만 무료 시세에 가격이 없는 경우)."""
    tk = str(raw or "").upper()
    why = ("코넥스 종목은 무료 시세(야후)에 가격이 없어요." if tk.endswith(".KQ") and tk.split(".")[0] in _konex_codes()
           else "아주 작은 종목 · 새로 상장한 종목 · 거래 정지 · 상장 폐지 종목은 무료 시세에 가격이 없을 수 있어요.")
    st.info(f"데이터 없음 — '{raw}' 종목의 가격 데이터를 받지 못해 차트를 열 수 없어요. {why} 다른 종목을 검색해 보세요.")


@functools.lru_cache(maxsize=1)
def _konex_codes() -> frozenset:
    try:
        import json as _j
        from bottomfinder import search as _S
        return frozenset(r[2] for r in _j.loads(_S.EXT_FILE.read_text(encoding="utf-8"))["rows"] if r[4] == "KONEX")
    except Exception:  # noqa: BLE001
        return frozenset()


def analyze_home():
    """📈 분석 첫 화면 — 증권사 앱처럼: 최근 본 종목 · 인기 종목(시세) · 지금 바닥권 상위. 누르면 바로 분석."""
    import html as _h
    st.markdown(ANX_CSS + "<div class='anx-h'>무엇을 분석할까요?</div><div class='anx-sub'>종목을 누르면 바로 분석해요</div>", unsafe_allow_html=True)
    rec = [r for r in (US.get("recent", []) or []) if r.get("t")][:10]
    if rec:
        st.markdown("<div class='anx-sec'>최근 본 종목</div><div class='anx-chips'>" + "".join(
            f"<span class='anx-chip' data-bfnav='{_h.escape(r['t'])}'>{_anx_badge(r['t'], r.get('n') or r['t'])}"
            f"{_h.escape(UI.short_name(r.get('n') if r.get('n') and r.get('n') != r['t'] else r['t'].replace('-USD', ''), 12))}</span>" for r in rec) + "</div>",
            unsafe_allow_html=True)
    _anx_popular()
    res = DS.load()
    if res:
        df = pd.DataFrame(res["rows"])
        d = df[df["total"].notna()].sort_values("total", ascending=False).head(6)
        if len(d):
            st.markdown(f"<div class='anx-sec'>지금 바닥권 상위<span>{res['time'][5:16].replace('T', ' ')} 기준</span></div><div class='anx-list'>"
                        + "".join(_anx_row(r["ticker"], UI.short_name(r["name"] if r["name"] and r["name"] != r["ticker"] else r["ticker"].replace("-USD", ""), 16),
                                           f"<span class='anx-sc'>바닥 {r['total']:.0f}점</span>") for _, r in d.iterrows()) + "</div>", unsafe_allow_html=True)


def page_analyze():
    nav = UI.nav_channel()   # 검색에서 고른 종목 — 계산 중인 화면을 끊고 바로 연다
    pk = getattr(nav, "pick", None)
    if pk:
        st.session_state["ticker"] = pk.split("|")[0]
        st.session_state["sym_search_q"] = ""   # 입력창은 브라우저에서 이미 비웠다
    symbol_search()  # 검색창은 한 줄 전체 폭 (오른쪽이 잘리지 않도록)
    raw = (st.session_state.get("ticker") or "").strip()
    if not raw:
        with st.container(key="an_home"):   # 빠른 선택 화면 (종목을 고르면 아래 CSS 로 바로 숨김)
            analyze_home()
        return
    # 빠른 선택에서 종목을 누르면 분석이 끝날 때까지 이전 화면의 버튼들이 화면에 남아 섞여 보이므로 즉시 숨긴다
    st.markdown("<style>.st-key-an_home{display:none!important}</style>", unsafe_allow_html=True)
    from concurrent.futures import ThreadPoolExecutor
    _tk = K.resolve(raw)
    _pre = ThreadPoolExecutor(max_workers=4)   # 분석하는 동안 실적일·차트 이벤트·기업 정보를 미리 받아 둔다
    if not D.is_crypto(_tk):
        for fn in (CD.events, D.info, PD.f_score, PD.rs_rating):
            _pre.submit(fn, _tk)
    else:
        _pre.submit(PD.crypto_liquidations, _tk.split("-")[0])
    with st.spinner(f"{raw} 분석 중… (가격·재무·리비전·심리·수급·대가·온체인·매크로)"):
        a = cached_analyze(raw)
    _pre.shutdown(wait=False)
    if a is None:
        EL.note("종목 데이터 없음", "분석/차트에 필요한 가격 데이터를 받지 못함")
        _no_data(raw)
        return
    mkt = {"us": "해외" if "." in a.ticker else "미국", "kr": "한국", "crypto": "코인", "jp": "일본", "cn": "중국", "hk": "홍콩"}[a.market]
    if st.session_state.get("_recent_last") != a.ticker:
        st.session_state["_recent_last"] = a.ticker
        US.push_recent(a.ticker, a.name)
    live_hero(a, mkt)
    try:
        ne = V_FIN.next_earnings(a.ticker) if a.market != "crypto" else None
    except Exception:
        ne = None
    b1, b2, b3 = st.columns([1.3, 1, 4], vertical_alignment="center")
    starred = W.has(a.ticker)
    if b1.button(":material/star: 관심종목 해제" if starred else "☆ 관심종목 등록", type="secondary" if starred else "primary",
                 width="stretch", key=f"star_{a.ticker}", help="별을 누르면 실시간 모니터가 이 종목을 감시합니다 (단축키 W)"):
        on = W.toggle(a.ticker, a.name)
        st.toast(f"⭐ {a.name} 관심종목에 등록 — 실시간 모니터가 감시합니다" if on else f"{a.name} 관심종목에서 뺐습니다")
        st.rerun()
    if b2.button(":material/refresh: 새로고침", width="stretch", key="refresh_an"):
        for fn in (cached_analyze, quick_chart, chart_events):      # 이 화면 것만 (예전엔 모든 화면 · 모든 사람의 저장값을 지워 전부 느려졌음)
            fn.clear()
        _READY.clear()
        for fn in (D.history, D.info, D.cnn_fear_greed, D.crypto_fear_greed, D.funding_rate):
            fn.cache_clear()
        st.rerun()
    with b3:
        auto_recalc(f"an_{a.ticker}", a)

    report = AR.build(a)
    V_OV.dashboard(a, report, ne)
    auto = st.session_state.get("ai_auto") == a.ticker
    if auto:
        st.session_state.pop("ai_auto", None)
    with st.expander(":material/smart_toy: 자동 분석 리포트 전문 — 지금 위치 · 근거 · 리스크 · 다음에 확인할 것", expanded=auto):
        render_ai(a, auto=auto, report=report)

    render_tv_chart(a)

    names = [f"{S.TITLES[k]}" for k in a.weights] + [":material/trending_down: 고점 신호", ":material/track_changes: 매매 플랜", ":material/science: 시스템 백테스트",
                                                     ":material/calendar_month: 계절성", ":material/newspaper: 뉴스·공시", ":material/receipt_long: 실적·재무",
                                                     ":material/bolt: 장중 호가 · 수급"]
    tabs = st.tabs(names, key=f"an_tabs_{a.ticker}", on_change="rerun")
    if getattr(tabs[-1], "open", False):   # 장중 호가·수급은 그 탭을 연 동안만 받아서 갱신 (나머지 탭은 기존처럼 모두 그림)
        with tabs[-1]:
            try:
                _view_mod("daytrade").render_live(a.ticker)
            except Exception as e:  # noqa: BLE001
                __import__("bottomfinder.errlog", fromlist=["note"]).note("장중 호가·수급 오류", e)
                st.warning(f"장중 호가·수급 오류: {e}")
    for tab, k in zip(tabs, a.weights):
        with tab:
            render_block(a, k)
    with tabs[len(a.weights)]:
        block_table(a.blocks["top"])
        tf = a.tf.iloc[-1]
        st.caption(f"차트 고점 세부: 과매수 {tf['tA']:.1f}/25 · 위치 {tf['tB']:.1f}/15 · 분출 {tf['tC']:.1f}/20 · 약세다이버전스 {tf['tD']:.1f}/15 · "
                   f"하락반전 {tf['tE']:.1f}/15 · 주봉 {tf['tF']:.1f}/10")
    with tabs[len(a.weights) + 1]:
        render_plan(a)
    with tabs[len(a.weights) + 2]:
        render_backtest(a)
    with tabs[len(a.weights) + 3]:
        sea = T.seasonality(a.px)
        fig = go.Figure(go.Bar(x=sea["월"], y=sea["평균수익률"], marker_color=np.where(sea["평균수익률"] >= 0, "#ef5350", "#2962ff"),
                               text=[f"{p:.0f}%" for p in sea["상승확률"]], textposition="outside"))
        fig.update_layout(height=320, title="월별 평균 수익률 (막대 위 = 상승 확률)", margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")
        st.dataframe(sea, hide_index=True)
    with tabs[len(a.weights) + 4]:
        render_news(a)
    with tabs[len(a.weights) + 5]:
        V_FIN.render(a)


def render_block(a: S.Analysis, k: str):
    blk = a.blocks[k]
    block_table(blk)
    ex = blk.extra
    if k == "valuation":
        if "band" in ex:
            st.plotly_chart(pe_chart(ex["band"]), width="stretch")
        rev = ex.get("revision")
        if rev and "table" in rev:
            st.markdown("**애널리스트 EPS 추정치 추이** (current vs 7/30/60/90일 전)")
            st.dataframe(rev["table"], width="stretch")
        if "finance" in ex and not ex["finance"].empty:
            st.markdown("**연간 실적 (네이버, E=컨센서스)**")
            st.dataframe(ex["finance"], width="stretch")
        if "stats" in ex and ex["stats"].get("researches"):
            st.markdown("**최근 증권사 리포트**")
            st.dataframe(pd.DataFrame(ex["stats"]["researches"])[["wdt", "bnm", "tit"]].rename(columns={"wdt": "날짜", "bnm": "증권사", "tit": "제목"}),
                         hide_index=True, width="stretch")
    if k == "sentiment":
        if "vix9d_ratio" in ex:
            st.plotly_chart(line(ex["vix9d_ratio"].iloc[-400:], "VIX9D / VIX (1 초과 = 단기 패닉 역전)", [(1, "#FF1744")]), width="stretch")
        if "pcr" in ex:
            st.plotly_chart(line(ex["pcr"], "CBOE 풋/콜 비율 (5일 평균)", [(1.1, "#FF1744"), (0.8, "gray")], color="#AB47BC"), width="stretch")
        if "fng" in ex:
            st.plotly_chart(line(ex["fng"].iloc[-365:], "Crypto Fear & Greed", [(25, "#00C853"), (75, "#FF1744")]), width="stretch")
        if "stable" in ex:
            st.plotly_chart(line(ex["stable"].iloc[-730:] / 1e9, "스테이블코인 총 공급 ($B)", color="#26A69A"), width="stretch")
        if "us" in ex:
            st.markdown("**포함된 미국 심리 세부**")
            block_table(ex["us"])
    if k == "smart_money":
        h = ex.get("holders")
        if h is not None and not h.empty:
            st.markdown("**보유 슈퍼인베스터 (Dataroma 13F)**")
            st.dataframe(h, hide_index=True, width="stretch")
        oi = ex.get("openinsider")
        if oi is not None and not oi.empty:
            st.markdown(f"**내부자 거래 1년 (Form 4 · 출처 {oi.attrs.get('source', '')})** — P=장내매수, S=매도")
            st.dataframe(oi, hide_index=True, width="stretch")
    if k == "flow":
        tr = ex.get("trend")
        if tr is not None and not tr.empty:
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            fig.add_trace(go.Bar(x=tr.index, y=tr["foreign"].cumsum(), name="외국인 누적", marker_color="#2979FF", opacity=.6))
            fig.add_trace(go.Bar(x=tr.index, y=tr["institution"].cumsum(), name="기관 누적", marker_color="#FF9100", opacity=.6))
            fig.add_trace(go.Scatter(x=tr.index, y=tr["close"], name="종가", line=dict(color="#ef5350", width=2)), secondary_y=True)
            fig.update_layout(height=360, barmode="group", title="외국인·기관 누적 순매수 vs 주가 (60일)", margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig, width="stretch")
            st.dataframe(tr.iloc[::-1].head(20), width="stretch")
    if k == "cycle":
        c = a.px["close"]
        if "logreg" in ex:
            reg = ex["logreg"]
            fig = go.Figure(go.Scatter(x=c.index, y=c, name="BTC", line=dict(color="#FF9800")))
            for m, nm, col in ((-1, "-1σ 바닥", "#00C853"), (0, "공정가", "#FFD600"), (1, "+1σ 과열", "#FF1744")):
                fig.add_trace(go.Scatter(x=reg["fair"].index, y=reg["fair"] * 10 ** (m * reg["sd"]), name=nm, line=dict(color=col, dash="dash")))
            fig.update_yaxes(type="log")
            fig.update_layout(height=380, title="BTC 로그 회귀 밴드", margin=dict(l=10, r=10, t=35, b=10))
            st.plotly_chart(fig, width="stretch")
        g1, g2 = st.columns(2)
        if "mvrv" in ex:
            g1.plotly_chart(line(ex["mvrv"].iloc[-2500:], "MVRV (1 미만 바닥 · 3.5 이상 천장)", [(1, "#00C853"), (3.5, "#FF1744")], color="#FF9800"),
                            width="stretch")
        if "ribbons" in ex:
            rb = ex["ribbons"]
            fig = go.Figure([go.Scatter(x=rb["m30"].index, y=rb["m30"], name="해시레이트 30일", line=dict(color="#00C853")),
                             go.Scatter(x=rb["m60"].index, y=rb["m60"], name="60일", line=dict(color="#FF1744"))])
            fig.update_layout(height=260, title="Hash Ribbons", margin=dict(l=10, r=10, t=35, b=10))
            g2.plotly_chart(fig, width="stretch")
    if k == "derivatives":
        g1, g2 = st.columns(2)
        if len(ex.get("oi", [])):
            g1.plotly_chart(line(ex["oi"] / 1e9, "미결제약정 ($B, 30일)", color="#2979FF"), width="stretch")
        if len(ex.get("funding", [])):
            g2.plotly_chart(line(ex["funding"] * 100, "펀딩비 (%/8h)", [(0, "gray")], color="#FF9800"), width="stretch")


def render_plan(a: S.Analysis):
    p = a.plan
    if not p:
        return
    if a.trend:
        tr = a.trend
        st.markdown(f"#### :material/trending_up: 추세 보유형 기준")
        st.markdown(f"<div class='action' style='color:{tr['color']};border-color:{tr['color']}'>{tr['text']}</div>", unsafe_allow_html=True)
        st.caption(f"EMA200 {fmt(tr['ema200'])} · 현재가 이격 {tr['dist_ema200'] * 100:+.1f}%")
        st.markdown("#### :material/repeat: 스윙형 기준")
    st.markdown(f"<div class='action' style='color:{p['color']};border-color:{p['color']}'>{p['action']}</div>", unsafe_allow_html=True)
    st.caption(f"바닥 점수 {fmt(a.total, 0)} / 고점 점수 {fmt(a.top_total, 0)} 기준 판정. ATR(14) = {fmt(p['atr'])}")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### 🟢 분할 매수 가격대")
        st.dataframe(pd.DataFrame(p["entries"]).round(2), hide_index=True, width="stretch")
        st.markdown(f"#### :material/block: 손절가: **{fmt(p['stop'])}** ({p['stop_pct']:+.1f}%)")
        st.caption("가장 낮은 매수 가격대 − ATR×1.5. 종가 기준 이탈 시 전량 정리.")
    with c2:
        st.markdown("#### 🟠 분할 매도 가격대")
        if p.get("exits"):
            st.dataframe(pd.DataFrame(p["exits"]).round(2), hide_index=True, width="stretch")
        elif p["targets"]:
            st.dataframe(pd.DataFrame(p["targets"]).round(2), hide_index=True, width="stretch")
        else:
            st.write("현재가 위 의미 있는 저항 없음 (신고가 영역) → 추적 손절로 대응")
        st.markdown("**매도 원칙**: TOP 신호 시 보유분 50% 매도 · 수익 20% 이상부터 최고 종가 − ATR×3.5 추적 손절")
    st.info("매수 가격대 = 매물대(가격대별 거래량) 지지 · 볼린저 하단 · 52주 저가 · 적정가(PER 밴드) · 200주선 중 현재가 아래 4% 이상 간격의 3개 · "
            "매도 가격대 = 매물대 저항 · 52주 고가 · 적정가(PER 밴드) 중 현재가 위 4% 이상 간격의 3개 (부족하면 변동폭(ATR) 배수로 채움)")
    with st.expander(":material/calculate: 얼마나 살까? — 손절가 기준 매수 수량 계산"):
        try:
            from bottomfinder import signals as SG
            from bottomfinder import sizer as SZ
            mk = SZ.market_of(a.ticker)
            lc = (SG.light(mk) or {}).get("code")
            ents = [e["가격"] for e in p.get("entries") or [] if e.get("가격")]
            avg = float(sum(ents) / len(ents)) if ents else float(a.price)
            tg = (p.get("targets") or [{}])[0].get("가격")
            st.caption("분할 매수 가격대의 평균(평단)을 매수가로 넣었습니다. 지금 가격에 바로 산다면 매수가를 바꿔 보세요.")
            SZ.render(avg, float(p["stop"]), tg, a.ticker, mk, key=f"an_sz_{a.ticker}", light_color=lc)
        except Exception as e:  # noqa: BLE001
            st.caption(f"계산기를 열지 못했습니다: {e}")


def render_backtest(a: S.Analysis):
    bt, br, btt = a.bt, a.bt_regime, a.bt_trend
    if not bt:
        return
    st.markdown("""
**📈 추세 보유형 (기본 추천)** — 바닥에서 사서 추세가 끝날 때까지 보유
- 매수: BOTTOM 신호마다 자산의 1/3 · 상승추세 전환(종가>EMA200 & EMA50>EMA200) 시 남은 현금 전부
- 손절: EMA200 위로 올라서기 전(바닥 매수 단계)에만 첫 신호봉 저가−2ATR
- 매도: EMA200 위에 올라선 뒤, 종가가 EMA200 아래 2일 연속 + EMA50 하락이면 전량. TOP 신호로는 팔지 않음

**🔁 스윙형** — BOTTOM 1/3씩 매수 → TOP 신호 50% 매도 · 수익 20%↑ 추적손절 · 손절
공통: 다음 날 시가 체결, 수수료·슬리피지 편도 0.15%""")
    rows = []
    for nm, b in (("📈 추세 보유형", btt), ("🔁 스윙형", bt), ("🔁 스윙형 + 유동성 필터", br)):
        if b:
            rows.append({"전략": nm, "거래수": b["n"], "승률%": fmt(b["win"], 0), "평균 수익%": fmt(b["avg"]), "연수익(CAGR)%": fmt(b["cagr"], 1),
                         "최대낙폭%": fmt(b["mdd"], 1), "보유 기간 비중%": fmt(b["exposure"], 0)})
    rows.append({"전략": "단순 보유", "거래수": "-", "승률%": "-", "평균 수익%": "-", "연수익(CAGR)%": fmt(bt["bh_cagr"], 1),
                 "최대낙폭%": fmt(bt["bh_mdd"], 1), "보유 기간 비중%": "100"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.plotly_chart(equity_chart(bt, br, btt), width="stretch")
    st.caption("10종목·10년 평균(SPY·QQQ·AAPL·NVDA·JPM·BTC·ETH·삼성전자·SK하이닉스·KOSPI): 추세 보유형 연 16.6%/낙폭 −44% · "
               "스윙형 1.6%/−14% · 단순 보유 27.3%/−56%. 추세 보유형에서 BOTTOM 매수를 빼면 14.4% → 바닥 매수가 +2.2%p 기여.")
    t1, t2 = st.tabs(["추세 보유형 거래내역", "스윙형 거래내역"])
    with t1:
        if btt and len(btt["trades"]):
            st.dataframe(btt["trades"].iloc[::-1], hide_index=True, width="stretch")
    with t2:
        if len(bt["trades"]):
            st.dataframe(bt["trades"].iloc[::-1], hide_index=True, width="stretch")
    st.markdown("**BOTTOM 신호 후 N봉 수익 (보유 없이 신호만)**")
    r1 = lambda x, d=1: None if x is None else round(x, d)  # noqa: E731
    st.dataframe(pd.DataFrame([{"기간": k, "신호 수": v["n"], "신호 승률%": r1(v["win"]), "신호 평균%": r1(v["avg"], 2),
                                "아무 날 승률%": r1(v["base_win"]), "아무 날 평균%": r1(v["base_avg"], 2)} for k, v in a.hits.items()]),
                 hide_index=True)


def render_news(a: S.Analysis):
    if a.market == "kr":
        code = K.code_of(a.ticker)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**📰 뉴스 (네이버)**")
            nw = K.news(code)
            import html as _h
            for _, r in nw.iterrows():
                _t = _h.escape(str(r['title'])).replace("[", "&#91;").replace("]", "&#93;")
                _u = str(r['url']).replace(")", "%29").replace(" ", "%20")
                st.markdown(f"- [{_t}]({_u}) <span class='small'>{_h.escape(str(r['source']))} {str(r['datetime'])[:8]}</span>", unsafe_allow_html=True)
        with c2:
            st.markdown("**📑 공시 (DART/KOSCOM)**")
            ds = K.disclosures(code)
            if not ds.empty:
                st.dataframe(ds, hide_index=True, width="stretch")
        peers = a.blocks["valuation"].extra.get("stats", {}).get("peers") or []
        if peers:
            st.markdown("**동종업계**")
            st.dataframe(pd.DataFrame(peers)[["stockName", "closePrice", "fluctuationsRatio", "marketValue"]]
                         .rename(columns={"stockName": "종목", "closePrice": "현재가", "fluctuationsRatio": "등락%", "marketValue": "시총(백만)"}),
                         hide_index=True)
    else:
        news = [n for n in D.yahoo_news(a.ticker) if n.get("title")]
        if not news:
            st.info("최근 뉴스가 없습니다.")
            return
        from bottomfinder import lazy as LZ
        titles = [n["title"] for n in news]
        tk = f"tr|{hash(tuple(titles))}"
        got, wait_ = LZ.gather(tk, {"t": (tk, lambda: TR.ko_many(titles), 3600, 6 * 3600)}, wait=1.0, limit=20)     # 번역이 늦으면 원문부터 보여 주고 다 되면 바꿔 끼움
        kos = got["t"] or titles
        if wait_:
            st.caption("제목을 한국어로 번역하는 중이에요 — 다 되면 저절로 바뀌어요.")
        import html as _h
        rows = ""
        for n, ko in zip(news, kos):
            tm = str(n.get("time") or "")[:16].replace("T", " ")
            rows += (f"<a href='{_h.escape(n.get('url') or '#')}' target='_blank' style='text-decoration:none'><div class='ov-card' style='margin-bottom:8px;padding:11px 14px'>"
                     f"<div style='font-size:15px;font-weight:700;color:#E6E8EE;line-height:1.45'>{_h.escape(ko)}</div>"
                     f"<div class='small' style='margin-top:3px'>{_h.escape(n['title'])}</div>"
                     f"<div class='small' style='margin-top:4px;color:#6B7085'>{_h.escape(n.get('source') or '')} · {tm}</div></div></a>")
        st.markdown(rows, unsafe_allow_html=True)
        st.caption("제목은 무료 자동 번역(구글)입니다. 누르면 원문 기사가 열립니다. 실시간 속보는 '📡 실시간 뉴스' 메뉴에서 볼 수 있습니다.")


# ---------------------------------------------------------------------------
# 🤖 AI 분석
# ---------------------------------------------------------------------------

def _news_for(a: S.Analysis) -> list[dict]:
    try:
        if a.market == "kr":
            nw = K.news(K.code_of(a.ticker))
            return nw.rename(columns={"datetime": "time"}).to_dict("records") if not nw.empty else []
        return D.yahoo_news(a.ticker)
    except Exception:
        return []


def render_ai(a: S.Analysis, auto: bool = False, report: str | None = None):
    """내장 분석 리포트 (키 없이 즉시·무료, 실시간 재계산). 이 PC에 Claude 키가 이미 있으면 심층 분석 버튼이 추가로 보인다."""
    with st.container(border=False):
        st.markdown(report or AR.build(a), unsafe_allow_html=True)
        st.caption(f"{_kst_now():%H:%M:%S} 기준 데이터로 작성 · 실시간 모드에서는 점수와 함께 자동으로 다시 작성됩니다.")
    key = AI.get_key()
    if key and is_admin():  # 비용이 드는 기능이라 관리자만
        with st.expander(":material/psychology: Claude 심층 분석 (이 PC에 API 키가 설정되어 있어 사용 가능)"):
            _render_claude(a, key)


def _render_claude(a: S.Analysis, key: str, auto: bool = False):
    saved = AI.load_report(a.ticker)
    run_now = False
    c1, c2, c3 = st.columns([1.2, 1.2, 4])
    if c1.button(":material/psychology: Claude 분석 생성" if not saved else "🔄 다시 분석", type="primary", width="stretch", key=f"ai_run_{a.ticker}"):
        run_now = True
    if saved and c3:
        c3.markdown(f"<div class='small' style='padding-top:10px'>마지막 분석 {saved['time'].replace('T', ' ')} · "
                    f"{saved.get('model', '')}</div>", unsafe_allow_html=True)

    box = st.container(border=True)
    if run_now:
        meta: dict = {}
        ctx = AI.build_context(a, _news_for(a))
        with box:
            ph = st.empty()
            ph.markdown("⏳ _Claude가 데이터를 검토하고 있습니다… (보통 20~60초)_")
            buf = ""
            try:
                for chunk in AI.stream_report(ctx, api_key=key, meta=meta):
                    buf += chunk
                    ph.markdown(buf + " ▌")
                ph.markdown(buf)
                AI.save_report(a.ticker, buf, meta)
                st.caption(f"모델 {meta.get('model', AI.MODEL)} · 입력 {meta.get('input_tokens', 0):,} / 출력 {meta.get('output_tokens', 0):,} 토큰")
            except AI.AIError as e:
                ph.empty()
                st.error(str(e))
    elif saved:
        with box:
            st.markdown(saved["text"])
    else:
        with box:
            st.markdown("<span class='small'>버튼을 누르면 이 종목의 모든 지표(점수·밸류·심리·수급·온체인·매매 플랜·백테스트·뉴스)를 "
                        "Claude가 종합해 리포트를 씁니다.</span>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 페이지: 🔥 바닥권 종목
# ---------------------------------------------------------------------------

def _scan_running() -> bool:
    p = DS.progress()
    return bool(p and p.get("running") and time.time() - p.get("time", 0) < 600)


def page_bottoms():
    """🔥 바닥권 종목 + 이 앱 매수 신호의 성적 (예전 '신호 성적표' 메뉴에서 옮겨 옴)."""
    st.markdown("## :material/local_fire_department: 바닥권 종목")
    tabs = st.tabs([":material/local_fire_department: 바닥권 종목", ":material/science: 과거 10년 성적", ":material/edit_note: 추천 기록"], key="bt_tab", on_change="rerun")
    from bottomfinder.views import scorecard as SC
    for i, tab in enumerate(tabs):
        if getattr(tab, "open", True) is False:       # 고른 탭만 계산
            continue
        with tab:
            if i == 0:
                _bottoms_list()
                continue
            st.markdown(SC.CSS, unsafe_allow_html=True)
            st.markdown("<div class='small'>홈 · 🔥 바닥권 · 🚀 모멘텀에 뜨는 <b>매수 신호가 실제로 얼마나 맞았는지</b> 숨김없이 보여 줍니다.</div>",
                        unsafe_allow_html=True)
            (SC._backtest_tab if i == 1 else SC._live_tab)()  # noqa: SLF001
            st.caption("공개 데이터를 규칙대로 계산한 참고 정보입니다. 과거 성적은 미래 수익을 보장하지 않으며 투자 권유가 아닙니다.")


def _bottoms_list():
    st.caption("한국·미국 주요 종목과 코인 약 900개 중에서 **많이 떨어져 바닥에 가까운 종목**을 찾습니다. "
               "점수가 높을수록 바닥에 가깝다는 뜻이에요 (차트·가치·심리·수급을 함께 봄).")
    res = DS.load()
    c1, c2, c3 = st.columns([1.3, 1, 3])
    n2 = c2.selectbox("정밀 분석 개수", [30, 40, 60, 80], index=1, label_visibility="collapsed")

    def _start():
        subprocess.Popen([sys.executable, "-W", "ignore", "-m", "bottomfinder.deepscan", str(n2)], cwd=str(ROOT),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        DS._progress("시작", 0, 1)

    if c1.button(":material/refresh: 전체 스캔 실행 (약 1~2분)", type="primary", width="stretch", disabled=_scan_running() or not is_admin(),
                 help=None if is_admin() else "관리자만 실행할 수 있습니다 (결과는 30분마다 자동 갱신)"):
        _start()
        st.rerun()
    # 실시간 모드: 결과가 30분보다 오래되면 저절로 다시 스캔
    age_min = (time.time() - datetime.fromisoformat(res["time"]).timestamp()) / 60 if res else 1e9
    if live_on() and age_min > 30 and not _scan_running():
        _start()
        st.toast("결과가 30분 넘게 지나 바닥권 스캔을 자동으로 다시 시작했습니다 (약 1~2분).")
        st.rerun()
    if res:
        c3.markdown(f"<div class='small' style='padding-top:10px'>마지막 계산 {res['time'].replace('T', ' ')[5:16]} · {res['n_screened']}종목</div>",
                    unsafe_allow_html=True)

    @st.fragment(run_every=3)
    def prog():
        p = DS.progress()
        if _scan_running():
            st.progress(min(1.0, p["done"] / max(p["total"], 1)), text="⏳ 바닥권 종목을 새로 계산하는 중… (끝나면 자동으로 바뀝니다)")
        elif p and p.get("stage") == "완료" and st.session_state.get("_scan_seen") != p["time"]:
            fresh = DS.load()
            if fresh and (not res or fresh["time"] != res["time"]):
                st.session_state["_scan_seen"] = p["time"]
                st.rerun(scope="app")
            st.session_state["_scan_seen"] = p["time"]

    prog()
    if not res:
        st.info("아직 스캔 결과가 없습니다. 위의 '전체 스캔 실행'을 누르세요.")
        return

    df = pd.DataFrame(res["rows"])
    mk = st.segmented_control("시장", ["전체", "한국", "미국", "일본", "중국", "홍콩", "코인"], default="전체")
    f2, f3, f4 = st.columns([1.4, 1.2, 1.2])
    view = f2.segmented_control("기준", ["종합 점수", "차트 과매도"], default="종합 점수")
    excl_knife = f3.toggle("칼날(하락추세) 제외", value=False)
    only_sig = f4.toggle("최근 BOTTOM 신호만", value=False)
    m = {"미국": "us", "한국": "kr", "일본": "jp", "중국": "cn", "홍콩": "hk", "코인": "crypto"}.get(mk or "전체")
    if m:
        df = df[df["market"] == m]
    if excl_knife:
        df = df[~df["knife"]]
    if only_sig:
        df = df[df["signal_days"].fillna(99) <= 5]

    # ✅ 검증 조건 (과거 10년 재현으로 승률·수익이 확인된 바닥 신호 조건)
    from bottomfinder import edge as EG
    er = df[df["edge"].fillna(False).astype(bool)] if "edge" in df else df.iloc[0:0]
    st.markdown("#### :material/check_circle: 검증 조건 통과 — 바닥 신호")
    st.markdown("".join(EG.rule_html("bf", x) for x in ("kr", "us") if (m in (None, x)))
                + (EG.box(EG.rows_html(er.to_dict('records'), 'bf', 12)) if len(er) else
                   "<div class='small'>오늘은 검증 조건을 통과한 종목이 없습니다. 조건이 맞을 때만 사는 것도 규칙입니다.</div>"),
                unsafe_allow_html=True)

    if (view or "종합 점수") == "종합 점수":
        d = df[df["total"].notna()].sort_values("total", ascending=False)
        key = "total"
    else:
        d = df.sort_values("tech_max5", ascending=False).head(60)
        key = "tech_max5"

    tiers = [("🔥 극단 바닥권", 85, 101, "#FF1744"), ("🟢 바닥 근접", 70, 85, "#00C853"), ("🟩 바닥 구간", 60, 70, "#64DD17"),
             ("🟡 관찰", 45, 60, "#FFD600")]
    cnts = [int(((d[key] >= lo) & (d[key] < hi)).sum()) for _, lo, hi, _ in tiers]
    cols = st.columns(4)
    for col, (nm, lo, hi, colr), n in zip(cols, tiers, cnts):
        col.markdown(f"<div class='card'><h4>{nm} <span class='small'>{lo}+</span></h4><div class='v' style='color:{colr}'>{n}</div></div>",
                     unsafe_allow_html=True)

    st.markdown("#### 상위 바닥권")
    wl = {t.upper() for t in W.tickers()}
    flagmap = {"us": "US", "kr": "KR", "jp": "JP", "cn": "CN", "hk": "HK", "crypto": "₿"}
    cards = []
    for r in d.head(12).to_dict("records"):
        sc = float(r[key])
        chips = [[flagmap.get(r["market"], ""), "#9AA0B4"]]
        sd = r.get("signal_days")
        if sd is not None and not pd.isna(sd) and sd <= 5:
            chips.append([f"BOTTOM {int(sd)}일전" if sd else "BOTTOM 오늘", "#00E676"])
        if r.get("knife"):
            chips.append(["칼날", "#FF9100"])
        top_ = r.get("top")
        cards.append({"t": r["ticker"], "title": r["ticker"], "name": r.get("name") or "", "score": round(sc),
                      "color": score_color(sc), "chips": chips, "spark": r.get("spark"), "starred": r["ticker"].upper() in wl,
                      "line1": f"{fmt(r['price'], 2 if r['price'] < 1000 else 0)} · 1일 {r['chg1d']:+.1f}% · 고점대비 {r['dd52']:.0f}% · RSI {r['rsi']:.0f}",
                      "line2": f"차트 {r['tech_max5']:.0f}" + (f" · 고점 {top_:.0f}" if top_ is not None and not pd.isna(top_) else "")})
    cres = UI.card_grid("bottom_cards", cards)
    if getattr(cres, "star", None):
        t = cres.star.split("|")[0]
        on = W.toggle(t, next((c["name"] for c in cards if c["t"] == t), t), want=W.want(cres.star))
        st.toast(f"⭐ {t} 관심종목 등록" if on else f"{t} 관심종목 해제")
    if getattr(cres, "open", None):
        st.session_state["goto"] = ("종목 분석", cres.open.split("|")[0])
        st.rerun()

    st.markdown("#### 전체 목록")
    trows = []
    for r in d.to_dict("records"):
        sd = r.get("signal_days")
        trows.append({**r, "_t": r["ticker"], "_star": r["ticker"].upper() in wl,
                      "sig": "🟢" if sd is not None and not pd.isna(sd) and sd <= 5 else "",
                      "alert": " / ".join(a for a in (r.get("alerts") or []) if not a.startswith(("🟢", "🔴")))})
    tcols = [{"k": "s", "l": "", "t": "star"}, {"k": "ticker", "l": "종목", "t": "tk"}, {"k": "name", "l": "이름", "t": "name"},
             {"k": "total", "l": "바닥 점수", "t": "score"}, {"k": "tech_max5", "l": "차트", "t": "score"}, {"k": "top", "l": "고점", "t": "top"},
             {"k": "price", "l": "가격", "t": "price"}, {"k": "chg1d", "l": "1일", "t": "pct", "d": 1},
             {"k": "dd52", "l": "52주고점대비", "t": "pct", "d": 0}, {"k": "dist200", "l": "200일선", "t": "pct", "d": 0},
             {"k": "rsi", "l": "RSI", "t": "num", "d": 0}, {"k": "wrsi", "l": "주봉RSI", "t": "num", "d": 0},
             {"k": "sig", "l": "신호", "t": "text"}, {"k": "group", "l": "그룹", "t": "text"}, {"k": "alert", "l": "알림", "t": "text"}]
    tres = UI.stock_table("bottom_tbl", tcols, trows, height=560,
                          hint="☆ = 관심종목 등록/해제 · 더블클릭 = 상세 분석 열기 · 머리글 클릭 = 정렬")
    if getattr(tres, "star", None):
        t = tres.star.split("|")[0]
        on = W.toggle(t, next((r.get("name") or t for r in trows if r["ticker"] == t), t), want=W.want(tres.star))
        st.toast(f"⭐ {t} 관심종목 등록" if on else f"{t} 관심종목 해제")
    if getattr(tres, "open", None):
        st.session_state["goto"] = ("종목 분석", tres.open.split("|")[0])
        st.rerun()
    st.caption("바닥 점수는 2단계 정밀 분석한 종목만 표시됩니다(미국 종목은 속도 때문에 대가·내부자 제외). "
               "'차트 과매도' 기준은 900종목 전체의 차트 바닥 점수 최근 5일 최고점입니다.")


# ---------------------------------------------------------------------------
# 페이지: 실시간 모니터
# ---------------------------------------------------------------------------

def live_quote(tk: str) -> dict:
    try:
        if D.is_crypto(tk):
            coin = tk.split("-")[0]
            q = CR.live_price(coin)
            return {"가격": q.get("usd"), "등락%": q.get("chg24h"), "원화": q.get("krw"), "출처": "Binance/Upbit 실시간"}
        if K.is_korean(tk):
            b = K.basic(K.code_of(tk))
            return {"가격": K._n(b.get("closePrice")), "등락%": K._n(b.get("fluctuationsRatio")), "출처": f"네이버 {b.get('marketStatus', '')}"}
        from bottomfinder import daygap as DG
        q = DG.quotes([tk]).get(tk)
        if q:
            return {"가격": q["price"], "등락%": q["chg"], "출처": "Yahoo"}
        h = D.intraday(tk, "1m", "1d")
        if not h.empty:
            d = D.history(tk, period="5d")
            prev = d["close"].iloc[-2] if len(d) > 1 else h["close"].iloc[0]
            return {"가격": float(h["close"].iloc[-1]), "등락%": (h["close"].iloc[-1] / prev - 1) * 100, "출처": f"Yahoo 1분봉 {h.index[-1]:%H:%M}"}
    except Exception:
        pass
    return {}


def _monitor_running() -> bool:
    """monitor.bat 이 주기마다 남기는 심장박동 파일로 판단 (주기 × 2.5 안에 갱신됐으면 실행 중)."""
    try:
        hb = json.loads((ROOT / "monitor_heartbeat.json").read_text(encoding="utf-8"))
        return time.time() - hb["time"] < hb.get("interval_min", 5) * 60 * 2.5 + 60
    except Exception:
        return False


def live_quotes(tickers: tuple, block: bool = True) -> dict:
    """서버 공용 캐시 — 지난 시세(5분 이내)를 바로 보여 주고 새 시세는 뒤에서 받음 (4초마다 갱신)."""
    from bottomfinder import swr as SWR
    return SWR.get(("quotes", tuple(tickers)), lambda: _live_quotes_raw(tuple(tickers)), 4, 300, block=block) or {}


def _live_quotes_raw(tickers: tuple) -> dict:
    """여러 종목 실시간 시세를 한 번에: 미국·일본·중국·홍콩은 야후 묶음 시세 한 번, 코인·한국은 병렬 요청."""
    from concurrent.futures import ThreadPoolExecutor
    out: dict = {}
    yh = [t for t in tickers if D.market_of(t) in ("us", "jp", "cn", "hk")]
    others = [t for t in tickers if t not in yh]
    if others:
        with ThreadPoolExecutor(max_workers=8) as ex:
            out.update(dict(zip(others, ex.map(live_quote, others))))
    if yh:                                              # 가벼운 한 번의 요청 · 등락률은 거래소 공식 전일 종가 기준 (예전엔 4초마다 분봉 · 일봉을 통째로 받아 서버가 늘 바빴음)
        from bottomfinder import daygap as DG
        for t, q in DG.quotes(yh).items():
            out[t] = {"가격": q["price"], "등락%": q["chg"], "출처": "Yahoo"}
    return out


def _watch_trash(has_items: bool):
    """최근에 빠진 관심종목 — 실수나 오류로 빠진 종목을 한 번에 되살린다."""
    tr = W.trash()
    if not tr:
        return
    with st.expander(f":material/delete: 최근에 빠진 종목 {len(tr)}개 — 눌러서 되살리기", expanded=not has_items):
        st.caption("관심종목에서 빠진 종목을 최근 순서로 보관해 둬요. 실수로 빠졌다면 여기서 다시 넣을 수 있어요.")
        names = " · ".join(f"{d.get('name') or d['ticker']}" for d in tr[:20])
        st.markdown(f"<div class='small'>{__import__('html').escape(names)}{' …' if len(tr) > 20 else ''}</div>", unsafe_allow_html=True)
        c1, c2 = st.columns([1, 2])
        if c1.button(f":material/undo: {len(tr)}개 모두 되살리기", type="primary", key="trash_all"):
            back = {d["ticker"].upper(): d for d in tr}
            ok = W._mutate(lambda cur: cur + [{k: v for k, v in d.items() if k != "removed"} for t, d in back.items()  # noqa: SLF001
                                              if t not in {x["ticker"].upper() for x in cur}])
            if ok:
                st.toast(f"⭐ {len(tr)}개 종목을 되살렸어요")
                st.rerun()
        pick = c2.multiselect("골라서 되살리기", [d["ticker"] for d in tr], key="trash_pick", label_visibility="collapsed",
                              placeholder="골라서 되살리기", format_func=lambda t: next((d.get("name") or t for d in tr if d["ticker"] == t), t))
        if pick and st.button(":material/undo: 고른 종목 되살리기", key="trash_some"):
            for t in pick:
                d = next(d for d in tr if d["ticker"] == t)
                W.add(t, d.get("name", ""))
            st.rerun()


def _ntfy_bar():
    """📲 휴대폰 알림(ntfy) 켜짐/꺼짐을 한눈에 + 그 자리에서 연결. 설치 앱(껍데기)에도 상태를 알려 '알림 켜기' 버튼을 숨기거나 보임."""
    topic = US.setting("ntfy_topic", "") or ""
    on = bool(topic)
    if st.session_state.get("_ntfy_told") != on:
        st.session_state["_ntfy_told"] = on
        components.html("<script>try{window.top.postMessage({type:'ls-ntfy-state',on:" + ("true" if on else "false") + "},'*')}catch(e){}</script>",
                        height=0)
    head = ("📲 휴대폰 알림 (ntfy) · <b style='color:#00E676'>● 켜짐</b> — 이 휴대폰 ntfy 앱으로 알림이 와요" if on else
            "📲 휴대폰 알림 (ntfy) · <b style='color:#FF9100'>○ 꺼짐</b> — 아래를 눌러 1분이면 켤 수 있어요")
    st.markdown(f"<div class='small' style='margin:2px 0 4px'>{head}</div>", unsafe_allow_html=True)
    with st.expander("알림 설정 · 테스트" if on else "🔔 휴대폰 알림 켜기 (ntfy)", expanded=bool(st.session_state.pop("_ntfy_open", False))):
        V_AL._ntfy_setup()  # noqa: SLF001
        st.caption("켜 두면 앱을 닫아도: 차트에 그은 가격 알림 · 관심종목 바닥/고점 신호 · 보유 종목 손절/익절 · 속보 · 아침/저녁 브리핑이 와요. "
                   "받을 소식은 ⚙️ 설정 › 🔔 알림에서 고를 수 있어요.")


_EARN_KEEP: dict = {}


def _watch_earnings(tickers: tuple) -> dict:
    """관심종목의 다음 실적 발표일 {티커: {"days", ...}} — 뒤에서 받아 두고 화면은 기다리지 않는다 (한 시간마다 새로)."""
    from bottomfinder import swr as SWR
    from bottomfinder.views import financials as F
    tk = tuple(sorted(t for t in tickers if D.market_of(t) != "crypto"))
    raw = SWR.get(("watch_earn", tk), lambda: F.next_earnings_bulk(tk), 3600, 6 * 3600, block=False) if tk else {}
    for t, r in (raw or {}).items():                    # 이번에 못 받은 종목은 전에 받은 날짜를 그대로 (지난 날짜면 _with_days 가 뺌)
        if r:
            _EARN_KEEP[t] = r
    return {t: F._with_days(_EARN_KEEP.get(t)) for t in tk}   # noqa: SLF001


def _warm_watch():
    """관심종목 화면이 읽는 저장값(목록 · 최근 뺀 종목)을 동시에 받아 둔다 — 하나씩 차례로 기다리지 않게."""
    u = W.current_user()
    if W.backend() != "supabase":
        return
    import threading

    def go(fn):
        W._ctx.user = u                                 # noqa: SLF001  새 스레드에는 사용자 정보가 없어 직접 넣어 줌
        try:
            fn()
        except Exception:  # noqa: BLE001
            pass
    ths = [threading.Thread(target=go, args=(f,), daemon=True) for f in (W.load, lambda: US.get("watchlist_trash", []), lambda: US.get("settings", {}))]
    for th in ths:
        th.start()
    for th in ths:
        th.join(6)


def page_live():
    st.markdown("## :material/star: 관심종목")
    _warm_watch()
    symbol_search("watch_search", mode="add",
                  placeholder="관심종목 추가 — 종목을 검색해서 클릭하면 바로 추가됩니다 (예: 테슬라, 005930, BTC)")
    _ntfy_bar()
    items = W.load()
    _watch_trash(bool(items))
    if not items:
        st.markdown("<div class='hero'><span class='sym'>아직 관심종목이 없습니다</span><br>"
                    "<span class='small'>종목 분석 화면에서 종목 이름 아래의 <b>☆ 관심종목 등록</b>을 누르면 여기에 추가되고, "
                    "실시간 시세·점수·신호를 감시합니다.</span></div>", unsafe_allow_html=True)
        cols = st.columns(6)
        for i, (t, nm) in enumerate([("005930.KS", "삼성전자"), ("000660.KS", "SK하이닉스"), ("NVDA", "엔비디아"),
                                      ("AAPL", "애플"), ("BTC-USD", "비트코인"), ("ETH-USD", "이더리움")]):
            if cols[i].button(f"☆ {nm}", key=f"seed_{t}", width="stretch"):
                W.add(t, nm)
                st.rerun()
        return

    tickers = tuple(d["ticker"] for d in items)
    local = _is_local()
    if local:
        mon = _monitor_running()
        st.markdown(f"<div class='small'>{len(tickers)}종목 감시 중 · 백그라운드 알림(윈도우 팝업·휴대폰): "
                    f"{'<b style=\"color:#00E676\">monitor.bat 실행 중</b>' if mon else '<b style=\"color:#FF9100\">꺼짐</b> — 창을 닫아도 알림을 받으려면 monitor.bat 을 실행하세요'}"
                    f"</div>", unsafe_allow_html=True)
    else:
        st.markdown(f"<div class='small'>{len(tickers)}종목 감시 중</div>",
                    unsafe_allow_html=True)

    @st.fragment(run_every=price_every())
    def board():
        # 점수: 저장된 값으로 즉시 표시, 오래된 것은 백그라운드에서 다시 계산 (화면을 막지 않음)
        sc, pending = WS.get(list(tickers), max_age_sec=WATCH_SEC)
        quotes = live_quotes(tickers, block=False) if live_on() else {}
        earn = _watch_earnings(tickers)
        care: list = []                                 # (중요도, 이름, 짧은 말, 색, 설명)
        rk = WR.rank(sc, tickers)                       # 🏅 등수 — 점수가 바뀔 때마다 다시 매기고, 표도 등수 순으로
        by = {d["ticker"]: d for d in items}
        rows = []
        for t, no in rk.items():
            d = by[t]
            q = quotes.get(t) or {}
            s = sc.get(t) or {}
            px = q.get("가격") or s.get("close")
            below, above = d.get("alert_below"), d.get("alert_above")
            hit = ("🔔↓ " if below and px and px <= below else "") + ("🔔↑" if above and px and px >= above else "")
            nm = s.get("name") or d.get("name") or t
            sp = s.get("spark") or []
            chg = q.get("등락%") if q.get("등락%") is not None else (sp[-1] / sp[-2] - 1) * 100 if len(sp) > 1 and sp[-2] else None
            nts = WN.notes(s, chg, earn.get(t))
            care += [(n[0], nm, *n[1:]) for n in nts]
            pull = WR.pull_price(s)
            ed = (earn.get(t) or {}).get("days")
            label = s.get("label") or ("계산 중…" if t in pending else "-")
            rows.append({"주의": " · ".join(n[1] for n in nts), "주의_c": nts[0][2] if nts else None,
                         "실적": ("오늘" if ed == 0 else f"{ed}일 뒤") if ed is not None else "", "실적_n": ed,
                         "눌림가": pull, "눌림까지": (pull / px - 1) * 100 if pull and px else None,
                         "등수": no, "살때": WR.chip(s)[0] or ("계산 중…" if t in pending else ""), "살때_c": WR.chip(s)[1] or None, "종목": s.get("name") or d.get("name") or t, "티커": t, "현재가": px, "등락%": q.get("등락%"),
                         "바닥": s.get("bottom"), "고점": s.get("top"), "등급": label, "신호": s.get("sig", ""),
                         "가격알림": hit, "RSI": s.get("rsi"), "고점대비%": s.get("dd52"), "추세 보유형": s.get("trend", ""),
                         "특수 신호": s.get("alerts", ""), "spark": s.get("spark"), "r1w": s.get("r1w"), "r1m": s.get("r1m"),
                         "ytd": s.get("ytd"), "pos52": s.get("pos52"), "r3m": s.get("r3m"), "up52": s.get("up52"),
                         "hi_days": s.get("hi_days"), "ddall": s.get("ddall"), "ma200": s.get("ma200"), "volx": s.get("volx"), "atrp": s.get("atrp"), "per": s.get("per"),
                         "vd": s.get("vd") or ("계산 중…" if t in pending else ""), "vd_c": s.get("vdc")})
        live = f"<span class='live-dot'></span>LIVE {_kst_now():%H:%M:%S}" if live_on() else "실시간 꺼짐"
        busy = f" · 점수 갱신 중 {len(pending)}종목 (백그라운드)" if pending else ""
        st.markdown(f"<div class='small' style='text-align:right'>{live}{busy}</div>", unsafe_allow_html=True)
        if not live_on() and st.button(":material/play_arrow: 실시간 켜기 (등수 · 시세가 저절로 바뀜)", key="watch_live_on"):
            st.session_state["_live_want"] = True       # 옆 메뉴 스위치를 그리기 직전에 켬 (여기서 바로 바꾸면 스위치만 꺼진 채 남아 다시 꺼짐)
            st.rerun(scope="app")
        from html import escape as _esc
        met = [r["종목"] for r in rows if WR.group(sc.get(r["티커"])) in WR.OK]
        if any(no for no in rk.values()):
            st.markdown("<div class='small' style='margin-bottom:6px'>" + (
                f"<b style='color:#00E676'>지금 살 조건에 맞는 종목 {len(met)}개</b> · {_esc(', '.join(met))}" if met else
                "<b style='color:#FFD54F'>지금 살 조건에 맞는 종목이 없어요</b> · 아래 등수는 조건에 가까운 순서일 뿐이에요") + "</div>",
                unsafe_allow_html=True)
        care.sort(key=lambda x: x[0])                   # 같은 중요도면 등수 순 그대로
        big = [x for x in care if x[0] <= 2][:5]
        if big:
            st.markdown("<div class='small' style='margin:0 0 8px;padding:8px 10px;border:1px solid #2A2E39;border-radius:10px;line-height:1.7'>"
                        "<b>오늘 챙겨 볼 것</b><br>" + "<br>".join(
                            f"<b style='color:{c}'>{_esc(k)}</b> {_esc(UI.short_name(n, 22))} · {_esc(tx)}" for _, n, k, c, tx in big) + "</div>",
                        unsafe_allow_html=True)
        elif any(r["등수"] for r in rows):
            st.markdown("<div class='small' style='margin:0 0 8px'>오늘 급하게 챙겨 볼 것은 없어요 (실적 발표 · 급등락 · 상승 흐름 꺾임 기준)</div>", unsafe_allow_html=True)
        easy = US.setting("easy_mode", False)
        cols = [{"k": "s", "l": "", "t": "star"},
                {"k": "등수", "l": "등수", "t": "rank", "tip": "과거에 산 뒤 성적이 평균보다 나았던 조건에 맞는 · 가까운 순서 (참고용 · 매수 추천 아님)"},
                {"k": "살때", "l": "살 조건", "t": "chip", "tip": "초록 = 과거에 산 뒤 성적이 평균보다 나았던 조건에 지금 맞음"},
                {"k": "종목", "l": "종목", "t": "nm2", "sub": "티커"},
                {"k": "현재가", "l": "현재가", "t": "price"}, {"k": "등락%", "l": "오늘", "t": "pct"},
                {"k": "주의", "l": "챙겨 볼 것", "t": "chip", "tip": "실적 발표 7일 전부터 · 평소보다 2배 넘는 움직임 · 고점 신호 · 거래량 2배 이상 · 상승 흐름 꺾임"},
                {"k": "실적", "l": "다음 실적", "t": "text", "sk": "실적_n", "tip": "다음 실적 발표까지 남은 날 (예상 날짜라 바뀔 수 있음 · ETF · 코인은 없음)"},
                {"k": "눌림가", "l": "눌림 기준가", "t": "price", "tip": "강하게 오르는 종목이 오늘 이 가격쯤까지 내려오면 '깊은 눌림' 조건에 가까워져요 (미국은 그날 저가 근처 마감까지 필요)"},
                {"k": "눌림까지", "l": "거기까지", "t": "pct", "d": 1, "tip": "현재가에서 눌림 기준가까지 남은 거리"},
                {"k": "spark", "l": "30일", "t": "spark"},
                {"k": "vd", "l": "종합 판단", "t": "chip", "tip": "추세(기술 등급) + 바닥/고점 점수를 묶은 한 줄 — 참고용"},
                {"k": "r1w", "l": "1주", "t": "pct", "d": 1}, {"k": "r1m", "l": "1개월", "t": "pct", "d": 1},
                {"k": "r3m", "l": "3개월", "t": "pct", "d": 1}, {"k": "ytd", "l": "올해", "t": "pct", "d": 1},
                {"k": "ddall", "l": "최고가대비", "t": "pct", "d": 1, "tip": "최근 10년(코인은 전체 기간) 중 가장 높았던 종가에서 몇 % 내려와 있는지"},
                {"k": "up52", "l": "저점대비", "t": "pct", "d": 1, "tip": "1년(52주) 중 가장 낮았던 종가에서 몇 % 올라와 있는지"},
                {"k": "ma200", "l": "200일선", "t": "pct", "d": 1, "tip": "200일 평균선보다 몇 % 위(+)·아래(−)인지 — 위면 긴 추세가 상승, 아래면 하락"},
                {"k": "pos52", "l": "52주 위치", "t": "range", "tip": "1년 최저가 0 ~ 최고가 100 사이 어디쯤인지"},
                {"k": "바닥", "l": "바닥 점수", "t": "score"}, {"k": "고점", "l": "고점", "t": "top"},
                {"k": "volx", "l": "거래량", "t": "x", "tip": "오늘 거래량 ÷ 최근 20일 평균 (2배 이상이면 주황색 — 관심이 몰림)"},
                {"k": "atrp", "l": "변동성", "t": "pct", "d": 1, "tip": "하루 평균 움직임 (ATR 14일 ÷ 가격) — 클수록 손절폭을 넓게"},
                {"k": "RSI", "l": "RSI", "t": "num", "d": 0, "tip": "30 아래 과매도 · 70 위 과열"},
                {"k": "per", "l": "PER", "t": "num", "d": 1, "tip": "주가 ÷ 1년 이익 (미국 주식만)"},
                {"k": "신호", "l": "바닥·고점 신호", "t": "text", "tip": "최근 5일 안에 바닥 신호나 고점 신호가 나온 종목"},
                {"k": "가격알림", "l": "내 가격 도달", "t": "text", "tip": "차트의 알림에서 정해 둔 가격에 닿은 종목 (↓ 정한 값 이하 · ↑ 정한 값 이상)"},
                {"k": "추세 보유형", "l": "추세 보유형", "t": "text"}, {"k": "특수 신호", "l": "드문 신호", "t": "text", "tip": "임원 여러 명이 함께 매수 · 공포에 던지는 매도 같은 드문 일"}]
        # 해당 종목이 하나도 없는 칸은 숨김 (텅 빈 칸이 고장처럼 보이지 않게) — 생기면 저절로 나타남
        empty = {k for k in ("주의", "신호", "가격알림", "특수 신호") if not any(str(r.get(k) or "").strip() for r in rows)}
        if not any(r["눌림가"] for r in rows):
            empty |= {"눌림가", "눌림까지"}
        cols = [c for c in cols if c["k"] not in empty]
        if easy:   # 🙂 쉬운 화면: 꼭 볼 것만
            cols = [c for c in cols if c["k"] in ("s", "등수", "종목", "살때", "현재가", "등락%", "주의", "실적", "spark", "vd", "r1m", "ddall", "ma200", "pos52", "가격알림")]
        trows = [{**r, "_t": r["티커"], "_star": True} for r in rows]
        res = UI.stock_table("watch_tbl", cols, trows, height=min(640, 60 + 44 * len(trows)),
                             hint="더블클릭 = 상세 분석 · ★ 누르면 관심종목에서 빠짐 · 머리글 클릭 = 정렬")
        from bottomfinder import swr as SWR             # 묶음 계산은 뒤에서 10분에 한 번 (2초마다 다시 하면 화면이 무거워짐)
        ready = sum(1 for t in tickers if (sc.get(t) or {}).get("ret3m"))
        gr = (SWR.get(("watch_grp", tickers, ready), lambda: WN.groups(dict(sc), tickers), 600, 3600, block=False) or []) if ready >= 3 else []
        if gr:
            nm_ = lambda t: UI.short_name((sc.get(t) or {}).get("name") or by[t].get("name") or t, 18) if t.endswith((".KS", ".KQ")) else t  # noqa: E731
            st.markdown("<div class='small' style='margin:6px 0;line-height:1.7'><b>같이 움직이는 종목</b> (최근 3개월) — "
                        "한 묶음에서 여러 개를 사면 한 종목에 몰아 산 것처럼 함께 떨어질 수 있어요<br>"
                        + "<br>".join("· " + _esc(", ".join(nm_(t) for t in g)) for g in gr[:3]) + "</div>", unsafe_allow_html=True)
        with st.expander("표의 칸은 무슨 뜻인가요?"):
            st.markdown("""
해당하는 종목이 하나도 없으면 그 칸은 **숨겨지고**, 생기면 저절로 나타나요.

- **챙겨 볼 것**: 사고팔기 전에 먼저 확인할 일이에요. 실적 발표 7일 전부터, 평소의 2배 넘게 오르내린 날, 거래량이 2배 넘게 몰린 날, 고점 신호, 상승 흐름이 꺾인 날에 나와요.
- **바닥·고점 신호**: 최근 5일 안에 '많이 떨어진 뒤 반등' 또는 '많이 올라 과열' 신호가 나온 종목이에요.
- **내 가격 도달**: 차트의 '알림'에서 직접 정해 둔 가격에 닿은 종목이에요. 정해 둔 가격이 없으면 나오지 않아요.
- **드문 신호**: 회사 임원 여러 명이 함께 산 경우나, 모두가 겁나서 던지는 큰 하락처럼 가끔만 생기는 일이에요.
- **눌림 기준가**: 강하게 오르던 종목이 잠깐 쉬어 갈 때 살펴볼 가격이에요. 오늘 이 가격쯤까지 내려오면 '깊은 눌림' 조건에 가까워져요. 사라는 가격이나 목표가가 아니에요.
- **거기까지**: 지금 가격에서 눌림 기준가까지 몇 % 남았는지예요. -4%면 4% 더 내려와야 한다는 뜻이에요.""")
        with st.expander("등수는 어떻게 정하나요? (참고용 · 매수 추천 아님)"):
            st.markdown("""
- **초록 '살 조건'** 두 가지만 과거에 산 뒤 성적이 평균보다 나았어요.
  - **깊은 눌림**: 지수보다 강하게 오르던 종목이 평소보다 크게 쉬어 갈 때
  - **바닥 신호**: 1년 최고가보다 25% 이상 떨어진 뒤 반등 신호가 나왔을 때
- 과거 9년(미국 125 · 한국 153종목)에서 신호 다음 날 사서 20거래일 뒤, 지수보다 평균 1~4% 더 나았어요 (아무 날이나 샀을 때는 0.5~1%쯤, 수수료 빼기 전). 그래도 **10번 중 4~5번은 손해**였어요.
- 초록이 아닌 종목의 등수는 조건에 **가까운 순서**일 뿐이에요. 과거에 그 순서대로 성적이 더 좋지는 않았어요.
- 장이 열려 있는 동안은 등수가 계속 바뀌고, **장이 끝난 뒤** 값이 가장 믿을 만해요.
- 코인과 상장 1년이 안 된 종목은 과거에 확인한 적이 없어 초록을 붙이지 않아요.""")
        if getattr(res, "star", None):
            t = res.star.split("|")[0]
            W.remove(t)
            st.toast(f"{t} 관심종목에서 뺐습니다")
            st.rerun(scope="app")
        if getattr(res, "open", None):
            st.session_state["goto"] = ("종목 분석", res.open.split("|")[0])
            st.rerun(scope="app")

    board()

    # 가격 알림 편집 · 알림 기록은 차트 안의 '알림'에서만 (관심종목 화면에서는 뺌)
    if not local:
        return
    with st.expander(":material/settings: 백그라운드 모니터 (이 컴퓨터에서만)"):
        st.markdown("""
**monitor.bat** 을 켜 두면 대시보드를 닫아도 5분마다 관심종목을 다시 계산해 **새로 생긴 신호만** 알려줍니다.
- 일봉·1시간봉 BOTTOM / TOP 신호 · 바닥/고점 점수 70 돌파 · 추세 전환/이탈
- 가격 알림(매수 희망가·목표가) · 항복 신호(VIX 역전, 풋콜 1.1, 코인 OI 급감+펀딩 음수) · 내부자 클러스터 매수
- 알림: 윈도우 팝업 + 휴대폰 알림(설정 시). 별을 새로 누르면 다음 주기부터 바로 감시합니다.""")
        if st.button("▶ 지금 한 번 전체 신호 계산"):
            import monitor
            with st.spinner("계산 중…"):
                state = monitor.load_state()
                monitor.run_once(list(tickers), state)
                monitor.save_state(state)
            st.toast("완료 — 새 신호가 있으면 알림 기록에 남습니다")


# ---------------------------------------------------------------------------
# 페이지: 매크로·심리
# ---------------------------------------------------------------------------

# 매크로 화면에서 쓰는 지표 (병렬로 미리 받아 두기 위해 밖으로 뺌). ^IRX 는 3개월 국채 금리 (2년물 아님)
MACRO_TICKERS = {"VIX": "^VIX", "VIX9D": "^VIX9D", "달러인덱스": "DX-Y.NYB", "미 10년물": "^TNX", "금": "GC=F", "WTI": "CL=F",
                 "원/달러": "KRW=X", "S&P500": "^GSPC", "나스닥": "^IXIC", "KOSPI": "^KS11", "KOSDAQ": "^KQ11", "비트코인": "BTC-USD",
                 "반도체 SOXX": "SOXX", "구리": "HG=F", "엔/달러": "JPY=X", "미 3개월물": "^IRX", "러셀2000": "^RUT", "이더리움": "ETH-USD",
                 "닛케이225": "^N225", "상해종합": "000001.SS", "항셍": "^HSI", "심천성분": "399001.SZ", "위안/달러": "CNY=X", "토픽스(ETF)": "1306.T"}
ASIA_SUB = {"jp": [("토픽스(ETF)", "1306.T"), ("닛케이225", "^N225"), ("엔/달러", "JPY=X")],
            "cn": [("상해종합", "000001.SS"), ("심천성분", "399001.SZ"), ("CSI300", "000300.SS"), ("위안/달러", "CNY=X")],
            "hk": [("항셍", "^HSI"), ("항셍테크", "HSTECH.HK"), ("홍콩달러", "HKD=X")]}


def _macro_data() -> tuple:
    """매크로 화면에 필요한 자료를 한꺼번에 (화면을 막지 않게 뒤에서도 부름)."""
    # 필요한 데이터를 한꺼번에 병렬로 (하나씩 받으면 처음 열 때 20초 넘게 걸림)
    from concurrent.futures import ThreadPoolExecutor
    pre = [(S.ASIA_INDEX[m][0], "2y") for m in ("jp", "cn", "hk")] + [(S.ASIA_INDEX[m][2], "2y") for m in ("jp", "cn", "hk")]
    pre += [(tk, "3mo") for tk in list(MACRO_TICKERS.values()) + [t for v in ASIA_SUB.values() for _, t in v]]
    with ThreadPoolExecutor(max_workers=8) as ex:
        f_reg, f_us, f_kr, f_cfg = ex.submit(cached_regime), ex.submit(cached_us_sent), ex.submit(cached_kr_sent), ex.submit(D.crypto_fear_greed)
        f_asia = {m: ex.submit(cached_asia_sent, m) for m in ("jp", "cn", "hk")}
        f_pre = ex.submit(D.prefetch, pre)
        reg, us, kr, cfg = f_reg.result(), f_us.result(), f_kr.result(), f_cfg.result()
        asia = {m: f.result() for m, f in f_asia.items()}
        f_pre.result()
    return reg, us, kr, cfg, asia


def page_market():
    st.markdown("## :material/thermostat: 시장 분위기 · 심리")
    from bottomfinder import lazy as LZ
    got, pending = LZ.gather("macro", {"d": ("macro", _macro_data, 600, 7200)}, wait=2.0)
    if pending:
        st.info("시장 환경 자료를 모으는 중이에요. 다 되면 저절로 보여요. (보통 10초 안)")
        return
    reg, us, kr, cfg, asia = got["d"] or _macro_data()
    mood = ("돈이 풀리는 쪽 — 바닥 매수에 유리한 환경" if reg.multiplier > 1.01 else
            "돈이 마르는 쪽 — 매수는 조심, 금액을 줄이세요" if reg.multiplier < 0.99 else "특별히 좋지도 나쁘지도 않음")
    st.markdown(f"### 시장 분위기: <span class='badge' style='color:{reg.color};border-color:{reg.color}'>{reg.label}</span>",
                unsafe_allow_html=True)
    st.markdown(f"<div class='small' style='margin:-4px 0 6px'>{mood} · " + " / ".join(reg.reasons[:3]) + "</div>", unsafe_allow_html=True)
    _mx = st.expander(":material/trending_up: 자세한 지표 — 유동성 · 신용 · 금리차 (전문가용)")
    g1, g2, g3 = _mx.columns(3)
    if reg.net_liq is not None:
        with g1:
            lw_line(reg.net_liq.iloc[-520:], f"연준 순유동성 ($B) · 13주 {(reg.liq_chg_13w or 0) * 100:+.1f}%",
                    color="#00C853", key="mk_liq", default_range="5Y", name="순유동성", area=True)
    if reg.hy is not None:
        with g2:
            lw_line(reg.hy.iloc[-2600:], f"하이일드 스프레드 (%p) · 20일 {(reg.hy_chg_20d or 0):+.2f}",
                    color="#AB47BC", key="mk_hy", default_range="3Y", name="HY")
    if reg.curve is not None:
        with g3:
            lw_line(reg.curve.iloc[-2600:], "장단기 금리차 10Y-2Y", [(0, "#FF1744")], color="#26A69A",
                    key="mk_curve", default_range="5Y", name="10Y-2Y")
    _mx.caption(f"순유동성 = 연준 총자산(WALCL) − 재무부 TGA − 역레포(RRP). 유동성 감소·신용스프레드 급등 시 바닥 점수에 페널티, 개선 시 가산 (지금 ×{reg.multiplier:.2f}).")

    st.markdown("<div class='small'>시장별 공포 점수 — 높을수록 공포가 크고(=역발상 바닥 쪽) 낮을수록 낙관</div>", unsafe_allow_html=True)
    gs = st.columns(5)
    gs[0].plotly_chart(gauge(us.score, "미국"), width="stretch")
    gs[1].plotly_chart(gauge(kr.score, "한국"), width="stretch")
    for col, (m, nm) in zip(gs[2:], (("jp", "일본"), ("cn", "중국"), ("hk", "홍콩"))):
        col.plotly_chart(gauge(asia[m].score, nm), width="stretch")
    c3, c4 = st.columns(2)
    js = us.extra.get("cnn")
    if js:
        _v = float(js["fear_and_greed"]["score"])
        c3.plotly_chart(gauge(_v, f"CNN 공포·탐욕 — {fng_label(_v)}", color=fng_color(_v)), width="stretch")
    if not cfg.empty:
        _v = float(cfg.iloc[-1])
        c4.plotly_chart(gauge(_v, f"크립토 공포·탐욕 — {fng_label(_v)}", color=fng_color(_v)), width="stretch")
    if js or not cfg.empty:
        st.markdown("<div class='small'>공포·탐욕 지수는 원래 숫자 그대로예요: <b>0 = 극단적 공포 · 50 = 중립 · 100 = 극단적 탐욕</b> "
                    "(위의 '시장별 공포 점수'와는 방향이 반대 — 그쪽은 높을수록 공포).</div>", unsafe_allow_html=True)
    caps = us.extra.get("capitulation", [])
    if caps:
        st.error("🚨 공포가 갑자기 커졌어요 — 과거엔 바닥 근처에서 자주 나온 신호입니다. (" + " · ".join(caps) + ")")
    t2, t1, t3, t4, t5 = st.tabs(["한국", "미국", "일본", "중국", "홍콩"])
    for tab, m in zip((t3, t4, t5), ("jp", "cn", "hk")):
        with tab:
            idx, idx_name, fx_tk, fx_name, _ = S.ASIA_INDEX[m]
            block_table(asia[m])
            a1, a2 = st.columns(2)
            h = D.history(idx, period="2y")
            if not h.empty:
                with a1:
                    LW.render([{"name": idx_name, "data": h["close"], "color": "#42A5F5"},
                               {"name": "200일선", "data": h["close"].rolling(200).mean(), "color": "#AB47BC", "width": 1}],
                              title=f"{idx_name} (2년)", height=300, key=f"mk_idx_{m}", default_range="ALL")
            fx = D.history(fx_tk, period="2y")
            if not fx.empty:
                with a2:
                    lw_line(fx["close"], f"{fx_name} (2년)", color="#FF9800", key=f"mk_fx_{m}", default_range="ALL",
                            name=fx_name, height=300)
            sub = ASIA_SUB[m]
            cols = st.columns(len(sub))
            for col, (nm, tk) in zip(cols, sub):
                hh = D.history(tk, period="3mo")
                if len(hh) >= 22:
                    last, prev, m1 = hh["close"].iloc[-1], hh["close"].iloc[-2], hh["close"].iloc[-22]
                    col.metric(nm, f"{last:,.2f}", f"{(last / prev - 1) * 100:+.2f}% (1M {(last / m1 - 1) * 100:+.1f}%)")
    with t1:
        block_table(us)
        g1, g2 = st.columns(2)
        if "vix9d_ratio" in us.extra:
            with g1:
                lw_line(us.extra["vix9d_ratio"].iloc[-1300:], "VIX9D/VIX", [(1, "#FF1744")], key="mk_vix9d",
                        default_range="1Y", name="VIX9D/VIX")
        if "pcr" in us.extra:
            with g2:
                lw_line(us.extra["pcr"], "CBOE 풋/콜 (5일)", [(1.1, "#FF1744")], color="#AB47BC", key="mk_pcr",
                        default_range="1Y", name="풋/콜")
        if js:
            keys = {"market_momentum_sp500": "S&P 모멘텀", "stock_price_strength": "신고/신저", "stock_price_breadth": "거래량 폭",
                    "put_call_options": "풋콜", "market_volatility_vix": "변동성", "junk_bond_demand": "정크본드", "safe_haven_demand": "안전자산"}
            cols = st.columns(7)
            for col, (k, nm) in zip(cols, keys.items()):
                if k in js:
                    col.metric(nm, f"{js[k].get('score', 0):.0f}", js[k].get("rating", ""))
    with t2:
        block_table(kr)
        fl = kr.extra.get("flow")
        if fl:
            st.markdown("**오늘 투자자별 순매수 (억원)**")
            st.dataframe(pd.DataFrame(fl).T, width="stretch")

    st.markdown("### 글로벌 매크로")
    macro = MACRO_TICKERS
    cols = st.columns(6)
    for i, (nm, tk) in enumerate(macro.items()):
        h = D.history(tk, period="3mo")
        if h.empty or len(h) < 2:
            continue
        last, prev = h["close"].iloc[-1], h["close"].iloc[-2]
        m1 = h["close"].iloc[-22] if len(h) > 22 else h["close"].iloc[0]
        cols[i % 6].metric(nm, f"{last:,.2f}", f"{(last / prev - 1) * 100:+.2f}% (1M {(last / m1 - 1) * 100:+.1f}%)")


# ---------------------------------------------------------------------------
# 라우팅
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 저장소 — 로그인 없음. 모든 방문자가 같은 관심종목·포트폴리오·알림 규칙을 씀.
#   내 PC            : 프로젝트 폴더의 json 파일
#   Streamlit Cloud  : Secrets 에 [supabase] 가 있으면 Supabase(서버 재시작에도 유지, GitHub Actions 알림이 읽음)
#                      없으면 서버 폴더 파일 (서버가 재시작되면 초기화될 수 있음)
# ---------------------------------------------------------------------------

def _secret(name: str):
    try:
        v = st.secrets.get(name)
        return dict(v) if v is not None and hasattr(v, "keys") else v
    except Exception:
        return None


_SB = _secret("supabase") or {}
W.configure_supabase(_SB.get("url"), _SB.get("key"))
SITE_USER = "site"   # Supabase 에 저장할 때 쓰는 이름 (user_data 표의 email 칸)


def is_admin() -> bool:
    """스캔 실행·재계산·Claude 분석 버튼 — 로그인이 없으므로 항상 사용 가능."""
    return True


def _is_local() -> bool:
    """내 PC 에서 run.bat 으로 켠 경우 (localhost) → 이 PC 의 파일(watchlist.json 등)을 그대로 쓴다."""
    if os.environ.get("BF_FORCE_SITE") == "1":   # 시험용: 내 PC 에서 사이트처럼(기기별 저장) 동작
        return False
    try:
        host = (st.context.headers.get("Host") or "").split(":")[0].lower()
    except Exception:
        host = ""
    if not host and os.path.exists("/mount/src"):   # 사이트 서버에서 주소를 못 읽으면 '내 PC'로 보지 않음 (모두가 같은 파일을 쓰게 되므로)
        return False
    return host in ("", "localhost", "127.0.0.1", "[::1]") or host.endswith(".localhost")


def device_id() -> str | None:
    """기기(브라우저)마다 하나씩 붙는 익명 ID — 쿠키 ls_uid. 아직 없으면 이번 접속 동안만 쓰는 임시 ID."""
    try:
        uid = "" if os.environ.get("BF_NO_COOKIE") == "1" else (st.context.cookies.get("ls_uid") or "").strip()   # 시험용: 클라우드처럼 쿠키 없음
    except Exception:
        uid = ""
    if uid and len(uid) <= 64 and uid.replace("-", "").isalnum():
        return uid
    st.session_state.setdefault("_tmp_uid", "tmp-" + __import__("uuid").uuid4().hex[:16])
    return None


def auth_gate():
    """로그인 없이 사용하되, 관심종목·알림 규칙·설정은 기기(휴대폰·PC 브라우저)마다 따로 저장.
    내 PC(localhost) 는 예전처럼 이 PC 파일을 쓰고, 사이트에서는 기기 ID 별로 Supabase(설정 시) 또는 서버 파일에 저장."""
    if _is_local():
        W.set_user(None)
        return
    # 기기 ID: 브라우저 localStorage → (없으면) 쿠키 → (그래도 없으면) 이번 접속 동안만 쓰는 임시 ID
    force = st.session_state.pop("_uid_force", None)
    known = st.session_state.get("_dev_uid")
    ret = UI.device_uid(known, force=force)
    if force:
        uid = force
    elif ret and ret != st.session_state.get("_uid_ret_seen"):   # 브라우저가 새로 알려 준 값
        uid = ret
    else:
        uid = known or ret or device_id()
    st.session_state["_uid_ret_seen"] = ret
    if uid:
        st.session_state["_dev_uid"] = uid
    user = f"dev:{uid}" if uid else f"dev:{st.session_state['_tmp_uid']}"
    prev = st.session_state.get("_bf_user") or ""
    if prev.startswith("dev:tmp-") and user != prev and not force:
        # 기기를 알아보기 전(첫 1초) 임시 ID 에 저장한 관심종목은 진짜 기기 쪽으로 옮긴다
        try:
            W.set_user(prev)
            tmp_items = W.load()
            if tmp_items:
                W.set_user(user)
                have = {d["ticker"].upper() for d in W.load()}
                for d in tmp_items:
                    if d["ticker"].upper() not in have:
                        W.add(d["ticker"], d.get("name", ""))
        except Exception:
            pass
    W.set_user(user)


def _view_mod(mod_name: str):
    """화면 모듈을 불러온다. 사이트에 새 버전을 올리면 파일이 바뀌어도 서버가 옛 모듈을 계속 쓰는 경우가 있어, 파일 시각이 바뀌면 다시 읽는다."""
    import importlib
    import os as _os
    import sys as _sys
    # 화면이 쓰는 계산 모듈도 같은 문제 — 파일이 바뀌었으면 먼저 다시 읽는다 (reload 는 같은 모듈 객체를 갱신하므로 다른 모듈의 참조도 새 코드를 봄)
    for _dn in ("daytrade_data", "daytrade_track", "signals", "sizer", "edge", "momentum", "deepscan"):
        _dm = _sys.modules.get(f"bottomfinder.{_dn}")
        if _dm is None:
            continue
        try:
            _dmt = _os.path.getmtime(_dm.__file__)
            _was = getattr(_dm, "__bf_mtime__", None)
            if _was is None:                    # 처음 본 모듈은 방금 읽은 것 → 다시 읽지 않고 시각만 기록
                _dm.__bf_mtime__ = _dmt
            elif _was != _dmt:
                _bf_retire(_dm)
                importlib.reload(_dm)
                _dm.__bf_mtime__ = _dmt
        except Exception:  # noqa: BLE001
            pass
    mod = importlib.import_module(f"bottomfinder.views.{mod_name}")
    _mt = _os.path.getmtime(mod.__file__)
    if getattr(mod, "__bf_mtime__", None) != _mt:   # 처음(서버당 1번) 또는 파일이 바뀐 뒤
        _bf_retire(mod)
        mod = importlib.reload(mod)
        mod.__bf_mtime__ = _mt
    return mod


def _view(mod_name: str, *args):
    """추가 화면 모듈을 불러와 그린다. 모듈이 없거나 오류가 나도 앱 전체가 멈추지 않게."""
    def run():
        try:
            mod = _view_mod(mod_name)
        except Exception as e:  # noqa: BLE001
            EL.note(f"화면 · {mod_name}", e, level="error")
            st.error(f"이 화면을 불러오지 못했습니다: {e}")
            return
        try:
            mod.render(*args)
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ in ("StopException", "RerunException", "RerunData"):   # st.stop() · st.rerun() 은 그대로
                raise
            EL.note(f"화면 · {mod_name}", e, level="error")
            raise
    return run


def page_market_all():
    """매크로 한 곳에서: 레짐·심리 / 금리 확률·증시 자금·경기·청산·상대강도 / 시장 체력."""
    tabs = st.tabs([":material/thermostat: 매크로 · 심리", ":material/timer: 장중 선물 · 수급", ":material/account_balance: 금리 · 자금 · 경기", ":material/waves: 시장 체력 · 섹터 순환"], key="macro_tab", on_change="rerun")
    for tab, fn in zip(tabs, (page_market, lambda: _view_mod("daytrade").render_internals(), _view("pro_indicators"), _view("breadth"))):
        if getattr(tab, "open", True) is False:   # 선택된 탭만 계산해서 빠르게
            continue
        with tab:
            fn()


def _live(fn, every: int):
    """N초마다 화면을 새 데이터로 다시 그린다 (실시간 자동 갱신이 켜져 있을 때).
    예전엔 화면 전체를 fragment 로 감쌌는데, 그러면 화면을 불러오는 도중에 누른 버튼(바로가기 · 분석 › 등)이
    '부분 다시 그리기' 요청이 되어 무시됐다. 이제 화면은 보통으로 그리고, 보이지 않는 작은 타이머만 fragment 로 두어
    시간이 되면 앱 전체를 다시 그린다 → 언제 눌러도 버튼이 먹힌다."""
    def run():
        if live_on():
            tk = f"_live_at|{st.session_state.get('page')}"
            st.session_state[tk] = time.time()

            @st.fragment(run_every=every)
            def _tick():
                if time.time() - st.session_state.get(tk, 0) >= every - 1:   # 타이머로 깨어난 경우만 (처음 그릴 땐 통과)
                    st.rerun(scope="app")
            _tick()
        fn()
    return run


PAGES = {"🏠 홈": _live(_view("home"), 60), "종목 분석": page_analyze, "📉 차트": page_chart, "⚡ 단타": _view("daytrade"), "📡 실시간 뉴스": _view("newsroom"), "⭐ 관심종목": page_live, 
         "🏆 시가총액": _view("mcap", live_quotes), "🚀 모멘텀": _view("momentum_view", True), "🔥 바닥권 종목": page_bottoms,
         "⚖️ 종목 비교": lambda: V_CMP.render(cached_analyze), "📅 일정": V_CAL.render,
         "매크로·심리": page_market_all, "스마트머니": _live(_view("smartmoney"), 60), "⚙️ 설정": lambda: V_SET.render(list(PAGES), NAV_LABELS)}

@st.cache_resource(show_spinner=False)
def _start_warmer() -> bool:
    """🔥 서버가 켜져 있는 동안 5분마다 무거운 화면의 자료를 미리 받아 둔다 (서버당 1개).
    캐시가 만료된 것만 다시 계산하므로 평소엔 거의 일을 안 함 → 누가 열어도 홈 · 매크로 · 시가총액이 바로 뜬다."""
    import importlib
    import threading

    def _jobs():
        js = [("시장 환경", cached_regime), ("미국 심리", cached_us_sent), ("한국 심리", cached_kr_sent)]
        js += [(f"아시아 심리 {m}", (lambda m=m: cached_asia_sent(m))) for m in ("jp", "cn", "hk")]
        try:
            home = importlib.import_module("bottomfinder.views.home")   # reload 하지 않음 (화면을 그리는 쪽과 충돌 방지)
            js += [("홈 신호등", home._lights), ("홈 일정", home._events), ("홈 시세 띠", home._strip)]  # noqa: SLF001
        except Exception as e:  # noqa: BLE001
            EL.note("미리 데우기 · 홈", e)
        try:
            mc = importlib.import_module("bottomfinder.views.mcap")
            js += [(f"시가총액 {m}", (lambda m=m: mc.dataset(m))) for m in ("kr", "us", "crypto")] + [("환율", mc._fx)]  # noqa: SLF001
        except Exception as e:  # noqa: BLE001
            EL.note("미리 데우기 · 시가총액", e)
        return js

    def loop():
        time.sleep(30)                        # 서버가 막 켜졌을 땐 첫 화면부터
        while True:
            try:   # 시장 체력 · RS 순위용 가격 캐시: 없거나 하루 넘게 묵었으면 뒤에서 가격만 받아 둠 (스캔 버튼 없이)
                from bottomfinder import deepscan as _DS
                _DS.prepare_prices_async()
            except Exception as e:  # noqa: BLE001
                EL.note("미리 데우기 · 가격 캐시", e)
            for name, fn in _jobs():
                try:
                    fn()
                except Exception as e:  # noqa: BLE001
                    EL.note(f"미리 데우기 · {name}", e)
            time.sleep(300)

    threading.Thread(target=loop, daemon=True, name="bf-warmer").start()
    return True


if not _is_local() or os.environ.get("BF_WARM") == "1":   # 내 PC 에서는 끔 (켜려면 BF_WARM=1)
    try:
        _start_warmer()
    except Exception as e:  # noqa: BLE001
        EL.note("미리 데우기 시작", e)


@st.cache_resource(show_spinner=False)
def _start_realtime() -> bool:
    """⚡ 실시간 알림 감시 (1분마다 · 서버당 1개). Supabase 가 없으면 서버 파일에 적힌 알림 켠 기기들을 감시."""
    from bottomfinder import realtime as RT
    return RT.start()


if not _is_local() or os.environ.get("BF_RT") == "1":   # noqa: SLF001 — 내 PC 는 monitor.bat 이 대신 (켜려면 BF_RT=1)
    try:
        _start_realtime()
    except Exception as e:  # noqa: BLE001
        EL.note("실시간 감시 시작", e)


if "ntfy" in st.query_params:            # 설치 앱 오른쪽 아래 '🔔 알림 켜기' → 관심종목 화면의 휴대폰 알림(ntfy) 연결을 펼쳐서
    st.session_state["page"] = "⭐ 관심종목"
    st.session_state["_ntfy_open"] = True
    try:
        del st.query_params["ntfy"]
    except Exception:
        pass
if "home" in st.query_params:            # 왼쪽 위 Lucid-sigma 로고를 누르면 홈으로
    st.session_state["page"] = "🏠 홈"
    try:
        del st.query_params["home"]
    except Exception:
        pass
st.session_state.setdefault("page", "🏠 홈")
if st.session_state["page"] not in PAGES:  # 이름이 바뀐/없어진 메뉴에 머물러 있던 경우
    st.session_state["page"] = "⭐ 관심종목" if "모니터" in st.session_state["page"] else "🏠 홈"
st.session_state.setdefault("ticker", "")
if "goto" in st.session_state:
    st.session_state["page"], st.session_state["ticker"] = st.session_state.pop("goto")

NAV_LABELS = {"🏠 홈": "홈", "종목 분석": "종목 분석", "📉 차트": "차트", "⚡ 단타": "트레이딩", "📡 실시간 뉴스": "뉴스", "⭐ 관심종목": "관심종목", 
              "🏆 시가총액": "시장 지도", "🚀 모멘텀": "모멘텀",
              "🔥 바닥권 종목": "스크리너", "⚖️ 종목 비교": "종목 비교",
              "📅 일정": "경제 일정", "매크로·심리": "매크로", "스마트머니": "수급", "⚙️ 설정": "설정"}

LOGO_SVG = AS.LOGO_SVG


@st.cache_data(ttl=25, show_spinner=False, max_entries=16)
def sidebar_quotes():
    from concurrent.futures import ThreadPoolExecutor
    items = (("KOSPI", "^KS11"), ("S&P 500", "^GSPC"), ("NASDAQ", "^IXIC"), ("NIKKEI", "^N225"), ("상해종합", "000001.SS"),
             ("항셍", "^HSI"), ("BTC", "BTC-USD"), ("VIX", "^VIX"), ("USD/KRW", "KRW=X"), ("美10년물", "^TNX"),
             ("달러인덱스", "DX-Y.NYB"), ("금", "GC=F"), ("WTI", "CL=F"))

    def one(it):
        nm, tk = it
        try:
            if tk == "BTC-USD":  # 코인은 거래소 실시간 시세
                q = CR.live_price("BTC")
                if q.get("usd"):
                    return nm, q["usd"], q.get("chg24h") or 0.0
            h = D.history(tk, period="5d")
            if len(h) >= 2:
                last, prev = float(h["close"].iloc[-1]), float(h["close"].iloc[-2])
                return nm, last, (last / prev - 1) * 100
        except Exception:
            pass
        return None
    with ThreadPoolExecutor(max_workers=13) as ex:   # 13개를 동시에 (순서대로 받으면 4초 넘게 걸림)
        return [r for r in ex.map(one, items) if r]


@st.cache_data(ttl=900, show_spinner=False, max_entries=16)
def sidebar_fng():
    """(지금, 어제, 1주 전) — CNN·크립토 각각. 0 = 극단적 공포 · 100 = 극단적 탐욕 (원래 지수 그대로)."""
    js, cf = D.cnn_fear_greed(), D.crypto_fear_greed()
    cnn = None
    if js and "fear_and_greed" in js:
        f = js["fear_and_greed"]
        cnn = (float(f["score"]), f.get("previous_close"), f.get("previous_1_week"))
    cfg = (float(cf.iloc[-1]), float(cf.iloc[-2]) if len(cf) > 1 else None, float(cf.iloc[-8]) if len(cf) > 7 else None) if not cf.empty else None
    return cnn, cfg


def fng_label(v):
    """CNN · alternative.me 와 같은 구간 이름."""
    return "극단적 공포" if v < 25 else "공포" if v < 45 else "중립" if v <= 55 else "탐욕" if v <= 75 else "극단적 탐욕"


def fng_color(v):
    return "#FF1744" if v < 25 else "#FF9100" if v < 45 else "#FFD600" if v < 55 else "#64DD17" if v < 75 else "#00C853"


def render_sidebar():
    st.markdown(AS.SIDEBAR_CSS, unsafe_allow_html=True)

    st.markdown(f"<div class='sb-brand' style='position:relative'>{LOGO_SVG}<div>"
                f"<div class='tt'>Lucid<span style='color:#00C2A8'>-sigma</span></div>"
                f"<div class='st'>바닥에서 사고 · 추세 끝에서 판다</div></div>"
                f"<a href='?home=1' target='_self' title='홈으로' aria-label='홈으로' "
                f"style='position:absolute;inset:0;z-index:2;border-radius:12px'></a></div>", unsafe_allow_html=True)

    st.markdown("<div class='sb-sec'>메뉴</div>", unsafe_allow_html=True)
    page = st.session_state.get("page", "🏠 홈")
    _nav_buttons("sbnav", page, GROUP_LABEL)

    # 실시간 설정
    st.markdown("<div class='sb-sec'>실시간</div>", unsafe_allow_html=True)
    st.session_state.setdefault("live", True)
    if st.session_state.pop("_live_want", False):
        st.session_state["live"] = True
    st.toggle("실시간 자동 갱신", key="live", help="켜 두면 시세·순위·점수·리포트가 저절로 새로 고쳐집니다.")

    # 아래(시세 · 시장 심리 · 스캔 요약)는 자리만 잡아 두고, 본문 화면을 먼저 그린 뒤 채운다 (render_sidebar_rest)
    global _SB_SLOT
    _SB_SLOT = st.container()
    return page


_SB_SLOT = None


def render_sidebar_rest():
    # 시장 현황 (실시간 모드에서 30초마다 이 카드만 갱신)
    @st.fragment(run_every=30 if st.session_state["live"] else None)
    def _quotes():
        try:
            q = sidebar_quotes()
            rows = "".join(
                f"<div class='sb-q'><span class='n'>{nm}</span><span class='v'>{v:,.2f}</span>"
                f"<span class='c' style='color:{'#EF5350' if c >= 0 else '#5B9CFF'}'>{c:+.2f}%</span></div>"
                for nm, v, c in q)
            live = (f"<span class='live-dot' style='margin-left:6px'></span><span style='text-transform:none;letter-spacing:0'>"
                    f"{_kst_now():%H:%M:%S}</span>") if st.session_state["live"] else ""
            st.markdown(f"<div class='sb-sec'>시장{live}</div><div class='sb-card'>{rows}</div>", unsafe_allow_html=True)
        except Exception:
            pass
    _quotes()

    # 매크로 레짐 + 공포탐욕
    try:
        reg = cached_regime()
        cnn, cfg = sidebar_fng()
        fg_html = ""
        for nm, sub, x in (("CNN 공포·탐욕", "미국 주식", cnn), ("크립토 공포·탐욕", "코인", cfg)):
            if x is None:
                continue
            v, y, wk = x
            col = fng_color(v)
            past = " · ".join(t for t in (f"어제 {y:.0f}" if y is not None else "", f"1주 전 {wk:.0f}" if wk is not None else "") if t)
            fg_html += (f"<div class='sb-fg'><div class='l'><span>{nm} <i>{sub}</i></span><span style='color:{col}'>{v:.0f} · {fng_label(v)}</span></div>"
                        f"<div class='sb-track'><div style='width:{max(v, 2):.0f}%;background:{col}'></div></div>"
                        f"<div class='sb-fgp'><span>공포 0</span><span>{past}</span><span>탐욕 100</span></div></div>")
        if fg_html:
            fg_html += "<div class='sb-fgn'>숫자가 낮을수록 사람들이 겁먹은 상태예요. 극단적 공포는 과거에 바닥 근처에서 자주 나왔어요.</div>"
        st.markdown(f"<div class='sb-sec'>시장 심리</div><div class='sb-card'>"
                    f"<div class='sb-reg' style='color:{reg.color}'><span class='sb-dot' style='background:{reg.color}'></span>{reg.label}"
                    f"</div><div class='small' style='margin:2px 0 6px 17px'>금리 · 달러 · 유동성으로 본 시장 환경"
                    f"{f' (바닥 점수 ×{reg.multiplier:.2f})' if abs(reg.multiplier - 1) > 0.005 else ''}</div>{fg_html}</div>",
                    unsafe_allow_html=True)
    except Exception:
        pass

    # 바닥권 스캔 요약
    res = DS.load()
    if res:
        tot = [r["total"] for r in res["rows"] if r.get("total") is not None]
        n60 = sum(t >= 60 for t in tot)
        n70 = sum(t >= 70 for t in tot)
        st.markdown(f"<div class='sb-sec'>바닥권 스캔</div><div class='sb-card'>"
                    f"<div class='sb-q'><span class='n'>스캔 종목</span><span class='v'>{res['n_screened']}</span><span class='c'></span></div>"
                    f"<div class='sb-q'><span class='n'>바닥 근접 70+</span><span class='v' style='color:#00C853'>{n70}</span><span class='c'></span></div>"
                    f"<div class='sb-q'><span class='n'>바닥 구간 60+</span><span class='v' style='color:#64DD17'>{n60}</span><span class='c'></span></div>"
                    f"<div class='small' style='margin-top:4px'>{res['time'][5:16].replace('T', ' ')} 기준</div></div>", unsafe_allow_html=True)

    # 점수 구성
    seg = {"차트": "#2962FF", "밸류": "#AB47BC", "심리": "#FF9100", "대가": "#00C2A8", "수급": "#00C2A8", "온체인": "#AB47BC", "선물": "#EF5350"}
    comp = {"한국": [("차트", 30), ("밸류", 25), ("심리", 15), ("수급", 30)], "미국": [("차트", 30), ("밸류", 25), ("심리", 20), ("대가", 25)],
            "일본·중국·홍콩": [("차트", 35), ("밸류", 35), ("심리", 30)],
            "코인": [("차트", 30), ("온체인", 25), ("선물", 25), ("심리", 20)]}
    html = ""
    for mk, parts in comp.items():
        bars = "".join(f"<div title='{n} {w}%' style='width:{w}%;background:{seg[n]}'></div>" for n, w in parts)
        lbl = " · ".join(f"{n}{w}" for n, w in parts)
        html += f"<div class='sb-wl'>{mk} <span style='font-weight:500;color:#5D6378'>{lbl}</span></div><div class='sb-w'>{bars}</div>"
    st.markdown(f"<div class='sb-sec'>바닥 점수 구성</div><div class='sb-card'>{html}"
                f"<div class='small' style='margin-top:6px'>× 시장 환경 0.70 ~ 1.10</div></div>", unsafe_allow_html=True)

    st.markdown("<div class='sb-sec'>등급</div><div class='sb-leg'>"
                "<span><i style='background:#FF1744'></i>85+ 극단</span><span><i style='background:#00C853'></i>70+ 근접</span>"
                "<span><i style='background:#64DD17'></i>60+ 구간</span><span><i style='background:#FFD600'></i>40+ 관찰</span></div>"
                "<div class='sb-foot'>공개 데이터를 규칙대로 점수화한 참고 도구입니다. 미래 수익을 보장하지 않으며, "
                "투자 판단과 책임은 본인에게 있습니다.</div>", unsafe_allow_html=True)


DRAG_SCROLL_JS = AS.DRAG_SCROLL_JS

MOBILE_CSS = AS.MOBILE_CSS

# 단축키 + 설치형 웹앱(PWA) 연결 — 부모 문서에 한 번만 설치
APP_JS = AS.APP_JS

# 메뉴는 7개 묶음만 (사이드바 · 휴대폰 아래 메뉴). 묶음 안의 화면은 본문 위 작은 탭으로 고른다.
NAV_GROUPS = {"홈": ["🏠 홈"], "관심종목": ["⭐ 관심종목"], "종목": ["종목 분석", "⚖️ 종목 비교"], "차트": ["📉 차트"], "단타": ["⚡ 단타"],
              "시장": ["🏆 시가총액", "📡 실시간 뉴스", "매크로·심리", "스마트머니", "🚀 모멘텀", "🔥 바닥권 종목", "📅 일정"],
              "설정": ["⚙️ 설정"]}
EASY_HIDE = {"매크로·심리", "스마트머니", "🚀 모멘텀", "🔥 바닥권 종목"}   # 쉬운 화면에서 숨기는 전문가용 화면
# 메뉴 이름 — 이모지 없이 짧은 명사로 통일 (안쪽 페이지 키는 저장된 설정 때문에 그대로 둠)
GROUP_LABEL = {"홈": "홈", "관심종목": "관심종목", "종목": "종목 분석", "차트": "차트", "단타": "트레이딩", "시장": "시장", "설정": "설정"}
GROUP_ICON = {"홈": ":material/home:", "관심종목": ":material/star:", "종목": ":material/query_stats:", "차트": ":material/candlestick_chart:",
              "단타": ":material/swap_vert:", "시장": ":material/public:", "설정": ":material/settings:"}
SUB_LABEL = {"종목 분석": "종목 분석", "📉 차트": "차트", "⚖️ 종목 비교": "종목 비교", "🏆 시가총액": "시장 지도", "📡 실시간 뉴스": "뉴스",
             "매크로·심리": "매크로", "스마트머니": "수급", "🚀 모멘텀": "모멘텀", "🔥 바닥권 종목": "스크리너", "📅 일정": "경제 일정"}
# 차트 전체보기 아래 메뉴: [짧은 이름, 누를 대상(사이드바 묶음 이름 또는 묶음 안 탭 이름)]
CHART_MENUS = [["홈", "홈"], ["관심", "관심종목"], ["분석", "종목 분석"], ["차트", "차트"], ["트레이딩", "트레이딩"],
               ["시장", "시장"], ["설정", "설정"]]


def group_of(page: str) -> str:
    return next((g for g, ps in NAV_GROUPS.items() if page in ps), "홈")


def _open_group(g: str | None):
    """묶음을 누르면 그 묶음에서 마지막으로 본 화면으로."""
    if not g or g not in NAV_GROUPS:
        return
    last = st.session_state.get("_nav_last", {}).get(g) if g != "종목" else None   # '종목 분석'은 이름대로 늘 분석부터
    st.session_state["page"] = last if last in NAV_GROUPS[g] else NAV_GROUPS[g][0]


def _open_page(p: str):
    if p in PAGES:
        st.session_state["page"] = p


# 메뉴는 모두 '값을 기억하지 않는 버튼' — 화면을 불러오는 중에 다른 메뉴를 눌러도, 예전 선택 값이 되돌아와
# 이동이 취소되는 일이 없다 (메뉴 위젯이 여러 개면 서로의 옛 값 때문에 이전 화면으로 튀었다). 지금 화면은 page 하나로만 정한다.
def _nav_buttons(key: str, page: str, labels: dict):
    cur = group_of(page)
    with st.container(key=key, horizontal=key == "mnav", gap=None if key == "mnav" else "small"):
        for g in NAV_GROUPS:
            st.button(labels.get(g, GROUP_LABEL.get(g, g)), key=f"{key}_{g}", on_click=_open_group, args=(g,),
                      icon=GROUP_ICON.get(g) if key == "sbnav" else None,
                      type="primary" if g == cur else "secondary", width="stretch" if key == "sbnav" else "content")


def sub_nav(page: str):
    """묶음 안에 화면이 여러 개면 본문 맨 위에 작은 탭."""
    g = group_of(page)
    st.session_state.setdefault("_nav_last", {})[g] = page
    subs = NAV_GROUPS[g]
    if US.setting("easy_mode", False):   # 🙂 쉬운 화면: 전문가용 화면은 숨김 (지금 보고 있는 화면은 그대로)
        subs = [x for x in subs if x not in EASY_HIDE or x == page]
    if len(subs) < 2:
        return
    with st.container(key="subnav", horizontal=True, gap="small"):
        for sp in subs:
            st.button(SUB_LABEL.get(sp, NAV_LABELS.get(sp, sp)), key=f"subnav_{sp}", on_click=_open_page, args=(sp,),
                      type="primary" if sp == page else "secondary")


def mobile_nav():
    """휴대폰에서만 보이는 아래쪽 메뉴 (PC 에서는 숨김) — 사이드바와 같은 7개 묶음."""
    _nav_buttons("mnav", st.session_state.get("page", "🏠 홈"), {"관심종목": "관심", "종목": "종목"})


auth_gate()
if st.session_state.pop("_wipe_local", False):   # '새로 시작' · '모두 지우기' → 이 기기 브라우저에 남은 차트 설정·그림도 지움
    components.html("<script>try{const L=window.parent.localStorage||localStorage;Object.keys(L).filter(k=>k.startsWith('ls_chart')||k.startsWith('bf_sync_snap:')||k.startsWith('bf_backup:')||k.startsWith('bf_draw_'))"
                    ".forEach(k=>L.removeItem(k));}catch(e){}</script>", height=0)
    st.session_state["_skip_sync"] = 2
try:   # 화면에서 장식용 이모지 숨기기 (전문가 화면)
    UI.no_emoji()
except Exception:  # noqa: BLE001
    pass
try:   # 차트 설정 등 브라우저에만 있던 설정을 서버(내 설정)와 맞춘다 → '기기 연결'한 기기끼리 같은 차트 설정
    if st.session_state.get("_skip_sync"):
        st.session_state["_skip_sync"] -= 1
        raise RuntimeError("skip")
    _ls = US.setting("ls_sync", {}) or {}
    _push = UI.sync_settings(_ls if isinstance(_ls, dict) else {})
    if _push and _ls.get(_push["k"]) != _push["v"]:
        US.set_setting("ls_sync", {**(_ls if isinstance(_ls, dict) else {}), _push["k"]: _push["v"]})
except Exception:  # noqa: BLE001
    pass
try:   # 서버 파일로 저장하는 사이트: 이 브라우저에 복사본을 두고, 서버가 비어 있으면 되살림 + 알림 켠 기기를 감시 목록에
    _bu = W.current_user()
    if W.backend() == "userfile" and _bu.startswith("dev:") and not _bu.startswith("dev:tmp-"):
        US.register(bool((US.get("settings", {}) or {}).get("ntfy_topic")))
        _ok, _dump = US.backup_dump()
        _got = UI.backup_channel(_bu, _dump, need=not _ok)
        if _got and not _ok:
            st.session_state["_bk_asked"] = _bu
            if _got.get("v"):
                _n = US.backup_restore(_got["v"])
                if _n:
                    st.toast(f"서버에서 사라진 관심종목 {_n}개와 설정을 이 기기에 있던 복사본으로 되살렸어요")
                st.session_state["_prefs_loaded"] = False
                _ok = True
        if not _ok and _dump and st.session_state.get("_bk_asked") == _bu:   # 복사본이 없던 기기 → 지금 내용이 첫 복사본
            US.set_setting("_bk", 1)
except Exception as _e:  # noqa: BLE001
    EL.note("이 기기 복사본", _e)
_star_hit = UI.star_channel()   # 어느 화면의 ☆ 이든 — 화면 계산을 기다리지 않고 바로 저장
if _star_hit and st.session_state.get("_star_last") != _star_hit.get("ts"):
    st.session_state["_star_last"] = _star_hit.get("ts")
    _t, _on = str(_star_hit["t"]), bool(_star_hit.get("on"))
    _nm = (_star_hit.get("n") or "").strip() or _t
    try:
        W.toggle(_t, _nm, want=_on)
        st.toast(f"⭐ {_nm} 관심종목 등록" if _on else f"{_nm} 관심종목 해제")
    except Exception as _e:  # noqa: BLE001
        st.toast(f"관심종목 저장 실패: {_e}")
if st.session_state.get("_prefs_loaded") != W.current_user():   # 계정별 설정 (시작 화면 · 실시간 주기) — 기기 ID 가 늦게 와도 그 사람 설정으로
    _first = not st.session_state.get("_prefs_loaded")
    st.session_state["_prefs_loaded"] = W.current_user()
    _s = US.get("settings", {}) or {}
    if _s.get("start_page") in PAGES and not st.session_state.get("ticker") and (_first or st.session_state.get("page", "🏠 홈") == "🏠 홈"):
        st.session_state["page"] = _s["start_page"]

_back = UI.history_channel(st.session_state.get("page", ""))   # 휴대폰 뒤로가기 = 이전 메뉴
if _back and _back in PAGES and _back != st.session_state.get("page"):
    st.session_state["page"] = _back
    st.rerun()


st.markdown(MOBILE_CSS, unsafe_allow_html=True)
with st.sidebar:
    page = render_sidebar()
UI.page_helpers(DRAG_SCROLL_JS + APP_JS)   # 부품(틀 없음)으로 설치 — 숨은 iframe 은 방문 기록 칸을 늘려 뒤로가기를 방해한다

mobile_nav()
try:   # 서버가 켜져 있고 누가 쓰고 있는 동안 단타 추천을 미리 계산해 둔다 → 메뉴를 눌렀을 때 바로 보임
    from bottomfinder import swr as _SWR
    _SWR.touch()
    import importlib as _il
    _jobs = {f"picks|{_m}": ((lambda _m=_m: _il.import_module("bottomfinder.daytrade_data").day_picks(_m)), 60, 900)
             for _m in ("kr", "us", "crypto")}
    for _k, _f in (("sent_us", cached_us_sent), ("sent_kr", cached_kr_sent), ("regime", cached_regime)):      # 모든 종목 분석이 같이 쓰는 시장 심리
        _jobs[_k] = ((lambda _f=_f: _f() and 1), 901, 3600)
    # 시장 지도 · 수급도 미리 (처음 누르면 10초 안팎 걸리던 화면)
    for _m in ("kr", "us"):
        _jobs[f"mcap|{_m}|통합"] = ((lambda _m=_m: _il.import_module("bottomfinder.views.mcap")._dataset_ok(_m)), 280, 1800)   # noqa: SLF001
    _jobs["macro"] = (_macro_data, 600, 7200)
    _jobs["smart_data"] = ((lambda: _il.import_module("bottomfinder.views.smartmoney")._collect_new()), 300, 900)   # noqa: SLF001
    _jobs["swing"] = ((lambda: _il.import_module("bottomfinder.multiday").k1_scan_ok()), 1200, 7200)       # 트레이딩 > 스윙 시그널
    # 공모주 · 신규 상장도 뒤에서 미리 (📅 일정 화면을 처음 열 때 기다리지 않게)
    _jobs["ipo"] = ((lambda: _il.import_module("bottomfinder.ipo_data").prefetch_all() or 1), 600, 86400)
    _jobs["health"] = ((lambda: _il.import_module("bottomfinder.health").run_all()), 600, 3600)
    _jobs["dt_resolve"] = ((lambda: _il.import_module("bottomfinder.daytrade_track").resolve_open() or 1), 300, 3600)   # 추천 결과 판정 (5분마다)
    def _always(key: str) -> bool:
        """장중엔 아무도 안 봐도 단타 추천을 계속 계산 → 기록(자동매매용 데이터)이 끊기지 않게.
        예전엔 누가 앱을 연 동안에만 계산돼 미국 12/8 · 12/10 기록이 통째로 빠졌다."""
        if key == "dt_resolve":
            return True
        if not key.startswith("picks|"):
            return False
        _mk = key.split("|", 1)[1]
        return _il.import_module("bottomfinder.daytrade_data").trade_window(_mk).get("session") in ("reg", "24h")
    _SWR.warm(_jobs, every=30, always=_always)
except Exception:  # noqa: BLE001
    pass
try:   # 중요한 바깥 데이터가 끊겼을 때만 맨 위에 안내 띠 (점검은 뒤에서 10분마다 · 기다리지 않음)
    from bottomfinder import health as _HL
    _hb = _HL.banner_text(_SWR.get("health", _HL.run_all, 600, 3600, block=False))
    if _hb:
        st.markdown(f"<div style='background:#2A1F0B;border:1px solid #5C4313;color:#FFCC80;border-radius:10px;"
                    f"padding:8px 12px;font-size:13px;margin:0 0 10px'>{_hb}</div>", unsafe_allow_html=True)
except Exception:  # noqa: BLE001
    pass


@st.fragment(run_every=60)
def _level_watch():
    try:
        from bottomfinder import level_alerts as LA
        rules = LA.load()
        if not rules:
            return
        from bottomfinder import daytrade_data as _DT
        px_ = _DT.watch_prices(list(dict.fromkeys(r["tickers"][0] for r in rules)), 3.0)
        state = US.get("alert_state", {}, max_age=0) or {}
        evs = LA.check({t: v["price"] for t, v in px_.items()}, state, rules)
        US.put("alert_state", state)
        if evs:
            from bottomfinder.views import daytrade as _DV
            _DV.deliver([{"ticker": e["ticker"], "name": e["name"], "label": "가격 알림", "level": "entry", "tag": f"lvl{e['rule']['id']}",
                          "text": f"📍 {e['name']} 가격 알림\n{e['msg']} · 현재가 {LA._fmt(e['price'])}"} for e in evs])
    except Exception as _e:  # noqa: BLE001
        print(f"[level_watch] {_e}", flush=True)


_t_page = time.time()
try:
    sub_nav(page)   # 묶음 안에 화면이 여럿일 때만 위에 작은 탭 (종목: 분석 · 비교 / 시장: 7개)
    PAGES[page]()
finally:   # 본문을 먼저 보여 주고 사이드바 시세 · 심리는 그 다음에 (처음 열 때 몇 초 빨라짐)
    print(f"[pagetime] {page} page {time.time() - _t_page:.2f}s · before {_t_page - _T_SCRIPT:.2f}s", flush=True)
    if _SB_SLOT is not None:
        with _SB_SLOT:
            render_sidebar_rest()
_level_watch()   # 차트 가격 알림 확인 — 저장소 · 시세를 기다리므로 본문을 보여 준 뒤에

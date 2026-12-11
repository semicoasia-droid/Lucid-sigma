"""Lucid-sigma — Streamlit 대시보드.

실행:  run.bat  (또는  .venv\\Scripts\\streamlit run app.py)
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import subprocess
import sys
import time
_T_SCRIPT = time.time()
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
from plotly.subplots import make_subplots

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
from bottomfinder import scoring as S
from bottomfinder import search as SR
from bottomfinder import technical as T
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

st.markdown("""
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable.min.css">
<style>
html, body, [class*="css"], .stMarkdown, .stText, input, textarea, button, select { font-family: "Pretendard Variable", Pretendard, -apple-system, sans-serif !important; }
.block-container {padding-top: 3.4rem; max-width: 1600px;}
[data-testid="stSidebar"] {background: linear-gradient(180deg,#121621 0%,#0E1117 100%); border-right: 1px solid #1E2230;}
[data-testid="stHeader"] {background: rgba(14,17,23,.6); backdrop-filter: blur(6px);}
h1, h2, h3 {letter-spacing: -0.02em;}
.big-score {font-size: 60px; font-weight: 800; line-height: 1; letter-spacing: -0.03em;}
.grade {font-size: 19px; font-weight: 700;}
.card {background: linear-gradient(160deg,#171B26 0%,#131722 100%); border: 1px solid #23283A; border-radius: 14px; padding: 12px 16px;
       min-width: 0; margin-bottom: 8px; box-shadow: 0 2px 10px rgba(0,0,0,.25);}
.card h4 {margin: 0 0 4px 0; font-size: 13px; color: #8B90A0; white-space: nowrap; padding: 0; font-weight: 600;}
.card .v {font-size: 30px; font-weight: 800;}
.small {font-size: 12px; color: #8B90A0;}
.action {font-size: 18px; font-weight: 800; padding: 10px 14px; border-radius: 12px; border: 1.5px solid; background: rgba(255,255,255,.02);}
.badge {display:inline-block; padding: 3px 10px; border-radius: 999px; font-weight: 700; font-size: 12px; border: 1px solid;}
.hero {background: radial-gradient(1200px 200px at 0% 0%, rgba(41,98,255,.18), transparent), #131722; border: 1px solid #23283A;
       border-radius: 16px; padding: 18px 22px; margin-bottom: 14px;}
.sym {font-size: 30px; font-weight: 800; letter-spacing: -0.02em;}
.live-dot {display:inline-block; width:8px; height:8px; border-radius:50%; background:#00E676; margin-right:6px; vertical-align: 1px;
            box-shadow: 0 0 0 0 rgba(0,230,118,.7); animation: pulse 1.6s infinite;}
@keyframes pulse {0% {box-shadow: 0 0 0 0 rgba(0,230,118,.6);} 70% {box-shadow: 0 0 0 8px rgba(0,230,118,0);} 100% {box-shadow: 0 0 0 0 rgba(0,230,118,0);}}
.chip {display:inline-block; padding: 2px 8px; border-radius: 6px; background:#1E2230; color:#9AA0B4; font-size: 11px; font-weight:700; margin-left:6px;}
.bcard {background:#131722; border:1px solid #23283A; border-radius:14px; padding:14px 16px; margin-bottom:12px; transition: border-color .15s;}
.bcard:hover {border-color:#2962FF;}
.bcard .t {font-size:17px; font-weight:800;} .bcard .n {font-size:12px; color:#8B90A0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.bcard .s {font-size:34px; font-weight:800; line-height:1.1;}
.bar {height:6px; border-radius:3px; background:#1E2230; overflow:hidden; margin-top:6px;} .bar > div {height:100%;}
div[data-testid="stMetric"] {background:#131722; border:1px solid #23283A; border-radius:12px; padding:8px 12px;}
.stTabs [data-baseweb="tab-list"] {gap: 2px; scrollbar-width: none; cursor: grab;}
.stTabs [data-baseweb="tab-list"]::-webkit-scrollbar {display: none;}
/* 버튼 줄(시장·기준 선택 등)이 화면보다 넓으면 줄바꿈 대신 가로 스크롤 + 마우스 드래그 */
[data-testid="stButtonGroup"] {max-width: 100%; min-width: 0;}
[data-testid="stButtonGroup"] [role="radiogroup"] {flex-wrap: nowrap !important; overflow-x: auto; max-width: 100%;
    scrollbar-width: none; cursor: grab; -webkit-mask-image: linear-gradient(90deg, #000 92%, transparent);}
[data-testid="stButtonGroup"] [role="radiogroup"]::-webkit-scrollbar {display: none;}
[data-testid="stButtonGroup"] [role="radiogroup"] > button {flex: 0 0 auto; white-space: nowrap;}
.dragging, .dragging * {cursor: grabbing !important; user-select: none !important;}
.stTabs [data-baseweb="tab"] {background:#131722; border-radius:8px 8px 0 0; padding: 6px 14px;}
</style>
""", unsafe_allow_html=True)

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

@st.cache_data(ttl=900, show_spinner=False)
def cached_regime():
    return M.regime()


@st.cache_data(ttl=900, show_spinner=False)
def cached_us_sent():
    return S.market_sentiment_block()


@st.cache_data(ttl=900, show_spinner=False)
def cached_kr_sent():
    return S.kr_sentiment_block()


@st.cache_data(ttl=600, show_spinner=False)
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


@st.cache_data(ttl=600, show_spinner=False)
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


@st.cache_data(ttl=900, show_spinner=False)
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


@st.cache_data(ttl=60, show_spinner=False)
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


@st.cache_data(ttl=3600 * 6, show_spinner=False)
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
    return {"tfs": tfs, "watch": watch, "menus": [[NAV_SHORT.get(k, k), NAV_LABELS.get(k, k)] for k in CHART_NAV]}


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
CHART_KEY_HTML = """<details class='ck-box'><summary>차트 표시 설명 — <b style='color:#00E676'>▲바닥</b> · <b style='color:#FF5252'>▼고점</b> · <b style='color:#FFD54F'>실적</b> · <b style='color:#26A69A'>배당락</b> · <b style='color:#CE93D8'>분할</b> 은 뭔가요?</summary>
<div class='ck-row'><span class='ck-ic' style='color:#00E676'>▲ 바닥 72</span><div><b>바닥 신호</b> (초록 화살표 · 봉 아래) — 그 날 <b>바닥 점수가 60점 이상</b>이고, 반등을 알리는 봉
(망치형 · 상승 장악형 · RSI가 다시 오름 · 볼린저 밴드 아래에서 복귀)이 함께 나온 날이에요. 숫자는 그 날의 바닥 점수(0~100).
한 번 뜨면 점수가 40점 아래로 내려갔다 다시 올라오기 전까지는 다시 뜨지 않아요. <span class='ck-m'>= 많이 떨어진 뒤 반등을 시작하는 자리</span></div></div>
<div class='ck-row'><span class='ck-ic' style='color:#FF5252'>▼ 고점 68</span><div><b>고점 신호</b> (빨간 화살표 · 봉 위) — <b>고점 점수가 60점 이상</b>이고, 꺾임을 알리는 봉
(유성형 · 하락 장악형 · RSI가 꺾임 · 볼린저 밴드 위에서 되돌아옴)이 함께 나온 날이에요. 숫자는 그 날의 고점 점수.
<span class='ck-m'>= 많이 오른 뒤 힘이 빠지는 자리 · 보유 중이면 일부 팔기를 생각해 볼 때</span></div></div>
<div class='ck-row'><span class='ck-ic'><b style='color:#FFD54F'>● 실적</b></span><div><b>실적 발표일</b> — 회사가 분기 실적을 발표한 (또는 발표 예정인) 날. 이 날 전후로 주가가 크게 움직이기 쉬워요.</div></div>
<div class='ck-row'><span class='ck-ic'><b style='color:#26A69A'>● 배당락</b></span><div><b>배당락일</b> — 배당이 <b>들어오는 날이 아니라</b>, 이번 배당을 받을 사람이 정해지는 <b>마감선</b>이에요. 이 날 <b>전날까지</b> 갖고 있던 사람만 배당을 받고, 이 날부터 산 사람은 못 받아요. 그래서 이 날은 배당만큼 주가가 내려 시작하는 게 보통이에요. 실제 배당금은 보통 몇 주~한두 달 뒤에 계좌로 들어와요.</div></div>
<div class='ck-row'><span class='ck-ic'><b style='color:#CE93D8'>● 분할</b></span><div><b>주식 분할(또는 병합)일</b> — 주식 수와 가격 단위가 바뀐 날. 차트는 분할을 반영해 이어 그려져요.</div></div>
<div class='ck-row'><span class='ck-ic' style='color:#8B90A0'>버튼</span><div>차트 위 <b>신호</b> 버튼 = ▲바닥 ▼고점 화살표 켜고 끄기 · <b>이벤트</b> 버튼 = 실적·배당락·분할 점 켜고 끄기 ·
⛶ 전체보기 = 그리기 도구 · 지표 추가 (켠 지표·그림은 저장돼요)</div></div>
<div class='ck-row'><span class='ck-ic' style='color:#8B90A0'>주의</span><div>신호는 과거 데이터로 계산한 참고 표시예요. 신호가 뜬 뒤에도 더 내려가거나 더 오를 수 있어요.</div></div>
</details>
<style>.ck-box{margin:-4px 0 6px;background:#131722;border:1px solid #23283A;border-radius:12px;padding:0 12px;font-size:13px;color:#C9CED9}
.ck-box summary{cursor:pointer;padding:9px 0;color:#AEB4C6;font-size:13px;list-style:none}.ck-box summary::-webkit-details-marker{display:none}
.ck-box summary::before{content:'ⓘ ';color:#64B5F6}.ck-box[open] summary{border-bottom:1px solid #23283A;margin-bottom:6px}
.ck-row{display:flex;gap:10px;padding:6px 0;line-height:1.6}.ck-ic{flex:none;width:66px;font-weight:800;font-size:12.5px;padding-top:1px}
.ck-m{display:block;color:#8B90A0;font-size:12px}</style>"""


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
            cached_analyze.clear()
            st.rerun(scope="app")
        st.markdown("<div class='small' style='text-align:right;margin:-6px 4px 6px 0'><span class='lv-dot'></span>실시간 · 시세 2초 · 점수 10초</div>"
                    "<style>.lv-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#00E676;margin-right:6px;"
                    "box-shadow:0 0 0 0 rgba(0,230,118,.6);animation:lvp 1.6s infinite}@keyframes lvp{70%{box-shadow:0 0 0 6px rgba(0,230,118,0)}"
                    "100%{box-shadow:0 0 0 0 rgba(0,230,118,0)}}</style>", unsafe_allow_html=True)
    _timer()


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
        st.error("데이터를 찾을 수 없습니다. 검색창에서 종목을 다시 선택하세요.")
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


ANX_CSS = """<style>
.anx-h{font-size:22px;font-weight:800;color:#F2F4F8;letter-spacing:-.02em;margin:6px 2px 2px}
.anx-sub{font-size:13px;color:#7C8296;margin:0 2px 14px}
.anx-sec{display:flex;align-items:baseline;justify-content:space-between;font-size:15px;font-weight:800;color:#E6E8EE;margin:20px 2px 8px;letter-spacing:-.01em}
.anx-sec span{font-size:11.5px;font-weight:600;color:#6C7286}
.anx-chips{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;padding:2px 1px 4px}
.anx-chips::-webkit-scrollbar{display:none}
.anx-chip{flex:none;display:flex;align-items:center;gap:8px;padding:7px 14px 7px 7px;border-radius:999px;background:#151A26;border:1px solid #232A3B;cursor:pointer;
  color:#E6E8EE;font-size:13.5px;font-weight:700;white-space:nowrap;transition:background .15s,border-color .15s}
.anx-chip:hover{background:#1B2233;border-color:#2F3A55}
.anx-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 18px;background:#121722;border:1px solid #1E2433;border-radius:16px;padding:4px 14px}
.anx-r{display:flex;align-items:center;gap:12px;padding:12px 2px;border-bottom:1px solid #1A2030;cursor:pointer;transition:opacity .15s;-webkit-tap-highlight-color:transparent}
.anx-r:active{opacity:.6}
.anx-list .anx-r:nth-last-child(-n+2){border-bottom:0}
.anx-lg{width:36px;height:36px;flex:none;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;font-size:14px;font-weight:800;
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.08)}
.anx-chip .anx-lg{width:26px;height:26px;font-size:11.5px}
.anx-nm{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
.anx-nm b{font-size:15px;color:#F2F4F8;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;letter-spacing:-.01em}
.anx-nm small{font-size:12px;color:#6C7286;font-weight:500}
.anx-px{display:flex;flex-direction:column;align-items:flex-end;gap:2px;font-variant-numeric:tabular-nums}
.anx-px b{font-size:15px;color:#F2F4F8;font-weight:700}
.anx-px small{font-size:12.5px;font-weight:700}
.anx-up{color:#F04452}.anx-dn{color:#3182F6}.anx-fl{color:#8C92A6}
.anx-sc{font-size:12.5px;font-weight:800;padding:4px 9px;border-radius:999px;background:rgba(0,200,140,.12);color:#2BD9A0}
@media (max-width:768px){ .anx-list{grid-template-columns:1fr;padding:2px 14px} .anx-list .anx-r:nth-last-child(2){border-bottom:1px solid #1A2030}
  .anx-h{font-size:21px} }
</style>"""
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
        return "<span class='anx-px'><b class='anx-fl'>—</b></span>"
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
        st.error("데이터를 찾을 수 없습니다. 검색창에서 종목을 다시 선택하세요.")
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
        st.cache_data.clear()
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
            for _, r in nw.iterrows():
                st.markdown(f"- [{r['title']}]({r['url']}) <span class='small'>{r['source']} {str(r['datetime'])[:8]}</span>", unsafe_allow_html=True)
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
        with st.spinner("뉴스 제목을 한국어로 번역 중…"):
            kos = TR.ko_many([n["title"] for n in news])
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
        st.caption(f"{datetime.now():%H:%M:%S} 기준 데이터로 작성 · 실시간 모드에서는 점수와 함께 자동으로 다시 작성됩니다.")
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
    """여러 종목 실시간 시세를 한 번에: 미국·일본·중국·홍콩은 야후 1분봉 한 번의 묶음 요청, 코인·한국은 병렬 요청."""
    from concurrent.futures import ThreadPoolExecutor
    out: dict = {}
    yh = [t for t in tickers if D.market_of(t) in ("us", "jp", "cn", "hk")]
    others = [t for t in tickers if t not in yh]
    if others:
        with ThreadPoolExecutor(max_workers=8) as ex:
            out.update(dict(zip(others, ex.map(live_quote, others))))
    if yh:
        try:
            import yfinance as yf
            m1 = yf.download(list(yh), period="1d", interval="1m", group_by="ticker", progress=False, threads=True, auto_adjust=False)
            d5 = yf.download(list(yh), period="5d", interval="1d", group_by="ticker", progress=False, threads=True, auto_adjust=False)
            for t in yh:
                try:
                    c1 = (m1[t] if isinstance(m1.columns, pd.MultiIndex) else m1)["Close"].dropna()
                    cd = (d5[t] if isinstance(d5.columns, pd.MultiIndex) else d5)["Close"].dropna()
                    if c1.empty:
                        continue
                    last = float(c1.iloc[-1])
                    same_day = len(cd) > 1 and cd.index[-1].date() == c1.index[-1].date()
                    prev = float(cd.iloc[-2]) if same_day else float(cd.iloc[-1])
                    out[t] = {"가격": last, "등락%": (last / prev - 1) * 100, "출처": f"Yahoo {c1.index[-1]:%H:%M}"}
                except Exception:
                    pass
        except Exception:
            pass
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


def page_live():
    st.markdown("## :material/star: 관심종목 · 실시간 모니터")
    symbol_search("watch_search", mode="add",
                  placeholder="관심종목 추가 — 종목을 검색해서 클릭하면 바로 추가됩니다 (예: 테슬라, 005930, BTC)")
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
        st.markdown(f"<div class='small'>{len(tickers)}종목 감시 중 · 백그라운드 알림(윈도우 팝업·텔레그램): "
                    f"{'<b style=\"color:#00E676\">monitor.bat 실행 중</b>' if mon else '<b style=\"color:#FF9100\">꺼짐</b> — 창을 닫아도 알림을 받으려면 monitor.bat 을 실행하세요'}"
                    f"</div>", unsafe_allow_html=True)
    else:
        st.markdown(f"<div class='small'>{len(tickers)}종목 감시 중 · 앱을 닫아도 알림을 받으려면 ⚙️ 설정에서 텔레그램을 연결하세요</div>",
                    unsafe_allow_html=True)

    @st.fragment(run_every=price_every())
    def board():
        # 점수: 저장된 값으로 즉시 표시, 오래된 것은 백그라운드에서 다시 계산 (화면을 막지 않음)
        sc, pending = WS.get(list(tickers), max_age_sec=recalc_every())
        quotes = live_quotes(tickers, block=False) if live_on() else {}
        rows = []
        for d in items:
            t = d["ticker"]
            q = quotes.get(t) or {}
            s = sc.get(t) or {}
            px = q.get("가격") or s.get("close")
            below, above = d.get("alert_below"), d.get("alert_above")
            hit = ("🔔↓ " if below and px and px <= below else "") + ("🔔↑" if above and px and px >= above else "")
            label = s.get("label") or ("계산 중…" if t in pending else "-")
            rows.append({"종목": s.get("name") or d.get("name") or t, "티커": t, "현재가": px, "등락%": q.get("등락%"),
                         "바닥": s.get("bottom"), "고점": s.get("top"), "등급": label, "신호": s.get("sig", ""),
                         "가격알림": hit, "RSI": s.get("rsi"), "고점대비%": s.get("dd52"), "추세 보유형": s.get("trend", ""),
                         "특수 신호": s.get("alerts", "")})
        live = f"<span class='live-dot'></span>LIVE {datetime.now():%H:%M:%S}" if live_on() else "실시간 꺼짐"
        busy = f" · 점수 갱신 중 {len(pending)}종목 (백그라운드)" if pending else ""
        st.markdown(f"<div class='small' style='text-align:right'>{live}{busy}</div>", unsafe_allow_html=True)
        cols = [{"k": "s", "l": "", "t": "star"}, {"k": "종목", "l": "종목", "t": "name"}, {"k": "티커", "l": "티커", "t": "tk"},
                {"k": "현재가", "l": "현재가", "t": "price"}, {"k": "등락%", "l": "등락", "t": "pct"},
                {"k": "바닥", "l": "바닥 점수", "t": "score"}, {"k": "고점", "l": "고점", "t": "top"},
                {"k": "등급", "l": "등급", "t": "text"}, {"k": "신호", "l": "신호", "t": "text"}, {"k": "가격알림", "l": "알림", "t": "text"},
                {"k": "RSI", "l": "RSI", "t": "num", "d": 0}, {"k": "고점대비%", "l": "고점대비", "t": "pct", "d": 0},
                {"k": "추세 보유형", "l": "추세 보유형", "t": "text"}, {"k": "특수 신호", "l": "특수 신호", "t": "text"}]
        trows = [{**r, "_t": r["티커"], "_star": True} for r in rows]
        res = UI.stock_table("watch_tbl", cols, trows, height=min(640, 60 + 44 * len(trows)),
                             hint="더블클릭 = 상세 분석 · ★ 누르면 관심종목에서 빠짐 · 머리글 클릭 = 정렬")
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
- 알림: 윈도우 팝업 + 텔레그램(설정 시). 별을 새로 누르면 다음 주기부터 바로 감시합니다.""")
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


def page_market():
    st.markdown("## :material/thermostat: 시장 분위기 · 심리")
    with st.spinner("시장 지표를 모으는 중…"):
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
            if getattr(_dm, "__bf_mtime__", None) != _dmt:
                importlib.reload(_dm)
                _dm.__bf_mtime__ = _dmt
        except Exception:  # noqa: BLE001
            pass
    mod = importlib.import_module(f"bottomfinder.views.{mod_name}")
    _mt = _os.path.getmtime(mod.__file__)
    if getattr(mod, "__bf_mtime__", None) != _mt:   # 처음(서버당 1번) 또는 파일이 바뀐 뒤
        mod = importlib.reload(mod)
        mod.__bf_mtime__ = _mt
    return mod


def _view(mod_name: str, *args):
    """추가 화면 모듈을 불러와 그린다. 모듈이 없거나 오류가 나도 앱 전체가 멈추지 않게."""
    def run():
        try:
            mod = _view_mod(mod_name)
        except Exception as e:  # noqa: BLE001
            st.error(f"이 화면을 불러오지 못했습니다: {e}")
            return
        mod.render(*args)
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
    """화면 전체를 '그 부분만 다시 그리기'(fragment)로 감싸 N초마다 새 데이터로 갱신 (실시간 자동 갱신이 켜져 있을 때)."""
    def run():
        @st.fragment(run_every=every if live_on() else None)
        def _body():
            fn()
        _body()
    return run


PAGES = {"🏠 홈": _live(_view("home"), 60), "종목 분석": page_analyze, "📉 차트": page_chart, "⚡ 단타": _view("daytrade"), "📡 실시간 뉴스": _view("newsroom"), "⭐ 관심종목": page_live, 
         "🏆 시가총액": _view("mcap", live_quotes), "🚀 모멘텀": _view("momentum_view", True), "🔥 바닥권 종목": page_bottoms,
         "⚖️ 종목 비교": lambda: V_CMP.render(cached_analyze), "📅 일정": V_CAL.render,
         "매크로·심리": page_market_all, "스마트머니": _live(_view("smartmoney"), 60), "⚙️ 설정": lambda: V_SET.render(list(PAGES), NAV_LABELS)}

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

NAV_LABELS = {"🏠 홈": "홈", "종목 분석": "종목 분석", "📉 차트": "차트", "⚡ 단타": "단타", "📡 실시간 뉴스": "실시간 뉴스 · 속보", "⭐ 관심종목": "관심종목 · 실시간", 
              "🏆 시가총액": "시가총액 · 히트맵", "🚀 모멘텀": "성장주 매수 타이밍",
              "🔥 바닥권 종목": "바닥권 종목", "⚖️ 종목 비교": "종목 비교",
              "📅 일정": "일정 · 공모주 청약", "매크로·심리": "매크로 · 금리 · 시장 체력", "스마트머니": "스마트머니", "⚙️ 설정": "설정"}

LOGO_SVG = "<img src='data:image/png;base64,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' width='40' height='40' style='display:block;border-radius:50%' alt='Lucid-sigma'>"


@st.cache_data(ttl=25, show_spinner=False)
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


@st.cache_data(ttl=900, show_spinner=False)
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
    st.markdown("""
<style>
[data-testid="stSidebar"] {background: linear-gradient(180deg,#10141E 0%,#0B0E14 100%) !important; border-right: 1px solid #1B2030;}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-top: 1.2rem;}
[data-testid="stSidebar"] hr {margin: 10px 0; border-color: #1B2030;}
.sb-brand, a.sb-brand {display:flex !important; flex-direction:row; align-items:center; gap:12px; padding: 2px 2px 14px 2px;
  text-decoration:none !important; color:inherit !important; cursor:pointer;}
a.sb-brand:hover .tt {opacity:.85;} a.sb-brand img {flex:none;} a.sb-brand > div {display:block;}
a.sb-brand .tt, a.sb-brand .tt * {text-decoration:none !important;} a.sb-brand .st {color:#7C8296 !important;}
.sb-brand .tt {font-size: 19px; font-weight: 800; letter-spacing: -0.02em; color:#E8EAF0; line-height:1.1;}
.sb-brand .pro {font-size: 10px; font-weight: 800; padding: 2px 6px; border-radius: 5px; margin-left: 6px; vertical-align: 3px;
                background: linear-gradient(90deg,#2962FF,#00C2A8); color:#fff; letter-spacing: .06em;}
.sb-brand .st {font-size: 11.5px; color:#7C8296; margin-top: 3px;}
.sb-sec {font-size: 10.5px; font-weight: 800; letter-spacing: .12em; color:#5D6378; margin: 16px 2px 8px 2px; text-transform: uppercase;}
/* 내비게이션 */
[data-testid="stSidebar"] [data-testid="stRadioGroup"] {gap: 3px; width: 100%;}
[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]),
[data-testid="stSidebar"] [data-testid="stRadio"], [data-testid="stSidebar"] [data-testid="stRadio"] > div {width: 100% !important;}
[data-testid="stSidebar"] [data-testid="stRadioGroup"] > div {width: 100%; display: flex;}
[data-testid="stSidebarHeader"] {height: 2.2rem; padding-top: .6rem;}
[data-testid="stSidebar"] [data-testid="stRadioOption"] {margin: 0; padding: 9px 12px; border-radius: 10px; width: 100%; flex: 1 1 auto;
     border: 1px solid transparent; transition: background .12s, border-color .12s; cursor: pointer;}
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child {display: none !important;}
[data-testid="stSidebar"] [data-testid="stRadioOption"] p {font-size: 15px; font-weight: 500; color: #8E94A6; margin: 0; letter-spacing: -0.01em; transition: color .15s;}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover p {color: #D6DAE4;}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] {background: rgba(255,255,255,.045);}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p {color: #FFFFFF; font-weight: 800;}
[data-testid="stSidebar"] [data-testid="stRadio"] [data-testid="stWidgetLabel"] {display:none;}
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-testid="stWidgetLabel"] p {font-size: 11.5px; color:#8C92A6;}
/* 카드 */
.sb-card {background:#121722; border:1px solid #1E2433; border-radius: 12px; padding: 10px 12px; margin-bottom: 8px;}
.sb-q {display:grid; grid-template-columns: minmax(0,1fr) auto 58px; column-gap:8px; align-items:center; padding: 4px 0; font-size: 12.5px; border-bottom: 1px dashed #1B2030;}
.sb-q:last-child {border-bottom: none;}
.sb-q .n {color:#8C92A6; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;} .sb-q .v {color:#D9DCE5; font-weight:700; text-align:right; font-variant-numeric: tabular-nums;}
.sb-q .c {font-weight:700; font-size: 11.5px; min-width: 52px; text-align:right; font-variant-numeric: tabular-nums;}
.sb-reg {display:flex; align-items:center; gap:8px; font-weight:800; font-size: 14px;}
.sb-dot {width:9px; height:9px; border-radius:50%; box-shadow: 0 0 10px currentColor;}
.sb-fg {margin: 6px 0 2px 0;} .sb-fg .l {display:flex; justify-content:space-between; font-size: 12px; color:#8C92A6; font-weight:600;}
.sb-track {height:6px; background:#1B2030; border-radius: 3px; margin-top: 4px; position: relative;}
.sb-track > div {height:100%; border-radius:3px;}
.sb-fg .l i {font-style:normal; color:#5C6378; font-weight:500; font-size:11px;}
.sb-fgp {display:flex; justify-content:space-between; font-size:10.5px; color:#5C6378; margin-top:3px;}
.sb-fgn {font-size:11px; color:#7C8296; line-height:1.5; margin-top:8px;}
@media (max-width: 640px) {section[data-testid="stSidebar"] {width: min(88vw, 360px) !important; min-width: min(88vw, 360px) !important;}
  section[data-testid="stSidebar"][data-collapsed="true"] {transform: translateX(-100%) !important; box-shadow: none !important;}
  [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-bottom: 96px !important;}}
.sb-w {display:flex; height: 8px; border-radius: 4px; overflow: hidden; margin: 4px 0 2px 0;}
.sb-wl {font-size: 11.5px; color:#8C92A6; font-weight: 700; margin-top: 7px;}
.sb-leg {display:flex; flex-wrap: wrap; gap: 5px; font-size: 11px; font-weight: 700; color:#C6CAD6;}
.sb-leg span {padding: 2px 7px; border-radius: 6px; background:#161B27; border: 1px solid #23293A;}
.sb-leg i {display:inline-block; width:7px; height:7px; border-radius:50%; margin-right:5px; vertical-align: 1px;}
.sb-foot {font-size: 10.5px; color:#555B6E; line-height: 1.5; margin-top: 14px;}
[data-testid="stAppDeployButton"] {display:none !important;}
</style>""", unsafe_allow_html=True)

    st.markdown(f"<div class='sb-brand' style='position:relative'>{LOGO_SVG}<div>"
                f"<div class='tt'>Lucid<span style='color:#00C2A8'>-sigma</span></div>"
                f"<div class='st'>바닥에서 사고 · 추세 끝에서 판다</div></div>"
                f"<a href='?home=1' target='_self' title='홈으로' aria-label='홈으로' "
                f"style='position:absolute;inset:0;z-index:2;border-radius:12px'></a></div>", unsafe_allow_html=True)

    st.markdown("<div class='sb-sec'>메뉴</div>", unsafe_allow_html=True)
    page = st.radio("메뉴", list(PAGES), key="page", format_func=lambda k: NAV_LABELS.get(k, k), label_visibility="collapsed")

    # 실시간 설정
    st.markdown("<div class='sb-sec'>실시간</div>", unsafe_allow_html=True)
    st.session_state.setdefault("live", True)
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
                    f"{datetime.now():%H:%M:%S}</span>") if st.session_state["live"] else ""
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


DRAG_SCROLL_JS = """<script>
(function () {
  const doc = window.parent.document;
  if (doc.__dragScrollInit) return;   // 한 번만 설치
  doc.__dragScrollInit = true;
  const SEL = '[data-testid="stButtonGroup"] [role="radiogroup"], .stTabs [data-baseweb="tab-list"]';
  let el = null, x0 = 0, s0 = 0, moved = false;
  doc.addEventListener('mousedown', e => {
    const t = e.target.closest(SEL);
    if (!t || t.scrollWidth <= t.clientWidth + 2) return;
    el = t; x0 = e.pageX; s0 = t.scrollLeft; moved = false;
  }, true);
  doc.addEventListener('mousemove', e => {
    if (!el) return;
    const dx = e.pageX - x0;
    if (Math.abs(dx) > 4) { moved = true; el.classList.add('dragging'); }
    if (moved) { el.scrollLeft = s0 - dx; e.preventDefault(); }
  }, true);
  doc.addEventListener('mouseup', () => { if (el) { el.classList.remove('dragging'); setTimeout(() => moved = false, 0); } el = null; }, true);
  // 드래그로 끝난 경우엔 버튼 클릭으로 처리하지 않음
  doc.addEventListener('click', e => { if (moved && e.target.closest(SEL)) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
  // 휠(세로)로도 가로 이동
  doc.addEventListener('wheel', e => {
    const t = e.target.closest(SEL);
    if (!t || t.scrollWidth <= t.clientWidth + 2 || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    t.scrollLeft += e.deltaY; e.preventDefault();
  }, {capture: true, passive: false});
})();
</script>"""

MOBILE_CSS = """<style>
/* 실시간 갱신 때 깜빡임 없애기: 다시 계산하는 동안 이전 화면을 흐리게 만드는 효과를 끄고, 오른쪽 위 실행 표시도 숨김 */
[data-stale="true"], .stale-element, [data-testid="stElementContainer"][data-stale="true"] {opacity: 1 !important; transition: none !important;}
[data-testid="stStatusWidget"] {visibility: hidden !important;}
[data-testid="stAppViewBlockContainer"] * {transition-property: none;}
/* 위쪽 머리줄(>> 메뉴 · ⋮)은 숨기고 그 공간을 화면으로 씀 — 메뉴는 '☰ 전체메뉴' 버튼으로 */
[data-testid="stHeader"] {display: none !important;}
.block-container {padding-top: 1.4rem !important;}
#bf-all {position: fixed; left: 12px; bottom: 14px; z-index: 999991; display: none; align-items: center; gap: 7px; cursor: pointer;
    background: #1E2333; border: 1px solid #2E3548; border-radius: 12px; padding: 9px 14px; color: #E6E8EE; font-weight: 700; font-size: 14px;
    font-family: Pretendard, -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif; box-shadow: 0 4px 16px rgba(0,0,0,.35);
    -webkit-tap-highlight-color: transparent; user-select: none;}
#bf-all:active {transform: scale(.97);}
#bf-all .ic {font-size: 16px; line-height: 1;}
body:has([data-testid="stSidebar"][data-collapsed="true"]) #bf-all {display: inline-flex;}
/* 휴대폰 (폭 768px 이하) */
.st-key-mnav {display: none;}
@media (max-width: 768px) {
  .block-container {padding: .9rem .7rem 5.5rem .7rem !important;}
  #bf-all {display: inline-flex !important; bottom: calc(6px + env(safe-area-inset-bottom)); left: 6px; padding: 8px 11px; font-size: 13.5px; border-radius: 10px;
      background: #2962FF; border-color: #2962FF; color: #fff;}
  .st-key-mnav {padding-left: 98px !important;}
  body:has([data-testid="stSidebar"][data-collapsed="false"]) #bf-all {display: none !important;}
  .big-score {font-size: 44px;} .sym {font-size: 22px;} .hero {padding: 12px 14px; border-radius: 12px;}
  .hero span[style*="float:right"] {float: none !important; display: block; text-align: left !important; margin-top: 6px;}
  .card .v {font-size: 22px !important;} .card {padding: 10px 12px;}
  h2 {font-size: 1.35rem !important;}
  [data-testid="stHorizontalBlock"] {gap: .9rem !important;}
  .big-score {line-height: 1.1; margin-bottom: 2px;} [data-testid="stColumn"] .small {line-height: 1.45;}
  .st-key-mnav {display: block; position: fixed; left: 0; right: 0; bottom: 0; z-index: 999990;
      background: rgba(11,14,22,.97); backdrop-filter: blur(10px); border-top: 1px solid rgba(255,255,255,.06);
      padding: 2px 6px calc(2px + env(safe-area-inset-bottom)) 6px;}
  .st-key-mnav [data-testid="stElementContainer"], .st-key-mnav [data-testid="stButtonGroup"], .st-key-mnav [data-testid="stButtonGroup"] > div {width: 100% !important; max-width: none !important;}
  .st-key-mnav [data-testid="stButtonGroup"] [role="radiogroup"] {display: flex; flex-wrap: nowrap; overflow-x: auto; gap: 2px; width: 100%;
      scrollbar-width: none; -webkit-overflow-scrolling: touch; scroll-snap-type: x proximity;}
  .st-key-mnav [role="radiogroup"]::-webkit-scrollbar {display: none;}
  .st-key-mnav button {flex: none !important; background: transparent !important; border: 0 !important; box-shadow: none !important;
      padding: 12px 13px 11px !important; min-height: 0 !important; height: auto !important; border-radius: 0 !important; scroll-snap-align: start;}
  .st-key-mnav button p {font-family: Pretendard, "Pretendard Variable", -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif !important;
      font-size: 15px !important; font-weight: 500 !important; color: #7D8496 !important; letter-spacing: -0.025em; white-space: nowrap; margin: 0 !important;
      -webkit-font-smoothing: antialiased;}
  .st-key-mnav button[aria-checked="true"] p {color: #FFFFFF !important; font-weight: 700 !important;}
}
</style>"""

# 단축키 + 설치형 웹앱(PWA) 연결 — 부모 문서에 한 번만 설치
APP_JS = """<script>
(function () {
  if (!document.getElementById('bf-all')) {
    const a = document.createElement('div'); a.id = 'bf-all'; a.setAttribute('role', 'button'); a.title = '전체 메뉴 열기';
    a.innerHTML = '<span class="ic">☰</span><span>전체메뉴</span>';
    a.addEventListener('click', e => { e.stopPropagation();
      const ex = document.querySelector('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button, button[aria-label="Expand sidebar"]');
      if (ex) ex.click(); });
    document.body.appendChild(a);
  }
  // 설치형 앱 틀(docs/index.html) 안에서 열렸으면: 사이트 안 시작 화면은 건너뛰고(틀이 같은 화면을 이미 보여 줌), 첫 화면이 다 그려지면 틀에 알림
  const bfWrapped = window.top !== window && ([...(location.ancestorOrigins || [])].some(o => !/streamlit[.]app|localhost|127[.]0[.]0[.]1/.test(o))
                    || /[?&]embed=true/.test(location.search + (document.referrer || '')));
  if (bfWrapped && !window.__bfReady) { window.__bfReady = true;
    const st = document.createElement('style'); st.textContent = '#bfsp{display:none!important}'; document.head.appendChild(st);
    const t0 = Date.now();
    const iv = setInterval(() => {
      const main = document.querySelector('[data-testid="stMain"]');
      const busy = document.querySelector('[data-testid="stStatusWidget"] [data-testid="stStatusWidgetRunningIcon"], .stSkeleton');
      const ok = main && main.innerText.trim().length > 200 && !busy;
      if (ok || Date.now() - t0 > 40000) { clearInterval(iv); try { window.top.postMessage({bf: 'ready'}, '*'); } catch (e) {} }
    }, 250);
  }
  if (!window.__bfSwipe) { window.__bfSwipe = true;   // 전체메뉴: 왼쪽으로 밀면 닫힘
    let sx = null, sy = 0, sb = null;
    document.addEventListener('touchstart', e => { sb = e.target.closest && e.target.closest('[data-testid="stSidebar"]');
      if (!sb || sb.getAttribute('data-collapsed') === 'true') { sx = null; return; }
      sx = e.touches[0].clientX; sy = e.touches[0].clientY; }, {passive: true});
    document.addEventListener('touchmove', e => { if (sx == null || !sb) return; const dx = e.touches[0].clientX - sx, dy = e.touches[0].clientY - sy;
      if (dx < 0 && Math.abs(dx) > Math.abs(dy)) { sb.style.transition = 'none'; sb.style.transform = `translateX(${dx}px)`; } }, {passive: true});
    document.addEventListener('touchend', e => { if (sx == null || !sb) return; const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy;
      sb.style.transition = 'transform .2s ease'; sb.style.transform = '';
      if (dx < -60 && Math.abs(dx) > Math.abs(dy) * 1.2) {
        const c = document.querySelector('[data-testid="stSidebarCollapseButton"] button, button[aria-label="Collapse sidebar"]'); if (c) c.click(); }
      setTimeout(() => { if (sb) sb.style.transition = ''; }, 250); sx = null; }, {passive: true});
  }
  if (!window.__bfSbClose) { window.__bfSbClose = true;   // 휴대폰: 전체메뉴에서 화면을 고르면 메뉴를 저절로 닫음
    document.addEventListener('click', e => { if (window.innerWidth > 768) return;
      const r = e.target.closest && e.target.closest('[data-testid="stSidebar"] [role="radiogroup"] label, [data-testid="stSidebar"] a[href^="?home"]');
      if (!r) return; setTimeout(() => { const c = document.querySelector('[data-testid="stSidebarCollapseButton"] button, button[aria-label="Collapse sidebar"]'); if (c) c.click(); }, 60); }, true); }
  if (!window.__bfNavClick) { window.__bfNavClick = true;
    document.addEventListener('click', e => { const el = e.target.closest && e.target.closest('[data-bfnav]');
      if (el && typeof window.__bfNav === 'function') { e.preventDefault(); window.__bfNav(el.getAttribute('data-bfnav')); } }); }
  // 긴 설명은 ? 로 접어 두고, 누르면 펼침 (화면이 덜 복잡하게)
  if (!window.__bfQ) { window.__bfQ = true;
    const qs = document.createElement('style');
    qs.textContent = '[data-bfq="c"]{position:relative!important;display:block!important;height:24px!important;min-height:24px!important;max-height:24px!important;width:62px!important;overflow:hidden!important;cursor:pointer;margin:2px 0 8px!important;padding:0!important;border:0!important;background:none!important;font-size:0!important;line-height:0!important}'
      + '[data-bfq="c"] *{visibility:hidden!important}'
      + '[data-bfq="c"]::before{content:"?  설명";white-space:pre;visibility:visible;position:absolute;left:0;top:0;height:22px;padding:0 10px;border-radius:999px;border:1px solid #2A3245;background:#141925;color:#8C92A6;font:700 11.5px/22px Pretendard,sans-serif;box-sizing:border-box}'
      + '[data-bfq="c"]:hover::before{color:#fff;border-color:#5B8CFF}'
      + '[data-bfq="o"]{position:relative!important;cursor:pointer;padding:9px 12px 9px 34px!important;background:#121722!important;border:1px solid #1E2433!important;border-radius:10px!important;margin:2px 0 10px!important}'
      + '[data-bfq="o"]::before{content:"?";position:absolute;left:9px;top:9px;width:18px;height:18px;border-radius:50%;background:#1E2A4A;border:1px solid #5B8CFF;color:#fff;font:800 11px/18px Pretendard,sans-serif;text-align:center}'
      + '[data-bfq="g"],[data-bfqh="1"]:has([data-bfq="g"]){display:none!important}'
      + '[data-bfq="m"]{position:relative!important;cursor:pointer;padding:9px 12px 9px 34px!important;background:#121722!important;border:1px solid #1E2433!important;border-radius:10px!important;margin:2px 0 10px!important}';
    document.head.appendChild(qs);
    // 바로 붙어 있는 설명들은 '? 설명' 하나로 묶는다 (첫째가 대표 · 나머지는 같이 열리고 닫힘)
    const hold = el => el.closest('[data-testid="stElementContainer"]') || el;
    const alone = el => { const h = hold(el); return h !== el && (h.innerText || '').trim() === (el.innerText || '').trim(); };   // 설명만 들어 있는 칸
    const prevFolded = el => { let p = hold(el).previousElementSibling;
      while (p && p.offsetHeight === 0 && !p.querySelector('[data-bfq="g"]')) p = p.previousElementSibling;
      if (!p) return null; const q = p.matches('[data-bfq]') ? p : p.querySelector('[data-bfq]'); return q && q.dataset.bfq !== 's' ? q : null; };
    const fold = () => document.querySelectorAll('[data-testid="stCaptionContainer"], .td-note').forEach(el => {
      if (el.dataset.bfq || el.closest('[data-testid="stSidebar"], .st-key-mnav')) return;
      if ((el.innerText || '').trim().length < 60) { el.dataset.bfq = 's'; return; }
      const pf = alone(el) ? prevFolded(el) : null;
      if (!pf || !alone(pf)) { el.dataset.bfq = 'c'; return; }
      hold(el).dataset.bfqh = '1';
      const lead = pf._lead || pf; el._lead = lead; (lead._grp = lead._grp || []).push(el);
      el.dataset.bfq = lead.dataset.bfq === 'o' ? 'm' : 'g'; });
    let qt = null; new MutationObserver(() => { clearTimeout(qt); qt = setTimeout(fold, 60); }).observe(document.body, {childList: true, subtree: true}); fold();
    document.addEventListener('click', e => { const el = e.target.closest && e.target.closest('[data-bfq="c"], [data-bfq="o"], [data-bfq="m"]'); if (!el || e.target.closest('a, button')) return;
      const lead = el._lead || el, st = lead.dataset.bfq === 'c' ? 'o' : 'c'; lead.dataset.bfq = st;
      (lead._grp || []).forEach(m => { if (m.isConnected) m.dataset.bfq = st === 'o' ? 'm' : 'g'; }); }); }
  // 누르는 즉시 반응: 위쪽 얇은 진행 막대 + 메뉴를 옮기면 맨 위로 · 새 화면 부드럽게 나타나기 (앱처럼 느껴지게)
  if (!window.__bfBar) {
    window.__bfBar = true;
    const css = document.createElement('style');
    css.textContent = '#bf-bar{position:fixed;top:0;left:0;height:3px;width:0;z-index:1000001;pointer-events:none;opacity:0;'
      + 'background:linear-gradient(90deg,#2962FF,#00C2A8);box-shadow:0 0 8px rgba(41,98,255,.7);border-radius:0 2px 2px 0}'
      + '@keyframes bfIn{from{opacity:.35;transform:translateY(8px)}to{opacity:1;transform:none}}'
      + '.bf-in [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :not(.st-key-mnav):not(:has(.st-key-mnav)){animation:bfIn .28s ease-out}'
      + '.bf-nav [data-testid="stMain"] [data-stale="true"]{display:none!important}'
      + '.bf-nav0 [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :not(.st-key-mnav):not(:has(.st-key-mnav)){opacity:0!important}'
      + 'button:active,[role="radio"]:active,label:active{transform:scale(.98)}';
    document.head.appendChild(css);
    const bar = document.createElement('div');
    bar.id = 'bf-bar';
    document.body.appendChild(bar);
    let on = false, seen = false, t0 = 0, nav = false, timer = null, shown = false, showT = null, navT0 = 0;
    // 새 화면이 다 그려졌는지: 이전 화면의 남은 요소(data-stale)가 모두 사라지면 보여 줌 · 다시 그리지 않는 클릭이면 0.7초 · 최대 5초
    let sawStale = false;
    const reveal = () => { const ap = document.querySelector('.stApp'); if (ap) ap.classList.remove('bf-nav', 'bf-nav0'); };
    setInterval(() => { if (!navT0) return; const el = Date.now() - navT0;
      const stale = document.querySelectorAll('[data-testid="stMain"] [data-stale="true"]').length;
      if (stale && !sawStale) { sawStale = true; const ap = document.querySelector('.stApp'); if (ap) ap.classList.remove('bf-nav0'); }   // 새 화면이 그려지기 시작 → 이전 화면 조각만 숨김
      if ((sawStale && !stale && el > 120) || (!sawStale && el > 2500) || (!sawStale && el > 700 && !running()) || el > 30000) { navT0 = 0; sawStale = false; reveal(); } }, 40);
    const SHOW_AFTER = 700;   // 이보다 빨리 끝나는 화면 갱신은 막대를 보여 주지 않는다 (금방 끝나는 클릭마다 깜빡이지 않게)
    const running = () => !!document.querySelector('[data-testid="stStatusWidgetRunningIcon"]');
    const done = () => {
      if (!on) return;
      on = false; clearInterval(timer); clearTimeout(showT);
      if (shown) {
        bar.style.transition = 'width .2s ease, opacity .35s ease .2s';
        bar.style.width = '100%'; bar.style.opacity = '0';
      }
      shown = false;
      if (!navT0) { const app0 = document.querySelector('.stApp'); if (app0) app0.classList.remove('bf-nav', 'bf-nav0'); }
      if (nav) {
        nav = false;
        const m = document.querySelector('[data-testid="stMain"]');
        if (m) m.scrollTo({top: 0}); window.scrollTo(0, 0);

      }
    };
    const start = (isNav) => {
      nav = nav || isNav; t0 = Date.now(); seen = false;
      if (isNav) { const ap = document.querySelector('.stApp'); if (ap) ap.classList.add('bf-nav', 'bf-nav0'); navT0 = Date.now(); sawStale = false;
        const m = document.querySelector('[data-testid="stMain"]'); if (m) m.scrollTo({top: 0}); window.scrollTo(0, 0); }   // 메뉴 이동: 이전 화면이 섞여 깜빡이지 않게 잠깐 숨김
      if (!on) {
        on = true; shown = false;
        clearTimeout(showT);
        showT = setTimeout(() => {               // 오래 걸릴 때만 막대를 보여 준다
          if (!on) return;
          shown = true;
          bar.style.transition = 'none'; bar.style.width = '12%'; bar.style.opacity = '1';
          void bar.offsetWidth;
          bar.style.transition = 'width 6s cubic-bezier(.08,.8,.25,1)'; bar.style.width = '88%';
        }, SHOW_AFTER);
      }
      clearInterval(timer);
      timer = setInterval(() => {
        if (running()) seen = true;
        else if (seen || Date.now() - t0 > (nav ? 600 : 1500)) done();   // 다시 그리기가 끝났거나, 다시 그리지 않는 클릭이면 멈춤
        if (Date.now() - t0 > 60000) done();
      }, 120);
    };
    document.addEventListener('click', e => {
      const t = e.target.closest('button, [role="radio"], label, [role="option"], a[href^="?"]');
      if (!t || t.closest('[role="tablist"], summary, [data-testid="stExpander"] > details > summary, #bf-bar, #bf-all, [data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapsedControl"], button[aria-label="Expand sidebar"], button[aria-label="Collapse sidebar"]')) return;
      if (t.closest('[data-testid="stSidebar"]') && t.closest('label') && !t.closest('[role="radiogroup"]')) return;   // 토글·체크박스 글자
      const more = t.closest('.st-key-mnav button');
      if (more && more.innerText.trim() === '더보기') { const ex = doc.querySelector('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button, button[aria-label="Expand sidebar"]'); if (ex) setTimeout(() => ex.click(), 0); }
      const isNav = !!t.closest('[data-testid="stSidebar"] [role="radiogroup"], .st-key-mnav, a[href^="?home"]');
      if (isNav) start(true);   // 같은 메뉴 안의 버튼(차트 주봉·일봉 등)은 위 로딩 막대를 띄우지 않음
    }, true);
  }
  // 금액 입력칸(UI.money_input): 입력하는 동안 천 단위 쉼표를 자동으로 (1000 → 1,000). 칸 이름 끝의 보이지 않는 표시(U+2060)로 찾는다.
  if (!window.__bfMoney) {
    window.__bfMoney = true;
    const fmt = (raw, dec) => {
      let s = raw.replace(/[^0-9.]/g, '');
      const i = s.indexOf('.');
      if (i >= 0) s = s.slice(0, i + 1) + s.slice(i + 1).replace(/\\./g, '');
      let [a, b] = s.split('.');
      a = (a || '').replace(/^0+(?=\\d)/, '').replace(/\\B(?=(\\d{3})+(?!\\d))/g, ',');
      return b !== undefined && dec ? a + '.' + b.slice(0, 8) : a;
    };
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    document.addEventListener('input', e => {
      const el = e.target;
      if (!el || el.tagName !== 'INPUT' || !(el.getAttribute('aria-label') || '').endsWith('\\u2060')) return;
      const old = el.value, pos = el.selectionStart || old.length;
      const digitsBefore = old.slice(0, pos).replace(/[^0-9.]/g, '').length;
      const nv = fmt(old, (el.getAttribute('aria-label') || '').includes('\\u2061'));
      if (nv === old) return;
      setter.call(el, nv);
      el.dispatchEvent(new Event('input', {bubbles: true}));
      let p = 0, k = 0;                               // 커서를 같은 숫자 뒤로
      while (p < nv.length && k < digitsBefore) { if (/[0-9.]/.test(nv[p])) k++; p++; }
      try { el.setSelectionRange(p, p); } catch (x) {}
    }, true);
    document.addEventListener('focusin', e => {       // 휴대폰에서 숫자 키패드
      const el = e.target;
      if (el && el.tagName === 'INPUT' && (el.getAttribute('aria-label') || '').endsWith('\\u2060'))
        el.setAttribute('inputmode', (el.getAttribute('aria-label') || '').includes('\\u2061') ? 'decimal' : 'numeric');
    }, true);
  }
  // Streamlit Cloud 가 앱 바깥에 붙이는 배지(왕관·제작자 사진)와 임베드 하단 바(Built with Streamlit · Fullscreen)를 숨겨 항상 꽉 찬 화면으로
  try {
    const outer = window.parent.parent;
    if (outer && outer !== window.parent && outer.document && !outer.document.__lsClean) {
      const od = outer.document; od.__lsClean = true;
      const st = od.createElement('style');
      st.textContent = 'a[href="https://streamlit.io/cloud"],[class*="_viewerBadge_"],[class*="_profileContainer_"],' +
        'a[href^="https://share.streamlit.io/user/"]{display:none!important}' +
        'iframe[title="streamlitApp"]{position:fixed!important;inset:0!important;width:100%!important;height:100%!important;' +
        'max-height:none!important;border:0!important;z-index:2147483000!important}' +
        'html,body{margin:0;background:#0E1117}';
      od.head.appendChild(st);
      const clean = () => {
        od.querySelectorAll('a[href*="utm_medium=oembed"]').forEach(a => {
          const bar = a.closest('[class*="_container_"]') || a.parentElement && a.parentElement.parentElement;
          if (bar && bar.style.display !== 'none') bar.style.display = 'none';
        });
      };
      clean();
      new MutationObserver(clean).observe(od.body, {childList: true, subtree: true});
    }
  } catch (e) {}
  const doc = window.parent.document, head = doc.head;
  if (!doc.__bfApp) {
    doc.__bfApp = true;
    // 기기 ID 는 bf_uid 부품(ui.device_uid)이 localStorage 에 보관하고 서버로 알려 준다
    const add = (tag, attrs) => { const e = doc.createElement(tag); Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v)); head.appendChild(e); };
    add('link', {rel: 'manifest', href: 'app/static/manifest.json'});
    add('link', {rel: 'apple-touch-icon', href: 'app/static/icon-192.png'});
    add('meta', {name: 'theme-color', content: '#0E1117'});
    add('meta', {name: 'mobile-web-app-capable', content: 'yes'});
    add('meta', {name: 'apple-mobile-web-app-capable', content: 'yes'});
    add('meta', {name: 'apple-mobile-web-app-status-bar-style', content: 'black-translucent'});
    add('meta', {name: 'apple-mobile-web-app-title', content: 'Lucid-sigma'});
    doc.addEventListener('keydown', e => {
      const t = e.target, typing = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable);
      if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === '/') { const i = doc.querySelector('input[placeholder*="검색"]'); if (i) { e.preventDefault(); i.focus(); i.scrollIntoView({block: 'center'}); } }
      else if (e.key === 'w' || e.key === 'W' || e.key === 'ㅈ') {
        const b = [...doc.querySelectorAll('button')].find(x => /관심종목 (등록|해제)/.test(x.innerText)); if (b) b.click(); }
      else if (/^[1-9]$/.test(e.key)) { const o = doc.querySelectorAll('[data-testid="stSidebar"] [data-testid="stRadioOption"]');
        const el = o[+e.key - 1]; if (el) (el.querySelector('input') || el).click(); }
      else if (e.key === '?') alert('단축키\\n\\n/  검색창으로 이동\\nW  지금 종목 관심종목 등록/해제\\n1~9  메뉴 이동\\n?  이 도움말');
    });
  }
  // 'Connection error' 창 대신 — 서버와 잠깐 끊기면(사이트 재시작·휴대폰 화면 꺼짐·네트워크 흔들림) 작은 안내만 보여 주고,
  // 서버가 돌아오면 저절로 다시 불러온다. Streamlit 이 스스로 다시 연결하면 그대로 둔다.
  if (!window.__bfConn) {
    window.__bfConn = true;
    const health = new URL('_stcore/health', location.href).toString();
    let pill = null, poll = null, since = 0;
    const errBox = () => [...document.querySelectorAll('[role="dialog"]')].find(d => /Connection error|Is Streamlit still running/i.test(d.innerText || ''));
    const hideBox = d => { const root = d.closest('[data-baseweb="modal"]') || d.parentElement || d; root.style.setProperty('display', 'none', 'important'); };
    const showPill = () => {
      if (pill) return;
      pill = document.createElement('div');
      pill.textContent = '🔄 서버와 다시 연결하는 중…';
      pill.style.cssText = 'position:fixed;left:50%;top:10px;transform:translateX(-50%);z-index:1000002;background:#1E2A4A;color:#fff;'
        + 'border:1px solid #2962FF;border-radius:999px;padding:6px 14px;font:600 13px sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.4)';
      document.body.appendChild(pill);
    };
    const stop = () => { clearInterval(poll); poll = null; if (pill) { pill.remove(); pill = null; } };
    const watch = () => {
      if (poll) return;
      since = Date.now();
      poll = setInterval(async () => {
        const d = errBox();
        if (!d) { stop(); return; }                       // Streamlit 이 스스로 다시 연결함
        hideBox(d); showPill();
        try {
          const r = await fetch(health, {cache: 'no-store'});
          if (r.ok && Date.now() - since > 2500) location.reload();   // 서버가 돌아옴 → 다시 불러오기
        } catch (e) {}
      }, 2000);
    };
    new MutationObserver(() => { const d = errBox(); if (d) { hideBox(d); showPill(); watch(); } })
      .observe(document.body, {childList: true, subtree: true});
  }
})();
</script>"""

NAV_SHORT = {"🏠 홈": "홈", "종목 분석": "분석", "📉 차트": "차트", "⚡ 단타": "단타", "📡 실시간 뉴스": "뉴스", "⭐ 관심종목": "관심종목", "🏆 시가총액": "시가총액", "🚀 모멘텀": "모멘텀", "⚙️ 설정": "설정"}
CHART_NAV = ["🏠 홈", "종목 분석", "📉 차트", "⚡ 단타", "📡 실시간 뉴스", "⭐ 관심종목", "🏆 시가총액", "🚀 모멘텀", "⚙️ 설정"]
MOBILE_NAV = CHART_NAV   # 휴대폰 아래 메뉴 (옆으로 밀어서 넘김)


def mobile_nav():
    """휴대폰에서만 보이는 아래쪽 메뉴 (PC 에서는 숨김)."""
    def _go():
        v = st.session_state.get("mnav_pick")
        if v and v in PAGES:
            st.session_state["page"] = v
    cur = st.session_state.get("page")
    st.session_state["mnav_pick"] = cur if cur in MOBILE_NAV else None   # 사이드바로 이동해도 아래 메뉴 표시가 따라가게
    with st.container(key="mnav"):
        st.segmented_control("메뉴", MOBILE_NAV, key="mnav_pick", on_change=_go, label_visibility="collapsed",
                             format_func=lambda k: {"🏠 홈": "홈", "종목 분석": "분석", "📉 차트": "차트", "⚡ 단타": "단타", "📡 실시간 뉴스": "뉴스", "⭐ 관심종목": "관심종목", "🏆 시가총액": "시가총액", "🚀 모멘텀": "모멘텀",
                                                    "🔥 바닥권 종목": "바닥권",
                                                    "📅 일정": "일정", "⚙️ 설정": "설정", "더보기": "더보기"}[k])


auth_gate()
if st.session_state.pop("_wipe_local", False):   # '새로 시작' · '모두 지우기' → 이 기기 브라우저에 남은 차트 설정·그림도 지움
    components.html("<script>try{const L=window.parent.localStorage||localStorage;Object.keys(L).filter(k=>k.startsWith('ls_chart')||k.startsWith('bf_sync_snap:')||k.startsWith('bf_draw_'))"
                    ".forEach(k=>L.removeItem(k));}catch(e){}</script>", height=0)
    st.session_state["_skip_sync"] = 2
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
if not st.session_state.get("_prefs_loaded"):   # 계정별 설정 (시작 화면 · 실시간 주기)
    st.session_state["_prefs_loaded"] = True
    _s = US.get("settings", {}) or {}
    if _s.get("start_page") in PAGES and not st.session_state.get("ticker"):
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
    # 공모주 · 신규 상장도 뒤에서 미리 (📅 일정 화면을 처음 열 때 기다리지 않게)
    _jobs["ipo"] = ((lambda: _il.import_module("bottomfinder.ipo_data").prefetch_all() or 1), 600, 86400)
    _jobs["health"] = ((lambda: _il.import_module("bottomfinder.health").run_all()), 600, 3600)
    _SWR.warm(_jobs, every=30)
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


_level_watch()
_t_page = time.time()
try:
    PAGES[page]()
finally:   # 본문을 먼저 보여 주고 사이드바 시세 · 심리는 그 다음에 (처음 열 때 몇 초 빨라짐)
    print(f"[pagetime] {page} page {time.time() - _t_page:.2f}s · before {_t_page - _T_SCRIPT:.2f}s", flush=True)
    if _SB_SLOT is not None:
        with _SB_SLOT:
            render_sidebar_rest()

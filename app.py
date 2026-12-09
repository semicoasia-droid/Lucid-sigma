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
    return S.analyze(tk, sentiment_cache=sent, light=light, regime=cached_regime())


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
    return CD.events(ticker)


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
    st.session_state["_lvl_bus_hit"] = True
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
        with st.spinner(f"{tfsel}봉 불러오는 중…"):
            fr = chart_frames(a.ticker, tfsel)
        if fr is None:
            st.info(f"이 종목은 {tfsel}봉 데이터를 받지 못해 일봉으로 표시합니다. (무료 분봉 제공 범위: {CD.LIMIT_NOTE.get(tfsel, '')})")
            px, bf, tf, tfsel, intraday = a.px, a.bf, a.tf, "일", False
        else:
            px, bf, tf = fr
    note = f" · 무료 분봉 제공 범위 {CD.LIMIT_NOTE[tfsel]}" if tfsel in CD.LIMIT_NOTE else ""
    _extra = _chart_extra(tfs, page)
    if page:   # 📍 가격 알림: 저장 통로(숨은 입력칸) + 이 종목 알림 목록
        st.text_input("bus", key="chart_alert_bus", on_change=_lvl_bus, label_visibility="collapsed")
        st.markdown("<style>.st-key-chart_alert_bus{position:absolute!important;left:-9999px!important;height:0!important;overflow:hidden!important}</style>",
                    unsafe_allow_html=True)
        sk = f"_lvl_snap_{a.ticker}"
        if not st.session_state.pop("_lvl_bus_hit", False) or sk not in st.session_state:   # 알림 저장 직후 다시 그릴 때는 차트를 새로 띄우지 않게 그대로
            try:
                from bottomfinder import level_alerts as LA
                st.session_state[sk] = LA.for_ticker(a.ticker)
            except Exception:  # noqa: BLE001
                st.session_state[sk] = []
        _extra["alerts"] = st.session_state[sk]
    html = TV.build(px, bf, tf, a.plan, key=a.ticker, tf_name=tfsel, intraday=intraday, bars_per_day=CD.bars_per_day(px, tfsel),
                    currency=cur, events=chart_events(a.ticker) if not intraday or tfsel in ("1시간", "2시간", "3시간", "4시간") else [],
                    default_days=TF_DEFAULT_DAYS.get(tfsel), height=height, page=page, name=a.name or "", extra=_extra)
    components.html(html, height=height + 4)
    st.markdown(f"<div class='small' style='margin-top:-6px'>▲B 바닥 신호 · ▼T 고점 신호 · ●E 실적 ●D 배당락 ●S 분할 · "
                f"⛶ 전체보기 = 그리기 도구 · 지표 추가 · 켠 지표·그림은 저장돼요{note}</div>", unsafe_allow_html=True)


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
                  placeholder: str = "종목·ETF·코인 검색 — 예: SMH, 엔비디아, 삼성전자, 000660, 토요타, BTCUSDT"):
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


def price_every() -> int | None:
    return st.session_state.get("live_px_sec", 10) if live_on() else None


def recalc_every() -> int:
    return st.session_state.get("live_calc_min", 3) * 60


def live_hero(a: S.Analysis, mkt: str):
    """종목 히어로 (이름 · 실시간 시세 · 52주 위치 · 핵심 지표) — N초마다 이 부분만 다시 그림."""
    @st.fragment(run_every=price_every())
    def _hero():
        V_OV.hero(a, mkt, live_quote(a.ticker) if live_on() else {}, live_on())
    _hero()


def auto_recalc(key: str):
    """실시간 모드에서 N분마다 점수·차트·리포트를 새 데이터로 다시 계산."""
    if not live_on():
        return
    now = time.time()
    st.session_state[f"_calc_{key}"] = now

    @st.fragment(run_every=30)
    def _timer():
        last = st.session_state.get(f"_calc_{key}", now)
        left = recalc_every() - (time.time() - last)
        if left <= 0:
            cached_analyze.clear()
            st.rerun(scope="app")
        st.markdown(f"<div class='small' style='text-align:right;margin:-6px 4px 6px 0'>⟳ 점수·리포트 자동 재계산까지 약 "
                    f"{max(0, int(left // 60))}분 {max(0, int(left % 60))}초</div>", unsafe_allow_html=True)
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
    with st.spinner(f"{raw} 차트 불러오는 중…"):
        a = cached_analyze(raw)
    if a is None:
        st.error("데이터를 찾을 수 없습니다. 검색창에서 종목을 다시 선택하세요.")
        return
    if st.session_state.get("_recent_last") != a.ticker:   # 차트에서 본 종목도 '최근 본 종목' 맨 앞으로 → 다음에 차트를 열면 이 종목부터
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
    if b1.button("⭐ 관심종목 해제" if starred else "☆ 관심종목 등록", type="secondary" if starred else "primary",
                 width="stretch", key=f"star_{a.ticker}", help="별을 누르면 실시간 모니터가 이 종목을 감시합니다 (단축키 W)"):
        on = W.toggle(a.ticker, a.name)
        st.toast(f"⭐ {a.name} 관심종목에 등록 — 실시간 모니터가 감시합니다" if on else f"{a.name} 관심종목에서 뺐습니다")
        st.rerun()
    if b2.button("🔄 새로고침", width="stretch", key="refresh_an"):
        st.cache_data.clear()
        for fn in (D.history, D.info, D.cnn_fear_greed, D.crypto_fear_greed, D.funding_rate):
            fn.cache_clear()
        st.rerun()
    with b3:
        auto_recalc(f"an_{a.ticker}")

    report = AR.build(a)
    V_OV.dashboard(a, report, ne)
    auto = st.session_state.get("ai_auto") == a.ticker
    if auto:
        st.session_state.pop("ai_auto", None)
    with st.expander("🤖 자동 분석 리포트 전문 — 지금 위치 · 근거 · 리스크 · 다음에 확인할 것", expanded=auto):
        render_ai(a, auto=auto, report=report)

    render_tv_chart(a)

    names = [f"{S.TITLES[k]}" for k in a.weights] + ["🔴 고점 신호", "🎯 매매 플랜", "🧪 시스템 백테스트", "📅 계절성", "📰 뉴스·공시", "🧾 실적·재무",
                                                     "⚡ 장중 호가 · 수급"]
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
        st.markdown(f"#### 📈 추세 보유형 기준")
        st.markdown(f"<div class='action' style='color:{tr['color']};border-color:{tr['color']}'>{tr['text']}</div>", unsafe_allow_html=True)
        st.caption(f"EMA200 {fmt(tr['ema200'])} · 현재가 이격 {tr['dist_ema200'] * 100:+.1f}%")
        st.markdown("#### 🔁 스윙형 기준")
    st.markdown(f"<div class='action' style='color:{p['color']};border-color:{p['color']}'>{p['action']}</div>", unsafe_allow_html=True)
    st.caption(f"바닥 점수 {fmt(a.total, 0)} / 고점 점수 {fmt(a.top_total, 0)} 기준 판정. ATR(14) = {fmt(p['atr'])}")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### 🟢 분할 매수 가격대")
        st.dataframe(pd.DataFrame(p["entries"]).round(2), hide_index=True, width="stretch")
        st.markdown(f"#### 🛑 손절가: **{fmt(p['stop'])}** ({p['stop_pct']:+.1f}%)")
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
    with st.expander("🧮 얼마나 살까? — 손절가 기준 매수 수량 계산"):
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
        with st.expander("🧠 Claude 심층 분석 (이 PC에 API 키가 설정되어 있어 사용 가능)"):
            _render_claude(a, key)


def _render_claude(a: S.Analysis, key: str, auto: bool = False):
    saved = AI.load_report(a.ticker)
    run_now = False
    c1, c2, c3 = st.columns([1.2, 1.2, 4])
    if c1.button("🧠 Claude 분석 생성" if not saved else "🔄 다시 분석", type="primary", width="stretch", key=f"ai_run_{a.ticker}"):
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
    st.markdown("## 🔥 바닥권 종목")
    st.caption("한국·미국 주요 종목과 코인 약 900개 중에서 **많이 떨어져 바닥에 가까운 종목**을 찾습니다. "
               "점수가 높을수록 바닥에 가깝다는 뜻이에요 (차트·가치·심리·수급을 함께 봄).")
    res = DS.load()
    c1, c2, c3 = st.columns([1.3, 1, 3])
    n2 = c2.selectbox("정밀 분석 개수", [30, 40, 60, 80], index=1, label_visibility="collapsed")

    def _start():
        subprocess.Popen([sys.executable, "-W", "ignore", "-m", "bottomfinder.deepscan", str(n2)], cwd=str(ROOT),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        DS._progress("시작", 0, 1)

    if c1.button("🔄 전체 스캔 실행 (약 1~2분)", type="primary", width="stretch", disabled=_scan_running() or not is_admin(),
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
    st.markdown("#### ✅ 검증 조건 통과 — 바닥 신호")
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
    with st.expander(f"🗑 최근에 빠진 종목 {len(tr)}개 — 눌러서 되살리기", expanded=not has_items):
        st.caption("관심종목에서 빠진 종목을 최근 순서로 보관해 둬요. 실수로 빠졌다면 여기서 다시 넣을 수 있어요.")
        names = " · ".join(f"{d.get('name') or d['ticker']}" for d in tr[:20])
        st.markdown(f"<div class='small'>{__import__('html').escape(names)}{' …' if len(tr) > 20 else ''}</div>", unsafe_allow_html=True)
        c1, c2 = st.columns([1, 2])
        if c1.button(f"↩️ {len(tr)}개 모두 되살리기", type="primary", key="trash_all"):
            back = {d["ticker"].upper(): d for d in tr}
            ok = W._mutate(lambda cur: cur + [{k: v for k, v in d.items() if k != "removed"} for t, d in back.items()  # noqa: SLF001
                                              if t not in {x["ticker"].upper() for x in cur}])
            if ok:
                st.toast(f"⭐ {len(tr)}개 종목을 되살렸어요")
                st.rerun()
        pick = c2.multiselect("골라서 되살리기", [d["ticker"] for d in tr], key="trash_pick", label_visibility="collapsed",
                              placeholder="골라서 되살리기", format_func=lambda t: next((d.get("name") or t for d in tr if d["ticker"] == t), t))
        if pick and st.button("↩️ 고른 종목 되살리기", key="trash_some"):
            for t in pick:
                d = next(d for d in tr if d["ticker"] == t)
                W.add(t, d.get("name", ""))
            st.rerun()


def page_live():
    st.markdown("## ⭐ 관심종목 · 실시간 모니터")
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

    tabs = st.tabs(["🔔 가격 알림 · 편집", "📜 알림 기록"] + (["⚙️ 백그라운드 모니터"] if local else []))
    t1, t2 = tabs[0], tabs[1]
    t3 = tabs[2] if local else None
    with t1:
        st.caption("매수 희망가(이하로 내려오면) · 목표가(이상 올라가면)를 적어 두면 그 가격에 닿을 때 알려 드려요. "
                   "'삭제'를 체크하고 저장하면 관심종목에서 빠집니다.")
        ed = pd.DataFrame([{"티커": d["ticker"], "이름": d.get("name", ""), "매수 희망가 ↓": d.get("alert_below"),
                            "목표가 ↑": d.get("alert_above"), "삭제": False} for d in items])
        new = st.data_editor(ed, hide_index=True, width="stretch", disabled=["티커", "이름"], key="watch_edit",
                             column_config={"매수 희망가 ↓": st.column_config.NumberColumn(format="%.4f", min_value=0),
                                            "목표가 ↑": st.column_config.NumberColumn(format="%.4f", min_value=0),
                                            "삭제": st.column_config.CheckboxColumn()})
        if st.button("💾 저장", type="primary"):
            dels, ch = set(), {}
            for (_, r), d in zip(new.iterrows(), items):
                if r["삭제"]:
                    dels.add(d["ticker"])
                    continue
                ch[d["ticker"]] = {"alert_below": None if pd.isna(r["매수 희망가 ↓"]) else float(r["매수 희망가 ↓"]),
                                   "alert_above": None if pd.isna(r["목표가 ↑"]) else float(r["목표가 ↑"])}
            if W.update(ch, dels):   # 저장된 최신 목록 기준으로 고친다 (그 사이 다른 기기에서 추가한 종목은 지켜짐)
                st.toast("저장했습니다")
            st.rerun()
    with t2:
        log = ROOT / "signals_log.csv"
        if log.exists():
            st.dataframe(pd.read_csv(log, encoding="utf-8-sig").iloc[::-1].head(100), hide_index=True, width="stretch")
        else:
            st.write("아직 알림이 없습니다.")
    if t3 is None:
        return
    with t3:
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
    st.markdown("## 🌡️ 시장 분위기 · 심리")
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
    _mx = st.expander("📈 자세한 지표 — 유동성 · 신용 · 금리차 (전문가용)")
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
        c3.plotly_chart(gauge(100 - js["fear_and_greed"]["score"], f"CNN 공포 (원지수 {js['fear_and_greed']['score']:.0f})"), width="stretch")
    if not cfg.empty:
        c4.plotly_chart(gauge(100 - cfg.iloc[-1], f"크립토 공포 (원지수 {cfg.iloc[-1]:.0f})"), width="stretch")
    caps = us.extra.get("capitulation", [])
    if caps:
        st.error("🚨 공포가 갑자기 커졌어요 — 과거엔 바닥 근처에서 자주 나온 신호입니다. (" + " · ".join(caps) + ")")
    t2, t1, t3, t4, t5 = st.tabs(["🇰🇷 한국", "🇺🇸 미국", "일본", "중국", "홍콩"])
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
    tabs = st.tabs(["🌡️ 매크로 · 심리", "⏱️ 장중 선물 · 수급", "🏦 금리 · 자금 · 경기", "🌊 시장 체력 · 섹터 순환"], key="macro_tab", on_change="rerun")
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


PAGES = {"🏠 홈": _live(_view("home"), 60), "종목 분석": page_analyze, "📉 차트": page_chart, "⚡ 단타": _view("daytrade"), "📡 실시간 뉴스": _view("newsroom"), "⭐ 관심종목": page_live, "📊 성적표": _view("scorecard"), 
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

NAV_LABELS = {"🏠 홈": "홈", "종목 분석": "종목 분석", "📉 차트": "차트", "⚡ 단타": "단타", "📡 실시간 뉴스": "실시간 뉴스 · 속보", "⭐ 관심종목": "관심종목 · 실시간", "📊 성적표": "신호 성적표",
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
    js, cf = D.cnn_fear_greed(), D.crypto_fear_greed()
    return (float(js["fear_and_greed"]["score"]) if js and "fear_and_greed" in js else None,
            float(cf.iloc[-1]) if not cf.empty else None)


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
    if st.session_state["live"]:
        a1, a2 = st.columns(2)
        st.session_state.setdefault("live_px_sec", 10)
        st.session_state.setdefault("live_calc_min", 3)
        a1.selectbox("시세", [5, 10, 30, 60], key="live_px_sec", format_func=lambda s: f"{s}초마다")
        a2.selectbox("점수", [1, 3, 5, 10], key="live_calc_min", format_func=lambda m: f"{m}분마다")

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
        for nm, v in (("CNN 공포·탐욕", cnn), ("크립토 공포·탐욕", cfg)):
            if v is None:
                continue
            col = fng_color(v)
            fg_html += (f"<div class='sb-fg'><div class='l'><span>{nm}</span><span style='color:{col}'>{v:.0f}</span></div>"
                        f"<div class='sb-track'><div style='width:{v:.0f}%;background:{col}'></div></div></div>")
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
/* 휴대폰 (폭 768px 이하) */
.st-key-mnav {display: none;}
@media (max-width: 768px) {
  .block-container {padding: 3.2rem .7rem 5.5rem .7rem !important;}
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
      + 'button:active,[role="radio"]:active,label:active{transform:scale(.98)}';
    document.head.appendChild(css);
    const bar = document.createElement('div');
    bar.id = 'bf-bar';
    document.body.appendChild(bar);
    let on = false, seen = false, t0 = 0, nav = false, timer = null, shown = false, showT = null;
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
      if (nav) {
        nav = false;
        const m = document.querySelector('[data-testid="stMain"]');
        if (m) m.scrollTo({top: 0}); window.scrollTo(0, 0);
        const app = document.querySelector('.stApp');
        if (app) { app.classList.remove('bf-in'); void app.offsetWidth; app.classList.add('bf-in'); }
      }
    };
    const start = (isNav) => {
      nav = nav || isNav; t0 = Date.now(); seen = false;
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
        else if (seen || Date.now() - t0 > 1500) done();   // 다시 그리기가 끝났거나, 다시 그리지 않는 클릭이면 멈춤
        if (Date.now() - t0 > 60000) done();
      }, 120);
    };
    document.addEventListener('click', e => {
      const t = e.target.closest('button, [role="radio"], label, [role="option"], a[href^="?"]');
      if (!t || t.closest('[role="tablist"], summary, [data-testid="stExpander"] > details > summary, #bf-bar')) return;
      if (t.closest('[data-testid="stSidebar"]') && t.closest('label') && !t.closest('[role="radiogroup"]')) return;   // 토글·체크박스 글자
      const more = t.closest('.st-key-mnav button');
      if (more && more.innerText.trim() === '더보기') { const ex = doc.querySelector('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button, button[aria-label="Expand sidebar"]'); if (ex) setTimeout(() => ex.click(), 0); }
      const isNav = !!t.closest('[data-testid="stSidebar"] [role="radiogroup"], .st-key-mnav, a[href^="?home"]');
      start(isNav);
    }, true);
    document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target && e.target.tagName === 'INPUT') start(false); }, true);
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
                                                    "🔥 바닥권 종목": "바닥권", "📊 성적표": "성적표",
                                                    "📅 일정": "일정", "⚙️ 설정": "설정", "더보기": "더보기"}[k])


auth_gate()
try:   # 차트 설정 등 브라우저에만 있던 설정을 서버(내 설정)와 맞춘다 → '기기 연결'한 기기끼리 같은 차트 설정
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
    for _k in ("live_px_sec", "live_calc_min"):
        if _s.get(_k):
            st.session_state[_k] = _s[_k]

_back = UI.history_channel(st.session_state.get("page", ""))   # 휴대폰 뒤로가기 = 이전 메뉴
if _back and _back in PAGES and _back != st.session_state.get("page"):
    st.session_state["page"] = _back
    st.rerun()

if "_apply_live" in st.session_state:   # 설정 화면에서 저장한 실시간 주기를 사이드바를 그리기 전에 반영
    st.session_state["live_px_sec"], st.session_state["live_calc_min"] = st.session_state.pop("_apply_live")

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

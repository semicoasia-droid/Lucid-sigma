"""Lucid-sigma — Streamlit 대시보드.

실행:  run.bat  (또는  .venv\\Scripts\\streamlit run app.py)
"""
from __future__ import annotations

import json
from pathlib import Path

import subprocess
import sys
import time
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

# --- Plotly 다크 템플릿 (TradingView 톤) ---
_tpl = go.layout.Template(pio.templates["plotly_dark"])
_tpl.layout.update(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#131722", font=dict(family="Pretendard, sans-serif", color="#B2B5BE", size=12),
                   xaxis=dict(gridcolor="#1E2230", zerolinecolor="#2A2E39", linecolor="#2A2E39"),
                   yaxis=dict(gridcolor="#1E2230", zerolinecolor="#2A2E39", linecolor="#2A2E39"),
                   hoverlabel=dict(bgcolor="#1E222D", bordercolor="#363A45", font=dict(color="#D1D4DC")),
                   legend=dict(bgcolor="rgba(0,0,0,0)"))
pio.templates["hg"] = _tpl
pio.templates.default = "hg"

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


def render_tv_chart(a: S.Analysis, key: str = "an", height: int = 720):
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
    html = TV.build(px, bf, tf, a.plan, key=a.ticker, tf_name=tfsel, intraday=intraday, bars_per_day=CD.bars_per_day(px, tfsel),
                    currency=cur, events=chart_events(a.ticker) if not intraday or tfsel in ("1시간", "2시간", "3시간", "4시간") else [],
                    default_days=TF_DEFAULT_DAYS.get(tfsel), height=height)
    components.html(html, height=height + 4)
    st.markdown(f"<div class='small' style='margin-top:-6px'>▲B 바닥 신호 · ▼T 고점 신호 · ●E 실적 ●D 배당락 ●S 분할 · "
                f"켠 지표·패널은 이 기기에 저장됩니다{note}</div>", unsafe_allow_html=True)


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
                "region": SR._REGION.get(x["flag"], ""), "starred": W.has(x["symbol"])} for x in found]
    res = UI.search_box(key, results, q, placeholder, clear=st.session_state.get(ck, 0))
    newq = getattr(res, "query", None)
    if newq is not None and newq != q:
        st.session_state[qk] = newq
        st.rerun(scope="fragment")
    star = getattr(res, "star", None)
    if star:
        sym = star.split("|")[0]
        nm = next((r["name"] for r in results if r["symbol"] == sym), sym)
        on = W.toggle(sym, nm)
        st.toast(f"⭐ {nm} 관심종목 등록" if on else f"{nm} 관심종목 해제")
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


def page_analyze():
    symbol_search()  # 검색창은 한 줄 전체 폭 (오른쪽이 잘리지 않도록)
    raw = (st.session_state.get("ticker") or "").strip()
    if not raw:
        st.markdown("<div class='hero'><span class='sym'>무엇을 분석할까요?</span><br>"
                    "<span class='small'>위 검색창에 티커·한글 종목명·코드를 입력하고 목록에서 선택하세요. 아래는 빠른 선택입니다.</span></div>",
                    unsafe_allow_html=True)
        quick = [("NVDA", "엔비디아"), ("AAPL", "애플"), ("TSLA", "테슬라"), ("SMH", "반도체 ETF"), ("QQQ", "나스닥100"), ("SPY", "S&P500"),
                 ("005930.KS", "삼성전자"), ("000660.KS", "SK하이닉스"), ("BTC-USD", "비트코인"), ("ETH-USD", "이더리움"), ("SOL-USD", "솔라나"),
                 ("^KS11", "코스피")]
        cols = st.columns(6)
        for i, (t, nm) in enumerate(quick):
            if cols[i % 6].button(f"{nm}\n\n{t}", key=f"q_{t}", width="stretch"):
                st.session_state["ticker"] = t
                st.rerun()
        rec = US.get("recent", []) or []
        if rec:
            st.markdown("#### 🕘 최근 본 종목")
            cols = st.columns(min(6, len(rec)))
            for i, r in enumerate(rec[:6]):
                if cols[i].button(f"{(r.get('n') or r['t'])[:14]}\n\n{r['t']}", key=f"rc_{r['t']}", width="stretch"):
                    st.session_state["ticker"] = r["t"]
                    st.rerun()
        res = DS.load()
        if res:
            df = pd.DataFrame(res["rows"])
            d = df[df["total"].notna()].sort_values("total", ascending=False).head(6)
            if len(d):
                st.markdown(f"#### 🔥 지금 바닥권 상위 <span class='small'>(스캔 {res['time'][:16].replace('T', ' ')})</span>", unsafe_allow_html=True)
                cols = st.columns(6)
                for i, (_, r) in enumerate(d.iterrows()):
                    if cols[i].button(f"{(r['name'] or r['ticker'])[:14]}\n\n{r['ticker']} · {r['total']:.0f}점", key=f"qb_{r['ticker']}", width="stretch"):
                        st.session_state["ticker"] = r["ticker"]
                        st.rerun()
        return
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

    names = [f"{S.TITLES[k]}" for k in a.weights] + ["🔴 고점 신호", "🎯 매매 플랜", "🧪 시스템 백테스트", "📅 계절성", "📰 뉴스·공시", "🧾 실적·재무"]
    tabs = st.tabs(names)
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
        st.markdown("#### 🎯 분할 매도 목표가")
        if p["targets"]:
            st.dataframe(pd.DataFrame(p["targets"]).round(2), hide_index=True, width="stretch")
        else:
            st.write("현재가 위 의미 있는 저항 없음 (신고가 영역) → 추적 손절로 대응")
        st.markdown("**매도 원칙**: TOP 신호 시 보유분 50% 매도 · 수익 20% 이상부터 최고 종가 − ATR×3.5 추적 손절")
    st.info("매수 가격대 = 매물대(가격대별 거래량) 지지 · 볼린저 하단 · 52주 저가 · 적정가(PER 밴드) · 200주선 중 현재가 아래 4% 이상 간격의 3개")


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
    st.caption("S&P500 · 나스닥100 · 주요 ETF · 코스피200 · 코스닥150 · 코인20 — 약 900종목을 차트로 1차 선별한 뒤, "
               "상위 후보를 밸류·리비전·심리·수급·온체인·매크로까지 종합 분석합니다.")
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
        c3.markdown(f"<div class='small' style='padding-top:10px'>마지막 스캔 {res['time'].replace('T', ' ')} · {res['n_screened']}종목 · "
                    f"{res['elapsed']}초 · 매크로 {res['regime']} ×{res['multiplier']:.2f}</div>", unsafe_allow_html=True)

    @st.fragment(run_every=3)
    def prog():
        p = DS.progress()
        if _scan_running():
            st.progress(min(1.0, p["done"] / max(p["total"], 1)), text=f"⏳ {p['stage']} {p['done']}/{p['total']} {p.get('msg', '')}")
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
    mk = st.segmented_control("시장", ["전체", "미국", "한국", "일본", "중국", "홍콩", "코인"], default="전체")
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
        on = W.toggle(t, next((c["name"] for c in cards if c["t"] == t), t))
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
        on = W.toggle(t, next((r.get("name") or t for r in trows if r["ticker"] == t), t))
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


@st.cache_data(ttl=4, show_spinner=False)
def live_quotes(tickers: tuple) -> dict:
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


def page_live():
    st.markdown("## ⭐ 관심종목 · 실시간 모니터")
    symbol_search("watch_search", mode="add",
                  placeholder="관심종목 추가 — 종목을 검색해서 클릭하면 바로 추가됩니다 (예: 테슬라, 005930, BTC)")
    items = W.load()
    if not items:
        st.markdown("<div class='hero'><span class='sym'>아직 관심종목이 없습니다</span><br>"
                    "<span class='small'>종목 분석 화면에서 종목 이름 아래의 <b>☆ 관심종목 등록</b>을 누르면 여기에 추가되고, "
                    "실시간 시세·점수·신호를 감시합니다.</span></div>", unsafe_allow_html=True)
        cols = st.columns(6)
        for i, (t, nm) in enumerate([("BTC-USD", "비트코인"), ("NVDA", "엔비디아"), ("005930.KS", "삼성전자"),
                                      ("AAPL", "애플"), ("ETH-USD", "이더리움"), ("000660.KS", "SK하이닉스")]):
            if cols[i].button(f"☆ {nm}", key=f"seed_{t}", width="stretch"):
                W.add(t, nm)
                st.rerun()
        return

    tickers = tuple(d["ticker"] for d in items)
    mon = _monitor_running()
    st.markdown(f"<div class='small'>{len(tickers)}종목 감시 중 · 백그라운드 알림(윈도우 팝업·텔레그램): "
                f"{'<b style=\"color:#00E676\">monitor.bat 실행 중</b>' if mon else '<b style=\"color:#FF9100\">꺼짐</b> — 창을 닫아도 알림을 받으려면 monitor.bat 을 실행하세요'}"
                f"</div>", unsafe_allow_html=True)

    @st.fragment(run_every=price_every())
    def board():
        # 점수: 저장된 값으로 즉시 표시, 오래된 것은 백그라운드에서 다시 계산 (화면을 막지 않음)
        sc, pending = WS.get(list(tickers), max_age_sec=recalc_every())
        quotes = live_quotes(tickers) if live_on() else {}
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

    t1, t2, t3 = st.tabs(["🔔 가격 알림 · 편집", "📜 알림 기록", "⚙️ 백그라운드 모니터"])
    with t1:
        st.caption("매수 희망가(이하로 내려오면) · 목표가(이상 올라가면)를 적으면 monitor.bat 이 윈도우 팝업·텔레그램으로 알려줍니다. "
                   "'삭제'를 체크하고 저장하면 관심종목에서 빠집니다.")
        ed = pd.DataFrame([{"티커": d["ticker"], "이름": d.get("name", ""), "매수 희망가 ↓": d.get("alert_below"),
                            "목표가 ↑": d.get("alert_above"), "삭제": False} for d in items])
        new = st.data_editor(ed, hide_index=True, width="stretch", disabled=["티커", "이름"], key="watch_edit",
                             column_config={"매수 희망가 ↓": st.column_config.NumberColumn(format="%.4f", min_value=0),
                                            "목표가 ↑": st.column_config.NumberColumn(format="%.4f", min_value=0),
                                            "삭제": st.column_config.CheckboxColumn()})
        if st.button("💾 저장", type="primary"):
            keep = []
            for (_, r), d in zip(new.iterrows(), items):
                if r["삭제"]:
                    continue
                d["alert_below"] = None if pd.isna(r["매수 희망가 ↓"]) else float(r["매수 희망가 ↓"])
                d["alert_above"] = None if pd.isna(r["목표가 ↑"]) else float(r["목표가 ↑"])
                keep.append(d)
            W.save(keep)
            st.toast("저장했습니다")
            st.rerun()
    with t2:
        log = ROOT / "signals_log.csv"
        if log.exists():
            st.dataframe(pd.read_csv(log, encoding="utf-8-sig").iloc[::-1].head(100), hide_index=True, width="stretch")
        else:
            st.write("아직 알림이 없습니다.")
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

def page_market():
    st.markdown("## 🌡️ 매크로 레짐 · 시장 심리")
    with st.spinner("FRED·CNN·CBOE·네이버 지표 수집 중…"):
        reg = cached_regime()
        us, kr = cached_us_sent(), cached_kr_sent()
        cfg = D.crypto_fear_greed()
    st.markdown(f"### 매크로 레짐: <span class='badge' style='color:{reg.color};border-color:{reg.color}'>{reg.label} · 바닥 점수 ×{reg.multiplier:.2f}</span>",
                unsafe_allow_html=True)
    for r_ in reg.reasons:
        st.markdown(f"- {r_}")
    g1, g2, g3 = st.columns(3)
    if reg.net_liq is not None:
        g1.plotly_chart(line(reg.net_liq.iloc[-260:], f"연준 순유동성 ($B) · 13주 {(reg.liq_chg_13w or 0) * 100:+.1f}%", color="#00C853"), width="stretch")
    if reg.hy is not None:
        g2.plotly_chart(line(reg.hy.iloc[-750:], f"하이일드 스프레드 (%p) · 20일 {(reg.hy_chg_20d or 0):+.2f}", color="#AB47BC"), width="stretch")
    if reg.curve is not None:
        g3.plotly_chart(line(reg.curve.iloc[-1500:], "장단기 금리차 10Y-2Y", [(0, "#FF1744")], color="#26A69A"), width="stretch")
    st.caption("순유동성 = 연준 총자산(WALCL) − 재무부 TGA − 역레포(RRP). 유동성 감소·신용스프레드 급등 시 바닥 점수에 페널티, 개선 시 가산.")

    asia = {m: cached_asia_sent(m) for m in ("jp", "cn", "hk")}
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
        st.error("🚨 파생시장 항복 신호: " + " · ".join(caps))
    t1, t2, t3, t4, t5 = st.tabs(["🇺🇸 미국", "🇰🇷 한국", "일본", "중국", "홍콩"])
    for tab, m in zip((t3, t4, t5), ("jp", "cn", "hk")):
        with tab:
            idx, idx_name, fx_tk, fx_name, _ = S.ASIA_INDEX[m]
            block_table(asia[m])
            a1, a2 = st.columns(2)
            h = D.history(idx, period="2y")
            if not h.empty:
                fig = go.Figure([go.Scatter(x=h.index, y=h["close"], name=idx_name, line=dict(color="#42A5F5", width=2)),
                                 go.Scatter(x=h.index, y=h["close"].rolling(200).mean(), name="200일선", line=dict(color="#AB47BC", width=1))])
                fig.update_layout(height=280, margin=dict(l=10, r=10, t=35, b=10), title=f"{idx_name} (2년)", legend=dict(orientation="h"))
                a1.plotly_chart(fig, width="stretch", key=f"mk_idx_{m}")
            fx = D.history(fx_tk, period="2y")
            if not fx.empty:
                a2.plotly_chart(line(fx["close"], f"{fx_name} (2년)", color="#FF9800"), width="stretch", key=f"mk_fx_{m}")
            sub = {"jp": [("토픽스", "^TPX"), ("닛케이225", "^N225"), ("엔/달러", "JPY=X")],
                   "cn": [("상해종합", "000001.SS"), ("심천성분", "399001.SZ"), ("CSI300", "000300.SS"), ("위안/달러", "CNY=X")],
                   "hk": [("항셍", "^HSI"), ("항셍테크", "HSTECH.HK"), ("홍콩달러", "HKD=X")]}[m]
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
            g1.plotly_chart(line(us.extra["vix9d_ratio"].iloc[-500:], "VIX9D/VIX", [(1, "#FF1744")]), width="stretch")
        if "pcr" in us.extra:
            g2.plotly_chart(line(us.extra["pcr"], "CBOE 풋/콜 (5일)", [(1.1, "#FF1744")], color="#AB47BC"), width="stretch")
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
    macro = {"VIX": "^VIX", "VIX9D": "^VIX9D", "달러인덱스": "DX-Y.NYB", "미 10년물": "^TNX", "금": "GC=F", "WTI": "CL=F",
             "원/달러": "KRW=X", "S&P500": "^GSPC", "나스닥": "^IXIC", "KOSPI": "^KS11", "KOSDAQ": "^KQ11", "비트코인": "BTC-USD",
             "반도체 SOXX": "SOXX", "구리": "HG=F", "엔/달러": "JPY=X", "미 2년물": "^IRX", "러셀2000": "^RUT", "이더리움": "ETH-USD",
             "닛케이225": "^N225", "상해종합": "000001.SS", "항셍": "^HSI", "심천성분": "399001.SZ", "위안/달러": "CNY=X", "토픽스": "^TPX"}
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


def auth_gate():
    """로그인 없이 바로 사용. Supabase 가 설정돼 있으면 거기에, 아니면 파일에 저장."""
    W.set_user(SITE_USER if _SB.get("url") and _SB.get("key") else None)


def _view(mod_name: str, *args):
    """추가 화면 모듈을 불러와 그린다. 모듈이 없거나 오류가 나도 앱 전체가 멈추지 않게."""
    def run():
        import importlib
        try:
            mod = importlib.import_module(f"bottomfinder.views.{mod_name}")
        except Exception as e:  # noqa: BLE001
            st.error(f"이 화면을 불러오지 못했습니다: {e}")
            return
        mod.render(*args)
    return run


def page_market_all():
    """매크로 한 곳에서: 레짐·심리 / 금리 확률·증시 자금·경기·청산·상대강도 / 시장 체력."""
    tabs = st.tabs(["🌡️ 매크로 · 심리", "🏦 금리 · 자금 · 경기", "🌊 시장 체력 · 섹터 순환"], key="macro_tab", on_change="rerun")
    for tab, fn in zip(tabs, (page_market, _view("pro_indicators"), _view("breadth"))):
        if getattr(tab, "open", True) is False:   # 선택된 탭만 계산해서 빠르게
            continue
        with tab:
            fn()


PAGES = {"🏠 홈": _view("home"), "종목 분석": page_analyze, "⚡ 단타": _view("daytrade"), "📡 실시간 뉴스": _view("newsroom"), "⭐ 관심종목": page_live, "🔔 알림 센터": lambda: V_AL.render(True),
         "🏆 시가총액": _view("mcap", live_quotes), "🚀 모멘텀": _view("momentum_view", True), "🔥 바닥권 종목": page_bottoms,
         "⚖️ 종목 비교": lambda: V_CMP.render(cached_analyze), "📅 일정": V_CAL.render,
         "매크로·심리": page_market_all, "스마트머니": _view("smartmoney"), "⚙️ 설정": lambda: V_SET.render(list(PAGES), NAV_LABELS)}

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

NAV_LABELS = {"🏠 홈": "🏠  홈", "종목 분석": "📈  종목 분석", "⚡ 단타": "⚡  단타 · 실시간", "📡 실시간 뉴스": "📡  실시간 뉴스 · 속보", "⭐ 관심종목": "⭐  관심종목 · 실시간",
              "🔔 알림 센터": "🔔  알림 센터", "🏆 시가총액": "🏆  시가총액 · 히트맵", "🚀 모멘텀": "🚀  성장주 매수 타이밍",
              "🔥 바닥권 종목": "🔥  바닥권 종목", "⚖️ 종목 비교": "⚖️  종목 비교",
              "📅 일정": "📅  경제 · 실적 일정", "매크로·심리": "🌐  매크로 · 금리 · 시장 체력", "스마트머니": "🧠  스마트머니", "⚙️ 설정": "⚙️  설정"}

LOGO_SVG = "<img src='data:image/png;base64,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' width='40' height='40' style='display:block;border-radius:50%' alt='Lucid-sigma'>"


@st.cache_data(ttl=25, show_spinner=False)
def sidebar_quotes():
    from concurrent.futures import ThreadPoolExecutor
    items = (("S&P 500", "^GSPC"), ("NASDAQ", "^IXIC"), ("KOSPI", "^KS11"), ("NIKKEI", "^N225"), ("상해종합", "000001.SS"),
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
[data-testid="stSidebar"] [data-testid="stRadioOption"] p {font-size: 14.5px; font-weight: 600; color: #A9AEC0; margin: 0;}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover {background: #161B27;}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] {
     background: linear-gradient(90deg, rgba(41,98,255,.24), rgba(41,98,255,.04)); border-color: rgba(41,98,255,.45);
     box-shadow: inset 3px 0 0 #2962FF;}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p {color: #FFFFFF;}
[data-testid="stSidebar"] [data-testid="stRadio"] [data-testid="stWidgetLabel"] {display:none;}
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-testid="stWidgetLabel"] p {font-size: 11.5px; color:#8C92A6;}
/* 카드 */
.sb-card {background:#121722; border:1px solid #1E2433; border-radius: 12px; padding: 10px 12px; margin-bottom: 8px;}
.sb-q {display:flex; justify-content:space-between; align-items:center; padding: 4px 0; font-size: 12.5px; border-bottom: 1px dashed #1B2030;}
.sb-q:last-child {border-bottom: none;}
.sb-q .n {color:#8C92A6; font-weight:600;} .sb-q .v {color:#D9DCE5; font-weight:700; font-variant-numeric: tabular-nums;}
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
                    f"<span class='small' style='margin-left:auto'>×{reg.multiplier:.2f}</span></div>"
                    f"<div class='small' style='margin:2px 0 6px 17px'>매크로 레짐 · 바닥 점수 배수</div>{fg_html}</div>",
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
    comp = {"미국": [("차트", 30), ("밸류", 25), ("심리", 20), ("대가", 25)], "한국": [("차트", 30), ("밸류", 25), ("심리", 15), ("수급", 30)],
            "일본·중국·홍콩": [("차트", 35), ("밸류", 35), ("심리", 30)],
            "코인": [("차트", 30), ("온체인", 25), ("선물", 25), ("심리", 20)]}
    html = ""
    for mk, parts in comp.items():
        bars = "".join(f"<div title='{n} {w}%' style='width:{w}%;background:{seg[n]}'></div>" for n, w in parts)
        lbl = " · ".join(f"{n}{w}" for n, w in parts)
        html += f"<div class='sb-wl'>{mk} <span style='font-weight:500;color:#5D6378'>{lbl}</span></div><div class='sb-w'>{bars}</div>"
    st.markdown(f"<div class='sb-sec'>바닥 점수 구성</div><div class='sb-card'>{html}"
                f"<div class='small' style='margin-top:6px'>× 매크로 레짐 0.70 ~ 1.10</div></div>", unsafe_allow_html=True)

    st.markdown("<div class='sb-sec'>등급</div><div class='sb-leg'>"
                "<span><i style='background:#FF1744'></i>85+ 극단</span><span><i style='background:#00C853'></i>70+ 근접</span>"
                "<span><i style='background:#64DD17'></i>60+ 구간</span><span><i style='background:#FFD600'></i>40+ 관찰</span></div>"
                "<div class='sb-foot'>공개 데이터를 규칙대로 점수화한 참고 도구입니다. 미래 수익을 보장하지 않으며, "
                "투자 판단과 책임은 본인에게 있습니다.</div>", unsafe_allow_html=True)
    return page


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
  .st-key-mnav {display: block; position: fixed; left: 0; right: 0; bottom: 0; z-index: 999990; background: rgba(14,17,23,.96);
      backdrop-filter: blur(8px); border-top: 1px solid #23283A; padding: 6px 6px calc(6px + env(safe-area-inset-bottom)) 6px;}
  .st-key-mnav [data-testid="stButtonGroup"] [role="radiogroup"] {justify-content: flex-start;}
  .st-key-mnav button p {font-size: 12px !important;}
}
</style>"""

# 단축키 + 설치형 웹앱(PWA) 연결 — 부모 문서에 한 번만 설치
APP_JS = """<script>
(function () {
  const doc = window.parent.document, head = doc.head;
  if (!doc.__bfApp) {
    doc.__bfApp = true;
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
})();
</script>"""

MOBILE_NAV = ["🏠 홈", "종목 분석", "⚡ 단타", "📡 실시간 뉴스", "⭐ 관심종목", "🏆 시가총액", "🚀 모멘텀", "⚙️ 설정"]


def mobile_nav():
    """휴대폰에서만 보이는 아래쪽 메뉴 (PC 에서는 숨김)."""
    def _go():
        v = st.session_state.get("mnav_pick")
        if v:
            st.session_state["page"] = v
    cur = st.session_state.get("page")
    st.session_state["mnav_pick"] = cur if cur in MOBILE_NAV else None   # 사이드바로 이동해도 아래 메뉴 표시가 따라가게
    with st.container(key="mnav"):
        st.segmented_control("메뉴", MOBILE_NAV, key="mnav_pick", on_change=_go, label_visibility="collapsed",
                             format_func=lambda k: {"🏠 홈": "🏠 홈", "종목 분석": "📈 분석", "⚡ 단타": "⚡ 단타", "📡 실시간 뉴스": "📡 뉴스", "⭐ 관심종목": "⭐ 관심", "🏆 시가총액": "🏆 시총", "🚀 모멘텀": "🚀 모멘텀",
                                                    "🔔 알림 센터": "🔔 알림", "🔥 바닥권 종목": "🔥 바닥권", 
                                                    "📅 일정": "📅 일정", "⚙️ 설정": "⚙️ 설정"}[k])


auth_gate()
if not st.session_state.get("_prefs_loaded"):   # 계정별 설정 (시작 화면 · 실시간 주기)
    st.session_state["_prefs_loaded"] = True
    _s = US.get("settings", {}) or {}
    if _s.get("start_page") in PAGES and not st.session_state.get("ticker"):
        st.session_state["page"] = _s["start_page"]
    for _k in ("live_px_sec", "live_calc_min"):
        if _s.get(_k):
            st.session_state[_k] = _s[_k]

st.markdown(MOBILE_CSS, unsafe_allow_html=True)
with st.sidebar:
    page = render_sidebar()
    components.html(DRAG_SCROLL_JS + APP_JS, height=0)

mobile_nav()
PAGES[page]()

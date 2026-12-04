"""📊 전문가 지표 — 금리 확률(FedWatch) · 한국 증시 자금 · 심리/경기 · 코인 청산 · 상대강도 상위.

각 지표는 '큰 숫자 + 한 줄 해석 + 작은 차트 + 출처·기준 시각' 으로만 보여 준다.
데이터는 bottomfinder/pro_data.py (출처별 캐시 + 병렬 수집). 한 구역이 실패해도 나머지는 그대로 그린다.
"""
from __future__ import annotations

import html
import math
from datetime import datetime, timedelta, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .. import common as C
from .. import pro_data as P
from .. import ui as UI
from .. import watchlist as W

UP, DOWN = C.UP, C.DOWN
BG, BG2, BORDER, TEXT, MUTED = "#131722", "#0E1117", "#23283A", "#D1D4DC", "#8B90A0"
HOLD, AMBER = "#78909C", "#FFB74D"
KST = timezone(timedelta(hours=9))

_CSS = f"""
<style>
.pi-head {{display:flex; flex-wrap:wrap; align-items:baseline; gap:6px 12px; margin:0 0 6px 0;}}
.pi-head h2 {{margin:0; font-size:26px; font-weight:800; letter-spacing:-.02em; color:#fff;}}
.pi-head .s {{color:{MUTED}; font-size:13px;}}
.pi-grid {{display:grid; grid-template-columns:repeat(6, minmax(0,1fr)); gap:10px; margin:4px 0 12px 0;}}
.pi-grid.g4 {{grid-template-columns:repeat(4, minmax(0,1fr));}}
.pi-grid.g3 {{grid-template-columns:repeat(3, minmax(0,1fr));}}
.pi-card {{background:{BG}; border:1px solid {BORDER}; border-radius:12px; padding:12px 14px; min-width:0;}}
.pi-card .l {{font-size:12px; color:{MUTED}; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.pi-card .v {{font-size:25px; font-weight:800; line-height:1.15; margin:4px 0 2px 0; font-variant-numeric:tabular-nums;
             white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.pi-card .sub {{font-size:11.5px; color:{MUTED}; line-height:1.5;}}
.pi-card .tag {{display:inline-block; font-size:10.5px; font-weight:800; padding:1px 6px; border-radius:6px; margin-right:4px;
               background:#1A1F2C; border:1px solid {BORDER};}}
.pi-int {{font-size:13.5px; color:{TEXT}; background:{BG2}; border-left:3px solid #2962FF; border-radius:6px;
          padding:8px 12px; margin:2px 0 8px 0; line-height:1.55;}}
.pi-src {{font-size:11.5px; color:{MUTED}; margin:2px 0 10px 0; line-height:1.6;}}
.pi-src b {{color:{TEXT};}}
.pi-badge {{display:inline-block; font-size:10.5px; font-weight:800; padding:2px 7px; border-radius:6px; white-space:nowrap;
           background:#1A1F2C; color:{MUTED}; border:1px solid {BORDER};}}
.pi-badge.live {{color:#00E676; border-color:#1d4d33; background:#0f2119;}}
.pi-badge.close {{color:#90CAF9; border-color:#24405e; background:#111b28;}}
.pi-badge.delay {{color:#FFB74D; border-color:#5a4220; background:#211a10;}}
.pi-note {{font-size:12.5px; color:{MUTED}; padding:12px 14px; border:1px dashed {BORDER}; border-radius:10px; background:{BG2};
          margin:4px 0 10px 0;}}
.pi-note b {{color:{TEXT};}}
.pi-sec {{font-size:13px; font-weight:800; color:{MUTED}; letter-spacing:.06em; margin:14px 0 6px 0;}}
.pi-fs {{display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:6px;}}
.pi-fs div {{font-size:12px; padding:6px 8px; border-radius:8px; background:{BG2}; border:1px solid {BORDER}; color:{TEXT};}}
@media (max-width:1100px) {{ .pi-grid {{grid-template-columns:repeat(3, minmax(0,1fr));}}
                             .pi-grid.g4 {{grid-template-columns:repeat(2, minmax(0,1fr));}} }}
@media (max-width:640px) {{
  .pi-grid, .pi-grid.g4, .pi-grid.g3 {{grid-template-columns:repeat(2, minmax(0,1fr)); gap:8px;}}
  .pi-card {{padding:10px 11px;}}
  .pi-card .v {{font-size:20px;}}
  .pi-head h2 {{font-size:21px;}}
  .pi-fs {{grid-template-columns:1fr;}}
}}
</style>
"""

_PLOT_CFG = {"displayModeBar": False, "scrollZoom": False}


# ---------------------------------------------------------------------------
# 형식 도우미
# ---------------------------------------------------------------------------

def _ok(x) -> bool:
    return x is not None and not (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))


def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


def jo(v) -> str:
    """원 → '91.7조' / '2,410억'."""
    if not _ok(v):
        return "-"
    a = abs(v)
    s = "-" if v < 0 else ""
    if a >= 1e12:
        return f"{s}{a / 1e12:,.1f}조"
    if a >= 1e8:
        return f"{s}{a / 1e8:,.0f}억"
    return f"{s}{a:,.0f}원"


def usd(v) -> str:
    if not _ok(v):
        return "-"
    a = abs(v)
    if a >= 1e9:
        return f"${v / 1e9:,.2f}B"
    if a >= 1e6:
        return f"${v / 1e6:,.1f}M"
    if a >= 1e3:
        return f"${v / 1e3:,.0f}K"
    return f"${v:,.0f}"


def pct(v, d: int = 1, sign: bool = True) -> str:
    if not _ok(v):
        return "-"
    return f"{v:+.{d}f}%" if sign else f"{v:.{d}f}%"


def _d(x) -> str:
    try:
        return pd.Timestamp(x).strftime("%Y-%m-%d")
    except Exception:  # noqa: BLE001
        return "-"


def card(label: str, value: str, sub: str = "", color: str = "#E6E8EE") -> str:
    return (f"<div class='pi-card'><div class='l'>{label}</div><div class='v' style='color:{color}'>{value}</div>"
            f"<div class='sub'>{sub}</div></div>")


def grid(cards: list[str], cls: str = ""):
    st.markdown(f"<div class='pi-grid {cls}'>{''.join(cards)}</div>", unsafe_allow_html=True)


def interp(text: str):
    st.markdown(f"<div class='pi-int'>💡 {esc(text)}</div>", unsafe_allow_html=True)


def src(text: str, kind: str = "close", label: str = "종가 기준"):
    st.markdown(f"<div class='pi-src'><span class='pi-badge {kind}'>{esc(label)}</span> &nbsp;{esc(text)}</div>",
                unsafe_allow_html=True)


def note(html_text: str):
    st.markdown(f"<div class='pi-note'>{html_text}</div>", unsafe_allow_html=True)


def nodata(what: str, why: str = ""):
    note(f"<b>데이터 없음</b> — {esc(what)}" + (f"<br>{esc(why)}" if why else ""))


def _layout(fig: go.Figure, height: int, legend: bool = False, **kw) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=4, r=8, t=8, b=4), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT, size=12), showlegend=legend,
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(size=11, color=MUTED),
                                  bgcolor="rgba(0,0,0,0)"),
                      hoverlabel=dict(bgcolor=BG, bordercolor=BORDER, font=dict(color=TEXT)),
                      hovermode=kw.pop("hovermode", "x unified"), **kw)
    fig.update_xaxes(gridcolor=BORDER, zerolinecolor="#3A4050", tickfont=dict(color=MUTED, size=11))
    fig.update_yaxes(gridcolor=BORDER, zerolinecolor="#3A4050", tickfont=dict(color=MUTED, size=11), automargin=True)
    return fig


def show(fig: go.Figure, key: str):
    st.plotly_chart(fig, width="stretch", config=_PLOT_CFG, key=key)


def _wl() -> set:
    try:
        return {t.upper() for t in W.tickers()}
    except Exception:  # noqa: BLE001
        return set()


# ---------------------------------------------------------------------------
# 0. 상단 KPI
# ---------------------------------------------------------------------------

def _kpis(data: dict):
    cards = []
    fed = data.get("fed") or {}
    ms = fed.get("meetings") or []
    if ms:
        m = ms[0]
        col = DOWN if m["cut"] >= 50 else UP if m["hike"] >= 50 else TEXT
        cards.append(card(f"다음 FOMC 인하 확률 · {m['date']:%m/%d}", f"{m['cut']:.0f}%",
                          f"동결 {m['hold']:.0f}% · 인상 {m['hike']:.0f}%", col))
    else:
        cards.append(card("다음 FOMC 인하 확률", "–", "데이터 없음", MUTED))

    kr = data.get("kr") or {}
    if kr:
        col = UP if kr["level"] == "과열" else AMBER if kr["level"] == "주의" else TEXT
        cards.append(card("예탁금 대비 신용", f"{kr['ratio']:.1f}%", f"{kr['level']} · 1년 중 {kr['ratio_pct_rank']:.0f}% 위치", col))
    else:
        cards.append(card("예탁금 대비 신용", "–", "데이터 없음", MUTED))

    a = data.get("aaii") or {}
    if a:
        cards.append(card("AAII 강세−약세", f"{a['spread']:+.1f}%p", f"{a['level']} · 평균 {a['spread_avg']:+.1f}",
                          UP if a["spread"] > 0 else DOWN))
    else:
        cards.append(card("AAII 강세−약세", "–", "AAII 접속 제한 / 데이터 없음", MUTED))

    cg = data.get("cg") or {}
    if cg:
        col = UP if cg["trend"] == "상승" else DOWN if cg["trend"] == "하락" else TEXT
        arrow = "▲" if cg["trend"] == "상승" else "▼" if cg["trend"] == "하락" else "▶"
        cards.append(card("구리/금 비율 추세", f"{arrow} {cg['trend']}", f"3개월 {pct(cg['ratio_chg_3m'])} · {cg['level']}", col))
    else:
        cards.append(card("구리/금 비율 추세", "–", "데이터 없음", MUTED))

    mv = data.get("move") or {}
    if mv:
        col = UP if mv["move"] >= 100 else TEXT
        cards.append(card("MOVE (채권 변동성)", f"{mv['move']:.0f}", f"{mv['level']} · VIX {C.fmt(mv.get('vix'), 1)}", col))
    else:
        cards.append(card("MOVE (채권 변동성)", "–", "데이터 없음", MUTED))

    lq = data.get("liq_btc") or {}
    h24 = lq.get("h24") or {}
    if h24.get("long_pct") is not None:
        lp = h24["long_pct"]
        hrs = h24.get("covered_h") or 0
        win = "24h" if hrs >= 23.9 else f"최근 {hrs:.1f}h"
        cards.append(card(f"BTC 청산 롱/숏 · {win}", f"롱 {lp:.0f}%",
                          f"롱 {usd(h24['long'])} · 숏 {usd(h24['short'])}", DOWN if lp >= 60 else UP if lp <= 40 else TEXT))
    else:
        cards.append(card("BTC 청산 롱/숏", "–", "데이터 없음", MUTED))
    grid(cards)


# ---------------------------------------------------------------------------
# 1. 금리 확률 (FedWatch)
# ---------------------------------------------------------------------------

def fed_tab(data: dict):
    fed = data.get("fed")
    if not fed:
        nodata("연방기금 선물 시세(야후 ZQ*.CBT) 또는 FRED 목표금리를 받지 못했습니다.", "잠시 후 🔄 새로고침 해 주세요.")
        return
    lo, hi = fed["target"]
    ms = fed["meetings"]
    m0 = ms[0]
    today = datetime.now(KST).date()
    dday = (m0["date"] - today).days
    best = max((("인하", m0["cut"]), ("동결", m0["hold"]), ("인상", m0["hike"])), key=lambda x: x[1])
    tlo, thi, tp = m0["top"]
    grid([
        card("현재 기준금리 (목표 범위)", f"{lo:.2f}~{hi:.2f}%", f"실효금리 {fed['effr']:.2f}% ({_d(fed.get('effr_date'))})"),
        card(f"다음 회의 · {m0['date']:%Y-%m-%d}", f"D-{dday}" if dday > 0 else "오늘", "미 동부 14:00 발표 (한국 다음 날 04:00)"),
        card("가장 유력", f"{best[0]} {best[1]:.0f}%", f"→ {tlo:.2f}~{thi:.2f}% ({tp:.0f}%)",
             DOWN if best[0] == "인하" else UP if best[0] == "인상" else TEXT),
        card("시장 기대 변화 (이번 회의)", f"{m0['exp_change_bp']:+.0f}bp", "25bp = 1회 조정",
             DOWN if m0["exp_change_bp"] < -5 else UP if m0["exp_change_bp"] > 5 else TEXT),
    ], "g4")
    if best[0] == "동결":
        txt = f"시장은 {m0['date']:%m/%d} 회의에서 금리 동결을 {m0['hold']:.0f}% 확률로 예상합니다."
    else:
        txt = f"시장은 {m0['date']:%m/%d} 회의에서 금리 {best[0]}을 {best[1]:.0f}% 확률로 반영하고 있습니다."
    last = ms[-1]
    path_bp = (last["implied_mid"] - (lo + hi) / 2) * 100
    txt += f" {last['date']:%Y년 %m월}까지 누적 {path_bp:+.0f}bp " + ("인하" if path_bp < 0 else "인상") + " 기대."
    interp(txt)

    st.markdown("<div class='pi-sec'>회의별 확률 (현재 금리 대비)</div>", unsafe_allow_html=True)
    labels = [f"{m['date']:%y/%m/%d}" for m in ms]
    fig = go.Figure()
    for k, nm, colr in (("cut", "인하", DOWN), ("hold", "동결", HOLD), ("hike", "인상", UP)):
        vals = [m[k] for m in ms]
        fig.add_bar(y=labels, x=vals, name=nm, orientation="h", marker_color=colr,
                    text=[f"{v:.0f}%" if v >= 7 else "" for v in vals], textposition="inside",
                    insidetextanchor="middle", textfont=dict(color="#fff", size=12),
                    hovertemplate=f"{nm} %{{x:.1f}}%<extra></extra>")
    _layout(fig, 46 * len(ms) + 50, legend=True, barmode="stack", hovermode="closest")
    fig.update_yaxes(autorange="reversed", tickfont=dict(color=TEXT, size=12))
    fig.update_xaxes(range=[0, 100], ticksuffix="%")
    show(fig, "pi_fed_bars")

    rows = []
    for m in ms:
        t0, t1, p = m["top"]
        rows.append(f"<div><b>{m['date']:%m/%d}</b> · {t0:.2f}~{t1:.2f}% <span style='color:{MUTED}'>({p:.0f}%)</span></div>")
    st.markdown(f"<div class='pi-sec'>회의별 가장 유력한 목표 범위</div><div class='pi-fs'>{''.join(rows)}</div>",
                unsafe_allow_html=True)

    path = fed.get("path")
    if isinstance(path, pd.DataFrame) and not path.empty:
        st.markdown("<div class='pi-sec'>시장 내재 금리 경로 (월평균 실효금리)</div>", unsafe_allow_html=True)
        fig = go.Figure()
        fig.add_hrect(y0=lo, y1=hi, fillcolor="#2962FF", opacity=0.10, line_width=0)
        fig.add_scatter(x=path["month"], y=path["implied_rate"], mode="lines+markers", name="내재금리",
                        line=dict(color=AMBER, width=2.4), marker=dict(size=6),
                        hovertemplate="%{x|%Y-%m} %{y:.3f}%<extra></extra>")
        fig.add_hline(y=fed["effr"], line=dict(color=MUTED, dash="dot", width=1))
        for m in ms:
            fig.add_vline(x=pd.Timestamp(m["date"]), line=dict(color="#3A4050", dash="dot", width=1))
        _layout(fig, 240)
        fig.update_yaxes(ticksuffix="%")
        show(fig, "pi_fed_path")
        st.caption(f"파란 띠 = 현재 목표 범위 {lo:.2f}~{hi:.2f}%, 점선 = 현재 실효금리, 세로 점선 = FOMC 회의일")
    src(f"{fed.get('source', '')} · 선물 종가 {_d(fed.get('asof'))}", "close", "전일 종가")


# ---------------------------------------------------------------------------
# 2. 한국 증시 자금
# ---------------------------------------------------------------------------

def kr_tab(data: dict):
    kr = data.get("kr")
    df = data.get("kr_df")
    if not kr or not isinstance(df, pd.DataFrame) or df.empty:
        nodata("네이버페이 증권 증시자금동향(고객예탁금·신용잔고)을 받지 못했습니다.")
    else:
        col = UP if kr["level"] == "과열" else AMBER if kr["level"] == "주의" else TEXT
        grid([
            card("고객예탁금", jo(kr["deposit"]), f"20일 {pct(kr['deposit_chg_20d'])}", UP if kr["deposit_chg_20d"] > 0 else DOWN),
            card("신용융자 잔고", jo(kr["credit"]), f"20일 {pct(kr['credit_chg_20d'])}", UP if kr["credit_chg_20d"] > 0 else DOWN),
            card("신용 ÷ 예탁금", f"{kr['ratio']:.1f}%", f"1년 범위 {kr['ratio_min']:.1f}~{kr['ratio_max']:.1f}%", col),
            card("과열 게이지", kr["level"], f"1년 중 {kr['ratio_pct_rank']:.0f}% 위치 (100 = 최고)", col),
        ], "g4")
        interp(kr["text"])
        d = df[df.index >= df.index[-1] - pd.Timedelta(days=370)]
        fig = go.Figure()
        fig.add_scatter(x=d.index, y=d["deposit"] / 1e12, name="고객예탁금", line=dict(color="#5B9CFF", width=2),
                        hovertemplate="예탁금 %{y:.1f}조<extra></extra>")
        fig.add_scatter(x=d.index, y=d["credit"] / 1e12, name="신용융자", line=dict(color=UP, width=2),
                        hovertemplate="신용 %{y:.1f}조<extra></extra>")
        fig.add_scatter(x=d.index, y=d["ratio"], name="신용/예탁금(%)", yaxis="y2", line=dict(color=AMBER, width=1.6, dash="dot"),
                        hovertemplate="비율 %{y:.1f}%<extra></extra>")
        _layout(fig, 280, legend=True,
                yaxis2=dict(overlaying="y", side="right", ticksuffix="%", showgrid=False, tickfont=dict(color=AMBER, size=11)))
        fig.update_layout(yaxis=dict(ticksuffix="조"))
        show(fig, "pi_kr_dep")
        src(f"{kr['source']} · 기준일 {_d(kr['date'])}", "delay", "하루 지연")

    st.markdown("<div class='pi-sec'>공매도 (KOSPI · KOSDAQ)</div>", unsafe_allow_html=True)
    sh = data.get("short")
    if sh:
        cards = []
        for mk in ("KOSPI", "KOSDAQ"):
            x = sh.get(mk)
            if x:
                cards.append(card(f"{mk} 공매도 비중", pct(x.get("ratio"), 2, False), f"공매도 {jo(x.get('short_value'))} · {esc(x.get('date'))}"))
        grid(cards, "g4")
        src("KRX 정보데이터시스템", "delay", "하루 지연")
    else:
        note(f"<b>데이터 없음</b> — {esc(P.krx_status())}.<br>KRX 공매도 종합포털(data.krx.co.kr)에서 로그인 후 확인할 수 있습니다. "
             "참고: 공매도 비중이 평소보다 급증하면 하락 베팅 증가, 잔고 감소(숏커버)는 반등 연료로 해석합니다.")


# ---------------------------------------------------------------------------
# 3. 심리 · 경기
# ---------------------------------------------------------------------------

def _aaii_block(a: dict | None):
    st.markdown("<div class='pi-sec'>AAII 개인투자자 심리 (미국)</div>", unsafe_allow_html=True)
    if not a:
        nodata("AAII 설문 결과를 받지 못했습니다 (사이트 접속 제한).", "목요일마다 aaii.com 에서 발표됩니다.")
        return
    grid([
        card("강세 − 약세", f"{a['spread']:+.1f}%p", a["level"], UP if a["spread"] > 0 else DOWN),
        card("강세 · 중립 · 약세", f"{a['bull']:.0f} · {a['neutral']:.0f} · {a['bear']:.0f}",
             f"장기평균 {a['hist']['bull']:.0f} · {a['hist']['neutral']:.0f} · {a['hist']['bear']:.0f}"),
    ], "g3")
    interp(a["text"])
    h = a["history"]
    fig = go.Figure()
    fig.add_bar(x=h.index, y=h["spread"], marker_color=[UP if v > 0 else DOWN for v in h["spread"]], name="강세−약세",
                hovertemplate="%{x|%m/%d} %{y:+.1f}%p<extra></extra>")
    fig.add_hline(y=a["spread_avg"], line=dict(color=MUTED, dash="dot", width=1))
    for y in (20, -20):
        fig.add_hline(y=y, line=dict(color="#3A4050", dash="dash", width=1))
    _layout(fig, 210)
    fig.update_yaxes(ticksuffix="%p")
    show(fig, "pi_aaii")
    st.caption("점선 = 장기평균, 파선 ±20 = 과도한 낙관/비관 (역발상 신호)")
    src(f"{a['source']} · 설문일 {_d(a['date'])}", "delay", "주간")


def _cg_block(cg: dict | None):
    st.markdown("<div class='pi-sec'>구리/금 비율 vs 미 10년물</div>", unsafe_allow_html=True)
    if not cg:
        nodata("구리·금 선물 시세를 받지 못했습니다.")
        return
    grid([
        card("구리/금 (×1000)", f"{cg['ratio']:.3f}", f"3개월 {pct(cg['ratio_chg_3m'])} · {cg['trend']}",
             UP if cg["trend"] == "상승" else DOWN if cg["trend"] == "하락" else TEXT),
        card("미 10년물", f"{cg['tnx']:.2f}%" if _ok(cg.get("tnx")) else "-",
             f"3개월 {cg['tnx_chg_3m']:+.2f}%p" if _ok(cg.get("tnx_chg_3m")) else ""),
    ], "g3")
    interp(cg["text"])
    h = cg["history"]
    fig = go.Figure()
    fig.add_scatter(x=h.index, y=h["ratio"], name="구리/금", line=dict(color=AMBER, width=2),
                    hovertemplate="구리/금 %{y:.3f}<extra></extra>")
    fig.add_scatter(x=h.index, y=h["ratio_ma50"], name="50일 평균", line=dict(color="#6B7085", width=1, dash="dot"),
                    hovertemplate="50일 %{y:.3f}<extra></extra>")
    fig.add_scatter(x=h.index, y=h["tnx"], name="미 10년물(%)", yaxis="y2", line=dict(color="#5B9CFF", width=1.6),
                    hovertemplate="10년물 %{y:.2f}%<extra></extra>")
    _layout(fig, 250, legend=True,
            yaxis2=dict(overlaying="y", side="right", ticksuffix="%", showgrid=False, tickfont=dict(color="#5B9CFF", size=11)))
    show(fig, "pi_cg")
    src(f"{cg['source']} · {_d(cg['date'])}", "close", "전일 종가")


def _move_block(mv: dict | None):
    st.markdown("<div class='pi-sec'>MOVE (채권 변동성) vs VIX (주식 변동성)</div>", unsafe_allow_html=True)
    if not mv:
        nodata("MOVE 지수를 받지 못했습니다.")
        return
    grid([
        card("MOVE", f"{mv['move']:.0f}", f"1개월 {pct(mv.get('move_chg_1m'))} · 1년 중 {mv['move_pct_1y']:.0f}% 위치",
             UP if mv["move"] >= 100 else TEXT),
        card("VIX · MOVE/VIX", f"{C.fmt(mv.get('vix'), 1)} · {C.fmt(mv.get('move_vix'), 1)}", "MOVE/VIX 평소 4~6배"),
    ], "g3")
    interp(mv["text"])
    h = mv["history"]
    fig = go.Figure()
    fig.add_scatter(x=h.index, y=h["move"], name="MOVE", line=dict(color=AMBER, width=2),
                    hovertemplate="MOVE %{y:.1f}<extra></extra>")
    fig.add_scatter(x=h.index, y=h["vix"], name="VIX", yaxis="y2", line=dict(color="#5B9CFF", width=1.6),
                    hovertemplate="VIX %{y:.1f}<extra></extra>")
    fig.add_hline(y=100, line=dict(color="#3A4050", dash="dash", width=1))
    _layout(fig, 240, legend=True,
            yaxis2=dict(overlaying="y", side="right", showgrid=False, tickfont=dict(color="#5B9CFF", size=11)))
    show(fig, "pi_move")
    src(f"{mv['source']} · {_d(mv['date'])}", "close", "전일 종가")


def sentiment_tab(data: dict):
    c1, c2 = st.columns(2)
    with c1:
        try:
            _aaii_block(data.get("aaii"))
        except Exception as e:  # noqa: BLE001
            st.warning(f"AAII 구역 오류: {e}")
        try:
            _move_block(data.get("move"))
        except Exception as e:  # noqa: BLE001
            st.warning(f"MOVE 구역 오류: {e}")
    with c2:
        try:
            _cg_block(data.get("cg"))
        except Exception as e:  # noqa: BLE001
            st.warning(f"구리/금 구역 오류: {e}")


# ---------------------------------------------------------------------------
# 4. 코인 청산
# ---------------------------------------------------------------------------

def _liq_block(lq: dict | None, coin: str):
    if not lq or not lq.get("h1"):
        nodata(f"{coin} 청산 데이터를 받지 못했습니다 (OKX 공개 API 응답 없음).")
        return
    h1, h24 = lq["h1"], lq["h24"]
    hrs = h24.get("covered_h") or 0
    win = "24시간" if hrs >= 23.9 else f"최근 {hrs:.1f}시간"
    lp = h24.get("long_pct")
    ls = lq.get("ls_okx")
    lsb = lq.get("ls_binance")
    grid([
        card(f"{coin} 청산 · {win}", usd(h24["total"]), f"롱 {usd(h24['long'])} · 숏 {usd(h24['short'])}"),
        card("롱 청산 비중", f"{lp:.0f}%" if lp is not None else "-", lq.get("level", ""),
             DOWN if (lp or 50) >= 60 else UP if (lp or 50) <= 40 else TEXT),
        card("최근 1시간", usd(h1["total"]), f"롱 {usd(h1['long'])} · 숏 {usd(h1['short'])}"),
        card("롱/숏 계정비", C.fmt(ls, 2) if ls else "-",
             (f"바이낸스 {lsb:.2f} · " if lsb else "") + (f"OI 24h {pct(lq.get('oi_chg_24h'))}" if _ok(lq.get("oi_chg_24h")) else "")),
    ], "g4")
    interp(lq.get("text", ""))
    hr = lq.get("hourly")
    if isinstance(hr, pd.DataFrame) and not hr.empty:
        idx = hr.index + pd.Timedelta(hours=9)      # KST
        fig = go.Figure()
        fig.add_bar(x=idx, y=hr["long"], name="롱 청산 (하락 때)", marker_color=DOWN,
                    hovertemplate="롱 %{y:$,.0f}<extra></extra>")
        fig.add_bar(x=idx, y=-hr["short"], name="숏 청산 (상승 때)", marker_color=UP,
                    customdata=hr["short"], hovertemplate="숏 %{customdata:$,.0f}<extra></extra>")
        _layout(fig, 230, legend=True, barmode="relative")
        fig.update_yaxes(tickprefix="$", tickformat="~s")
        show(fig, f"pi_liq_{coin}")
        st.caption("시간별 청산 금액 (한국 시각). 위 = 롱 청산, 아래 = 숏 청산.")
    if hrs < 23.9 and not lq.get("complete_24h"):
        st.caption(f"⏳ 24시간 내역을 백그라운드로 모으는 중 — 지금은 {win}치. 잠시 후 🔄 새로고침하면 늘어납니다.")
    asof = lq.get("asof")
    src(f"{lq.get('source', '')} · {asof.astimezone(KST):%m/%d %H:%M} KST" if asof else lq.get("source", ""), "live", "실시간")


def crypto_tab(data: dict):
    for coin in ("BTC", "ETH"):
        st.markdown(f"<div class='pi-sec'>{coin}</div>", unsafe_allow_html=True)
        try:
            _liq_block(data.get(f"liq_{coin.lower()}"), coin)
        except Exception as e:  # noqa: BLE001
            st.warning(f"{coin} 청산 구역 오류: {e}")


# ---------------------------------------------------------------------------
# 5. 상대강도 상위
# ---------------------------------------------------------------------------

_RS_MARKETS = {"🇺🇸 미국": "us", "🇰🇷 한국": "kr", "🇯🇵 일본": "jp", "🇨🇳 중국": "cn", "🇭🇰 홍콩": "hk", "₿ 코인": "crypto"}


def rs_tab(data: dict):
    opts = list(_RS_MARKETS)
    try:
        pick = st.segmented_control("시장", opts, default=opts[0], key="pi_rs_mk", label_visibility="collapsed")
    except Exception:  # noqa: BLE001
        pick = st.radio("시장", opts, horizontal=True, key="pi_rs_mk2", label_visibility="collapsed")
    mk = _RS_MARKETS.get(pick or opts[0], "us")
    df = P.rs_table(mk)
    if df is None or df.empty:
        nodata("가격 캐시(.price_cache.pkl)가 없거나 비어 있습니다.", "'바닥권 종목' 전수 스캔을 한 번 돌리면 만들어집니다.")
        return
    top = df.head(30)
    n_strong = int((df["rating"] >= 80).sum())
    interp(f"{pick} {len(df)}종목 중 RS 80 이상(시장 상위 20%) {n_strong}개. "
           "RS = 최근 3개월 40% + 6·9·12개월 각 20% 가중 수익률의 백분위 (오닐/IBD 방식).")
    wl = _wl()
    rows = []
    for r in top.to_dict("records"):
        t = r["ticker"]
        nm = r.get("name") or t
        rows.append({"_t": t, "_star": t.upper() in wl, "name": nm if nm != t else t, "tk": t,
                     "rs": r["rating"], "r3": r["ret_3m"], "r12": r["ret_12m"], "spark": r.get("spark")})
    cols = [{"k": "s", "l": "", "t": "star"}, {"k": "name", "l": "종목", "t": "name"}, {"k": "rs", "l": "RS", "t": "score"},
            {"k": "r3", "l": "3개월", "t": "pct", "d": 1}, {"k": "r12", "l": "12개월", "t": "pct", "d": 1}]
    res = UI.stock_table(f"pi_rs_tbl_{mk}", cols, rows, height=min(640, 60 + 38 * len(rows)),
                         hint="☆ = 관심종목 등록/해제 · 행 더블클릭 = 종목 분석 · 머리글 클릭 = 정렬")
    names = {r["_t"]: r["name"] for r in rows}
    if getattr(res, "star", None):
        t = res.star.split("|")[0]
        try:
            on = W.toggle(t, names.get(t, t))
            st.toast(f"⭐ {names.get(t, t)} 관심종목 등록" if on else f"{names.get(t, t)} 관심종목 해제")
        except Exception as e:  # noqa: BLE001
            st.toast(f"관심종목 저장 실패: {e}")
    if getattr(res, "open", None):
        C.goto(res.open.split("|")[0])
    asof = df["last_date"].max() if "last_date" in df else None
    src(f"deepscan 가격 캐시 {len(df)}종목 (S&P500·KOSPI200·KOSDAQ150·아시아 상위 등) · {_d(asof)} 종가 · 1시간 캐시",
        "close", "종가 기준")


# ---------------------------------------------------------------------------
# 진입점
# ---------------------------------------------------------------------------

def render():
    st.markdown(_CSS, unsafe_allow_html=True)
    now = datetime.now(KST)
    h1, h2 = st.columns([5, 1])
    h1.markdown(f"<div class='pi-head'><h2>📊 전문가 지표</h2><span class='s'>금리 확률 · 증시 자금 · 심리 · 청산 · 상대강도 — "
                f"{now:%m/%d %H:%M} KST</span></div>", unsafe_allow_html=True)
    if h2.button("🔄 새로고침", key="pi_refresh", width="stretch"):
        P.clear_caches()

    with st.spinner("전문가 지표 모으는 중…"):
        try:
            data = P.snapshot(timeout=12)
        except Exception:  # noqa: BLE001
            data = {}
    try:
        _kpis(data)
    except Exception as e:  # noqa: BLE001
        st.warning(f"요약 카드 오류: {e}")

    tabs = st.tabs(["🏦 금리 확률", "🇰🇷 증시 자금", "🧭 심리·경기", "₿ 코인 청산", "📈 상대강도 상위"])
    for tab, fn in zip(tabs, (fed_tab, kr_tab, sentiment_tab, crypto_tab, rs_tab)):
        with tab:
            try:
                fn(data)
            except Exception as e:  # noqa: BLE001  — 한 구역 오류가 화면 전체를 멈추지 않게
                st.warning(f"이 구역을 그리는 중 문제가 생겼습니다: {e}")
    C.disclaimer()

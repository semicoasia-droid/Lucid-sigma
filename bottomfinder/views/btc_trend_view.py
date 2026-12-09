"""⚡ 단타 → ₿ 비트코인 추세 — 50일 평균 위면 보유 · 아래면 현금 (단타와 별도 기록)."""
from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .. import btc_trend as B
from .dt_sim_view import CSS, DN, MUTED, UP, man, won

CSS2 = """<style>
.bt-hero{border-radius:14px;padding:14px 16px;margin:4px 0 10px;border:1px solid}
.bt-hero .t{font-size:22px;font-weight:800}.bt-hero .s{color:#C9CDD8;font-size:14px;margin-top:4px;line-height:1.6}
</style>"""


@st.cache_data(ttl=600, show_spinner=False)
def _data() -> pd.DataFrame:
    return B.load()


def _usd(v: float) -> str:
    return f"${v:,.0f}"


def _pc(v: float, d: int = 1) -> str:
    return f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v) * 100:,.{d}f}%"


def _c(v: float) -> str:
    return UP if v > 0 else DN if v < 0 else MUTED


def render():
    st.markdown(CSS + CSS2, unsafe_allow_html=True)
    d = _data()
    if d is None or len(d) < 200:
        st.warning("비트코인 일봉을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.")
        return
    a = B.analyze(d)
    hold, kst = a["state"], (a["since"] + pd.Timedelta(days=1))
    # ── 지금 상태
    if hold:
        col, bg, title = UP, "rgba(0,230,118,.08)", "🟢 보유 구간"
        tip = "50일 평균 아래로 마감하는 날, 다음 날 아침(한국 오전 9시) 팔고 현금으로."
    else:
        col, bg, title = "#B0B6C8", "rgba(176,182,200,.07)", "⚪ 현금 구간 · 기다리는 중"
        tip = "50일 평균 위로 마감하는 날, 다음 날 아침(한국 오전 9시) 산다."
    flip = (a["live_gap"] > 0) != hold
    live = (f"지금 가격 {_usd(a['price'])} 은 오늘 기준 50일 평균 {_usd(a['live_sma'])} 보다 {_pc(a['live_gap'])}"
            + (" → <b>이대로 오늘 마감하면 신호가 바뀝니다</b>" if flip else " → 오늘 마감해도 그대로"))
    st.markdown(f"<div class='bt-hero' style='background:{bg};border-color:{col}55'><div class='t' style='color:{col}'>{title}</div>"
                f"<div class='s'>{kst:%Y-%m-%d} 부터 · 어제 종가 {_usd(a['last_close'])} / 50일 평균 {_usd(a['sma'])} ({_pc(a['gap'])})<br>"
                f"{live}<br>{tip}</div></div>", unsafe_allow_html=True)

    # ── 모의 투자 (고정 시작일)
    p = a["paper"]
    pv, bh = p["now"], p["bh"]
    ptr = p["trades"]
    wins = sum(t["pct"] > 0 for t in ptr)
    st.markdown(f"<div class='sm-h'><span>💰 모의 투자 — {p['start']:%Y-%m-%d} 부터 {man(B.PAPER_CASH)}</span></div>", unsafe_allow_html=True)
    cards = [("지금 평가금", f"<span style='color:{_c(pv - B.PAPER_CASH)}'>{man(pv)}</span>", won(pv - B.PAPER_CASH) + f" ({_pc(pv / B.PAPER_CASH - 1)})"),
             ("그냥 들고 있었다면", f"<span style='color:{_c(bh - B.PAPER_CASH)}'>{man(bh)}</span>" if bh else "-",
              (won(bh - B.PAPER_CASH) + f" ({_pc(bh / B.PAPER_CASH - 1)})") if bh else ""),
             ("끝난 매매", f"{len(ptr)}회", f"이익 {wins}회 · 손해 {len(ptr) - wins}회"),
             ("지금", "보유 중" if a["open"] else "현금", (f"{a['open']['buy_d']:%m/%d} 산 가격 대비 {_pc(a['open']['pct'])}" if a["open"] else ""))]
    st.markdown("<div class='sm-grid'>" + "".join(f"<div class='sm-c'><div class='k'>{k}</div><div class='v'>{v}</div><div class='s'>{s}</div></div>"
                                                   for k, v, s in cards) + "</div>", unsafe_allow_html=True)

    # ── 차트 (최근 1년)
    cl, sm = a["closed"].iloc[-365:], a["sma_s"].iloc[-365:]
    fig = go.Figure()
    fig.add_scatter(x=cl.index, y=cl.values, name="종가", line=dict(color="#E6E8EE", width=1.6))
    fig.add_scatter(x=sm.index, y=sm.values, name="50일 평균", line=dict(color="#F5A623", width=1.6))
    for t in a["trades"] + ([{**a["open"], "sell_d": None}] if a["open"] else []):
        if t["buy_d"] >= cl.index[0]:
            fig.add_scatter(x=[t["buy_d"]], y=[t["buy"]], mode="markers", marker=dict(color=UP, size=9, symbol="triangle-up"), showlegend=False,
                            hovertemplate=f"매수 {_usd(t['buy'])}<extra></extra>")
        if t.get("sell_d") is not None and t["sell_d"] >= cl.index[0]:
            fig.add_scatter(x=[t["sell_d"]], y=[t["sell"]], mode="markers", marker=dict(color=DN, size=9, symbol="triangle-down"), showlegend=False,
                            hovertemplate=f"매도 {_usd(t['sell'])} ({_pc(t['pct'])})<extra></extra>")
    fig.update_layout(height=300, margin=dict(l=6, r=6, t=8, b=6), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#9AA0B4", size=11), legend=dict(orientation="h", y=1.08, x=0),
                      xaxis=dict(gridcolor="#1E2433"), yaxis=dict(gridcolor="#1E2433", tickformat="$,.0f"), hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.caption("▲ 매수 · ▼ 매도 (전날 종가 기준) · 최근 1년")

    # ── 매매 기록
    rows = []
    if a["open"] and a["open"]["buy_d"] >= p["start"]:
        o = a["open"]
        rows.append(f"<div class='sr'><div class='l'><b>보유 중 · {o['buy_d']:%Y-%m-%d} 매수</b><span>{_usd(o['buy'])} → 지금 {_usd(o['now'])}</span></div>"
                    f"<div class='r'><b style='color:{_c(o['pct'])}'>{_pc(o['pct'])}</b><span>진행 중</span></div></div>")
    for t in reversed(ptr):
        days = (t["sell_d"] - t["buy_d"]).days
        rows.append(f"<div class='sr'><div class='l'><b>{t['buy_d']:%Y-%m-%d} → {t['sell_d']:%Y-%m-%d}</b>"
                    f"<span>{_usd(t['buy'])} 매수 → {_usd(t['sell'])} 매도 · {days}일 보유</span></div>"
                    f"<div class='r'><b style='color:{_c(t['pct'])}'>{_pc(t['pct'])}</b><span>{won(B.PAPER_CASH * t['pct'])}</span></div></div>")
    st.markdown("<div class='sm-h'><span>매매 기록</span><span style='color:#7C8296;font-weight:500'>수수료 0.15% 포함</span></div>"
                + ("<div class='sl'>" + "".join(rows) + "</div>" if rows else "<div class='sm-note'>아직 매매가 없어요.</div>"), unsafe_allow_html=True)

    # ── 과거 성적 (연도별)
    f = a["full"]
    yrs = "".join(f"<div class='sr'><div class='l'><b>{y}년</b><span>그냥 보유 {_pc(b_)}</span></div>"
                  f"<div class='r'><b style='color:{_c(r_)}'>{_pc(r_, 0)}</b><span>규칙대로</span></div></div>"
                  for y, (r_, b_) in sorted(a["years"].items(), reverse=True) if y >= a["start"].year)
    st.markdown(f"<div class='sm-h'><span>📊 과거 성적 — {a['start']:%Y-%m} 부터</span></div>"
                f"<div class='sm-grid'><div class='sm-c'><div class='k'>규칙대로</div><div class='v' style='color:{_c(f['total'])}'>{_pc(f['total'], 0)}</div>"
                f"<div class='s'>가장 크게 빠졌을 때 {_pc(f['dd'], 0)} · 보유 기간 {f['in_pct'] * 100:.0f}%</div></div>"
                f"<div class='sm-c'><div class='k'>그냥 보유</div><div class='v' style='color:{_c(f['bh'])}'>{_pc(f['bh'], 0)}</div>"
                f"<div class='s'>가장 크게 빠졌을 때 {_pc(f['bh_dd'], 0)}</div></div>"
                f"<div class='sm-c'><div class='k'>매매 횟수</div><div class='v'>{len(a['trades'])}회</div>"
                f"<div class='s'>이익 {sum(t['pct'] > 0 for t in a['trades'])}회 · 1년에 10번 남짓</div></div></div>"
                f"<div class='sl'>{yrs}</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='sm-note'>{html.escape('규칙: 하루가 끝났을 때(한국 오전 9시) 비트코인 종가가 최근 50일 평균보다 높으면 보유, 낮으면 현금. 단타가 아니라 몇 주~몇 달 들고 가는 추세 따라가기예요.')}<br>"
                f"{html.escape('작은 손해(−2~4%)를 여러 번 보고, 큰 상승 한 번에서 크게 버는 방식이라 이긴 횟수보다 손해 본 횟수가 더 많을 수 있어요. 과거 성적은 같은 데이터로 고른 규칙이라 앞으로는 더 낮을 수 있고, 규칙대로 해도 크게 빠지는 해(2018 · 2022년)가 있었어요. 투자 권유가 아니에요.')}</div>",
                unsafe_allow_html=True)

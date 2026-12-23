"""⚖️ 종목 비교 — 2~4개 종목을 나란히: 점수 · 수익률 · 밸류 · 모멘텀 · % 정규화 차트."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .. import data as D
from .. import korea as K
from .. import search as SR
from .. import userstore as US
from .. import watchlist as W
from ..common import MARKET_KO, chg_color, disclaimer, excel_button, fmt, score_color, top_color

COLORS = ["#2962FF", "#FF9100", "#00C853", "#E040FB"]


def _opts() -> dict[str, str]:
    o = {d["ticker"]: f"⭐ {d.get('name') or d['ticker']}" for d in W.load()}
    for r in US.get("recent", []) or []:
        o.setdefault(r["t"], f"🕘 {r.get('n') or r['t']}")
    for t, n in (("NVDA", "엔비디아"), ("AAPL", "애플"), ("MSFT", "마이크로소프트"), ("005930.KS", "삼성전자"), ("000660.KS", "SK하이닉스"),
                 ("BTC-USD", "비트코인"), ("SPY", "S&P500"), ("QQQ", "나스닥100")):
        o.setdefault(t, n)
    return o


def _ret(c: pd.Series, n: int):
    return (c.iloc[-1] / c.iloc[-n - 1] - 1) * 100 if len(c) > n else None


def render(analyze_fn):
    st.markdown("## :material/balance: 종목 비교")
    o = _opts()
    for t in st.session_state.get("cmp_sel") or []:      # 검색으로 추가했거나 관심종목에서 뺀 종목도 목록에 있어야 함 (없으면 화면이 오류로 멈췄음)
        o.setdefault(t, t)
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    sel = c1.multiselect("비교할 종목 (2~4개)", list(o), default=st.session_state.get("cmp_sel", list(o)[:2]), max_selections=4,
                         format_func=lambda k: f"{o.get(k, k)} · {k}" if o.get(k, k) != k else k, key="cmp_pick", accept_new_options=True)
    q = c2.text_input("검색해서 추가", placeholder="예: 테슬라", key="cmp_q")
    if q:
        hits = SR.search(q)[:5]
        cols = st.columns(len(hits) or 1)
        for col, h in zip(cols, hits):
            if col.button(f"+ {h['name'][:14]} · {h['symbol']}", key=f"cmpadd_{h['symbol']}", width="stretch"):
                st.session_state["cmp_sel"] = (sel + [h["symbol"]])[:4]
                st.session_state.pop("cmp_pick", None)
                st.rerun()
    sel = [K.resolve(s) for s in sel]
    if len(sel) < 2:
        st.info("두 개 이상 고르세요.")
        return
    with st.spinner("분석 중…"):
        from concurrent.futures import ThreadPoolExecutor
        from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
        ctx = get_script_run_ctx()

        def _one(t):
            add_script_run_ctx(__import__("threading").current_thread(), ctx)
            try:
                return analyze_fn(t)
            except Exception:  # noqa: BLE001 — 한 종목이 실패해도 나머지는 비교
                return None
        with ThreadPoolExecutor(max_workers=4) as ex:      # 종목을 동시에 (예전엔 하나씩 차례로 → 종목 수만큼 오래 걸림)
            an = dict(zip(sel, ex.map(_one, sel)))
    an = {t: a for t, a in an.items() if a is not None}
    if len(an) < 2:
        st.error("데이터를 받지 못한 종목이 있습니다.")
        return
    cols = st.columns(len(an))
    for col, (t, a), cl in zip(cols, an.items(), COLORS):
        chg = (a.px["close"].iloc[-1] / a.px["close"].iloc[-2] - 1) * 100
        col.markdown(f"<div class='card' style='border-top:3px solid {cl}'><h4>{MARKET_KO.get(a.market, '')} · {t}</h4>"
                     f"<div style='font-weight:800;font-size:16px;color:#E6E8EE;white-space:nowrap;overflow:hidden;text-overflow:ellipsis'>{a.name}</div>"
                     f"<div style='font-size:22px;font-weight:800'>{fmt(a.price, 2 if a.price < 1000 else 0)} "
                     f"<span style='font-size:14px;color:{chg_color(chg)}'>{chg:+.2f}%</span></div>"
                     f"<div class='small'>바닥 <b style='color:{score_color(a.total)}'>{fmt(a.total, 0)}</b> · 고점 "
                     f"<b style='color:{top_color(a.top_total)}'>{fmt(a.top_total, 0)}</b></div>"
                     f"<div class='small' style='color:{(a.plan or {}).get('color', '#8B90A0')}'>{(a.plan or {}).get('action', '')}</div></div>",
                     unsafe_allow_html=True)
    per = st.segmented_control("기간", ["1개월", "3개월", "6개월", "1년", "3년", "5년"], default="1년", key="cmp_per") or "1년"
    days = {"1개월": 31, "3개월": 92, "6개월": 183, "1년": 366, "3년": 1096, "5년": 1827}[per]
    fig = go.Figure()
    for (t, a), cl in zip(an.items(), COLORS):
        c = a.px["close"]
        c = c[c.index >= c.index[-1] - pd.Timedelta(days=days)]
        if len(c) > 1:
            fig.add_trace(go.Scatter(x=c.index, y=(c / c.iloc[0] - 1) * 100, name=a.name, line=dict(color=cl, width=2)))
    fig.add_hline(y=0, line=dict(color="#363A45"))
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=35, b=10), title=f"수익률 % ({per}, 시작=0)", legend=dict(orientation="h", y=1.1),
                      hovermode="x unified")
    st.plotly_chart(fig, width="stretch", key="cmp_chart")

    rows = {}
    for t, a in an.items():
        c = a.px["close"]
        r = c.pct_change().dropna().iloc[-252:]
        eq = (1 + r).cumprod()
        inf = D.info(t) if a.market != "crypto" else {}
        tech = a.blocks["technical"].extra
        rows[a.name] = {
            "바닥 점수": a.total, "고점 점수": a.top_total, "등급": a.label, "추세": tech.get("trend"), "RSI": tech.get("rsi"),
            "1개월 %": _ret(c, 21), "3개월 %": _ret(c, 63), "6개월 %": _ret(c, 126), "1년 %": _ret(c, 252),
            "52주 고점대비 %": (c.iloc[-1] / a.px["high"].iloc[-252:].max() - 1) * 100,
            "200일선 대비 %": (c.iloc[-1] / a.bf["ema200"].iloc[-1] - 1) * 100,
            "연 변동성 %": r.std() * np.sqrt(252) * 100, "1년 최대낙폭 %": (eq / eq.cummax() - 1).min() * 100,
            "PER": D.safe_float(inf.get("trailingPE")), "선행 PER": D.safe_float(inf.get("forwardPE")), "PBR": D.safe_float(inf.get("priceToBook")),
            "배당수익률 %": D.safe_float(inf.get("dividendYield")), "매출 성장 %": (D.safe_float(inf.get("revenueGrowth")) or np.nan) * 100,
            "영업이익률 %": (D.safe_float(inf.get("operatingMargins")) or np.nan) * 100,
            "시가총액": D.safe_float(inf.get("marketCap")),
        }
    tbl = pd.DataFrame(rows)

    def _f(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return "-"
        if isinstance(v, (int, float, np.floating)):
            return f"{v / 1e12:,.2f}조" if abs(v) >= 1e11 else f"{v:,.1f}"
        return str(v)
    st.dataframe(tbl.map(_f), width="stretch", height=36 * (len(tbl) + 1) + 4)
    excel_button(tbl.reset_index().rename(columns={"index": "항목"}), "종목비교", key="cmp_xlsx")
    st.caption("PER·PBR·배당·성장률은 야후 기준(한국 종목은 비어 있을 수 있음). 종목 이름을 누르면 상세 분석은 '종목 분석'에서 확인하세요.")
    disclaimer()

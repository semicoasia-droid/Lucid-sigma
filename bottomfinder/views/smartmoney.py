"""🧠 스마트머니 — "누가 · 무엇을 · 얼마나 · 지금" 사고 있나.

한눈에 요약 → 🇰🇷 외국인·기관 수급 (장중 실시간) → 🇺🇸 내부자 매수 (공시 후 수 분) → 🇺🇸 13F 대가 (최대 45일 지연)
→ 🇺🇸 오늘 큰 돈이 몰린 종목 (거래대금·거래량 급증).
데이터는 bottomfinder/smartmoney_data.py (출처별 캐시 + 병렬 수집, 느린 출처는 해당 카드만 '불러오는 중').
"""
from __future__ import annotations

import html
import math
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .. import common as C
from .. import data as D
from .. import smartmoney_data as M
from .. import ui as UI
from .. import watchlist as W

UP, DOWN = C.UP, C.DOWN
BG, BG2, BORDER, TEXT, MUTED, ACCENT = "#131722", "#0E1117", "#23283A", "#D1D4DC", "#8B90A0", "#2962FF"
INST_COLOR = "#FFB74D"   # 쌍끌이 누적 막대에서 기관 구분용

_CSS = f"""
<style>
.sm-head {{display:flex; flex-wrap:wrap; align-items:baseline; gap:6px 12px; margin:0 0 6px 0;}}
.sm-head h2 {{margin:0; font-size:26px; font-weight:800; letter-spacing:-.02em; color:#fff;}}
.sm-head .s {{color:{MUTED}; font-size:13px;}}
.sm-sec {{font-size:13px; font-weight:800; color:{MUTED}; letter-spacing:.06em; margin:14px 0 8px 0;}}
.sm-grid {{display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:10px; margin-bottom:10px;}}
.sm-grid.g3 {{grid-template-columns:repeat(3, minmax(0,1fr));}}
.sm-grid.g2 {{grid-template-columns:repeat(2, minmax(0,1fr));}}
.sm-card {{background:{BG}; border:1px solid {BORDER}; border-radius:12px; padding:12px 14px; min-width:0;}}
.sm-card .l {{font-size:12px; color:{MUTED}; font-weight:700; display:flex; justify-content:space-between; gap:6px;}}
.sm-card .v {{font-size:26px; font-weight:800; line-height:1.15; margin:4px 0 2px 0; font-variant-numeric:tabular-nums; white-space:nowrap;}}
.sm-card .sub {{font-size:12px; color:{MUTED}; line-height:1.5;}}
.sm-card .row {{display:flex; justify-content:space-between; align-items:center; gap:8px; padding:5px 0;
               border-bottom:1px dashed #1E2433; font-size:13px;}}
.sm-card .row:last-child {{border-bottom:none;}}
.sm-card .row .n {{color:{TEXT}; font-weight:700; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; min-width:0;}}
.sm-card .row .a {{font-weight:800; white-space:nowrap; font-variant-numeric:tabular-nums;}}
.sm-card .row > span:last-child {{white-space:nowrap; flex-shrink:0;}}
.sm-card .row .m {{color:{MUTED}; font-size:12px; white-space:nowrap; display:inline-block; min-width:52px; text-align:right; font-variant-numeric:tabular-nums;}}
.sm-card h5 {{margin:0 0 4px 0; font-size:13px; color:{TEXT}; font-weight:800;}}
.sm-badge {{display:inline-block; font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; white-space:nowrap;
           background:#1A1F2C; color:{MUTED}; border:1px solid {BORDER};}}
.sm-badge.live {{color:#00E676; border-color:#1d4d33; background:#0f2119;}}
.sm-badge.close {{color:#90CAF9; border-color:#24405e; background:#111b28;}}
.sm-badge.delay {{color:#FFB74D; border-color:#5a4220; background:#211a10;}}
.sm-src {{font-size:12px; color:{MUTED}; margin:2px 0 8px 0; line-height:1.6;}}
.sm-src b {{color:{TEXT};}}
.sm-note {{font-size:12px; color:{MUTED}; padding:10px 12px; border:1px dashed {BORDER}; border-radius:10px; background:{BG2};}}
.sm-ins {{font-size:12px; color:{MUTED}; line-height:1.5; margin-top:4px;}}
@media (max-width:1100px) {{ .sm-grid, .sm-grid.g3 {{grid-template-columns:repeat(2, minmax(0,1fr));}} }}
@media (max-width:640px) {{
  .sm-grid, .sm-grid.g3, .sm-grid.g2 {{grid-template-columns:1fr;}}
  .sm-grid.kpi {{grid-template-columns:repeat(2, minmax(0,1fr));}}
  .sm-card .v {{font-size:22px;}}
  .sm-head h2 {{font-size:22px;}}
}}
</style>
"""

_PLOT_CFG = {"displayModeBar": False, "scrollZoom": False}


# ---------------------------------------------------------------------------
# 형식 도우미
# ---------------------------------------------------------------------------

def _ok(x) -> bool:
    return x is not None and not (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))


def eok(v, sign: bool = True) -> str:
    """원 → '+6,572억' / '-2.28조'."""
    if not _ok(v):
        return "-"
    s = ("+" if v > 0 else "-" if v < 0 else "") if sign else ("-" if v < 0 else "")
    a = abs(v)
    if a >= 1e12:
        return f"{s}{a / 1e12:,.2f}조"
    if a >= 1e8:
        return f"{s}{a / 1e8:,.0f}억"
    if a >= 1e4:
        return f"{s}{a / 1e4:,.0f}만"
    return f"{s}{a:,.0f}"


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


def pct(v, d: int = 2) -> str:
    return "-" if not _ok(v) else f"{v:+.{d}f}%"


def col(v) -> str:
    return UP if _ok(v) and v > 0 else DOWN if _ok(v) and v < 0 else TEXT


def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


def _df(x) -> pd.DataFrame:
    return x if isinstance(x, pd.DataFrame) else pd.DataFrame()


def badge(kind: str, text: str) -> str:
    return f"<span class='sm-badge {kind}'>{esc(text)}</span>"


def src(text: str, kind: str, label: str):
    st.markdown(f"<div class='sm-src'>{badge(kind, label)} &nbsp;{text}</div>", unsafe_allow_html=True)


def note(text: str):
    st.markdown(f"<div class='sm-note'>{esc(text)}</div>", unsafe_allow_html=True)


def _wl() -> set:
    try:
        return {t.upper() for t in W.tickers()}
    except Exception:  # noqa: BLE001
        return set()


# ---------------------------------------------------------------------------
# 차트 · 표 공용
# ---------------------------------------------------------------------------

def _layout(fig: go.Figure, height: int, **kw) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=4, r=12, t=8, b=8), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT, size=12), showlegend=kw.pop("legend", False),
                      hoverlabel=dict(bgcolor=BG, bordercolor=BORDER, font=dict(color=TEXT)), bargap=0.25, **kw)
    fig.update_xaxes(gridcolor=BORDER, zerolinecolor="#3A4050", tickfont=dict(color=MUTED, size=11))
    fig.update_yaxes(gridcolor=BORDER, tickfont=dict(color=TEXT, size=12), automargin=True)
    return fig


def hbar(labels, values, colors, texts, tickers, hovers=None, height=None, unit="") -> go.Figure:
    """가로 막대 (위에서부터 순서대로). tickers 는 클릭 시 상세 분석으로 이동할 종목."""
    labels = list(labels)
    seen: dict = {}
    for i, lb in enumerate(labels):        # y 범주 중복 방지
        if lb in seen:
            labels[i] = f"{lb} "
        seen[labels[i]] = 1
    fig = go.Figure(go.Bar(orientation="h", y=labels, x=list(values), marker_color=list(colors), text=list(texts),
                           textposition="outside", cliponaxis=False, customdata=[[t] for t in tickers],
                           hovertext=list(hovers or texts), hoverinfo="text", textfont=dict(size=11.5, color=TEXT)))
    _layout(fig, height or max(220, 26 * len(labels) + 30))
    fig.update_yaxes(autorange="reversed")
    xs = [v for v in values if _ok(v)]
    if xs:
        lo, hi = min(0, min(xs)), max(0, max(xs))
        pad = (hi - lo) * 0.28 or 1
        fig.update_xaxes(range=[lo - (pad if lo < 0 else 0), hi + (pad if hi > 0 else 0)], ticksuffix=unit)
    return fig


def show_chart(fig: go.Figure, key: str):
    """차트 표시 + 막대 클릭 → 종목 분석 (같은 선택이 다시 와도 한 번만 이동)."""
    try:
        ev = st.plotly_chart(fig, width="stretch", config=_PLOT_CFG, key=key, on_select="rerun", selection_mode="points")
    except Exception:  # noqa: BLE001  (구버전 호환)
        st.plotly_chart(fig, width="stretch", config=_PLOT_CFG, key=key)
        return
    seen = st.session_state.setdefault("_sm_sel", {})
    try:
        sel = ev.get("selection") if hasattr(ev, "get") else getattr(ev, "selection", None)
        pts = list((sel.get("points") if hasattr(sel, "get") else getattr(sel, "points", None)) or [])
    except Exception:  # noqa: BLE001
        pts = []
    if not pts:
        seen.pop(key, None)
        return
    cd = pts[0].get("customdata") if isinstance(pts[0], dict) else None
    t = cd[0] if isinstance(cd, (list, tuple)) and cd else cd
    if t and seen.get(key) != t:
        seen[key] = t
        C.goto(str(t))


def table(key: str, cols: list[dict], rows: list[dict], names: dict, hint: str = "", max_h: int = 520):
    """ui.stock_table + ☆ 관심종목 토글 + 더블클릭 → 종목 분석."""
    if not rows:
        return
    wl = _wl()
    for r in rows:
        r["_star"] = str(r.get("_t", "")).upper() in wl
    res = UI.stock_table(key, [{"k": "s", "l": "", "t": "star"}] + cols, rows, height=min(max_h, 60 + 38 * len(rows)),
                         hint=hint or "☆ = 관심종목 등록/해제 · 행 더블클릭 = 종목 분석 · 머리글 클릭 = 정렬")
    if getattr(res, "star", None):
        t = res.star.split("|")[0]
        nm = names.get(t, t)
        try:
            on = W.toggle(t, nm, want=W.want(res.star))
            st.toast(f"⭐ {nm} 관심종목 등록" if on else f"{nm} 관심종목 해제")
        except Exception as e:  # noqa: BLE001
            st.toast(f"관심종목 저장 실패: {e}")
    if getattr(res, "open", None):
        C.goto(res.open.split("|")[0])


@st.cache_data(ttl=86400, show_spinner=False, max_entries=64)
def _ko(texts: tuple) -> list:
    """영문 → 한글 (최대 4초, 실패하면 원문)."""
    try:
        from .. import translate as TR
        fut = M._POOL.submit(TR.ko_many, list(texts))
        return fut.result(timeout=4)
    except Exception:  # noqa: BLE001
        return list(texts)


# ---------------------------------------------------------------------------
# 데이터 수집 (병렬, 출처별 캐시)
# ---------------------------------------------------------------------------

def _collect(timeout: float = 8) -> dict:
    jobs = {}
    for mk in ("KOSPI", "KOSDAQ"):
        jobs[f"now_{mk}"] = (M.kr_flow_now, mk)
        jobs[f"daily_{mk}"] = (M.kr_flow_daily, mk, 20)
        for inv in ("외국인", "기관"):
            jobs[f"rank_{inv}_{mk}"] = (M.kr_rank, inv, mk, "오늘", 40)
    jobs.update({"insider": (M.us_insider_both,), "bought": (M.dataroma_most_bought,),
                 "sold": (M.dataroma_most_sold,), "activity": (M.dataroma_activity,),
                 "grand": (M.dataroma_grand,), "big": (M.us_big_money,)})
    return M.gather(jobs, timeout)


def _collect_new() -> dict:
    """하나라도 받았을 때만 저장 (전부 실패한 빈 결과를 15분 동안 보여 주지 않게)."""
    d = _collect(8)
    return d if any(v is not None for v in d.values()) else {}


def _kr_fresh(now: dict | None, estimated: bool = False) -> tuple[str, str]:
    ses = M.kr_session()
    if ses == "장중":
        t = (now or {}).get("time") or ""
        return "live", f"실시간 · 장중 잠정 {t}".strip()
    d = (now or {}).get("date") or ""
    return "close", f"장 마감 후 확정 · {d}".strip()


def _rank(data: dict, inv: str, mk: str) -> dict:
    v = data.get(f"rank_{inv}_{mk}")
    return v if isinstance(v, dict) else {}


def _stocks_only(df: pd.DataFrame, drop_etf: bool = True) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    return df[~df["etf"]] if drop_etf and "etf" in df else df


# ---------------------------------------------------------------------------
# 1. 오늘의 스마트머니 한눈에
# ---------------------------------------------------------------------------

def _kpi_card(mk: str, inv: str, now: dict | None, daily: pd.DataFrame | None) -> str:
    if not now:
        return (f"<div class='sm-card'><div class='l'><span>{mk} {inv}</span></div>"
                f"<div class='v' style='color:{MUTED};font-size:16px'>자료 기다리는 중</div>"
                f"<div class='sub'>네이버 응답 대기</div></div>")
    v = now.get(inv)
    d5 = ""
    if isinstance(daily, pd.DataFrame) and not daily.empty and inv in daily:
        s5 = daily[inv].tail(5).sum()
        d5 = f"5일 누적 <b style='color:{col(s5)}'>{eok(s5)}</b>"
    word = "순매수" if _ok(v) and v >= 0 else "순매도"
    return (f"<div class='sm-card'><div class='l'><span>{mk} · {inv} {word}</span><span>{esc(now.get('time') or '')}</span></div>"
            f"<div class='v' style='color:{col(v)}'>{eok(v)}원</div>"
            f"<div class='sub'>{d5}{' · ' if d5 else ''}개인 {eok(now.get('개인'))}</div></div>")


def _top3_card(title: str, df: pd.DataFrame, empty: str = "자료 기다리는 중") -> str:
    rows = ""
    if df is not None and not df.empty:
        for r in df.head(3).itertuples():
            rows += (f"<div class='row'><span class='n'>{esc(r.name)}</span>"
                     f"<span><span class='a' style='color:{UP}'>{eok(r.amount)}</span> "
                     f"<span class='m' style='color:{col(r.chg)}'>{pct(r.chg, 1)}</span></span></div>")
    return f"<div class='sm-card'><h5>{title}</h5>{rows or f'<div class=sub>{empty}</div>'}</div>"


def _int(v) -> int:
    try:
        return 0 if v is None or pd.isna(v) else int(v)
    except Exception:  # noqa: BLE001
        return 0


def summary(data: dict):
    now = {mk: data.get(f"now_{mk}") for mk in ("KOSPI", "KOSDAQ")}
    daily = {mk: data.get(f"daily_{mk}") for mk in ("KOSPI", "KOSDAQ")}
    kind, label = _kr_fresh(now.get("KOSPI") or now.get("KOSDAQ"))
    st.markdown(f"<div class='sm-sec'>오늘의 스마트머니 한눈에 &nbsp;{badge(kind, label)}</div>", unsafe_allow_html=True)
    cards = "".join(_kpi_card(mk, inv, now[mk], daily[mk]) for mk in ("KOSPI", "KOSDAQ") for inv in ("외국인", "기관"))
    st.markdown(f"<div class='sm-grid kpi'>{cards}</div>", unsafe_allow_html=True)

    def top(inv):
        parts = [_stocks_only(_rank(data, inv, mk).get("buy")) for mk in ("KOSPI", "KOSDAQ")]
        parts = [p for p in parts if not p.empty]
        return pd.concat(parts).sort_values("amount", ascending=False) if parts else pd.DataFrame()

    # 미국: 가장 최근 대형 내부자 매수
    ins = data.get("insider") or {}
    cl = _df(ins.get("cluster"))
    us_ins = ""
    if not cl.empty and "value" in cl:
        recent = cl[cl["filed"] >= cl["filed"].max() - pd.Timedelta(days=3)] if "filed" in cl and pd.notna(cl["filed"].max()) else cl
        recent = recent if len(recent) else cl
        r = recent.sort_values("value", ascending=False).iloc[0]
        us_ins = (f"<div class='row'><span class='n'>{esc(r.get('ticker'))} · {esc(UI.short_name(r.get('company'), 24))}</span>"
                  f"<span class='a' style='color:{UP}'>{usd(r.get('value'))}</span></div>"
                  f"<div class='sm-ins'>내부자 {_int(r.get('n_insiders'))}명 동시 매수 · 지분 {esc(r.get('own_chg'))} · "
                  f"공시 {pd.Timestamp(r.get('filed')).strftime('%m/%d %H:%M') if _ok(r.get('filed')) and pd.notna(r.get('filed')) else '-'}</div>")
    bought = _df(data.get("bought"))
    us13 = ""
    if not bought.empty:
        for r in bought.head(3).itertuples():
            us13 += (f"<div class='row'><span class='n'>{esc(r.ticker)} · {esc(UI.short_name(r.name, 24))}</span>"
                     f"<span class='a' style='color:{UP}'>{_int(r.n_buys)}명 매수</span></div>")
    nf = "OpenInsider 자료 기다리는 중"
    st.markdown("<div class='sm-grid'>"
                + _top3_card("🇰🇷 외국인이 가장 많이 산 종목", top("외국인"))
                + _top3_card("🇰🇷 기관이 가장 많이 산 종목", top("기관"))
                + f"<div class='sm-card'><h5>🇺🇸 최근 큰 내부자 매수 {badge('live', '공시 직후 반영')}</h5>{us_ins or f'<div class=sub>{nf}</div>'}</div>"
                + f"<div class='sm-card'><h5>🇺🇸 대가들이 많이 산 종목 {badge('delay', '13F 최대 45일 지연')}</h5>"
                  f"{us13 or '<div class=sub>Dataroma 자료 기다리는 중</div>'}</div>"
                + "</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 2. 🇰🇷 외국인 · 기관 수급
# ---------------------------------------------------------------------------

def _kr_rank_chart(rk: dict, inv: str, key: str, drop_etf: bool, n: int = 10):
    b, s = _stocks_only(rk.get("buy"), drop_etf).head(n), _stocks_only(rk.get("sell"), drop_etf).head(n)
    if b.empty and s.empty:
        note(f"{inv} 순위 자료 기다리는 중")
        return
    s = s.sort_values("amount")                     # 가장 많이 판 종목이 맨 아래
    d = pd.concat([b, s.iloc[::-1]]) if not s.empty else b
    vals = (d["amount"] / 1e8).round(0)
    texts = [f"{eok(a)} ({pct(c, 1)})" for a, c in zip(d["amount"], d["chg"])]
    hov = [f"{nm}<br>순매수 {eok(a)}원 · {q:+,.0f}주<br>현재가 {C.fmt_px(p)} ({pct(c)})"
           for nm, a, q, p, c in zip(d["name"], d["amount"], d["qty"].fillna(0), d["price"], d["chg"])]
    fig = hbar(d["name"], vals, [UP if v >= 0 else DOWN for v in vals], texts, d["ticker"], hov, unit="억")
    show_chart(fig, key)


def _kr_table(rk_f: dict, rk_i: dict, mk: str, drop_etf: bool):
    pick = st.radio("표", ["외국인 순매수", "외국인 순매도", "기관 순매수", "기관 순매도"], horizontal=True,
                    key=f"sm_kr_tblpick_{mk}", label_visibility="collapsed")
    rk = rk_f if pick.startswith("외국인") else rk_i
    df = _stocks_only(rk.get("buy" if pick.endswith("매수") else "sell"), drop_etf)
    if df.empty:
        note("데이터 없음")
        return
    rows = [{"_t": r["ticker"], "name": r["name"], "price": r["price"], "chg": r["chg"],
             "amt": eok(r["amount"]) + "원", "amount": r["amount"], "share": r.get("share_of_vol")}
            for r in df.to_dict("records")]
    cols = [{"k": "name", "l": "종목", "t": "name"}, {"k": "amt", "l": "순매수 금액", "t": "text", "a": "r", "sk": "amount"},
            {"k": "price", "l": "현재가", "t": "price"}, {"k": "chg", "l": "등락", "t": "pct"},
            {"k": "share", "l": "거래량 중 비중%", "t": "num", "d": 1}]
    table(f"sm_kr_tbl_{mk}_{pick}", cols, rows, dict(zip(df["ticker"], df["name"])))


_SPOOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="sm-streak")


def _streak_cand(data: dict, mk: str) -> pd.DataFrame:
    rf, ri = _rank(data, "외국인", mk), _rank(data, "기관", mk)
    parts = [_stocks_only(x.get("buy"), True).head(20) for x in (rf, ri)]
    parts = [p for p in parts if not p.empty]
    return pd.concat(parts).drop_duplicates("code") if parts else pd.DataFrame()


def kr_tab(data: dict):
    c1, c2, c3 = st.columns([1.2, 1.6, 1])
    mk = c1.radio("시장", ["KOSPI", "KOSDAQ"], horizontal=True, key="sm_kr_mk", label_visibility="collapsed")
    per = c2.radio("기간", ["오늘", "1주", "1개월", "3개월"], horizontal=True, key="sm_kr_per", label_visibility="collapsed")
    drop_etf = c3.toggle("ETF 제외", value=True, key="sm_kr_etf")
    # 맨 아래 '연속 순매수'(종목 40개 × 수급 조회)를 지금 뒤에서 시작 — 위쪽 차트를 그리는 동안 함께 받아 둔다
    cand = _streak_cand(data, mk)
    stk_fut = _SPOOL.submit(M.kr_streaks, cand) if not cand.empty else None

    if per == "오늘":
        rk_f, rk_i = _rank(data, "외국인", mk), _rank(data, "기관", mk)
    else:
        got = M.gather({"f": (M.kr_rank, "외국인", mk, per, 40), "i": (M.kr_rank, "기관", mk, per, 40)}, 8)
        rk_f, rk_i = got.get("f") or {}, got.get("i") or {}
    meta = rk_f or rk_i
    fr, to = str(meta.get("from") or ""), str(meta.get("to") or "")
    rng = (f"{fr[4:6]}/{fr[6:]}" + (f" ~ {to[4:6]}/{to[6:]}" if to and to != fr else "")) if len(fr) == 8 else ""
    if per == "오늘" and M.kr_session() == "장중":
        kind, label = "live", "실시간 · 장중 잠정치"
    else:
        kind, label = "close", f"장 마감 후 확정 {rng}".strip()
    src(f"출처 <b>네이버페이 증권</b> 투자자별 매매동향 · {mk} · 기간 {esc(rng or per)} · 막대 클릭 = 종목 분석 · "
        "장중 외국인/기관 종목별 수치는 거래소 잠정 집계(장중 수 차례 갱신), 확정치는 장 마감 후", kind, label)

    a, b = st.columns(2)
    with a:
        st.markdown(f"**🌍 외국인** 순매수 <span style='color:{UP}'>■</span> / 순매도 <span style='color:{DOWN}'>■</span> 상위",
                    unsafe_allow_html=True)
        _kr_rank_chart(rk_f, "외국인", f"sm_kr_f_{mk}_{per}", drop_etf)
    with b:
        st.markdown(f"**🏦 기관** 순매수 <span style='color:{UP}'>■</span> / 순매도 <span style='color:{DOWN}'>■</span> 상위",
                    unsafe_allow_html=True)
        _kr_rank_chart(rk_i, "기관", f"sm_kr_i_{mk}_{per}", drop_etf)
    with st.expander(":material/assignment: 전체 순위 표 (최대 40종목 · ☆ 관심종목 · 더블클릭 = 종목 분석)"):
        _kr_table(rk_f, rk_i, mk, drop_etf)

    # 쌍끌이
    st.markdown(f"<div class='sm-sec'>🤝 쌍끌이 — 외국인 · 기관이 함께 산 종목 ({per})</div>", unsafe_allow_html=True)
    fb, ib = _stocks_only(rk_f.get("buy"), drop_etf), _stocks_only(rk_i.get("buy"), drop_etf)
    both = pd.DataFrame()
    if not fb.empty and not ib.empty:
        both = fb.merge(ib[["code", "amount"]], on="code", suffixes=("_f", "_i"))
        if not both.empty:
            both["sum"] = both["amount_f"] + both["amount_i"]
            both = both.sort_values("sum", ascending=False).head(12)
    if both.empty:
        note("두 주체가 동시에 순매수한 종목이 상위 40위 안에 없습니다 (또는 불러오는 중).")
    else:
        fig = go.Figure()
        cd = [[t] for t in both["ticker"]]
        fig.add_bar(orientation="h", y=both["name"], x=both["amount_f"] / 1e8, name="외국인", marker_color=UP, customdata=cd,
                    hovertemplate="%{y} 외국인 %{x:,.0f}억<extra></extra>")
        fig.add_bar(orientation="h", y=both["name"], x=both["amount_i"] / 1e8, name="기관", marker_color=INST_COLOR, customdata=cd,
                    text=[f"{eok(v)} ({pct(c, 1)})" for v, c in zip(both["sum"], both["chg"])], textposition="outside",
                    cliponaxis=False, hovertemplate="%{y} 기관 %{x:,.0f}억<extra></extra>", textfont=dict(color=TEXT))
        _layout(fig, max(220, 28 * len(both) + 50), legend=True, barmode="stack")
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=0, font=dict(color=MUTED)))
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(ticksuffix="억", range=[0, float(both["sum"].max() / 1e8 * 1.3)])
        show_chart(fig, f"sm_kr_both_{mk}_{per}")

    # 장중 흐름 + 최근 20일
    a, b = st.columns(2)
    with a:
        st.markdown("<div class='sm-sec'>⏱️ 장중 누적 순매수 흐름</div>", unsafe_allow_html=True)
        intra = M.kr_flow_intraday(mk)
        if intra is None or intra.empty:
            note("장중 데이터 자료 기다리는 중")
        else:
            fig = go.Figure()
            for nm, c in (("외국인", UP), ("기관", INST_COLOR), ("개인", "#9AA0B4")):
                fig.add_scatter(x=intra.index, y=intra[nm] / 1e8, name=nm, mode="lines", line=dict(color=c, width=2),
                                hovertemplate=f"{nm} %{{y:,.0f}}억<extra></extra>")
            _layout(fig, 300, legend=True, hovermode="x unified")
            fig.update_layout(legend=dict(orientation="h", y=1.1, x=0, font=dict(color=MUTED)))
            fig.update_yaxes(ticksuffix="억", tickfont=dict(color=MUTED, size=11))
            fig.update_xaxes(tickformat="%H:%M")
            st.plotly_chart(fig, width="stretch", config=_PLOT_CFG, key=f"sm_kr_intra_{mk}")
            last = intra.iloc[-1]
            src(f"{mk} · {intra.index[-1]:%m/%d %H:%M} 기준 외국인 <b style='color:{col(last['외국인'])}'>{eok(last['외국인'])}</b> · "
                f"기관 <b style='color:{col(last['기관'])}'>{eok(last['기관'])}</b> · 1분 단위",
                "live" if M.kr_session() == "장중" else "close", "실시간" if M.kr_session() == "장중" else "지난 장")
    with b:
        st.markdown("<div class='sm-sec'>📊 최근 20거래일 시장 수급</div>", unsafe_allow_html=True)
        dd = data.get(f"daily_{mk}")
        if not isinstance(dd, pd.DataFrame) or dd.empty:
            dd = M.kr_flow_daily(mk, 20)
        if dd is None or dd.empty:
            note("일별 수급 자료 기다리는 중")
        else:
            x = dd.index.strftime("%m/%d")
            fig = go.Figure()
            fig.add_bar(x=x, y=dd["외국인"] / 1e8, name="외국인", marker_color=UP, hovertemplate="%{x} 외국인 %{y:,.0f}억<extra></extra>")
            fig.add_bar(x=x, y=dd["기관"] / 1e8, name="기관", marker_color=INST_COLOR, hovertemplate="%{x} 기관 %{y:,.0f}억<extra></extra>")
            _layout(fig, 300, legend=True, barmode="group")
            fig.update_layout(legend=dict(orientation="h", y=1.1, x=0, font=dict(color=MUTED)))
            fig.update_yaxes(ticksuffix="억", tickfont=dict(color=MUTED, size=11))
            st.plotly_chart(fig, width="stretch", config=_PLOT_CFG, key=f"sm_kr_daily_{mk}")
            sf, si = dd["외국인"].sum(), dd["기관"].sum()
            src(f"20일 누적 외국인 <b style='color:{col(sf)}'>{eok(sf)}</b> · 기관 <b style='color:{col(si)}'>{eok(si)}</b> · "
                f"연기금 {eok(dd['연기금'].sum()) if '연기금' in dd else '-'}", "close", "장 마감 후")

    # 연속 순매수
    st.markdown("<div class='sm-sec'>🔥 외국인 · 기관 연속 순매수 (오늘 상위 종목 중)</div>", unsafe_allow_html=True)
    if stk_fut is None:
        note("오늘 순위를 불러오지 못해 계산할 수 없습니다.")
        return
    try:
        stk = stk_fut.result(timeout=40)
    except Exception:  # noqa: BLE001
        stk = None
    if stk is None or stk.empty:
        note("종목별 수급 자료 기다리는 중")
        return
    stk = stk[(stk["f_streak"] >= 2) | (stk["i_streak"] >= 2)].head(20)
    if stk.empty:
        note("2일 이상 연속 순매수 중인 종목이 없습니다.")
        return
    rows = [{"_t": r["ticker"], "name": r["name"], "f": r["f_streak"], "i": r["i_streak"], "both": r["both"],
             "price": r.get("price") or r.get("close"), "chg": r.get("chg")} for r in stk.to_dict("records")]
    cols = [{"k": "name", "l": "종목", "t": "name"}, {"k": "both", "l": "동반(일)", "t": "num", "d": 0},
            {"k": "f", "l": "외국인(일)", "t": "num", "d": 0}, {"k": "i", "l": "기관(일)", "t": "num", "d": 0},
            {"k": "price", "l": "현재가", "t": "price"}, {"k": "chg", "l": "등락", "t": "pct"}]
    table(f"sm_kr_streak_{mk}", cols, rows, dict(zip(stk["ticker"], stk["name"])),
          hint="연속 일수 = 일별 확정치 기준(오늘 장중분 제외될 수 있음) · ☆ 관심종목 · 더블클릭 = 종목 분석")
    src("출처 <b>네이버 증권</b> 종목별 투자자 동향(일별, 30분 캐시)", "close", "장 마감 후")


# ---------------------------------------------------------------------------
# 3. 🇺🇸 내부자 매수
# ---------------------------------------------------------------------------

def insider_tab(data: dict):
    ins = data.get("insider")
    if ins is None:
        ins = {}
    cl, tb = _df(ins.get("cluster")), _df(ins.get("top"))
    src("출처 <b>OpenInsider</b> (SEC Form 4) · 임원·이사가 <b>자기 돈으로 장내 매수</b>한 공시 · 공시 후 수 분 내 반영 · 30분 캐시",
        "live", "공시 후 수 분")
    if cl.empty and tb.empty:
        note("OpenInsider 응답 없음 (느릴 때는 30분간 쉬었다가 자동 재시도합니다). 잠시 후 새로고침해 주세요.")
        return
    wk = tb.copy()
    k = [("이번 주 임원 매수", f"{len(wk)}건" if not wk.empty else "-", f"합계 {usd(wk['value'].sum())}" if not wk.empty else "불러오는 중"),
         ("클러스터 매수 종목", f"{cl['ticker'].nunique()}개" if not cl.empty else "-", "여러 내부자가 동시 매수"),
         ("최대 단일 매수", usd(wk["value"].max()) if not wk.empty else "-",
          f"{wk.iloc[0]['ticker']} · {M.title_ko(wk.iloc[0].get('title'))}" if not wk.empty else "")]
    st.markdown("<div class='sm-grid g3'>" + "".join(
        f"<div class='sm-card'><div class='l'><span>{esc(a)}</span></div><div class='v' style='color:{UP}'>{esc(b)}</div>"
        f"<div class='sub'>{esc(c)}</div></div>" for a, b, c in k) + "</div>", unsafe_allow_html=True)

    a, b = st.columns(2)
    with a:
        st.markdown("**💰 이번 주 임원 매수 금액 TOP** (종목별 합계)")
        if wk.empty:
            note("이번 주 임원 매수 목록 자료 기다리는 중")
        else:
            g = (wk.groupby("ticker").agg(company=("company", "first"), value=("value", "sum"), n=("insider", "nunique"),
                                          title=("title", "first"), price=("price", "last"))
                 .sort_values("value", ascending=False).head(12).reset_index())
            hov = [f"{t} · {c}<br>{usd(v)} · {n}명 · {M.title_ko(ti)}<br>평균 매수가 ${p:,.2f}" if _ok(p) else f"{t} · {c}"
                   for t, c, v, n, ti, p in zip(g["ticker"], g["company"], g["value"], g["n"], g["title"], g["price"])]
            fig = hbar(g["ticker"], g["value"] / 1e6, [UP] * len(g),
                       [f"{usd(v)} · {M.title_ko(ti).split(' · ')[0]}" for v, ti in zip(g["value"], g["title"])],
                       g["ticker"], hov, unit="M")
            show_chart(fig, "sm_us_ins_top")
    with b:
        st.markdown("**👥 최근 클러스터 매수** (여러 내부자 동시 매수, 최신 공시순)")
        if cl.empty:
            note("클러스터 매수 자료 기다리는 중")
        else:
            rec = cl.sort_values("filed", ascending=False).drop_duplicates("ticker").head(8)
            ind_ko = _ko(tuple(rec["industry"].fillna("").astype(str))) if "industry" in rec else [""] * len(rec)
            cards = ""
            for (_, r), ik in zip(rec.iterrows(), ind_ko):
                filed = r["filed"].strftime("%m/%d %H:%M") if pd.notna(r.get("filed")) else "-"
                cards += (f"<div class='row'><span class='n'>{esc(r['ticker'])} · {esc(r.get('company'))}</span>"
                          f"<span class='a' style='color:{UP}'>{usd(r.get('value'))}</span></div>"
                          f"<div class='sm-ins'>{esc(ik)} · 내부자 {_int(r.get('n_insiders'))}명 · 지분 {esc(r.get('own_chg'))} · 공시 {filed}</div>")
            st.markdown(f"<div class='sm-card'>{cards}</div>", unsafe_allow_html=True)

    with st.expander(":material/assignment: 전체 목록 (☆ 관심종목 · 더블클릭 = 종목 분석)"):
        pick = st.radio("목록", ["이번 주 임원 대량 매수", "클러스터 매수"], horizontal=True, key="sm_us_ins_pick",
                        label_visibility="collapsed")
        d = wk if pick.startswith("이번") else cl
        if d.empty:
            note("데이터 없음")
        else:
            rows = [{"_t": r["ticker"], "ticker": r["ticker"], "name": r.get("company"),
                     "who": M.title_ko(r.get("title")) if "title" in d else f"{_int(r.get('n_insiders'))}명",
                     "val": usd(r.get("value")), "value": r.get("value"), "price": r.get("price"),
                     "own": r.get("own_chg"), "filed": r["filed"].strftime("%m/%d %H:%M") if pd.notna(r.get("filed")) else ""}
                    for r in d.head(100).to_dict("records")]
            cols = [{"k": "ticker", "l": "티커", "t": "tk"}, {"k": "name", "l": "회사", "t": "name"},
                    {"k": "who", "l": "직책/인원", "t": "text"}, {"k": "val", "l": "매수 금액", "t": "text", "a": "r", "sk": "value"},
                    {"k": "price", "l": "매수가($)", "t": "price"}, {"k": "own", "l": "지분 증가", "t": "text"},
                    {"k": "filed", "l": "공시", "t": "text"}]
            table(f"sm_us_ins_tbl_{pick}", cols, rows, dict(zip(d["ticker"], d.get("company", d["ticker"]))))
            C.csv_button(d, "내부자매수", key=f"sm_us_ins_csv_{pick}")


# ---------------------------------------------------------------------------
# 4. 🇺🇸 13F 대가
# ---------------------------------------------------------------------------

def _manager_holdings():
    mg = D.dataroma_managers()
    if mg is None or mg.empty:
        note("매니저 목록 자료 기다리는 중")
        return
    names = mg["name"].tolist()
    sel = st.selectbox("투자자", names, index=next((i for i, n in enumerate(names) if "Buffett" in n), 0), key="sm_13f_mgr")
    h = D.dataroma_holdings(mg.loc[mg["name"] == sel, "code"].iloc[0])
    if h is None or h.empty:
        note("보유 종목 자료 기다리는 중")
        return
    h = h.copy()
    h["ticker"] = h["ticker"].astype(str).str.replace(".", "-", regex=False)
    h["vs_rep"] = (h["current_price"] / h["reported_price"] - 1) * 100
    act = {"Buy": "신규 매수", "Add": "추가", "Reduce": "축소", "Sell": "매도"}
    h["act"] = h["activity"].fillna("").map(lambda s: (act.get(s.split(" ")[0], s.split(" ")[0]) + (" " + s.split(" ", 1)[1] if " " in s else "")) if s else "")
    cheap = h[(h["vs_rep"] < 0) & h["activity"].str.startswith(("Buy", "Add"), na=False)]
    if not cheap.empty:
        st.success("🎯 최근 분기에 사고(추가) 지금은 공시 가격보다 싼 종목: " + ", ".join(cheap["ticker"]))
    rows = [{"_t": r["ticker"], "ticker": r["ticker"], "name": r["name"], "w": r["pct_portfolio"], "act": r["act"],
             "val": usd(r["value"]), "value": r["value"], "price": r["current_price"], "vs": r["vs_rep"]}
            for r in h.to_dict("records")]
    cols = [{"k": "ticker", "l": "티커", "t": "tk"}, {"k": "name", "l": "종목", "t": "name"},
            {"k": "w", "l": "비중%", "t": "num", "d": 2}, {"k": "act", "l": "최근 매매", "t": "text"},
            {"k": "val", "l": "평가액", "t": "text", "a": "r", "sk": "value"}, {"k": "price", "l": "현재가", "t": "price"},
            {"k": "vs", "l": "공시가 대비", "t": "pct", "d": 1}]
    table(f"sm_13f_mgr_tbl", cols, rows, dict(zip(h["ticker"], h["name"])))


def f13_tab(data: dict):
    act = _df(data.get("activity"))
    period = act["period"].mode().iloc[0] if not act.empty and "period" in act else "최근 분기"
    src(f"출처 <b>Dataroma</b> (슈퍼인베스터 80여 명의 13F 분기 보고) · 기준 <b>{esc(period)}</b> · 분기 종료 후 45일 안에 공시되므로 "
        "지금의 매매가 아니라 <b>지난 분기에 무엇을 샀는지</b>입니다 · 3시간 캐시", "delay", "13F 최대 45일 지연")
    bought, sold = _df(data.get("bought")), _df(data.get("sold"))
    a, b = st.columns(2)
    with a:
        st.markdown(f"**🟥 가장 많은 대가가 산 종목** (매수한 대가 수)")
        if bought.empty:
            note("Dataroma 자료 기다리는 중")
        else:
            g = bought.head(15)
            hov = [f"{t} · {n}<br>{int(k)}명 매수 · 대가 평균 매입가 ${hp:,.2f} → 현재 ${p:,.2f} ({pct(v, 1)})"
                   if _ok(hp) and _ok(p) else f"{t} · {n}" for t, n, k, hp, p, v in
                   zip(g["ticker"], g["name"], g["n_buys"].fillna(0), g["hold_price"], g["price"], g["vs_hold"])]
            show_chart(hbar(g["ticker"], g["n_buys"], [UP] * len(g),
                            [f"{int(k)}명 · 매입가 대비 {pct(v, 0)}" for k, v in zip(g["n_buys"].fillna(0), g["vs_hold"])],
                            g["ticker"], hov, unit="명"), "sm_13f_buy")
    with b:
        st.markdown(f"**🟦 가장 많은 대가가 판 종목** (매도한 대가 수)")
        if sold.empty:
            note("Dataroma 자료 기다리는 중")
        else:
            g = sold.head(15)
            show_chart(hbar(g["ticker"], g["n_sells"], [DOWN] * len(g),
                            [f"{int(k)}명 · {n[:18]}" for k, n in zip(g["n_sells"].fillna(0), g["name"])],
                            g["ticker"], [f"{t} · {n}" for t, n in zip(g["ticker"], g["name"])], unit="명"), "sm_13f_sell")

    a, b = st.columns(2)
    with a:
        st.markdown("**🆕 이번 분기 신규 편입** (새로 사들인 대가 수)")
        nb = M.dataroma_new_buys(10)
        if nb is None or nb.empty:
            note("자료 기다리는 중")
        else:
            cards = "".join(
                f"<div class='row'><span class='n'>{esc(r.ticker)} · {esc(UI.short_name(r.name, 24))}</span>"
                f"<span class='a' style='color:{UP}'>{int(r.n)}명</span></div>"
                f"<div class='sm-ins'>{esc(r.managers[:110])}{'…' if len(r.managers) > 110 else ''}</div>"
                for r in nb.itertuples())
            st.markdown(f"<div class='sm-card'>{cards}</div>", unsafe_allow_html=True)
    with b:
        st.markdown("**💪 포트폴리오 비중을 가장 크게 늘린 매수**")
        ba = M.dataroma_big_adds(10)
        if ba is None or ba.empty:
            note("자료 기다리는 중")
        else:
            cards = "".join(
                f"<div class='row'><span class='n'>{esc(r.ticker)} · {esc(UI.short_name(r.name, 24))}</span>"
                f"<span class='a' style='color:{UP}'>+{r.port:.1f}%p</span></div>"
                f"<div class='sm-ins'>{esc(r.manager)} · {esc(r.action)}{f' (+{r.pct:.0f}%)' if _ok(r.pct) else ''}</div>"
                for r in ba.itertuples())
            st.markdown(f"<div class='sm-card'>{cards}</div>", unsafe_allow_html=True)

    with st.expander(":material/account_balance: 대가들이 가장 많이 보유한 종목 (Grand Portfolio)"):
        gp = _df(data.get("grand"))
        if gp.empty:
            note("자료 기다리는 중")
        else:
            gp = gp.copy()
            gp["ticker"] = gp["ticker"].astype(str).str.replace(".", "-", regex=False)
            gp["vs"] = (gp["current_price"] / gp["hold_price"] - 1) * 100
            rows = [{"_t": r["ticker"], "ticker": r["ticker"], "name": r["name"], "n": r["n_owners"], "w": r["pct_all_portfolios"],
                     "price": r["current_price"], "vs": r["vs"], "low": r["pct_above_low"]} for r in gp.head(60).to_dict("records")]
            cols = [{"k": "ticker", "l": "티커", "t": "tk"}, {"k": "name", "l": "종목", "t": "name"},
                    {"k": "n", "l": "보유 대가", "t": "num", "d": 0}, {"k": "w", "l": "전체 비중%", "t": "num", "d": 2},
                    {"k": "price", "l": "현재가", "t": "price"}, {"k": "vs", "l": "평균 매입가 대비", "t": "pct", "d": 1},
                    {"k": "low", "l": "52주 저가 대비%", "t": "num", "d": 1}]
            table("sm_13f_grand", cols, rows, dict(zip(gp["ticker"], gp["name"])))
    with st.expander(":material/work: 대가별 포트폴리오 보기"):
        _manager_holdings()


# ---------------------------------------------------------------------------
# 5. 🇺🇸 오늘 큰 돈이 몰린 종목
# ---------------------------------------------------------------------------

_STATE = {"REGULAR": ("live", "장중 실시간"), "PRE": ("close", "프리마켓 · 전일 기준"), "PREPRE": ("close", "장 시작 전 · 전일 기준"),
          "POST": ("close", "장 마감 후"), "POSTPOST": ("close", "장 마감 후"), "CLOSED": ("close", "휴장 · 최근 거래일")}


def money_tab(data: dict):
    big = _df(data.get("big"))
    if big.empty:
        big = _df(M.us_big_money())
    state = big["state"].mode().iloc[0] if not big.empty and big["state"].notna().any() else ""
    kind, label = _STATE.get(state, ("close", "최근 거래일"))
    src("출처 <b>Yahoo Finance</b> 거래 활발 종목 (시총 50억$ 이상) · 기관 매매 자체가 아니라 <b>큰 돈이 몰린 흔적</b>(거래대금 · "
        "평소 대비 거래량)으로 본 간접 지표 · 2분 캐시", kind, label)
    if big.empty:
        note("Yahoo 응답 없음 — 잠시 후 새로고침해 주세요.")
        return
    a, b = st.columns(2)
    with a:
        st.markdown("**💵 거래대금 TOP** (가격 × 거래량)")
        g = big.head(15)
        show_chart(hbar(g["ticker"], g["dollar_vol"] / 1e9, [col(c) for c in g["chg"]],
                        [f"{usd(v)} · {pct(c, 1)}" for v, c in zip(g["dollar_vol"], g["chg"])], g["ticker"],
                        [f"{t} · {n}<br>{usd(v)} · {pct(c)} · 평소의 {r:.1f}배" if _ok(r) else f"{t} · {n}"
                         for t, n, v, c, r in zip(g["ticker"], g["name"], g["dollar_vol"], g["chg"], g["vol_ratio"])], unit="B"),
                   "sm_us_dv")
    with b:
        st.markdown("**🚨 평소보다 거래량이 폭증한 대형주** (오늘 ÷ 3개월 평균)")
        s = big[big["vol_ratio"] >= 1.5].sort_values("vol_ratio", ascending=False).head(15)
        if s.empty:
            note("평소 대비 1.5배 이상 거래된 대형주가 아직 없습니다.")
        else:
            show_chart(hbar(s["ticker"], s["vol_ratio"], [col(c) for c in s["chg"]],
                            [f"{r:.1f}배 · {pct(c, 1)}" for r, c in zip(s["vol_ratio"], s["chg"])], s["ticker"],
                            [f"{t} · {n}<br>거래대금 {usd(v)} · {pct(c)}" for t, n, v, c in
                             zip(s["ticker"], s["name"], s["dollar_vol"], s["chg"])], unit="x"), "sm_us_vr")
    with st.expander(":material/assignment: 전체 표 (☆ 관심종목 · 더블클릭 = 종목 분석)"):
        rows = [{"_t": r["ticker"], "ticker": r["ticker"], "name": r["name"], "price": r["price"], "chg": r["chg"],
                 "dv": usd(r["dollar_vol"]), "dollar_vol": r["dollar_vol"], "vr": r["vol_ratio"]} for r in big.head(80).to_dict("records")]
        cols = [{"k": "ticker", "l": "티커", "t": "tk"}, {"k": "name", "l": "종목", "t": "name"},
                {"k": "price", "l": "현재가", "t": "price"}, {"k": "chg", "l": "등락", "t": "pct"},
                {"k": "dv", "l": "거래대금", "t": "text", "a": "r", "sk": "dollar_vol"}, {"k": "vr", "l": "평소 대비(배)", "t": "num", "d": 1}]
        table("sm_us_big_tbl", cols, rows, dict(zip(big["ticker"], big["name"])))


# ---------------------------------------------------------------------------
# 진입점
# ---------------------------------------------------------------------------

def _refresh():
    for fn in (M.kr_flow_now, M.kr_flow_daily, M.kr_flow_intraday, M.kr_rank, M.us_big_money):
        try:
            fn.cache_clear()
        except Exception:  # noqa: BLE001
            pass
    from .. import swr as SWR
    SWR._store.pop("smart_data", None)      # noqa: SLF001 — 누른 사람은 새로 받은 값을 봐야 함


def render():
    st.markdown(_CSS, unsafe_allow_html=True)
    now = M.now_kst()
    ses = M.kr_session()
    h1, h2 = st.columns([5, 1])
    h1.markdown(f"<div class='sm-head'><h2>{__import__('bottomfinder.theme', fromlist=['icon']).icon('psychology', '#CE93D8')} 스마트머니</h2><span class='s'>누가 · 무엇을 · 얼마나 사고 있나 — "
                f"{now:%m/%d %H:%M} KST · 한국 시장 {ses}</span></div>", unsafe_allow_html=True)
    if h2.button(":material/refresh: 새로고침", key="sm_refresh", width="stretch"):
        _refresh()

    from .. import lazy as LZ
    got, pending = LZ.gather("smart", {"d": ("smart_data", _collect_new, 55, 900)}, wait=1.0)     # 지난 결과(최대 15분)는 바로 · 없으면 뒤에서
    if pending:
        st.info("수급 자료를 모으는 중이에요. 다 되면 저절로 보여요. (보통 10초 안)")
        return
    data = got["d"] or {}
    try:
        summary(data)
    except Exception as e:  # noqa: BLE001  — 요약 카드 오류가 아래 탭까지 막지 않게
        st.caption(f"요약 카드를 만들지 못했어요 ({type(e).__name__}) — 아래 탭에서 자세히 볼 수 있어요.")

    t1, t2, t3, t4 = st.tabs(["한국 외국인·기관 수급", "미국 내부자 매수", "미국 13F 대가", "미국 오늘 큰 돈"])
    for tab, fn in ((t1, kr_tab), (t2, insider_tab), (t3, f13_tab), (t4, money_tab)):
        with tab:
            try:
                fn(data)
            except Exception as e:  # noqa: BLE001  — 한 구역 오류가 화면 전체를 멈추지 않게
                st.warning(f"이 구역을 그리는 중 문제가 생겼습니다: {e}")
    st.caption("한국 수급은 거래소 집계(외국인·기관 장중 수치는 잠정치), 미국은 실시간 기관 체결 데이터가 무료로 없어 "
               "내부자 공시 · 13F · 거래대금으로 대신 보여 줍니다. 투자 권유가 아닙니다.")

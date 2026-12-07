"""🧮 얼마나 살까 — 손절가 기준 매수 수량 계산기 (홈 · 단타 · 종목 분석이 함께 씀).

규칙 (전문가들이 쓰는 '고정 비율 위험' 방식)
  1회 허용 손실 = 총 투자금 × 위험 %  (기본값은 시장 신호등: 🟢 1% · 🟡 0.5% · 🔴 0.25%)
  수량 = 1회 허용 손실 ÷ (매수가 − 손절가)
  단, 한 종목에 총 투자금의 '최대 비중'(기본 25%)을 넘게 넣지 않는다.
총 투자금은 원화로 입력하고 기기별 설정에 저장한다. 미국 주식·코인은 환율로 바꿔 계산한다.
"""
from __future__ import annotations

import math

import streamlit as st

from . import data as D
from . import userstore as US

RISKS = [0.25, 0.5, 1.0, 1.5, 2.0]
CAPS = [10, 15, 20, 25, 33, 50, 100]


def market_of(ticker: str, hint: str | None = None) -> str:
    if hint in ("us", "kr", "crypto"):
        return hint
    t = (ticker or "").upper()
    if t.endswith((".KS", ".KQ")) or (t.isdigit() and len(t) == 6):
        return "kr"
    if t.endswith(("-USD", "-KRW", "USDT")):
        return "crypto"
    return "us"


def _fx() -> float:
    try:
        v = D.fx_rate("USD", "KRW")
        return float(v) if v and v > 500 else 1400.0
    except Exception:  # noqa: BLE001
        return 1400.0


def _won(v: float) -> str:
    a = abs(v)
    s = "-" if v < 0 else ""
    if a >= 1e8:
        return f"{s}{a / 1e8:,.2f}억원"
    if a >= 1e4:
        return f"{s}{a / 1e4:,.0f}만원"
    return f"{s}{a:,.0f}원"


def _px(v: float, mk: str) -> str:
    if mk == "kr":
        return f"{v:,.0f}원"
    return f"${v:,.2f}" if v >= 1 else f"${v:,.6f}"


def _save(key: str, field: str):
    v = st.session_state.get(key)
    if isinstance(v, str):                      # 금액 칸(쉼표 글자) → 숫자
        from .ui import _money_parse
        v = _money_parse(v)
    if v is not None:
        US.set_setting(field, v)


def calc(capital_krw: float, risk_pct: float, cap_pct: float, entry: float, stop: float, mk: str, fx: float) -> dict | None:
    """순수 계산 (테스트용으로 분리). 금액은 그 종목 통화."""
    if not (entry > 0 and stop > 0 and stop < entry and capital_krw > 0):
        return None
    cap_cur = capital_krw if mk == "kr" else capital_krw / fx
    per = entry - stop
    q_risk = cap_cur * risk_pct / 100 / per
    q_cap = cap_cur * cap_pct / 100 / entry
    q = min(q_risk, q_cap)
    q = math.floor(q) if mk != "crypto" else math.floor(q * 10000) / 10000
    return {"q": q, "limited": q_cap < q_risk, "cost": q * entry, "loss": q * per, "cap_cur": cap_cur,
            "stop_pct": per / entry * 100, "weight": q * entry / cap_cur * 100 if cap_cur else 0}


def render(entry: float | None, stop: float | None, target: float | None = None, ticker: str = "", market: str | None = None,
           key: str = "sz", light_color: str | None = None, editable: bool = True):
    """계산기 화면. entry/stop/target 은 미리 채울 값 (사용자가 바꿀 수 있음)."""
    mk = market_of(ticker, market)
    s = US.get("settings", {}) or {}
    dflt_risk = {"g": 1.0, "y": 0.5, "r": 0.25}.get(light_color or "", s.get("risk_pct", 1.0))
    c1, c2, c3 = st.columns([1.4, 1, 1])
    k_cap, k_risk, k_max = f"{key}_cap", f"{key}_risk", f"{key}_maxw"
    mx0 = int(s.get("max_weight") or 25)
    from .ui import money_input
    try:
        cap0 = float(str(s.get("capital_krw") or 10_000_000).replace(",", ""))
    except ValueError:
        cap0 = 10_000_000.0
    cap = money_input(c1, "총 투자금 (원)", cap0, k_cap, on_change=_save, args=(k_cap, "capital_krw"),
                      help="주식에 쓸 전체 돈. 숫자만 넣으면 쉼표가 자동으로 들어갑니다. 이 기기에 저장됩니다.")
    risk = c2.selectbox("1번에 잃어도 되는 돈", RISKS, index=RISKS.index(dflt_risk) if dflt_risk in RISKS else 2, key=k_risk,
                        format_func=lambda x: f"총액의 {x:g}%",
                        help="손절가에 닿았을 때 잃는 돈. 전문가들은 보통 0.5~1%. 시장 신호등 색에 맞춰 기본값이 바뀝니다.")
    mx = c3.selectbox("한 종목 최대 비중", CAPS, index=CAPS.index(mx0) if mx0 in CAPS else 3,
                      key=k_max, format_func=lambda x: f"{x}%", on_change=_save, args=(k_max, "max_weight"),
                      help="손절 폭이 아주 좁아도 한 종목에 이 이상은 넣지 않습니다.")
    if editable:
        d1, d2, d3 = st.columns(3)
        dec = 0 if mk == "kr" else (6 if (entry or 0) and float(entry) < 1 else 2)
        entry = money_input(d1, "매수가", float(entry) if entry else None, f"{key}_e", decimals=dec)
        stop = money_input(d2, "손절가", float(stop) if stop else None, f"{key}_s", decimals=dec)
        target = money_input(d3, "목표가 (선택)", float(target) if target else None, f"{key}_t", decimals=dec) or None
    fx = _fx() if mk != "kr" else 1.0
    r = calc(cap, risk, mx, float(entry or 0), float(stop or 0), mk, fx)
    if not r:
        st.caption("매수가 · 손절가(매수가보다 낮게) · 총 투자금을 넣으면 살 수량을 계산합니다.")
        return None
    unit = "주" if mk != "crypto" else "개"
    qtxt = f"{r['q']:,.0f}{unit}" if mk != "crypto" else f"{r['q']:,.4f}{unit}"
    to_won = (lambda v: _won(v)) if mk == "kr" else (lambda v: f"{_px(v, mk)} (약 {_won(v * fx)})")
    gain = ""
    if target and target > entry and r["q"]:
        g = r["q"] * (target - entry)
        gain = (f"<div>🎯 목표가에 팔면 <b style='color:#00E676'>+{to_won(g)}</b> "
                f"(손익비 {(target - entry) / (entry - stop):.1f} : 1)</div>")
    warn = ""
    if r["stop_pct"] > 15:
        warn = "<div style='color:#FFB74D'>⚠️ 손절 폭이 15%보다 넓습니다. 더 가까운 손절가가 있는 자리를 기다리는 편이 좋아요.</div>"
    if r["q"] <= 0:
        warn += "<div style='color:#FFB74D'>⚠️ 총 투자금에 비해 1주 가격이 커서 살 수 없습니다. 위험 %나 투자금을 늘려 보세요.</div>"
    st.markdown(
        f"<div style='background:#131722;border:1px solid #2A2E39;border-radius:12px;padding:12px 14px;line-height:1.75;font-size:14px'>"
        f"<div style='font-size:17px'>👉 <b style='color:#FFD54F'>{qtxt}</b> 사세요 · 약 {to_won(r['cost'])} "
        f"<span style='color:#8B90A0'>(총 투자금의 {r['weight']:.0f}%)</span></div>"
        f"<div>🛑 손절가({_px(stop, mk)}, −{r['stop_pct']:.1f}%)에 닿으면 <b style='color:#FF8A80'>−{to_won(r['loss'])}</b> "
        f"= 총 투자금의 {r['loss'] / r['cap_cur'] * 100:.2f}%</div>{gain}"
        + (f"<div style='color:#8B90A0;font-size:12.5px'>한 종목 최대 비중 {mx}% 에 걸려 수량을 줄였습니다.</div>" if r["limited"] else "")
        + warn + "</div>", unsafe_allow_html=True)
    if mk != "kr":
        st.caption(f"환율 1달러 = {fx:,.0f}원으로 계산")
    return r

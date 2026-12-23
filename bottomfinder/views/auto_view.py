"""⚡ 단타 → 🤖 자동매매 — 실제 자동매매 프로그램과 같은 5단계 구조를 한 화면에.

① 종목 찾기(유니버스·스캐너) → ② 매수 신호(전략 규칙) → ③ 위험 관리(얼마나 살지·하루 한도·정지 스위치)
→ ④ 주문·청산(모의 — 실제 주문은 내지 않음) → ⑤ 기록·점검(매일 자동 재현 · 성적 · 내 비용 판정)
2026-12-19 · 한국 깊은 하락 출발 반등(kr_gapdn · 전 종목) · 미국 갭 상승 이어가기(us_gap) · 코인 새벽 상승 이어가기(cr_mom) + 세 규칙 한 계좌(combo).
옛 미국 ORB 화면(_us · _today)과 한국·코인 ✅ 화면(_kr_crypto)은 쓰지 않음 (참고용으로 코드만 남김).
"""
from __future__ import annotations

import html

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .. import daytrade_data as DT
from .. import dt_sim as S
from .. import theme as TH
from .. import us_orb as UO

UP, DN, MUTED, TEXT = TH.UP, TH.DOWN, TH.MUTED, TH.TEXT
MK = {"kr": "한국", "us": "미국", "crypto": "코인"}   # 앱 전체 시장 순서 = 한국 · 미국 · 코인

CSS = """<style>
.au-flow{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;margin:6px 0 12px}
@media (max-width:768px){.au-flow{grid-template-columns:1fr 1fr}}
.au-s{background:#131722;border:1px solid #23283A;border-radius:12px;padding:9px 10px;min-width:0}
.au-s .n{font-size:11px;color:#7C8296}.au-s .h{font-weight:800;color:#fff;font-size:13.5px;margin:2px 0 4px}
.au-s .b{font-size:12.5px;color:#C9CDD8;line-height:1.45;overflow-wrap:anywhere}
.au-s.on{border-color:#2E7D32;box-shadow:inset 3px 0 0 #43A047}.au-s.wait{box-shadow:inset 3px 0 0 #FFB300}.au-s.off{box-shadow:inset 3px 0 0 #5B9CFF}
.au-card{background:#131722;border:1px solid #23283A;border-radius:12px;padding:11px 13px;margin:6px 0 10px;font-size:13.5px;line-height:1.6;color:#C9CDD8}
.au-card b{color:#fff}.au-big{font-size:20px;font-weight:800;color:#fff;font-variant-numeric:tabular-nums}
.au-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin:6px 0 10px}
.au-c{background:#131722;border:1px solid #23283A;border-radius:12px;padding:9px 11px}
.au-c .k{color:#7C8296;font-size:12px}.au-c .v{color:#fff;font-size:19px;font-weight:800;font-variant-numeric:tabular-nums;margin-top:2px}
.au-c .s{color:#7C8296;font-size:11.5px;margin-top:2px}
.au-t{width:100%;border-collapse:collapse;font-size:13px;white-space:nowrap}
.au-t th{color:#8B90A0;font-weight:600;text-align:right;padding:6px 8px;border-bottom:1px solid #23283A}
.au-t td{text-align:right;padding:6px 8px;border-bottom:1px solid #1B2030}.au-t td:first-child,.au-t th:first-child{text-align:left}
.au-t tr.me td{background:#151A28;font-weight:700}
.au-h{font-weight:800;font-size:15px;margin:14px 0 4px;color:#fff}
.au-h span{color:#8B90A0;font-size:12px;font-weight:500}
</style>"""


def _c(v: float | None) -> str:
    return MUTED if v is None or abs(v) < 1e-9 else (UP if v > 0 else DN)


def _pct(v: float | None, d: int = 1, sign: bool = True) -> str:
    return "-" if v is None else (f"{v:+.{d}f}%" if sign else f"{v:.{d}f}%")


def _kst(ny: str | None) -> str:
    return S.to_kst(ny, "us")[11:16] if ny else "-"


def _step(n: int, h: str, body: str, state: str = "") -> str:
    return f"<div class='au-s {state}'><div class='n'>{n}단계</div><div class='h'>{h}</div><div class='b'>{body}</div></div>"


def render():
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown("<div class='au-card'>🤖 <b>자동매매 시스템</b> — 실제 자동매매 프로그램과 같은 5단계로 움직여요: "
                "<b>① 종목 찾기 → ② 매수 신호 → ③ 위험 관리 → ④ 주문·청산 → ⑤ 기록·점검</b>. "
                "규칙은 사람이 그때그때 고르지 않고 <b>미리 정해 둔 대로만</b> 매매해요. "
                "이 앱은 <b>모의 매매</b>까지만 해요 — 실제 주문은 내지 않으니, 따라 하려면 증권사 앱에서 직접 주문하세요.</div>",
                unsafe_allow_html=True)
    _combo()
    dm = DT.default_pick_market()                 # 기본 = 지금 열린 시장 (실시간 시그널 탭과 같게)
    st.markdown("<div class='au-h' style='margin-top:18px'>시장별 규칙</div>", unsafe_allow_html=True)
    mk = st.segmented_control("시장", list(MK), default=dm, format_func=lambda k: MK[k], key="au_mk", label_visibility="collapsed") or dm
    _rule(mk)      # 2026-12-18 · 세 시장 모두 11년(코인 2017~) 검증 규칙 · 옛 규칙(ORB · ✅ 추천)은 실시간 시그널 탭에만


# ───────────────────────────── 세 규칙 한 계좌 ─────────────────────────────
def _combo():
    from .. import combo as C
    rs = C.rows()
    if not rs:
        return
    st.markdown("<div class='au-h'>세 규칙을 한 계좌로 <span>· 한국 깊은 하락 출발 반등 + 미국 갭 상승 + 코인 새벽 상승 · 매매 시간이 거의 안 겹쳐 돈이 덜 쉼 · "
                "빚 없음 · 시장별 내 비용 뺀 값</span></div>", unsafe_allow_html=True)
    plan = st.segmented_control("비중", list(C.PLANS), default="기본", key="au_plan", label_visibility="collapsed") or "기본"
    st.caption(f"{plan}: {C.PLAN_NOTE[plan]} · 같은 시각에 여러 종목이면 그 돈을 나눠 사요 · "
               "모의투자 탭(운용 방식 '🤖 자동매매 비중')에서 같은 계산을 원 단위로 볼 수 있어요")
    w = C.PLANS[plan]
    al = C.account(rs, w)
    fin = C.account(rs, w, "2025", "2027")
    if not al:
        return
    cards = [("연 수익률 (전체)", f"<span style='color:{_c(al['ann'])}'>{_pct(al['ann'] * 100, 0)}</span>", f"{al['d0'][:4]}~{al['d1'][:4]} · {al['n']:,}회"),
             ("최대 낙폭", f"<span style='color:{DN}'>{_pct(-al['mdd'] * 100, 0)}</span>", "고점에서 가장 많이 빠졌을 때"),
             ("2025~26 연 수익률", f"<span style='color:{_c(fin.get('ann'))}'>{_pct((fin.get('ann') or 0) * 100, 0)}</span>",
              f"최근 2년 · 한국 규칙은 이 기간도 보고 확인함 · 낙폭 {_pct(-(fin.get('mdd') or 0) * 100, 0)}"),
             ("수익 난 해", f"{sum(1 for v in al['years'].values() if v > 0)}/{len(al['years'])}년",
              " · ".join(f"{y[2:]}년 {v:+.0f}%" for y, v in list(al["years"].items())[-3:]))]
    st.markdown("<div class='au-grid'>" + "".join(f"<div class='au-c'><div class='k'>{k}</div><div class='v'>{x}</div><div class='s'>{v}</div></div>"
                                                   for k, x, v in cards) + "</div>", unsafe_allow_html=True)
    ys = al["years"]
    fig = go.Figure(go.Bar(x=list(ys), y=list(ys.values()), marker_color=[_c(v) for v in ys.values()],
                           text=[f"{v:+.0f}%" for v in ys.values()], textposition="outside", hovertemplate="%{x}년 %{y:+.1f}%<extra></extra>"))
    fig.update_layout(height=230, margin=dict(l=8, r=8, t=26, b=8), template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      title=dict(text="해마다 수익률 (%) · 내 비용 뺀 값", font=dict(size=13)), showlegend=False,
                      yaxis=dict(gridcolor="#1E2433", ticksuffix="%"), xaxis=dict(type="category"))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    worst = min(((y, v) for y, v in ys.items() if y != al["d0"][:4]), key=lambda kv: kv[1], default=("-", 0.0))   # 첫해(몇 달뿐)는 빼고
    st.markdown("<div class='au-card'>⚠️ <b>과거 재현 값이에요 — 앞으로도 같다는 보장은 없어요.</b> 세 규칙 모두 수십만 가지 중에서 골라서 과거가 실제보다 좋게 보일 수 있고, "
                "미국·코인은 지금 살아 있는 종목·코인으로만 시험했어요 (한국은 상장폐지 종목까지 넣어 시험). 그래서 <b>모의투자로도 계속 지켜봐요</b>. "
                "한국 규칙은 <b>09:00 시가(동시호가)</b>에 사는 게 가장 좋아요 — 늦게 살수록 수익이 줄었어요 (예전 한국 규칙 기준 · 거래당 09:00 +0.56% · 09:05 +0.48% · 10:00 +0.10%, 최근 1년 1분봉). "
                f"과거에도 가장 나빴던 해는 <b>{worst[0]}년 {worst[1]:+.1f}%</b>였고, 계좌가 고점보다 <b>{al['mdd'] * 100:.0f}%</b> 빠진 때도 있었어요.</div>",
                unsafe_allow_html=True)


# ───────────────────────────── 시장별 규칙 (한국 · 미국 · 코인) ─────────────────────────────
def _spec(mk: str) -> dict:
    """시장별 규칙 모듈과 화면 문구."""
    if mk == "kr":
        from .. import kr_gapdn as M
        R = M.RULE
        return {"M": M, "rt": M.rt(), "slots": 1, "acc": "한 번에 1종목 · 계좌 전부", "tz": "한국", "period": "2014~22 고르고 · 23~26 확인 (2026-12-23 다시 고른 규칙이라 확인 기간도 완전히 처음 본 것은 아님)",
                "steps": [("종목 찾기", "코스피·코스닥 <b>전 종목</b> (상장폐지 종목까지 넣어 검증) · 1,000원 이상 · 하루 거래대금 50억 원 이상"),
                          ("매수 신호", f"<b>09:00 시가</b>가 어제 종가보다 하루 변동폭의 {-R['z_max']:g}배 넘게 낮게 시작 · 어제도 변동폭의 "
                                    f"{-R['yz_max']:g}배 넘게 떨어짐 · 어제 거래가 평소의 {R['rv_max']:g}배 이하 → 가장 깊게 빠진 <b>1종목</b> "
                                    "(어제보다 28% 넘게 빠져 시작한 하한가 근처 종목은 안 삼 · 2026-12-23 추가)"),
                          ("위험 관리", f"목표 = 매수가 + {R['tgt_atr']:g} ATR · 손절 = 매수가 − {R['stop_atr']:g} ATR · 그날 안에 반드시 정리"),
                          ("주문 · 청산 (모의)", "동시호가(08:30~09:00)에 시가로 매수 · 목표가에 매도 주문 · 손절가에 닿으면 바로 매도 · 둘 다 아니면 15:20 이후 종가에 매도 · 하한가에 묶여 못 판 날은 풀린 뒤 첫 시가에 판 것으로 계산")],
                "wait": "지금 들고 있는 종목은 없어요. 매일 09:00 시가에 조건을 통과한 종목이 있으면 사요.",
                "out": {"TARGET": "목표가", "STOP": "손절", "TIME": "종가 매도", "OPEN": "보유 중"}, "names": M.load().get("names") or {}}
    if mk == "us":
        from .. import us_gap as M
        R = M.RULE
        return {"M": M, "rt": UO.my_rt(), "slots": 1, "acc": "하루 1종목 · 계좌 전부", "tz": "뉴욕", "period": "2016~22 고르고 · 23~24 확인 · 25~26 처음 시험",
                "steps": [("종목 찾기", f"오늘 시가가 어제 종가보다 <b>{R['gap_min']:.0f}% 이상</b> 높게 시작 · $5 이상 · 하루 거래대금 $2천만 이상"),
                          ("매수 신호", f"뉴욕 <b>10:30</b> (한국 00:30 · 서머타임 23:30)에 SPY 가 시가보다 위 · 그 종목이 시가보다 하루 변동폭의 "
                                    f"{R['z_min']}배 넘게 올라 있음 → 변동폭 가장 큰 <b>{R['top']}종목</b>"),
                          ("위험 관리", "손절 = 매수가 − 1 ATR · 목표 = 매수가 + 2 ATR"),
                          ("주문 · 청산 (모의)", f"둘 다 안 걸리면 <b>{R['hold']}거래일 뒤 종가</b>에 매도 (당일 단타가 아니라 짧은 스윙)")],
                "wait": "지금 들고 있는 종목은 없어요. 뉴욕 10:30 (한국 00:30 · 서머타임 23:30)에 조건을 통과한 종목이 있으면 사요.",
                "out": {"STOP": "손절", "TARGET": "목표가", "TIME": "3일 보유 끝", "OPEN": "보유 중"}, "names": {}}
    from .. import cr_mom as M
    R = M.RULE
    return {"M": M, "rt": M.rt(), "slots": 3, "acc": "동시에 최대 3개 · 한 코인에 계좌의 1/3", "tz": "UTC", "period": "2017~22 고르고 · 23~24 확인 · 25~26 처음 시험",
            "steps": [("종목 찾기", f"바이낸스 거래대금 상위 {len(M.COINS)}개 코인 · 하루 거래대금 $2천만 이상 · 어제 종가가 50일 평균 위"),
                      ("매수 신호", f"<b>한국 새벽 1시</b> (UTC 16:00)에 오늘(오전 9시부터) 오른 폭이 하루 변동폭의 {R['z_min']:.0f}배 이상 → "
                                f"평소보다 거래가 많은 순 <b>최대 {R['top']}개</b>"),
                      ("위험 관리", "목표 = 매수가 + 1 ATR · 손절 대신 8시간 시간 손절 (오래 들고 있지 않음)"),
                      ("주문 · 청산 (모의)", "목표가에 매도 주문 · 못 닿으면 <b>한국 오전 9시</b>에 매도")],
            "wait": "지금 들고 있는 코인은 없어요. 매일 한국 새벽 1시에 조건을 통과한 코인이 있으면 사요.",
            "out": {"TARGET": "목표가", "TIME": "8시간 끝", "OPEN": "보유 중"},
            "names": {k.split("-")[0] + "-USD": v for k, v in (S.load().get("names") or {}).items() if k.endswith("-USD")}}


def _rule(mk: str):
    sp = _spec(mk)
    M, rt = sp["M"], sp["rt"]
    js = M.load()
    trades = js.get("trades") or []
    s = M.stats(trades, rt)
    nm = lambda t: sp["names"].get(t) or (t.split("-")[0] if mk == "crypto" else t)  # noqa: E731
    st.markdown(f"<div class='au-h'>{MK[mk]} 규칙: {M.NAME} <span>· 오래 검증 통과 · 모의투자 탭의 {MK[mk]} 기록이 이 규칙</span></div>", unsafe_allow_html=True)
    good = M.ok(trades, rt)
    if not good:
        st.markdown(f"<div class='au-card' style='border-left:3px solid {DN}'><b>자동 정지</b> — 내 비용 {rt:.2f}%를 빼면 이 규칙이 손해라 신호를 내지 않아요. "
                    "⚙️ 설정에서 수수료를 확인하거나 비용이 낮아지면 자동으로 다시 켜져요.</div>", unsafe_allow_html=True)
    live_n = sum(1 for t in trades if t.get("live"))
    st.markdown("<div class='au-flow'>" + "".join(_step(i + 1, h, b, "on") for i, (h, b) in enumerate(sp["steps"]))
                + _step(5, "기록 · 점검", f"매일 아침 자동 재현 · 지금까지 {s.get('n', 0):,}회" + (f" (실시간 {live_n}회)" if live_n else ""), "on")
                + "</div>", unsafe_allow_html=True)
    if s.get("n"):
        yrs = s["years"]
        cards = [("거래당 (내 비용 뺀 값)", f"<span style='color:{_c(s['avg'])}'>{_pct(s['avg'], 2)}</span>", f"비용 전 {_pct(s['gross'], 2)} · 내 비용 {rt:.2f}%"),
                 ("승률", f"{s['win'] * 100:.0f}%", f"{s['n']:,}회"),
                 ("수익 난 해", f"{s['ypos']}/{s['ny']}년", " · ".join(f"{y[2:]}년 {v:+.1f}" for y, v in list(yrs.items())[-3:])),
                 ("검증 방식", "고르기 → 확인 → 최종", sp["period"])]
        st.markdown("<div class='au-grid'>" + "".join(f"<div class='au-c'><div class='k'>{k}</div><div class='v'>{x}</div><div class='s'>{v}</div></div>"
                                                       for k, x, v in cards) + "</div>", unsafe_allow_html=True)
    acc = M.account(trades, rt, sp["slots"])
    if acc:
        st.markdown(f"<div class='au-h'>이 규칙만 따라 했다면 <span>· {sp['acc']} · 칸이 차면 건너뜀 {acc['skipped']}번 · 번 돈 다시 투자 · 내 비용 {rt:.2f}% 뺀 값</span></div>",
                    unsafe_allow_html=True)
        st.markdown("<div class='au-grid'>" + "".join(f"<div class='au-c'><div class='k'>{k}</div><div class='v'>{x}</div><div class='s'>{v}</div></div>" for k, x, v in [
            ("연 수익률", f"<span style='color:{_c(acc['ann'])}'>{_pct(acc['ann'] * 100)}</span>", f"전체 {_pct(acc['tot'] * 100, 0)}"),
            ("최대 낙폭", f"<span style='color:{DN}'>{_pct(-acc['mdd'] * 100)}</span>", "고점에서 가장 많이 빠졌을 때"),
            ("수익 ÷ 최대 낙폭", f"{acc['ann'] / max(acc['mdd'], 1e-3):.2f}", "1 넘으면 양호")]) + "</div>", unsafe_allow_html=True)
        _curve(acc["xs"], acc["ys"])
    # 지금 상태 (보유 중 · 오늘 매수) — 뒤에서 5분마다 계산
    from .. import swr as SWR
    lv = SWR.get(f"rule_live|{mk}", lambda: M.live(4 if mk == "us" else 2), 300, 1800, block=False) or {}
    if good and lv:
        now = lv.get("open", []) + [t for t in lv.get("today", []) if t["out"] != "OPEN"]
        if now:
            rows = "".join(f"<tr><td>{t['d']}</td><td><b>{html.escape(nm(t['t']))}</b></td><td>{_money(mk, t['buy'])}</td>"
                           f"<td>{_money(mk, t['tgt'])}</td><td>{sp['out'].get(t['out'], t['out'])}</td>"
                           f"<td style='color:{_c(t['gross'])}'>{_pct(t['gross'], 2)}</td></tr>" for t in now)
            st.markdown(f"<div class='au-h'>지금 <span>· {sp['tz']} {html.escape(lv.get('now', ''))} 기준</span></div>"
                        "<div style='overflow-x:auto'><table class='au-t'><thead><tr><th>매수일</th><th>종목</th><th>매수</th><th>목표</th><th>상태</th><th>지금 수익(비용 전)</th></tr></thead>"
                        f"<tbody>{rows}</tbody></table></div>", unsafe_allow_html=True)
        else:
            st.markdown(f"<div class='au-card'>{sp['wait']}</div>", unsafe_allow_html=True)
    rec = [t for t in trades if t.get("out") != "OPEN"][-6:][::-1]
    if rec:
        rows = "".join(f"<tr><td>{t['d']}</td><td>{html.escape(nm(t['t']))}</td><td>{_money(mk, t['buy'])}</td>"
                       f"<td>{sp['out'].get(t['out'], t['out'])}</td><td style='color:{_c(t['gross'] - rt)}'>{_pct(t['gross'] - rt, 2)}</td></tr>" for t in rec)
        st.markdown(f"<div style='overflow-x:auto'><table class='au-t'><thead><tr><th>날짜({sp['tz']})</th><th>종목</th><th>매수</th><th>결과</th><th>내 비용 뺀 수익</th></tr></thead>"
                    f"<tbody>{rows}</tbody></table></div>", unsafe_allow_html=True)


# ───────────────────────────── 🇺🇸 미국 ORB ─────────────────────────────
def _today() -> dict | None:
    from .. import swr as SWR
    if SWR.age("orb_today") is None:
        with st.spinner("미국 52종목의 오늘 첫 5분을 모아 신호를 계산하는 중… (처음 1회 10~20초)"):
            return SWR.get("orb_today", UO.today, 60, 900)
    return SWR.get("orb_today", UO.today, 60, 900, block=False)


def _us():
    js = UO.load()
    trades = js.get("trades") or []
    v = UO.verdict(trades)
    now = _today() or {}
    sig = now.get("sig") or {}
    pick = sig.get("pick") or {}
    phase = now.get("phase")
    R = UO.RULE
    # 5단계 지금 상태
    ph_txt = {"before": "09:35 (한국 23:35 · 서머타임 22:35) 신호 대기", "closed": "오늘은 장이 열리지 않아요",
              "holding": "보유 중", "done": "오늘 매매 끝"}.get(phase, "계산 중")
    nc = len(sig.get("cands") or [])
    s1 = f"관심 종목 {len(UO.universe())}개 중 첫 5분에 <b>거래가 평소보다 몰린</b> 종목 → 그중 <b>가장 높게 시작한</b> 1개" + (f" ({nc}개 계산됨)" if nc else "")
    if sig.get("spy_up") is None:
        s2, st2 = ph_txt, "wait"
    elif not sig.get("spy_up"):
        s2, st2 = "SPY 첫 5분 <b>음봉</b> → 오늘은 쉼", "off"
    elif pick:
        s2, st2 = (f"<b>{html.escape(pick['t'])}</b> — 어제보다 {pick.get('gap') or 0:+.1f}% 높게 시작 · "
                   f"거래량 평소의 {float(pick.get('rvol') or 0):.1f}배 · 첫 5분 양봉"), "on"
    else:
        s2, st2 = "조건 통과 종목 없음 → 오늘은 쉼", "off"
    s3 = (f"손절 = 매수가 − 1 ATR{(' = $' + format(pick['stop'], ',.2f')) if pick.get('stop') else ''} · 한 번에 1종목 · "
          f"내 비용 {v['rt']:.2f}% {'✅ 통과' if v['ok'] else '⚠️ 너무 높음'}")
    if pick.get("entry"):
        oc = {"OPEN": "보유 중", "STOP": "손절 매도", "CLOSE": "장 마감 매도"}.get(pick.get("out"), "")
        s4, st4 = (f"09:35 매수 ${pick['entry']:,.2f} → {'지금' if pick.get('out') == 'OPEN' else oc} ${pick['last']:,.2f} "
                   f"<b style='color:{_c(pick['gross'])}'>{_pct(pick['gross'], 2)}</b>"), ("on" if pick.get("out") == "OPEN" else "")
    else:
        s4, st4 = "주문 없음", ""
    s5 = f"매일 아침 자동 재현 · 지금까지 {len(trades)}회 기록" + (f" (실시간 {sum(1 for t in trades if t.get('live'))}회)" if any(t.get("live") for t in trades) else "")
    st.markdown("<div class='au-flow'>" + _step(1, "종목 찾기", s1, "on" if sig.get("cands") else "wait") + _step(2, "매수 신호", s2, st2)
                + _step(3, "위험 관리", s3, "on" if v["ok"] else "wait") + _step(4, "주문 · 청산 (모의)", s4, st4)
                + _step(5, "기록 · 점검", s5, "on") + "</div>", unsafe_allow_html=True)

    # 오늘 신호
    st.markdown(f"<div class='au-h'>📡 오늘 신호 <span>· 뉴욕 {html.escape(now.get('now', '') or '')} · {ph_txt}</span></div>", unsafe_allow_html=True)
    if pick.get("entry"):
        oc = {"OPEN": "지금 보유 중 (장 마감 직전에 팔아요)", "STOP": f"손절가에 매도 (한국 {_kst(pick.get('sell_ts'))})",
              "CLOSE": "장 마감에 매도"}.get(pick.get("out"), "")
        st.markdown(f"<div class='au-card'><span class='au-big'>{html.escape(pick['t'])}</span> &nbsp; "
                    f"<b style='color:{_c(pick['gross'])};font-size:18px'>{_pct(pick['gross'], 2)}</b> <span style='color:{MUTED}'>(비용 전)</span><br>"
                    f"매수 <b>${pick['entry']:,.2f}</b> (뉴욕 09:35 · 한국 {_kst(pick.get('buy_ts'))})"
                    + (f" · 손절 <b>${pick['stop']:,.2f}</b> (−{(1 - pick['stop'] / pick['entry']) * 100:.1f}%)" if pick.get('stop') and pick.get('entry') else "")
                    + f" · {'지금' if pick.get('out') == 'OPEN' else '매도'} <b>${pick['last']:,.2f}</b><br>"
                    f"→ {oc}</div>", unsafe_allow_html=True)
    elif sig.get("reason"):
        st.markdown(f"<div class='au-card'>{html.escape(sig['reason'])}</div>", unsafe_allow_html=True)
    else:
        last = trades[-1] if trades else None
        lt = (f"<br>지난 매매 ({last['d']}): <b>{html.escape(last['t'])}</b> ${last['buy']:,.2f} → ${last['sell']:,.2f} "
              f"({'손절' if last['out'] == 'STOP' else '장 마감'}) <b style='color:{_c(last['gross'])}'>{_pct(last['gross'], 2)}</b> (비용 전)") if last else ""
        st.markdown(f"<div class='au-card'>⏳ {ph_txt}. 뉴욕 09:35(한국 23:35 · 서머타임 22:35)가 지나면 자동으로 오늘 종목을 골라 여기에 보여 드려요.{lt}</div>",
                    unsafe_allow_html=True)
    cands = (sig.get("cands") or [])[:6]
    if cands:
        rows = "".join(f"<tr{' class=me' if pick and c['t'] == pick.get('t') else ''}><td>{html.escape(c['t'])}</td><td>{_pct(c['gap'], 1) if c.get('gap') is not None else '—'}</td>"
                       f"<td>{c['rvol']:.1f}배</td><td>{'양봉' if c['bull'] else '음봉'}</td><td>{'✅' if c['ok'] else '—'}</td></tr>" for c in cands)
        with st.expander(f"오늘 후보 순위 (상위 {len(cands)}개 · 조건 통과 → 갭 큰 순)", expanded=False):
            st.markdown("<table class='au-t'><thead><tr><th>종목</th><th>갭 (어제 종가 대비)</th><th>거래량 (평소 대비)</th><th>첫 5분</th><th>조건</th></tr></thead>"
                        f"<tbody>{rows}</tbody></table>", unsafe_allow_html=True)

    # 내 비용 판정
    be = v["be"]
    rn = UO.ref_note(v)
    if rn:   # 장기 검증 실패 → 참고용
        st.markdown(f"<div class='au-card' style='border-left:3px solid {DN}'><b>{html.escape(rn)}.</b><br>"
                    "아래 기록은 공부용으로만 보시고, 이 신호대로 실제 매매하지 마세요.</div>", unsafe_allow_html=True)
    elif be is not None:
        msg = (f"✅ 내 비용(왕복 <b>{v['rt']:.2f}%</b>)이면 이 전략은 <b>남아요</b> — 본전 비용 {be:.2f}% 보다 충분히 낮아요." if v["ok"] else
               f"⚠️ 내 비용(왕복 <b>{v['rt']:.2f}%</b>)이 너무 높아요 — 이 전략은 거래당 평균 {be:.2f}% 를 벌어서, "
               f"비용이 그보다 크면 <b>손해</b>예요. 수수료 우대(한쪽 0.07% 이하)·달러 보유로 비용을 낮추면 수익 구조가 돼요 → ⚙️ 설정에서 내 비용 입력.")
        st.markdown(f"<div class='au-card'>{msg}</div>", unsafe_allow_html=True)

    # 전체 기간 성적 (내 비용)
    stt = v["st"]
    if stt.get("n"):
        live_n = sum(1 for t in trades if t.get("live"))
        st.markdown(f"<div class='au-h'>{UO.period_info(trades, v['rt'])['label']} 성적 <span>· 내 비용 {v['rt']:.2f}% 뺀 값 · "
                    f"매번 계좌 전부로 1종목 · 번 돈 다시 투자{f' · 실시간 {live_n}회 포함' if live_n else ''}</span></div>", unsafe_allow_html=True)
        cards = [("연 수익률", f"<span style='color:{_c(stt['ann'])}'>{_pct(stt['ann'] * 100)}</span>", f"전체 {_pct(stt['tot'] * 100, 0)}"),
                 ("최대 낙폭", f"<span style='color:{DN}'>{_pct(-stt['mdd'] * 100)}</span>", "고점에서 가장 많이 빠졌을 때"),
                 ("수익 ÷ 최대 낙폭", f"{stt['calmar']:.2f}", "1 넘으면 양호"),
                 ("승률", f"{stt['win'] * 100:.0f}%", f"{stt['n']}회 · 이틀에 한 번꼴"),
                 ("거래당", f"<span style='color:{_c(stt['avg'])}'>{_pct(stt['avg'], 2)}</span>", f"비용 전 {_pct(stt['gross'], 2)}")]
        st.markdown("<div class='au-grid'>" + "".join(f"<div class='au-c'><div class='k'>{k}</div><div class='v'>{x}</div><div class='s'>{s}</div></div>"
                                                       for k, x, s in cards) + "</div>", unsafe_allow_html=True)
        eq, xs, ys = 1.0, [], []
        for t in trades:
            eq *= 1 + (t["gross"] - v["rt"]) / 100
            xs.append(t["d"])
            ys.append((eq - 1) * 100)
        _curve(xs, ys)
        # 비용별
        rows = ""
        lv = sorted(set(UO.RT_LEVELS) | {round(v["rt"], 2)})
        for rt in lv:
            s2 = UO.stats(trades, rt, n_days=UO.n_days(trades))
            me = abs(rt - v["rt"]) < 0.005
            lab = {0.10: "해외 증권사 수준", 0.25: "우대 0.07% + 미끄러짐", 0.35: "우대 0.12%", 0.60: "기본 0.25%"}.get(rt, "")
            rows += (f"<tr{' class=me' if me else ''}><td>{rt:.2f}%{' ← 내 비용' if me else ''} <span style='color:#8B90A0;font-size:11px'>{lab}</span></td>"
                     f"<td style='color:{_c(s2['ann'])}'>{_pct(s2['ann'] * 100)}</td><td style='color:{DN}'>{_pct(-s2['mdd'] * 100)}</td>"
                     f"<td>{s2['calmar']:.2f}</td><td style='color:{_c(s2['avg'])}'>{_pct(s2['avg'], 2)}</td></tr>")
        st.markdown("<div class='au-h'>💸 비용에 따라 이렇게 달라져요 <span>· 같은 신호 · 같은 기간 · 왕복 비용만 다르게</span></div>"
                    "<div style='overflow-x:auto'><table class='au-t'><thead><tr><th>왕복 비용</th><th>연 수익률</th><th>최대 낙폭</th><th>수익÷낙폭</th><th>거래당</th></tr></thead>"
                    f"<tbody>{rows}</tbody></table></div>", unsafe_allow_html=True)
        # 달별
        mon = stt.get("months") or {}
        if mon:
            cells = "".join(f"<div class='au-c' style='padding:6px 8px'><div class='k'>{k[2:].replace('-', '.')}</div>"
                            f"<div style='font-weight:800;color:{_c(x)}'>{_pct(x * 100)}</div></div>" for k, x in sorted(mon.items()))
            pos = sum(1 for x in mon.values() if x > 0)
            st.markdown(f"<div class='au-h'>🗓 달별 <span>· {len(mon)}달 중 {pos}달 수익</span></div>"
                        f"<div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(74px,1fr));gap:5px'>{cells}</div>", unsafe_allow_html=True)
        # 최근 거래
        with st.expander("최근 거래 12번", expanded=False):
            rows = "".join(f"<tr><td>{t['d']}{' 🔴' if t.get('live') else ''}</td><td>{html.escape(t['t'])}</td><td>{_pct(t['gap'], 1) if t.get('gap') is not None else '—'}</td>"
                           f"<td>${t['buy']:,.2f} → ${t['sell']:,.2f}</td><td>{'손절' if t['out'] == 'STOP' else '마감'}</td>"
                           f"<td style='color:{_c(t['gross'] - v['rt'])}'>{_pct(t['gross'] - v['rt'], 2)}</td></tr>" for t in reversed(trades[-12:]))
            st.markdown("<div style='overflow-x:auto'><table class='au-t'><thead><tr><th>날짜</th><th>종목</th><th>갭</th><th>매수 → 매도</th><th>청산</th><th>내 비용 뺀</th></tr></thead>"
                        f"<tbody>{rows}</tbody></table></div>"
                        "<div style='color:#8B90A0;font-size:12px;margin-top:4px'>🔴 = 2년 재현 뒤 앱이 매일 자동으로 이어 붙인 실시간 기록</div>", unsafe_allow_html=True)
    with st.expander("📖 규칙 · 근거 · 한계", expanded=False):
        st.markdown(
            f"**규칙 (뉴욕 09:35 에 한 번 · 한국 23:35, 서머타임 22:35)**\n"
            f"1. **시장 순풍** — SPY(미국 대표 ETF) 첫 5분봉이 양봉인 날만 매매해요. 음봉이면 그날은 쉬어요.\n"
            f"2. **관심주** — 52개 대형·인기 종목 중 첫 5분이 양봉이고, 09:31~09:34 거래량이 지난 14일 같은 시간 평균의 "
            f"**{R['rvol_min']:g}배 이상**인 종목.\n"
            f"3. 그중 **어제 종가보다 가장 높게 시작한(갭이 가장 큰) 1종목**을 09:35 가격에 사요 — 밤사이 좋은 소식이 난 종목일 가능성이 커요.\n"
            f"4. **손절** = 매수가 − 1 ATR(최근 14일 하루 평균 움직임). 안 걸리면 **장 마감 직전**에 팔아요. 목표가는 없어요 "
            f"(오르는 날 끝까지 가져가는 게 핵심).\n\n"
            "**근거** — 미국 연구 논문 *A Profitable Day Trading Strategy For The U.S. Equity Market* (Zarattini · Barbon · Aziz, 2024)의 "
            "'첫 5분 범위 돌파 + 관심주' 전략을 한국 개인 투자 조건(공매도 없이 매수만 · 빚 없이)에 맞췄어요. "
            "2년치 1분봉으로 2,320가지 설정을 시험해, **앞 1년과 뒤 1년 모두 수익**이고 **설정을 조금 바꿔도 수익**인 가운데 값을 골랐어요. "
            "그다음 고르는 기준 · 청산 방식 · 걸러내는 조건 · 종목 수를 3,564가지로 더 시험했는데, 앞 1년에서 가장 좋았던 조합들은 뒤 1년에 오히려 손해였어요 "
            "(과거에 끼워 맞춘 것). 그래서 **하나만** 바꿨어요: 후보 중 '거래량 가장 많은' 대신 **'가장 높게 시작한'** 종목 — "
            "거래량 기준을 1·1.5·2배 어느 것으로 해도, 앞·뒤 1년 모두, 8분기 모두 더 나았어요.\n\n"
            "**같이 시험했지만 안 쓴 것** — SPY 노이즈 영역 모멘텀(같은 연구진, 'Beat the Market'): 매수만 하고 빚 없이 하면 "
            "비용 0 에서도 거의 0 이라 뺐어요. 매달 규칙을 바꾸는 방식도 처음 보는 달에서 손해라 쓰지 않아요.\n\n"
            "**한계** — 2년 재현은 Polygon 1분봉, 앱의 실시간 신호는 Yahoo 1분봉이라 09:30 시작 가격이 가끔 달라요(10번 중 1번꼴로 0.3% 이상). "
            "그래서 갭 순위가 바뀌는 날이 있고, 시험해 보면 실제 성적은 위 재현보다 조금 낮을 수 있어요(거래당 비용 전 약 +0.65% 수준). "
            "52종목 · 2년이라 표본이 크지 않고, 달마다 들쭉날쭉해요(손해 보는 달도 있음). 한 번에 1종목에 전부 넣으면 "
            "최대 낙폭이 커서, 💰 모의 투자에서 '🤖 위험 기준'으로 나눠 사는 것도 비교해 보세요. 과거 성적이 미래 수익을 보장하지 않아요.")


# ───────────────────────────── 🇰🇷 · ₿ ✅ ─────────────────────────────
def _curve(xs: list, ys: list, title: str = "누적 수익률 (%) · 내 비용 뺀 값"):
    """누적 수익률 선 그래프 (한국 · 미국 · 코인 공통)."""
    if not ys:
        return
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=_c(ys[-1]), width=2), hovertemplate="%{x}<br>누적 %{y:+.1f}%<extra></extra>"))
    fig.update_layout(height=220, margin=dict(l=8, r=8, t=26, b=8), template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      title=dict(text=title, font=dict(size=13)), showlegend=False,
                      yaxis=dict(gridcolor="#1E2433", ticksuffix="%"), xaxis=dict(gridcolor="#1E2433"))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


# 한국 · 코인 — 미국과 같은 구성 (💰 모의 투자 기록 = 1년 재현 + 매일 이어 붙인 실시간)
RT_KC = {"kr": {0.20: "우대 수수료", 0.25: "앱 기본", 0.35: "미끄러짐 포함", 0.50: "비싼 수수료"},
         "crypto": {0.10: "해외 거래소 수준", 0.15: "앱 기본", 0.25: "국내 거래소 수준", 0.40: "미끄러짐 포함"}}
OUT_KO = {"T1": "목표", "STOP": "손절", "TIME": "시간"}


def kc_trades(mk: str) -> list[dict]:
    """한국 · 코인 ✅ 거래 → 미국과 같은 형태 {d, t, name, buy, sell, out, gross(비용 전 %), live}."""
    d = S.load()
    names = d.get("names") or {}
    rows = [t for t in d.get("trades", []) + S.live_rows(d) if t["m"] == mk]
    out = [{"d": t["buy_ts"][:10], "ts": t["buy_ts"], "te": t.get("sell_ts") or t["buy_ts"], "t": t["t"], "name": names.get(t["t"], t["t"]), "buy": t["buy"], "sell": t["sell"],
            "out": t["out"], "gross": (t["sell"] / t["buy"] - 1) * 100, "live": bool(t.get("live"))} for t in rows]
    return sorted(out, key=lambda t: t["ts"])


def kc_stats(mk: str, trades: list[dict], rt: float) -> dict:
    """실제 자동매매처럼: 한 번에 1종목 · 계좌 전부 · 번 돈 다시 투자. 들고 있는 동안 온 신호는 건너뜀 (💰 모의 투자 '번 돈 다시 투자'와 같음).
    {n(실제로 산 횟수), skipped, win, avg, gross, tot, ann, mdd, calmar, months, n_days, curve}"""
    if not trades:
        return {"n": 0}
    took, until = [], ""
    for t in trades:
        if until and t["ts"] < until:
            continue
        took.append(t)
        until = t["te"]
    per = UO.stats(took, rt, n_days=1)
    d0, d1 = pd.Timestamp(trades[0]["d"]), pd.Timestamp(trades[-1]["d"])
    nd = (int(np.busday_count(d0.date(), d1.date())) + 1) if mk == "kr" else int(((d1 - d0).days + 1) * 252 / 365)
    acc = UO.stats(took, rt, n_days=max(nd, 1))
    eq, curve = 1.0, []
    for t in took:
        eq *= 1 + (t["gross"] - rt) / 100
        curve.append((t["te"][:16], (eq - 1) * 100))
    return {**acc, "n": per["n"], "skipped": len(trades) - len(took), "win": per["win"], "avg": per["avg"], "gross": per["gross"],
            "n_days": len({t["d"] for t in took}), "curve": curve}


def _money(mk: str, v: float) -> str:
    return f"{v:,.0f}원" if mk == "kr" else (f"${v:,.2f}" if v >= 1 else f"${v:,.4f}")


def _kr_crypto(mk: str):
    from .. import costs as CS
    from .. import swr as SWR
    rule = DT.SURE_RULE.get(mk) or {}
    g = S.guard_state(mk)
    trades = kc_trades(mk)
    rt = float(CS.pct(mk))
    be = float(np.mean([t["gross"] for t in trades])) if trades else None
    ok = bool(be is not None and rt < be * 0.8)
    stt = kc_stats(mk, trades, rt)
    # 오늘 신호: 실시간 시그널 탭과 같은 계산 (기다리지 않음 — 없으면 뒤에서 계산 시작)
    r = SWR.get(f"picks|{mk}", lambda: DT.day_picks(mk), 300, 900, block=False) or {}
    sure = [p for p in (r.get("picks") or []) if p.get("sure")]
    s1 = {"kr": "코스피·코스닥 거래대금 상위 종목을 훑어요", "crypto": "주요 코인 12개를 24시간 훑어요"}[mk] + (f" ({r.get('n_scanned', 0)}개 훑음)" if r and mk == "kr" else "")
    if not r:
        s2, st2 = "계산 중 (잠시 뒤 새로고침)", "wait"
    elif sure:
        s2, st2 = f"<b>{html.escape(sure[0].get('name') or sure[0]['ticker'])}</b> 외 {len(sure) - 1}개" if len(sure) > 1 else f"<b>{html.escape(sure[0].get('name') or sure[0]['ticker'])}</b> ✅ 통과", "on"
    else:
        s2, st2 = "지금 ✅ 조건 통과 종목 없음 → 기다림", "off"
    s3 = f"손절가 · 하루 손실 한도 · 정지 스위치 · 내 비용 {rt:.2f}% {'✅ 통과' if ok else '⚠️ 너무 높음'}"
    s4 = "목표가 · 손절가 · 시간 지나면 정리 (모의)"
    s5 = (f"지금까지 {len(trades)}회 기록 · 최근 20번 평균 {g['avg_r']:+.2f}R · {'정상' if g['on'] else '⚠️ 쉬는 중'}"
          if g.get("avg_r") is not None else f"지금까지 {len(trades)}회 기록")
    st.markdown("<div class='au-flow'>" + _step(1, "종목 찾기", s1, "on" if r else "wait") + _step(2, "매수 신호", s2, st2)
                + _step(3, "위험 관리", s3, "on" if ok else "wait") + _step(4, "주문 · 청산 (모의)", s4, "")
                + _step(5, "기록 · 점검", s5, "on" if g["on"] else "wait") + "</div>", unsafe_allow_html=True)

    # 📡 오늘 신호
    st.markdown(f"<div class='au-h'>📡 지금 신호 <span>· {'한국 장중 09:00~15:30' if mk == 'kr' else '24시간'} · 5분마다 다시 계산</span></div>", unsafe_allow_html=True)
    if sure:
        rows = "".join(f"<tr><td><b>{html.escape(p.get('name') or p['ticker'])}</b></td><td>{_money(mk, p['entry'])}</td>"
                       f"<td style='color:{DN}'>{_money(mk, p['stop'])}</td><td>{_money(mk, p['t1']) if p.get('t1') else '매도 신호까지'}</td>"
                       f"<td>{html.escape(str(p.get('status') or ''))}</td></tr>" for p in sure[:6])
        st.markdown("<div style='overflow-x:auto'><table class='au-t'><thead><tr><th>종목</th><th>매수</th><th>손절</th><th>목표</th><th>상태</th></tr></thead>"
                    f"<tbody>{rows}</tbody></table></div>", unsafe_allow_html=True)
    else:
        last = trades[-1] if trades else None
        lt = (f"<br>지난 매매 ({last['d']}): <b>{html.escape(last['name'])}</b> {_money(mk, last['buy'])} → {_money(mk, last['sell'])} "
              f"({OUT_KO.get(last['out'], last['out'])}) <b style='color:{_c(last['gross'])}'>{_pct(last['gross'], 2)}</b> (비용 전)") if last else ""
        why = "계산 중이에요 — 잠시 뒤 다시 보거나 실시간 시그널 탭을 열어 보세요." if not r else "지금은 ✅ 조건을 통과한 종목이 없어요. 조건이 맞을 때만 사요."
        if not g["on"]:
            why += " (최근 성적이 나빠 정지 스위치가 켜져 있어요 — 💰 모의 투자에서 '정지 스위치'를 켜면 이때 쉬어요.)"
        st.markdown(f"<div class='au-card'>⏳ {why}{lt}</div>", unsafe_allow_html=True)

    # 내 비용 판정
    if be is not None:
        msg = (f"✅ 내 비용(왕복 <b>{rt:.2f}%</b>)이면 이 규칙은 <b>남아요</b> — 거래당 평균 {be:.2f}% 를 벌어서 비용보다 충분히 커요." if ok else
               f"⚠️ 내 비용(왕복 <b>{rt:.2f}%</b>)이 너무 높아요 — 이 규칙은 거래당 평균 {be:.2f}% 를 벌어서, 비용이 그보다 크면 <b>손해</b>예요 → ⚙️ 설정에서 내 비용 확인.")
        st.markdown(f"<div class='au-card'>{msg}</div>", unsafe_allow_html=True)

    if stt.get("n"):
        live_n = sum(1 for t in trades if t["live"])
        st.markdown(f"<div class='au-h'>📊 {trades[0]['d']} ~ {trades[-1]['d']} 성적 <span>· 내 비용 {rt:.2f}% 뺀 값 · 한 번에 1종목 · 계좌 전부 · "
                    f"번 돈 다시 투자 · 들고 있을 때 온 신호 {stt['skipped']}번은 건너뜀{f' · 실시간 {live_n}회 포함' if live_n else ''}</span></div>", unsafe_allow_html=True)
        cards = [("연 수익률", f"<span style='color:{_c(stt['ann'])}'>{_pct(stt['ann'] * 100)}</span>", f"전체 {_pct(stt['tot'] * 100, 0)}"),
                 ("최대 낙폭", f"<span style='color:{DN}'>{_pct(-stt['mdd'] * 100)}</span>", "고점에서 가장 많이 빠졌을 때"),
                 ("수익 ÷ 최대 낙폭", f"{stt['calmar']:.2f}", "1 넘으면 양호"),
                 ("승률", f"{stt['win'] * 100:.0f}%", f"{stt['n']}회 · {stt['n_days']}일에 매매"),
                 ("거래당", f"<span style='color:{_c(stt['avg'])}'>{_pct(stt['avg'], 2)}</span>", f"비용 전 {_pct(stt['gross'], 2)}")]
        st.markdown("<div class='au-grid'>" + "".join(f"<div class='au-c'><div class='k'>{k}</div><div class='v'>{x}</div><div class='s'>{s}</div></div>"
                                                       for k, x, s in cards) + "</div>", unsafe_allow_html=True)
        _curve([c[0] for c in stt["curve"]], [c[1] for c in stt["curve"]])
        # 비용별
        rows = ""
        for lv in sorted(set(RT_KC[mk]) | {round(rt, 2)}):
            s2 = kc_stats(mk, trades, lv)
            me = abs(lv - rt) < 0.005
            rows += (f"<tr{' class=me' if me else ''}><td>{lv:.2f}%{' ← 내 비용' if me else ''} <span style='color:#8B90A0;font-size:11px'>{RT_KC[mk].get(lv, '')}</span></td>"
                     f"<td style='color:{_c(s2['ann'])}'>{_pct(s2['ann'] * 100)}</td><td style='color:{DN}'>{_pct(-s2['mdd'] * 100)}</td>"
                     f"<td>{s2['calmar']:.2f}</td><td style='color:{_c(s2['avg'])}'>{_pct(s2['avg'], 2)}</td></tr>")
        st.markdown("<div class='au-h'>💸 비용에 따라 이렇게 달라져요 <span>· 같은 신호 · 같은 기간 · 왕복 비용만 다르게</span></div>"
                    "<div style='overflow-x:auto'><table class='au-t'><thead><tr><th>왕복 비용</th><th>연 수익률</th><th>최대 낙폭</th><th>수익÷낙폭</th><th>거래당</th></tr></thead>"
                    f"<tbody>{rows}</tbody></table></div>", unsafe_allow_html=True)
        # 달별
        mon = stt.get("months") or {}
        if mon:
            cells = "".join(f"<div class='au-c' style='padding:6px 8px'><div class='k'>{k[2:].replace('-', '.')}</div>"
                            f"<div style='font-weight:800;color:{_c(x)}'>{_pct(x * 100)}</div></div>" for k, x in sorted(mon.items()))
            pos = sum(1 for x in mon.values() if x > 0)
            st.markdown(f"<div class='au-h'>🗓 달별 <span>· 매매한 {len(mon)}달 중 {pos}달 수익</span></div>"
                        f"<div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(74px,1fr));gap:5px'>{cells}</div>", unsafe_allow_html=True)
        # 최근 거래
        with st.expander("최근 거래 12번", expanded=False):
            rows = "".join(f"<tr><td>{t['ts'][:16]}{' 🔴' if t['live'] else ''}</td><td>{html.escape(t['name'])}</td>"
                           f"<td>{_money(mk, t['buy'])} → {_money(mk, t['sell'])}</td><td>{OUT_KO.get(t['out'], t['out'])}</td>"
                           f"<td style='color:{_c(t['gross'] - rt)}'>{_pct(t['gross'] - rt, 2)}</td></tr>" for t in reversed(trades[-12:]))
            st.markdown("<div style='overflow-x:auto'><table class='au-t'><thead><tr><th>매수 시각</th><th>종목</th><th>매수 → 매도</th><th>청산</th><th>내 비용 뺀</th></tr></thead>"
                        f"<tbody>{rows}</tbody></table></div>"
                        "<div style='color:#8B90A0;font-size:12px;margin-top:4px'>🔴 = 1년 재현 뒤 앱이 매일 자동으로 이어 붙인 실시간 기록 · "
                        "시간 = 정해 둔 시간이 지나 정리</div>", unsafe_allow_html=True)
    lim = ("한국은 1년 · 136회라 표본이 크지 않아요. 이기는 비율(약 65%)보다 '거래당 평균'이 비용보다 큰지가 핵심이에요."
           if mk == "kr" else
           "코인 ✅ 는 여러 코인이 동시에 급등하는 드문 날에만 신호가 나서, 1년에 매매한 날이 11일뿐이에요. 하루에 여러 코인을 한꺼번에 사서 "
           "결과가 그날 시장에 크게 좌우돼요 — 표본이 작아 운의 몫이 커요. (2017년부터의 긴 기록을 재현 중이에요: 끝나면 여기 반영)")
    with st.expander("📖 규칙 · 근거 · 한계", expanded=False):
        st.markdown(f"**규칙** — {rule.get('text', '')}\n\n"
                    "**청산** — 목표가에 닿으면 팔고, 손절가를 깨면 팔고, 정해 둔 시간이 지나면 그 가격에 팔아요.\n\n"
                    "**근거** — 앱의 스캐너 신호를 과거 1년 1분봉으로 하나하나 그대로 재현해, **비용을 빼고도 남는 조건**만 ✅ 로 남겼어요. "
                    "규칙을 매달 바꾸는 방식은 처음 보는 달에서 손해라 쓰지 않아요(💰 모의 투자 → '규칙 바꾸기 검증').\n\n"
                    f"**한계** — {lim} 과거 성적이 미래 수익을 보장하지 않아요. 이 앱은 모의 매매까지만 해요.")

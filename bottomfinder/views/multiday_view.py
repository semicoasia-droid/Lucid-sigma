"""⚡ 단타 → 📅 며칠 보유 탭 — 한국 K1 · 비트코인 200일선 (계산은 bottomfinder/multiday.py)."""
from __future__ import annotations

import html

import streamlit as st

from .. import multiday as M

UP, DN, MUTED, CARD, BORDER = "#FF5252", "#4F8BFF", "#9AA4B2", "#131722", "#23283A"

_CSS = f"""<style>
.md-card{{background:{CARD};border:1px solid {BORDER};border-radius:12px;padding:12px 14px;margin:6px 0 10px}}
.md-h{{font-weight:800;font-size:16px;color:#fff;margin-bottom:4px}}
.md-big{{font-size:22px;font-weight:800;margin:4px 0}}
.md-s{{font-size:13px;color:{MUTED};line-height:1.6}}
.md-row{{display:flex;justify-content:space-between;gap:4px 12px;padding:8px 0;border-top:1px solid {BORDER};font-size:14px;line-height:1.5}}
.md-row .n{{font-weight:700;color:#fff;min-width:0}} .md-row .n .md-s{{font-weight:500;color:{MUTED}}} .md-row .r{{text-align:right;font-variant-numeric:tabular-nums;flex-shrink:0;max-width:60%}}
/* 신호 한 줄 = 글 | 작은 '분석 ›' (휴대폰에서도 옆에 붙임 — 버튼이 한 줄을 다 차지하지 않게) */
[data-testid="stHorizontalBlock"]:has(.md-row){{flex-wrap:nowrap !important;gap:8px !important;align-items:center}}
[data-testid="stHorizontalBlock"]:has(.md-row)>[data-testid="stColumn"]:first-child{{flex:1 1 auto !important;min-width:0 !important;width:auto !important}}
[data-testid="stHorizontalBlock"]:has(.md-row)>[data-testid="stColumn"]:last-child{{flex:0 0 auto !important;min-width:0 !important;width:auto !important}}
[class*="st-key-md_"] button{{min-height:30px !important;padding:2px 10px !important;border-radius:8px !important}}
[class*="st-key-md_"] button p{{font-size:12.5px !important;white-space:nowrap}}
@media (max-width:640px){{.md-row{{flex-direction:column}} .md-row .r{{text-align:left;max-width:none}}}}
.md-stat{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-top:6px}}
.md-stat div{{background:#0E1117;border-radius:8px;padding:6px 8px;font-size:12px;color:{MUTED}}}
.md-stat b{{display:block;font-size:16px;color:#fff}}
</style>"""


def esc(x) -> str:
    return html.escape(str(x))


def _pc(x: float | None) -> str:
    if x is None:
        return "-"
    return f"<span style='color:{UP if x > 0 else DN if x < 0 else '#fff'}'>{x:+.2f}%</span>"


def _go(ticker: str):
    st.session_state["page"] = "종목 분석"
    st.session_state["ticker"] = ticker


def _btc():
    b = M.btc_state()
    S = M.BTC_STATS
    if b.get("error"):
        st.warning(b["error"])
        return
    on = b["on"]
    state = (f"<span style='color:{UP}'>🟢 보유 구간 — 비트코인을 들고 있어요</span>" if on
             else f"<span style='color:{DN}'>⚪ 현금 구간 — 팔고 기다려요</span>")
    nxt = (f"하루 종가가 200일 평균 <b>${b['sma']:,.0f}</b> 아래로 내려가면 다음 날 팔아요." if on
           else f"하루 종가가 200일 평균 <b>${b['sma']:,.0f}</b> 위로 올라오면 다음 날 사요.")
    flips = "".join(f"<div class='md-row'><span>{f['date']:%Y-%m-%d}</span><span class='r'>{'🟢 사기' if f['on'] else '⚪ 팔기'} · ${f['price']:,.0f}</span></div>"
                    for f in b["flips"][:5])
    st.markdown(f"""<div class='md-card'><div class='md-h'>₿ 비트코인 — 200일 평균선 위에서만 보유</div>
<div class='md-big'>{state}</div>
<div class='md-s'>{b['asof']:%m/%d} 종가 <b>${b['close']:,.0f}</b> · 200일 평균 ${b['sma']:,.0f} ({b['dist']:+.1f}%) · {b['since']:%Y-%m-%d}부터 이 상태<br>
지금 ${b['live']:,.0f} (평균 대비 {b['live_dist']:+.1f}%) · {nxt}<br>
판단은 하루 1번 — 바이낸스 하루 종가(한국 오전 9시) 기준.</div>
<div class='md-stat'><div>2022~ 이 방식<b>연 {S['cagr22']:.0f}%</b>최대 하락 {S['mdd22']}%</div>
<div>2022~ 그냥 보유<b>연 {abs(S['hold22']):.0f}%</b>최대 하락 {S['hold_mdd22']}%</div>
<div>2015~ 이 방식<b>연 {S['cagr15']:.0f}%</b>최대 하락 {S['mdd15']}%</div>
<div>2015~ 그냥 보유<b>연 {S['hold15']:.0f}%</b>최대 하락 {S['hold_mdd15']}%</div></div>
<div class='md-s' style='margin-top:8px'>오래 보면 수익은 그냥 보유와 비슷하지만, 큰 하락장을 피해서 덜 잃어요. 알트코인 단타 규칙들은 이 방식을 이기지 못했어요.</div>
{('<div class="md-s" style="margin-top:8px"><b>최근 바뀐 날</b></div>' + flips) if flips else ''}</div>""", unsafe_allow_html=True)


def _rows(items, kind):
    for s in items:
        if kind == "today":
            right = f"종가 {s['close']:,.0f}원 · 오늘 {_pc(s['ret1'])}<br><span class='md-s'>목표 = 내일 시가 + {3 * s['atr']:,.0f}원 · 5거래일째 종가 정리</span>"
        elif kind == "open":
            if s["status"] == "buy":
                right = f"내일 시가 매수 · 목표 = 시가 + {3 * s['atr']:,.0f}원"
            else:
                right = (f"{s['day'] + 1}/5일째 · 매수 {s['entry']:,.0f} → 목표 {s['target']:,.0f}<br>"
                         f"<span class='md-s'>지금 {s['now']:,.0f}원 ({_pc(s['pnl'])})</span>")
        else:
            how = "🎯 목표가" if s["status"] == "win" else "⏱ 5일째 종가"
            right = f"{how} · {_pc(s['pnl'])}<br><span class='md-s'>{s['date']:%m/%d} 신호 → {s['exit_date']:%m/%d} 매도</span>"
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        c1.markdown(f"<div class='md-row'><span class='n'>{esc(s['name'])}<br><span class='md-s'>{s['date']:%m/%d} · 20일 평균보다 변동폭 {abs(s['d20']):.1f}배 아래</span></span>"
                    f"<span class='r'>{right}</span></div>", unsafe_allow_html=True)
        c2.button("분석 ›", key=f"md_{kind}_{s['ticker']}_{s['date']:%m%d}", on_click=_go, args=(s["ticker"],), use_container_width=True)


def _kr():
    S = M.K1_STATS
    st.markdown(f"""<div class='md-card'><div class='md-h'>🇰🇷 한국 — 시장이 빠진 날, 원래 강하던 종목이 과하게 빠지면 사기</div>
<div class='md-s'><b>조건 (장 마감 종가 기준 · 모두 충족)</b><br>
① 그날 코스피가 −1% 넘게 하락<br>② 최근 6개월 상승률이 코스피보다 높은 종목<br>
③ 종가가 20일 평균보다 '하루 평균 변동폭'의 3배 넘게 아래 (과하게 빠짐)<br>④ 하루 평균 변동폭이 주가의 4% 이상 · 하루 거래대금 50억원 이상<br>
<b>사고팔기</b> — 다음 날 아침 시가에 사고, 목표가(매수가 + 하루 변동폭의 3배)에 미리 매도 주문을 걸어 둬요.
목표가에 안 닿으면 <b>5거래일째 종가</b>에 팔아요. 손절은 없고, 대신 <b>계좌를 5칸으로 나눠 한 종목에 1칸씩만</b> 넣어요.
같은 날 신호가 5개보다 많으면 많이 빠진 종목부터.</div>
<div class='md-stat'><div>2006~ 이 규칙<b>연 {S['cagr']}%</b>최대 하락 {S['mdd']:.0f}%</div>
<div>2006~ 코스피 보유<b>연 {S['bench']}%</b>최대 하락 {S['bench_mdd']}%</div>
<div>2019~ 이 규칙<b>연 {S['cagr19']}%</b>코스피 연 {S['bench19']}%</div>
<div>거래<b>연 {S['per_year']}회</b>승률 {S['win']:.0%} · 회당 +{S['avg']}%</div></div>
<div class='md-s' style='margin-top:8px'>{S['years_pos']} 수익 · 2008년 금융위기에도 +{S['y2008']:.0f}% (코스피 {S['k2008']:.0f}%).
네이버 공식 일봉 20년 · 대형·거래 많은 {len(M.universe())}종목 · 수수료·세금 0.25% 포함.
※ 지금 상장된 종목으로만 시험해서 실제보다 좋게 나왔을 수 있어요. 과거 성적이 미래 수익을 보장하지 않아요.</div></div>""",
                unsafe_allow_html=True)
    from .. import lazy as LZ
    got, pending = LZ.gather("swing", {"r": ("swing", M.k1_scan_ok, 1200, 7200)}, wait=1.5)      # 지난 결과는 바로 · 없으면 뒤에서 계산하고 도착하면 채움
    if pending:
        st.info("한국 224종목의 일봉을 살펴보는 중이에요. 다 되면 저절로 보여요. (보통 20초 안)")
        return
    r = got["r"] or {"error": "한국 종목 일봉을 받지 못했어요. 잠시 뒤 다시 열어 주세요."}
    if r.get("error"):
        st.warning(r["error"])
        return
    k = r["kospi_ret1"]
    cond = "✔ 신호 조건 충족 (−1% 넘게 하락)" if k <= -1 else "신호 없음 — 코스피가 −1% 넘게 빠진 날에만 신호가 나와요"
    prov = " · <b>장중 잠정</b> (15:30 마감 뒤 확정)" if r["provisional"] else ""
    st.markdown(f"<div class='md-h' style='margin-top:6px'>오늘 신호</div><div class='md-s'>{r['asof']:%m/%d} 코스피 {_pc(k)} — {cond}{prov}</div>",
                unsafe_allow_html=True)
    if r["today"]:
        _rows(r["today"][:8], "today")
        if len(r["today"]) > 5:
            st.caption(f"신호 {len(r['today'])}개 — 자리(5칸)가 모자라면 위에서부터(많이 빠진 순)")
    elif k <= -1:
        st.caption("오늘은 조건을 모두 채운 종목이 없어요.")
    st.markdown("<div class='md-h' style='margin-top:10px'>지금 들고 있을 종목</div>", unsafe_allow_html=True)
    if r["open"]:
        _rows(r["open"], "open")
    else:
        st.caption("없음 — 최근 5거래일 신호가 모두 끝났어요.")
    sm = r["summary"]
    if sm["n"]:
        st.markdown(f"<div class='md-h' style='margin-top:10px'>최근 1년 실제 신호 결과</div>"
                    f"<div class='md-s'>{sm['from']:%Y-%m-%d}부터 {sm['n']}회 · 승률 {sm['win']:.0%} · 회당 {_pc(sm['avg'])} (수수료 포함 · 5칸 규칙대로 고른 거래만)</div>",
                    unsafe_allow_html=True)
        _rows(r["recent"][:10], "done")


def render():
    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown("<div class='md-s'>당일 단타는 수수료 때문에 남는 게 적어서, <b>20년 데이터</b>(한국 224 · 미국 959종목 · 코인 34개)를 "
                "실제 계좌처럼 굴려 보고 <b>며칠 들고 가는 규칙</b>을 찾았어요. 그냥 지수를 사서 들고 있는 것보다 나았던 건 아래 두 가지뿐이에요. "
                "미국은 수수료 0.25%로는 나스닥100·S&P500을 그냥 들고 있는 게 가장 나았어요.</div>", unsafe_allow_html=True)
    _kr()
    _btc()

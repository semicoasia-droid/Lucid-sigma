"""⚡ 단타 → 💰 모의 투자 — 정한 돈으로 자동매매 규칙(한국 깊은 하락 출발 반등 · 미국 갭 상승 · 코인 새벽 상승)을 그대로 따라 했다면?"""
from __future__ import annotations

import datetime as dt
import html

import plotly.graph_objects as go
import streamlit as st

from .. import dt_sim as S

MK = {"all": "전체", "kr": "한국", "us": "미국", "crypto": "코인"}
FLAG = {"kr": "🇰🇷", "us": "🇺🇸", "crypto": "₿"}
MODES = {"combo": "🤖 자동매매 비중 (세 규칙 한 계좌)", "equal": "매번 같은 돈", "compound": "번 돈까지 다시 투자 (복리)", "risk": "🤖 위험 기준 (자동매매식)"}
MODE_HELP = {"combo": "자동매매 탭의 '세 규칙 한 계좌'와 같은 방식이에요. 거래마다 '시장 비중 × 지금 계좌 ÷ 같은 시각에 산 종목 수'만큼 사고, "
                      "번 돈까지 다시 투자해요. 남은 현금까지만 사서 빚은 쓰지 않아요. 한 시장만 고르면 그 시장에 계좌 전부를 써요.",
             "equal": "매 거래를 정한 돈으로 시작해요. 번 돈은 따로 빼 두고, 잃어도 다음엔 다시 정한 돈.",
             "compound": "번 돈까지 계좌에 다시 넣어 다음 거래에 같이 써요 (잃으면 다음 거래 금액도 줄어요).",
             "risk": "자동매매 프로그램의 기본 방식: 손절 한 번에 잃는 돈이 계좌의 정한 % 가 되도록 살 금액을 정해요. "
                     "손절폭이 넓은 종목은 적게, 좁은 종목은 많이 사요 (한 종목 최대 25%). 하루 손실이 손절 3번 금액을 넘으면 그날은 쉬어요."}
OUT_KO = {"T1": "목표가 매도", "SIG": "매도 신호", "STOP": "손절가 매도", "TIME": "마감 정리"}
from .. import theme as TH
UP, DN, MUTED = TH.UP, TH.DOWN, TH.MUTED      # 빨강 = 벌었음 · 파랑 = 잃었음 (앱 전체 같은 규칙)

CSS = """<style>
.sm-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:6px 0 10px}
.sm-c{background:#131722;border:1px solid #23283A;border-radius:12px;padding:10px 12px}
.sm-c{min-width:0}.sm-c .k{color:#7C8296;font-size:12px}.sm-c .v{color:#fff;font-size:clamp(15px,4.2vw,20px);font-weight:800;font-variant-numeric:tabular-nums;margin-top:2px;white-space:nowrap;letter-spacing:-.01em}
.sm-c .s{color:#7C8296;font-size:12px;margin-top:2px}
.sl{background:#131722;border:1px solid #23283A;border-radius:12px;padding:2px 12px;max-height:520px;overflow:auto}
.sr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:center;padding:9px 0;border-bottom:1px dashed #1E2433}
.sr:last-child{border-bottom:none}.sr .l b{display:block;color:#E6E8EE;font-size:14px;overflow-wrap:anywhere}
.sr .l span{display:block;color:#7C8296;font-size:12px;margin-top:2px;overflow-wrap:anywhere}
.sr .r{text-align:right}.sr .r b{font-size:15px;font-variant-numeric:tabular-nums;white-space:nowrap}
.sr .r span{display:block;color:#7C8296;font-size:11px;white-space:nowrap}
.sm-h{color:#fff;font-weight:800;font-size:14px;padding:10px 0 4px;border-bottom:1px solid #23283A;display:flex;justify-content:space-between}
.sm-note{color:#9AA0B4;font-size:13px;line-height:1.6;background:#10141F;border:1px solid #23283A;border-radius:10px;padding:10px 12px;margin:4px 0 10px}
</style>"""


def won(v: float | None, sign: bool = True) -> str:
    if v is None:
        return "-"
    v = round(v)
    s = ("+" if v > 0 else "−" if v < 0 else "") if sign else ("−" if v < 0 else "")
    return f"{s}{abs(v):,.0f}원"


def man(v: float) -> str:
    """1,000만원 · 1억 2,000만원 처럼."""
    v = int(round(v))
    eok, rest = divmod(v, 100_000_000)
    m, w = divmod(rest, 10_000)
    parts = []
    if eok:
        parts.append(f"{eok:,}억")
    if m:
        parts.append(f"{m:,}만")
    if w and not eok:
        parts.append(f"{w:,}")
    return (" ".join(parts) or "0") + "원"


def _mk_of(t: str) -> str:
    return "crypto" if t.endswith("-USD") else "kr" if t.endswith((".KS", ".KQ")) else "us"


def _col(v: float) -> str:
    return UP if v > 0 else DN if v < 0 else MUTED


def _px(v: float, mk: str) -> str:
    return f"{v:,.0f}원" if mk == "kr" else (f"${v:,.2f}" if v >= 1 else f"${v:,.4f}")


def _qty(q: float, mk: str) -> str:
    if mk == "crypto":
        return f"{q:,.6f}".rstrip("0").rstrip(".") + "개"
    return f"{int(q):,}주"


def _cap_value() -> int:
    digits = "".join(ch for ch in str(st.session_state.get("sim_cap_txt", "")) if ch.isdigit())
    v = int(digits) if digits else 10_000_000
    return min(max(v, 10_000), 10_000_000_000)


def _fmt_cap():
    """입력한 숫자를 10,000,000 처럼 쉼표로 다시 보여 준다."""
    st.session_state["sim_cap_txt"] = f"{_cap_value():,}"


def render():
    st.markdown(CSS, unsafe_allow_html=True)
    data = S.load()
    if not data.get("trades"):
        st.info("모의 투자 데이터가 아직 없습니다.")
        return
    st.markdown("<div class='sm-note'>💰 <b>모의 투자</b> — 과거 재현 기간(한국 2014년~ · 미국 2016년~ · 코인 2017년~) 동안 <b>자동매매 규칙</b>(한국 깊은 하락 출발 반등 · 미국 갭 상승 이어가기 · 코인 새벽 상승 이어가기)을 정한 돈으로 그대로 따라 했다면 얼마를 벌었을지 계산해요.<br>"
                "· <b>운용 방식</b>: 기본은 매번 <b>같은 돈</b>으로 사요. '번 돈까지 다시 투자(복리)'나 자동매매 프로그램처럼 '🤖 위험 기준'으로 바꿔 볼 수 있고, "
                "아래 <b>⚖️ 운용 방식 비교</b>에서 어느 방식이 덜 흔들리고 많이 벌었는지 한눈에 비교돼요.<br>"
                "· 주식은 <b>1주 단위</b>로만 사요 (예: 1,000만원으로 400만원짜리는 2주). 1주도 못 사는 비싼 종목은 제외돼요.<br>"
                "· 코인은 소수점으로 살 수 있어서 정한 돈을 전부 써요.<br>"
                "· <b>동시에 들고 있을 종목 수</b>를 고를 수 있어요 (투자금을 똑같이 나눠 삼). 자리가 다 차 있으면 그 신호는 건너뛰어요.<br>"
                "· <b>실시간 누적</b>: 과거 재현 뒤로는 매일 아침 같은 규칙으로 다시 계산한 결과가 계속 이어 붙어요.<br>"
                "· 목표가에 닿으면 목표가에 팔고, 아니면 정한 때에 정리해요 (한국 그날 종가 · 미국 손절 또는 3거래일 뒤 · 코인 8시간 뒤). "
                f"수수료·세금·미끄러짐 포함 (미국은 ⚙️ 설정의 내 비용 · 지금 한 번 사고팔 때 {__import__('bottomfinder.costs', fromlist=['pct']).pct('us'):.2f}%) · "
                "미국 주식·코인은 그 날 환율로 원화 계산.</div>", unsafe_allow_html=True)

    c1, c3 = st.columns([1, 1])
    with c1:
        st.session_state.setdefault("sim_cap_txt", "10,000,000")
        st.text_input("투자금 (원)", key="sim_cap_txt", on_change=_fmt_cap, help="계좌에 넣어 둔 돈. 바꾸면 바로 다시 계산돼요.")
        cap = _cap_value()
        st.caption(f"= {man(cap)}")
    with c3:
        slots = st.selectbox("동시에 들고 있을 종목 수", [1, 2, 3, 5], index=0, key="sim_slots",
                             disabled=st.session_state.get("sim_mode", "combo") == "combo",
                             format_func=lambda k: f"{k}종목 (같은 돈이면 한 종목에 {man(cap / k)})",
                             help="여러 신호가 동시에 나오면 투자금을 나눠 같이 삽니다. 1이면 한 번에 한 종목만.")
    m1, m2, m3 = st.columns([1.3, 1, 1])
    with m1:
        mode = st.selectbox("운용 방식", list(MODES), key="sim_mode", format_func=lambda k: MODES[k],
                            help="\n\n".join(f"**{MODES[k]}** — {v}" for k, v in MODE_HELP.items()))
    kw = {"mode": mode}
    if mode == "combo":
        from .. import combo as C
        with m2:
            plan = st.selectbox("비중", list(C.PLANS), index=list(C.PLANS).index("기본"), key="sim_plan",
                                help="\n\n".join(f"**{k}** — {v}" for k, v in C.PLAN_NOTE.items()))
        kw["weights"] = C.PLANS[plan]
    if mode == "risk":
        with m2:
            kw["risk_pct"] = st.selectbox("손절 한 번에 잃을 돈", [0.5, 1.0, 2.0, 3.0], index=1, key="sim_risk",
                                          format_func=lambda v: f"계좌의 {v:g}% ({man(cap * v / 100)})")
        with m3:
            kw["guard"] = st.toggle("정지 스위치", key="sim_guard",
                                    help="그 시장의 최근 20번 거래 평균이 손해면 잠시 쉬고, 다시 + 가 되면 재개해요. "
                                         "과거 재현에선 오히려 성적이 낮아져서(쉬는 동안 놓친 수익이 더 큼) 기본은 꺼 둬요.")
    st.caption(f"ℹ️ {MODE_HELP[mode]}")
    _overview(cap, slots, kw)
    mk = st.segmented_control("시장", list(MK), default="all", format_func=lambda k: MK[k], key="sim_mk",
                              label_visibility="collapsed") or "kr"
    c2 = st.container()
    with c2:
        tks = S.tickers(mk)
        opts = ["__all__"] + [t for t, _, _ in tks]
        lab = {t: (f"{FLAG.get(_mk_of(t), '')} " if mk == "all" else "") + f"{n} ({c}회)" for t, n, c in tks}
        tk = st.selectbox("종목", opts, key=f"sim_tk_{mk}",
                          format_func=lambda t: "전체 종목 (한 계좌로 차례대로)" if t == "__all__" else lab.get(t, t))
    if mk == "all":
        st.caption("🌐 전체 = 한국·미국·코인 규칙 신호를 한 계좌로 한국 시간 순서대로 따라 해요. 시각은 모두 한국 시간이에요.")
    rng = S.date_range(mk)
    lo, hi = (dt.date.fromisoformat(rng[0]), dt.date.fromisoformat(rng[1])) if rng else (None, None)
    dsel = st.date_input("기간 (비워 두면 전체)", value=(), min_value=lo, max_value=hi, key=f"sim_dt_{mk}", format="YYYY-MM-DD")
    d0 = d1 = None
    if isinstance(dsel, (tuple, list)) and len(dsel) >= 1:
        d0 = dsel[0].isoformat()
        d1 = dsel[1].isoformat() if len(dsel) >= 2 else None
    elif isinstance(dsel, dt.date):
        d0 = dsel.isoformat()

    res = S.run(mk, float(cap), d0, d1, None if tk == "__all__" else tk, slots=slots, **kw)
    s = res["summary"]
    if not s["n"]:
        msg = "이 조건에서는 체결된 거래가 없어요."
        if s["excluded"]:
            msg += f" ({s['excluded']}건은 1주 가격이 투자금보다 비싸서 제외됐어요 — 투자금을 늘려 보세요.)"
        st.info(msg)
        _excluded(res, mk == "all")
        return

    tc = _col(s["total"])
    period = f"{s['from']} ~ {s['to']}"
    cards = [
        ("총 손익", f"<span style='color:{tc}'>{won(s['total'])}</span>", f"투자금 대비 {s['ret_pct']:+,.1f}%"
         + ("" if s.get("ann_pct") is None else f" · 연 {s['ann_pct']:+.0f}%")),
        ("거래", f"{s['n']}회", f"승률 {s['win'] * 100:.0f}%" + (f" · 실시간 {s['live_n']}회 포함" if s.get("live_n") else "")),
        ("수익 난 날", f"{(s.get('day_win') or 0) * 100:.0f}%", f"{s['days']}일 중 {round((s.get('day_win') or 0) * s['days'])}일 수익"),
        ("이긴 거래 평균", f"<span style='color:{UP}'>{won(s['avg_win'])}</span>", "목표가·마감 정리 수익"),
        ("진 거래 평균", f"<span style='color:{DN}'>{won(s['avg_loss'])}</span>", "손절가·마감 정리 손실"),
        ("가장 많이 빠졌을 때", f"<span style='color:{DN}'>{won(s['mdd'])}</span>", f"고점 대비 {s['mdd_pct']:.1f}% (최대 낙폭)"),
        ("수익 ÷ 최대 낙폭", f"{s['calmar']:.1f}" if s.get("calmar") is not None else "-",
         "클수록 덜 흔들리고 많이 범 · 1 넘으면 양호 · 3 넘으면 좋음"),
        ("못 산 · 건너뛴 거래", f"{s['excluded']} · {s['skipped']}건",
         "비싸서 제외 · " + (" · ".join(f"{k} {v}" for k, v in (s.get("skip_why") or {}).items()) or "건너뜀 없음")),
    ]
    st.markdown(f"<div style='color:{MUTED};font-size:12px'>{period} · {MODES[mode]} · 처음 {man(cap)} · 수수료 {won(s['fees'], False)} 포함</div>"
                "<div class='sm-grid'>" + "".join(f"<div class='sm-c'><div class='k'>{k}</div><div class='v'>{v}</div><div class='s'>{x}</div></div>"
                                                  for k, v, x in cards) + "</div>", unsafe_allow_html=True)

    days = res["daily"]
    fig = go.Figure(go.Scatter(x=[d["date"] for d in days], y=[d["cum"] for d in days], mode="lines", line=dict(color=tc, width=2),
                               fill="tozeroy", fillcolor="rgba(0,230,118,.08)" if s["total"] >= 0 else "rgba(255,82,82,.08)",
                               hovertemplate="%{x}<br>누적 %{y:,.0f}원<extra></extra>"))
    fig.update_layout(height=230, margin=dict(l=8, r=8, t=28, b=8), template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", title=dict(text="누적 손익 (원)", font=dict(size=13)), showlegend=False,
                      yaxis=dict(tickformat=",.0f", gridcolor="#1E2433"), xaxis=dict(gridcolor="#1E2433"))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    _compare(mk, cap, slots, d0, d1, None if tk == "__all__" else tk, mode, kw.get("weights"))
    t1, t2, t3, t4 = st.tabs([":material/calendar_month: 날짜별", ":material/sell: 종목별", ":material/receipt_long: 거래 내역", ":material/block: 제외 · 건너뜀"])
    with t1:
        _daily(days)
    with t2:
        _by_ticker(res["by_ticker"])
    with t3:
        _trades(res["trades"], mk == "all")
    with t4:
        _excluded(res, mk == "all")


def _overview(cap: float, slots: int, kw: dict | None = None):
    """전체 성적표 — 시장별 · 전체를 같은 설정으로 한눈에."""
    rows = []
    for k in ("kr", "us", "crypto", "all"):
        s = S.run(k, float(cap), slots=slots, **(kw or {}))["summary"]
        if not s["n"]:
            continue
        rows.append((k, s))
    if not rows:
        return
    head = "".join(f"<th>{h}</th>" for h in ("", "총 손익", "수익률", "연 수익률", "승률", "수익 난 날", "거래", "가장 많이 빠졌을 때", "수익÷낙폭"))
    body = ""
    for k, s in rows:
        c = _col(s["total"])
        live = f" <span class=m>(실시간 {s['live_n']})</span>" if s.get("live_n") else ""
        body += (f"<tr{' class=tot' if k == 'all' else ''}><td>{MK[k]}</td><td style='color:{c}'><b>{won(s['total'])}</b></td>"
                 f"<td style='color:{c}'>{s['ret_pct']:+,.0f}%</td>"
                 f"<td style='color:{c}'><b>{'-' if s.get('ann_pct') is None else format(s['ann_pct'], '+.0f') + '%'}</b></td>"
                 f"<td>{s['win'] * 100:.0f}%</td><td>{(s.get('day_win') or 0) * 100:.0f}%"
                 f" <span class=m>({s['days']}일)</span></td><td>{s['n']}회{live}</td>"
                 f"<td style='color:{DN}'>{won(s['mdd'])} <span class=m>({s['mdd_pct']:.1f}%)</span></td>"
                 f"<td>{s['calmar']:.1f}</td></tr>")
    st.markdown("<div style='font-weight:800;font-size:15px;margin:10px 0 4px'>전체 성적표 <span style='color:#8B90A0;font-size:12px;font-weight:500'>"
                f"· 위 설정 그대로 · {rows[0][1]['from']} ~ 오늘 · 매일 자동으로 이어 붙음</span></div>"
                "<div style='overflow-x:auto'><table class='sm-ov'><thead><tr>" + head + "</tr></thead><tbody>" + body + "</tbody></table></div>"
                "<style>.sm-ov{width:100%;border-collapse:collapse;font-size:13px;white-space:nowrap}.sm-ov th{color:#8B90A0;font-weight:600;text-align:right;padding:6px 8px;border-bottom:1px solid #23283A}"
                ".sm-ov td{text-align:right;padding:7px 8px;border-bottom:1px solid #1B2030}.sm-ov td:first-child,.sm-ov th:first-child{text-align:left}"
                ".sm-ov tr.tot td{background:#151A28;font-weight:700}.sm-ov .m{color:#8B90A0;font-size:11px;font-weight:500}</style>",
                unsafe_allow_html=True)


def _daily(days: list[dict]):
    months: dict[str, list[dict]] = {}
    for d in days:
        months.setdefault(d["date"][:7], []).append(d)
    body = ""
    for m in sorted(months, reverse=True):
        ds = months[m]
        tot = sum(d["pnl"] for d in ds)
        body += f"<div class='sm-h'><span>{m[:4]}년 {int(m[5:])}월 · {len(ds)}일</span><span style='color:{_col(tot)}'>{won(tot)}</span></div>"
        for d in sorted(ds, key=lambda x: x["date"], reverse=True):
            dd = dt.date.fromisoformat(d["date"])
            body += (f"<div class='sr'><div class='l'><b>{dd.month}/{dd.day} ({'월화수목금토일'[dd.weekday()]})</b>"
                     f"<span>{d['n']}회 거래 · {d['win']}번 이김</span></div>"
                     f"<div class='r'><b style='color:{_col(d['pnl'])}'>{won(d['pnl'])}</b>"
                     f"<span>{d['pct']:+.2f}% · 누적 {won(d['cum'])}</span></div></div>")
    st.markdown(f"<div class='sl'>{body}</div>", unsafe_allow_html=True)


def _by_ticker(rows: list[dict]):
    body = ""
    for r in rows:
        extra = []
        if r["excluded"]:
            extra.append(f"비싸서 제외 {r['excluded']}")
        if r["skipped"]:
            extra.append(f"건너뜀 {r['skipped']}")
        sub = (f"{r['n']}회 · 승률 {r['win'] / r['n'] * 100:.0f}%" if r["n"] else "체결 없음") + (" · " + " · ".join(extra) if extra else "")
        body += (f"<div class='sr'><div class='l'><b>{FLAG.get(_mk_of(r['ticker']), '')} {html.escape(r['name'])}</b><span>{html.escape(r['ticker'])} · {sub}</span></div>"
                 f"<div class='r'><b style='color:{_col(r['pnl'])}'>{won(r['pnl']) if r['n'] else '-'}</b></div></div>")
    st.markdown(f"<div class='sl'>{body}</div>", unsafe_allow_html=True)
    st.caption("종목 하나만 따로 보고 싶으면 위의 '종목'에서 고르세요 — 그 종목만 따로 계산해요.")


def _trades(rows: list[dict], allm: bool):
    body = ""
    for x in reversed(rows):
        mk = x["m"]
        oc = OUT_KO.get(x["out"], x["out"])
        fx = "" if mk == "kr" else f" · 환율 {x['rate']:,.0f}"
        b, e = (x["kb"], x["ks"]) if allm else (x["buy_ts"], x["sell_ts"])
        flag = f"{FLAG.get(mk, '')} " if allm else ""
        body += (f"<div class='sr'><div class='l'><b>{flag}{html.escape(x['name'])}</b>"
                 f"<span>{b} 매수 → {e[11:] if e[:10] == b[:10] else e} {oc}</span>"
                 f"<span>{_px(x['buy'], mk)} → {_px(x['sell'], mk)} · {_qty(x['qty'], mk)} ({man(x['invested'])}){fx}</span></div>"
                 f"<div class='r'><b style='color:{_col(x['pnl'])}'>{won(x['pnl'])}</b><span>{x['pct_trade']:+.2f}%</span></div></div>")
    st.markdown(f"<div class='sl'>{body}</div>", unsafe_allow_html=True)
    st.caption("시각: 모두 한국 시간이에요." if allm else "시각: 한국 주식은 한국 시간, 미국 주식은 뉴욕 시간, 코인은 세계 표준시(UTC)예요.")


def _excluded(res: dict, allm: bool):
    ex, sk = res["excluded"], res["skipped"]
    if not ex and not sk:
        st.caption("제외되거나 건너뛴 거래가 없어요.")
        return
    exid = {id(x) for x in ex}
    body = ""
    for x in sorted(ex + sk, key=lambda x: x["kb"], reverse=True):
        why = "1주 가격이 투자금보다 비싸서 못 삼" if id(x) in exid else {
            "보유 중": "다른 종목을 들고 있어서 건너뜀", "하루 손실 한도": "오늘 손실 한도에 닿아 쉼"}.get(x.get("why", "보유 중"), x.get("why", ""))
        flag = f"{FLAG.get(x['m'], '')} " if allm else ""
        body += (f"<div class='sr'><div class='l'><b>{flag}{html.escape(x['name'])}</b><span>{x['kb'] if allm else x['buy_ts']} · {why}</span></div>"
                 f"<div class='r'><b style='color:{MUTED}'>{man(x['px_krw'])}</b><span>1주(1개) 가격</span></div></div>")
    st.markdown(f"<div class='sl'>{body}</div>", unsafe_allow_html=True)


def _compare(mk: str, cap: float, slots: int, d0, d1, tk, cur: str, weights: dict | None = None):
    """같은 신호 · 같은 기간에 운용 방식만 바꿨다면? — 처음 보는 사람도 어느 방식이 나은지 바로 알 수 있게."""
    cases = [("🤖 자동매매 비중", {"mode": "combo", "weights": weights}), ("매번 같은 돈", {"mode": "equal"}), ("번 돈까지 다시 투자", {"mode": "compound"}),
             ("🤖 위험 기준 1%", {"mode": "risk", "risk_pct": 1.0}), ("🤖 위험 기준 1% + 정지 스위치", {"mode": "risk", "risk_pct": 1.0, "guard": True})]
    res = [(n, S.run(mk, float(cap), d0, d1, tk, slots=slots, **k)["summary"]) for n, k in cases]
    res = [(n, s) for n, s in res if s["n"]]
    if len(res) < 2:
        return
    best = max(res, key=lambda r: r[1]["calmar"] or -9)[0]
    body = ""
    for n, s in res:
        c = _col(s["total"])
        star = " ⭐" if n == best else ""
        body += (f"<tr{' class=tot' if n == best else ''}><td>{n}{star}</td><td style='color:{c}'>{s['ret_pct']:+,.0f}%</td>"
                 f"<td style='color:{c}'><b>{'-' if s.get('ann_pct') is None else format(s['ann_pct'], '+.0f') + '%'}</b></td>"
                 f"<td style='color:{DN}'>{s['mdd_pct']:.1f}%</td><td><b>{s['calmar']:.1f}</b></td><td>{s['n']}회</td></tr>")
    head = "".join(f"<th>{h}</th>" for h in ("운용 방식", "수익률", "연 수익률", "최대 낙폭", "수익÷낙폭", "거래"))
    st.markdown("<div style='font-weight:800;font-size:15px;margin:12px 0 4px'>⚖️ 운용 방식 비교 <span style='color:#8B90A0;font-size:12px;font-weight:500'>"
                f"· 같은 신호 · 같은 기간 · 돈 쓰는 방법만 다르게 (자동매매 비중 말고는 {slots}종목까지)</span></div>"
                "<div style='overflow-x:auto'><table class='sm-ov'><thead><tr>" + head + "</tr></thead><tbody>" + body + "</tbody></table></div>"
                f"<div class='sm-note' style='margin-top:6px'>⭐ <b>{best}</b> 이(가) 이 조건에서 "
                "<b>연 수익률 ÷ 최대 낙폭</b>이 가장 좋아요 (적게 흔들리면서 많이 범). "
                "수익률만 보면 '번 돈까지 다시 투자'가 커 보일 수 있지만, 중간에 빠지는 폭도 같이 커져요.</div>", unsafe_allow_html=True)
    _verify_note()


def _verify_note():
    """🔬 자동매매 검증 결과 (data/dt_engine.json · data_raw/scripts/engine_wf.py) — 왜 규칙을 매달 바꾸지 않는지."""
    import json
    from pathlib import Path
    p = Path(S.PATH).parent / "dt_engine.json"
    try:
        js = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return
    ko = {"kr": "한국", "us": "미국", "crypto": "코인"}
    rows = ""
    for k in ("kr", "us", "crypto"):
        m = (js.get("markets") or {}).get(k)
        if not m:
            continue
        o = m["oos"]
        c = _col(o["ret"])
        rows += (f"<tr><td>{ko[k]}</td><td>{m['oos_from']} ~ {m['period'][1]}</td><td>{o['n']}회</td>"
                 f"<td style='color:{c}'>{o['ret'] * 100:+.1f}%</td><td style='color:{DN}'>{o['maxdd'] * 100:.1f}%</td></tr>")
    if not rows:
        return
    with st.expander("🔬 '매달 가장 좋았던 규칙으로 바꾸면 더 벌까?' — 검증 결과", expanded=False):
        st.markdown("많은 자동매매 프로그램이 <b>지난 기록에서 가장 잘 벌던 규칙</b>을 골라 다음 달에 쓰는 방식을 써요. 그대로 해 봤어요: "
                    "매달 초, <b>그 달 이전 기록만</b> 보고 600여 가지 조건 × 270가지 청산법 중 <b>수익 ÷ 최대 낙폭</b>이 가장 좋은 것을 골라 "
                    "그 달에 매매 → 이렇게 <b>처음 보는 달</b>의 성적만 이어 붙였어요 (미래 정보 없음).", unsafe_allow_html=True)
        st.markdown("<div style='overflow-x:auto'><table class='sm-ov'><thead><tr><th>시장</th><th>검증 기간</th><th>거래</th><th>수익률</th><th>최대 낙폭</th></tr></thead>"
                    f"<tbody>{rows}</tbody></table></div>", unsafe_allow_html=True)
        st.markdown("<div class='sm-note' style='margin-top:6px'>📌 결론: 지난 기록에 딱 맞춘 규칙은 <b>처음 보는 달에서 대부분 손해</b>였어요 "
                    "(과거에만 잘 맞는 '끼워 맞추기'). 그래서 앱은 규칙을 매달 바꾸지 않고, 여러 기간·이웃 설정에서 꾸준했던 <b>규칙을 고정</b>해서 써요. "
                    f"<span style='color:#8B90A0'>· 계산 {js.get('asof', '')}</span></div>", unsafe_allow_html=True)

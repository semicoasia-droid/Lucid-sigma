"""⚡ 단타 → 💰 모의 투자 — 정한 돈으로 과거 1년 ✅ 확실 추천을 그대로 따라 했다면?"""
from __future__ import annotations

import datetime as dt
import html

import plotly.graph_objects as go
import streamlit as st

from .. import dt_sim as S

MK = {"all": "🌐 전체", "kr": "🇰🇷 한국", "us": "🇺🇸 미국", "crypto": "₿ 코인"}
FLAG = {"kr": "🇰🇷", "us": "🇺🇸", "crypto": "₿"}
OUT_KO = {"T1": "목표가 매도", "SIG": "매도 신호", "STOP": "손절가 매도", "TIME": "마감 정리"}
from .. import theme as TH
UP, DN, MUTED = TH.UP, TH.DOWN, TH.MUTED      # 빨강 = 벌었음 · 파랑 = 잃었음 (앱 전체 같은 규칙)

CSS = """<style>
.sm-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:6px 0 10px}
.sm-c{background:#131722;border:1px solid #23283A;border-radius:12px;padding:10px 12px}
.sm-c .k{color:#7C8296;font-size:12px}.sm-c .v{color:#fff;font-size:20px;font-weight:800;font-variant-numeric:tabular-nums;margin-top:2px}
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
    st.markdown("<div class='sm-note'>💰 <b>모의 투자</b> — 과거 재현 기간(한국 1년 · 미국 2년 · 코인 2017년~) 동안 나온 <b>✅ 확실 추천</b>을 정한 돈으로 그대로 따라 했다면 얼마를 벌었을지 계산해요.<br>"
                "· 매번 <b>같은 돈</b>으로 삽니다. 번 돈은 따로 빼 두고, 잃어도 다음 거래는 다시 정한 돈으로 시작해요.<br>"
                "· 주식은 <b>1주 단위</b>로만 사요 (예: 1,000만원으로 400만원짜리는 2주). 1주도 못 사는 비싼 종목은 제외돼요.<br>"
                "· 코인은 소수점으로 살 수 있어서 정한 돈을 전부 써요.<br>"
                "· <b>동시에 들고 있을 종목 수</b>를 고를 수 있어요 (투자금을 똑같이 나눠 삼). 자리가 다 차 있으면 그 신호는 건너뛰어요.<br>"
                "· <b>실시간 누적</b>: 과거 재현 뒤로는 앱이 실제로 낸 ✅ 추천 결과가 정리되는 대로 계속 이어 붙어요.<br>"
                "· 목표가에 닿으면 목표가에, 손절가에 닿으면 손절가에 팔고, 둘 다 아니면 하루 안에 정리해요 (주식은 장 마감 · 코인은 24시간). 코인은 여러 코인이 동시에 급등한 때의 ✅ 만 따라 해요. "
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
                             format_func=lambda k: f"{k}종목 (한 종목에 {man(cap / k)})" if k > 1 else f"1종목 (한 종목에 {man(cap)})",
                             help="여러 신호가 동시에 나오면 투자금을 나눠 같이 삽니다. 1이면 한 번에 한 종목만.")
    _overview(cap, slots)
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
        st.caption("🌐 전체 = 한국·미국·코인 ✅ 신호를 한 계좌로 한국 시간 순서대로 따라 해요. 시각은 모두 한국 시간이에요.")
    rng = S.date_range(mk)
    lo, hi = (dt.date.fromisoformat(rng[0]), dt.date.fromisoformat(rng[1])) if rng else (None, None)
    dsel = st.date_input("기간 (비워 두면 전체)", value=(), min_value=lo, max_value=hi, key=f"sim_dt_{mk}", format="YYYY-MM-DD")
    d0 = d1 = None
    if isinstance(dsel, (tuple, list)) and len(dsel) >= 1:
        d0 = dsel[0].isoformat()
        d1 = dsel[1].isoformat() if len(dsel) >= 2 else None
    elif isinstance(dsel, dt.date):
        d0 = dsel.isoformat()

    res = S.run(mk, float(cap), d0, d1, None if tk == "__all__" else tk, slots=slots)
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
        ("총 손익", f"<span style='color:{tc}'>{won(s['total'])}</span>", f"투자금 대비 {s['ret_pct']:+.1f}%"),
        ("거래", f"{s['n']}회", f"승률 {s['win'] * 100:.0f}%" + (f" · 실시간 {s['live_n']}회 포함" if s.get("live_n") else "")),
        ("수익 난 날", f"{(s.get('day_win') or 0) * 100:.0f}%", f"{s['days']}일 중 {round((s.get('day_win') or 0) * s['days'])}일 수익"),
        ("이긴 거래 평균", f"<span style='color:{UP}'>{won(s['avg_win'])}</span>", "목표가·마감 정리 수익"),
        ("진 거래 평균", f"<span style='color:{DN}'>{won(s['avg_loss'])}</span>", "손절가·마감 정리 손실"),
        ("가장 많이 빠졌을 때", f"<span style='color:{DN}'>{won(s['mdd'])}</span>", "누적 손익 고점에서"),
        ("못 산 · 건너뛴 거래", f"{s['excluded']} · {s['skipped']}건", "비싸서 제외 · 보유 중이라 건너뜀"),
    ]
    st.markdown(f"<div style='color:{MUTED};font-size:12px'>{period} · 매번 {man(cap)}씩 · 수수료 {won(s['fees'], False)} 포함</div>"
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

    t1, t2, t3, t4 = st.tabs([":material/calendar_month: 날짜별", ":material/sell: 종목별", ":material/receipt_long: 거래 내역", ":material/block: 제외 · 건너뜀"])
    with t1:
        _daily(days)
    with t2:
        _by_ticker(res["by_ticker"])
    with t3:
        _trades(res["trades"], mk == "all")
    with t4:
        _excluded(res, mk == "all")


def _overview(cap: float, slots: int):
    """전체 성적표 — 시장별 · 전체를 같은 설정으로 한눈에."""
    rows = []
    for k in ("kr", "us", "crypto", "all"):
        s = S.run(k, float(cap), slots=slots)["summary"]
        if not s["n"]:
            continue
        rows.append((k, s))
    if not rows:
        return
    head = "".join(f"<th>{h}</th>" for h in ("", "총 손익", "수익률", "승률", "수익 난 날", "거래", "가장 많이 빠졌을 때"))
    body = ""
    for k, s in rows:
        c = _col(s["total"])
        live = f" <span class=m>(실시간 {s['live_n']})</span>" if s.get("live_n") else ""
        body += (f"<tr{' class=tot' if k == 'all' else ''}><td>{MK[k]}</td><td style='color:{c}'><b>{won(s['total'])}</b></td>"
                 f"<td style='color:{c}'>{s['ret_pct']:+.1f}%</td><td>{s['win'] * 100:.0f}%</td><td>{(s.get('day_win') or 0) * 100:.0f}%"
                 f" <span class=m>({s['days']}일)</span></td><td>{s['n']}회{live}</td>"
                 f"<td style='color:{DN}'>{won(s['mdd'])}</td></tr>")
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
        why = "1주 가격이 투자금보다 비싸서 못 삼" if id(x) in exid else "다른 종목을 들고 있어서 건너뜀"
        flag = f"{FLAG.get(x['m'], '')} " if allm else ""
        body += (f"<div class='sr'><div class='l'><b>{flag}{html.escape(x['name'])}</b><span>{x['kb'] if allm else x['buy_ts']} · {why}</span></div>"
                 f"<div class='r'><b style='color:{MUTED}'>{man(x['px_krw'])}</b><span>1주(1개) 가격</span></div></div>")
    st.markdown(f"<div class='sl'>{body}</div>", unsafe_allow_html=True)

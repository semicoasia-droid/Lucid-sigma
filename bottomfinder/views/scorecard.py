"""📊 신호 성적표 — 이 앱의 신호가 실제로 얼마나 맞았는지 숨김없이 보여 준다.

① 과거 10년 재현 (data/sig_backtest.json, python -m bottomfinder.signals backtest)
② 실시간 추천 기록 (홈 · 모멘텀 · 바닥권에 실제로 뜬 추천을 그날 기록 → 5·20·60거래일 뒤 결과)
③ 단타 성적 (daytrade_track 의 실시간 기록 + 최근 4주 재현 요약)
"""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from .. import signals as SG

ROOT = Path(__file__).resolve().parent.parent.parent
from .. import theme as TH
GOOD, BAD, MUTED = TH.UP, TH.DOWN, TH.FLAT     # 수익·더 좋음 = 빨강 · 손해·더 나쁨 = 파랑 (앱 전체 같은 규칙)
MK_KO = {"kr": "🇰🇷 한국", "us": "🇺🇸 미국", "crypto": "₿ 코인"}

CSS = """<style>
.sc-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:6px 0 12px}
.sc-card{background:linear-gradient(160deg,#171B26 0%,#131722 100%);border:1px solid #23283A;border-radius:14px;padding:12px 14px;min-width:0}
.sc-card h5{margin:0 0 6px;font-size:14px;color:#E6E8EE}.sc-card .d{font-size:12px;color:#8B90A0;margin-bottom:8px;line-height:1.5}
.sc-big{display:flex;gap:14px;flex-wrap:wrap}.sc-big div{min-width:84px}.sc-big b{font-size:20px;font-variant-numeric:tabular-nums}
.sc-big span{display:block;font-size:11px;color:#8B90A0}
.sc-say{background:#131722;border-left:3px solid #FFD54F;border-radius:8px;padding:10px 12px;margin:8px 0;font-size:14px;line-height:1.65;color:#D6D9E2}
@media (max-width:900px){.sc-grid{grid-template-columns:1fr}}
</style>"""


def _c(v, good_if_pos=True, base=0.0):
    if v is None:
        return MUTED
    return GOOD if (v > base) == good_if_pos else BAD


def _f(v, fmt="{:+.1f}%"):
    return "-" if v is None else fmt.format(v)


def _card(title: str, desc: str, s: dict, base: dict | None = None, show_r: bool = True) -> str:
    if not s or not s.get("n20"):
        return f"<div class='sc-card'><h5>{title}</h5><div class='d'>{desc}</div><div class='d'>아직 결과가 없습니다.</div></div>"
    bw = (base or {}).get("win20", 50)
    items = [(f"{s['win20']:.0f}%", "20일 뒤 오른 비율", _c(s["win20"], base=bw)),
             (_f(s.get("avg20")), "20일 평균 수익", _c(s.get("avg20"), base=(base or {}).get("avg20", 0))),
             (_f(s.get("ex20")), "지수보다 더 번 %", _c(s.get("ex20")))]
    if show_r and s.get("n_r"):
        items.append((f"{s['tgt']:.0f}% / {s['stp']:.0f}%", "목표 먼저 / 손절 먼저", MUTED))
        items.append((f"{s['avg_r']:+.2f}R", "1번 평균 손익 (R)", _c(s["avg_r"])))
    big = "".join(f"<div><b style='color:{col}'>{v}</b><span>{lab}</span></div>" for v, lab, col in items)
    return (f"<div class='sc-card'><h5>{title} <span style='color:{MUTED};font-size:12px;font-weight:400'>· {s['n20']:,}건</span></h5>"
            f"<div class='d'>{desc}</div><div class='sc-big'>{big}</div></div>")


def _table(rows: dict[str, dict]) -> pd.DataFrame:
    out = []
    for name, s in rows.items():
        if not s or not s.get("n"):
            continue
        out.append({"신호": name, "건수": s.get("n"),
                    "5일 오른 비율": s.get("win5"), "5일 평균": s.get("avg5"),
                    "20일 오른 비율": s.get("win20"), "20일 평균": s.get("avg20"), "20일 중앙값": s.get("med20"),
                    "60일 오른 비율": s.get("win60"), "60일 평균": s.get("avg60"),
                    "지수 대비(20일)": s.get("ex20"), "목표 먼저 %": s.get("tgt"), "손절 먼저 %": s.get("stp"),
                    "평균 R": s.get("avg_r"), "PF": s.get("pf")})
    return pd.DataFrame(out)


_COLS = {"5일 오른 비율": st.column_config.NumberColumn(format="%.0f%%"), "20일 오른 비율": st.column_config.NumberColumn(format="%.0f%%"),
         "60일 오른 비율": st.column_config.NumberColumn(format="%.0f%%"), "5일 평균": st.column_config.NumberColumn(format="%+.2f%%"),
         "20일 평균": st.column_config.NumberColumn(format="%+.2f%%"), "20일 중앙값": st.column_config.NumberColumn(format="%+.2f%%"),
         "60일 평균": st.column_config.NumberColumn(format="%+.2f%%"), "지수 대비(20일)": st.column_config.NumberColumn(format="%+.2f%%p"),
         "목표 먼저 %": st.column_config.NumberColumn(format="%.0f%%"), "손절 먼저 %": st.column_config.NumberColumn(format="%.0f%%"),
         "평균 R": st.column_config.NumberColumn(format="%+.2f", help="손절까지 거리(1R) 대비 평균 손익. +0.2R = 1번 잃을 때 낼 돈의 20%를 평균으로 범"),
         "PF": st.column_config.NumberColumn(format="%.2f", help="번 돈 합 ÷ 잃은 돈 합. 1보다 크면 이득")}


def _verdict(name: str, s: dict, base: dict) -> str:
    if not s.get("n20") or not base.get("n20"):
        return ""
    d_avg = s["avg20"] - base["avg20"]
    d_win = s["win20"] - base["win20"]
    if d_avg >= 0.8 and d_win >= 2:
        tone = f"✅ <b>{name}</b>: 아무 날이나 샀을 때보다 20일 수익이 평균 <b>{d_avg:+.1f}%p</b>, 오른 비율이 <b>{d_win:+.0f}%p</b> 높았습니다. 의미 있는 우위가 있습니다."
    elif d_avg >= 0.3:
        tone = f"🟡 <b>{name}</b>: 평균 수익은 <b>{d_avg:+.1f}%p</b> 높지만 오른 비율은 비슷합니다({d_win:+.0f}%p). 우위가 작으니 손절·비중 관리가 특히 중요합니다."
    else:
        tone = f"⚠️ <b>{name}</b>: 아무 날이나 샀을 때와 큰 차이가 없습니다(평균 {d_avg:+.1f}%p). 이 신호만 믿고 사지 마세요."
    if s.get("avg_r") is not None:
        tone += f" 손절·목표 규칙대로 하면 1번에 평균 <b>{s['avg_r']:+.2f}R</b> (손절 먼저 {s['stp']:.0f}%, 목표 먼저 {s['tgt']:.0f}%)."
    return tone


def _backtest_tab():
    bt = SG.load_backtest()
    if not bt:
        st.info("과거 재현 결과를 준비하는 중입니다. (data/sig_backtest.json 이 아직 없음)")
        return
    from .. import edge as EG
    st.markdown("#### :material/check_circle: 검증된 조건 — 이렇게 걸러서 살 때 가장 좋았습니다")
    st.markdown(EG.box("".join(EG.rule_html(k, m) for k in ("bf", "pull") for m in ("kr", "us"))
                       + f"<div class='small' style='opacity:.7'>{EG.NOTE} 승률 = 수수료 빼고 수익으로 끝난 비율.</div>"),
                unsafe_allow_html=True)
    st.caption("홈 · 🔥 바닥권 · 🚀 모멘텀 화면의 ✅ 표시 = 오늘 이 조건을 통과한 종목. 아래는 조건 없이 신호만 따랐을 때의 성적입니다.")
    K = bt["kinds"]
    base = K["any"]["all"]
    p0, p1 = bt.get("period") or ["?", "?"]
    st.caption(f"미국 {bt['universe'].get('us', 0)}종목 · 한국 {bt['universe'].get('kr', 0)}종목 · {p0} ~ {p1} · "
               f"신호가 나온 날 종가로 판단하고 다음 날 시가에 산 것으로 계산 (미래 데이터 사용 없음) · 비용 차감(R 기준)")
    st.markdown(CSS + "<div class='sc-grid'>"
                + _card(SG.KIND_KO["bf"], SG.KIND_DESC["bf"], K["bf"]["all"], base)
                + _card(SG.KIND_KO["pull"], SG.KIND_DESC["pull"], K["pull"]["all"], base)
                + _card("📏 비교 기준", SG.KIND_DESC["any"], base, None, show_r=False) + "</div>", unsafe_allow_html=True)
    say = [v for v in (_verdict(SG.KIND_KO["bf"], K["bf"]["all"], base), _verdict(SG.KIND_KO["pull"], K["pull"]["all"], base)) if v]
    # 신호등 색에 따른 차이
    for k in ("pull", "bf"):
        g, r = K[k]["by_light"].get("g") or {}, K[k]["by_light"].get("r") or {}
        if g.get("avg_r") is not None and r.get("avg_r") is not None:
            better = "🟢 초록" if g["avg_r"] > r["avg_r"] else "🔴 빨강"
            say.append(f"🚦 <b>{SG.KIND_KO[k]}</b>는 시장 신호등이 <b>{better}</b>일 때 성적이 더 좋았습니다 "
                       f"(평균 R 🟢 {g['avg_r']:+.2f} · 🔴 {r['avg_r']:+.2f}, 20일 오른 비율 🟢 {g.get('win20', 0):.0f}% · 🔴 {r.get('win20', 0):.0f}%).")
    if say:
        st.markdown("<div class='sc-say'>" + "<br>".join(say) + "</div>", unsafe_allow_html=True)

    st.markdown("##### 기간별 자세히")
    st.dataframe(_table({SG.KIND_KO["bf"]: K["bf"]["all"], SG.KIND_KO["pull"]: K["pull"]["all"], "아무 날이나": base}),
                 hide_index=True, width="stretch", column_config=_COLS)
    st.markdown(f"##### 최근 2년만 ({bt.get('recent_from', '')} 이후) — 요즘에도 통하는지")
    st.dataframe(_table({SG.KIND_KO["bf"]: K["bf"]["recent"], SG.KIND_KO["pull"]: K["pull"]["recent"], "아무 날이나": K["any"]["recent"]}),
                 hide_index=True, width="stretch", column_config=_COLS)
    st.markdown("##### 시장 신호등 색깔별")
    rows = {}
    for k in ("bf", "pull"):
        for c in ("g", "y", "r"):
            rows[f"{SG.KIND_KO[k]} · {SG.LIGHT[c]['emoji']} {SG.LIGHT[c]['name']}"] = K[k]["by_light"].get(c) or {}
    st.dataframe(_table(rows), hide_index=True, width="stretch", column_config=_COLS)
    st.markdown("##### 시장별")
    rows = {f"{SG.KIND_KO[k]} · {'🇺🇸 미국' if m == 'us' else '🇰🇷 한국'}": K[k]["by_market"].get(m) or {} for k in ("bf", "pull") for m in ("kr", "us")}
    st.dataframe(_table(rows), hide_index=True, width="stretch", column_config=_COLS)
    with st.expander("⚠️ 이 숫자를 볼 때 꼭 알아야 할 점"):
        st.markdown("""
- **지금 살아남은 대형주로만 계산했습니다.** 10년 사이 망하거나 지수에서 빠진 종목은 빠져 있어서, 실제보다 결과가 **좋게** 나옵니다 (생존 편향). '아무 날이나 샀을 때'도 같은 조건이라 **신호끼리 비교**하는 용도로 보세요.
- 🚀 추세 눌림 매수는 실제 '성장주 매수 적기'의 **차트 조건만** 재현했습니다. 실제 화면은 매출·이익 성장 점수도 함께 보지만 과거 재무 자료가 없어 넣지 못했습니다. 그래서 아래 **실시간 추천 기록**이 진짜 성적표입니다.
- R = 손절가까지의 거리. 손절 1번 = −1R. 평균 +0.2R 이면 '손절 1번에 잃는 돈의 20%'를 매번 평균으로 번다는 뜻입니다.
- 과거 성적이 미래 수익을 보장하지 않습니다. 같은 신호라도 손절가를 안 지키면 결과는 완전히 달라집니다.
""")


def _live_tab():
    try:
        SG.log_signals()
        SG.resolve_async()
        items = SG.load_log()
    except Exception as e:  # noqa: BLE001
        st.warning(f"기록을 불러오지 못했습니다: {e}")
        return
    if not items:
        st.info("아직 기록된 추천이 없습니다. 🚀 성장주 매수 적기 · 🔥 바닥권 상위에 종목이 뜨면 그날 자동으로 기록되고, "
                "5·20·60거래일 뒤 결과가 채워집니다.")
        return
    summ = SG.live_summary(items)
    st.caption(f"기록 시작 {summ['first']} · 총 {summ['n']}건 · 모든 기기·사용자가 같은 기록을 봅니다. "
               "추천이 뜬 다음 거래일 시가에 산 것으로 계산하고, 같은 종목은 10일 안에 다시 세지 않습니다.")
    cards = ""
    for k in ("mom_buy", "bottom"):
        s = summ["kinds"].get(k) or {}
        if s.get("n20"):
            cards += _card(SG.KIND_KO[k], SG.KIND_DESC[k], s)
        else:
            cards += (f"<div class='sc-card'><h5>{SG.KIND_KO[k]}</h5><div class='d'>{SG.KIND_DESC[k]}</div>"
                      f"<div class='d'>기록 {s.get('logged', 0)}건 · 20거래일이 지나면 첫 성적이 나옵니다"
                      + (f" · 5일 성적: 오른 비율 {s['win5']:.0f}%, 평균 {s['avg5']:+.1f}% ({s['n5']}건)" if s.get("n5") else "")
                      + "</div></div>")
    st.markdown(CSS + f"<div class='sc-grid' style='grid-template-columns:repeat(2,minmax(0,1fr))'>{cards}</div>", unsafe_allow_html=True)
    df = pd.DataFrame([{"기록일": x["date"], "신호": SG.KIND_KO.get(x["kind"], x["kind"]), "종목": x.get("name") or x["ticker"],
                        "티커": x["ticker"], "기록 당시 가격": x.get("price"), "산 가격": x.get("entry"),
                        "지금까지": x.get("last_ret"), "20일 뒤": x.get("r20"), "60일 뒤": x.get("r60"),
                        "손절/목표": {"STOP": "🛑 손절", "TARGET": "🎯 목표", "TIME": "⏱ 60일 정리", "open": "진행 중"}.get(x.get("rr_outcome") or "open", "-")
                        if x.get("stop") else "-"} for x in reversed(items[-200:])])
    for col in ("기록 당시 가격", "산 가격", "지금까지", "20일 뒤", "60일 뒤"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={"지금까지": st.column_config.NumberColumn(format="%+.1f%%"), "20일 뒤": st.column_config.NumberColumn(format="%+.1f%%"),
                                "60일 뒤": st.column_config.NumberColumn(format="%+.1f%%")})


def _daytrade_tab():
    """단타 성적 요약 — ⚡ 단타 성적표와 같은 계산: 100만원씩 사서 목표가 또는 손절가에 판 금액."""
    import html as _h
    try:
        from .. import daytrade_data as DT
        from .. import daytrade_track as TR
        from . import daytrade as DTV
        live = TR.live_summary()
    except Exception as e:  # noqa: BLE001
        st.warning(f"단타 기록을 불러오지 못했습니다: {e}")
        return
    st.caption("⚡ 단타 추천(🟢/🟡)은 뜨는 즉시 자동 기록되고, 1분봉으로 진입·목표·손절 중 무엇이 먼저 나왔는지 판정합니다. "
               "금액은 한 번에 100만원씩 사서 목표가에 닿으면 목표가에, 손절가에 닿으면 손절가에 판 것으로 계산했어요 (수수료 포함). "
               "자세한 표는 ⚡ 단타 → 📊 단타 성적표 탭에 있습니다.")
    lmk = (DT.backtest_long().get("markets") or {})
    mks = (DT.backtest_stats().get("markets") or {})
    neg = []

    def line(label: str, a: dict, mk: str | None, sure: bool) -> str:
        a = a or {}
        n, w = a.get("n") or 0, a.get("win")
        m = DTV._money(a, mk, sure) if n and a.get("avg_r") is not None else None  # noqa: SLF001
        if not m:
            return (f"<div class='dr dim'><div class='l'><b>{_h.escape(label)}</b></div>"
                    f"<div class='r'><b>아직 기록 없음</b></div></div>")
        good = m["total"] > 0
        if not good:
            neg.append(label)
        col = TH.UP if good else TH.DOWN
        return (f"<div class='dr'><div class='l'><b>{_h.escape(label)}</b>"
                f"<span>{n}회 · 승률 {(w or 0) * 100:.0f}%{' · 표본 적음' if n < 30 else ''}</span>"
                f"<span>{_h.escape(DTV._money_line(m))}</span></div>"  # noqa: SLF001
                f"<div class='r'><small>100만원씩 100번</small><b style='color:{col}'>{'' if m['exact'] else '약 '}"
                f"{DTV._won(m['total'])}</b></div></div>")  # noqa: SLF001

    body = ""
    for mk in ("kr", "us", "crypto"):
        lm = lmk.get(mk) or {}
        rule = DT.SURE_RULE.get(mk) or {}
        sg = (lm.get("sure") or (mks.get(mk) or {}).get("sure") or {})
        past = sg.get("all") or ({"n": rule["n"], "win": rule["win"], "avg_r": rule["avg_r"]} if rule else {})
        four = ((mks.get(mk) or {}).get("overall") or {}).get("all") or {}
        body += (f"<div class='drs'><div class='dh'>{MK_KO.get(mk, mk)}</div>"
                 + line("📒 실제 ✅ 확실 추천 기록", (live.get("sure_by_market") or {}).get(mk), None, True)
                 + line(f"🧪 ✅ 확실 추천 · {lm.get('period') or '과거 1년' if lm else '과거 4주'} 재현", past, mk, True)
                 + line("🧪 전체 추천(🟢/🟡) · 최근 4주 재현", four, mk, False)
                 + "</div>")
    st.markdown(
        "<style>.drs{background:#131722;border:1px solid #23283A;border-radius:12px;padding:4px 12px;margin-bottom:10px}"
        ".dh{font-weight:800;font-size:15px;color:#fff;padding:8px 0 4px;border-bottom:1px solid #23283A}"
        ".dr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:center;padding:10px 0;border-bottom:1px dashed #1E2433}"
        ".dr:last-child{border-bottom:none}.dr .l b{display:block;color:#E6E8EE;font-size:14px}"
        ".dr .l span{display:block;color:#7C8296;font-size:12px;margin-top:2px;overflow-wrap:anywhere}"
        ".dr .r{text-align:right}.dr .r small{display:block;color:#7C8296;font-size:11px}"
        ".dr .r b{font-size:16px;font-variant-numeric:tabular-nums;white-space:nowrap}.dr.dim .r b{color:#6B7085;font-size:13px}</style>"
        + body, unsafe_allow_html=True)
    st.caption("'약'이 붙은 금액은 과거 재현 성적(R)을 시장별 대표 손절폭으로 바꿔 계산한 값이고, 실제 기록은 실제 매수·매도가로 계산했어요.")
    if neg:
        st.markdown("<div class='sc-say'>⚠️ 빨간 금액인 구분은 <b>지금 규칙대로 계속 매매하면 손해가 쌓이는 구조</b>라는 뜻입니다. "
                    "단타는 비용(세금·수수료·슬리피지) 부담이 커서 특히 어렵습니다. 이 구분의 신호는 연습(소액·모의)으로만 쓰는 것을 권합니다.</div>",
                    unsafe_allow_html=True)


def render():
    st.markdown("## :material/bar_chart: 신호 성적표")
    st.markdown("<div class='small'>이 앱이 낸 신호가 <b>실제로 얼마나 맞았는지</b> 숨김없이 보여 줍니다. "
                "좋은 신호는 믿고, 약한 신호는 걸러내는 데 쓰세요.</div>", unsafe_allow_html=True)
    t1, t2, t3 = st.tabs([":material/science: 과거 10년 재현", ":material/edit_note: 실시간 추천 기록", ":material/bolt: 단타 성적"])
    with t1:
        _backtest_tab()
    with t2:
        _live_tab()
    with t3:
        _daytrade_tab()
    st.caption("공개 데이터를 규칙대로 계산한 참고 정보입니다. 과거 성적은 미래 수익을 보장하지 않으며 투자 권유가 아닙니다.")

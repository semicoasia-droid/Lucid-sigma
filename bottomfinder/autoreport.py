"""내장 분석 리포트 — API 키·외부 서비스 없이 프로그램이 계산한 수치로 한국어 리포트를 즉시 작성.

규칙 기반이라 같은 데이터면 항상 같은 결론을 낸다. 가격이 바뀌면 다시 계산된다.
"""
from __future__ import annotations

import numpy as np

from . import scoring as S


def _f(x, d=1):
    try:
        x = float(x)
        return "-" if np.isnan(x) else f"{x:,.{d}f}"
    except (TypeError, ValueError):
        return "-"


def _px(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "-"
    if abs(x) >= 1000:
        return f"{x:,.0f}"
    if abs(x) >= 1:
        return f"{x:,.2f}"
    return f"{x:,.4f}" if abs(x) >= 0.01 else f"{x:.8f}"


def _signals(a: S.Analysis, top_n: int = 4):
    """모든 블록 항목을 (기여도) 순으로 — 강한 바닥 근거 / 약한(반대) 근거."""
    items = []
    for k, b in a.blocks.items():
        if k in ("technical", "top"):
            continue
        for i in b.items:
            if i.score is None or (isinstance(i.score, float) and np.isnan(i.score)) or i.weight <= 0:
                continue
            items.append((i.score, i.weight, S.TITLES.get(k, k), i))
    strong = sorted([x for x in items if x[0] >= 0.6], key=lambda x: -(x[0] * x[1]))[:top_n]
    weak = sorted([x for x in items if x[0] <= 0.25], key=lambda x: (x[0] - 1) * x[1])[:top_n]
    return strong, weak


def _verdict(a: S.Analysis) -> str:
    b, t = a.total or 0, a.top_total or 0
    tr = a.trend or {}
    knife = a.blocks["technical"].extra.get("knife")
    if b >= 70 and t < 40:
        s = "여러 지표가 동시에 바닥권을 가리킵니다"
    elif b >= 55:
        s = "바닥 신호가 쌓이기 시작한 구간입니다"
    elif t >= 70:
        s = "과열 신호가 강해 신규 매수보다 이익 실현을 검토할 구간입니다"
    elif t >= 55:
        s = "고점 신호가 늘고 있어 추격 매수는 불리합니다"
    elif b < 30 and t < 30:
        s = "바닥도 고점도 아닌 중간 지대입니다"
    else:
        s = "뚜렷한 바닥 신호는 아직 부족합니다"
    if knife:
        s += " · 다만 장기 하락추세(칼날)라 한 번에 사기보다 신호가 날 때 나눠 사는 편이 안전합니다"
    elif tr.get("uptrend"):
        s += " · 장기 상승추세는 살아 있습니다"
    return s + "."


def _vote(score: float | None, hi: float = 60, lo: float = 40) -> tuple[str, int]:
    if score is None or (isinstance(score, float) and np.isnan(score)):
        return "의견 없음 (데이터 부족)", 0
    if score >= hi:
        return "👍 매수 쪽", 1
    if score <= lo:
        return "👎 매도 쪽", -1
    return "➖ 중립", 0


def committee(a: S.Analysis) -> str:
    """🏛️ 투자 위원회 — 월가 팀처럼 역할별 의견을 한눈에 (TradingAgents 방식을 규칙 기반으로).
    분석팀 4명 → 강세·약세 연구원 → 트레이더 → 리스크 관리 → 포트폴리오 매니저. 최종 결정은 앱의 종합 점수·매매 계획을 따른다."""
    rows: list[tuple[str, str, str]] = []
    votes = 0
    # 1) 기술 분석가 — 트레이딩뷰 방식 추세 등급
    try:
        from . import tvrating as TVR
        df = a.px[[c for c in ("open", "high", "low", "close", "volume") if c in a.px]].dropna(subset=["close"]).tail(1500)
        m = TVR.multi(df)
        d_, w_ = m.get("일봉"), m.get("주봉")
        if d_:
            v = (d_["all"] + (w_["all"] if w_ else d_["all"])) / 2
            op = "👍 매수 쪽" if v > 0.1 else "👎 매도 쪽" if v < -0.1 else "➖ 중립"
            votes += 1 if v > 0.1 else -1 if v < -0.1 else 0
            why = f"추세 등급 일봉 {TVR.label(d_['all'])[0]}" + (f" · 주봉 {TVR.label(w_['all'])[0]}" if w_ else "")
            rows.append(("📈 기술 분석가", op, why))
    except Exception:  # noqa: BLE001
        pass
    # 2) 실적·밸류 (코인은 사이클)
    for key, who in (("valuation", "💰 실적·밸류 분석가"), ("cycle", "💰 사이클·온체인 분석가")):
        b = a.blocks.get(key)
        if b is not None:
            op, vt = _vote(b.score)
            votes += vt
            top = max((i for i in b.items if i.score is not None and not (isinstance(i.score, float) and np.isnan(i.score))),
                      key=lambda i: abs(i.score - 0.5) * i.weight, default=None)
            rows.append((who, op, f"{S.TITLES.get(key, key)} 점수 {_f(b.score, 0)}" + (f" · {top.name} {top.value}" if top else "")))
            break
    # 3) 심리·뉴스
    b = a.blocks.get("sentiment")
    if b is not None:
        op, vt = _vote(b.score)
        votes += vt
        rows.append(("📰 심리 분석가", op, f"공포가 클수록 매수 쪽 · 심리 점수 {_f(b.score, 0)}"))
    # 4) 수급
    for key in ("flow", "smart_money", "derivatives"):
        b = a.blocks.get(key)
        if b is not None and b.score is not None:
            op, vt = _vote(b.score)
            votes += vt
            rows.append(("🏦 수급 분석가", op, f"{S.TITLES.get(key, key)} 점수 {_f(b.score, 0)}"))
            break
    strong, weak = _signals(a, 2)
    bull = " / ".join(f"{i.name} {i.value}" for _, _, _, i in strong) or "뚜렷한 매수 근거 없음"
    bear = " / ".join(f"{i.name} {i.value}" for _, _, _, i in weak) or (a.warnings[0] if a.warnings else "뚜렷한 반대 근거 없음")
    rows.append(("🐂 강세 연구원", "사야 하는 이유", bull))
    rows.append(("🐻 약세 연구원", "조심해야 하는 이유", bear))
    if a.plan:
        p = a.plan
        e0 = p["entries"][0] if p.get("entries") else None
        tg = p["targets"][0] if p.get("targets") else None
        rows.append(("🧑‍💼 트레이더", p.get("action", ""),
                     (f"1차 {_px(e0['가격'])}" if e0 else "") + f" · 손절 {_px(p['stop'])} ({p['stop_pct']:+.1f}%)"
                     + (f" · 목표 {_px(tg['가격'])} ({tg['평단 대비%']:+.1f}%)" if tg else "")))
    knife = a.blocks["technical"].extra.get("knife")
    mult = a.regime.multiplier if a.regime else 1
    if knife or (a.top_total or 0) >= 70 or mult < 0.85:
        size, why = "평소의 절반 이하", ("장기 하락추세(칼날)" if knife else "단기 과열" if (a.top_total or 0) >= 70 else f"시장 위험 국면 ×{mult:.2f}")
    elif a.warnings:
        size, why = "평소의 2/3", a.warnings[0]
    else:
        size, why = "평소대로", "특별한 경고 없음"
    rows.append(("🛡️ 리스크 관리", f"비중 {size}", why))
    rows.append(("👔 포트폴리오 매니저", f"**{a.plan['action'] if a.plan else a.label}**",
                 f"분석가 표 {'+' if votes > 0 else ''}{votes} · 바닥 {_f(a.total, 0)} / 고점 {_f(a.top_total, 0)}점 · {_verdict(a)}"))
    L = ["##### 🏛️ 투자 위원회 — 역할별 의견", "| 역할 | 의견 | 근거 |", "|---|---|---|"]
    L += [f"| {r} | {o} | {w.replace('|', '/')} |" for r, o, w in rows]
    return "\n".join(L)


def build(a: S.Analysis) -> str:
    t = a.blocks["technical"].extra
    c = a.px["close"]
    chg1d = (c.iloc[-1] / c.iloc[-2] - 1) * 100
    dd52 = (c.iloc[-1] / c.iloc[-252:].max() - 1) * 100
    up52 = (c.iloc[-1] / c.iloc[-252:].min() - 1) * 100
    L: list[str] = []

    # 1. 한 줄 결론
    L.append("##### 한 줄 결론")
    action = a.plan["action"] if a.plan else ""
    L.append(f"**{action}** — {_verdict(a)}")
    try:
        L.append(committee(a))
    except Exception:  # noqa: BLE001
        pass

    # 2. 지금 위치
    L.append("##### 지금 위치")
    L.append(f"- 바닥 점수 **{_f(a.total, 0)}점 ({a.label})**, 고점 점수 **{_f(a.top_total, 0)}점**"
             + (f" · 매크로 레짐 ×{a.regime.multiplier:.2f} 반영" if a.regime and a.regime.multiplier != 1 else ""))
    L.append(f"- 현재가 {_px(a.price)} ({chg1d:+.2f}%) · 52주 고점 대비 {dd52:.1f}% · 52주 저점 대비 +{up52:.1f}%")
    L.append(f"- 차트: RSI {_f(t.get('rsi'), 0)} / 주봉 RSI {_f(t.get('htf_rsi'), 0)} · {t.get('trend', '')}"
             + (f" · 최근 BOTTOM 신호 {t['last_signal_date'].date()}" if t.get("last_signal_date") is not None else ""))
    if a.trend:
        L.append(f"- 추세 보유형 기준: {a.trend['text']}")

    strong, weak = _signals(a)
    if strong:
        L.append("\n**바닥 쪽 근거**")
        for sc, w, blk, i in strong:
            L.append(f"- [{blk}] {i.name}: {i.value} — 신호 {sc * 100:.0f}")
    if weak:
        L.append("\n**반대 근거 (아직 바닥이 아니라는 신호)**")
        for sc, w, blk, i in weak:
            L.append(f"- [{blk}] {i.name}: {i.value} — 신호 {sc * 100:.0f}")

    # 3. 밸류 / 사이클
    v = a.blocks.get("valuation")
    if v is not None:
        L.append("##### 밸류에이션·실적")
        band = v.extra.get("band")
        if band:
            L.append(f"- PER {band['cur_pe']:.1f}배 — 최근 5년 중 하위 {band['pct_rank'] * 100:.0f}% 위치 (중앙값 {band['q'].loc[0.5]:.1f}배)"
                     + (" · 경기순환 이익이라 PER 해석 주의" if band.get("cyclical") else ""))
        if v.extra.get("fair"):
            L.append(f"- 적정가 범위: 비관 {_px(v.extra['fair_bear'])} / 중앙 {_px(v.extra['fair'])} / 낙관 {_px(v.extra['fair_bull'])}"
                     f" → 현재가는 중앙 대비 {(a.price / v.extra['fair'] - 1) * 100:+.0f}%")
        rev = v.extra.get("revision") or {}
        r30 = rev.get("+1y_30", rev.get("0y_30"))
        if r30 is not None:
            L.append(f"- 애널리스트 EPS 전망 30일 변화 {r30 * 100:+.1f}%"
                     + (" — 전망이 올라가는 중 (가치함정 아님)" if r30 > 0.005 else " — 전망이 깎이는 중 (가치함정 주의)" if r30 < -0.005 else ""))
        tone = v.extra.get("tone")
        if tone and tone.get("n"):
            L.append(f"- 최근 90일 증권사 리포트 {tone['n']}건: 상향 표현 {tone['up']} · 하향 표현 {tone['down']}")
        if v.extra.get("fcf_yield") is not None:
            L.append(f"- FCF 수익률 {v.extra['fcf_yield'] * 100:.1f}%")
        if v.extra.get("value_trap"):
            L.append(f"- 🪤 {v.extra['value_trap']}")
    cyc = a.blocks.get("cycle")
    if cyc is not None:
        L.append("##### 사이클·온체인")
        for i in cyc.items:
            L.append(f"- {i.name}: {i.value}")
        der = a.blocks.get("derivatives")
        if der is not None:
            for i in der.items:
                L.append(f"- {i.name}: {i.value}")

    # 4. 심리·수급·매크로
    L.append("##### 심리·수급·매크로")
    if a.regime:
        L.append(f"- 매크로 레짐: **{a.regime.label}** — " + " / ".join(a.regime.reasons[:3]))
    sent = a.blocks.get("sentiment")
    if sent is not None:
        for i in sorted([i for i in sent.items if i.score is not None], key=lambda i: -i.weight)[:4]:
            L.append(f"- {i.name}: {i.value}")
    fl = a.blocks.get("flow")
    if fl is not None and "summary" in fl.extra:
        s = fl.extra["summary"]
        L.append(f"- 외국인 20일 {s['f20']:+,.0f}주 · 기관 20일 {s['i20']:+,.0f}주 (거래량 대비 {s['smart20_ratio'] * 100:+.1f}%)")
    sm = a.blocks.get("smart_money")
    if sm is not None:
        for i in sm.items[:3]:
            L.append(f"- {i.name}: {i.value}")

    # 5. 리스크
    L.append("##### 리스크")
    risks = list(a.warnings)
    low_cov = [S.TITLES.get(k, k) for k, b in a.blocks.items() if k in a.weights and b.coverage < 0.5]
    if low_cov:
        risks.append("데이터가 부족한 영역: " + ", ".join(low_cov))
    if (a.top_total or 0) >= 55:
        risks.append(f"고점 점수 {a.top_total:.0f}점 — 단기 과열")
    L += [f"- {r}" for r in risks] or ["- 특별히 눈에 띄는 경고 없음"]

    # 6. 시나리오
    if a.plan:
        p = a.plan
        L.append("##### 시나리오 — 분할 매수 · 손절 · 목표가")
        for e in p["entries"]:
            L.append(f"- {e['차수']} {_px(e['가격'])} ({e['현재가 대비%']:+.1f}%) — {e['근거']}")
        L.append(f"- 손절 {_px(p['stop'])} ({p['stop_pct']:+.1f}%)")
        for tg in p["targets"]:
            rr = f" · 손익비 {tg['손익비(R)']:.1f}R" if tg.get("손익비(R)") else ""
            L.append(f"- 목표 {_px(tg['가격'])} ({tg['평단 대비%']:+.1f}%){rr} — {tg['구분']}")

    # 7. 과거 성적
    bt = a.bt_trend
    h60 = (a.hits or {}).get("60봉", {})
    if bt or h60.get("n"):
        L.append("##### 이 종목에서 신호의 과거 성적")
        if h60.get("n"):
            better = (h60.get("win") or 0) > (h60.get("base_win") or 0)
            L.append(f"- BOTTOM 신호 {h60['n']}회, 60봉 뒤 승률 {_f(h60.get('win'), 0)}% (아무 날 샀을 때 {_f(h60.get('base_win'), 0)}%) — "
                     + ("기준선보다 나음" if better else "기준선보다 낫지 않음 → 이 종목에선 신호 신뢰도 낮음"))
        if bt:
            L.append(f"- 추세 보유형 연 {bt['cagr']:.1f}% / 최대낙폭 {bt['mdd']:.0f}% (단순 보유 연 {bt['bh_cagr']:.1f}% / {bt['bh_mdd']:.0f}%)")

    # 8. 체크리스트
    L.append("##### 다음에 확인할 것")
    checks = []
    if not t.get("signal_recent"):
        checks.append("BOTTOM 신호(과매도 + 반전 캔들) 발생 여부 — 실시간 모니터가 알려줍니다")
    if a.trend and not a.trend.get("uptrend"):
        checks.append(f"종가가 EMA200({_px(a.trend['ema200'])}) 위로 올라서는지 — 추세 전환 확인")
    if a.regime and a.regime.multiplier < 1:
        checks.append("하이일드 스프레드·연준 유동성이 진정되는지")
    if v is not None and (v.extra.get("revision") or {}):
        checks.append("EPS 전망 하향이 멈추는지")
    if a.market == "kr":
        checks.append("외국인·기관 순매수가 이어지는지")
    if a.market == "crypto":
        checks.append("펀딩비 음수 + 미결제약정 급감(항복) 동시 발생 여부")
    L += [f"{n}. {c_}" for n, c_ in enumerate(checks[:4], 1)]
    L.append("\n<span class='small'>이 리포트는 프로그램 내장 규칙으로 공개 데이터를 해석한 것이며 투자 권유가 아닙니다.</span>")
    return "\n".join(L)

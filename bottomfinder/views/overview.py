"""종목 분석 첫 화면 — 한눈에 보는 요약 (히어로 · 판정 · 점수 링 · 매매 플랜 · 체크리스트 · 애널리스트 · 수익률)."""
from __future__ import annotations

import html
import re
from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st

from .. import data as D
from .. import korea as K
from .. import scoring as S
from ..common import UP, DOWN, fmt_px, score_color, top_color

SECTOR_KO = {"Technology": "기술", "Financial Services": "금융", "Consumer Cyclical": "경기소비재", "Communication Services": "커뮤니케이션",
             "Healthcare": "헬스케어", "Industrials": "산업재", "Consumer Defensive": "필수소비재", "Energy": "에너지",
             "Utilities": "유틸리티", "Basic Materials": "소재", "Real Estate": "부동산"}
REC_KO = {"strong_buy": ("적극 매수", "#00C853"), "buy": ("매수", "#64DD17"), "hold": ("중립", "#FFD600"),
          "underperform": ("비중 축소", "#FF9100"), "sell": ("매도", "#FF1744")}
CUR = {"kr": "원", "jp": "엔", "cn": "위안", "hk": "HK$", "us": "$", "crypto": "$"}

CSS = """<style>
.ov-hero{background:radial-gradient(900px 220px at 0% 0%,rgba(41,98,255,.20),transparent),radial-gradient(700px 200px at 100% 0%,rgba(0,194,168,.12),transparent),#131722;
  border:1px solid #23283A;border-radius:18px;padding:18px 22px;margin-bottom:12px}
.ov-top{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap}
.ov-name{font-size:26px;font-weight:800;letter-spacing:-.02em;color:#F2F4F8;line-height:1.15}
.ov-chip{display:inline-block;padding:2px 9px;border-radius:7px;background:#1E2230;color:#9AA0B4;font-size:12px;font-weight:700;margin:6px 6px 0 0}
.ov-px{text-align:right} .ov-px .p{font-size:34px;font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums;color:#F2F4F8}
.ov-px .c{font-size:18px;font-weight:800;margin-left:8px} .ov-px .s{font-size:12px;color:#8B90A0}
.ov-range{margin-top:14px} .ov-range .lb{display:flex;justify-content:space-between;font-size:12px;color:#8B90A0;font-weight:600}
.ov-track{position:relative;height:8px;border-radius:4px;background:linear-gradient(90deg,#5B9CFF33,#FFD60033,#EF535033);margin:5px 0 2px}
.ov-track i{position:absolute;top:-4px;width:4px;height:16px;border-radius:2px;background:#fff;box-shadow:0 0 0 3px rgba(41,98,255,.45)}
.ov-stats{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:8px;margin-top:14px}
.ov-stat{background:rgba(255,255,255,.025);border:1px solid #1E2433;border-radius:10px;padding:7px 10px;min-width:0}
.ov-stat .k{font-size:11px;color:#8B90A0;font-weight:600;white-space:nowrap} .ov-stat .v{font-size:15px;font-weight:800;color:#E6E8EE;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ov-quote{border-left:3px solid #2962FF;background:rgba(41,98,255,.07);border-radius:0 10px 10px 0;padding:10px 14px;margin:0 0 12px;color:#D9DCE5;font-size:15px;line-height:1.6}
.ov-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:12px}
.ov-grid2{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:12px}
.ov-card{background:linear-gradient(160deg,#171B26 0%,#131722 100%);border:1px solid #23283A;border-radius:16px;padding:14px 16px;min-width:0}
.ov-card h5{margin:0 0 10px;font-size:13px;color:#8B90A0;font-weight:700;letter-spacing:.02em}
.ov-ring{display:flex;align-items:center;gap:14px} .ov-ring .t{font-size:13px;color:#8B90A0} .ov-ring .g{font-size:18px;font-weight:800}
.ov-act{font-size:20px;font-weight:800;line-height:1.3;margin-bottom:6px}
.ov-row{display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px dashed #1E2433;font-size:13px;gap:10px}
.ov-row:last-child{border-bottom:none} .ov-row .k{color:#9AA0B4;white-space:nowrap} .ov-row .v{color:#E6E8EE;font-weight:700;text-align:right;font-variant-numeric:tabular-nums}
.ov-bar{height:7px;border-radius:4px;background:#1E2230;overflow:hidden;margin-top:3px} .ov-bar>div{height:100%;border-radius:4px}
.ov-blk{margin-bottom:9px} .ov-blk .h{display:flex;justify-content:space-between;font-size:13px;color:#C6CAD6;font-weight:700}
.ov-chk{display:flex;gap:8px;align-items:flex-start;padding:5px 0;font-size:13px;color:#D1D4DC;line-height:1.45;border-bottom:1px dashed #1E2433}
.ov-chk:last-child{border-bottom:none} .ov-chk b{color:#fff}
.ov-rets{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.ov-ret{border-radius:9px;padding:6px 8px;text-align:center;background:#161B27} .ov-ret .k{font-size:11px;color:#8B90A0} .ov-ret .v{font-size:14px;font-weight:800}
.ov-tags{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px}
.ov-tag{font-size:13px;font-weight:700;padding:5px 10px;border-radius:9px;border:1px solid}
@media (max-width:1100px){.ov-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.ov-stats{grid-template-columns:repeat(4,minmax(0,1fr))}.ov-grid2{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:640px){.ov-grid,.ov-grid2{grid-template-columns:1fr}.ov-stats{grid-template-columns:repeat(2,minmax(0,1fr))}
  .ov-name{font-size:22px}.ov-px{text-align:left}.ov-px .p{font-size:26px}.ov-hero{padding:14px}}
</style>"""


def _f(x, d=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{x:,.{d}f}"


def _cap(v, market):
    if not v:
        return "-"
    if market == "kr":
        return f"{v / 1e12:,.1f}조원" if v >= 1e12 else f"{v / 1e8:,.0f}억원"
    if market == "jp":
        return f"{v / 1e12:,.1f}조엔"
    sym = {"cn": "¥", "hk": "HK$"}.get(market, "$")
    return f"{sym}{v / 1e12:,.2f}T" if v >= 1e12 else f"{sym}{v / 1e9:,.1f}B"


@st.cache_data(ttl=1800, show_spinner=False, max_entries=48)
def stats(ticker: str, market: str) -> dict:
    """화면용 핵심 지표 (야후 + 한국은 네이버)."""
    out: dict = {}
    try:
        if market == "kr":
            ks = K.key_stats(K.code_of(ticker))
            out.update(per=ks.get("per"), fpe=ks.get("cnsPer"), pbr=ks.get("pbr"), div=ks.get("dividendYieldRatio"),
                       mcap=(ks.get("marketValue") or 0) * 1e8 or None, hi52=ks.get("highPriceOf52Weeks"), lo52=ks.get("lowPriceOf52Weeks"),
                       target_mean=ks.get("target_mean"), rec_mean=ks.get("recomm_mean"), foreign=ks.get("foreignRate"))
        if market != "crypto":
            inf = D.info(ticker) or {}
            g = lambda k: D.safe_float(inf.get(k))  # noqa: E731
            for k, src in (("per", "trailingPE"), ("fpe", "forwardPE"), ("pbr", "priceToBook"), ("mcap", "marketCap"), ("beta", "beta"),
                           ("hi52", "fiftyTwoWeekHigh"), ("lo52", "fiftyTwoWeekLow"), ("target_mean", "targetMeanPrice"),
                           ("target_high", "targetHighPrice"), ("target_low", "targetLowPrice"), ("n_analysts", "numberOfAnalystOpinions"),
                           ("short", "shortPercentOfFloat"), ("avgvol", "averageVolume"), ("inst", "heldPercentInstitutions"),
                           ("roe", "returnOnEquity"), ("margin", "operatingMargins"), ("rev_g", "revenueGrowth")):
                if out.get(k) is None and g(src) is not None:
                    out[k] = g(src)
            if out.get("div") is None and g("dividendYield") is not None:
                out["div"] = g("dividendYield")
            out["rec"] = inf.get("recommendationKey")
            out["sector"] = SECTOR_KO.get(inf.get("sector"), inf.get("sector"))
            out["industry"] = inf.get("industry")
            out["etf"] = inf.get("quoteType") == "ETF"
    except Exception:
        pass
    return out


def _ring(v, color, size=78, label=""):
    v = 0 if v is None or not np.isfinite(v) else max(0, min(100, v))
    r, c = 32, 2 * np.pi * 32
    return (f"<svg width='{size}' height='{size}' viewBox='0 0 80 80'><circle cx='40' cy='40' r='{r}' fill='none' stroke='#1E2230' stroke-width='8'/>"
            f"<circle cx='40' cy='40' r='{r}' fill='none' stroke='{color}' stroke-width='8' stroke-linecap='round' stroke-dasharray='{c * v / 100:.1f} {c:.1f}'"
            f" transform='rotate(-90 40 40)'/><text x='40' y='46' text-anchor='middle' font-size='22' font-weight='800' fill='#F2F4F8'>{v:.0f}</text>"
            f"<text x='40' y='60' text-anchor='middle' font-size='8.5' fill='#8B90A0'>{label}</text></svg>")


def _ret(c: pd.Series, days: int):
    if len(c) < 2:
        return None
    base = c[c.index <= c.index[-1] - pd.Timedelta(days=days)]
    return (c.iloc[-1] / base.iloc[-1] - 1) * 100 if len(base) else None


def hero(a: S.Analysis, mkt: str, quote: dict, live: bool):
    st.markdown(CSS, unsafe_allow_html=True)
    s = stats(a.ticker, a.market)
    px = quote.get("가격") or a.price
    chg = quote.get("등락%")
    if chg is None:
        chg = (a.px["close"].iloc[-1] / a.px["close"].iloc[-2] - 1) * 100
    col = UP if chg >= 0 else DOWN
    hi52 = s.get("hi52") or float(a.px["high"].iloc[-252:].max())
    lo52 = s.get("lo52") or float(a.px["low"].iloc[-252:].min())
    pos = (px - lo52) / (hi52 - lo52) * 100 if hi52 > lo52 else 50
    chips = [a.ticker, mkt] + [x for x in (s.get("sector"), s.get("industry")) if x] + (["ETF"] if s.get("etf") else [])
    dot = (f"<span class='live-dot'></span>LIVE {datetime.now(__import__("datetime").timezone(__import__("datetime").timedelta(hours=9))):%H:%M:%S} · " if live else "") + html.escape(str(quote.get("출처", "일봉 종가")))
    vol = a.px["volume"].iloc[-1]
    avgv = s.get("avgvol") or a.px["volume"].iloc[-21:-1].mean()
    items = [("시가총액", _cap(s.get("mcap"), a.market)), ("PER", _f(s.get("per"), 1) + (f" · 선행 {_f(s.get('fpe'), 1)}" if s.get("fpe") else "")),
             ("PBR", _f(s.get("pbr"), 2)), ("배당수익률", f"{_f(s.get('div'), 2)}%" if s.get("div") is not None else "-"),
             ("거래량 / 평균", f"{vol / avgv:.1f}배" if avgv else "-"),
             ("52주 고점 대비", f"{(px / hi52 - 1) * 100:+.1f}%"),
             ("EMA200 대비", f"{(px / a.bf['ema200'].iloc[-1] - 1) * 100:+.1f}%" if pd.notna(a.bf["ema200"].iloc[-1]) else "-"),
             ("외국인 지분" if a.market == "kr" else "베타", f"{_f(s.get('foreign'), 1)}%" if a.market == "kr" else _f(s.get("beta"), 2))]
    if a.market == "crypto":
        items = [x for x in items if x[0] in ("거래량 / 평균", "52주 고점 대비", "EMA200 대비")]
        items += [("52주 저점 대비", f"{(px / lo52 - 1) * 100:+.1f}%"), ("ATR(변동폭)", f"{(a.bf['close'].pct_change().iloc[-20:].std() * 100):.1f}%/일")]
    stat_html = "".join(f"<div class='ov-stat'><div class='k'>{k}</div><div class='v'>{v}</div></div>" for k, v in items)
    st.markdown(f"""<div class='ov-hero'><div class='ov-top'><div style='min-width:0'>
<div class='ov-name'>{html.escape(a.name)}</div><div>{''.join(f"<span class='ov-chip'>{html.escape(str(c))}</span>" for c in chips)}</div></div>
<div class='ov-px'><span class='p'>{fmt_px(px)}</span><span class='c' style='color:{col}'>{'▲' if chg >= 0 else '▼'} {abs(chg):.2f}%</span>
<div class='s'>{dot}</div></div></div>
<div class='ov-range'><div class='lb'><span>52주 최저 {fmt_px(lo52)}</span><span>52주 위치 {pos:.0f}%</span><span>52주 최고 {fmt_px(hi52)}</span></div>
<div class='ov-track'><i style='left:calc({max(0, min(100, pos)):.1f}% - 2px)'></i></div></div>
<div class='ov-stats'>{stat_html}</div></div>""", unsafe_allow_html=True)


def conclusion(report_md: str) -> str:
    m = re.search(r"#####\s*한 줄 결론\s*\n(.+?)(?:\n#####|\Z)", report_md, re.S)
    txt = (m.group(1) if m else "").strip()
    txt = re.sub(r"\*\*\s*\*\*\s*—?\s*", "", txt).replace("**", "")
    return txt.split("\n")[0].strip(" -—")


def dashboard(a: S.Analysis, report_md: str, ne: dict | None):
    s = stats(a.ticker, a.market)
    t = a.blocks["technical"].extra
    price = a.price
    concl = conclusion(report_md)
    if concl:
        st.markdown(f"<div class='ov-quote'>💡 {html.escape(concl)}</div>", unsafe_allow_html=True)

    # 경고 · 특수 신호 태그
    # 경고가 여러 개 쌓이면 익숙해져서 중요한 걸 놓친다 → 가장 중요한 1개만 크게, 나머지는 '그 밖의 알림' 으로 접기
    #   중요도: 빨강(위험·투매·고점) > 주황(주의) > 초록(좋은 신호) > 파랑(참고). '시장 환경' 경고는 판정 카드 배지에 이미 있어 뺌.
    tags = []
    for al in a.alerts:
        if al.startswith(("🔴", "🚨", "📉")):
            tags.append((0, al, "#FF1744"))
        elif al.startswith(("🟢", "⛏", "👔", "🏦", "📈")):
            tags.append((2, al, "#00C853"))
        else:
            tags.append((3, al, "#42A5F5"))
    for w in a.warnings:
        if w.startswith("시장 환경이 나빠요"):
            continue
        tags.append((1, "⚠️ " + w, "#FF9100"))
    tags.sort(key=lambda x: x[0])
    if tags:
        _tag = lambda x, c: f"<span class='ov-tag' style='color:{c};border-color:{c}55;background:{c}12'>{html.escape(x)}</span>"  # noqa: E731
        more = ""
        if len(tags) > 1:
            more = (f"<details class='ov-more'><summary>그 밖의 알림 {len(tags) - 1}개</summary><div class='ov-tags' style='margin-top:6px'>"
                    + "".join(_tag(x, c) for _, x, c in tags[1:]) + "</div></details>"
                    "<style>.ov-more{margin:-4px 0 10px}.ov-more summary{cursor:pointer;color:#8C92A6;font-size:13px;list-style:none}"
                    ".ov-more summary::-webkit-details-marker{display:none}.ov-more summary::before{content:'＋ ';color:#64B5F6}"
                    ".ov-more[open] summary::before{content:'－ '}</style>")
        st.markdown("<div class='ov-tags'>" + _tag(tags[0][1], tags[0][2]) + "</div>" + more, unsafe_allow_html=True)

    # ① 판정 · 바닥 · 고점 · 플랜
    plan = a.plan or {}
    act, acol = plan.get("action", a.label), plan.get("color", a.color)
    trend = a.trend or {}
    verdict = (f"<div class='ov-card'><h5>오늘의 판정</h5><div class='ov-act' style='color:{acol}'>{html.escape(str(act))}</div>"
               f"<div class='small' style='color:{trend.get('color', '#8B90A0')};line-height:1.5'>{html.escape(trend.get('text', ''))}</div>"
               f"<div style='margin-top:8px'><span class='badge' style='color:{a.regime.color};border-color:{a.regime.color}'>시장 환경 · {html.escape(str(a.regime.label))}</span></div></div>")
    bot = (f"<div class='ov-card'><h5>바닥 점수 · 매수 관점</h5><div class='ov-ring'>{_ring(a.total, a.color, label='/ 100')}"
           f"<div><div class='g' style='color:{a.color}'>{a.label}</div>" + (f"<div class='t'>시장 환경 반영 전 {_f(a.raw_total, 0)}점</div>" if abs(a.regime.multiplier - 1) > 0.005 else "") + f"<div class='t'>마지막 바닥 신호 {t['last_signal_date'].strftime('%y.%m.%d') if t.get('last_signal_date') is not None else '없음'}</div></div></div></div>")
    tc = top_color(a.top_total)
    top = (f"<div class='ov-card'><h5>고점 점수 · 매도 관점</h5><div class='ov-ring'>{_ring(a.top_total, tc, label='/ 100')}"
           f"<div><div class='g' style='color:{tc}'>{'과열' if (a.top_total or 0) >= 70 else '주의' if (a.top_total or 0) >= 55 else '과열 아님'}</div>"
           f"<div class='t'>차트 과열 {a.blocks['top'].extra.get('tech_top', 0):.0f} · 주변 분위기 {_f(a.blocks['top'].score, 0)}</div>"
           f"<div class='t' title='70 넘으면 많이 오름 · 30 아래면 많이 내림'>과열도(RSI) 일봉 {t['rsi']:.0f} · 주봉 {t['htf_rsi'] or 0:.0f}</div></div></div></div>")
    rows = ""
    if plan.get("entries"):
        for e in plan["entries"][:3]:
            rows += f"<div class='ov-row'><span class='k'>🟢 {e['차수']} 매수</span><span class='v'>{fmt_px(e['가격'])} <span class='small'>({(e['가격'] / price - 1) * 100:+.1f}%)</span></span></div>"
        if plan.get("stop"):
            rows += f"<div class='ov-row'><span class='k'>🔴 손절</span><span class='v'>{fmt_px(plan['stop'])} <span class='small'>({(plan['stop'] / price - 1) * 100:+.1f}%)</span></span></div>"
        for tg in plan.get("targets", [])[:2]:
            rows += f"<div class='ov-row'><span class='k'>🟠 목표 {tg['구분']}</span><span class='v'>{fmt_px(tg['가격'])} <span class='small'>({(tg['가격'] / price - 1) * 100:+.1f}%)</span></span></div>"
    else:
        rows = "<div class='small'>매매 플랜 데이터 없음</div>"
    planc = f"<div class='ov-card'><h5>매매 플랜 (현재가 대비)</h5>{rows}</div>"
    st.markdown(f"<div class='ov-grid'>{verdict}{bot}{top}{planc}</div>", unsafe_allow_html=True)

    # ② 점수 구성 · 체크리스트 · 애널리스트/수익률
    bars = ""
    for k, w in a.weights.items():
        sc = a.blocks[k].score
        bars += (f"<div class='ov-blk'><div class='h'><span>{S.TITLES[k]} <span class='small'>×{w:.0%} · 커버리지 {a.blocks[k].coverage:.0%}</span></span>"
                 f"<span style='color:{score_color(sc)}'>{_f(sc, 0)}</span></div><div class='ov-bar'><div style='width:{0 if sc is None else sc:.0f}%;background:{score_color(sc)}'></div></div></div>")
    blocks = f"<div class='ov-card'><h5>바닥 점수 구성</h5>{bars}</div>"

    chk = []
    e200 = a.bf["ema200"].iloc[-1]
    if pd.notna(e200):
        d = (price / e200 - 1) * 100
        chk.append(("✅" if d > 0 else "🔴", f"장기 추세 <b>{'EMA200 위' if d > 0 else 'EMA200 아래'}</b> ({d:+.1f}%)"))
    r = t["rsi"]
    chk.append(("🟡" if r < 30 or r > 70 else "✅", f"RSI <b>{r:.0f}</b> — {'과매도' if r < 30 else '과매수' if r > 70 else '보통'}"))
    vs = a.blocks.get("valuation")
    if vs is not None and vs.score is not None:
        chk.append(("✅" if vs.score >= 60 else "🟡" if vs.score >= 40 else "🔴", f"밸류 점수 <b>{vs.score:.0f}</b>" + (" (가치 함정 상한)" if vs.cap else "")))
    fl = a.blocks.get("flow")
    if fl is not None and fl.score is not None:
        chk.append(("✅" if fl.score >= 60 else "🟡" if fl.score >= 40 else "🔴", f"외국인·기관 수급 <b>{fl.score:.0f}</b>"))
    h20 = (a.hits or {}).get("20봉") or {}
    if h20.get("n"):
        good = (h20.get("win") or 0) >= (h20.get("base_win") or 0)
        chk.append(("✅" if good else "🟡", f"과거 BOTTOM 신호 20봉 승률 <b>{h20['win']:.0f}%</b> (평소 {h20['base_win']:.0f}%, {h20['n']}회)"))
    if ne:
        chk.append(("🟡" if ne["days"] <= 7 else "📅", f"실적 발표 <b>D-{ne['days']}</b> ({ne['date']}) — 발표 전후 변동성 주의" if ne["days"] <= 7
                    else f"다음 실적 발표 D-{ne['days']} ({ne['date']})"))
    if s.get("short") is not None:
        sp = s["short"] * 100
        chk.append(("🟡" if sp >= 10 else "✅", f"공매도 비중 <b>{sp:.1f}%</b> (유통주식 대비)"))
    if s.get("rev_g") is not None:
        chk.append(("✅" if s["rev_g"] > 0.1 else "🟡" if s["rev_g"] > 0 else "🔴", f"매출 성장 <b>{s['rev_g'] * 100:+.1f}%</b> (전년 동기)"))
    # 전문가 지표: 상대강도(RS) · 재무 건전성(F-점수) · 코인 청산
    try:
        from .. import pro_data as PD
        if a.market == "crypto":
            lq = PD.crypto_liquidations(a.ticker.split("-")[0]) or {}
            h = lq.get("h24") or lq.get("h1") or {}
            if h.get("total"):
                win = f"최근 {lq.get('covered_h', 24):.0f}시간" if not lq.get("complete_24h") else "24시간"
                lp = h.get("long_pct") or 0
                chk.append(("🔴" if lp >= 70 else "🟡" if lp >= 55 else "✅",
                            f"{win} 청산 <b>롱 ${h['long'] / 1e6:,.1f}M · 숏 ${h['short'] / 1e6:,.1f}M</b> (롱 {lp:.0f}%)"))
            if lq.get("oi_chg_24h") is not None:
                chk.append(("📊", f"미결제약정 24시간 변화 <b>{lq['oi_chg_24h']:+.1f}%</b>"))
        else:
            rs = PD.rs_rating(a.ticker)
            if rs and rs.get("rating"):
                r_ = rs["rating"]
                chk.append(("✅" if r_ >= 80 else "🟡" if r_ >= 50 else "🔴",
                            f"상대강도 RS <b>{r_}</b> — {rs.get('market_ko', '')} {rs.get('universe_n', '')}종목 중 "
                            + (f"상위 {100 - r_ + 1}%" if r_ >= 50 else f"하위 {r_}% (시장보다 약함)")))
            fs = PD.f_score(a.ticker)
            if fs and fs.get("score") is not None:
                sc_ = fs["score"]
                chk.append(("✅" if sc_ >= 7 else "🟡" if sc_ >= 4 else "🔴", f"재무 건전성 F-점수 <b>{sc_}/9</b> ({fs.get('grade', '')})"))
    except Exception:
        pass
    chkc = "<div class='ov-card'><h5>핵심 체크리스트</h5>" + "".join(f"<div class='ov-chk'><span>{i}</span><span>{x}</span></div>" for i, x in chk) + "</div>"

    # 애널리스트 · 적정가 밴드
    an = ""
    tm, th, tl = s.get("target_mean"), s.get("target_high"), s.get("target_low")
    if tm:
        rec = REC_KO.get(s.get("rec") or "", None)
        if a.market == "kr" and s.get("rec_mean"):
            rm = s["rec_mean"]
            rec = ("적극 매수", "#00C853") if rm >= 4.5 else ("매수", "#64DD17") if rm >= 3.5 else ("중립", "#FFD600") if rm >= 2.5 else ("매도", "#FF1744")
        nan_txt = f" · {int(s['n_analysts'])}명" if s.get("n_analysts") else ""
        lo, hi = min(x for x in (tl or tm, price, tm) if x), max(x for x in (th or tm, price, tm) if x)
        p = lambda x: (x - lo) / (hi - lo) * 100 if hi > lo else 50  # noqa: E731
        an = (f"<div class='ov-row'><span class='k'>애널리스트 의견</span><span class='v' style='color:{rec[1] if rec else '#E6E8EE'}'>{rec[0] if rec else '-'}"
              f"{nan_txt}</span></div>"
              f"<div class='ov-row'><span class='k'>평균 목표가</span><span class='v'>{fmt_px(tm)} <span style='color:{UP if tm >= price else DOWN}'>({(tm / price - 1) * 100:+.1f}%)</span></span></div>"
              f"<div style='position:relative;height:8px;border-radius:4px;background:#1E2230;margin:12px 0 4px'>"
              f"<div style='position:absolute;left:{p(tl or tm):.0f}%;right:{100 - p(th or tm):.0f}%;top:0;bottom:0;background:#2962FF55;border-radius:4px'></div>"
              f"<i style='position:absolute;left:calc({p(tm):.0f}% - 1px);top:-3px;width:2px;height:14px;background:#64DD17'></i>"
              f"<i style='position:absolute;left:calc({p(price):.0f}% - 2px);top:-4px;width:4px;height:16px;border-radius:2px;background:#fff'></i></div>"
              f"<div class='small' style='display:flex;justify-content:space-between'><span>최저 {fmt_px(tl) if tl else '-'}</span><span>⬜ 현재가 · 🟩 평균</span>"
              f"<span>최고 {fmt_px(th) if th else '-'}</span></div>")
    fair = (vs.extra if vs is not None else {}) or {}
    if fair.get("fair"):
        fb, ff, fu = fair.get("fair_bear"), fair.get("fair"), fair.get("fair_bull")
        an += (f"<div class='ov-row' style='margin-top:8px'><span class='k'>적정가 (비관 · 기준 · 낙관)</span><span class='v'>{fmt_px(fb) if fb else '-'} · "
               f"<b>{fmt_px(ff)}</b> · {fmt_px(fu) if fu else '-'}</span></div>"
               f"<div class='ov-row'><span class='k'>기준 적정가 대비</span><span class='v' style='color:{UP if ff >= price else DOWN}'>{(ff / price - 1) * 100:+.1f}% 여력</span></div>")
    if not an:
        an = "<div class='small'>애널리스트·적정가 데이터 없음</div>"
    c = a.px["close"]
    rets = [("1일", (c.iloc[-1] / c.iloc[-2] - 1) * 100), ("1주", _ret(c, 7)), ("1개월", _ret(c, 30)), ("3개월", _ret(c, 91)),
            ("6개월", _ret(c, 182)), ("연초 이후", (c.iloc[-1] / c[c.index < pd.Timestamp(c.index[-1].year, 1, 1)].iloc[-1] - 1) * 100
                                    if (c.index < pd.Timestamp(c.index[-1].year, 1, 1)).any() else None), ("1년", _ret(c, 365)), ("3년", _ret(c, 1095))]
    rh = "".join(f"<div class='ov-ret'><div class='k'>{k}</div><div class='v' style='color:{'#8B90A0' if v is None else UP if v >= 0 else DOWN}'>"
                 f"{'-' if v is None else f'{v:+.1f}%'}</div></div>" for k, v in rets)
    anc = f"<div class='ov-card'><h5>애널리스트 · 적정가</h5>{an}<h5 style='margin-top:14px'>기간 수익률</h5><div class='ov-rets'>{rh}</div></div>"
    st.markdown(f"<div class='ov-grid2'>{blocks}{chkc}{anc}</div>", unsafe_allow_html=True)

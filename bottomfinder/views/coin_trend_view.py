"""⚡ 단타 → ₿ 코인 추세 — 코인 22개의 N일 평균 추세 · 시장 온도 · 나눠 담기 모의 투자 · 코인별 자세히 (단타와 별도)."""
from __future__ import annotations

import html
import json

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from .. import coin_trend as T
from .dt_sim_view import CSS, DN, MUTED, UP, man, won

LIB = "https://unpkg.com/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"
CSS2 = """<style>
.bt-hero{border-radius:14px;padding:14px 16px;margin:4px 0 10px;border:1px solid}
.bt-hero .t{font-size:22px;font-weight:800}.bt-hero .s{color:#C9CDD8;font-size:14px;margin-top:4px;line-height:1.6}
.ct-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:center;padding:9px 0;border-bottom:1px dashed #1E2433}
.ct-row:last-child{border-bottom:none}.ct-row b{color:#E6E8EE;font-size:14px}.ct-row .m{color:#7C8296;font-size:12px;margin-top:2px}
.ct-row .r{text-align:right;white-space:nowrap}.ct-row .r b{font-size:14px}.ct-row .r .m{font-size:11px}
.ct-tag{display:inline-block;border-radius:6px;padding:1px 6px;font-size:11px;font-weight:700;margin-left:6px;vertical-align:1px}
</style>"""


@st.cache_data(ttl=1800, show_spinner=False)
def _data() -> dict:
    return T.load_all()


def _usd(v: float | None) -> str:
    if v is None:
        return "-"
    a = abs(v)
    d = 0 if a >= 1000 else 2 if a >= 1 else 4 if a >= 0.01 else 6
    return f"${v:,.{d}f}"


def _pc(v: float | None, d: int = 1) -> str:
    if v is None:
        return "-"
    return f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v) * 100:,.{d}f}%"


def _c(v: float | None) -> str:
    return MUTED if v is None else UP if v > 0 else DN if v < 0 else MUTED


def _t(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%d")


def _num(v) -> float | None:
    try:
        v = float(v)
        return v if v == v else None
    except Exception:  # noqa: BLE001
        return None


# ───────── 트레이딩뷰 같은 차트 (끌어서 이동 · 두 손가락/휠로 확대·축소) ─────────
_CHART = """<div id="bar"></div><div id="c"></div>
<style>html,body{margin:0;background:#131722;font-family:Pretendard,-apple-system,sans-serif}
#bar{display:flex;gap:4px;padding:4px 2px 6px;flex-wrap:wrap}#bar button{background:#1E2230;color:#9AA0B4;border:1px solid #2A2E39;border-radius:6px;padding:3px 9px;font-size:12px;cursor:pointer}
#bar button.on{background:#2962FF;color:#fff;border-color:#2962FF}#c{height:__H__px;position:relative}
#lg{position:absolute;left:6px;top:4px;z-index:3;font-size:12px;color:#C9CDD8;pointer-events:none}</style>
<script src="__LIB__"></script><script>
const D = __DATA__;
const el = document.getElementById('c'); const lg = document.createElement('div'); lg.id = 'lg'; el.appendChild(lg);
const pf = D.dec != null ? {type: 'price', precision: D.dec, minMove: Math.pow(10, -D.dec)} : undefined;
const ch = LightweightCharts.createChart(el, {autoSize: true, layout: {background: {type: 'solid', color: '#131722'}, textColor: '#9AA0B4', fontSize: 11, attributionLogo: false},
  grid: {vertLines: {color: '#1A1E2A'}, horzLines: {color: '#1A1E2A'}}, rightPriceScale: {borderColor: '#2A2E39', mode: D.log ? 1 : 0},
  timeScale: {borderColor: '#2A2E39', rightOffset: 4, barSpacing: 6}, crosshair: {mode: 0},
  handleScroll: {mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false},
  handleScale: {mouseWheel: true, pinch: true, axisPressedMouseMove: true, axisDoubleClickReset: true}, localization: {locale: 'ko-KR'}});
const S = [];
(D.series || []).forEach(s => { let x;
  if (s.type === 'candle') x = ch.addCandlestickSeries({upColor: '#EF5350', downColor: '#2962FF', borderVisible: false, wickUpColor: '#EF5350', wickDownColor: '#2962FF', priceFormat: pf});
  else if (s.type === 'base') x = ch.addBaselineSeries({baseValue: {type: 'price', price: s.base}, topLineColor: '#00E676', topFillColor1: 'rgba(0,230,118,.28)', topFillColor2: 'rgba(0,230,118,.03)',
       bottomLineColor: '#FF5252', bottomFillColor1: 'rgba(255,82,82,.03)', bottomFillColor2: 'rgba(255,82,82,.28)', lineWidth: 2, priceFormat: {type: 'price', precision: 0, minMove: 1}});
  else x = ch.addLineSeries({color: s.color, lineWidth: s.w || 2, priceLineVisible: false, lastValueVisible: s.last !== false, priceFormat: s.pf || pf, lineStyle: s.dash ? 2 : 0});
  if (s.rg) x.applyOptions({autoscaleInfoProvider: () => ({priceRange: {minValue: s.rg[0], maxValue: s.rg[1]}})});
  x.setData(s.data); if (s.markers) x.setMarkers(s.markers);
  (s.lines || []).forEach(l => x.createPriceLine({price: l.p, color: l.c, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: l.t || ''}));
  S.push([s, x]); });
const fmt = v => v == null ? '-' : D.pct ? ((v - 1) * 100).toFixed(1) + '%' : Number(v).toLocaleString(undefined, {maximumFractionDigits: D.dec ?? 2});
ch.subscribeCrosshairMove(p => { if (!p || !p.time) { lg.innerHTML = ''; return; }
  lg.innerHTML = S.map(([s, x]) => { const d = p.seriesData.get(x); if (!d) return ''; const v = d.close ?? d.value;
    return `<span style="color:${s.color || '#E6E8EE'}">${s.name || ''} <b>${s.unit === '%' ? Number(v).toFixed(0) + '%' : fmt(v)}</b></span>`; }).join(' &nbsp;'); });
const ts = ch.timeScale(), n = (D.series[0] || {data: []}).data.length;
const R = {'3M': 90, '1Y': 365, '3Y': 1095, 'ALL': 1e9}, NM = {'3M': '3개월', '1Y': '1년', '3Y': '3년', 'ALL': '전체'};
const bar = document.getElementById('bar');
function setR(k) { const m = Math.min(n, R[k]); ts.setVisibleLogicalRange({from: n - m - 0.5, to: n + 3}); bar.querySelectorAll('[data-r]').forEach(b => b.classList.toggle('on', b.dataset.r === k)); }
Object.keys(R).forEach(k => { const b = document.createElement('button'); b.dataset.r = k; b.textContent = NM[k]; b.onclick = () => setR(k); bar.appendChild(b); });
const lb = document.createElement('button'); lb.textContent = '로그'; lb.classList.toggle('on', !!D.log);
lb.onclick = () => { D.log = !D.log; ch.priceScale('right').applyOptions({mode: D.log ? 1 : 0}); lb.classList.toggle('on', D.log); }; bar.appendChild(lb);
const fb = document.createElement('button'); fb.textContent = '맞춤'; fb.onclick = () => { ts.fitContent(); bar.querySelectorAll('[data-r]').forEach(b => b.classList.remove('on')); }; bar.appendChild(fb);
setR(D.range || '1Y');
</script>"""


def _lw(data: dict, height: int = 320):
    h = _CHART.replace("__LIB__", LIB).replace("__H__", str(height)).replace("__DATA__", json.dumps(data, ensure_ascii=False))
    components.html(h, height=height + 40)


def _line(s: pd.Series, mul: float = 1.0) -> list[dict]:
    return [{"time": _t(t), "value": round(float(v) * mul, 8)} for t, v in s.items() if v == v]


def _dec(price: float) -> int:
    a = abs(price)
    return 0 if a >= 1000 else 2 if a >= 1 else 4 if a >= 0.01 else 6


def _coin_chart(a: dict, coin: str):
    o = a["ohlc"]
    cand = [{"time": _t(t), "open": float(r.open), "high": float(r.high), "low": float(r.low), "close": float(r.close)} for t, r in o.iterrows()]
    mk = []
    for t in a["trades"] + ([{**a["open"], "sell_d": None}] if a["open"] else []):
        mk.append({"time": _t(t["buy_d"]), "position": "belowBar", "color": UP, "shape": "arrowUp", "text": ""})
        if t.get("sell_d") is not None:
            mk.append({"time": _t(t["sell_d"]), "position": "aboveBar", "color": DN, "shape": "arrowDown", "text": _pc(t['pct'], 0)})
    mk.sort(key=lambda x: x["time"])
    sma = a["sma_s"].dropna()
    _lw({"dec": _dec(a["price"]), "range": "1Y", "series": [
        {"type": "candle", "name": coin, "data": cand, "markers": mk},
        {"type": "line", "name": f"{a['n']}일 평균", "color": "#F5A623", "data": _line(sma)}]}, 360)


# ───────── 화면 ─────────
def render():
    st.markdown(CSS + CSS2, unsafe_allow_html=True)
    with st.spinner("코인 22개 일봉을 불러오는 중…"):
        data = _data()
    if len(data) < 5:
        st.warning("코인 일봉을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.")
        return
    n = st.segmented_control("평균 기간", list(T.NS), default=50, key="ct_n", format_func=lambda x: f"{x}일 평균") or 50
    A = {k: T.analyze(v, n) for k, v in data.items()}
    M = T.market(data, n)

    # ── 1. 코인 시장 온도
    b = M["now"]
    lvl, col = (("강세장 — 대부분 코인이 오르는 중", UP) if b >= 70 else ("중립 — 오르는 코인 · 내리는 코인 반반", "#FFD54F") if b >= 40
                else ("약세장 — 대부분 코인이 내리는 중", DN))
    st.markdown(f"<div class='bt-hero' style='background:{col}12;border-color:{col}55'><div class='t' style='color:{col}'>🌡 코인 시장 온도 {b:.0f}°</div>"
                f"<div class='s'>코인 {M['n_all']}개 중 <b>{M['n_up']}개</b>가 {n}일 평균 위 · {lvl}<br>"
                f"{'지금 보유 구간: ' + ' · '.join(M['in_now']) if M['in_now'] else '지금은 모든 코인이 현금 구간이에요.'}</div></div>", unsafe_allow_html=True)
    br = M["breadth"]
    _lw({"range": "1Y", "series": [{"type": "base", "base": 50, "name": "온도", "unit": "%", "rg": [0, 100], "color": "#E6E8EE", "data": _line(br),
                                    "lines": [{"p": 70, "c": "#00E67688", "t": "강세"}, {"p": 30, "c": "#FF525288", "t": "약세"}]}]}, 220)
    st.caption(f"온도 = {n}일 평균 위에 있는 코인 비율. 70° 위는 강세장, 30° 아래는 약세장이었어요.")

    # ── 2. 나눠 담기 모의 투자
    pr, ph = M["paper_rule"], M["paper_hold"]
    st.markdown(f"<div class='sm-h'><span>💰 {M['n_all']}개 코인 나눠 담기 — {M['paper_start']:%Y-%m-%d} 부터 {man(T.PAPER_CASH)}</span></div>", unsafe_allow_html=True)
    vr, vh = T.PAPER_CASH * (1 + pr["total"]), T.PAPER_CASH * (1 + ph["total"])
    cards = [("규칙대로 (평균 위 코인만 보유)", f"<span style='color:{_c(pr['total'])}'>{man(vr)}</span>", f"{won(vr - T.PAPER_CASH)} ({_pc(pr['total'])})"),
             ("그냥 나눠 들고 있었다면", f"<span style='color:{_c(ph['total'])}'>{man(vh)}</span>", f"{won(vh - T.PAPER_CASH)} ({_pc(ph['total'])})"),
             ("2018년부터 규칙대로", f"<span style='color:{_c(M['rule']['total'])}'>{_pc(M['rule']['total'], 0)}</span>", f"가장 크게 빠졌을 때 {_pc(M['rule']['dd'], 0)}"),
             ("2018년부터 그냥 보유", f"<span style='color:{_c(M['hold']['total'])}'>{_pc(M['hold']['total'], 0)}</span>", f"가장 크게 빠졌을 때 {_pc(M['hold']['dd'], 0)}")]
    st.markdown("<div class='sm-grid'>" + "".join(f"<div class='sm-c'><div class='k'>{k}</div><div class='v'>{v}</div><div class='s'>{s}</div></div>" for k, v, s in cards) + "</div>",
                unsafe_allow_html=True)
    _lw({"range": "ALL", "log": True, "pct": True, "series": [
        {"type": "line", "name": "규칙대로", "color": "#00E676", "data": _line(M["rule"]["eq"]), "pf": {"type": "price", "precision": 2, "minMove": 0.01}},
        {"type": "line", "name": "그냥 보유", "color": "#9AA0B4", "w": 1, "data": _line(M["hold"]["eq"]), "pf": {"type": "price", "precision": 2, "minMove": 0.01}}]}, 240)
    st.caption("2018년부터 1을 넣었다면 (로그 눈금). 매일 그날 쓸 수 있는 코인에 같은 돈을 나눠, 코인마다 평균 위면 보유 · 아래면 현금.")

    # ── 3. 코인별 추세
    order = sorted(A, key=lambda k: (not A[k]["state"], -(A[k]["live_gap"] or 0)))
    rows = []
    for k in order:
        a = A[k]
        tag = (f"<span class='ct-tag' style='background:#00E67622;color:{UP}'>보유</span>" if a["state"]
               else "<span class='ct-tag' style='background:#7C829622;color:#B0B6C8'>현금</span>")
        flip = (a["live_gap"] > 0) != a["state"]
        rows.append(f"<div class='ct-row'><div><b>{k}</b> <span style='color:#9AA0B4;font-size:12px'>{T.COINS[k][0]}</span>{tag}"
                    f"{'<span class=ct-tag style=background:#FFD54F22;color:#FFD54F>오늘 바뀔 수도</span>' if flip else ''}"
                    f"<div class='m'>{_usd(a['price'])} · 평균보다 <span style='color:{_c(a['live_gap'])}'>{_pc(a['live_gap'])}</span> · "
                    f"{(a['since'] + pd.Timedelta(days=1)):%m/%d} 부터 · 30일 {_pc(a['chg30'])}</div></div>"
                    f"<div class='r'><b style='color:{_c(a['y1_rule'])}'>{_pc(a['y1_rule'], 0)}</b><div class='m'>1년 규칙대로 · 그냥 보유 {_pc(a['y1_hold'], 0)}</div></div></div>")
    st.markdown(f"<div class='sm-h'><span>📋 코인별 추세 ({n}일 평균)</span><span style='color:#7C8296;font-weight:500'>최근 1년 성적</span></div>"
                f"<div class='sl' style='max-height:440px'>{''.join(rows)}</div>", unsafe_allow_html=True)
    beat = sum(A[k]["y1_rule"] > A[k]["y1_hold"] for k in A)
    st.caption(f"최근 1년, 규칙대로가 그냥 보유보다 나았던 코인 {beat}/{len(A)}개")

    # ── 4. 코인 자세히
    st.markdown("<div class='sm-h'><span>🔎 코인 자세히</span></div>", unsafe_allow_html=True)
    coin = st.selectbox("코인", order, index=order.index("BTC") if "BTC" in order else 0, key="ct_coin",
                        format_func=lambda k: f"{k} {T.COINS[k][0]} · {'🟢 보유' if A[k]['state'] else '⚪ 현금'}", label_visibility="collapsed")
    detail(coin, A[coin])
    st.markdown(f"<div class='sm-note'>{html.escape(f'규칙: 하루가 끝났을 때(한국 오전 9시) 종가가 최근 {n}일 평균보다 높으면 보유, 낮으면 현금. 단타가 아니라 몇 주~몇 달 들고 가는 추세 따라가기예요.')}<br>"
                f"{html.escape('작은 손해(−2~5%)를 여러 번 보고 큰 상승 한 번에서 크게 버는 방식이라 손해 본 횟수가 더 많을 수 있어요. 과거 성적은 같은 데이터로 고른 규칙이라 앞으로는 더 낮을 수 있고, 규칙대로 해도 크게 빠진 해(2018 · 2022년)가 있었어요. 투자 권유가 아니에요.')}</div>",
                unsafe_allow_html=True)


def detail(coin: str, a: dict):
    n, hold = a["n"], a["state"]
    since = a["since"] + pd.Timedelta(days=1)
    if hold:
        col, bg, title, tip = UP, "rgba(0,230,118,.08)", f"🟢 {coin} 보유 구간", f"{n}일 평균 아래로 마감하는 날, 다음 날 아침(한국 오전 9시) 팔고 현금으로."
    else:
        col, bg, title, tip = "#B0B6C8", "rgba(176,182,200,.07)", f"⚪ {coin} 현금 구간 · 기다리는 중", f"{n}일 평균 위로 마감하는 날, 다음 날 아침(한국 오전 9시) 산다."
    flip = (a["live_gap"] > 0) != hold
    live = (f"지금 {_usd(a['price'])} — 오늘 기준 {n}일 평균 {_usd(a['live_sma'])} 보다 {_pc(a['live_gap'])}"
            + (" → <b>이대로 오늘 마감하면 신호가 바뀝니다</b>" if flip else " → 오늘 마감해도 그대로"))
    st.markdown(f"<div class='bt-hero' style='background:{bg};border-color:{col}55'><div class='t' style='color:{col}'>{title}</div>"
                f"<div class='s'>{since:%Y-%m-%d} 부터 · 어제 종가 {_usd(a['last_close'])} / {n}일 평균 {_usd(a['sma'])} ({_pc(a['gap'])})<br>{live}<br>{tip}</div></div>",
                unsafe_allow_html=True)
    _coin_chart(a, coin)
    st.caption("끌어서 이동 · 두 손가락(휠)으로 확대·축소 · ▲ 매수 ▼ 매도 (전날 종가 기준)")

    p = a["paper"]
    pv, bh, ptr = p["now"], p["bh"], p["trades"]
    wins = sum(t["pct"] > 0 for t in ptr)
    st.markdown(f"<div class='sm-h'><span>💰 {coin} 모의 투자 — {p['start']:%Y-%m-%d} 부터 {man(T.PAPER_CASH)}</span></div>", unsafe_allow_html=True)
    cards = [("지금 평가금", f"<span style='color:{_c(pv - T.PAPER_CASH)}'>{man(pv)}</span>", won(pv - T.PAPER_CASH) + f" ({_pc(pv / T.PAPER_CASH - 1)})"),
             ("그냥 들고 있었다면", f"<span style='color:{_c(bh - T.PAPER_CASH)}'>{man(bh)}</span>" if bh else "-",
              (won(bh - T.PAPER_CASH) + f" ({_pc(bh / T.PAPER_CASH - 1)})") if bh else ""),
             ("끝난 매매", f"{len(ptr)}회", f"이익 {wins}회 · 손해 {len(ptr) - wins}회"),
             ("지금", "보유 중" if a["open"] else "현금", (f"{a['open']['buy_d']:%m/%d} 산 가격 대비 {_pc(a['open']['pct'])}" if a["open"] else ""))]
    st.markdown("<div class='sm-grid'>" + "".join(f"<div class='sm-c'><div class='k'>{k}</div><div class='v'>{v}</div><div class='s'>{s}</div></div>" for k, v, s in cards) + "</div>",
                unsafe_allow_html=True)
    rows = []
    if a["open"] and a["open"]["buy_d"] >= p["start"]:
        o = a["open"]
        rows.append(f"<div class='sr'><div class='l'><b>보유 중 · {o['buy_d']:%Y-%m-%d} 매수</b><span>{_usd(o['buy'])} → 지금 {_usd(o['now'])}</span></div>"
                    f"<div class='r'><b style='color:{_c(o['pct'])}'>{_pc(o['pct'])}</b><span>진행 중</span></div></div>")
    for t in reversed(ptr):
        rows.append(f"<div class='sr'><div class='l'><b>{t['buy_d']:%Y-%m-%d} → {t['sell_d']:%Y-%m-%d}</b>"
                    f"<span>{_usd(t['buy'])} 매수 → {_usd(t['sell'])} 매도 · {(t['sell_d'] - t['buy_d']).days}일 보유</span></div>"
                    f"<div class='r'><b style='color:{_c(t['pct'])}'>{_pc(t['pct'])}</b><span>{won(T.PAPER_CASH * t['pct'])}</span></div></div>")
    st.markdown("<div class='sm-h'><span>매매 기록</span><span style='color:#7C8296;font-weight:500'>수수료 0.15% 포함</span></div>"
                + ("<div class='sl'>" + "".join(rows) + "</div>" if rows else "<div class='sm-note'>아직 매매가 없어요.</div>"), unsafe_allow_html=True)

    f = a["full"]
    yrs = "".join(f"<div class='sr'><div class='l'><b>{y}년</b><span>그냥 보유 {_pc(b_)}</span></div>"
                  f"<div class='r'><b style='color:{_c(r_)}'>{_pc(r_, 0)}</b><span>규칙대로</span></div></div>"
                  for y, (r_, b_) in sorted(a["years"].items(), reverse=True))
    st.markdown(f"<div class='sm-h'><span>📊 {coin} 과거 성적 — {a['start']:%Y-%m} 부터</span></div>"
                f"<div class='sm-grid'><div class='sm-c'><div class='k'>규칙대로</div><div class='v' style='color:{_c(f['total'])}'>{_pc(f['total'], 0)}</div>"
                f"<div class='s'>가장 크게 빠졌을 때 {_pc(f['dd'], 0)} · 보유 기간 {f['in_pct'] * 100:.0f}%</div></div>"
                f"<div class='sm-c'><div class='k'>그냥 보유</div><div class='v' style='color:{_c(f['bh'])}'>{_pc(f['bh'], 0)}</div>"
                f"<div class='s'>가장 크게 빠졌을 때 {_pc(f['bh_dd'], 0)}</div></div>"
                f"<div class='sm-c'><div class='k'>매매 횟수</div><div class='v'>{len(a['trades'])}회</div>"
                f"<div class='s'>이익 {sum(t['pct'] > 0 for t in a['trades'])}회</div></div></div>"
                f"<div class='sl'>{yrs}</div>", unsafe_allow_html=True)
    _lw({"range": "ALL", "log": True, "series": [
        {"type": "line", "name": "규칙대로", "color": "#00E676", "data": _line(f["eq"]), "pf": {"type": "price", "precision": 2, "minMove": 0.01}},
        {"type": "line", "name": "그냥 보유", "color": "#9AA0B4", "w": 1, "data": _line(f["bh_eq"]), "pf": {"type": "price", "precision": 2, "minMove": 0.01}}]}, 220)
    st.caption("처음에 1을 넣었다면 몇 배가 됐나 (로그 눈금)")

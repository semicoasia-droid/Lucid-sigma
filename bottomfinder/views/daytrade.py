"""⚡ 단타 · 실시간 — 프로 단타 트레이더가 보는 장중 데이터를 한 화면에.

탭 1 「🎯 지금 단타 추천」: daytrade_data.day_picks — 스캐너 후보의 오늘 분봉으로 ORB·VWAP·갭앤고·고가 돌파·레드투그린 셋업을
판정해 진입/손절/1·2차 목표/손익비/점수/근거를 카드로, 선택 종목은 계획 선(ENTRY/STOP/T1/T2)이 그려진 차트 + 수량 계산기,
아래에 스캐너 표(더블클릭 → 선택). 탭 2 「📊 실시간 데이터」: 아래 상세 화면.

시세 · RVOL · 갭 · ATR 사용률 · 스프레드 / 핵심 가격대(전일·프리마켓·시가범위·VWAP 밴드·피벗) /
장중 차트(VWAP±σ, OR 박스, 레벨 선) / 주문 흐름(호가 불균형·체결 테이프·CVD·펀딩·청산 | 한국 호가 10단계·체결강도·거래원 | 미국 업/다운틱 추정) /
스캐너(미국·한국·코인, 자동 갱신) / 시장 내부 지표(선물·VIX·DXY·금리·코스피·외국인 선물).
실시간 부분은 @st.fragment(run_every=N) 로 그 부분만 다시 그린다. 데이터는 daytrade_data (짧은 TTL 캐시 + 병렬 수집).
"""
from __future__ import annotations

import html
import math
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import streamlit as st

from .. import common as C
from .. import theme as TH
from .. import daytrade_data as DT
from .. import search as SR
from .. import ui as UI
from .. import userstore as US
from .. import watchlist as W

UP, DOWN = TH.UP, TH.DOWN          # 한국식: 오름·수익 빨강, 내림·손실 파랑 (theme.py 한곳에서 관리)
BG, BG2, BORDER, TEXT, MUTED, ACCENT = "#131722", "#0E1117", "#23283A", "#D1D4DC", "#8B90A0", "#2962FF"
GOOD, WARN = "#00E676", "#FFB74D"
LIB = "https://unpkg.com/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"

CHIPS = {"SPY": "SPY", "QQQ": "QQQ", "NVDA": "NVDA", "TSLA": "TSLA", "삼성전자": "005930.KS", "SK하이닉스": "000660.KS",
         "BTC": "BTC-USD", "ETH": "ETH-USD"}
REFRESH = [2, 5, 10, 30]

_CSS = f"""
<style>
#tv-attr-logo, a[href*="tradingview.com"] {{display: none !important;}}
.dt-head {{display:flex; flex-wrap:wrap; align-items:baseline; gap:4px 12px; margin:0 0 4px 0;}}
.dt-head h2 {{margin:0; font-size:26px; font-weight:800; letter-spacing:-.02em; color:#fff;}}
.dt-head .s {{color:{MUTED}; font-size:13px;}}
.dt-sec {{display:flex; flex-wrap:wrap; align-items:center; gap:6px 10px; font-size:13px; font-weight:800; color:{TEXT};
          margin:16px 0 8px 0; letter-spacing:.02em;}}
.dt-sec .src {{font-size:12px; color:{MUTED}; font-weight:500; letter-spacing:0;}}
.dt-grid {{display:grid; grid-template-columns:repeat(auto-fill, minmax(150px, 1fr)); gap:8px;}}
.dt-grid.g2 {{grid-template-columns:repeat(2, minmax(0,1fr)); gap:10px;}}
.dt-grid.g3 {{grid-template-columns:repeat(3, minmax(0,1fr)); gap:10px;}}
.dt-card {{background:{BG}; border:1px solid {BORDER}; border-radius:12px; padding:10px 12px; min-width:0;}}
.dt-card .l {{font-size:12px; color:{MUTED}; font-weight:700; display:flex; flex-wrap:wrap; justify-content:space-between; gap:2px 6px; line-height:1.45; overflow-wrap:anywhere;}}
.dt-card .v {{font-size:20px; font-weight:800; line-height:1.2; margin:3px 0 1px 0; font-variant-numeric:tabular-nums;
              white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.dt-card .sub {{font-size:12px; color:{MUTED}; line-height:1.45;}}
.dt-card h5 {{margin:0 0 6px 0; font-size:13px; color:{TEXT}; font-weight:800; display:flex; justify-content:space-between; gap:8px;}}
.dt-big {{background:{BG}; border:1px solid {BORDER}; border-radius:14px; padding:12px 16px; display:flex; flex-wrap:wrap;
          align-items:flex-end; gap:4px 18px; margin-bottom:8px;}}
.dt-big .nm {{font-size:15px; font-weight:800; color:#fff;}} .dt-big .tk {{font-size:12px; color:{MUTED};}}
.dt-big .px {{font-size:34px; font-weight:800; line-height:1.05; font-variant-numeric:tabular-nums;}}
.dt-big .ch {{font-size:16px; font-weight:800; font-variant-numeric:tabular-nums;}}
.dt-big .ext {{font-size:13px; color:{MUTED};}}
.dt-badge {{display:inline-block; font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; white-space:nowrap;
           background:#1A1F2C; color:{MUTED}; border:1px solid {BORDER};}}
.dt-badge.live {{color:{GOOD}; border-color:#1d4d33; background:#0f2119;}}
.dt-badge.delay {{color:{WARN}; border-color:#5a4220; background:#211a10;}}
.dt-badge.close {{color:#90CAF9; border-color:#24405e; background:#111b28;}}
.dt-badge.est {{color:#CE93D8; border-color:#4a2f55; background:#1c1422;}}
.dt-live {{display:inline-flex; align-items:center; gap:6px; font-size:12px; font-weight:800; color:{GOOD};
          font-variant-numeric:tabular-nums;}}
.dt-live i {{width:8px; height:8px; border-radius:50%; background:{GOOD}; display:inline-block; animation:dtp 1.4s infinite;}}
.dt-live.off {{color:{MUTED};}} .dt-live.off i {{background:{MUTED}; animation:none;}}
@keyframes dtp {{0%{{box-shadow:0 0 0 0 rgba(0,230,118,.6)}} 70%{{box-shadow:0 0 0 7px rgba(0,230,118,0)}} 100%{{box-shadow:0 0 0 0 rgba(0,230,118,0)}}}}
.dt-chips {{display:flex; flex-wrap:wrap; gap:6px; margin:2px 0 6px 0;}}
.dt-chip {{font-size:12px; font-weight:800; padding:4px 9px; border-radius:8px; border:1px solid {BORDER}; background:{BG}; white-space:nowrap;}}
.dt-lv {{width:100%; border-collapse:collapse; font-size:13px; font-variant-numeric:tabular-nums;}}
.dt-lv td {{padding:4px 6px; border-bottom:1px solid #1A1E2A; white-space:nowrap;}}
.dt-lv td.r {{text-align:right;}} .dt-lv tr.now td {{background:#1A2340; color:#fff; font-weight:800; border-top:1px solid {ACCENT};
             border-bottom:1px solid {ACCENT};}}
.dt-lv .k {{display:inline-block; width:8px; height:8px; border-radius:2px; margin-right:6px; vertical-align:middle;}}
.dt-book {{font-size:12px; font-variant-numeric:tabular-nums;}}
.dt-book .row {{display:grid; grid-template-columns:1fr 92px 1fr; align-items:center; gap:6px; height:20px;}}
.dt-book .bar {{height:14px; border-radius:3px;}}
.dt-book .q {{font-size:12px; color:{TEXT}; overflow:hidden; white-space:nowrap;}}
.dt-book .p {{text-align:center; font-weight:700;}}
.dt-tape {{font-size:12px; font-variant-numeric:tabular-nums; max-height:300px; overflow-y:auto;}}
.dt-tape .row {{display:grid; grid-template-columns:62px 1fr 1fr; gap:6px; padding:2px 0; border-bottom:1px dashed #1E2433;}}
.dt-tape .row.big {{background:#1d1b10;}}
.dt-gauge {{height:10px; border-radius:5px; background:linear-gradient(90deg, {DOWN}33, #2A2E39 50%, {UP}33); position:relative; margin:6px 0 2px 0;}}
.dt-gauge i {{position:absolute; top:-3px; width:4px; height:16px; border-radius:2px; background:#fff;}}
.dt-note {{font-size:12px; color:{MUTED}; padding:9px 12px; border:1px dashed {BORDER}; border-radius:10px; background:{BG2}; line-height:1.55;}}
.dt-kv {{display:flex; justify-content:space-between; gap:8px; font-size:13px; padding:3px 0; border-bottom:1px dashed #1E2433;}}
.dt-kv:last-child {{border-bottom:none;}} .dt-kv b {{font-variant-numeric:tabular-nums;}}
.dt-disc {{font-size:12px; color:{MUTED}; margin-top:14px; line-height:1.6;}}
@media (max-width:1100px) {{ .dt-grid.g3 {{grid-template-columns:repeat(2, minmax(0,1fr));}} }}
@media (max-width:640px) {{
  .dt-grid {{grid-template-columns:repeat(2, minmax(0,1fr)); gap:6px;}}
  .dt-grid.g2, .dt-grid.g3 {{grid-template-columns:1fr;}}
  .dt-card .v {{font-size:18px;}}
  .dt-big .px {{font-size:26px;}}
  .dt-head h2 {{font-size:22px;}}
  .dt-lv .hide-m {{display:none;}}
}}
</style>
"""

# ---------------------------------------------------------------------------
# 형식 도우미
# ---------------------------------------------------------------------------


def _ok(x) -> bool:
    return x is not None and not (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))


def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


def col(v) -> str:
    return UP if _ok(v) and v > 0 else DOWN if _ok(v) and v < 0 else TEXT


def pct(v, d: int = 2) -> str:
    return "-" if not _ok(v) else f"{v:+.{d}f}%"


def px(v, cur: str = "") -> str:
    if not _ok(v):
        return "-"
    a = abs(v)
    if cur == "KRW" or a >= 10000:
        return f"{v:,.0f}"
    if a >= 1:
        return f"{v:,.2f}"
    return f"{v:,.4f}" if a >= 0.01 else f"{v:,.8f}"


def qty(v) -> str:
    if not _ok(v):
        return "-"
    a = abs(v)
    s = "-" if v < 0 else ""
    if a >= 1e8:
        return f"{s}{a / 1e8:,.2f}억"
    if a >= 1e4:
        return f"{s}{a / 1e4:,.1f}만"
    if a >= 100:
        return f"{s}{a:,.0f}"
    if a == 0:
        return "0"
    return f"{s}{a:.4g}"


def money(v, cur: str, sign: bool = False) -> str:
    if not _ok(v):
        return "-"
    s = ("+" if v > 0 else "-" if v < 0 else "") if sign else ("-" if v < 0 else "")
    a = abs(v)
    if cur == "KRW":
        if a >= 1e12:
            return f"{s}{a / 1e12:,.2f}조"
        if a >= 1e8:
            return f"{s}{a / 1e8:,.0f}억"
        return f"{s}{a / 1e4:,.0f}만"
    if a >= 1e9:
        return f"{s}${a / 1e9:,.2f}B"
    if a >= 1e6:
        return f"{s}${a / 1e6:,.1f}M"
    if a >= 1e3:
        return f"{s}${a / 1e3:,.0f}K"
    return f"{s}${a:,.0f}"


def badge(kind: str, text: str) -> str:
    return f"<span class='dt-badge {kind}'>{esc(text)}</span>"


def sec(title: str, src: str = "", kind: str = "", label: str = "", extra: str = ""):
    b = badge(kind, label) if label else ""
    st.markdown(f"<div class='dt-sec'>{esc(title)} {b}<span class='src'>{esc(src)}</span>{extra}</div>", unsafe_allow_html=True)


def card(label: str, value: str, sub: str = "", color: str = TEXT, right: str = "") -> str:
    return (f"<div class='dt-card'><div class='l'><span>{esc(label)}</span><span>{right}</span></div>"
            f"<div class='v' style='color:{color}'>{value}</div><div class='sub'>{sub}</div></div>")


def ago(sec_: float | None) -> str:
    if sec_ is None or not _ok(sec_):
        return ""
    s = max(0, int(sec_))
    return f"{s}초 전" if s < 90 else f"{s // 60}분 전" if s < 5400 else f"{s // 3600}시간 전"


def spark_svg(vals, w: int = 160, h: int = 34, color: str | None = None, zero: bool = False, fill: bool = False) -> str:
    v = [float(x) for x in (vals or []) if _ok(x)]
    if len(v) < 2:
        return ""
    lo, hi = min(v), max(v)
    if zero:
        lo, hi = min(lo, 0), max(hi, 0)
    r = (hi - lo) or 1.0
    pts = [(i * w / (len(v) - 1), h - 2 - (x - lo) / r * (h - 4)) for i, x in enumerate(v)]
    c = color or (UP if v[-1] >= v[0] else DOWN)
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    z = ""
    if zero and lo < 0 < hi:
        zy = h - 2 - (0 - lo) / r * (h - 4)
        z = f"<line x1='0' x2='{w}' y1='{zy:.1f}' y2='{zy:.1f}' stroke='#3A4050' stroke-dasharray='3 3'/>"
    f = (f"<polygon points='0,{h} {poly} {w},{h}' fill='{c}' opacity='.12'/>" if fill else "")
    return (f"<svg width='100%' height='{h}' viewBox='0 0 {w} {h}' preserveAspectRatio='none'>{z}{f}"
            f"<polyline fill='none' stroke='{c}' stroke-width='1.6' points='{poly}'/></svg>")


def _wl() -> set:
    try:
        return {t.upper() for t in W.tickers()}
    except Exception:  # noqa: BLE001
        return set()


def live_badge(paused: bool, every: int | None, tz_label: str = "KST") -> str:
    now = DT.now_kst()
    if paused or not every:
        return f"<span class='dt-live off'><i></i>일시정지 · {now:%H:%M:%S} {tz_label}</span>"
    return f"<span class='dt-live'><i></i>LIVE {now:%H:%M:%S} {tz_label} · {every}초마다</span>"


def _set_sym(t: str):
    st.session_state["dt_sym"] = t


# ---------------------------------------------------------------------------
# 차트 (Lightweight Charts 4.2.3, iframe 없이 페이지 안에서 — 갱신 때 깜빡임 없이 setData)
# ---------------------------------------------------------------------------

_CHART_CSS = """
.dtc-root { position:relative; width:100%; border:1px solid #23283A; border-radius:12px; overflow:hidden; background:#131722; }
.dtc-chart { position:absolute; inset:0; }
.dtc-legend { position:absolute; left:8px; top:6px; z-index:5; font-size:12px; pointer-events:none; line-height:1.5; color:#D1D4DC;
  font-family:'Pretendard Variable',Pretendard,-apple-system,'Segoe UI',sans-serif; text-shadow:0 0 3px #131722; font-variant-numeric:tabular-nums; }
.dtc-legend b { color:#fff; } .dtc-legend .u { color:#EF5350; } .dtc-legend .d { color:#5B9CFF; } .dtc-legend .m { color:#8B90A0; }
.dtc-tools { position:absolute; right:70px; top:6px; z-index:6; display:flex; gap:3px; }
.dtc-tools button { background:rgba(19,23,34,.85); border:1px solid #2A2E39; color:#C6CAD6; font-size:12px; font-weight:700; padding:3px 7px;
  border-radius:6px; cursor:pointer; font-family:inherit; }
.dtc-tools button:hover { background:#1E2A4A; color:#fff; border-color:#2962FF; }
@media (max-width:640px) { .dtc-root { height:340px !important; } .dtc-legend { font-size:11px; } .dtc-tools { top:auto; bottom:28px; right:66px; }
  .dtc-tools button { padding:4px 8px; font-size:12px; } }
"""

_CHART_JS = r"""
export default function (component) {
  const { data, parentElement } = component;
  let root = parentElement.querySelector('.dtc-root');
  if (!root) {
    root = document.createElement('div'); root.className = 'dtc-root';
    root.innerHTML = '<div class="dtc-chart"></div><div class="dtc-legend"></div>' +
      '<div class="dtc-tools"><button data-z="in" title="세로 확대">＋</button><button data-z="out" title="세로 축소">－</button>' +
      '<button data-z="up" title="위로">▲</button><button data-z="dn" title="아래로">▼</button>' +
      '<button data-z="auto" title="세로 자동">↕</button><button data-z="fit" title="전체 맞춤">⤢</button></div>';
    parentElement.appendChild(root);
  }
  root.style.height = (data.height || 460) + 'px';
  root.__d = data;
  const go = () => { try { draw(root); } catch (e) { root.querySelector('.dtc-legend').textContent = '차트 오류: ' + e; } };
  if (window.LightweightCharts) { go(); return; }
  if (!window.__dtLwc) {
    window.__dtLwc = new Promise((res, rej) => { const s = document.createElement('script'); s.src = data.lib; s.onload = res; s.onerror = rej; document.head.appendChild(s); });
  }
  window.__dtLwc.then(go).catch(() => { root.querySelector('.dtc-legend').textContent = '차트 라이브러리를 불러오지 못했습니다 (인터넷 연결 확인)'; });
}

function fmtP(p, nd) { if (p == null || isNaN(p)) return '-'; return Number(p).toLocaleString('ko-KR', {minimumFractionDigits: nd, maximumFractionDigits: nd}); }
function lab(t) { const d = new Date(t * 1000), z = n => String(n).padStart(2, '0');   // 시각은 이미 현지 기준으로 이동돼 있음
  return `${z(d.getUTCMonth() + 1)}/${z(d.getUTCDate())} ${z(d.getUTCHours())}:${z(d.getUTCMinutes())}`; }
function fmtV(v) { if (v == null) return '-'; if (v === 0) return '0'; const a = Math.abs(v); return a >= 1e8 ? (v / 1e8).toFixed(2) + '억' : a >= 1e4 ? (v / 1e4).toFixed(1) + '만' : v.toFixed(a >= 100 ? 0 : 3); }

/*__AXIS_JS__*/
function draw(root) {
  const D = root.__d, L = window.LightweightCharts;
  const el = root.querySelector('.dtc-chart'), lg = root.querySelector('.dtc-legend');
  let S = root.__s;
  if (!S || S.key !== D.key) {
    if (S) { try { S.chart.remove(); } catch (e) {} }
    const chart = L.createChart(el, {
      autoSize: true,
      layout: { background: { type: 'solid', color: '#131722' }, textColor: '#9AA0B4', fontSize: 11,
                fontFamily: "'Pretendard Variable',Pretendard,-apple-system,'Segoe UI',sans-serif" },
      grid: { vertLines: { color: '#1A1E2A' }, horzLines: { color: '#1A1E2A' } },
      rightPriceScale: { borderColor: '#23283A', scaleMargins: { top: 0.08, bottom: 0.22 } },
      timeScale: { borderColor: '#23283A', timeVisible: true, secondsVisible: false, rightOffset: 6 },
      crosshair: { mode: 0 },
      localization: { locale: 'ko-KR', priceFormatter: p => fmtP(p, D.nd) },
    });
    // 세로 확대·축소 (분석 차트와 같은 방식): 배율 VZ(작을수록 확대) · 위아래 이동 VOFF
    const zon = () => { const q = root.__s; return !!q && (q.VZ !== 1 || q.VOFF !== 0); };
    const candle = chart.addCandlestickSeries({ upColor: '#EF5350', downColor: '#5B9CFF', borderUpColor: '#EF5350', borderDownColor: '#5B9CFF',
      wickUpColor: '#EF5350', wickDownColor: '#5B9CFF', priceFormat: { type: 'price', precision: D.nd, minMove: D.mm },
      autoscaleInfoProvider: orig => { const r = orig(), q = root.__s; if (!r || !r.priceRange || !zon()) return r;
        const lo = r.priceRange.minValue, hi = r.priceRange.maxValue, mid = (lo + hi) / 2 + q.VOFF * (hi - lo), half = (hi - lo) / 2 * q.VZ;
        return { priceRange: { minValue: mid - half, maxValue: mid + half }, margins: r.margins }; } });
    const vol = chart.addHistogramSeries({ priceScaleId: 'vol', priceFormat: { type: 'volume' }, lastValueVisible: false, priceLineVisible: false });
    chart.priceScale('vol').applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    const line = (c, w, s) => chart.addLineSeries({ color: c, lineWidth: w, lineStyle: s || 0, priceLineVisible: false, lastValueVisible: false,
      crosshairMarkerVisible: false, priceFormat: { type: 'price', precision: D.nd, minMove: D.mm },
      autoscaleInfoProvider: orig => (zon() ? null : orig()) });
    S = root.__s = { key: D.key, chart, candle, vol, lines: [], fitted: false, VZ: 1, VOFF: 0,
      vw: line('#FFB300', 2), u1: line('rgba(255,179,0,.55)', 1, 2), l1: line('rgba(255,179,0,.55)', 1, 2),
      u2: line('rgba(255,179,0,.30)', 1, 1), l2: line('rgba(255,179,0,.30)', 1, 1),
      orH: line('#26C6DA', 2), orL: line('#26C6DA', 2) };
    chart.subscribeCrosshairMove(p => { S.hover = (p && p.time) ? p.time : null; legend(root); });
    const applyVZ = () => chart.priceScale('right').applyOptions({ autoScale: true });
    root.querySelectorAll('.dtc-tools button').forEach(b => b.onclick = () => {
      const q = root.__s, z = b.dataset.z;
      if (z === 'in') q.VZ = Math.max(0.25, q.VZ * 0.8); else if (z === 'out') q.VZ = Math.min(3, q.VZ * 1.25);
      else if (z === 'up') q.VOFF += 0.12 * q.VZ; else if (z === 'dn') q.VOFF -= 0.12 * q.VZ;
      else { q.VZ = 1; q.VOFF = 0; if (z === 'fit') q.chart.timeScale().fitContent(); }
      applyVZ();
    });
    // 휴대폰 (TradingView 방식): 두 손가락 = 가로 확대·축소만 · 가격 숫자 칸을 한 손가락으로 위아래로 끌기 = 세로 확대·축소 · 두 번 톡톡 = 자동
    lsAxisTouch(el, () => root.__s.chart, () => root.__s.VZ, v => { const q = root.__s;
      if (v == null) { q.VZ = 1; q.VOFF = 0; } else q.VZ = v; q.chart.priceScale('right').applyOptions({ autoScale: true }); });
  }
  const t = D.t, n = t.length;
  const dimU = 'rgba(239,83,80,.42)', dimD = 'rgba(91,156,255,.42)';
  const cs = new Array(n), vs = new Array(n);
  for (let i = 0; i < n; i++) {
    const up = D.c[i] >= D.o[i], ext = D.s[i] !== 0;
    const c = ext ? (up ? dimU : dimD) : (up ? '#EF5350' : '#5B9CFF');
    cs[i] = { time: t[i], open: D.o[i], high: D.h[i], low: D.l[i], close: D.c[i], color: c, borderColor: c, wickColor: c };
    vs[i] = { time: t[i], value: D.v[i], color: up ? 'rgba(239,83,80,.38)' : 'rgba(91,156,255,.38)' };
  }
  S.candle.setData(cs); S.vol.setData(vs);
  const ser = (k) => { const a = D[k] || []; const out = []; for (let i = 0; i < n; i++) if (a[i] != null) out.push({ time: t[i], value: a[i] }); return out; };
  const bands = D.show.bands, vwOn = D.show.vwap;
  S.vw.setData(vwOn ? ser('vw') : []);
  S.u1.setData(vwOn && bands ? ser('u1') : []); S.l1.setData(vwOn && bands ? ser('l1') : []);
  S.u2.setData(vwOn && bands ? ser('u2') : []); S.l2.setData(vwOn && bands ? ser('l2') : []);
  if (D.or && D.show.or && n) {
    const a = D.or.t0, b = Math.max(t[n - 1], D.or.t1);
    S.orH.setData([{ time: a, value: D.or.h }, { time: b, value: D.or.h }]);
    S.orL.setData([{ time: a, value: D.or.l }, { time: b, value: D.or.l }]);
  } else { S.orH.setData([]); S.orL.setData([]); }
  S.lines.forEach(pl => { try { S.candle.removePriceLine(pl); } catch (e) {} });
  S.lines = (D.lines || []).map(x => S.candle.createPriceLine({ price: x.p, color: x.c, lineWidth: x.w || 1, lineStyle: x.s, axisLabelVisible: true, title: x.n }));
  if (!S.fitted && n) {
    S.fitted = true;
    const keep = el.clientWidth < 600 ? 60 : 120;   // 처음엔 최근 봉 위주로 확대해서 (손가락으로 벌리면 더 넓게)
    const from = Math.max(0, (D.from || 0) - 3, n - keep);
    S.chart.timeScale().setVisibleLogicalRange({ from: from, to: n + 4 });
  }
  legend(root);
}

function legend(root) {
  const D = root.__d, S = root.__s, lg = root.querySelector('.dtc-legend');
  if (!D || !D.t.length) { lg.innerHTML = '<span class="m">데이터 없음</span>'; return; }
  let i = D.t.length - 1;
  if (S && S.hover != null) { const j = D.t.indexOf(S.hover); if (j >= 0) i = j; }
  const up = D.c[i] >= D.o[i], cl = up ? 'u' : 'd';
  const vw = D.vw && D.vw[i] != null ? ` · <span style="color:#FFB300">VWAP ${fmtP(D.vw[i], D.nd)}</span>` : '';
  const ses = D.s[i] === 1 ? ' <span class="m">프리</span>' : D.s[i] === 2 ? ' <span class="m">애프터</span>' : '';
  lg.innerHTML = `<b>${D.title}</b> <span class="m">${D.tf}</span>${ses}<br>` +
    `<span class="m">${lab(D.t[i])}</span> 시 <span class="${cl}">${fmtP(D.o[i], D.nd)}</span> 고 <span class="${cl}">${fmtP(D.h[i], D.nd)}</span> ` +
    `저 <span class="${cl}">${fmtP(D.l[i], D.nd)}</span> 종 <span class="${cl}">${fmtP(D.c[i], D.nd)}</span> · 량 ${fmtV(D.v[i])}${vw}`;
}
"""

from ..axistouch import AXIS_JS as _AXIS_JS  # noqa: E402
_CHART_JS = _CHART_JS.replace("/*__AXIS_JS__*/", _AXIS_JS)
_chart = st.components.v2.component("dt_chart", css=_CHART_CSS, js=_CHART_JS, isolate_styles=False)

# 휴대폰: 카드에서 '차트 · 매매 계획 보기'를 누르면 그 카드 아래에 펼쳐진 차트 머리로 화면을 옮긴다
_SCROLL_JS = r"""
export default function (component) {
  const { data } = component;
  if (!data.ts || window.__dtScrolled === data.ts) return;
  window.__dtScrolled = data.ts;
  // 화면이 다 그려지는 동안 스크롤이 끊기지 않도록 즉시 이동을 몇 번 반복 (1.6초 이내)
  const go = () => { const el = document.getElementById(data.id); if (!el) return;
    const t = el.getBoundingClientRect().top; if (t < 40 || t > 120) el.scrollIntoView({ block: 'start', behavior: 'auto' }); };
  [200, 500, 900, 1600].forEach(ms => setTimeout(go, ms));
}
"""
_scroll = st.components.v2.component("dt_scroll", js=_SCROLL_JS)


def _epoch(idx: pd.DatetimeIndex, shift_h: float = 0) -> list[int]:
    i = pd.DatetimeIndex(idx)
    return [int(x) for x in ((i - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)) + int(shift_h * 3600)]


def _arr(s, nd: int) -> list:
    v = np.asarray(s, dtype=float)
    return [None if not np.isfinite(x) else round(float(x), nd) for x in v]


LINE_STYLE = {"prev": ("#B0BEC5", 2), "pm": ("#AB47BC", 2), "pivot": ("#78909C", 3), "cam": ("#8D6E63", 3), "hl": ("#E0E0E0", 1)}


def chart_payload(b: dict, lv: dict, interval: str, show: set, title: str, market: str, height: int,
                  extra_lines: list[dict] | None = None) -> dict:
    df = b.get("df") if b else None
    prev = b.get("prev") if b else None
    parts = [p for p in (prev, df) if isinstance(p, pd.DataFrame) and len(p)]
    if not parts:
        return {}
    full = pd.concat(parts)
    full = full[~full.index.duplicated(keep="last")].sort_index()
    if "prev" not in show and isinstance(df, pd.DataFrame) and len(df):
        full = df
    rs = DT.resample(full, interval)
    if rs.empty:
        return {}
    shift = 9 if market == "crypto" else 0                       # 코인은 UTC → KST 로 표시
    mag = float(rs["close"].abs().median() or 1)
    nd = 0 if mag >= 1000 and market == "kr" else 0 if mag >= 10000 else 2 if mag >= 1 else 6
    mm = 1 if nd == 0 else 10 ** -nd
    t = _epoch(rs.index, shift)
    sess = rs["session"].map({"reg": 0, "pre": 1, "post": 2}).fillna(0).astype(int).tolist() if "session" in rs else [0] * len(rs)
    out = {"lib": LIB, "key": f"{title}|{interval}|{'p' if 'prev' in show else ''}", "height": height, "title": title, "tf": interval,
           "t": t, "o": _arr(rs["open"], nd + 2), "h": _arr(rs["high"], nd + 2), "l": _arr(rs["low"], nd + 2),
           "c": _arr(rs["close"], nd + 2), "v": _arr(rs["volume"], 0 if float(rs["volume"].median() or 0) >= 1000 else 4), "s": sess, "nd": nd, "mm": mm,
           "show": {"vwap": "vwap" in show, "bands": "bands" in show, "or": "or" in show}}
    sd = b.get("session_date")
    out["from"] = int(np.searchsorted(rs.index.values, np.datetime64(pd.Timestamp(sd)))) if sd is not None else 0
    vb = lv.get("vw_series")
    if isinstance(vb, pd.DataFrame) and len(vb):
        vr = vb.reindex(rs.index, method="ffill") if interval != "1m" else vb.reindex(rs.index)
        reg_mask = rs.index >= vb.index[0]
        for k, nm in (("vwap", "vw"), ("u1", "u1"), ("l1", "l1"), ("u2", "u2"), ("l2", "l2")):
            vals = vr[k].where(reg_mask)
            if "session" in rs:
                vals = vals.where((rs["session"] == "reg") | (rs.index <= vb.index[-1]))
            out[nm] = _arr(vals, nd + 2)
    o = lv.get("or")
    if o and o.get("start") is not None:
        out["or"] = {"h": o["h"], "l": o["l"], "t0": _epoch(pd.DatetimeIndex([o["start"]]), shift)[0],
                     "t1": _epoch(pd.DatetimeIndex([o["end"]]), shift)[0]}
    lines = []
    if "prev" in show and lv.get("prev"):
        p = lv["prev"]
        for nm, v in (("PDH", p["h"]), ("PDL", p["l"]), ("PDC", p["c"])):
            lines.append({"p": v, "n": nm, "c": LINE_STYLE["prev"][0], "s": LINE_STYLE["prev"][1]})
    if "pm" in show and lv.get("pm"):
        lines += [{"p": lv["pm"]["h"], "n": "PMH", "c": LINE_STYLE["pm"][0], "s": 2}, {"p": lv["pm"]["l"], "n": "PML", "c": LINE_STYLE["pm"][0], "s": 2}]
    if "pivot" in show and lv.get("pivot"):
        for k, v in lv["pivot"]["classic"].items():
            lines.append({"p": v, "n": k, "c": LINE_STYLE["pivot"][0], "s": 3})
    if "cam" in show and lv.get("pivot"):
        for k in ("R3", "R4", "S3", "S4"):
            lines.append({"p": lv["pivot"]["camarilla"][k], "n": "C" + k, "c": LINE_STYLE["cam"][0], "s": 3})
    out["lines"] = [x for x in lines + list(extra_lines or []) if _ok(x["p"])]
    return out


# ---------------------------------------------------------------------------
# 상단: 종목 선택
# ---------------------------------------------------------------------------

@st.fragment
def _search():
    qk, ck = "dt_search_q", "dt_search_clear"
    q = st.session_state.get(qk, "")
    try:
        found = SR.search(q) if q else []
    except Exception:  # noqa: BLE001
        found = []
    wl = _wl()
    results = [{"symbol": x["symbol"], "name": x["name"], "type": x["type"], "exchange": x["exchange"],
                "region": SR._REGION.get(x["flag"], ""), "starred": x["symbol"].upper() in wl} for x in found]
    res = UI.search_box("dt_search", results, q, "단타 종목 검색 — NVDA, 삼성전자, 000660, BTC, ETHUSDT …",
                        clear=st.session_state.get(ck, 0), mode="dt", starred=list(wl))
    newq = getattr(res, "query", None)
    if newq is not None and newq != q:
        st.session_state[qk] = newq
        st.rerun(scope="fragment")
    star = getattr(res, "star", None)
    if star:
        sym = star.split("|")[0]
        nm = next((r["name"] for r in results if r["symbol"] == sym), sym)
        try:
            on = W.toggle(sym, nm, want=W.want(star))
            st.toast(f"⭐ {nm} 관심종목 등록" if on else f"{nm} 관심종목 해제")
        except Exception as e:  # noqa: BLE001
            st.toast(f"관심종목 저장 실패: {e}")
    pick = getattr(res, "pick", None)
    if pick:
        st.session_state[qk] = ""
        st.session_state[ck] = st.session_state.get(ck, 0) + 1
        st.session_state["dt_sym"] = pick
        st.rerun(scope="app")


def _chip_cb():
    v = st.session_state.get("dt_chip")
    if v in CHIPS:
        st.session_state["dt_sym"] = CHIPS[v]
    st.session_state["dt_chip"] = None


# ---------------------------------------------------------------------------
# 1. 시세 헤더
# ---------------------------------------------------------------------------

def _delay_badge(q: dict, mk: str) -> str:
    d = q.get("delay") or ""
    if not d:
        return ""
    return badge("live" if d == "실시간" else "delay", d)


def quote_header(info: dict, q: dict, lv: dict, rv: dict, b: dict, book: dict | None):
    mk, cur = info["market"], q.get("currency") or info.get("currency") or ""
    curd = "KRW" if mk == "kr" else ("USD" if cur in ("USD", "USDT") else cur)
    ses = DT.session_of(mk)
    name = q.get("name") or info.get("name") or info["ticker"]
    price = q.get("price")
    ext = q.get("ext") or {}
    ext_html = ""
    if ext.get("price") and (mk != "kr" or ses in ("pre", "post", "closed", "auction")):
        lab = {"pre": "프리마켓" if mk == "us" else "NXT 프리", "post": "애프터마켓" if mk == "us" else "NXT 애프터"}.get(ext.get("session"), "시간외")
        ext_html = (f"<span class='ext'>{lab} <b style='color:{col(ext.get('chg_pct'))}'>{px(ext['price'], curd)} "
                    f"({pct(ext.get('chg_pct'))})</b>{' · ' + ext['asof'].strftime('%H:%M:%S') if ext.get('asof') else ''}</span>")
    asof = q.get("asof")
    fetched = q.get("fetched") or datetime.now(timezone.utc)
    lag = (fetched - asof).total_seconds() if asof else None
    if mk == "crypto":
        state = "24시간 거래"
    else:
        state = DT.SESSION_KO.get(ses, ses)
    live_ok = (q.get("delay") == "실시간") and (mk == "crypto" or ses == "reg")
    tlabel = (f"체결 {asof.astimezone(DT.KST):%H:%M:%S} KST" if asof else "") + (f" · {ago(lag)}" if lag is not None and lag < 3600 * 6 else "")
    st.markdown(
        f"<div class='dt-big'><div><div class='nm'>{esc(name)} <span class='tk'>{esc(info['ticker'])} · {esc(C.MARKET_KO.get(mk, mk))}</span></div>"
        f"<div class='px' style='color:{col(q.get('change'))}'>{px(price, curd)}</div></div>"
        f"<div><div class='ch' style='color:{col(q.get('change'))}'>{('+' if (q.get('change') or 0) > 0 else '')}{px(q.get('change'), curd)} "
        f"({pct(q.get('chg_pct'))})</div><div class='ext'>{esc(state)} {_delay_badge(q, mk)} "
        f"{badge('live', 'LIVE') if live_ok else ''} <span>{esc(tlabel)}</span></div></div>{ext_html}"
        f"<div class='ext' style='margin-left:auto'>출처: {esc(q.get('source', ''))}{' · ' + esc(q.get('window')) + ' 기준' if q.get('window') else ''}</div></div>",
        unsafe_allow_html=True)

    hod, lod = lv.get("hod"), lv.get("lod")
    if mk == "crypto":
        hod, lod = q.get("high"), q.get("low")
    rng_pos = ((price - lod) / (hod - lod) * 100) if (_ok(price) and _ok(hod) and _ok(lod) and hod > lod) else None
    cards = [card("고가 / 저가" + (" (24h)" if mk == "crypto" else " (당일)"), f"{px(hod, curd)}",
                  f"저가 {px(lod, curd)}" + (f" · 범위 내 위치 {rng_pos:.0f}%" if rng_pos is not None else ""), UP)]
    vol = q.get("volume")
    val = q.get("value")
    cards.append(card("거래량" + (" (24h)" if mk == "crypto" else ""), qty(vol), f"거래대금 {money(val, curd)}"))
    r = rv.get("rvol") if rv else None
    rc = "#FF1744" if _ok(r) and r >= 2 else WARN if _ok(r) and r >= 1.3 else TEXT if _ok(r) and r >= 0.8 else MUTED
    cards.append(card("RVOL (같은 시각)", f"{r:.2f}×" if _ok(r) else "-",
                      (f"오늘 {qty(rv.get('today'))} · 평소 {qty(rv.get('avg_same_time'))}<br>{rv.get('days')}일 평균 · "
                       f"{'UTC 하루' if mk == 'crypto' else '정규장'} 기준") if rv else "분봉 이력 불러오는 중", rc))
    g = lv.get("gap_pct")
    pv = lv.get("prev") or {}
    cards.append(card("갭 (시가 vs 전일 종가)", pct(g), f"전일 종가 {px(pv.get('c'), curd)}" if pv else "", col(g)))
    a, used = lv.get("atr"), lv.get("atr_used")
    uc = "#FF1744" if _ok(used) and used >= 100 else WARN if _ok(used) and used >= 70 else TEXT
    cards.append(card("ATR(14) · 사용률", f"{used:.0f}%" if _ok(used) else "-",
                      f"일봉 ATR {px(a, curd)}" + (f" ({a / price * 100:.1f}%)" if _ok(a) and _ok(price) else "") +
                      ("<br>오늘 고저폭 ÷ ATR" if _ok(used) else ""), uc))
    bid, ask, bsz, asz = q.get("bid"), q.get("ask"), q.get("bid_sz"), q.get("ask_sz")
    if book and book.get("best_bid"):
        bid, ask = book["best_bid"], book["best_ask"]
        bsz, asz = (book["bids"][0][1] if book.get("bids") else None), (book["asks"][0][1] if book.get("asks") else None)
    if _ok(bid) and _ok(ask):
        spr = ask - bid
        bp = spr / ((ask + bid) / 2) * 1e4
        cards.append(card("스프레드 (매수1 / 매도1)", f"{px(spr, curd)}", f"{bp:.1f}bp · {px(bid, curd)} × {qty(bsz)} / {px(ask, curd)} × {qty(asz)}"))
    else:
        cards.append(card("스프레드 (호가)", "-", "미국 주식은 무료 실시간 호가(NBBO) 출처가 없어 표시하지 않습니다" if mk == "us" else "호가 없음"))
    lagb = b.get("lag_s") if b else None
    merged = "<br>현재가로 마지막 봉 실시간 갱신" if b and b.get("live_merged") else ""
    cards.append(card("분봉 지연", ago(lagb) if lagb is not None else "-",
                      (f"{esc(b.get('source', ''))}<br>출처 마지막 봉 {b['last_bar']:%H:%M}{merged}" if b and b.get("last_bar") is not None else ""),
                      GOOD if _ok(lagb) and lagb < 90 else WARN))
    st.markdown("<div class='dt-grid'>" + "".join(cards) + "</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 2. 핵심 가격대
# ---------------------------------------------------------------------------

KIND_COLOR = {"hl": "#E0E0E0", "vwap": "#FFB300", "band": "#B38B2E", "or": "#26C6DA", "prev": "#B0BEC5", "pm": "#AB47BC",
              "pivot": "#78909C", "cam": "#8D6E63"}


def levels_section(info: dict, lv: dict, or_min: int):
    mk = info["market"]
    curd = "KRW" if mk == "kr" else "USD"
    stt = lv.get("status") or {}
    chips = []
    if stt.get("vwap"):
        s = stt.get("vwap_sigma")
        chips.append((f"VWAP {'위' if stt['vwap'] == 'above' else '아래'}" + (f" ({s:+.1f}σ)" if _ok(s) else ""),
                      UP if stt["vwap"] == "above" else DOWN))
    o = stt.get("or")
    if o:
        chips.append(({"forming": f"OR{or_min} 형성 중", "break_up": f"OR{or_min} 상단 돌파", "break_down": f"OR{or_min} 하단 이탈",
                       "inside": f"OR{or_min} 박스 안"}[o], {"break_up": UP, "break_down": DOWN}.get(o, WARN if o == "forming" else TEXT)))
    p = stt.get("vs_pdh")
    if p:
        chips.append(({"above": "전일 고가 위", "below_pdl": "전일 저가 아래", "inside": "전일 범위 안"}[p],
                      {"above": UP, "below_pdl": DOWN}.get(p, TEXT)))
    if _ok(lv.get("atr_used")):
        u = lv["atr_used"]
        chips.append((f"ATR {u:.0f}% 사용", "#FF1744" if u >= 100 else WARN if u >= 70 else TEXT))
    st.markdown("<div class='dt-chips'>" + "".join(f"<span class='dt-chip' style='color:{c}'>{esc(t)}</span>" for t, c in chips) +
                "</div>", unsafe_allow_html=True)
    price = lv.get("price")
    rows = lv.get("levels") or []
    if not rows:
        st.markdown("<div class='dt-note'>가격대를 계산할 분봉/일봉이 아직 없습니다 (장 시작 전이거나 출처 응답 대기).</div>",
                    unsafe_allow_html=True)
        return
    above = [r for r in rows if _ok(price) and r["price"] >= price]
    below = [r for r in rows if not (_ok(price) and r["price"] >= price)]
    above, below = above[-9:], below[:9]                         # 현재가에 가까운 위/아래 9개씩

    def tr(r):
        d = r["dist_pct"]
        c = KIND_COLOR.get(r["kind"], TEXT)
        return (f"<tr><td><span class='k' style='background:{c}'></span>{esc(r['name'])}</td><td class='r'>{px(r['price'], curd)}</td>"
                f"<td class='r' style='color:{col(-d if _ok(d) else None)}'>{'-' if not _ok(d) else f'{-d:+.2f}%'}</td>"
                f"<td class='r hide-m' style='color:{MUTED}'>{px(r['price'] - price, curd) if _ok(price) else '-'}</td></tr>")
    body = "".join(tr(r) for r in above)
    body += (f"<tr class='now'><td>▶ 현재가</td><td class='r'>{px(price, curd)}</td><td class='r'>—</td><td class='r hide-m'></td></tr>")
    body += "".join(tr(r) for r in below)
    left = (f"<div class='dt-card'><h5>가격대 사다리 <span style='color:{MUTED};font-weight:600;font-size:12px'>현재가까지 거리</span></h5>"
            f"<table class='dt-lv'><tr style='color:{MUTED};font-size:11px'><td>레벨</td><td class='r'>가격</td><td class='r'>도달까지</td>"
            f"<td class='r hide-m'>차이</td></tr>{body}</table></div>")
    pv, pm, orr, vw, piv = lv.get("prev"), lv.get("pm"), lv.get("or"), lv.get("vwap"), lv.get("pivot")
    kv = []
    if pv:
        kv += [("전일 고 / 저 / 종", f"{px(pv['h'], curd)} / {px(pv['l'], curd)} / {px(pv['c'], curd)}"), ("전일 날짜", str(pv["date"]))]
    if pm:
        kv.append(("프리마켓 고 / 저" if mk == "us" else "NXT 프리 고 / 저", f"{px(pm['h'], curd)} / {px(pm['l'], curd)}"))
    elif mk == "us":
        kv.append(("프리마켓 고 / 저", "Yahoo 프리마켓 봉 없음"))
    if orr:
        kv.append((f"시가범위 OR{orr['min']}", f"{px(orr['h'], curd)} / {px(orr['l'], curd)}" + ("" if orr["done"] else " (형성 중)")))
    if vw:
        kv += [("VWAP", px(vw["vwap"], curd)), ("±1σ", f"{px(vw['u1'], curd)} / {px(vw['l1'], curd)}"),
               ("±2σ", f"{px(vw['u2'], curd)} / {px(vw['l2'], curd)}")]
    if lv.get("hod") is not None:
        kv.append(("당일 HOD / LOD", f"{px(lv['hod'], curd)} / {px(lv['lod'], curd)}"))
    if piv:
        c_ = piv["classic"]
        kv += [("피벗 P", px(c_["P"], curd)), ("R1 / R2 / R3", f"{px(c_['R1'], curd)} / {px(c_['R2'], curd)} / {px(c_['R3'], curd)}"),
               ("S1 / S2 / S3", f"{px(c_['S1'], curd)} / {px(c_['S2'], curd)} / {px(c_['S3'], curd)}")]
        k_ = piv["camarilla"]
        kv += [("카마릴라 R3 / R4", f"{px(k_['R3'], curd)} / {px(k_['R4'], curd)}"), ("카마릴라 S3 / S4", f"{px(k_['S3'], curd)} / {px(k_['S4'], curd)}")]
    right = ("<div class='dt-card'><h5>레벨 요약</h5>" + "".join(f"<div class='dt-kv'><span>{esc(k)}</span><b>{esc(v)}</b></div>" for k, v in kv) +
             f"<div class='sub' style='margin-top:6px'>VWAP 은 {'UTC 00:00(KST 09:00)' if mk == 'crypto' else '정규장 시작'}부터 누적, "
             "σ 밴드는 거래량 가중 표준편차. 피벗은 전일 고·저·종 기준.</div></div>")
    st.markdown(f"<div class='dt-grid g2'>{left}{right}</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 4. 주문 흐름
# ---------------------------------------------------------------------------

def book_html(book: dict, cur: str, n: int = 10, title: str = "호가") -> str:
    bids, asks = (book.get("bids") or [])[:n], (book.get("asks") or [])[:n]
    if book.get("top_only") and _ok(book.get("best_bid")):
        return (f"<div class='dt-card'><h5>{esc(title)} {badge('delay', '최우선 호가만')}</h5>"
                f"<div class='dt-kv'><span>매도1</span><b style='color:{DOWN}'>{px(book['best_ask'], cur)}</b></div>"
                f"<div class='dt-kv'><span>매수1</span><b style='color:{UP}'>{px(book['best_bid'], cur)}</b></div>"
                f"<div class='dt-kv'><span>스프레드</span><b>{px(book['spread'], cur)} ({book.get('spread_bp', 0):.1f}bp)</b></div>"
                f"<div class='sub' style='margin-top:6px;color:{MUTED};font-size:11px'>{esc(book.get('source', ''))}. "
                "네이버 10단계 호가 API 가 현재 비로그인 요청에 잔량을 0 으로 돌려줘 잔량·불균형은 표시할 수 없습니다.</div></div>")
    if not bids and not asks:
        return ""
    bucketed = bool(book.get("bkt_bids"))
    if bucketed:                                                  # 코인: 5bp 단위로 묶은 사다리가 훨씬 읽기 쉽다
        bids, asks = book["bkt_bids"], book["bkt_asks"]
        title = f"{title} · {book.get('step_bp', 5):.0f}bp 묶음"
    mx = max([q for _, q in bids + asks] or [1]) or 1
    rows = []
    for p_, q_ in reversed(asks):
        w = q_ / mx * 100
        rows.append(f"<div class='row'><div></div><div class='p' style='color:{DOWN}'>{px(p_, cur)}</div>"
                    f"<div style='position:relative'><div class='bar' style='width:{w:.0f}%;background:{DOWN}55'></div>"
                    f"<span class='q' style='position:absolute;left:4px;top:2px'>{qty(q_)}</span></div></div>")
    for p_, q_ in bids:
        w = q_ / mx * 100
        rows.append(f"<div class='row'><div style='position:relative;display:flex;justify-content:flex-end'>"
                    f"<div class='bar' style='width:{w:.0f}%;background:{UP}55'></div>"
                    f"<span class='q' style='position:absolute;right:4px;top:2px'>{qty(q_)}</span></div>"
                    f"<div class='p' style='color:{UP}'>{px(p_, cur)}</div><div></div></div>")
    gauges = []
    for pc in (0.1, 0.5, 1.0):
        bd = book.get(f"band{pc}")
        if bd and _ok(bd.get("imb")):
            im = bd["imb"]
            gauges.append(f"<div class='dt-kv'><span>±{pc:g}% 잔량 매수 / 매도{'' if bd.get('covered') else ' (일부 깊이)'}</span><b><span style='color:{UP}'>"
                          f"{money(bd['bid_usd'], 'USD')}</span> / <span style='color:{DOWN}'>{money(bd['ask_usd'], 'USD')}</span> "
                          f"<span style='color:{col(im)}'>({im * 100:+.0f}%)</span></b></div>"
                          f"<div class='dt-gauge'><i style='left:calc({(im + 1) / 2 * 100:.0f}% - 2px)'></i></div>")
    for k in ((5, 10, 20) if not bucketed else (10,)):
        im = book.get(f"imb{k}")
        if _ok(im) and len(bids) >= min(k, 5):
            gauges.append(f"<div class='dt-kv'><span>상위 {k}호가 불균형</span><b style='color:{col(im)}'>{im * 100:+.0f}%</b></div>"
                          f"<div class='dt-gauge'><i style='left:calc({(im + 1) / 2 * 100:.0f}% - 2px)'></i></div>")
    tot = ""
    if _ok(book.get("total_bid")) and _ok(book.get("total_ask")):
        tb, ta = book["total_bid"], book["total_ask"]
        tot = (f"<div class='dt-kv'><span>총잔량 매수 / 매도</span><b><span style='color:{UP}'>{qty(tb)}</span> / "
               f"<span style='color:{DOWN}'>{qty(ta)}</span> ({tb / max(ta, 1):.2f}배)</b></div>")
    spr = ""
    if _ok(book.get("spread")):
        spr = f"<div class='dt-kv'><span>스프레드</span><b>{px(book['spread'], cur)} ({book.get('spread_bp', 0):.1f}bp)</b></div>"
    walls = ""
    if book.get("bid_wall") and book.get("ask_wall"):
        walls = (f"<div class='dt-kv'><span>매수벽 / 매도벽</span><b><span style='color:{UP}'>{px(book['bid_wall'][0], cur)}×{qty(book['bid_wall'][1])}</span>"
                 f" / <span style='color:{DOWN}'>{px(book['ask_wall'][0], cur)}×{qty(book['ask_wall'][1])}</span></b></div>")
    return (f"<div class='dt-card'><h5>{esc(title)} <span style='color:{MUTED};font-weight:600;font-size:12px'>{esc(book.get('source', ''))}</span></h5>"
            f"<div class='dt-book'>{''.join(rows)}</div><div style='margin-top:8px'>{''.join(gauges)}{tot}{spr}{walls}</div></div>")


def tape_html(tr: dict, cur: str, n: int = 22) -> str:
    df = tr.get("df")
    if not isinstance(df, pd.DataFrame) or df.empty:
        return ""
    big = tr.get("big_usd") or float("inf")
    rows = []
    for _, r in df.tail(n).iloc[::-1].iterrows():
        c = UP if r["side"] == "buy" else DOWN
        rows.append(f"<div class='row{' big' if r['usd'] >= big else ''}'><span style='color:{MUTED}'>{r['time']:%H:%M:%S}</span>"
                    f"<span style='color:{c};text-align:right'>{px(r['price'], cur)}</span><span style='color:{c};text-align:right'>"
                    f"{qty(r['qty'])} · {money(r['usd'], 'USD')}</span></div>")
    s = []
    for lab in ("1m", "5m"):
        bu, se = tr.get(f"buy_{lab}") or 0, tr.get(f"sell_{lab}") or 0
        tot = bu + se
        if tot:
            s.append(f"<div class='dt-kv'><span>최근 {lab[:-1]}분 매수 / 매도 주도</span><b><span style='color:{UP}'>{money(bu, 'USD')}</span> / "
                     f"<span style='color:{DOWN}'>{money(se, 'USD')}</span> ({bu / tot * 100:.0f}%)</b></div>")
    span = tr.get("span_s")
    return (f"<div class='dt-card'><h5>체결 테이프 <span style='color:{MUTED};font-weight:600;font-size:12px'>{esc(tr.get('source', ''))} · "
            f"최근 {len(df)}건{f' / {span:.0f}초' if _ok(span) else ''}</span></h5>{''.join(s)}"
            f"<div class='dt-tape' style='margin-top:6px'>{''.join(rows)}</div>"
            f"<div class='sub' style='margin-top:4px;color:{MUTED};font-size:11px'>빨강 = 매수 주도(테이커 매수) · 파랑 = 매도 주도 · 노란 배경 = 상위 2% 대량 체결</div></div>")


def cvd_card(df: pd.DataFrame, title: str, exact: bool, unit_fmt) -> str:
    tf = DT.tick_flow(df)
    if tf.empty:
        return ""
    last30 = tf.tail(30)
    d30 = last30["delta"].sum()
    b30, s30 = last30["buy"].sum(), last30["sell"].sum()
    tag = badge("live", "정확값 (테이커 매수량)") if exact else badge("est", "추정 (업틱/다운틱)")
    return (f"<div class='dt-card'><h5>{esc(title)} {tag}</h5>"
            f"<div class='dt-kv'><span>누적 델타 (CVD)</span><b style='color:{col(tf['cvd'].iloc[-1])}'>{unit_fmt(tf['cvd'].iloc[-1])}</b></div>"
            f"{spark_svg(tf['cvd'].tolist()[-400:], 320, 54, zero=True, fill=True)}"
            f"<div class='dt-kv'><span>최근 30봉 델타</span><b style='color:{col(d30)}'>{unit_fmt(d30)}</b></div>"
            f"<div class='dt-kv'><span>최근 30봉 매수 / 매도</span><b><span style='color:{UP}'>{unit_fmt(b30)}</span> / "
            f"<span style='color:{DOWN}'>{unit_fmt(s30)}</span>{f' ({b30 / (b30 + s30) * 100:.0f}%)' if (b30 + s30) else ''}</b></div></div>")


def orderflow_crypto(info: dict, d: dict, age: dict):
    coin = info["coin"]
    book, tr, der, liq = d.get("book") or {}, d.get("trades") or {}, d.get("derivs") or {}, d.get("liq") or {}
    b = d.get("bars") or {}
    cards = []
    if book:
        cards.append(book_html(book, "USD", 12, f"{coin} 호가 depth"))
    if tr:
        cards.append(tape_html(tr, "USD"))
    df = b.get("df")
    if isinstance(df, pd.DataFrame) and len(df):
        cards.append(cvd_card(df, "CVD · 오늘(UTC) 1분봉", "buy_vol" in df, lambda v: f"{v:+,.2f} {coin}"))
    kv = []
    if der:
        fr = der.get("funding")
        nf = der.get("next_funding")
        left = (nf - datetime.now(timezone.utc)).total_seconds() if nf else None
        kv += [("펀딩비 (8h, 현재 예상)", f"<span style='color:{col(fr)}'>{fr * 100:+.4f}%</span>" if _ok(fr) else "-"),
               ("연환산", f"{fr * 3 * 365 * 100:+.1f}%" if _ok(fr) else "-"),
               ("다음 펀딩", f"{nf.astimezone(DT.KST):%H:%M} KST ({int(left // 3600)}시간 {int(left % 3600 // 60)}분 후)" if left and left > 0 else "-"),
               ("마크 / 인덱스", f"{px(der.get('mark'))} / {px(der.get('index'))}"),
               ("베이시스", f"{der['basis_bp']:+.1f}bp" if _ok(der.get("basis_bp")) else "-"),
               ("미결제약정", money(der.get("oi_usd"), "USD") + (f" ({der['oi']:,.0f} {coin})" if _ok(der.get("oi")) else ""))]
    if liq:
        h1, h24 = liq.get("h1") or {}, liq.get("h24") or {}
        kv += [("청산 1시간 롱 / 숏", f"<span style='color:{DOWN}'>{money(h1.get('long'), 'USD')}</span> / <span style='color:{UP}'>{money(h1.get('short'), 'USD')}</span>"),
               (f"청산 {liq.get('covered_h', 0):.0f}시간 롱 / 숏", f"<span style='color:{DOWN}'>{money(h24.get('long'), 'USD')}</span> / <span style='color:{UP}'>{money(h24.get('short'), 'USD')}</span>"),
               ("청산 해석", esc(liq.get("level", "")))]
    if kv:
        cards.append(f"<div class='dt-card'><h5>선물 · 펀딩 · 청산 <span style='color:{MUTED};font-weight:600;font-size:12px'>"
                     f"{esc(der.get('source', ''))}{' · OKX 청산' if liq else ''}</span></h5>" +
                     "".join(f"<div class='dt-kv'><span>{esc(k)}</span><b>{v}</b></div>" for k, v in kv) + "</div>")
    if not cards:
        st.markdown("<div class='dt-note'>코인 주문 흐름 출처(바이낸스/OKX/바이빗/업비트) 응답이 없습니다. 잠시 후 자동으로 다시 시도합니다.</div>",
                    unsafe_allow_html=True)
        return
    st.markdown("<div class='dt-grid g2'>" + "".join(cards) + "</div>", unsafe_allow_html=True)


def orderflow_kr(info: dict, d: dict, age: dict):
    book, ticks, brk, mflow = d.get("book") or {}, d.get("ticks") or {}, d.get("broker") or {}, d.get("mflow")
    cards = []
    if book:
        cards.append(book_html(book, "KRW", 10, "호가"))
    if ticks:
        df = ticks["df"]
        s, s30 = ticks.get("strength"), ticks.get("strength_30m")
        rows = []
        for _, r in df.tail(18).iloc[::-1].iterrows():
            c = UP if r["side"] > 0 else DOWN if r["side"] < 0 else TEXT
            rows.append(f"<div class='row'><span style='color:{MUTED}'>{r['time']:%H:%M}</span><span style='color:{c};text-align:right'>"
                        f"{px(r['price'], 'KRW')}</span><span style='color:{c};text-align:right'>{qty(r['vol'])}주</span></div>")
        sc = lambda v: UP if _ok(v) and v >= 100 else DOWN if _ok(v) else TEXT  # noqa: E731
        cards.append(
            f"<div class='dt-card'><h5>체결강도 · 분 단위 체결 {badge('est', '추정')}</h5>"
            f"<div class='dt-kv'><span>체결강도 (정규장, 추정)</span><b style='color:{sc(s)}'>{f'{s:.1f}%' if _ok(s) else '-'}</b></div>"
            f"<div class='dt-kv'><span>최근 30분 체결강도</span><b style='color:{sc(s30)}'>{f'{s30:.1f}%' if _ok(s30) else '-'}</b></div>"
            f"<div class='dt-kv'><span>매수 / 매도 주도 (추정)</span><b><span style='color:{UP}'>{qty(ticks.get('buy'))}</span> / "
            f"<span style='color:{DOWN}'>{qty(ticks.get('sell'))}</span></b></div>"
            f"<div class='dt-tape' style='margin-top:6px'>{''.join(rows)}</div>"
            f"<div class='sub' style='margin-top:4px;color:{MUTED};font-size:11px'>{esc(ticks.get('source', ''))}. 증권사 HTS 의 틱 단위 체결강도와 다를 수 있습니다.</div></div>")
    b = d.get("bars") or {}
    df = b.get("df")
    if isinstance(df, pd.DataFrame) and len(df):
        reg = df[df["session"] == "reg"]
        if len(reg):
            cards.append(cvd_card(reg, "업틱/다운틱 누적 델타 · 1분봉", False, lambda v: f"{qty(v)}주"))
    if brk:
        bl = brk.get("brokers") or []
        top_b = sorted([x for x in bl if _ok(x.get("net"))], key=lambda x: -x["net"])[:4]
        top_s = sorted([x for x in bl if _ok(x.get("net"))], key=lambda x: x["net"])[:4]
        fn = brk.get("foreign_net")
        cards.append(
            f"<div class='dt-card'><h5>거래원 · 외국계 추정 <span style='color:{MUTED};font-weight:600;font-size:12px'>{esc(brk.get('date', ''))} · 잠정</span></h5>"
            f"<div class='dt-kv'><span>외국계 순매수 (추정)</span><b style='color:{col(fn)}'>{qty(fn)}주</b></div>"
            f"<div class='dt-kv'><span>외국계 매수 / 매도</span><b>{qty(brk.get('foreign_buy'))} / {qty(brk.get('foreign_sell'))}</b></div>" +
            "".join(f"<div class='dt-kv'><span>순매수 {esc(x['name'])}</span><b style='color:{UP}'>{qty(x['net'])}</b></div>" for x in top_b) +
            "".join(f"<div class='dt-kv'><span>순매도 {esc(x['name'])}</span><b style='color:{DOWN}'>{qty(x['net'])}</b></div>" for x in top_s) +
            f"<div class='sub' style='margin-top:4px;color:{MUTED};font-size:11px'>{esc(brk.get('source', ''))}</div></div>")
    if isinstance(mflow, pd.DataFrame) and len(mflow):
        last = mflow.iloc[-1]
        mk = "코스닥" if info["ticker"].endswith(".KQ") else "코스피"
        cards.append(
            f"<div class='dt-card'><h5>{mk} 투자자별 순매수 (분 단위) <span style='color:{MUTED};font-weight:600;font-size:12px'>"
            f"{mflow.index[-1]:%m/%d %H:%M} · 거래소 잠정</span></h5>" +
            "".join(f"<div class='dt-kv'><span>{k}</span><b style='color:{col(last[k])}'>{money(last[k], 'KRW', True)}</b></div>"
                    f"{spark_svg(mflow[k].tolist()[-240:], 320, 26, zero=True)}" for k in ("외국인", "기관", "개인")) + "</div>")
    if not cards:
        st.markdown("<div class='dt-note'>호가·체결 데이터가 아직 없습니다 (장 시작 전 · 휴장 · 출처 응답 대기). 정규장 09:00–15:30 에 실시간으로 채워집니다.</div>",
                    unsafe_allow_html=True)
        return
    st.markdown("<div class='dt-grid g2'>" + "".join(cards) + "</div>", unsafe_allow_html=True)


def orderflow_us(info: dict, d: dict, age: dict):
    b = d.get("bars") or {}
    df = b.get("df")
    st.markdown("<div class='dt-note'>미국 주식은 <b>무료 실시간 호가(L2)·체결 테이프 출처가 없습니다</b> (거래소 유료 피드 필요). "
                "대신 1분봉의 <b>업틱/다운틱 규칙</b>으로 매수·매도 거래량을 <b>추정</b>합니다 — 직전 봉보다 오르면 매수, 내리면 매도로 분류한 근사치이며 "
                "실제 체결 주체와 다를 수 있습니다.</div>", unsafe_allow_html=True)
    cards = []
    if isinstance(df, pd.DataFrame) and len(df):
        reg = df[df["session"] == "reg"]
        use = reg if len(reg) else df
        cards.append(cvd_card(use, "업틱/다운틱 누적 델타 · " + ("정규장" if len(reg) else "프리/애프터"), False, lambda v: f"{qty(v)}주"))
        tf = DT.tick_flow(use)
        if len(tf) >= 5:
            r5 = tf.resample("5min").sum().tail(36)
            bars_ = "".join(
                f"<div title='{i:%H:%M} 델타 {qty(v)}' style='flex:1;display:flex;flex-direction:column;justify-content:{'flex-end' if v >= 0 else 'flex-start'};"
                f"height:60px'><div style='height:{min(100, abs(v) / (r5['delta'].abs().max() or 1) * 100) / 2:.0f}px;background:{UP if v >= 0 else DOWN};"
                f"margin:{'0 1px 30px' if v >= 0 else '30px 1px 0'}'></div></div>" for i, v in r5["delta"].items())
            cards.append(f"<div class='dt-card'><h5>5분 단위 델타 (추정) {badge('est', '추정')}</h5>"
                         f"<div style='display:flex;align-items:stretch;height:60px;border-bottom:1px dashed #2A2E39'>{bars_}</div>"
                         f"<div class='sub' style='margin-top:4px;color:{MUTED};font-size:11px'>최근 3시간 · 빨강 매수 우위 · 파랑 매도 우위</div></div>")
    if cards:
        st.markdown("<div class='dt-grid g2'>" + "".join(cards) + "</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 실시간 본문 (fragment)
# ---------------------------------------------------------------------------

def live_body(sym: str, paused: bool, every: int, compact: bool = False):
    """compact=True: 종목 분석 탭용 — 이미 분석 화면에 있는 현재가 헤더·차트는 빼고 장중에만 필요한 것(핵심 가격대·호가·체결)만."""
    info = DT.resolve(sym)
    mk = info["market"]
    d, age = DT.live_bundle(info["ticker"], timeout=4.0)
    q = d.get("quote") or {}
    b = DT.merge_live(d.get("bars") or {}, q, mk)
    d["bars"] = b
    or_min = int(st.session_state.get("dt_or", 15))
    lv = DT.compute_levels(b, d.get("daily"), q, or_min, mk) if (b or q) else {}
    reg = pd.DataFrame()
    if isinstance(b.get("df"), pd.DataFrame) and len(b["df"]):
        reg = b["df"][b["df"]["session"] == "reg"]
    now_local = None
    try:
        now_local = pd.Timestamp.now(tz=b.get("tz") or "UTC").tz_localize(None)
    except Exception:  # noqa: BLE001
        pass
    rv = DT.compute_rvol(reg, d.get("hist") or {}, mk, b.get("session_date"), now_local) if len(reg) else {}

    slow = [k for k, a in age.items() if a > 0 and k != "liq"]
    extra = (f" <span class='dt-badge delay'>지연 응답: {', '.join(slow)} (마지막 값 표시)</span>" if slow else "")
    st.markdown(f"<div style='display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;margin:4px 0 6px 0'>"
                f"{live_badge(paused, every)}{extra}</div>", unsafe_allow_html=True)
    if not q:
        st.warning("시세를 불러오지 못했습니다 — 잠시 후 자동으로 다시 시도합니다.")
    elif compact:
        vw = (lv.get("vwap") or {}).get("vwap") if isinstance(lv, dict) else None
        pr = q.get("price")
        bits = []
        if _ok(pr) and _ok(vw):
            bits.append(f"VWAP {px(vw)} 대비 <b style='color:{UP if pr >= vw else DOWN}'>{'위' if pr >= vw else '아래'} {(pr / vw - 1) * 100:+.2f}%</b>")
        rvv = (rv or {}).get("rvol")
        if _ok(rvv):
            bits.append(f"거래량 평소의 <b>{rvv:.1f}배</b>")
        bits.append(f"{esc(q.get('delay') or '')}")
        st.markdown("<div class='dt-note'>" + " · ".join(bits) + "</div>", unsafe_allow_html=True)
    else:
        try:
            quote_header(info, q, lv, rv, b, d.get("book") if mk == "kr" else None)
        except Exception as e:  # noqa: BLE001
            st.caption(f"시세 헤더 오류: {e}")

    # 2. 가격대
    sec("🎯 핵심 가격대", "전일·프리마켓·시가범위·VWAP 밴드·피벗 — 분봉/일봉으로 직접 계산", "live" if b.get("delay") == "실시간" else "delay",
        b.get("delay") or "")
    try:
        levels_section(info, lv, or_min)
    except Exception as e:  # noqa: BLE001
        st.caption(f"가격대 오류: {e}")

    # 3. 차트 (분석 화면에는 이미 분봉 차트가 있으므로 compact 에서는 생략)
    if not compact:
        _intraday_chart(b, lv, q, info, mk)

    _orderflow(info, d, age, mk)


def _intraday_chart(b, lv, q, info, mk):
    sec("📈 장중 차트", (b.get("source") or "") + (" · 시각은 KST" if mk == "crypto" else " · 시각은 거래소 현지"),
        "live" if b.get("delay") == "실시간" else "delay", b.get("delay") or "")
    c1, c2 = st.columns([1, 2.4])
    interval = c1.segmented_control("봉", ["1m", "3m", "5m", "15m"], default="1m", key="dt_iv", label_visibility="collapsed") or "1m"
    opts = {"vwap": "VWAP", "bands": "±σ 밴드", "or": "OR 박스", "prev": "전일 레벨", "pm": "프리마켓", "pivot": "피벗", "cam": "카마릴라"}
    show = c2.pills("표시", list(opts), selection_mode="multi", default=["vwap", "bands", "or", "prev", "pm"], key="dt_show",
                    format_func=lambda k: opts[k], label_visibility="collapsed")
    show = set(show or [])
    try:
        payload = chart_payload(b, lv, interval, show, f"{q.get('name') or info['ticker']}", mk, 460)
        if payload:
            _chart(key="dt_chart", data=payload)
        else:
            st.markdown("<div class='dt-note'>표시할 분봉이 없습니다.</div>", unsafe_allow_html=True)
    except Exception as e:  # noqa: BLE001
        st.caption(f"차트 오류: {e}")



def _orderflow(info, d, age, mk):
    if mk == "crypto":
        sec("🌊 주문 흐름", "바이낸스 공개 REST (실패 시 OKX·바이빗·업비트) · 청산 OKX", "live", "실시간")
        fn = orderflow_crypto
    elif mk == "kr":
        sec("🌊 주문 흐름", "네이버 증권 — 호가 실시간, 체결은 분 단위(매수/매도 구분 추정), 거래원·투자자 잠정", "live", "실시간")
        fn = orderflow_kr
    elif mk == "us":
        sec("🌊 주문 흐름 (추정)", "Yahoo 1분봉 기반 업/다운틱 추정 — 무료 L2·테이프 없음", "est", "추정")
        fn = orderflow_us
    else:
        fn = None
        sec("🌊 주문 흐름", "이 시장은 무료 실시간 주문 흐름 출처가 없습니다", "close", "없음")
    if fn:
        try:
            fn(info, d, age)
        except Exception as e:  # noqa: BLE001
            st.caption(f"주문 흐름 오류: {e}")


# ---------------------------------------------------------------------------
# 5. 스캐너 (fragment)
# ---------------------------------------------------------------------------

def _table(key: str, cols: list[dict], rows: list[dict], names: dict, hint: str = "", max_h: int = 520):
    # 추천 탭 안에서는 st.session_state["_dt_tbl_pick"] = 시장 → 더블클릭 = 그 종목 계획 보기
    pick_mk = st.session_state.get("_dt_tbl_pick")
    key = ("pk_" if pick_mk else "") + key
    if not rows:
        st.markdown("<div class='dt-note'>조건에 맞는 종목이 없거나 출처 응답 대기 중입니다.</div>", unsafe_allow_html=True)
        return
    wl = _wl()
    for r in rows:
        r["_star"] = str(r.get("_t", "")).upper() in wl
    res = UI.stock_table(key, [{"k": "s", "l": "", "t": "star"}] + cols, rows, height=min(max_h, 60 + 36 * len(rows)),
                         hint=hint or "행 더블클릭 = 이 화면의 종목으로 · ☆ = 관심종목 · 머리글 = 정렬")
    if getattr(res, "star", None):
        t = res.star.split("|")[0]
        nm = names.get(t, t)
        try:
            on = W.toggle(t, nm, want=W.want(res.star))
            st.toast(f"⭐ {nm} 관심종목 등록" if on else f"{nm} 관심종목 해제")
        except Exception as e:  # noqa: BLE001
            st.toast(f"관심종목 저장 실패: {e}")
    if getattr(res, "open", None):
        t = res.open.split("|")[0]
        st.session_state["dt_sym"] = t
        if pick_mk:
            st.session_state[f"dt_pick_{pick_mk}"] = t
            st.session_state[f"dt_scan_sel_{pick_mk}"] = t
            st.session_state["_dt_scroll"] = datetime.now(timezone.utc).timestamp()
            st.rerun(scope="fragment")
        st.rerun(scope="app")


US_KINDS = {"gainers": "상승률", "losers": "하락률", "actives": "거래 활발", "rvol": "거래량 급증(RVOL)", "gap": "갭", "hod": "당일 신고가",
            "smallcap": "소형 모멘텀"}
KR_KINDS = {"value": "거래대금", "up": "상승률", "down": "하락률", "surge": "거래량 급증"}
CR_KINDS = {"up": "상승", "down": "하락", "value": "거래대금", "hod": "24h 고가 근처"}


def scanners_body(default_mkt: str, paused: bool, every: int):
    mkt_opts = {"kr": "한국", "us": "미국", "crypto": "코인"}
    c1, c2, c3 = st.columns([1.3, 3, 1.4])
    mkt = c1.segmented_control("시장", list(mkt_opts), default=default_mkt if default_mkt in mkt_opts else "kr", key="dt_scan_mkt",
                               format_func=lambda k: mkt_opts[k], label_visibility="collapsed") or "kr"
    kinds = {"us": US_KINDS, "kr": KR_KINDS, "crypto": CR_KINDS}[mkt]
    kind = c2.pills("종류", list(kinds), default=list(kinds)[0], key=f"dt_scan_kind_{mkt}", format_func=lambda k: kinds[k],
                    label_visibility="collapsed") or list(kinds)[0]
    kr_mk = "KOSPI"
    if mkt == "kr":
        kr_mk = c3.segmented_control("시장구분", ["KOSPI", "KOSDAQ"], default="KOSPI", key="dt_scan_krmk", label_visibility="collapsed") or "KOSPI"
    st.markdown(live_badge(paused, every), unsafe_allow_html=True)
    try:
        if mkt == "us":
            _scan_us(kind)
        elif mkt == "kr":
            _scan_kr(kind, kr_mk)
        else:
            _scan_crypto(kind)
    except Exception as e:  # noqa: BLE001
        st.caption(f"스캐너 오류: {e}")


def _scan_us(kind: str):
    if kind == "hod":
        (df,), _ = _g1({"h": (DT.us_hod_scan,)}, 9)
        if df is None or df.empty:
            _table("dt_scan_us_hod", [], [], {})
            return
        df = df[(df["hod_dist"] >= -0.25)].sort_values("chg", ascending=False).head(30)
        sec("", "유동성 상위 약 130종목 중 현재가가 당일 고가의 0.25% 이내 · Yahoo spark", "delay", "준실시간")
        rows = [{"_t": r.ticker, "tk": r.ticker, "name": r.name, "price": r.price, "chg": r.chg, "hod": r.hod_dist,
                 "pos": r.range_pos, "spark": list(r.spark or [])[-40:]} for r in df.itertuples()]
        _table("dt_scan_us_hod", [{"k": "tk", "l": "티커", "t": "tk"}, {"k": "name", "l": "종목", "t": "name"},
                                  {"k": "price", "l": "현재가", "t": "price"}, {"k": "chg", "l": "등락", "t": "pct"},
                                  {"k": "hod", "l": "고가대비", "t": "pct"}, {"k": "spark", "l": "오늘", "t": "spark"}],
               rows, {r["_t"]: r["name"] for r in rows})
        return
    if kind in ("rvol", "gap"):
        (a, g, lo), _ = _g1({"a": (DT.us_screener, "actives", 250), "g": (DT.us_screener, "gainers", 100),
                             "l": (DT.us_screener, "losers", 100)}, 9)
        parts = [x for x in (a, g, lo) if isinstance(x, pd.DataFrame) and len(x)]
        if not parts:
            _table("dt_scan_us_x", [], [], {})
            return
        df = pd.concat(parts).drop_duplicates("ticker")
        df = df[(df["price"] >= 1) & (df["mcap"].fillna(0) >= 3e8)]
        if kind == "rvol":
            df = df[df["rvol"].notna() & (df["volume"] >= 3e5)].sort_values("rvol", ascending=False).head(30)
        else:
            pre = df["state"].isin(["PRE", "PREPRE"]).any()
            df = df.assign(gapx=df["ext_chg"] if pre else df["gap"])
            df = df[df["gapx"].abs() >= 2].reindex(df["gapx"].abs().sort_values(ascending=False).index).head(30) if "gapx" in df else df
    else:
        (df,), _ = _g1({"s": (DT.us_screener, kind, 100)}, 9)
        if df is None or df.empty:
            _table("dt_scan_us_x", [], [], {})
            return
        if kind == "smallcap":
            df = df[df["mcap"].notna() & ~df["name"].astype(str).str.contains("Warrant|Right|Unit", case=False)]
        df = df.head(30)
    dl = df["delay_min"].dropna() if "delay_min" in df else pd.Series(dtype=float)
    dtxt = f"Yahoo 사전정의 스크리너 · 거래소 지연 {int(dl.min())}~{int(dl.max())}분" if len(dl) else "Yahoo 사전정의 스크리너"
    sec("", dtxt + " · RVOL = 오늘 거래량 ÷ (10일 평균 × 경과시간 비율) 단순 추정", "delay", f"약 {int(dl.max())}분 지연" if len(dl) and dl.max() > 0 else "준실시간")
    rows = [{"_t": r.ticker, "tk": r.ticker, "name": r.name, "price": r.price, "chg": r.chg, "rvol": r.rvol,
             "dv": (r.dollar_vol or 0) / 1e6, "gap": r.gap, "ext": r.ext_chg} for r in df.itertuples()]
    _table(f"dt_scan_us_{kind}", [{"k": "tk", "l": "티커", "t": "tk"}, {"k": "name", "l": "종목", "t": "name"},
                                  {"k": "price", "l": "현재가", "t": "price"}, {"k": "chg", "l": "등락", "t": "pct"},
                                  {"k": "rvol", "l": "RVOL", "t": "num", "d": 2}, {"k": "dv", "l": "거래대금 $M", "t": "num", "d": 0},
                                  {"k": "gap", "l": "갭", "t": "pct", "d": 1}, {"k": "ext", "l": "시간외", "t": "pct", "d": 1}],
           rows, {r["_t"]: r["name"] for r in rows})


def _scan_kr(kind: str, market: str):
    (df,), _ = _g1({"k": (DT.kr_rank, kind, market, 40)}, 8)
    ses = DT.kr_session()
    sec("", f"네이버 증권 순위 (KRX) · {DT.SESSION_KO.get(ses, ses)}", "live" if ses == "reg" else "close",
        "실시간" if ses == "reg" else "장중 아님")
    if df is None or df.empty or df["chg"].isna().all():
        st.markdown("<div class='dt-note'>장 시작 전이거나 순위가 아직 집계되지 않았습니다 (정규장 09:00–15:30).</div>", unsafe_allow_html=True)
        if df is None or df.empty:
            return
    df = df[~df["etf"]] if "etf" in df else df
    rows = [{"_t": r.ticker, "name": r.name, "tk": r.code, "price": r.price, "chg": r.chg, "val": (r.value or 0) / 1e8,
             "vr": r.vol_rate} for r in df.head(30).itertuples()]
    _table(f"dt_scan_kr_{kind}_{market}", [{"k": "name", "l": "종목", "t": "name"}, {"k": "tk", "l": "코드", "t": "tk"},
                                            {"k": "price", "l": "현재가", "t": "price"}, {"k": "chg", "l": "등락", "t": "pct"},
                                            {"k": "val", "l": "거래대금(억)", "t": "num", "d": 0},
                                            {"k": "vr", "l": "거래량 증가율", "t": "pct", "d": 0}],
           rows, {r["_t"]: r["name"] for r in rows})


def _scan_crypto(kind: str):
    (df,), _ = _g1({"c": (DT.crypto_scan,)}, 8)
    if df is None or df.empty:
        _table("dt_scan_cr", [], [], {})
        return
    src = df["source"].iloc[0] if "source" in df else ""
    sec("", f"{src} 24시간 티커 · 주요 40종", "live", "실시간")
    if kind == "up":
        df = df.sort_values("chg", ascending=False)
    elif kind == "down":
        df = df.sort_values("chg")
    elif kind == "value":
        df = df.sort_values("value", ascending=False)
    else:
        df = df.sort_values("range_pos", ascending=False)
    cur = "KRW" if "업비트" in str(src) else "USD"
    rows = [{"_t": r.ticker, "name": r.name, "price": r.price, "chg": r.chg, "val": (r.value or 0) / (1e8 if cur == "KRW" else 1e6),
             "pos": r.range_pos} for r in df.head(25).itertuples()]
    _table(f"dt_scan_cr_{kind}", [{"k": "name", "l": "코인", "t": "name"}, {"k": "price", "l": "현재가", "t": "price"},
                                  {"k": "chg", "l": "24h", "t": "pct"},
                                  {"k": "val", "l": "거래대금(억원)" if cur == "KRW" else "거래대금 $M", "t": "num", "d": 0},
                                  {"k": "pos", "l": "24h 범위 위치%", "t": "num", "d": 0}],
           rows, {r["_t"]: r["name"] for r in rows})


def _g1(jobs: dict, timeout: float):
    d, age = DT.gather(jobs, timeout)
    return tuple(d.get(k) for k in jobs), age


# ---------------------------------------------------------------------------
# 6. 시장 내부 지표 (fragment)
# ---------------------------------------------------------------------------

def internals_body(paused: bool, every: int, macro_dupes: bool = True):
    d, age = DT.gather({"us": (DT.internals_us,), "kr": (DT.internals_kr,), "spy": (DT.vwap_state, "SPY"),
                        "qqq": (DT.vwap_state, "QQQ")}, 5)
    us, kr = d.get("us") or {}, d.get("kr") or {}
    cards = []
    order = ["ES=F", "NQ=F", "RTY=F"] + (["^VIX", "^VIX9D", "DX-Y.NYB", "^TNX", "BTC-USD"] if macro_dupes else [])
    for t in order:
        x = us.get(t)
        if not x:
            continue
        c = col(x["chg"])
        tm = x.get("time")
        sub = f"{esc(x.get('delay', ''))}" + (f" · {tm.astimezone(DT.KST):%H:%M} KST" if tm else "")
        cards.append(f"<div class='dt-card'><div class='l'><span>{esc(x['name'])}</span><span style='color:{c}'>{pct(x['chg'])}</span></div>"
                     f"<div class='v'>{px(x['price'])}</div>{spark_svg(x.get('spark'), 140, 22)}<div class='sub'>{sub}</div></div>")
    vix, vix9 = (us.get("^VIX") or {}).get("price"), (us.get("^VIX9D") or {}).get("price")
    if macro_dupes and _ok(vix) and _ok(vix9):
        ratio = vix9 / vix
        cards.append(card("VIX9D / VIX", f"{ratio:.2f}", "1 초과 = 단기 공포 확대(역전)" if ratio > 1 else "1 미만 = 정상(콘탱고)",
                          "#FF1744" if ratio > 1 else TEXT))
    for nm, v in (("SPY", d.get("spy")), ("QQQ", d.get("qqq"))):
        if v:
            cards.append(card(f"{nm} vs VWAP", "위 ▲" if v["above"] else "아래 ▼",
                              f"{px(v['price'])} / VWAP {px(v['vwap'])} ({v['dist_pct']:+.2f}%)<br>{v['asof']:%m/%d %H:%M} ET",
                              UP if v["above"] else DOWN))
    for code in (("KOSPI", "KOSDAQ", "FUT") if macro_dupes else ("FUT",)):
        x = kr.get(code)
        if not x:
            continue
        stt = {"OPEN": "장중", "CLOSE": "마감", "PREOPEN": "개장 전"}.get(str(x.get("state")), str(x.get("state") or ""))
        cards.append(f"<div class='dt-card'><div class='l'><span>{esc(x['name'])}</span><span style='color:{col(x.get('chg'))}'>{pct(x.get('chg'))}</span></div>"
                     f"<div class='v'>{px(x.get('price'))}</div>{spark_svg(x.get('spark'), 140, 22)}<div class='sub'>네이버 실시간 · {esc(stt)}</div></div>")
    ff = kr.get("fut_flow")
    if ff:
        cards.append(card("외국인 선물 순매수", money(ff["외국인"], "KRW", True), f"개인 {money(ff['개인'], 'KRW', True)} · 기관 {money(ff['기관'], 'KRW', True)}<br>"
                          f"{ff['date'][4:6]}/{ff['date'][6:]} {ff['time']} · 잠정", col(ff["외국인"])))
    kf = kr.get("kospi_flow") if macro_dupes else None
    if kf:
        cards.append(card("코스피 외국인 현물", money(kf.get("외국인"), "KRW", True), f"기관 {money(kf.get('기관'), 'KRW', True)} · 개인 "
                          f"{money(kf.get('개인'), 'KRW', True)}<br>{kf.get('date', '')[5:]} {kf.get('time', '')} · 잠정", col(kf.get("외국인"))))
    st.markdown(live_badge(paused, every), unsafe_allow_html=True)
    if cards:
        st.markdown("<div class='dt-grid'>" + "".join(cards) + "</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='dt-note'>시장 지표 출처 응답 대기 중…</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 진입점
# ---------------------------------------------------------------------------

_PK_CSS = f"""
<style>
.pk-card {{background:{BG}; border:1px solid {BORDER}; border-radius:12px; padding:10px 12px 8px; margin-bottom:4px;}}
.pk-card.sel {{border-color:{ACCENT}; box-shadow:0 0 0 1px {ACCENT} inset;}}
.pk-top {{display:flex; align-items:center; gap:8px; flex-wrap:wrap;}}
.pk-top .rk {{font-size:12px; font-weight:800; color:{MUTED}; min-width:18px;}}
.pk-top .nm {{font-size:15px; font-weight:800; color:#fff;}} .pk-top .tk {{font-size:12px; color:{MUTED};}}
.pk-top .sc {{margin-left:auto; font-size:13px; font-weight:800; padding:2px 8px; border-radius:7px; background:#1A1F2C;}}
.pk-setup {{font-size:13px; font-weight:700; color:{TEXT}; margin:4px 0 4px 0; display:flex; gap:6px; flex-wrap:wrap; align-items:center;}}
.pk-st {{font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; border:1px solid;}}
.pk-st.go {{color:{GOOD}; border-color:#1d4d33; background:#0f2119;}} .pk-st.wait {{color:#FFD54F; border-color:#5a4c20; background:#211d10;}}
.pk-st.run {{color:#64B5F6; border-color:#24405e; background:#111b28;}} .pk-st.void {{color:{MUTED}; border-color:{BORDER}; background:#1A1F2C;}}
.pk-st.short {{color:#FF8A80; border-color:#5e2424; background:#281111;}}
.pk-nums {{display:grid; grid-template-columns:repeat(5, minmax(0,1fr)); gap:4px; font-size:12px; font-variant-numeric:tabular-nums; margin:4px 0;}}
.pk-nums div {{background:{BG2}; border-radius:6px; padding:3px 6px; min-width:0; overflow:hidden; white-space:nowrap; text-overflow:ellipsis;}}
.pk-nums span {{display:block; font-size:10px; color:{MUTED};}}
.pk-cond {{font-size:12px; color:{TEXT}; line-height:1.45; margin:4px 0 2px 0;}}
.pk-why {{font-size:12px; color:{MUTED}; line-height:1.5; margin:2px 0 0 0;}}
.pk-now {{font-size:13px; color:{TEXT}; margin:5px 0 2px 0;}} .pk-now b {{color:#fff;}}
.pk-bt {{font-size:12px; margin-top:5px; padding-top:5px; border-top:1px dashed #1E2433;}}
.sc-tbl {{width:100%; border-collapse:collapse; font-size:13px; font-variant-numeric:tabular-nums;}}
.sc-tbl th {{color:{MUTED}; font-weight:700; text-align:right; padding:5px 6px; border-bottom:1px solid {BORDER}; white-space:nowrap;}}
.sc-tbl td {{text-align:right; padding:5px 6px; border-bottom:1px solid #1A1E2A; white-space:nowrap;}}
.sc-tbl th:first-child, .sc-tbl td:first-child {{text-align:left; white-space:normal;}}
.sc-wrap {{overflow-x:auto; border:1px solid {BORDER}; border-radius:12px; background:{BG}; padding:4px 6px;}}
.pk-plan {{background:{BG}; border:1px solid {BORDER}; border-radius:12px; padding:12px 14px; margin-top:8px;}}
.pk-plan .row {{display:grid; grid-template-columns:96px 1fr; gap:8px; padding:5px 0; border-bottom:1px dashed #1E2433; font-size:13px;}}
.pk-plan .row:last-child {{border-bottom:none;}} .pk-plan .k {{color:{MUTED}; font-weight:700;}}
.pk-banner {{padding:10px 14px; border-radius:10px; font-size:13px; font-weight:700; margin:6px 0 8px 0; line-height:1.5;}}
.pk-banner.warn {{background:#211a10; border:1px solid #5a4220; color:{WARN};}}
.pk-banner.info {{background:#111b28; border:1px solid #24405e; color:#90CAF9;}}
@media (max-width:640px) {{ .pk-nums {{grid-template-columns:repeat(3, minmax(0,1fr));}} .pk-plan .row {{grid-template-columns:78px 1fr;}} }}
</style>
"""

PICK_MARKETS = {"kr": "한국", "us": "미국", "crypto": "코인"}
PLAN_COLORS = {"entry": "#00E676", "stop": "#FF1744", "t1": "#FFB74D", "t2": "#FF9100"}


def _status_badge(p: dict) -> str:
    s = p.get("status", "void")
    out = f"<span class='pk-st {s}'>{esc(DT.STATUS_KO.get(s, s))}</span>"
    if p.get("side") == "short":
        out += " <span class='pk-st short'>매도/숏 관점</span>"
    return out


def _grade_color(sc) -> str:
    return "#FF1744" if sc >= 80 else GOOD if sc >= 65 else "#FFD54F" if sc >= 50 else MUTED


def _cur(mk: str) -> str:
    return "KRW" if mk == "kr" else "USD"


SURE_BADGE = "<span class='pk-st go'>✅ 확실</span> "


def pick_card(p: dict, rank: int, selected: bool) -> str:
    mk = p["market"]
    cur = _cur(mk)
    rp = p.get("risk_pct")
    stop_pct = f"-{rp:.1f}%" if p.get("side") == "long" else f"+{rp:.1f}%"
    rv = p.get("rvol")
    nums = (f"<div><span>진입</span>{px(p['entry'], cur)}</div><div><span>손절 {stop_pct}</span>{px(p['stop'], cur)}</div>"
            + ((f"<div><span>매도</span>VWAP 아래로 내려가면</div><div><span>목표가</span>없음 (신호로 매도)</div>"
                f"<div><span>그 밖에</span>{'장 마감에 정리' if mk != 'crypto' else '최대 48시간'}</div>") if p.get("exit") else
               (f"<div><span>목표 {'+' if p.get('side') == 'long' else '-'}{abs(p['t1'] / p['entry'] - 1) * 100:.1f}% (전량)</span>{px(p['t1'], cur)}</div>"
                f"<div><span>최대 보유</span>{DT.hold_short(mk, p.get('hold'))}</div>"
                f"<div><span>손익비 (비용 뺀)</span>1 : {_nrr(p):.2f}</div>")))
    why = " · ".join(esc(x) for x in (p.get("reasons") or [])[:3])
    chg = p.get("chg")
    return (f"<div class='pk-card{' sel' if selected else ''}'><div class='pk-top'><span class='rk'>{rank}</span>"
            f"<span class='nm'>{esc(p['name'])}</span><span class='tk'>{esc(p['ticker'])} · {px(p['price'], cur)} "
            f"<b style='color:{col(chg)}'>{pct(chg)}</b>{f' · RVOL {rv:.1f}×' if _ok(rv) else ''}</span>"
            f"<span class='sc' style='color:{_grade_color(p['score'])}'>{p['grade']} {p['score']}</span></div>"
            f"{_why_html(p)}"
            f"<div class='pk-setup'>{SURE_BADGE if p.get('sure') else ''}{esc(p['setup'])} {_status_badge(p)}</div>"
            f"<div class='pk-nums'>{nums}</div><div class='pk-cond'>▶ {esc(p['cond'])}</div>"
            f"<div class='pk-why'>{why}</div>{_bt_html(p)}</div>")


def _why_html(p: dict) -> str:
    w = p.get("why")
    return f"<div class='pk-now'>왜 지금? <b>{esc(w)}</b></div>" if w else ""


def _bt_html(p: dict) -> str:
    """과거 재현 성적 한 줄 (data/dt_backtest.json)."""
    b = p.get("bt") or DT.bt_line(p.get("market", ""), p.get("setup"))
    if not b:
        return "<div class='pk-bt'>📊 이 셋업 과거 재현 데이터 없음</div>"
    c = WARN if b.get("flag") else (GOOD if (b.get("avg_r") or 0) > 0 else MUTED)
    warn = " · ⚠️ 과거 성과 부진 — 참고만" if b.get("flag") else ""
    return f"<div class='pk-bt' style='color:{c}'>📊 {esc(b['text'])}{warn}</div>"


def plan_box(p: dict) -> str:
    mk = p["market"]
    cur = _cur(mk)
    long = p.get("side") == "long"
    r = p.get("risk") or 0
    rows = [
        ("셋업", f"<b>{esc(p['setup'])}</b> {_status_badge(p)}"),
        ("매수 시점" if long else "숏 진입 시점", esc(p["cond"])),
        ("진입가", f"<b style='color:{PLAN_COLORS['entry']}'>{px(p['entry'], cur)}</b>"),
        ("손절", f"<b style='color:{PLAN_COLORS['stop']}'>{px(p['stop'], cur)}</b> ({'-' if long else '+'}{p['risk_pct']:.2f}%, 1R = {px(r, cur)}) — "
                f"{'이 가격 아래로 1분봉 마감하면 즉시 전량 정리' if long else '이 가격 위로 1분봉 마감하면 즉시 정리'}"),
        ("매도", f"<b style='color:{PLAN_COLORS['t1']}'>매도 신호</b> — {esc(DT.SIG_TEXT)}") if p.get("exit") else
        ("목표가", f"<b style='color:{PLAN_COLORS['t1']}'>{px(p['t1'], cur)}</b> — 닿으면 <b>전량</b> 매도"),
        ("청산", esc(p.get("trail", ""))),
        ("보유 시간", esc(p.get("time_stop", ""))),
        ("손익비(비용 뺀) · 점수" if not p.get("exit") else "점수", ("" if p.get("exit") else f"1 : {_nrr(p):.2f} · ") + f"<b style='color:{_grade_color(p['score'])}'>{p['grade']} {p['score']}점</b>"),
        ("근거", "<br>".join("• " + esc(x) for x in p.get("reasons") or [])),
    ]
    if p.get("fails"):
        rows.append(("주의", "<span style='color:%s'>%s</span>" % (WARN, " · ".join(esc(x) for x in p["fails"]))))
    if p.get("others"):
        rows.append(("다른 셋업", " · ".join(f"{esc(o['setup'])} ({DT.STATUS_KO[o['status']][:1]} {o['score']})" for o in p["others"])))
    return "<div class='pk-plan'>" + "".join(f"<div class='row'><span class='k'>{k}</span><span>{v}</span></div>" for k, v in rows) + "</div>"


def _pick_chart(p: dict | None, ticker: str, mk: str):
    info = DT.resolve(ticker)
    r, _ = DT.gather({"b": (DT.bars, info["ticker"]), "d": (DT.daily, info["ticker"]), "q": (DT.quote, info["ticker"])}, 5)
    q = r.get("q") or {}
    b = DT.merge_live(r.get("b") or {}, q, info["market"])
    lv = DT.compute_levels(b, r.get("d"), q, 15, info["market"])
    extra = []
    if p and "entry" in p:
        extra = [{"p": p["entry"], "n": "ENTRY", "c": PLAN_COLORS["entry"], "s": 0, "w": 2},
                 {"p": p["stop"], "n": "STOP", "c": PLAN_COLORS["stop"], "s": 0, "w": 2},
                 {"p": p["t1"], "n": "TARGET", "c": PLAN_COLORS["t1"], "s": 2, "w": 2}]
        extra = [x for x in extra if x["p"] is not None]
    iv = st.segmented_control("봉", ["1m", "3m", "5m"], default="1m", key="dt_pk_iv", label_visibility="collapsed") or "1m"
    payload = chart_payload(b, lv, iv, {"vwap", "bands", "or", "prev"}, q.get("name") or (p or {}).get("name") or ticker,
                            info["market"], 420, extra)
    if payload:
        _chart(key="dt_pick_chart", data=payload)
        st.caption(f"{b.get('source', '')} · 초록 ENTRY · 빨강 STOP · 주황 TARGET(목표) · 노랑 VWAP±σ · 청록 OR 박스 · 회색 전일 고/저/종")
    else:
        st.markdown("<div class='dt-note'>차트 데이터가 없습니다.</div>", unsafe_allow_html=True)


def _hm_txt(m: int | None) -> str:
    return "" if m is None else f"{m // 60}:{m % 60:02d}"


def _time_machine(p: dict):
    """⏳ 타임머신 — 이 계획으로 지금 들어가면, 최근 60일 같은 시각의 흐름으로 남은 시간을 1만 번 재현."""
    from .. import timemachine as TM
    st.markdown("<div class='dt-sec'>⏳ 타임머신 <span class='src'>들어가기 전에 오늘 남은 시간을 1만 번 미리 돌려 보기</span></div>",
                unsafe_allow_html=True)
    if p.get("side") != "long":
        st.caption("매수(롱) 계획만 재현할 수 있어요.")
        return
    key = f"tm|{p['ticker']}|{p['entry']}|{p['stop']}|{p.get('t1')}|{p.get('hold')}"
    res = st.session_state.get(key)
    if res is None:
        if not st.button(":material/history: 1만 번 재현해 보기", key=f"tm_go_{p['market']}", width="stretch",
                         help="최근 60거래일의 같은 시각 5분봉을 무작위로 이어 붙여 목표·손절에 먼저 닿는 확률을 셉니다 (몇 초 걸려요)"):
            st.caption("이 종목의 최근 60일 5분봉으로 '오늘 남은 시간'을 1만 번 다시 돌려, 목표가와 손절가 중 어디에 먼저 닿는지 셉니다.")
            return
        with st.spinner("1만 번 재현하는 중…"):
            try:
                res = TM.run(p)
            except Exception as e:  # noqa: BLE001
                res = {"err": f"재현하지 못했어요 ({type(e).__name__})."}
        if not res.get("err"):
            res.pop("hist", None)
        st.session_state[key] = res
    if res.get("err"):
        st.markdown(f"<div class='dt-note'>{esc(res['err'])}</div>", unsafe_allow_html=True)
        return
    cur = _cur(p["market"])
    tone = {"good": GOOD, "bad": "#FF5252", "flat": WARN}[res["tone"]]
    if res.get("end_min") is None:
        span = DT.hold_short(p["market"], res["minutes"])
    else:
        to_close = int(p.get("hold") or 0) >= 390 or res["end_min"] >= (900 if p["market"] == "kr" else 955)
        span = f"{_hm_txt(res['start_min'])}~{'장 마감' if to_close else _hm_txt(res['end_min'])}"
    cards = []
    if res.get("target"):
        cards.append(card("목표 먼저", f"{res['p_target']:.0%}", f"{px(res['target'], cur)} 도달", GOOD))
    cards.append(card("손절 먼저", f"{res['p_stop']:.0%}", f"{px(res['stop'], cur)} 도달", "#FF5252"))
    cards.append(card("시간 끝까지 안 닿음", f"{res['p_open']:.0%}", f"{span} 끝나면 그때 가격으로 정리", MUTED))
    cards.append(card("비용 뺀 평균", f"{res['avg_ret']:+.2f}%", f"이익으로 끝난 비율 {res['win']:.0%} · 비용 {res['cost']:.2f}%",
                      GOOD if res["avg_ret"] > 0 else "#FF5252"))
    st.markdown("<div class='dt-grid'>" + "".join(cards) + "</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='dt-note' style='color:{tone};font-weight:700'>{esc(res['verdict'])}</div>", unsafe_allow_html=True)
    if res.get("regime"):
        st.markdown(f"<div class='dt-note' style='color:#FFB74D'>{esc(res['regime'])}</div>", unsafe_allow_html=True)
    lines = []
    if res["p_open"] >= 0.2 or not res.get("target"):
        lines.append(f"끝났을 때 가격: 가운데 {px(res['q50'], cur)} · 90%가 {px(res['q05'], cur)} ~ {px(res['q95'], cur)} 사이")
    try:
        from .. import dt_long as L
        n_, avg_ = L.ticker_record(p["market"], p["ticker"])
        if n_:
            lines.append(f"이 종목 실제 기록 (과거 재현 ✅ 거래 {n_}번): 평균 {avg_:+.2f}R")
    except Exception:  # noqa: BLE001
        pass
    if res.get("note"):
        lines.append(res["note"])
    lines.append(f"{res['source']} 중 하루를 다 채운 {res['days']}일 · 같은 시각(±10분) 봉을 무작위로 이어 붙임 · 씨앗 {res['seed']} (다시 눌러도 같은 숫자)")
    lines.append("예측이 아니라 '최근 60일이 오늘도 되풀이된다면' 의 확률이에요. 실적 발표·큰 뉴스가 있는 날은 맞지 않을 수 있어요.")
    st.caption("  \n".join(lines))


def _news_flags(p: dict):
    """📰 호재·악재 — 최근 3일 그 종목 뉴스 제목 + 실적 발표 임박 경고."""
    from .. import newsflag as NFL
    tk = p["ticker"]
    r, _ = DT.gather({"h": (NFL.headlines, tk, p.get("name")), "e": (NFL.earnings_soon, tk)}, 5)
    items, earn = r.get("h") or [], r.get("e")
    st.markdown("<div class='dt-sec'>📰 호재 · 악재 <span class='src'>최근 3일 이 종목 뉴스 제목</span></div>", unsafe_allow_html=True)
    if earn:
        d = int(earn["days"])
        st.markdown(f"<div class='dt-note' style='color:{WARN};font-weight:700'>⚠️ 실적 발표 {'오늘' if d == 0 else f'{d}일 뒤'} "
                    f"({esc(earn['date'])}) — 발표 전후엔 가격이 크게 튀어 손절가를 건너뛸 수 있어요. 단타는 발표 전에 정리하세요.</div>",
                    unsafe_allow_html=True)
    if not items:
        st.caption("최근 3일 동안 이 종목 이름이 들어간 뉴스가 없어요. 큰 호재·악재 없이 움직이는 중일 수 있어요.")
        return
    ko = {}
    en = [x["title"] for x in items if not any("가" <= ch <= "힣" for ch in x["title"])]
    if en:
        try:
            from .. import news_feed as NF
            NF._batch_ko(en, workers=3)  # noqa: SLF001
            ko = {t: NF._cache_get(NF._WS.sub(" ", t).strip()) for t in en}  # noqa: SLF001
        except Exception:  # noqa: BLE001
            ko = {}
    chip = {"호재": ("#00E676", "호재"), "악재": ("#FF5252", "악재"), "": (MUTED, "중립")}
    rows = []
    for x in items:
        c, lab = chip[x["tag"]]
        t = ko.get(x["title"]) or x["title"]
        when = x["time"].strftime("%m/%d %H:%M") if x.get("time") else ""
        link = f"<a href='{esc(x['url'])}' target='_blank' style='color:{TEXT};text-decoration:none'>{esc(t)}</a>" if x.get("url") else esc(t)
        rows.append(f"<div style='display:flex;gap:8px;align-items:flex-start;padding:5px 0;border-bottom:1px solid {BORDER}'>"
                    f"<span style='flex:0 0 auto;font-size:11px;font-weight:800;color:{c};border:1px solid {c};border-radius:6px;padding:1px 5px'>{lab}</span>"
                    f"<span style='font-size:13px;line-height:1.4'>{link}<br><span style='color:{MUTED};font-size:11px'>{esc(x.get('source') or '')} · {when}</span></span></div>")
    st.markdown("<div class='dt-card'>" + "".join(rows) + "</div>", unsafe_allow_html=True)
    n_up, n_dn = sum(x["tag"] == "호재" for x in items), sum(x["tag"] == "악재" for x in items)
    st.caption(f"호재 {n_up} · 악재 {n_dn} — 제목 단어로만 고른 표시라 틀릴 수 있어요. 악재가 보이면 계획보다 작게, 또는 쉬어 가세요.")


def _size_calc(p: dict):
    """얼마나 살까 — 공용 계산기 (총 투자금은 기기별 저장, 기본 위험 % 는 시장 신호등)."""
    from .. import signals as SG
    from .. import sizer as SZ
    mk = p["market"]
    try:
        lc = (SG.light(mk) or {}).get("code")
    except Exception:  # noqa: BLE001
        lc = None
    st.markdown("<div class='dt-sec'>🧮 얼마나 살까?</div>", unsafe_allow_html=True)
    SZ.render(p["entry"], p["stop"], p.get("t1"), p.get("ticker", ""), mk, key=f"dt_sz_{mk}", light_color=lc, editable=False)
    st.caption(("매도 신호(VWAP 아래)가 나오면 전량 매도 · 손절가에 닿으면 전량 손절." if p.get("exit") else "목표가에 닿으면 전량 매도 · 손절가에 닿으면 전량 손절.")
               + " 손절폭이 넓은 대신 수량이 줄어듭니다.")


# ---------------------------------------------------------------------------
# 🔔 감시 종목 알림 (사용자별 userstore "dt_watch")
# ---------------------------------------------------------------------------

def _watch_load() -> list[dict]:
    try:
        v = US.get("dt_watch", []) or []
        return [x for x in v if isinstance(x, dict) and x.get("ticker")]
    except Exception:  # noqa: BLE001
        return []


def _watch_save(items: list[dict]) -> bool:
    try:
        return bool(US.put("dt_watch", items))
    except Exception:  # noqa: BLE001
        return False


def _is_watched(ticker: str) -> bool:
    return any(x.get("ticker") == ticker for x in _watch_load())


def _watch_cb(p: dict, key: str):
    on = bool(st.session_state.get(key))
    items = [x for x in _watch_load() if x.get("ticker") != p["ticker"]]
    if on:
        items.insert(0, DT.new_watch(p))
        st.toast(f"🔔 {p.get('name') or p['ticker']} 감시 시작 — ENTRY {px(p['entry'], _cur(p['market']))} · "
                 f"{'매도 신호로 정리' if p.get('exit') else '목표 ' + px(p['t1'], _cur(p['market']))} · STOP {px(p['stop'], _cur(p['market']))}")
    else:
        st.toast(f"{p.get('name') or p['ticker']} 감시 해제")
    if not _watch_save(items[:30]):
        st.toast("감시 목록 저장 실패")


def watch_toggle(p: dict, key: str, label: str = "🔔 감시"):
    if "entry" not in p:
        return
    st.session_state[key] = _is_watched(p["ticker"])
    st.toggle(label, key=key, on_change=_watch_cb, args=(p, key), help="ENTRY·목표 도달, STOP 이탈 시 앱 알림 (+휴대폰 알림 연결 시 휴대폰으로)")


def _remove_watch(ticker: str):
    _watch_save([x for x in _watch_load() if x.get("ticker") != ticker])


# 알림 켜기/끄기 — 상태는 이 기기(브라우저)의 localStorage "bf_notify_on" ("1"/"0")에 저장.
# 설치형 앱(docs/index.html 껍데기 안)에서는 사이트가 직접 알림을 띄우지 않고 껍데기에 넘겨서, 껍데기가 앱 이름으로 알림을 띄운다
# (사이트가 직접 띄우면 삼성 인터넷 등 브라우저 이름으로 뜬다).
_NOTIFY_JS = """<script>
(function () {
  const ev = __EV__;
  function topWin() {               // 접근 가능한 가장 위 같은 출처 창
    let w = window;
    try { while (w.parent && w.parent !== w) { void w.parent.document; w = w.parent; } } catch (e) {}
    return w;
  }
  const tw = topWin();
  let on = null;
  try { on = tw.localStorage.getItem("bf_notify_on"); } catch (x) {}
  if (on === "0") return;                                   // 사용자가 알림을 끔
  const inApp = (function () { try { return window.top !== tw; } catch (x) { return true; } })();   // 앱 껍데기 안
  ev.forEach((e) => {
    try { window.top.postMessage({type: "ls-notify", title: e.title, body: e.body, tag: e.tag}, "*"); } catch (x) {}
    if (inApp) return;                                      // 앱 안: 껍데기가 앱 알림으로 띄움
    try {
      const N = tw.Notification;
      if (on === "1" && N && N.permission === "granted") new N(e.title, {body: e.body, tag: e.tag});
    } catch (x) {}
  });
  try {
    const AC = tw.AudioContext || tw.webkitAudioContext || window.AudioContext;
    const ac = tw.__bfAC || (tw.__bfAC = new AC()); if (ac.state === "suspended") ac.resume();
    const beep = (t0, f) => { const o = ac.createOscillator(), g = ac.createGain(); o.type = "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, ac.currentTime + t0); g.gain.exponentialRampToValueAtTime(0.25, ac.currentTime + t0 + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, ac.currentTime + t0 + 0.22); o.connect(g); g.connect(ac.destination);
      o.start(ac.currentTime + t0); o.stop(ac.currentTime + t0 + 0.25); };
    beep(0, __HZ__); beep(0.28, __HZ__ * 1.25); beep(0.56, __HZ__ * 1.5);
  } catch (x) {}
  try { (tw.navigator || navigator).vibrate && (tw.navigator || navigator).vibrate([200, 100, 200]); } catch (x) {}
})();
</script><!-- __NONCE__ -->"""

_PERM_HTML = """<div style="font-family:'Pretendard Variable',Pretendard,-apple-system,'Segoe UI',sans-serif">
<button id="b" style="width:100%;height:36px;border-radius:9px;font-weight:800;font-size:13px;cursor:pointer"></button>
<div id="m" style="font-size:11px;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"></div></div>
<script>
const b = document.getElementById("b"), m = document.getElementById("m");
function topWin() { let w = window; try { while (w.parent && w.parent !== w) { void w.parent.document; w = w.parent; } } catch (e) {} return w; }
const tw = topWin();
const inApp = (function () { try { return window.top !== tw; } catch (e) { return true; } })();
const N = tw.Notification;
if (!tw.__bfACinit) { tw.__bfACinit = true;        // 휴대폰은 터치 없이 소리를 못 내므로, 첫 터치 때 소리 장치를 열어 둔다
  const unlock = () => { try { const AC = tw.AudioContext || tw.webkitAudioContext; const ac = tw.__bfAC || (tw.__bfAC = new AC());
    if (ac.state === "suspended") ac.resume(); const o = ac.createOscillator(), g = ac.createGain(); g.gain.value = 0; o.connect(g); g.connect(ac.destination); o.start(); o.stop(ac.currentTime + 0.01); } catch (e) {} };
  ["pointerdown", "touchend", "keydown"].forEach(t => tw.document.addEventListener(t, unlock, {capture: true, passive: true})); }
const get = () => { try { return tw.localStorage.getItem("bf_notify_on"); } catch (e) { return null; } };
const put = v => { try { tw.localStorage.setItem("bf_notify_on", v); } catch (e) {} };
// 처음: 브라우저에서 이미 허용해 둔 사람은 켜짐으로 시작
if (get() === null && !inApp && N && N.permission === "granted") put("1");
function draw(note) {
  const on = get() === "1";
  b.textContent = on ? "🔕 알림 끄기" : "🔔 알림 켜기";
  b.style.border = on ? "1px solid #3A3F4E" : "1px solid #2962FF";
  b.style.background = on ? "#1A1E29" : "#2962FF";
  b.style.color = on ? "#C6CAD6" : "#fff";
  m.style.color = on ? "#00E676" : "#8B90A0";
  m.textContent = note || (on ? "● 알림 켜짐" : "○ 알림 꺼짐");
}
window.addEventListener("message", e => {                    // 앱 껍데기의 답: 시스템 알림 허용 여부
  const d = e.data || {};
  if (d.type !== "ls-notify-state") return;
  if (get() === "1") draw(d.granted ? "● 알림 켜짐 (앱 알림)" : "⚠ 휴대폰 설정에서 Lucid-sigma 알림을 허용해 주세요");
});
b.onclick = async () => {
  if (get() === "1") { put("0"); try { window.top.postMessage({type: "ls-notify-toggle", on: false}, "*"); } catch (e) {} draw(); return; }
  put("1"); draw();
  if (inApp) { try { window.top.postMessage({type: "ls-notify-toggle", on: true}, "*"); } catch (e) {} return; }
  try {
    if (N && N.permission !== "granted") {
      const r = await N.requestPermission();
      if (r !== "granted") draw("⚠ 브라우저 알림이 차단됨 — 화면 안 알림·소리만");
    }
  } catch (e) {}
};
draw();
if (inApp && get() === "1") { try { window.top.postMessage({type: "ls-notify-query"}, "*"); } catch (e) {} }
</script>"""


def _notify_html(events: list[dict]) -> str:
    import json as _json
    import uuid as _uuid
    ev = [{"title": f"단타 알림 · {e.get('name') or e['ticker']}", "body": e["text"].split("\n", 1)[-1].replace("\n", " · ")
           if "\n" in e["text"] else e["text"], "tag": e["tag"]} for e in events]
    for e, src in zip(ev, events):
        e["title"] = f"🔔 {src.get('name') or src['ticker']} — {src['label']}"
    hz = 440 if any(e["level"] == "stop" for e in events) else 880
    return (_NOTIFY_JS.replace("__EV__", _json.dumps(ev, ensure_ascii=False)).replace("__HZ__", str(hz))
            .replace("__NONCE__", _uuid.uuid4().hex))


def _phone(events: list[dict]):
    try:
        cfg = US.get("settings", {}) or {}
    except Exception:  # noqa: BLE001
        cfg = {}
    from .. import alerts as _AL
    if not _AL.has_push(cfg) or not events:
        return
    text = "\n\n".join(e["text"] for e in events)

    def run():
        try:
            from .. import alerts as AL
            AL.push(cfg, text)
        except Exception:  # noqa: BLE001
            pass
    import threading as _th
    _th.Thread(target=run, daemon=True).start()


def deliver(events: list[dict]):
    """앱 알림: 토스트 + (래퍼 앱 postMessage / 브라우저 Notification / 소리 / 진동) + 휴대폰(ntfy). 이벤트마다 한 번만 호출된다."""
    if not events:
        return
    for e in events:
        st.toast(e["text"].replace("\n", " · "), icon="🔔" if e["level"] != "stop" else "⛔")
    import streamlit.components.v1 as components
    components.html(_notify_html(events), height=0)
    _phone(events)
    log = st.session_state.setdefault("dt_alert_log", [])
    log[:0] = events
    del log[20:]


def watch_body(paused: bool, every: int | None):
    items = _watch_load()
    head = st.columns([3, 1.1])
    head[0].markdown(f"<div class='dt-sec' style='margin-top:4px'>🔔 내 감시 종목 <span class='src'>{len(items)}개</span></div>",
                     unsafe_allow_html=True)
    with head[1]:
        import streamlit.components.v1 as components
        components.html(_PERM_HTML, height=58)
    if not items:
        st.markdown("<div class='dt-note'>카드의 <b>🔔 감시</b>를 켜면 진입 · 목표 · 손절 때 알려 드려요.</div>", unsafe_allow_html=True)
        return
    prices = DT.watch_prices([x["ticker"] for x in items], 3.0)
    items, events = DT.check_watch(items, prices)
    if events:
        _watch_save(items)
        deliver(events)
    rows = []
    for x in items:
        mk = x.get("market", "")
        cur = _cur(mk)
        p = (prices.get(x["ticker"]) or {}).get("price")

        def dist(lv):
            v = x.get(lv)
            return f"{(v / p - 1) * 100:+.2f}%" if (p and v) else "-"
        fired = {f.get("level") for f in x.get("fired") or []}
        lv_html = " · ".join(
            f"<span style='color:{PLAN_COLORS[lv]}{';text-decoration:line-through;opacity:.6' if lv in fired else ''}'>"
            f"{lab} {px(x.get(lv), cur)} ({dist(lv)})</span>"
            for lv, lab in (("entry", "ENTRY"), ("t1", "목표"), ("t2", "T2"), ("stop", "STOP")) if not (lv == "t2" and x.get("t2") == x.get("t1")) and not (lv in ("t1", "t2") and x.get("t1") is None))
        rows.append((x, f"<div class='pk-card'><div class='pk-top'><span class='nm'>{esc(x.get('name') or x['ticker'])}</span>"
                        f"<span class='tk'>{esc(x['ticker'])} · {esc(x.get('setup', ''))}{' · 숏' if x.get('side') == 'short' else ''}</span>"
                        f"<span class='sc' style='color:{TEXT}'>{px(p, cur) if p else '시세 대기'}</span></div>"
                        f"<div class='pk-setup'>{esc(DT.watch_state(x, p))}</div><div class='pk-why' style='font-size:12px'>{lv_html}</div></div>"))
    cols = st.columns(2 if len(rows) > 1 else 1)
    for i, (x, h) in enumerate(rows):
        with cols[i % len(cols)]:
            st.markdown(h, unsafe_allow_html=True)
            if st.button("감시 해제", key=f"dt_wrm_{x['ticker']}", width="stretch"):
                _remove_watch(x["ticker"])
                st.rerun(scope="fragment")
    log = st.session_state.get("dt_alert_log") or []
    if log:
        with st.expander(f"최근 알림 {len(log)}건"):
            for e in log:
                st.markdown(f"- `{e['at'][11:]}` {esc(e['text']).replace(chr(10), ' · ')}")
    st.caption("알림은 이 화면이 열려 있는 동안 동작합니다 (휴대폰은 백그라운드에서 멈출 수 있음). 앱을 닫아도 받으려면 ⚙️ 설정에서 휴대폰 알림을 연결하세요.")


def _bt_market_banner(market: str, where: str = "picks"):
    """이 시장 전체 과거 재현 성적 — 기대값이 음수면 숨기지 않고 경고."""
    m = ((DT.backtest_stats().get("markets") or {}).get(market) or {})
    a = ((m.get("overall") or {}).get("all") or {})
    if not a.get("n"):
        return
    o = ((m.get("overall") or {}).get("oos") or {})
    neg = (a.get("avg_r") or 0) < 0
    txt = (f"📊 이 시장 추천 규칙의 과거 {m.get('n_days')}거래일 재현: {a['n']}회 · 승률 {a['win'] * 100:.0f}% · 평균 {a['avg_r']:+.2f}R"
           f" (검증 구간 {o.get('avg_r', 0):+.2f}R)")
    txt += (" — 비용 차감 후 기대값이 음수입니다. 신호는 학습·관찰용으로만 쓰고 실전 비중은 최소화하세요."
            if neg else " — 표본이 작아 확정적이지 않습니다.")
    st.markdown(f"<div class='pk-banner {'warn' if neg else 'info'}'>{esc(txt)} <span style='font-weight:500'>"
                f"자세히: 「성과 분석」 탭</span></div>", unsafe_allow_html=True)


def _is_mobile() -> bool:
    try:
        ua = st.context.headers.get("User-Agent") or ""
    except Exception:
        return False
    return any(k in ua for k in ("Mobi", "Android", "iPhone", "iPad"))


def _pick_detail(sel: str, picks: list, r: dict, mf: dict, market: str):
    """선택한 추천 종목의 차트 · 매매 계획 · 감시 · 수량 계산."""
    p = next((x for x in picks + (r.get("void") or []) if x["ticker"] == sel), None)
    if p is None:
        p = DT.pick_for(sel, mf)
    name = (p or {}).get("name") or sel
    st.markdown(f"<div class='dt-sec' id='dt-pick-detail' style='scroll-margin-top:64px'>📈 {esc(name)} "
                f"<span class='src'>{esc(sel)} · 매매 계획 선이 그려진 장중 차트</span></div>", unsafe_allow_html=True)
    ts = st.session_state.pop("_dt_scroll", None)
    if ts and _is_mobile():
        with UI._hidden("dt_scroll"):  # noqa: SLF001
            _scroll(key="dt_scroll", data={"id": "dt-pick-detail", "ts": ts})
    ok_plan = p and "entry" in p
    _pick_chart(p if ok_plan else None, sel, market)
    if ok_plan:
        watch_toggle(p, f"dt_wp_{market}", label="🔔 이 계획 감시 (ENTRY·목표·STOP 알림)")
        st.markdown(plan_box(p), unsafe_allow_html=True)
        _time_machine(p)
        _news_flags(p)
        _size_calc(p)
    else:
        st.markdown(f"<div class='dt-note'>이 종목은 지금 유효한 단타 셋업이 없습니다 ({esc((p or {}).get('skip', '계산 불가'))}). "
                    "차트로 흐름만 참고하세요.</div>", unsafe_allow_html=True)


def _new_pick_alert(market: str, picks: list[dict]):
    """✅ 확실 추천에 새 종목이 뜨면 알림 (소리 · 진동 · 앱/브라우저 알림 · 휴대폰). 화면을 처음 열 때 이미 있던 종목은 알리지 않음."""
    key = f"dt_seen_{market}"
    now = {p["ticker"] for p in picks}
    seen = st.session_state.get(key)
    st.session_state[key] = (seen or set()) | now
    if seen is None:
        return
    new = [p for p in picks if p["ticker"] not in seen]
    if not new:
        return
    ev = []
    for p in new[:3]:
        cur = _cur(p["market"])
        ev.append({"ticker": p["ticker"], "name": p.get("name") or p["ticker"], "label": "새 단타 종목", "level": "entry",
                   "tag": f"dtnew|{p['ticker']}|{datetime.now():%Y%m%d}",
                   "text": f"🎯 새 단타 종목 · {p.get('name') or p['ticker']}\n진입 {px(p.get('entry'), cur)} · {'매도 신호로 정리' if p.get('exit') else '목표 ' + px(p.get('t1'), cur)} · 손절 {px(p.get('stop'), cur)}"})
    deliver(ev)


def picks_body(market: str, paused: bool, every: int | None):
    # 전체 스캔(후보 22개 분봉 재평가)은 20초 이상 간격, 그 사이 빠른 갱신(5초)은 현재가로 상태만 갱신
    ck = f"dt_pk_res_{market}"
    cache = st.session_state.get(ck)
    full_every = max(20, int(every or 20))
    fast = False
    if cache is None or (datetime.now(timezone.utc) - cache["t"]).total_seconds() >= full_every - 0.5:
        from .. import swr as SWR
        # 서버 공용 캐시: 다른 사람이(또는 미리 계산해 둔) 결과를 바로 보여 주고, 새 계산은 뒤에서
        if SWR.age(f"picks|{market}") is None:
            with st.spinner("후보 종목의 오늘 분봉을 모아 셋업을 계산하는 중… (서버에서 처음 1회 3~8초)"):
                r = SWR.get(f"picks|{market}", lambda: DT.day_picks(market), full_every, 900)
        else:
            r = SWR.get(f"picks|{market}", lambda: DT.day_picks(market), full_every, 900)
        if r:
            st.session_state[ck] = {"t": datetime.now(timezone.utc), "r": r}
    else:
        r, fast = cache["r"], True
    if r and fast:
        top = (r.get("picks") or [])[:8]
        pr = DT.watch_prices([p["ticker"] for p in top], 2.5)
        upd = [DT.restatus(p, (pr.get(p["ticker"]) or {}).get("price")) for p in top]
        r = {**r, "picks": upd + (r.get("picks") or [])[8:]}
    if not r:
        st.warning("추천 계산에 실패했습니다 — 잠시 후 자동으로 다시 시도합니다.")
        return
    win, mf = r.get("window") or {}, r.get("mf") or {}
    picks = r.get("picks") or []
    st.markdown(f"<div style='display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px'>{live_badge(paused, every)}"
                f"<span style='font-size:12px;color:{MUTED}'>{r.get('n_scanned', 0)}개 중 {r.get('n_eval', 0)}개 정밀 분석</span></div>",
                unsafe_allow_html=True)
    if win.get("text"):
        st.markdown(f"<div class='pk-banner warn'>⏸ {esc(win['text'])}</div>", unsafe_allow_html=True)
    if r.get("delayed"):                                 # 데이터가 늦을 때만 경고 (평소 데이터 정보는 아래 '분석 정보'에)
        st.markdown(f"<div class='pk-banner warn'>{esc(r.get('delay_note'))}</div>", unsafe_allow_html=True)
    if mf:
        tip = " · ".join(f"{i['name']} VWAP {'위' if i['above'] else '아래'} {i['dist_pct']:+.2f}%" for i in mf.get("items", []))
        st.markdown(f"<div class='dt-chips'><span class='dt-chip' style='color:{TEXT}' title='{esc(tip)}'>🧭 {esc(mf.get('text', ''))}</span></div>",
                    unsafe_allow_html=True)

    rule = DT.SURE_RULE.get(market)
    show_all = False   # 확실 종목만 (검증 안 된 후보는 표시하지 않음)
    if market == "us":   # 🇺🇸 미국 = 🤖 ORB 자동매매 (옛 ✅ 조건은 비용 뺀 수익이 없어 중단 · 2026-12-13)
        _orb_banner()
        rule = None
    elif rule:
        rs = None
        try:   # 1년 ✅ 거래에 '내 실제 비용'을 다시 적용 (미국: 수수료 · SEC · 미끄러짐 · 환전 — ⚙️ 설정)
            from bottomfinder import dt_sim as _SIM
            rs = _SIM.rule_stats(market)
        except Exception:  # noqa: BLE001
            rs = None
        if rs:
            ac = TH.UP if rs["avg_pct"] > 0 else TH.DOWN
            thin = (" · <span style='color:#FFD54F'>비용을 빼면 남는 게 거의 없어요 — ⚙️ 설정에서 내 수수료를 확인하세요</span>"
                    if rs["avg_pct"] < 0.1 else "")
            st.markdown(f"<div class='pk-banner info'>✅ 확실 조건을 통과한 종목만 보여 드려요 · "
                        f"<b>{DT.long_period(market)} 승률 {rs['win'] * 100:.0f}%</b> · 거래당 <b style='color:{ac}'>{rs['avg_pct']:+.2f}%</b> "
                        f"({rs['n']}회 · {_cost_txt(market)}){thin}</div>", unsafe_allow_html=True)
        else:
            st.markdown(f"<div class='pk-banner info'>✅ 확실 조건을 통과한 종목만 보여 드려요 · "
                        f"<b>{DT.long_period(market)} 승률 {rule['win'] * 100:.0f}%</b> ({rule['n']}회, 수수료 포함)</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='pk-banner warn'>🇰🇷 한국은 과거 검증에서 <b>꾸준히 수익이 난 조건을 찾지 못해</b> ✅ 확실 추천을 내지 않습니다. "
                    "</div>", unsafe_allow_html=True)
    if not show_all:
        picks = [p for p in picks if p.get("sure")]
    _new_pick_alert(market, picks)

    sel_key = f"dt_pick_{market}"
    tickers = [p["ticker"] for p in picks]
    scan_sel = st.session_state.get(f"dt_scan_sel_{market}")   # 스캐너에서 두 번 눌러 고른 종목 (추천 목록에 없어도 유지)
    if st.session_state.get(sel_key) not in tickers and st.session_state.get(sel_key) != scan_sel:
        st.session_state[sel_key] = None
    if st.session_state.get(sel_key) is None and tickers:
        st.session_state[sel_key] = tickers[0]
    sel = st.session_state.get(sel_key)
    mobile = _is_mobile()   # 휴대폰: 한 줄로 쌓이므로 선택한 카드 바로 아래에 차트·계획을 펼친다
    if mobile:
        left, right = st.container(), None
    else:
        left, right = st.columns([1.05, 1])
    with left:
        nact = sum(p["status"] in ("go", "wait") for p in picks)
        st.markdown(f"<div class='dt-sec'>{'🏆 추천 순위' if show_all else '✅ 확실 추천'} <span class='src'>{len(picks)}개</span></div>",
                    unsafe_allow_html=True)
        if not picks and market == "us":
            st.markdown("<div class='dt-note'>🇺🇸 미국은 <b>자동매매 탭의 '갭 상승 이어가기'</b>를 모의투자로 지켜보는 중이에요 (위 ORB 신호는 11년 검증에서 손해라 참고용). "
                        "아래 <b>🔎 스캐너</b>에서 종목을 <b>두 번 누르면</b> 차트 · 매매 계획 · ⏳ 타임머신 · 뉴스를 볼 수 있어요.</div>",
                        unsafe_allow_html=True)
        elif not picks and not show_all:
            st.markdown("<div class='dt-note'>지금은 조건을 통과한 종목이 없어요. 나오면 여기에 자동으로 떠요.<br>"
                        "💡 그동안 아래 <b>🔎 스캐너</b>에서 종목을 <b>두 번 누르면</b> 그 종목의 차트 · 매매 계획 · "
                        "⏳ 1만 번 재현(타임머신) · 호재/악재 뉴스를 볼 수 있어요.</div>", unsafe_allow_html=True)
        elif not picks:
            sk = r.get("skipped") or {}
            reason = " · ".join(f"{k} {v}" for k, v in sk.items())
            st.markdown("<div class='dt-note'>지금 조건(RVOL·유동성·VWAP·손절폭·손익비)을 모두 통과한 셋업이 없습니다. "
                        "억지로 매매하지 않는 것도 프로의 규칙입니다. "
                        f"<br><span style='font-size:11px'>제외 사유: {esc(reason) or '-'}</span></div>", unsafe_allow_html=True)
        shown = [p["ticker"] for p in picks[:8]]
        if mobile and sel and sel not in shown:     # 스캐너에서 고른 종목 등 → 목록 맨 위에 펼친다
            _pick_detail(sel, picks, r, mf, market)
        for i, p in enumerate(picks[:8]):
            st.markdown(pick_card(p, i + 1, p["ticker"] == sel), unsafe_allow_html=True)
            b1, b2 = st.columns([2.3, 1])
            done = "✔ 선택됨 — 아래 차트·계획 참고" if mobile else "✔ 선택됨 — 오른쪽 차트·계획 참고"
            if b1.button(":material/trending_up: 차트 · 매매 계획 보기" if p["ticker"] != sel else done,
                         key=f"dt_pkbtn_{market}_{i}", width="stretch", disabled=p["ticker"] == sel):
                st.session_state[sel_key] = p["ticker"]
                st.session_state["_dt_scroll"] = datetime.now(timezone.utc).timestamp()
                st.session_state.pop(f"dt_scan_sel_{market}", None)
                st.rerun(scope="fragment")
            with b2:
                watch_toggle(p, f"dt_w_{market}_{i}")
            if mobile and p["ticker"] == sel:
                _pick_detail(sel, picks, r, mf, market)
        void = r.get("void") or []
        sk = r.get("skipped") or {}
        with st.expander("ℹ️ 분석 정보 · ✅ 조건 · 빠진 종목"):
                if rule:
                    st.markdown(f"**✅ 조건**: {esc(rule['text'])} · 1회 평균 {rule['avg_r']:+.2f}R. 과거 성적이 미래 수익을 보장하지 않습니다.")
                st.markdown(f"**데이터**: {esc(r.get('source', ''))} → 후보 {r.get('n_scanned', 0)}개 중 {r.get('n_eval', 0)}개 분봉 분석 "
                            f"({r.get('ms', 0) / 1000:.1f}초) · {esc(r.get('delay_note') or '')}")
                if mf and mf.get("items"):
                    st.markdown("**시장 방향**: " + " · ".join(f"{esc(i['name'])} VWAP {'위' if i['above'] else '아래'} {i['dist_pct']:+.2f}%"
                                                            for i in mf["items"]))
                if sk:
                    st.markdown("제외 사유 집계: " + " · ".join(f"**{esc(k)}** {v}" for k, v in sk.items()))
                for p in picks[8:]:
                    st.markdown(f"- **{esc(p['name'])}** {esc(p['setup'])} · {DT.STATUS_KO[p['status']]} · {p['score']}점")
                for p in void[:12]:
                    st.markdown(f"- ⚪ **{esc(p['name'])}** {esc(p['setup'])} — {esc(' · '.join(p.get('fails') or []))}")
    if right is not None:
        with right:
            if sel:
                _pick_detail(sel, picks, r, mf, market)

    st.markdown("<div class='dt-sec'>🔎 스캐너 <span class='src'>행 더블클릭 → 위 차트·계획으로 · ☆ 관심종목</span></div>",
                unsafe_allow_html=True)
    kinds = {"us": US_KINDS, "kr": KR_KINDS, "crypto": CR_KINDS}[market]
    c1, c2 = st.columns([3, 1.2])
    kind = c1.pills("종류", list(kinds), default=list(kinds)[0], key=f"dt_pk_kind_{market}", format_func=lambda k: kinds[k],
                    label_visibility="collapsed") or list(kinds)[0]
    st.session_state["_dt_tbl_pick"] = market
    try:
        if market == "us":
            _scan_us(kind)
        elif market == "kr":
            kr_mk = c2.segmented_control("구분", ["KOSPI", "KOSDAQ"], default="KOSPI", key="dt_pk_krmk", label_visibility="collapsed") or "KOSPI"
            _scan_kr(kind, kr_mk)
        else:
            _scan_crypto(kind)
    finally:
        st.session_state["_dt_tbl_pick"] = None


GUIDE = """
**이 화면이 하는 일** — 스캐너(거래대금·상승률·거래량 급증 상위)에서 후보를 고르고, 각 종목의 **오늘 1분봉**으로 프로 단타 트레이더들이
쓰는 셋업을 규칙대로 판정해 **진입가 · 손절 · 목표가**까지 계산합니다. 사람의 판단을 대신하지 않는 참고용 체크 도구입니다.

**상태 배지**
- 🟢 **지금 진입 가능** — 트리거가 방금 충족됐고 아직 진입가 근처. 진입가 부근에서만 매수.
- 🟡 **트리거 대기** — 조건(예: “5분봉이 OR 고가 위에서 마감”)이 충족되면 매수. 미리 사지 않습니다.
- 🔵 **진행 중 (추격 금지)** — 이미 많이 갔음. 눌림(진입가·VWAP 근처)이 올 때까지 기다립니다.
- ⚪ **무효** — 필터(RVOL·유동성·VWAP·손절폭·손익비) 미달.

**셋업 뜻**
- **ORB(시가범위 돌파)** — 장 시작 후 5/15분의 고가(OR 고가)를 거래량 실어 돌파. 손절은 OR 중간/저가.
- **VWAP 눌림 지지 / 재탈환** — 하루 평균 매수단가(VWAP) 위 상승 추세에서 VWAP 까지 내려왔다가 지지받고 다시 오를 때. VWAP 깨지면 손절.
- **갭앤고** — 3% 이상 갭 상승 후 프리마켓/시가 5분 고가 위를 지킬 때 추세 지속에 베팅.
- **고가 돌파 · 불플래그** — 당일 고가 아래에서 좁게 쉬다가(깃발) 고가를 돌파. 손절은 횡보 구간 저점.
- **레드투그린** — 마이너스로 시작해 전일 종가를 넘어 플러스로 전환하는 순간.
- **숏 관점** (미국·코인만) — 위의 반대. 한국 주식은 개인 공매도가 사실상 어려워 매수 셋업만 보여 줍니다.

**필터 (프로들이 거르는 기준)** — RVOL(평소 같은 시각 대비 거래량) 장 초반 2배·이후 1.5배 이상(코인 1.3배), 충분한 거래대금,
롱은 VWAP 위, VWAP 에서 2.5 ATR(5분) 이상 떨어진 과열은 추격 금지, 손절폭 4%(코인 3%) 이하, 손익비 1.5 이상,
장 시작 1~2분·마감 10분(한국 15:20 단일가)은 관망, 지수 ETF 가 VWAP 아래면(시장 역풍) 점수 감점.

**계획대로 매매하는 법**
1. 트리거 조건이 **실제로 충족된 뒤**에만 진입가 근처에서 매수. 조건 전 선취매 금지.
2. 수량 = (계좌 × 1%) ÷ (진입가 − 손절가). 손절에 걸려도 계좌의 1%만 잃게 — 아래 계산기 사용.
3. 진입과 동시에 손절 주문(또는 알림)을 걸고, 손절가에 오면 **망설이지 말고** 정리.
4. **목표가** 에 닿으면 **전량** 매도 (나눠 팔지 않음). 손절은 셋업 기준폭보다 넓게 잡아 잡음에 덜 털리게 함.
5. 시간 손절 없음 — 최대 보유 시간(일반 추천: 한국·미국 2시간 · 코인 30분)이 지나면 남은 물량 정리.
※ ✅ 확실 추천은 **손절은 넓게 · 하루 안에 정리**합니다 — 한국·미국은 장 마감까지(한국 눌림 지지는 최대 4시간), 코인은 최대 24시간.
목표 = 손절폭의 1/2(미국) · 1/3(코인) · 한국은 셋업마다 달라요 — 당일 고가 돌파는 1/4(작게), **VWAP 눌림 지지는 손절폭과 같게(크게)**.
한국 눌림 지지 ✅ 는 이기는 비율은 낮아도(약 53%) 한 번 이길 때 크게 벌어 수수료를 빼고도 남는 구조예요. **코인 ✅ 는 여러 코인이 동시에 급등할 때만** (지난 30분 안에 거래량이 평소 3배 이상 터진 코인이 3개 이상) — 혼자 튀는 코인은 과거에 손해였어요. 손절가는 반드시 지키세요.
6. 하루 손실 한도(예: 계좌의 3%)에 닿으면 그날은 종료.

**데이터 한계** — 한국·코인은 실시간, 미국은 Yahoo 분봉(지연 가능 — 화면 상단 배너에 측정값 표시)이라 미국 신호는 모니터링용입니다.
점수는 규칙 기반 참고치이며 수익을 보장하지 않습니다.

**믿어도 되나? → 「성과 분석」 탭** — 장중 🟢/🟡 추천은 모두 자동 기록되어 실제로 진입가·목표·손절 중 무엇이 먼저 나왔는지
판정됩니다. 카드 아래 "이 셋업 과거 N거래일 재현" 줄은 같은 규칙을 과거 1분봉에 돌린 결과이며, 기대값이 음수였던 셋업은 ⚠️ 표시와 함께 감점됩니다.
"""


def _auto_market(key: str) -> str:
    """시장 선택 기본값 = 지금 열린 시장 (한국 정규장 → 한국, 미국 프리·정규장 → 미국, 그 밖·주말 → 코인).
    사용자가 직접 바꾸지 않았다면 장이 열리고 닫힐 때 기본값도 따라 바뀐다."""
    dm = DT.default_pick_market()
    mk = f"_{key}_auto"
    prev = st.session_state.get(mk)
    if prev != dm:
        if st.session_state.get(key) in (None, prev):
            st.session_state[key] = dm
        st.session_state[mk] = dm
    elif st.session_state.get(key) is None:
        st.session_state[key] = dm
    return dm


def render_picks():
    st.markdown(_PK_CSS, unsafe_allow_html=True)
    c1, c3 = st.columns([3, 1], vertical_alignment="center")
    dm = _auto_market("dt_pk_mkt")
    market = c1.segmented_control("시장", list(PICK_MARKETS), key="dt_pk_mkt", format_func=lambda k: PICK_MARKETS[k],
                                  label_visibility="collapsed") or dm
    try:   # 새로 고침 간격은 ⚙️ 설정에서 (가족에게는 필요 없는 기술 설정이라 화면에서 뺌)
        every = int((US.get("settings", {}) or {}).get("dt_every", 5))
    except Exception:  # noqa: BLE001
        every = 5
    paused = c3.toggle(":material/pause: 일시정지", key="dt_pk_pause", help="추천 화면 갱신만 멈춥니다. 감시 종목 알림은 계속 확인합니다.")
    run = None if paused else int(every)
    run_w = int(every)                                  # 알림 확인은 일시정지와 무관하게 계속

    @st.fragment(run_every=run_w)
    def _watch():
        try:
            watch_body(False, run_w)
        except Exception as e:  # noqa: BLE001
            __import__("bottomfinder.errlog", fromlist=["note"]).note("감시 알림 오류", e)
            st.warning(f"감시 알림 오류: {e}")

    _watch()
    try:                                                # 성적표용 기록 결과 판정 (백그라운드, 60초 간격 제한)
        from .. import daytrade_track as TR
        TR.resolve_async()
        _health_banner(TR, market)
    except Exception:  # noqa: BLE001
        pass

    @st.fragment(run_every=run)
    def _picks():
        try:
            picks_body(market, paused, run)
        except Exception as e:  # noqa: BLE001
            __import__("bottomfinder.errlog", fromlist=["note"]).note("추천 구역 오류", e)
            st.warning(f"추천 구역 오류: {e}")

    _picks()
    with st.expander(":material/menu_book: 읽는 법 — 셋업 뜻 · 상태 배지 · 계획대로 매매하는 법", expanded=False):
        st.markdown(GUIDE)
    st.markdown("<div class='dt-disc'>⚠️ 투자 권유가 아닙니다 · 주문 전 손절가와 증권사 실시간 호가를 꼭 확인하세요.</div>", unsafe_allow_html=True)


def render_live(ticker: str):
    """종목 분석 화면의 「📡 실시간 시세」 탭 — 이 종목의 장중 시세·핵심 가격대·분봉 차트·주문 흐름 (N초마다 그 부분만 갱신)."""
    st.markdown(_CSS, unsafe_allow_html=True)
    paused = st.toggle(":material/pause: 자동 갱신 멈춤", key="dt_pause", help="켜 두면 5초마다 호가·체결·가격대를 새로 받습니다")
    run_live = None if paused else 5

    @st.fragment(run_every=run_live)
    def _live():
        try:
            live_body(ticker, paused, run_live or 5, compact=True)
        except Exception as e:  # noqa: BLE001
            __import__("bottomfinder.errlog", fromlist=["note"]).note("실시간 구역 오류", e)
            st.warning(f"실시간 구역 오류: {e}")

    _live()
    st.markdown("<div class='dt-disc'>⚠️ 무료 공개 데이터라 출처별로 지연·누락이 있을 수 있습니다 — 각 구역의 배지(실시간/지연/추정)와 체결 시각을 확인하세요. "
                "미국 주식 호가·체결 테이프, 한국 틱 단위 체결강도는 무료 출처가 없어 추정치로 대신합니다.</div>", unsafe_allow_html=True)


def render_internals():
    """매크로 화면의 「⏱️ 장중 선물·수급」 탭 — 매크로 화면에 이미 있는 VIX·달러·금리·지수·현물 수급은 빼고 장중 전용 지표만."""
    st.markdown(_CSS, unsafe_allow_html=True)
    sec("⏱️ 장중 선물 · 수급", "Yahoo(미국 지수 선물, 약 10분 지연) · 네이버(코스피200 선물·외국인 선물, 실시간/잠정)")
    paused = st.toggle(":material/pause: 일시정지", key="mi_pause")
    every = None if paused else 20

    @st.fragment(run_every=every)
    def _body():
        try:
            internals_body(paused, every or 20, macro_dupes=False)
        except Exception as e:  # noqa: BLE001
            __import__("bottomfinder.errlog", fromlist=["note"]).note("시장 지표 오류", e)
            st.warning(f"시장 지표 오류: {e}")

    _body()
    st.caption("VIX·VIX9D·달러인덱스·금리·코스피/코스닥 지수·투자자별 현물 순매수는 「🌡️ 매크로 · 심리」 탭에 있어 여기서는 뺐습니다.")


# ---------------------------------------------------------------------------
# 📊 단타 성적표 — 라이브 기록 결과 + 과거 재현
# ---------------------------------------------------------------------------

OUT_COLOR = {"T2": TH.UP, "T1": TH.UP_SOFT, "SIG": TH.UP_SOFT, "TIME": "#FFD54F", "STOP": TH.DOWN, "NOFILL": MUTED, "open": TH.INFO}


def _f_pct(v):
    return "-" if v is None else f"{v * 100:.0f}%"


def _f_r(v):
    return "-" if v is None else f"{v:+.2f}R"


def _r_col(v):
    return MUTED if v is None else TH.pnl(v)


def _stat_table(rows: list[tuple], split: bool = False) -> str:
    """rows: (라벨, all, is, oos, flag)"""
    head = ("<tr><th>구분</th><th>체결</th><th>승률</th><th>평균 R</th><th>PF</th><th>손절</th><th>미체결</th><th>최대낙폭</th>"
            + ("<th>앞 2/3 (IS)</th><th>뒤 1/3 (OOS)</th>" if split else "") + "</tr>")
    body = []
    for lab, a, i_, o_, flag in rows:
        a = a or {}
        n = a.get("n", 0)
        small = " <span style='color:%s;font-size:11px'>표본 적음</span>" % WARN if 0 < n < 30 else ""
        fl = " ⚠️" if flag else ""
        cells = (f"<td>{esc(lab)}{fl}{small}</td><td>{n}</td><td>{_f_pct(a.get('win'))}</td>"
                 f"<td style='color:{_r_col(a.get('avg_r'))}'><b>{_f_r(a.get('avg_r'))}</b></td><td>{a.get('pf') if a.get('pf') is not None else '-'}</td>"
                 f"<td>{_f_pct(a.get('stop'))}</td><td>{_f_pct(a.get('nofill'))}</td>"
                 f"<td>{'-' if a.get('maxdd') is None else '-%.1fR' % a['maxdd']}</td>")
        if split:
            for x in (i_ or {}, o_ or {}):
                cells += (f"<td style='color:{_r_col(x.get('avg_r'))}'>{_f_r(x.get('avg_r'))} <span style='color:{MUTED}'>"
                          f"({x.get('n', 0)}회)</span></td>")
        body.append(f"<tr>{cells}</tr>")
    return f"<div class='sc-wrap'><table class='sc-tbl'>{head}{''.join(body)}</table></div>"


def _kpis(a: dict, extra: list[tuple] | None = None) -> str:
    a = a or {}
    items = [("체결 거래", str(a.get("n", 0)), f"신호 {a.get('signals', 0)} · 미체결 {_f_pct(a.get('nofill'))}", TEXT),
             ("승률", _f_pct(a.get("win")), "수익으로 끝난 비율", TEXT),
             ("1회 평균 손익 (R)", _f_r(a.get("avg_r")), "+면 벌고 −면 잃는 구조 (수수료 뺀 값)", _r_col(a.get("avg_r"))),
             ("PF (번 돈 ÷ 잃은 돈)", "-" if a.get("pf") is None else f"{a['pf']:.2f}", "1보다 크면 이익 · 작으면 손실", TEXT),
             ("누적 손익 (R)", _f_r(a.get("total_r")), f"가장 많이 빠졌을 때 {'-' if a.get('maxdd') is None else '-%.1fR' % a['maxdd']}", _r_col(a.get("total_r"))),
             ("손절로 끝난 비율", _f_pct(a.get("stop")), "나머지는 보유 시간 끝나고 정리", TEXT)] + list(extra or [])
    return "<div class='dt-grid'>" + "".join(card(k, v, sub, c) for k, v, sub, c in items) + "</div>"


SC_GUIDE = """
**한 줄 요약** — 맨 위 색깔 박스만 보면 됩니다. **빨강 = 따라 했으면 벌었음 · 파랑 = 잃었음** (증권 앱처럼 빨강이 '플러스').

**R 이 뭔가요?** 한 번 거래에서 **손절로 잃는 돈을 1R** 로 봅니다. 예) 1번 거래에 1만원까지만 잃기로 정했다면 1R = 1만원.
- +1R = 1만원 이익 · −1R = 1만원 손실 · **−0.05R = 1번 거래할 때마다 평균 500원씩 손해**

**'100만원씩 100번 샀다면'** — 매번 100만원어치 사서, 목표가에 닿으면 목표가에 팔고 **손절가에 닿으면 손절가에 판** 결과를 모두 더한 금액입니다.
손절해도 전부 잃는 게 아니라 **손절가까지 내려간 만큼만** 잃습니다 (예: 손절폭 −4.8% → 100만원에 약 −5만원, 수수료 포함).
실제 기록은 실제 매수·매도가로, 과거 재현은 대표 손절폭으로 환산한 값('약')입니다.

**어떤 숫자가 중요한가요?**
1. **1회 평균 손익 (R)** — 가장 중요합니다. **+ 면 수익 구조, − 면 손실 구조.** 승률이 높아도 이게 − 면 결국 잃습니다.
2. **승률** — 목표가에 먼저 닿은 비율. 높다고 무조건 좋은 게 아닙니다 (작게 먹고 크게 잃으면 승률은 높아도 손실).
3. **PF** — 번 돈 ÷ 잃은 돈. **1.0 넘으면 이익**, 1.0 아래면 손실.
4. **가장 많이 빠졌을 때** — 연속 손실로 최대 몇 R 까지 잃었는지 (−8R = 1R 이 1만원이면 8만원까지 빠졌던 적 있음).

**두 부분이 있어요**
- **📒 실시간 추천 기록** — 이 앱이 실제로 낸 추천을 자동 기록해 결과를 매긴 것 (가장 정직한 성적). 쌓이는 데 며칠 걸립니다.
- **🧪 과거 재현 결과** — 같은 규칙을 지난 4주 1분봉에 그대로 돌려 본 것. **앞 구간**으로 규칙을 정하고 **검증 구간**(뒤 1/3)은 확인용입니다.
  두 구간 모두 + 여야 믿을 만합니다.

**표의 ⚠️ · "표본 적음"** — ⚠️ = 그 셋업은 과거에 손실 → 추천에서 감점. 30회 미만은 우연일 수 있어 참고만.
"""


STAKE = 1_000_000   # 한 번에 100만원어치 산다고 보고 계산


_ALL_RISK_PCT = {"kr": 2.39, "us": 1.36, "crypto": 1.19}   # 일반 추천 손절폭(%) 중앙값 — 1년 재현 거래


def _money(a: dict, market: str | None = None, sure: bool = True) -> dict | None:
    """100만원씩 샀을 때 — 이기면 목표가에 팔고, 지면 손절가에 판다. {total, win, loss, exact}.
    실제 기록은 실제 매수·매도가로(exact), 과거 재현은 R 성적 × 대표 손절폭(%)으로 환산(약)."""
    a = a or {}
    if a.get("avg_pct") is not None:
        return {"total": a["avg_pct"] / 100 * STAKE * 100, "exact": True,
                "win": None if a.get("win_pct") is None else a["win_pct"] / 100 * STAKE,
                "loss": None if a.get("loss_pct") is None else a["loss_pct"] / 100 * STAKE}
    rp = (DT.SURE_RISK_PCT if sure else _ALL_RISK_PCT).get(market or "")
    if rp is None or a.get("avg_r") is None:
        return None
    cost = __import__("bottomfinder.costs", fromlist=["pct"]).pct(market)
    per = a["avg_r"] * rp / 100 * STAKE                 # 1번 평균
    loss = -(rp + cost) / 100 * STAKE                   # 손절가에 팔면 (손절폭 + 수수료)
    w = a.get("win")
    win = (per - (1 - w) * loss) / w if w else None     # 평균과 맞도록 거꾸로 계산 → 세 숫자가 항상 서로 맞는다
    return {"total": per * 100, "exact": False, "win": win, "loss": loss}


def _nrr(p: dict) -> float:
    """손익비(내 실제 비용 뺀) = (목표폭 − 비용) ÷ (손절폭 + 비용) — 미국은 ⚙️ 설정의 수수료·미끄러짐·환전 기준."""
    try:
        e, t1, sp = float(p["entry"]), float(p["t1"]), float(p["stop"])
        c = __import__("bottomfinder.costs", fromlist=["pct"]).pct(p.get("market")) / 100 * e
        return max(0.0, (abs(t1 - e) - c) / (abs(e - sp) + c))
    except Exception:  # noqa: BLE001
        return p.get("net_rr") if p.get("net_rr") is not None else (p.get("rr") or 0)


def _cost_txt(market: str | None) -> str:
    """'비용 0.60% 포함' — 미국은 ⚙️ 설정의 수수료·미끄러짐·환전을 합친 실제 왕복 비용."""
    if not market:
        return "수수료 포함"
    return __import__("bottomfinder.costs", fromlist=["label"]).label(market)


def _won(v: float) -> str:
    v = round(v, -2)   # 100원 단위
    return f"{'+' if v >= 0 else '−'}{abs(v):,.0f}원"


def _money_line(m: dict) -> str:
    """'이기면 +6,000원 · 지면(손절가에 팔면) −49,000원' (100만원 기준)."""
    parts = []
    if m.get("win") is not None:
        parts.append(f"이기면 평균 {_won(m['win'])}")
    if m.get("loss") is not None:
        parts.append(f"지면 손절가에 팔아 평균 {_won(m['loss'])}")
    return " · ".join(parts)


def _verdict(a: dict, what: str, market: str | None = None, sure: bool = True) -> str:
    """처음 보는 사람용 한 줄 결론 — 100만원씩 100번 따라 했다면 (손절가에 팔았을 때 기준)."""
    a = a or {}
    n, r, w = a.get("n") or 0, a.get("avg_r"), a.get("win")
    if not n or r is None:
        return ""
    m = _money(a, market, sure)
    good = (m["total"] > 0) if m else r > 0      # 실제로 판 금액 기준
    col_, bg = (TH.UP, TH.UP_BG) if good else (TH.DOWN, TH.DOWN_BG)   # 빨강 = 벌었음 · 파랑 = 잃었음
    if m:
        txt = (f"<b>{esc(what)}: {'수익 구조' if good else '손실 구조'}</b> — 한 번에 100만원씩 사서 목표가 또는 손절가에 팔았다면, "
               f"100번에 <b style='color:{col_}'>{'' if m['exact'] else '약 '}{_won(m['total'])}</b> "
               f"(100번 중 약 {round((w or 0) * 100)}번 이김 · {_money_line(m)} · {_cost_txt(market)})")
    else:
        txt = (f"<b>{esc(what)}: {'수익 구조' if good else '손실 구조'}</b> — 100번 중 약 {round((w or 0) * 100)}번 이김 · "
               f"1번 평균 손절폭의 {r * 100:+.0f}% ({_cost_txt(market)})")
    if m and market == "us" and abs(m["total"]) < 100_000:   # 100번 합쳐 ±10만원 미만 = 1번에 ±0.1% 미만
        txt += (" · <span style='color:#FFD54F'>사실상 <b>본전 수준</b>이에요. 수수료가 결과를 좌우하니 "
                "⚙️ 설정에서 내 증권사 수수료(우대율)를 맞춰 보세요.</span>")
    if n < 30:
        txt += " · <span style='color:#FFD54F'>아직 거래 수가 적어 우연일 수 있음</span>"
    return f"<div class='pk-banner' style='background:{bg};border:1px solid {col_}55;color:{TEXT}'>{txt}</div>"


def _sure_card(label: str, a: dict, sub: str = "", market: str | None = None) -> str:
    a = a or {}
    n, r, w = a.get("n") or 0, a.get("avg_r"), a.get("win")
    if not n or r is None:
        return (f"<div class='dt-card'><div class='l'><span>{esc(label)}</span></div><div class='v' style='font-size:15px'>아직 기록 없음</div>"
                f"<div class='sub'>{sub}</div></div>")
    m = _money(a, market)
    good = (m["total"] > 0) if m else r > 0      # 실제로 판 금액 기준 (R 평균과 부호가 다를 수 있음)
    c = TH.UP if good else TH.DOWN
    if m:
        body = (f"100만원씩 100번 샀다면 <b style='color:{c}'>{'' if m['exact'] else '약 '}{_won(m['total'])}</b><br>"
                f"({_money_line(m)} · {_cost_txt(market)} · {n}회{' · 표본 적음' if n < 30 else ''})")
        if market == "us" and abs(m["total"]) < 100_000:   # 1번에 ±0.1% 미만 = 사실상 본전
            body += ("<br><span style='color:#FFD54F'>사실상 <b>본전 수준</b> — 수수료가 결과를 좌우해요. "
                     "⚙️ 설정에서 내 증권사 수수료(우대율)를 맞추면 이 숫자가 바뀝니다.</span>")
    else:
        body = f"({n}회{' · 표본 적음' if n < 30 else ''})"
    return (f"<div class='dt-card' style='border-color:{c}55'><div class='l'><span>{esc(label)}</span>"
            f"<span style='color:{c}'>{'수익' if good else '손실'}</span></div>"
            f"<div class='v'>승률 {w * 100:.0f}%</div>"
            + (f"<div class='sub' style='margin-bottom:4px'>날짜로 보면 <b>{a['days']}일 중 {round(a['day_win'] * a['days'])}일 수익</b>"
               f" (하루 평균 <b style='color:{TH.pnl(a['day_avg_pct'])}'>{a['day_avg_pct']:+.2f}%</b>)</div>" if a.get("day_win") is not None else "")
            + f"<div class='sub'>{body}{'<br>' + sub if sub else ''}</div></div>")


def _health_banner(TR, market: str | None = None):
    """✅ 실제 성적이 과거 1년보다 크게 나쁘면 숨기지 않고 빨간 경고."""
    try:
        bad = [b for b in TR.live_health() if market is None or b["market"] == market]
    except Exception:  # noqa: BLE001
        return
    for b in bad:
        st.markdown(f"<div class='pk-banner warn'>⚠️ {TR.MK_NAME.get(b['market'], b['market'])} ✅ 확실 추천의 <b>실제 성적이 과거보다 크게 나빠요</b> — "
                    f"실제 {b['n']}번 거래 · {esc(b['why'])}. 시장 분위기가 바뀌었을 수 있어요. 다시 좋아지기 전까지는 투자금을 줄이거나 쉬세요.</div>",
                    unsafe_allow_html=True)


def scorecard_body():
    try:
        from .. import daytrade_track as TR
    except Exception as e:  # noqa: BLE001
        __import__("bottomfinder.errlog", fromlist=["note"]).note("성적표 모듈 오류", e)
        st.warning(f"성적표 모듈 오류: {e}")
        return
    st.markdown("<div class='dt-sec'>✅ 확실 추천만 따랐다면? <span class='src'>빨강 = 벌었음 · 파랑 = 잃었음 · 수수료·미끄러짐 포함 (미국은 ⚙️ 설정의 내 비용)</span></div>",
                unsafe_allow_html=True)
    _health_banner(TR)
    mks = (DT.backtest_stats().get("markets") or {})
    lmk = (DT.backtest_long().get("markets") or {})   # 긴 기간(코인·한국·미국 1년) 결과가 있으면 그것을 우선
    cards = []
    for mk in ("kr", "us", "crypto"):
        rule = DT.SURE_RULE.get(mk)
        nm = PICK_MARKETS.get(mk, mk)
        if mk == "us":   # 🇺🇸 미국 = 🤖 ORB 자동매매 기록 (내 비용 뺀 값)
            try:
                from .. import us_orb as UO
                v = UO.verdict()
                stt = v["st"]
                c = TH.UP if stt["avg"] > 0 else TH.DOWN
                pi = UO.period_info(rt=v["rt"])
                qn = f" · 기간을 4등분하면 {pi['quarters']}/4구간 수익" if pi.get("quarters") is not None else ""
                cards.append(f"<div class='dt-card'><div class='l'><span>{nm} · ORB · {pi['label']}{qn}</span></div>"
                             f"<div class='v' style='color:{c}'>{stt['avg']:+.2f}% <span style='font-size:13px;color:{MUTED}'>거래당</span></div>"
                             f"<div class='sub'>{stt['n']}회 · 승률 {stt['win'] * 100:.0f}% · 연 {stt['ann'] * 100:+.0f}% · 최대 낙폭 {stt['mdd'] * 100:.0f}% · "
                             f"내 비용 {v['rt']:.2f}% {'✅' if v['ok'] else ('· 참고용' if UO.ref_note(v) else '⚠️ 너무 높음')}<br>"
                             + (f"<b style='color:{TH.DOWN}'>{esc(UO.ref_note(v))}</b><br>" if UO.ref_note(v) else "")
                             + "조건: SPY 첫 5분 양봉 날 · 거래량 몰린 종목 중 가장 높게 시작한 1종목 "
                             "09:35 매수 · 손절 1 ATR · 장 마감 정리 (자세히: 🤖 자동매매 탭)</div></div>")
            except Exception as e:  # noqa: BLE001
                cards.append(f"<div class='dt-card'><div class='v' style='font-size:15px'>ORB 기록 오류</div><div class='sub'>{esc(e)}</div></div>")
            try:                                         # 🇺🇸 모의투자 규칙 = 갭 상승 이어가기 (11년 검증 통과)
                from .. import us_gap as UG
                gj = UG.load()
                gt = gj.get("trades") or []
                g = UG.stats(gt, UO.my_rt())
                if g.get("n"):
                    c = TH.UP if g["avg"] > 0 else TH.DOWN
                    p0 = (gj.get("period") or [gt[0]["d"]])[0]
                    cards.append(f"<div class='dt-card'><div class='l'><span>{nm} · {UG.NAME} · 과거 11년 {p0} ~ {gt[-1]['d']} · 모의투자 중</span></div>"
                                 f"<div class='v' style='color:{c}'>{g['avg']:+.2f}% <span style='font-size:13px;color:{MUTED}'>거래당</span></div>"
                                 f"<div class='sub'>{g['n']}회 · 승률 {g['win'] * 100:.0f}% · {g['ny']}년 중 {g['ypos']}년 수익 · 내 비용 {UO.my_rt():.2f}% 뺀 값<br>"
                                 "조건: 2% 넘게 갭 상승 · 10:30까지 계속 오름 · SPY 상승 날 최대 3종목 10:30 매수 · 손절 1 ATR · 목표 2 ATR · "
                                 "최대 3거래일 보유 (자세히: 자동매매 탭)</div></div>")
            except Exception as e:  # noqa: BLE001
                cards.append(f"<div class='dt-card'><div class='v' style='font-size:15px'>갭 상승 기록 오류</div><div class='sub'>{esc(e)}</div></div>")
            continue
        if not rule:
            cards.append(f"<div class='dt-card'><div class='l'><span>{nm} · {(lmk.get(mk) or {}).get('period') or '과거 4주'}</span></div><div class='v' style='font-size:15px'>확실 추천 없음</div>"
                         f"<div class='sub'>꾸준히 수익 난 조건을 못 찾아 추천하지 않습니다</div></div>")
            continue
        lm = lmk.get(mk) or {}
        sg = (lm.get("sure") or (mks.get(mk) or {}).get("sure") or {})
        a = sg.get("all") or {"n": rule["n"], "win": rule["win"], "avg_r": rule["avg_r"]}
        period = lm.get("period") or "과거 4주"
        i_, o_ = (sg.get("is") or {}).get("avg_r"), (sg.get("oos") or {}).get("avg_r")
        both = "" if i_ is None or o_ is None else ("앞·뒤 구간 모두 수익 ✔" if i_ > 0 and o_ > 0 else "구간별로 엇갈림 ⚠️")
        cards.append(_sure_card(f"{nm} · {period}", a, f"조건: {esc(rule['text'])}" + (f"<br>{both}" if both else "")
                                + (f"<br>{esc(lm['note'])}" if lm.get("note") else ""), market=mk))
    TR.resolve_async()
    s = TR.live_summary()
    cards.append(_sure_card("📒 실제 확실 추천 기록", s.get("sure") or {}, "배포 이후 앱이 낸 ✅ 추천의 실제 결과"))
    st.markdown("<div class='dt-grid g3'>" + "".join(cards) + "</div>", unsafe_allow_html=True)
    st.markdown("<div class='dt-note'>규칙: 진입가 터치 시 매수 → <b>목표가 닿으면 전량 매도 · 손절가 닿으면 전량 손절 · 하루 안에 정리 (한국·미국 장 마감 · 코인 24시간)</b>. 조건은 "
                "앞 기간(학습)에서 고르고 뒤 기간(검증)과 4개 분기에서 확인했습니다 (카드의 ✔ / ⚠️ 참고). "
                "과거 성적이 미래 수익을 보장하지 않습니다.</div>", unsafe_allow_html=True)
    with st.expander(":material/menu_book: 성적표 읽는 법", expanded=False):
        st.markdown(SC_GUIDE)
    with st.expander(":material/biotech: 자세히 보기 — 전체 추천 · 셋업별 · 등급별 (전문가용)", expanded=False):
        _scorecard_detail(TR, s)


def _scorecard_detail(TR, s: dict):
    st.markdown("<div class='dt-note'>추천이 <b>실제로 맞았는지</b> 숨김없이 보여 줍니다. 판정 규칙은 모두 같고 보수적입니다 — "
                "기록 후 30분 안에 진입가를 터치해야 체결, 한 봉에서 손절·목표가 동시에 나오면 손절로 계산, 목표가 도달 시 전량 익절, "
                "시간 손절 없이 최대 보유 시간(한국·미국 2시간 · 코인 30분) 후 정리, 왕복 비용(한국 0.25% · 미국 0.05% · 코인 0.15%) 차감. "
                "R = 손절폭 대비 손익 (예: +0.5R = 손절폭의 절반만큼 이익).</div>", unsafe_allow_html=True)

    # ① 라이브 기록
    a = s["all"]
    sec("📒 실시간 추천 기록 (모든 사용자 공통)", f"기록 {s['n_logged']}건 · 진행 중 {s['n_open']}건 · 1분마다 결과 판정")
    if not a.get("n"):
        st.markdown("<div class='dt-note'>아직 판정이 끝난 실시간 기록이 없습니다. 장중에 🟢/🟡 추천이 나오면 자동으로 기록되고, "
                    "진입가 터치 → 목표/손절 → 장 마감까지 추적해 여기에 쌓입니다. 며칠 쌓이기 전까지는 아래 <b>과거 재현 결과</b>를 참고하세요."
                    "</div>", unsafe_allow_html=True)
    else:
        st.markdown(_verdict(a, "지금까지 실제 추천"), unsafe_allow_html=True)
        st.markdown(_kpis(a), unsafe_allow_html=True)
        if s.get("equity"):
            st.markdown(f"<div class='dt-card'><h5>누적 R 곡선 (체결 순서)</h5>{spark_svg(s['equity'], 600, 70, zero=True, fill=True)}</div>",
                        unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("<div class='dt-sec'>셋업별</div>" + _stat_table([(k, v, None, None, False) for k, v in s["by_setup"].items()]),
                        unsafe_allow_html=True)
        with c2:
            st.markdown("<div class='dt-sec'>시장별 · 등급별</div>" + _stat_table(
                [(C.MARKET_KO.get(k, k), v, None, None, False) for k, v in s["by_market"].items()] +
                [(f"등급 {k}", v, None, None, False) for k, v in s["by_grade"].items()]), unsafe_allow_html=True)
    items = TR.load_log()
    if items:
        rows = []
        for x in list(reversed(items))[:25]:
            oc = x.get("outcome", "open")
            cur = _cur(x.get("market", ""))
            r = x.get("r_multiple")
            rows.append(f"<tr><td>{esc(x.get('date', ''))[5:]} {esc(x.get('time', ''))} · <b>{esc(x.get('name') or x['ticker'])}</b> "
                        f"<span style='color:{MUTED}'>{esc(x.get('setup_key', ''))} · {esc(x.get('grade', ''))}</span></td>"
                        f"<td>{px(x.get('entry'), cur)}</td><td>{px(x.get('stop'), cur)}</td><td>{px(x.get('t1'), cur)}</td>"
                        f"<td><span class='pk-st' style='color:{OUT_COLOR.get(oc, TEXT)};border-color:{OUT_COLOR.get(oc, TEXT)}55'>"
                        f"{esc(TR.OUTCOME_KO.get(oc, oc))}</span></td><td style='color:{_r_col(r)}'>{_f_r(r)}</td></tr>")
        st.markdown("<div class='dt-sec'>최근 기록</div><div class='sc-wrap'><table class='sc-tbl'><tr><th>시각 · 종목 · 셋업</th><th>진입</th>"
                    "<th>손절</th><th>T1</th><th>결과</th><th>R</th></tr>" + "".join(rows) + "</table></div>", unsafe_allow_html=True)

    # ② 과거 재현
    bt = DT.backtest_stats()
    mks = bt.get("markets") or {}
    sec("🧪 과거 재현 결과", "같은 셋업·필터·계획·판정 규칙을 과거 1분봉에 그대로 — 그 시각까지의 봉만 사용 (미래 정보 없음)")
    if not mks:
        st.markdown("<div class='dt-note'>과거 재현 결과 파일(data/dt_backtest.json)이 아직 없습니다. "
                    "<code>python -m bottomfinder.daytrade_track backtest</code> 로 만들 수 있습니다.</div>", unsafe_allow_html=True)
        return
    opts = {k: PICK_MARKETS.get(k, k) for k in ("kr", "us", "crypto") if k in mks}
    mk = st.segmented_control("시장", list(opts), default=list(opts)[0], key="dt_sc_mkt", format_func=lambda k: opts[k],
                              label_visibility="collapsed") or list(opts)[0]
    m = mks[mk]
    o = m.get("overall") or {}
    st.markdown(f"<div class='pk-banner info'>{esc(m.get('data', ''))} · {m.get('n_symbols')}종목 · {m.get('n_days')}거래일 "
                f"({' ~ '.join(m.get('days') or [])}) · {esc(m.get('split') or '-')} 이전 = 앞 구간 · 이후 = 검증 구간 · "
                f"생성 {esc(str(bt.get('generated', ''))[:16])} UTC</div>", unsafe_allow_html=True)
    st.markdown(_verdict(o.get("all") or {}, f"과거 4주 {opts[mk]}", market=mk, sure=False), unsafe_allow_html=True)
    st.markdown(_kpis(o.get("all") or {}, [("앞 구간 → 검증 구간", f"{_f_r((o.get('is') or {}).get('avg_r'))} → {_f_r((o.get('oos') or {}).get('avg_r'))}",
                                            f"{(o.get('is') or {}).get('n', 0)}회 → {(o.get('oos') or {}).get('n', 0)}회 (규칙 조정은 앞 구간만 보고 결정)",
                                            _r_col((o.get('oos') or {}).get('avg_r')))]), unsafe_allow_html=True)
    if m.get("equity"):
        st.markdown(f"<div class='dt-card'><h5>누적 R 곡선 (과거 재현, 시간순)</h5>{spark_svg(m['equity'], 600, 70, zero=True, fill=True)}</div>",
                    unsafe_allow_html=True)
    bs = m.get("by_setup") or {}
    rows = sorted(bs.items(), key=lambda kv: -((kv[1].get("all") or {}).get("n") or 0))
    st.markdown("<div class='dt-sec'>셋업별 <span class='src'>⚠️ = 앞 구간(in-sample) 기대값 음수 → 화면에서 경고·감점</span></div>" +
                _stat_table([(k, v.get("all"), v.get("is"), v.get("oos"), v.get("flag")) for k, v in rows], split=True),
                unsafe_allow_html=True)
    bg = m.get("by_grade") or {}
    st.markdown("<div class='dt-sec'>등급별 <span class='src'>점수가 높을수록 실제로 나았는지 확인</span></div>" +
                _stat_table([(f"등급 {k}", v.get("all"), v.get("is"), v.get("oos"), False) for k, v in bg.items() if (v.get('all') or {}).get('signals')],
                            split=True), unsafe_allow_html=True)
    st.caption("한계: 과거 약 4주(무료 1분봉 한도)·현재 거래가 많은 종목 위주라 표본이 작고 생존 편향이 있습니다. 슬리피지는 비용 가정으로만 반영했습니다. "
               "과거 성적이 미래 수익을 보장하지 않습니다.")


def render_scorecard():
    st.markdown(_PK_CSS, unsafe_allow_html=True)
    scorecard_body()


TABS = [":material/smart_toy: 자동매매", ":material/bolt: 실시간 시그널", ":material/date_range: 스윙 시그널", ":material/monitoring: 성과 분석", ":material/account_balance_wallet: 모의투자"]


def render_auto():
    from . import auto_view as AV
    AV.render()


def _orb_banner():
    """⚡ 지금 단타 추천(미국) 맨 위 — 오늘 🤖 ORB 자동매매 신호 한 줄."""
    from .. import swr as SWR
    from .. import us_orb as UO
    now = SWR.get("orb_today", UO.today, 60, 900, block=False) or {}
    sig = now.get("sig") or {}
    p = sig.get("pick") or {}
    if p.get("entry"):
        oc = {"OPEN": "보유 중", "STOP": "손절 매도", "CLOSE": "장 마감 매도"}.get(p.get("out"), "")
        c = TH.UP if p["gross"] > 0 else TH.DOWN
        msg = (f"🤖 <b>오늘의 ORB 자동매매</b>: <b>{esc(p['t'])}</b> 09:35 매수 ${p['entry']:,.2f} · 손절 ${p['stop']:,.2f} · "
               f"{oc} ${p['last']:,.2f} <b style='color:{c}'>{p['gross']:+.2f}%</b>")
    elif sig.get("reason"):
        msg = f"🤖 <b>오늘의 ORB 자동매매</b>: {esc(sig['reason'])}"
    else:
        msg = "🤖 <b>ORB 자동매매</b>: 뉴욕 09:35 (한국 23:35 · 서머타임 22:35)에 그날 1종목을 골라요"
    v = UO.verdict()
    rn = UO.ref_note(v)
    st.markdown(f"<div class='pk-banner info'>{msg}<br><span style='font-size:12px;color:#AEB4C6'>"
                + (f"{esc(rn)} · " if rn else f"재현 거래당 {(v['be'] or 0):+.2f}% (비용 전) · 내 비용 {v['rt']:.2f}% {'✅' if v['ok'] else '⚠️ 너무 높음 — ⚙️ 설정'} · ")
                + "자세히는 🤖 자동매매 탭</span></div>", unsafe_allow_html=True)


def render_sim():
    from . import dt_sim_view as SV
    SV.render()


def render_multiday():
    from . import multiday_view as MV
    MV.render()


def render():
    st.markdown(_CSS, unsafe_allow_html=True)
    now = DT.now_kst()
    st.markdown(f"<div class='dt-head'><h2>{TH.icon('swap_vert', '#8AB4FF')} 트레이딩</h2><span class='s'>{now:%m/%d %H:%M} KST · "
                f"미국 {DT.SESSION_KO[DT.us_session()]} · 한국 {DT.SESSION_KO[DT.kr_session()]} · 코인 24시간</span></div>",
                unsafe_allow_html=True)
    tabs = st.tabs(TABS, key="dt_tab", on_change="rerun")
    fns = (render_auto, render_picks, render_multiday, render_scorecard, render_sim)
    for i, tab in enumerate(tabs):
        if getattr(tab, "open", True) is False:       # 선택된 탭만 계산 (숨은 탭은 갱신도 안 함)
            continue
        with tab:
            try:
                fns[i]()
            except Exception as e:  # noqa: BLE001
                __import__("bottomfinder.errlog", fromlist=["note"]).note("화면 오류", e)
                st.warning(f"화면 오류: {e}")

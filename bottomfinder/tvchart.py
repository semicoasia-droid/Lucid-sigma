"""TradingView 스타일 차트 — TradingView 오픈소스 차트 라이브러리 Lightweight Charts(4.2.3).

- 1분 ~ 월봉 (봉 선택은 app.py), 기간 버튼(1일~전체)
- 가격 위 지표: EMA20/50/200 · 볼린저 · VWAP(분봉) · 일목균형표 · 매물대 지지/저항 · 매매선 · 신호 · 이벤트(실적 E/배당 D/분할 S)
- 아래 패널(추가/제거, 시간축 동기화): 바닥/고점 점수 · RSI · MACD · 스토캐스틱 · ATR · 거래량
- 캔들 종류: 일반 / 하이킨아시 · 추세선은 버튼 하나로 자동 계산 (켠 지표·패널은 이 기기에 저장)
보조지표는 브라우저에서 계산해 HTML 크기를 줄인다.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import chartdata as CD
from . import technical as T

LIB = "https://unpkg.com/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"


def _arr(s: pd.Series | np.ndarray, nd: int) -> list:
    v = np.asarray(s, dtype=float)
    return [None if not np.isfinite(x) else round(float(x), nd) for x in v]


def _bar_index(times: np.ndarray, ts: pd.Timestamp) -> int | None:
    """이벤트 날짜를 그 날짜 이후 첫 봉 위치로 (주/월봉은 그 날짜가 속한 봉)."""
    sec = int((pd.Timestamp(ts) - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1))
    i = int(np.searchsorted(times, sec, side="left"))
    if i >= len(times):
        return None
    return i


def build(px: pd.DataFrame, bf: pd.DataFrame, tf: pd.DataFrame, plan: dict | None, *, key: str = "chart",
          tf_name: str = "일", intraday: bool = False, bars_per_day: float = 1.0, height: int = 720,
          currency: str = "USD", compare: dict[str, pd.Series] | None = None, events: list[dict] | None = None,
          default_days: float | None = None, show_score: bool = True) -> str:
    px = px.dropna(subset=["open", "high", "low", "close"])
    px = px[~px.index.duplicated(keep="last")]
    bf, tf = bf.reindex(px.index), tf.reindex(px.index)
    mag = float(px["close"].abs().median() or 1)
    nd = 0 if mag >= 1000 else 2 if mag >= 1 else 6   # 원화·엔화 같은 큰 가격은 소수점 없이
    times = CD.to_epoch(px.index)

    markers = []
    sig = bf["signal"].fillna(False).astype(bool).values if "signal" in bf else np.zeros(len(px), bool)
    for i in np.flatnonzero(sig):
        s = bf["score"].iloc[i]
        markers.append({"i": int(i), "k": "B", "text": f"B {s:.0f}" if pd.notna(s) else "B"})
    tsig = tf["top_signal"].fillna(False).astype(bool).values if "top_signal" in tf else np.zeros(len(px), bool)
    for i in np.flatnonzero(tsig):
        s = tf["top_score"].iloc[i]
        markers.append({"i": int(i), "k": "T", "text": f"T {s:.0f}" if pd.notna(s) else "T"})

    ev = []
    for e in events or []:
        i = _bar_index(times, e["date"])
        if i is not None and (intraday is False or abs(times[i] - times[min(i, len(times) - 1)]) < 86400 * 4):
            if pd.Timestamp(e["date"]) >= px.index[0]:
                ev.append({"i": i, "k": e["kind"], "text": e["text"]})

    lines = []
    if plan:
        for e in plan.get("entries", []):
            lines.append({"price": float(e["가격"]), "color": "#00C853", "title": f"{e['차수']} 매수", "style": 2})
        if plan.get("stop"):
            lines.append({"price": float(plan["stop"]), "color": "#FF1744", "title": "손절", "style": 0})
        for t in plan.get("targets", []):
            lines.append({"price": float(t["가격"]), "color": "#FF9100", "title": f"목표 {t['구분']}", "style": 2})
    sr = []
    try:
        last = float(px["close"].iloc[-1])
        sr = [{"p": float(p), "k": "S"} for p in T.support_levels(px, last)] + \
             [{"p": float(p), "k": "R"} for p in T.resistance_levels(px, last)]
    except Exception:
        pass

    cmp = []
    for nm, s in (compare or {}).items():
        s = s.reindex(px.index)
        if s.notna().sum() > 5:
            cmp.append({"name": nm, "v": _arr(s, 6)})

    data = {
        "t": [int(x) for x in times], "o": _arr(px["open"], nd + 2), "h": _arr(px["high"], nd + 2),
        "l": _arr(px["low"], nd + 2), "c": _arr(px["close"], nd + 2), "v": _arr(px["volume"].fillna(0), 0),
        "bot": _arr(bf["score_sm"], 1) if "score_sm" in bf else [], "top": _arr(tf["top_score"].ewm(span=3).mean(), 1) if "top_score" in tf else [],
        "mk": markers, "ev": ev, "lines": lines, "sr": sr, "cmp": cmp,
        "intraday": intraday, "bpd": bars_per_day, "nd": nd, "cur": currency, "key": key, "tf": tf_name,
        "days": default_days, "score": show_score,
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return _HTML.replace("__LIB__", LIB).replace("__H__", str(height)).replace("__DATA__", payload)


_HTML = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<script src="__LIB__"></script>
<style>
 html,body{margin:0;padding:0;background:#0E1117;font-family:'Pretendard Variable',Pretendard,-apple-system,'Segoe UI',sans-serif;color:#D1D4DC;overflow:hidden}
 .wrap{border:1px solid #23283A;border-radius:12px;overflow:hidden;background:#131722;height:__H__px;display:flex;flex-direction:column;box-sizing:border-box}
 .bar{display:flex;gap:3px;align-items:center;padding:5px 6px;border-bottom:1px solid #1E2230;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;flex:none}
 .bar::-webkit-scrollbar{display:none}
 .bar button{background:transparent;border:1px solid transparent;color:#9AA0B4;font-size:12px;font-weight:700;padding:4px 8px;border-radius:6px;cursor:pointer;white-space:nowrap;font-family:inherit}
 .bar button:hover{background:#1E2230;color:#fff}
 .bar button.on{background:#1E2A4A;color:#fff;border-color:#2962FF}
 .bar button.draw.on{background:#3A2E12;border-color:#FFB300}
 .bar .lbl{font-size:10.5px;color:#5D6378;font-weight:800;padding:0 2px 0 4px;white-space:nowrap}
 .sep{width:1px;height:18px;background:#2A2E39;margin:0 3px;flex:none}
 #main{flex:1 1 auto;position:relative;min-height:120px}
 .pane{flex:none;border-top:1px solid #1E2230;position:relative}
 .pane .x{position:absolute;right:62px;top:3px;z-index:6;background:#1E2230;border:0;color:#9AA0B4;border-radius:5px;font-size:11px;cursor:pointer;padding:1px 6px}
 .legend{position:absolute;left:8px;top:5px;z-index:5;font-size:12px;pointer-events:none;line-height:1.5;text-shadow:0 0 3px #131722}
 .legend b{color:#fff} .up{color:#ef5350} .dn{color:#5B9CFF}
 .tip{position:absolute;z-index:20;display:none;pointer-events:none;min-width:188px;max-width:260px;background:rgba(19,23,34,.96);
       border:1px solid #363A45;border-radius:10px;padding:9px 11px;font-size:12px;box-shadow:0 6px 24px rgba(0,0,0,.45)}
 .tip .d{font-weight:800;color:#fff;margin-bottom:5px;font-size:12.5px}
 .tip table{border-collapse:collapse;width:100%} .tip td{padding:1.5px 0;color:#9AA0B4;white-space:nowrap}
 .tip td.v{text-align:right;color:#E6E8EE;font-variant-numeric:tabular-nums;padding-left:14px;font-weight:600}
 .tip .hr{border-top:1px solid #2A2E39;margin:5px 0} .tip .sig{margin-top:5px;font-weight:800;white-space:normal}
 .toast{position:absolute;left:50%;top:44px;transform:translateX(-50%);background:#3A2E12;color:#FFD54F;border:1px solid #FFB300;
        font-size:12px;font-weight:700;padding:5px 12px;border-radius:8px;z-index:30;display:none;white-space:nowrap}
 @media (max-width:640px){ .tip{display:none!important} .legend{font-size:11px} .bar button{padding:4px 7px} }
</style></head><body><div class="wrap" id="wrap">
<div class="bar" id="bar1"></div>
<div class="bar" id="bar2"></div>
<div id="main"><div class="legend" id="lg"></div><div class="tip" id="tip"></div><div class="toast" id="toast"></div></div>
</div>
<script>
const D = __DATA__;
const LC = LightweightCharts;
const N = D.t.length;
const MOBILE = window.innerWidth < 640;
// ---------- 저장 (이 기기 브라우저) ----------
const LS = {get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
            set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }};
const PREF = Object.assign({ov: {ema50: true, ema200: true, plan: true, sig: true, ev: true, trend: true, sr: true}, panels: D.score ? ['score'] : []}, LS.get('ls_chart_prefs', {}));
const savePref = () => LS.set('ls_chart_prefs', PREF);
const DKEY = 'bf_draw_' + D.key;
let DRAW = LS.get(DKEY, []);

// ---------- 지표 계산 ----------
const C = D.c, H = D.h, L = D.l, O = D.o, V = D.v;
function ema(a, n) { const k = 2 / (n + 1), o = new Array(a.length).fill(null); let p = null, cnt = 0, sum = 0;
  for (let i = 0; i < a.length; i++) { const x = a[i]; if (x == null) { o[i] = p; continue; }
    if (p == null) { sum += x; cnt++; if (cnt === n) { p = sum / n; o[i] = p; } continue; } p = x * k + p * (1 - k); o[i] = p; } return o; }
function sma(a, n) { const o = new Array(a.length).fill(null); let s = 0, q = [];
  for (let i = 0; i < a.length; i++) { const x = a[i] ?? 0; q.push(x); s += x; if (q.length > n) s -= q.shift(); if (q.length === n) o[i] = s / n; } return o; }
function stdev(a, n) { const m = sma(a, n), o = new Array(a.length).fill(null);
  for (let i = n - 1; i < a.length; i++) { let s = 0; for (let j = i - n + 1; j <= i; j++) s += (a[j] - m[i]) ** 2; o[i] = Math.sqrt(s / n); } return o; }
function rma(a, n) { const o = new Array(a.length).fill(null); let p = null, s = 0;
  for (let i = 0; i < a.length; i++) { const x = a[i]; if (x == null) continue; if (i < n) { s += x; if (i === n - 1) { p = s / n; o[i] = p; } continue; }
    p = (p * (n - 1) + x) / n; o[i] = p; } return o; }
function rsi(n = 14) { const g = [0], l = [0]; for (let i = 1; i < N; i++) { const d = C[i] - C[i - 1]; g.push(Math.max(d, 0)); l.push(Math.max(-d, 0)); }
  const ag = rma(g, n), al = rma(l, n); return ag.map((x, i) => x == null || al[i] == null ? null : al[i] === 0 ? 100 : 100 - 100 / (1 + x / al[i])); }
function tr() { return C.map((c, i) => i === 0 ? H[i] - L[i] : Math.max(H[i] - L[i], Math.abs(H[i] - C[i - 1]), Math.abs(L[i] - C[i - 1]))); }
function atr(n = 14) { return rma(tr(), n); }
function macd() { const f = ema(C, 12), s = ema(C, 26), m = f.map((x, i) => x == null || s[i] == null ? null : x - s[i]);
  const sig = ema(m, 9); return {m, sig, hist: m.map((x, i) => x == null || sig[i] == null ? null : x - sig[i])}; }
function stoch(n = 14, k = 3, d = 3) { const raw = C.map((c, i) => { if (i < n - 1) return null; let hh = -Infinity, ll = Infinity;
  for (let j = i - n + 1; j <= i; j++) { hh = Math.max(hh, H[j]); ll = Math.min(ll, L[j]); } return hh === ll ? 50 : (c - ll) / (hh - ll) * 100; });
  const K = sma(raw.map(x => x ?? 50), k).map((x, i) => raw[i] == null ? null : x); const Dd = sma(K.map(x => x ?? 50), d).map((x, i) => K[i] == null ? null : x); return {K, D: Dd}; }
function vwap() { const o = new Array(N).fill(null); let pv = 0, vv = 0, day = null;
  for (let i = 0; i < N; i++) { const dd = Math.floor(D.t[i] / 86400); if (dd !== day) { pv = 0; vv = 0; day = dd; }
    const tp = (H[i] + L[i] + C[i]) / 3; pv += tp * (V[i] || 0); vv += (V[i] || 0); o[i] = vv > 0 ? pv / vv : tp; } return o; }
function midHL(n) { return C.map((_, i) => { if (i < n - 1) return null; let hh = -Infinity, ll = Infinity;
  for (let j = i - n + 1; j <= i; j++) { hh = Math.max(hh, H[j]); ll = Math.min(ll, L[j]); } return (hh + ll) / 2; }); }
function shift(a, k) { const o = new Array(a.length).fill(null); for (let i = 0; i + k < a.length; i++) o[i + k] = a[i]; return o; }
const ser = a => a.map((v, i) => v == null || !isFinite(v) ? {time: D.t[i]} : {time: D.t[i], value: v});

// ---------- 메인 차트 ----------
const base = {
  layout: {background: {type: 'solid', color: '#131722'}, textColor: '#9AA0B4', fontSize: MOBILE ? 10 : 11},
  grid: {vertLines: {color: '#1A1E2A'}, horzLines: {color: '#1A1E2A'}},
  crosshair: {mode: LC.CrosshairMode.Normal, vertLine: {color: '#5D6378', labelBackgroundColor: '#2A2E39'}, horzLine: {color: '#5D6378', labelBackgroundColor: '#2A2E39'}},
  rightPriceScale: {borderColor: '#2A2E39', minimumWidth: 64},
  timeScale: {borderColor: '#2A2E39', timeVisible: D.intraday, secondsVisible: false, rightOffset: 6, barSpacing: 7},
  handleScroll: {mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false},
  handleScale: {mouseWheel: true, pinch: true, axisPressedMouseMove: {time: true, price: true}, axisDoubleClickReset: true},
  autoSize: true, localization: {locale: 'ko-KR'},
};
const mainEl = document.getElementById('main');
const main = LC.createChart(mainEl, base);
// 휴대폰: 오른쪽 가격 숫자 칸을 누르고 위아래로 끌면 세로 크기 조절 (차트 본문에서 위아래로 밀면 지금처럼 화면 스크롤)
function axisTouch(chart, el) {
  const hook = () => el.querySelectorAll('table tr').forEach(tr => {
    const tds = tr.querySelectorAll(':scope > td'); const td = tds[tds.length - 1];
    if (!td || td.__lsAxis) return; td.__lsAxis = true; td.style.touchAction = 'none';
    td.addEventListener('touchstart', () => chart.applyOptions({handleScroll: {vertTouchDrag: true}}), {capture: true, passive: true});
    const off = () => chart.applyOptions({handleScroll: {vertTouchDrag: false}});
    td.addEventListener('touchend', off, {capture: true, passive: true}); td.addEventListener('touchcancel', off, {capture: true, passive: true});
  });
  hook(); setTimeout(hook, 300);
}
axisTouch(main, mainEl);
const pf = {type: 'price', precision: D.nd, minMove: Math.pow(10, -D.nd)};
const candle = main.addCandlestickSeries({upColor: '#ef5350', downColor: '#2962ff', borderVisible: false, wickUpColor: '#ef5350', wickDownColor: '#2962ff', priceFormat: pf});
const CANDLES = D.t.map((t, i) => ({time: t, open: O[i], high: H[i], low: L[i], close: C[i]}));
candle.setData(CANDLES);
// 하이킨아시: 평균 봉으로 추세를 매끄럽게 (툴팁·범례 숫자는 실제 시고저종)
const HA = (() => { const o = []; let po = null, pc = null;
  for (let i = 0; i < N; i++) { const c = (O[i] + H[i] + L[i] + C[i]) / 4, op = po == null ? (O[i] + C[i]) / 2 : (po + pc) / 2;
    o.push({time: D.t[i], open: op, high: Math.max(H[i], op, c), low: Math.min(L[i], op, c), close: c}); po = op; pc = c; } return o; })();
function setHA(on) { candle.setData(on ? HA : CANDLES); setMarkers(); const b = document.getElementById('bHA'); if (b) b.classList.toggle('on', on); legends(); }
candle.priceScale().applyOptions({scaleMargins: {top: 0.06, bottom: 0.2}});
let VZ = 1, VOFF = 0;   // 세로 배율(1보다 작으면 확대) · 위아래 이동(가격 범위 대비 비율)
const vzOn = () => VZ !== 1 || VOFF !== 0;
candle.applyOptions({autoscaleInfoProvider: orig => { const r = orig(); if (!r || !r.priceRange || !vzOn()) return r;
  const lo = r.priceRange.minValue, hi = r.priceRange.maxValue, mid = (lo + hi) / 2 + VOFF * (hi - lo), half = (hi - lo) / 2 * VZ;
  return {priceRange: {minValue: mid - half, maxValue: mid + half}, margins: r.margins}; }});
function applyVZ() { main.priceScale('right').applyOptions({autoScale: true}); const b = document.getElementById('bVZ'); if (b) b.textContent = vzOn() ? `↕ 원래대로 (${(1 / VZ).toFixed(1)}배)` : '↕ 자동'; }
function vzoom(f) { VZ = Math.max(0.25, Math.min(3, VZ * f)); applyVZ(); }
function vpan(d) { VOFF += d * VZ; applyVZ(); }
// 휴대폰: 두 손가락을 '위아래로' 벌리거나 오므리면 세로 확대·축소 (좌우로 벌리면 기존처럼 가로 확대·축소)
let TZ = null;
mainEl.addEventListener('touchstart', e => { if (e.touches.length !== 2) return; const [a, b] = e.touches;
  const dy = Math.abs(a.clientY - b.clientY) + 1, dx = Math.abs(a.clientX - b.clientX) + 1;
  TZ = {dy, vz: VZ, vert: dy > dx * 1.2}; if (TZ.vert) main.applyOptions({handleScale: {pinch: false}}); }, {passive: true});
mainEl.addEventListener('touchmove', e => { if (!TZ || !TZ.vert || e.touches.length !== 2) return; const [a, b] = e.touches;
  const dy = Math.abs(a.clientY - b.clientY) + 1; VZ = Math.max(0.25, Math.min(3, TZ.vz * TZ.dy / dy)); applyVZ(); }, {passive: true});
mainEl.addEventListener('touchend', () => { if (TZ && TZ.vert) main.applyOptions({handleScale: {pinch: true}}); TZ = null; }, {passive: true});
const vol = main.addHistogramSeries({priceFormat: {type: 'volume'}, priceScaleId: 'vol', lastValueVisible: false, priceLineVisible: false});
main.priceScale('vol').applyOptions({scaleMargins: {top: 0.84, bottom: 0}});
vol.setData(D.t.map((t, i) => ({time: t, value: V[i] || 0, color: C[i] >= O[i] ? 'rgba(239,83,80,.4)' : 'rgba(41,98,255,.4)'})));
const lopt = (c, w, dash) => ({color: c, lineWidth: w, lineStyle: dash ? LC.LineStyle.Dotted : LC.LineStyle.Solid, priceLineVisible: false,
  lastValueVisible: false, crosshairMarkerVisible: false, priceFormat: pf, autoscaleInfoProvider: orig => (vzOn() ? null : orig())});

// 미래 봉 시각 (일목 선행스팬을 26봉 앞으로 그리기 위해)
const STEP = (() => { const d = []; for (let i = Math.max(1, N - 40); i < N; i++) d.push(D.t[i] - D.t[i - 1]); d.sort((a, b) => a - b); return d[d.length >> 1] || 86400; })();
const WEEKEND = (() => { for (let i = Math.max(0, N - 30); i < N; i++) { const w = new Date(D.t[i] * 1000).getUTCDay(); if (w === 0 || w === 6) return true; } return false; })();
const FT = (() => { const out = []; let t = D.t[N - 1]; while (out.length < 26) { t += STEP;
  if (!D.intraday && D.tf === '일' && !WEEKEND) { const w = new Date(t * 1000).getUTCDay(); if (w === 0 || w === 6) continue; } out.push(t); } return out; })();
const TX = D.t.concat(FT);
const serX = a => a.map((v, i) => v == null || !isFinite(v) ? {time: TX[i]} : {time: TX[i], value: v});

// ---------- 차트 위 그림 레이어 (일목 구름 · 매물대 형광펜 · 매물 분포) ----------
class Overlay {
  constructor() { this.cloud = null; this.zones = null; this._req = null; const self = this;
    this._view = {zOrder: () => 'bottom', renderer: () => ({draw: () => {}, drawBackground: t => self._bg(t)})}; }
  attached({chart, series, requestUpdate}) { this.chart = chart; this.series = series; this._req = requestUpdate; }
  detached() {} updateAllViews() {} paneViews() { return [this._view]; }
  update() { if (this._req) this._req(); }
  _bg(target) {
    target.useMediaCoordinateSpace(({context: ctx, mediaSize: sz}) => {
      const ts = this.chart.timeScale(), s = this.series;
      if (this.zones) {
        const z = this.zones;
        ctx.font = '600 10.5px Pretendard, sans-serif';
        z.list.forEach(r => { const y1 = s.priceToCoordinate(r.hi), y2 = s.priceToCoordinate(r.lo); if (y1 == null || y2 == null) return;
          ctx.fillStyle = r.kind === 'S' ? 'rgba(118,255,122,.10)' : r.kind === 'R' ? 'rgba(255,235,59,.13)' : 'rgba(255,171,64,.13)';
          ctx.fillRect(0, y1, sz.width, Math.max(2, y2 - y1));
          ctx.fillStyle = r.kind === 'S' ? 'rgba(118,255,122,.6)' : r.kind === 'R' ? 'rgba(255,235,59,.65)' : 'rgba(255,171,64,.65)';
          ctx.fillRect(0, y1, 3, Math.max(2, y2 - y1));
          ctx.fillText(`${r.kind === 'S' ? '지지 매물대' : r.kind === 'R' ? '저항 매물대' : '현재가 매물대'} ${(r.share * 100).toFixed(0)}%`, 8, Math.min(y2 - 3, y1 + 12)); });
        // 오른쪽 매물 분포 막대 (가격대별 거래량)
        const maxv = Math.max(...z.bins) || 1, W = sz.width * 0.16;
        z.bins.forEach((v, k) => { const y1 = s.priceToCoordinate(z.lo + (k + 1) * z.w), y2 = s.priceToCoordinate(z.lo + k * z.w); if (y1 == null || y2 == null) return;
          const w = v / maxv * W; ctx.fillStyle = k === z.poc ? 'rgba(255,171,64,.32)' : 'rgba(154,160,180,.13)';
          ctx.fillRect(sz.width - w - 2, y1 + 0.5, w, Math.max(1, y2 - y1 - 1)); });
        const yp = s.priceToCoordinate(z.lo + (z.poc + 0.5) * z.w);
        if (yp != null) { ctx.strokeStyle = 'rgba(255,171,64,.55)'; ctx.setLineDash([4, 4]); ctx.beginPath(); ctx.moveTo(0, yp); ctx.lineTo(sz.width, yp); ctx.stroke(); ctx.setLineDash([]);
          ctx.fillStyle = 'rgba(255,171,64,.9)'; ctx.fillText('POC (가장 많이 거래된 가격)', Math.max(8, sz.width * 0.84 - 150), yp - 4); }
      }
      if (this.cloud) {
        const {A, B} = this.cloud, r = ts.getVisibleLogicalRange(); if (!r) return;
        const from = Math.max(1, Math.floor(r.from) - 1), to = Math.min(TX.length - 1, Math.ceil(r.to) + 1);
        for (let i = from; i <= to; i++) {
          if (A[i] == null || B[i] == null || A[i - 1] == null || B[i - 1] == null) continue;
          const x1 = ts.timeToCoordinate(TX[i - 1]), x2 = ts.timeToCoordinate(TX[i]); if (x1 == null || x2 == null) continue;
          const a1 = s.priceToCoordinate(A[i - 1]), a2 = s.priceToCoordinate(A[i]), b1 = s.priceToCoordinate(B[i - 1]), b2 = s.priceToCoordinate(B[i]);
          if ([a1, a2, b1, b2].some(v => v == null)) continue;
          ctx.fillStyle = A[i] >= B[i] ? 'rgba(102,187,106,.2)' : 'rgba(239,83,80,.17)';
          ctx.beginPath(); ctx.moveTo(x1, a1); ctx.lineTo(x2 + 0.5, a2); ctx.lineTo(x2 + 0.5, b2); ctx.lineTo(x1, b1); ctx.closePath(); ctx.fill();
        }
      }
    });
  }
}
const overlay = new Overlay();
candle.attachPrimitive(overlay);

// 가격 위 지표 (켤 때 계산)
const OV = {
  ema20: {lbl: 'EMA20', make: () => [[ema(C, 20), '#26C6DA', 1]]},
  ema50: {lbl: 'EMA50', make: () => [[ema(C, 50), '#FF9800', 1]]},
  ema200: {lbl: 'EMA200', make: () => [[ema(C, 200), '#AB47BC', 2]]},
  bb: {lbl: '볼린저', make: () => { const m = sma(C, 20), s = stdev(C, 20);
       return [[m.map((x, i) => x == null ? null : x + 2 * s[i]), '#5D6378', 1, 1], [m, '#5D6378', 1, 1], [m.map((x, i) => x == null ? null : x - 2 * s[i]), '#5D6378', 1, 1]]; }},
  vwap: {lbl: 'VWAP', only: 'intraday', make: () => [[vwap(), '#FFD54F', 1.5]]},
  ichi: {lbl: '일목', make: () => {
       const t9 = midHL(9), k26 = midHL(26), b52 = midHL(52), A = new Array(TX.length).fill(null), B = new Array(TX.length).fill(null);
       for (let i = 0; i < N; i++) { if (t9[i] != null && k26[i] != null) A[i + 26] = (t9[i] + k26[i]) / 2; if (b52[i] != null) B[i + 26] = b52[i]; }
       const lag = new Array(N).fill(null); for (let i = 26; i < N; i++) lag[i - 26] = C[i];
       overlay.cloud = {A, B}; overlay.update();
       return [[t9, '#29B6F6', 1, 0], [k26, '#EF5350', 1.5, 0], [A, 'rgba(102,187,106,.95)', 1, 0, '', true],
               [B, 'rgba(239,83,80,.85)', 1, 0, '', true], [lag, 'rgba(206,147,216,.75)', 1, 1]]; },
       off: () => { overlay.cloud = null; overlay.update(); }},
  trend: {lbl: '추세선', make: () => autoTrend().map(t => {
       const arr = new Array(N).fill(null); [t.i, t.j, N - 1].forEach(m => arr[m] = t.base + t.slope * (m - t.i));
       return [arr, t.isLow ? '#00E676' : '#FF5252', 2, 0, t.isLow ? '지지 추세선' : '저항 추세선', false, true]; })},
};
const ovSeries = {};
function setOv(k, on) {
  (ovSeries[k] || []).forEach(s => main.removeSeries(s)); delete ovSeries[k];
  if (!on) { if (OV[k].off) OV[k].off(); return; }
  ovSeries[k] = OV[k].make().map(([arr, col, w, dash, title, future, label]) => {
    const s = main.addLineSeries({...lopt(col, w, dash), title: label ? title : '', lastValueVisible: !!label});
    s.setData(future ? serX(arr) : label ? arr.map((v, i) => v == null ? null : {time: D.t[i], value: v}).filter(Boolean) : ser(arr)); return s; });
}

// 자동 추세선: 최근 저점(지지)·고점(저항) 꼭짓점을 잇되, 그 뒤로 종가가 크게 뚫지 않고 접점이 많은 선을 고른다
function autoTrend() {
  const k = N > 1500 ? 6 : N > 400 ? 5 : 3, start = Math.max(0, N - (D.intraday ? 300 : 200)), a = atr(14), tol = (a[N - 1] || (C[N - 1] * 0.01)) * 0.4;
  const piv = (arr, low) => { const o = []; for (let i = Math.max(k, start); i < N - k; i++) { let ok = true;
      for (let j = i - k; j <= i + k && ok; j++) if (j !== i && (low ? arr[j] < arr[i] : arr[j] > arr[i])) ok = false; if (ok) o.push(i); } return o; };
  const out = [];
  [[true, L], [false, H]].forEach(([low, arr]) => {
    const pv = piv(arr, low); let best = null;
    pv.slice(-5).forEach(j => pv.forEach(i => {
      if (i >= j || j - i < 2 * k) return;
      const slope = (arr[j] - arr[i]) / (j - i); let viol = 0, touch = 0;
      for (let m = i; m < N; m++) { const lv = arr[i] + slope * (m - i); if (low ? C[m] < lv - tol : C[m] > lv + tol) viol++; }
      if (viol > Math.max(2, 0.03 * (N - i))) return;
      pv.forEach(p => { if (p >= i && Math.abs(arr[p] - (arr[i] + slope * (p - i))) <= tol) touch++; });
      // 지금 가격과 너무 먼 선(이미 의미 없는 선)은 제외
      const now = arr[i] + slope * (N - 1 - i), a0 = a[N - 1] || C[N - 1] * 0.02;
      if (Math.abs(C[N - 1] - now) > 6 * a0) return;
      const score = touch * 5 + (N - i) / 60 - (N - 1 - j) / 30 - Math.abs(C[N - 1] - now) / a0;
      if (!best || score > best.score) best = {i, j, slope, score, touch, base: arr[i], isLow: low};
    }));
    if (best) out.push(best);
  });
  return out;
}

// 매물대: 최근 구간 거래량을 가격대별로 모아, 거래가 많이 몰린 가격 구간을 형광펜 박스로
function volZones() {
  const n = Math.min(N, D.intraday ? 400 : 250), s0 = N - n; let lo = Infinity, hi = -Infinity;
  for (let i = s0; i < N; i++) { lo = Math.min(lo, L[i]); hi = Math.max(hi, H[i]); }
  const NB = 40, w = (hi - lo) / NB || 1, bins = new Array(NB).fill(0);
  for (let i = s0; i < N; i++) { const a = Math.max(0, Math.floor((L[i] - lo) / w)), b = Math.min(NB - 1, Math.floor((H[i] - lo) / w)), share = (V[i] || 0) / (b - a + 1);
    for (let k = a; k <= b; k++) bins[k] += share; }
  const tot = bins.reduce((x, y) => x + y, 0) || 1, sorted = bins.map((v, k) => [v, k]).sort((x, y) => y[0] - x[0]);
  const thr = sorted[Math.floor(NB * 0.25)][0], sel = bins.map(v => v >= thr && v > 0);
  const zones = []; let k = 0;
  while (k < NB) { if (!sel[k]) { k++; continue; } let e = k, v = 0; while (e < NB && sel[e]) { v += bins[e]; e++; }
    zones.push({lo: lo + k * w, hi: lo + e * w, share: v / tot}); k = e; }
  const px = C[N - 1];
  const list = zones.sort((x, y) => y.share - x.share).slice(0, 4).map(z => ({...z, kind: z.hi < px ? 'S' : z.lo > px ? 'R' : 'P'}));
  return {list, bins, lo, w, poc: sorted[0][1]};
}

// 매매선 · 매물대
let planLines = [];
function setPlan(on) { planLines.forEach(p => candle.removePriceLine(p)); planLines = []; if (!on) return;
  D.lines.forEach(l => planLines.push(candle.createPriceLine({price: l.price, color: l.color, lineWidth: 1, lineStyle: l.style, axisLabelVisible: true, title: l.title}))); }
function setSR(on) { overlay.zones = on ? volZones() : null; overlay.update(); }

// 마커 (신호 + 이벤트)
function setMarkers() {
  const m = [];
  if (PREF.ov.sig) D.mk.forEach(x => m.push({time: D.t[x.i], position: x.k === 'B' ? 'belowBar' : 'aboveBar', color: x.k === 'B' ? '#00E676' : '#FF1744',
    shape: x.k === 'B' ? 'arrowUp' : 'arrowDown', text: x.text}));
  if (PREF.ov.ev) D.ev.forEach(x => m.push({time: D.t[x.i], position: 'aboveBar', color: x.k === 'E' ? '#FFD54F' : x.k === 'D' ? '#26A69A' : '#CE93D8',
    shape: 'circle', text: x.k}));
  m.sort((a, b) => a.time - b.time);
  candle.setMarkers(m);
}
// 비교 (% 수익률)
const CMPCOL = ['#FFD54F', '#26C6DA', '#F06292', '#9CCC65'];
let cmpSeries = [];
function setCmp(on) {
  cmpSeries.forEach(s => main.removeSeries(s)); cmpSeries = [];
  main.priceScale('right').applyOptions({mode: on ? LC.PriceScaleMode.Percentage : (PREF.ov.log ? LC.PriceScaleMode.Logarithmic : LC.PriceScaleMode.Normal)});
  if (!on) return;
  D.cmp.forEach((c, j) => { const s = main.addLineSeries({...lopt(CMPCOL[j % 4], 2), lastValueVisible: true, title: c.name}); s.setData(ser(c.v)); cmpSeries.push(s); });
}

// ---------- 아래 패널 ----------
const PANES = {
  score: {lbl: '바닥/고점 점수', h: 120, build(ch) { const b = ch.addAreaSeries({lineColor: '#00E676', topColor: 'rgba(0,230,118,.28)', bottomColor: 'rgba(0,230,118,.02)', lineWidth: 2, priceLineVisible: false});
      b.setData(ser(D.bot)); const t = ch.addLineSeries({color: '#FF1744', lineWidth: 2, priceLineVisible: false}); t.setData(ser(D.top));
      [[60, '#00E676'], [85, '#FF1744']].forEach(([v, c]) => b.createPriceLine({price: v, color: c, lineWidth: 1, lineStyle: LC.LineStyle.Dotted, axisLabelVisible: false}));
      b.applyOptions({autoscaleInfoProvider: () => ({priceRange: {minValue: 0, maxValue: 100}})});
      return {first: b, val: i => D.bot[i], leg: i => `<span style="color:#00E676">바닥 <b>${fx(D.bot[i], 0)}</b></span> &nbsp;<span style="color:#FF1744">고점 <b>${fx(D.top[i], 0)}</b></span>`}; }},
  rsi: {lbl: 'RSI', h: 100, build(ch) { const r = rsi(14); const s = ch.addLineSeries({color: '#B388FF', lineWidth: 1.5, priceLineVisible: false}); s.setData(ser(r));
      [[70, '#FF1744'], [30, '#00E676'], [50, '#363A45']].forEach(([v, c]) => s.createPriceLine({price: v, color: c, lineWidth: 1, lineStyle: LC.LineStyle.Dotted, axisLabelVisible: false}));
      s.applyOptions({autoscaleInfoProvider: () => ({priceRange: {minValue: 0, maxValue: 100}})});
      return {first: s, val: i => r[i], leg: i => `RSI(14) <b style="color:#B388FF">${fx(r[i], 1)}</b>`}; }},
  macd: {lbl: 'MACD', h: 110, build(ch) { const m = macd(); const h = ch.addHistogramSeries({priceLineVisible: false, lastValueVisible: false});
      h.setData(m.hist.map((v, i) => v == null ? {time: D.t[i]} : {time: D.t[i], value: v, color: v >= 0 ? (i && v >= (m.hist[i - 1] ?? 0) ? 'rgba(239,83,80,.8)' : 'rgba(239,83,80,.4)') : (i && v <= (m.hist[i - 1] ?? 0) ? 'rgba(41,98,255,.8)' : 'rgba(41,98,255,.4)')}));
      const a = ch.addLineSeries({color: '#2962FF', lineWidth: 1.5, priceLineVisible: false}); a.setData(ser(m.m));
      const b = ch.addLineSeries({color: '#FF9800', lineWidth: 1.5, priceLineVisible: false}); b.setData(ser(m.sig));
      return {first: a, val: i => m.m[i], leg: i => `MACD(12,26,9) <b style="color:#2962FF">${fx(m.m[i], D.nd + 1)}</b> 시그널 <b style="color:#FF9800">${fx(m.sig[i], D.nd + 1)}</b> 히스토 <b>${fx(m.hist[i], D.nd + 1)}</b>`}; }},
  stoch: {lbl: '스토캐스틱', h: 100, build(ch) { const s = stoch(); const k = ch.addLineSeries({color: '#26C6DA', lineWidth: 1.5, priceLineVisible: false}); k.setData(ser(s.K));
      const d = ch.addLineSeries({color: '#FF9800', lineWidth: 1, priceLineVisible: false}); d.setData(ser(s.D));
      [[80, '#FF1744'], [20, '#00E676']].forEach(([v, c]) => k.createPriceLine({price: v, color: c, lineWidth: 1, lineStyle: LC.LineStyle.Dotted, axisLabelVisible: false}));
      k.applyOptions({autoscaleInfoProvider: () => ({priceRange: {minValue: 0, maxValue: 100}})});
      return {first: k, val: i => s.K[i], leg: i => `Stoch(14,3,3) %K <b style="color:#26C6DA">${fx(s.K[i], 1)}</b> %D <b style="color:#FF9800">${fx(s.D[i], 1)}</b>`}; }},
  atr: {lbl: 'ATR', h: 90, build(ch) { const a = atr(14); const s = ch.addLineSeries({color: '#FFB74D', lineWidth: 1.5, priceLineVisible: false, priceFormat: pf}); s.setData(ser(a));
      return {first: s, val: i => a[i], leg: i => `ATR(14) <b style="color:#FFB74D">${fx(a[i], D.nd)}</b> (${a[i] && C[i] ? (a[i] / C[i] * 100).toFixed(2) : '-'}%)`}; }},
  vol: {lbl: '거래량', h: 90, build(ch) { const s = ch.addHistogramSeries({priceFormat: {type: 'volume'}, priceLineVisible: false});
      s.setData(D.t.map((t, i) => ({time: t, value: V[i] || 0, color: C[i] >= O[i] ? 'rgba(239,83,80,.6)' : 'rgba(41,98,255,.6)'})));
      const ma = sma(V, 20); const m = ch.addLineSeries({color: '#FFD54F', lineWidth: 1, priceLineVisible: false}); m.setData(ser(ma));
      return {first: s, val: i => V[i], leg: i => `거래량 <b>${fvol(V[i])}</b> · 20일 평균 <b style="color:#FFD54F">${fvol(ma[i])}</b> (${ma[i] ? (V[i] / ma[i]).toFixed(1) : '-'}배)`}; }},
};
const charts = [main], panes = {};
const wrap = document.getElementById('wrap');
function addPane(k) {
  if (panes[k]) return;
  const el = document.createElement('div'); el.className = 'pane'; el.style.height = (MOBILE ? Math.round(PANES[k].h * 0.8) : PANES[k].h) + 'px';
  const lg = document.createElement('div'); lg.className = 'legend'; el.appendChild(lg);
  const x = document.createElement('button'); x.className = 'x'; x.textContent = '✕'; x.onclick = () => togglePane(k, false); el.appendChild(x);
  wrap.appendChild(el);
  const ch = LC.createChart(el, {...base, layout: {...base.layout, attributionLogo: false}, timeScale: {...base.timeScale, visible: false}, rightPriceScale: {borderColor: '#2A2E39', minimumWidth: 64, scaleMargins: {top: 0.12, bottom: 0.06}}});
  const info = PANES[k].build(ch); axisTouch(ch, el);
  panes[k] = {el, ch, lg, ...info}; charts.push(ch);
  ch.timeScale().subscribeVisibleLogicalRangeChange(r => syncFrom(ch, r));
  ch.subscribeCrosshairMove(p => crossFrom(ch, p));
  const r = main.timeScale().getVisibleLogicalRange(); if (r) ch.timeScale().setVisibleLogicalRange(r);
  lg.innerHTML = info.leg(N - 1);
}
function removePane(k) { const p = panes[k]; if (!p) return; charts.splice(charts.indexOf(p.ch), 1); p.ch.remove(); p.el.remove(); delete panes[k]; }
function togglePane(k, on) {
  on ? addPane(k) : removePane(k);
  PREF.panels = Object.keys(panes); savePref();
  const b = document.querySelector(`[data-p="${k}"]`); if (b) b.classList.toggle('on', on);
}
// 시간축 · 십자선 동기화
let lock = false;
function syncFrom(src, r) { if (lock || !r) return; lock = true; charts.forEach(c => { if (c !== src) c.timeScale().setVisibleLogicalRange(r); }); lock = false; }
main.timeScale().subscribeVisibleLogicalRangeChange(r => syncFrom(main, r));
function crossFrom(src, p) {
  const i = p && p.time != null ? IDX.get(p.time) : null;
  charts.forEach(c => { if (c === src) return; const pn = Object.values(panes).find(x => x.ch === c), tgt = c === main ? candle : pn?.first;
    if (!tgt) return; if (i == null) { c.clearCrosshairPosition(); return; }
    const v = c === main ? C[i] : pn.val(i); if (v == null) { c.clearCrosshairPosition(); return; }
    try { c.setCrosshairPosition(v, p.time, tgt); } catch (e) {} });
  legends(i);
}

// ---------- 범례 · 툴팁 ----------
const IDX = new Map(D.t.map((t, i) => [t, i]));
const fx = (v, d) => v == null || !isFinite(v) ? '-' : Number(v).toLocaleString(undefined, {minimumFractionDigits: d, maximumFractionDigits: d});
const f = v => fx(v, D.nd);
const fvol = v => v == null ? '-' : v >= 1e9 ? (v / 1e9).toFixed(2) + 'B' : v >= 1e6 ? (v / 1e6).toFixed(2) + 'M' : v >= 1e4 ? (v / 1e3).toFixed(1) + 'K' : Math.round(v).toLocaleString();
function money(v) { if (v == null || !isFinite(v)) return '-'; const c = D.cur;
  if (c === 'KRW') return v >= 1e12 ? (v / 1e12).toFixed(2) + '조원' : (v / 1e8).toFixed(0) + '억원';
  if (c === 'JPY') return v >= 1e12 ? (v / 1e12).toFixed(2) + '조엔' : (v / 1e8).toFixed(1) + '억엔';
  const sym = {USD: '$', CNY: '¥', HKD: 'HK$'}[c] || ''; return v >= 1e9 ? sym + (v / 1e9).toFixed(2) + 'B' : v >= 1e6 ? sym + (v / 1e6).toFixed(1) + 'M' : sym + Math.round(v).toLocaleString(); }
const WK = ['일', '월', '화', '수', '목', '금', '토'];
function dstr(t) { const d = new Date(t * 1000), s = d.toISOString(); if (D.intraday) return s.slice(0, 16).replace('T', ' ') + ` (${WK[d.getUTCDay()]})`;
  if (D.tf === '월') return s.slice(0, 7); return s.slice(0, 10) + ` (${WK[d.getUTCDay()]})`; }
const SIG = new Map(D.mk.map(m => [m.i, m])), EVI = new Map(); D.ev.forEach(e => EVI.set(e.i, (EVI.get(e.i) || []).concat([e])));
const E50 = ema(C, 50), E200 = ema(C, 200);
function legends(i) {
  if (i == null) i = N - 1;
  const prev = i > 0 ? C[i - 1] : O[i], ch = (C[i] / prev - 1) * 100, cls = ch >= 0 ? 'up' : 'dn';
  let cm = '';
  if (cmpSeries.length) cm = '<br>' + D.cmp.map((c, j) => `<span style="color:${CMPCOL[j % 4]}">${c.name}</span>`).join(' · ') + ' <span style="color:#5D6378">(% 비교)</span>';
  document.getElementById('lg').innerHTML = `<b style="color:#9AA0B4">${D.tf}${PREF.ov.ha ? ' · 하이킨아시' : ''}</b> 시 <b>${f(O[i])}</b> 고 <b>${f(H[i])}</b> 저 <b>${f(L[i])}</b> 종 <b class="${cls}">${f(C[i])}</b> <span class="${cls}">${ch >= 0 ? '+' : ''}${ch.toFixed(2)}%</span>${cm}`;
  Object.values(panes).forEach(p => p.lg.innerHTML = p.leg(i));
}
const tip = document.getElementById('tip');
function showTip(p) {
  if (!p.time || !p.point || p.point.x < 0 || p.point.y < 0) { tip.style.display = 'none'; return; }
  const i = IDX.get(p.time); if (i == null) { tip.style.display = 'none'; return; }
  const prev = i > 0 ? C[i - 1] : O[i], ch = (C[i] / prev - 1) * 100, cls = ch >= 0 ? 'up' : 'dn', sg = ch >= 0 ? '+' : '';
  const col = x => x >= 0 ? '#ef5350' : '#5B9CFF', amt = V[i] != null ? V[i] * (O[i] + H[i] + L[i] + C[i]) / 4 : null;
  const b = D.bot[i], t = D.top[i], s = SIG.get(i), evs = EVI.get(i) || [];
  const scol = x => x >= 70 ? '#00C853' : x >= 60 ? '#64DD17' : x >= 40 ? '#FFD600' : '#9AA0B4';
  tip.innerHTML = `<div class="d">${dstr(D.t[i])}</div><table>
    <tr><td>시가</td><td class="v" style="color:${col(O[i] - prev)}">${f(O[i])}</td></tr>
    <tr><td>고가</td><td class="v" style="color:${col(H[i] - prev)}">${f(H[i])}</td></tr>
    <tr><td>저가</td><td class="v" style="color:${col(L[i] - prev)}">${f(L[i])}</td></tr>
    <tr><td>종가</td><td class="v ${cls}">${f(C[i])}</td></tr>
    <tr><td>전봉대비</td><td class="v ${cls}">${sg}${f(C[i] - prev)} (${sg}${ch.toFixed(2)}%)</td></tr>
    <tr><td>변동폭</td><td class="v">${((H[i] / L[i] - 1) * 100).toFixed(2)}%</td></tr>
    <tr><td>거래량</td><td class="v">${fvol(V[i])}</td></tr><tr><td>거래대금</td><td class="v">${money(amt)}</td></tr></table><div class="hr"></div><table>
    <tr><td>EMA50 / EMA200</td><td class="v">${f(E50[i])} / ${f(E200[i])}</td></tr>
    ${b != null ? `<tr><td>바닥 점수</td><td class="v" style="color:${scol(b)}">${b.toFixed(0)}</td></tr>` : ''}
    ${t != null ? `<tr><td>고점 점수</td><td class="v" style="color:${t >= 70 ? '#FF1744' : t >= 55 ? '#FF9100' : '#9AA0B4'}">${t.toFixed(0)}</td></tr>` : ''}</table>
    ${s ? `<div class="sig" style="color:${s.k === 'B' ? '#00E676' : '#FF1744'}">${s.k === 'B' ? '▲ BOTTOM 신호' : '▼ TOP 신호'} ${s.text.slice(2)}</div>` : ''}
    ${evs.map(e => `<div class="sig" style="color:${e.k === 'E' ? '#FFD54F' : e.k === 'D' ? '#26A69A' : '#CE93D8'}">● ${e.text}</div>`).join('')}`;
  tip.style.display = 'block';
  const W = mainEl.clientWidth, Hh = mainEl.clientHeight, w = tip.offsetWidth, h = tip.offsetHeight;
  let x = p.point.x + 18, y = p.point.y + 14;
  if (x + w > W - 70) x = p.point.x - w - 18;
  if (y + h > Hh - 30) y = Math.max(4, Hh - h - 30);
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
}
main.subscribeCrosshairMove(p => { crossFrom(main, p); if (!DRAWMODE) showTip(p); else tip.style.display = 'none'; });

// ---------- 그리기 (수평선) ----------
let DRAWMODE = null, drawn = [];
const toast = document.getElementById('toast');
const say = (m) => { toast.textContent = m; toast.style.display = m ? 'block' : 'none'; };
function nearestTime(t) { let lo = 0, hi = N - 1; if (t <= D.t[0]) return D.t[0]; if (t >= D.t[N - 1]) return D.t[N - 1];
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (D.t[m] <= t) lo = m; else hi = m; } return (t - D.t[lo] <= D.t[hi] - t) ? D.t[lo] : D.t[hi]; }
function renderDrawings() {
  drawn.forEach(o => candle.removePriceLine(o)); drawn = [];
  DRAW.filter(d => d.type === 'h').forEach(d => drawn.push(candle.createPriceLine({price: d.p, color: '#FFD54F', lineWidth: 1,
    lineStyle: LC.LineStyle.Dashed, axisLabelVisible: true, title: '✎'})));
}
main.subscribeClick(p => {
  if (DRAWMODE !== 'h' || !p.point) return;
  const pr = candle.coordinateToPrice(p.point.y); if (pr == null) return;
  DRAW = DRAW.filter(d => d.type === 'h'); DRAW.push({type: 'h', p: +pr.toFixed(D.nd + 2)}); LS.set(DKEY, DRAW); setDrawMode(null); renderDrawings();
});
function setDrawMode(m) {
  DRAWMODE = m;
  document.querySelectorAll('[data-d]').forEach(b => b.classList.toggle('on', b.dataset.d === m));
  say(m === 'h' ? '수평선: 차트에서 가격을 클릭하세요' : '');
  main.applyOptions({handleScroll: {pressedMouseMove: !m, mouseWheel: true, horzTouchDrag: !m}});
}

// ---------- 버튼 ----------
const bar1 = document.getElementById('bar1'), bar2 = document.getElementById('bar2');
const mkBtn = (parent, txt, attrs, on, fn, cls) => { const b = document.createElement('button'); b.textContent = txt; if (cls) b.className = cls;
  Object.entries(attrs || {}).forEach(([k, v]) => b.dataset[k] = v); if (on) b.classList.add('on'); b.onclick = () => fn(b); parent.appendChild(b); return b; };
const lbl = (p, t) => { const s = document.createElement('span'); s.className = 'lbl'; s.textContent = t; p.appendChild(s); };
const sep = p => { const s = document.createElement('span'); s.className = 'sep'; p.appendChild(s); };
// 기간
const span = (D.t[N - 1] - D.t[0]) / 86400;
const RANGES = [['1일', 1], ['5일', 5], ['1개월', 31], ['3개월', 92], ['6개월', 183], ['1년', 366], ['3년', 1096], ['5년', 1827], ['전체', 0]];
const RPAD = () => PREF.ov.ichi ? 28 : 5;
function range(days) { if (!days) { main.timeScale().setVisibleLogicalRange({from: 0, to: N + RPAD()}); return; }
  const from = D.t[N - 1] - days * 86400; let i = D.t.findIndex(t => t >= from); if (i < 0) i = 0;
  main.timeScale().setVisibleLogicalRange({from: Math.max(0, i - 0.5), to: N + RPAD()}); }
const minDays = D.intraday ? 0 : D.tf === '일' ? 20 : D.tf === '주' ? 150 : 700;
RANGES.forEach(([t, d]) => { if (d && (d < minDays || d > span * 1.05)) return;
  mkBtn(bar1, t, {r: d}, false, b => { document.querySelectorAll('[data-r]').forEach(x => x.classList.remove('on')); b.classList.add('on'); range(+b.dataset.r); }); });
sep(bar1);
// 가격 지표
lbl(bar1, '캔들');
mkBtn(bar1, '하이킨아시', {}, PREF.ov.ha, b => { PREF.ov.ha = !PREF.ov.ha; savePref(); setHA(PREF.ov.ha); }).id = 'bHA';
sep(bar1); lbl(bar1, '지표');
Object.entries(OV).forEach(([k, o]) => { if (o.only === 'intraday' && !D.intraday) return;
  mkBtn(bar1, o.lbl, {o: k}, PREF.ov[k], b => { b.classList.toggle('on'); PREF.ov[k] = b.classList.contains('on'); savePref(); setOv(k, PREF.ov[k]); }); });
mkBtn(bar1, '매물대', {}, PREF.ov.sr, b => { b.classList.toggle('on'); PREF.ov.sr = b.classList.contains('on'); savePref(); setSR(PREF.ov.sr); });
if (D.lines.length) mkBtn(bar1, '매매선', {}, PREF.ov.plan, b => { b.classList.toggle('on'); PREF.ov.plan = b.classList.contains('on'); savePref(); setPlan(PREF.ov.plan); });
mkBtn(bar1, '신호', {}, PREF.ov.sig, b => { b.classList.toggle('on'); PREF.ov.sig = b.classList.contains('on'); savePref(); setMarkers(); });
if (D.ev.length) mkBtn(bar1, '이벤트', {}, PREF.ov.ev, b => { b.classList.toggle('on'); PREF.ov.ev = b.classList.contains('on'); savePref(); setMarkers(); });
mkBtn(bar1, '로그', {}, PREF.ov.log, b => { b.classList.toggle('on'); PREF.ov.log = b.classList.contains('on'); savePref(); if (!cmpSeries.length) setCmp(false); });
// 아래 패널
lbl(bar2, '패널');
Object.entries(PANES).forEach(([k, p]) => { if (k === 'score' && !D.bot.length) return; mkBtn(bar2, p.lbl, {p: k}, false, () => togglePane(k, !panes[k])); });
sep(bar2); lbl(bar2, '세로');
mkBtn(bar2, '＋ 확대', {}, false, () => vzoom(0.8));
mkBtn(bar2, '－ 축소', {}, false, () => vzoom(1.25));
mkBtn(bar2, '▲', {}, false, () => vpan(0.12));
mkBtn(bar2, '▼', {}, false, () => vpan(-0.12));
mkBtn(bar2, '↕ 자동', {}, false, () => { VZ = 1; VOFF = 0; applyVZ(); }).id = 'bVZ';
sep(bar2); mkBtn(bar2, '⤢ 맞춤', {}, false, () => { VZ = 1; VOFF = 0; applyVZ(); main.timeScale().fitContent(); });

// ---------- 시작 ----------
Object.keys(OV).forEach(k => { if (PREF.ov[k] && !(OV[k].only === 'intraday' && !D.intraday)) setOv(k, true); });
setPlan(PREF.ov.plan); setSR(PREF.ov.sr); setMarkers(); setCmp(false); setHA(!!PREF.ov.ha);
[...new Set(['score'].concat(PREF.panels || []))].forEach(k => { if (PANES[k] && !(k === 'score' && !D.bot.length)) addPane(k); });  // 바닥/고점 점수는 항상 기본 표시
document.querySelectorAll('[data-p]').forEach(b => b.classList.toggle('on', !!panes[b.dataset.p]));
const dd = D.days || (D.intraday ? 5 : 366);
range(dd > span ? 0 : dd);
const rb = [...document.querySelectorAll('[data-r]')].find(b => +b.dataset.r === dd); if (rb) rb.classList.add('on');
legends();
mainEl.addEventListener('dblclick', () => { if (!DRAWMODE) main.timeScale().fitContent(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') setDrawMode(null); });
// 버튼 줄도 마우스로 끌어서 가로 이동
[bar1, bar2].forEach(el => { let d = false, x0 = 0, s0 = 0;
  el.addEventListener('mousedown', e => { d = true; x0 = e.pageX; s0 = el.scrollLeft; });
  window.addEventListener('mouseup', () => d = false);
  el.addEventListener('mousemove', e => { if (d) el.scrollLeft = s0 - (e.pageX - x0); }); });
</script></body></html>"""

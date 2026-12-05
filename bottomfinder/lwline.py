"""시계열 선 차트 — TradingView 오픈소스 Lightweight Charts(4.2.3) 로 그리는 확대/축소 가능한 선·영역 차트.

매크로·심리 지표(연준 순유동성, 하이일드 스프레드, 장단기 금리차, MOVE/VIX, 브레드스 …)용.
- 끌기 = 좌우 이동, 휠·두 손가락 벌리기 = 시간 확대/축소
- 오른쪽(왼쪽) 가격축을 누른 채 위아래로 끌기 = 세로 확대/축소, 가격축 더블클릭 = 원래대로
- 휴대폰: 한 손가락 위아래 쓸기는 페이지 스크롤, 좌우 끌기는 차트 이동, 두 손가락을 위아래로 벌리면 세로 확대
- 버튼: 기간(1개월~전체, 데이터 길이 안의 것만) · 세로 ＋/－/↕ 자동 · ⤢ 맞춤
- 여러 선 · 두 번째(왼쪽) 축 · 수평 기준선 · 띠(band) · 세로 기준선 · 십자선 위치 값 범례 · 마지막 값 라벨

사용
    from bottomfinder import lwline as LW
    LW.render([{"name": "HY 스프레드", "data": s, "color": "#AB47BC"}], title="하이일드 스프레드 (%p)",
              key="hy", hlines=[(0, "#FF1744", "0")])

series dict 키
    name, data(pd.Series: DatetimeIndex → float), color, width(기본 2),
    area(bool), priceScale('right'|'left'), style('solid'|'dash'|'dot'), suffix(값 뒤 단위, 예 '%' '조'),
    nd(표시 소수점, 생략 시 자동), points(bool, 점 표시)
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

LIB = "https://unpkg.com/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"
_GAP_MIN = 5        # NaN 이 이만큼 이상 이어지면 선을 끊는다 (짧은 휴장 차이는 이어 그림)
RANGE_DAYS = {"1M": 31, "3M": 92, "6M": 183, "1Y": 366, "3Y": 1096, "5Y": 1827, "ALL": 0, "전체": 0}


def _clean(s) -> pd.Series:
    s = pd.Series(s).copy()
    idx = pd.DatetimeIndex(pd.to_datetime(s.index))
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    s.index = idx
    s = pd.to_numeric(s, errors="coerce").astype(float)
    s = s[~s.index.isna()]
    s = s[~s.index.duplicated(keep="last")].sort_index()
    s = s.replace([np.inf, -np.inf], np.nan)
    ok = np.flatnonzero(s.notna().to_numpy())
    if not len(ok):
        return s.iloc[:0]
    return s.iloc[ok[0]: ok[-1] + 1]


def _points(s: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """(epoch 초, 값) — 짧은 NaN 구간은 건너뛰고, 긴 NaN 구간은 한 점(NaN)만 남겨 선을 끊는다."""
    t = np.asarray((s.index - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1), dtype=np.int64)
    v = s.to_numpy(dtype=float)
    keep = np.isfinite(v)
    nan = ~keep
    i, n = 0, len(v)
    while i < n:
        if nan[i]:
            j = i
            while j < n and nan[j]:
                j += 1
            if j - i >= _GAP_MIN:
                keep[i] = True          # 끊김 표시용 빈 점 하나
            i = j
        else:
            i += 1
    return t[keep], v[keep]


def _auto_nd(v: np.ndarray) -> int:
    f = v[np.isfinite(v)]
    if not len(f):
        return 2
    mag = float(np.nanmax(np.abs(f)))
    if mag <= 0:
        return 2
    return int(min(4, max(0, 2 - math.floor(math.log10(mag)))))


def _delta(a: list[int]) -> list[int]:
    return [a[0]] + [a[k] - a[k - 1] for k in range(1, len(a))] if a else []


def build(series: list[dict], *, title: str = "", height: int = 300, key: str = "lw",
          hlines=(), percent: bool = False, area_first: bool = False, default_range: str = "1Y",
          vlines=(), bands=()) -> str | None:
    """HTML 문자열. 그릴 데이터가 없으면 None.
    hlines: (값, 색, 라벨[, 'left'|'right']) — 라벨 생략 가능
    vlines: (날짜, 색, 라벨) — 세로 점선 (예: FOMC 회의일)
    bands : (아래값, 위값, rgba 색[, 'left'|'right']) — 가로 띠 (예: 목표금리 범위)"""
    prepared = []
    for k, sd in enumerate(series or []):
        if isinstance(sd, pd.Series):
            sd = {"name": str(sd.name or ""), "data": sd}
        if sd.get("data") is None:
            continue
        s = _clean(sd["data"])
        if s.notna().sum() < 2:
            continue
        t, v = _points(s)
        prepared.append((sd, t, v, k))
    if not prepared:
        return None

    all_t = np.unique(np.concatenate([t for _, t, _, _ in prepared]))
    unit = 86400 if bool(np.all(all_t % 86400 == 0)) else 1
    T = (all_t // unit).astype(np.int64)
    pos = {int(x): i for i, x in enumerate(all_t)}

    out = []
    for sd, t, v, k in prepared:
        nd = int(sd["nd"]) if sd.get("nd") is not None else _auto_nd(v)
        store = min(nd + 2, 8)
        vals = [None if not np.isfinite(x) else round(float(x), store) for x in v]
        idx = [pos[int(x)] for x in t]
        ps = "left" if sd.get("priceScale") == "left" else "right"
        out.append({
            "n": str(sd.get("name", "")), "c": sd.get("color") or "#42A5F5", "w": float(sd.get("width") or 2),
            "a": bool(sd.get("area", area_first and k == prepared[0][3])), "ps": ps,
            "st": {"dash": 2, "dot": 1}.get(str(sd.get("style", "")), 0),
            "sx": sd.get("suffix", "%" if percent else ""), "nd": nd, "pt": bool(sd.get("points")),
            "i": None if len(idx) == len(T) else _delta(idx), "v": vals,
        })

    def _hl(h):
        h = tuple(h)
        return {"p": float(h[0]), "c": h[1] if len(h) > 1 else "#5D6378", "l": str(h[2]) if len(h) > 2 and h[2] is not None else "",
                "ps": h[3] if len(h) > 3 else "right"}

    vl = []
    for x in vlines or ():
        x = tuple(x)
        ts = pd.Timestamp(x[0])
        if ts.tzinfo is not None:
            ts = ts.tz_localize(None)
        vl.append({"t": int((ts - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)),
                   "c": x[1] if len(x) > 1 else "#3A4050", "l": str(x[2]) if len(x) > 2 else ""})
    bd = []
    for b in bands or ():
        b = tuple(b)
        bd.append({"lo": float(min(b[0], b[1])), "hi": float(max(b[0], b[1])), "c": b[2] if len(b) > 2 else "rgba(41,98,255,.10)",
                   "ps": b[3] if len(b) > 3 else "right"})

    data = {"u": unit, "t": _delta([int(x) for x in T]), "s": out, "hl": [_hl(h) for h in hlines or () if h is not None],
            "vl": vl, "bd": bd, "key": key, "rng": RANGE_DAYS.get(str(default_range).upper(), RANGE_DAYS.get(default_range, 366))}
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    ttl = (str(title).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    return (_HTML.replace("__LIB__", LIB).replace("__H__", str(int(height))).replace("__TITLE__", ttl)
            .replace("__TTLDISP__", "block" if title else "none").replace("__DATA__", payload))


def render(series: list[dict], *, title: str = "", height: int = 300, key: str, hlines=(), percent: bool = False,
           area_first: bool = False, default_range: str = "1Y", vlines=(), bands=()) -> bool:
    """Streamlit 에 차트를 그린다 (현재 컨테이너 — `with col:` 안에서 호출). 그릴 데이터가 없으면 안내만 하고 False."""
    import streamlit as st
    import streamlit.components.v1 as components
    html = build(series, title=title, height=height, key=key, hlines=hlines, percent=percent, area_first=area_first,
                 default_range=default_range, vlines=vlines, bands=bands)
    if html is None:
        st.caption(f"{title or '차트'} — 데이터 없음")
        return False
    components.html(html, height=int(height) + 2)
    return True


_HTML = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<script src="__LIB__"></script>
<style>
 html,body{margin:0;padding:0;background:transparent;font-family:'Pretendard Variable',Pretendard,-apple-system,'Segoe UI',sans-serif;color:#D1D4DC;overflow:hidden}
 .wrap{border:1px solid #23283A;border-radius:12px;overflow:hidden;background:#131722;height:__H__px;display:flex;flex-direction:column;box-sizing:border-box}
 .ttl{display:__TTLDISP__;font-size:13px;font-weight:800;color:#E6E8EE;padding:7px 10px 0 10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:none}
 .bar{display:flex;gap:2px;align-items:center;padding:4px 6px;border-bottom:1px solid #1E2230;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;flex:none}
 .bar::-webkit-scrollbar{display:none}
 .bar button{background:transparent;border:1px solid transparent;color:#9AA0B4;font-size:11.5px;font-weight:700;padding:3px 7px;border-radius:6px;cursor:pointer;white-space:nowrap;font-family:inherit;touch-action:manipulation}
 .bar button:hover{background:#1E2230;color:#fff}
 .bar button.on{background:#1E2A4A;color:#fff;border-color:#2962FF}
 .sep{width:1px;height:16px;background:#2A2E39;margin:0 3px;flex:none}
 #main{flex:1 1 auto;position:relative;min-height:80px}
 .legend{position:absolute;left:8px;top:4px;z-index:5;font-size:11.5px;pointer-events:none;line-height:1.45;text-shadow:0 0 3px #131722,0 0 3px #131722;max-width:calc(100% - 90px)}
 .legend .d{color:#8B90A0;font-weight:700;margin-right:6px}
 .legend .it{white-space:nowrap;margin-right:9px;display:inline-block}
 .legend .sw{display:inline-block;width:9px;height:3px;border-radius:2px;vertical-align:middle;margin-right:4px}
 .legend b{color:#fff;font-variant-numeric:tabular-nums}
 @media (max-width:640px){ .legend{font-size:10.5px} .bar button{padding:3px 6px;font-size:11px} .ttl{font-size:12.5px} }
</style></head><body><div class="wrap" id="wrap">
<div class="ttl" title="__TITLE__">__TITLE__</div>
<div class="bar" id="bar"></div>
<div id="main"><div class="legend" id="lg"></div></div>
</div>
<script>
(function () {
const D = __DATA__;
const LC = LightweightCharts;
const MOBILE = window.innerWidth < 640;
const T = []; { let a = 0; D.t.forEach((d, k) => { a = k ? a + d : d; T.push(a * D.u); }); }
const N = T.length;
const S = D.s.map(s => { let idx;
  if (s.i == null) idx = T.map((_, k) => k); else { idx = []; let a = 0; s.i.forEach((d, k) => { a = k ? a + d : d; idx.push(a); }); }
  return Object.assign({}, s, {idx, tt: idx.map(k => T[k])}); });
const HASLEFT = S.some(s => s.ps === 'left');
const fx = (v, d) => v == null || !isFinite(v) ? '-' : Number(v).toLocaleString('ko-KR', {minimumFractionDigits: d, maximumFractionDigits: d});
const rgba = (c, a) => { const m = /^#([0-9a-f]{6})$/i.exec(c || ''); if (!m) return c; const n = parseInt(m[1], 16);
  return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`; };
const scaleOpt = {borderColor: '#2A2E39', minimumWidth: MOBILE ? 48 : 58, scaleMargins: {top: 0.12, bottom: 0.08}};
const el = document.getElementById('main');
const ch = LC.createChart(el, {
  layout: {background: {type: 'solid', color: '#131722'}, textColor: '#9AA0B4', fontSize: MOBILE ? 10 : 11,
           fontFamily: "'Pretendard Variable',Pretendard,-apple-system,'Segoe UI',sans-serif"},
  grid: {vertLines: {color: '#1A1E2A'}, horzLines: {color: '#1A1E2A'}},
  crosshair: {mode: LC.CrosshairMode.Normal, vertLine: {color: '#5D6378', labelBackgroundColor: '#2A2E39'}, horzLine: {color: '#5D6378', labelBackgroundColor: '#2A2E39'}},
  rightPriceScale: Object.assign({visible: true}, scaleOpt), leftPriceScale: Object.assign({visible: HASLEFT}, scaleOpt),
  timeScale: {borderColor: '#2A2E39', timeVisible: D.u === 1, secondsVisible: false, rightOffset: 3, minBarSpacing: 0.05},
  handleScroll: {mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false},
  handleScale: {mouseWheel: true, pinch: true, axisPressedMouseMove: {time: true, price: true}, axisDoubleClickReset: {time: true, price: true}},
  autoSize: true, localization: {locale: 'ko-KR', dateFormat: 'yyyy-MM-dd'},
});

// ---------- 세로 확대 (가격축 범위를 직접 계산: 보이는 구간 · 같은 축의 모든 선 · 가까운 기준선) ----------
let VZ = 1, VOFF = 0;
const vzOn = () => VZ !== 1 || VOFF !== 0;
const lb = (a, x) => { let lo = 0, hi = a.length; while (lo < hi) { const m = (lo + hi) >> 1; if (a[m] < x) lo = m + 1; else hi = m; } return lo; };
function scaleRange(ps) {
  const vr = ch.timeScale().getVisibleRange(); if (!vr) return null;
  let lo = Infinity, hi = -Infinity;
  S.forEach(s => { if (s.ps !== ps) return; const a = Math.max(0, lb(s.tt, vr.from) - 1), b = Math.min(s.tt.length - 1, lb(s.tt, vr.to + 1));
    for (let j = a; j <= b; j++) { const v = s.v[j]; if (v != null) { if (v < lo) lo = v; if (v > hi) hi = v; } } });
  if (!isFinite(lo)) return null;
  const ext = Math.max(hi - lo, Math.abs(hi) * 0.02, 1e-9) * 0.35;
  D.hl.concat(D.bd.map(b => ({p: b.lo, ps: b.ps})), D.bd.map(b => ({p: b.hi, ps: b.ps}))).forEach(h => {
    if ((h.ps || 'right') === ps && h.p >= lo - ext && h.p <= hi + ext) { lo = Math.min(lo, h.p); hi = Math.max(hi, h.p); } });
  if (hi === lo) { const d = Math.abs(hi) * 0.01 || 1; lo -= d; hi += d; }
  if (vzOn()) { const mid = (lo + hi) / 2 + VOFF * (hi - lo), half = (hi - lo) / 2 * VZ; lo = mid - half; hi = mid + half; }
  return {priceRange: {minValue: lo, maxValue: hi}};
}

// ---------- 선 ----------
const FIRST = {};
S.forEach(s => {
  const pf = {type: 'custom', minMove: Math.pow(10, -s.nd), formatter: v => fx(v, s.nd) + s.sx};
  const common = {priceScaleId: s.ps, lineWidth: s.w, lineStyle: s.st, priceFormat: pf, priceLineVisible: false, lastValueVisible: true,
    crosshairMarkerRadius: 3, pointMarkersVisible: s.pt, title: ''};
  const first = !FIRST[s.ps];
  common.autoscaleInfoProvider = first ? (() => scaleRange(s.ps)) : (() => null);
  const api = s.a ? ch.addAreaSeries(Object.assign(common, {lineColor: s.c, topColor: rgba(s.c, 0.28), bottomColor: rgba(s.c, 0.02)}))
                  : ch.addLineSeries(Object.assign(common, {color: s.c}));
  api.setData(s.idx.map((k, j) => s.v[j] == null ? {time: T[k]} : {time: T[k], value: s.v[j]}));
  s.api = api; if (first) FIRST[s.ps] = s;
});
D.hl.forEach(h => { const s = FIRST[h.ps] || FIRST.right || FIRST.left; if (!s) return;
  s.api.createPriceLine({price: h.p, color: h.c, lineWidth: 1, lineStyle: LC.LineStyle.Dashed, axisLabelVisible: !!h.l, title: h.l}); });

// ---------- 띠 · 세로 기준선 (배경 그림) ----------
class Bg {
  constructor() { const self = this; this._v = {zOrder: () => 'bottom', renderer: () => ({draw: () => {}, drawBackground: t => self._draw(t)})}; }
  attached(p) { this.req = p.requestUpdate; } detached() {} updateAllViews() {} paneViews() { return [this._v]; }
  _draw(target) {
    target.useMediaCoordinateSpace(({context: ctx, mediaSize: sz}) => {
      D.bd.forEach(b => { const s = FIRST[b.ps] || FIRST.right || FIRST.left; const y1 = s.api.priceToCoordinate(b.hi), y2 = s.api.priceToCoordinate(b.lo);
        if (y1 == null || y2 == null) return; ctx.fillStyle = b.c; ctx.fillRect(0, Math.min(y1, y2), sz.width, Math.max(1, Math.abs(y2 - y1))); });
      if (!D.vl.length || N < 1) return;
      const ts = ch.timeScale(), step = N > 1 ? T[N - 1] - T[N - 2] : 86400;
      ctx.font = '600 10px Pretendard, sans-serif'; ctx.setLineDash([3, 4]); ctx.lineWidth = 1;
      const step0 = N > 1 ? T[1] - T[0] : 86400;
      D.vl.forEach(v => { const i = lb(T, v.t); let lg;   // 날짜 → (보간한) 논리 위치
        if (v.t <= T[0]) lg = (v.t - T[0]) / step0; else if (i >= N) lg = N - 1 + (v.t - T[N - 1]) / step;
        else lg = i - 1 + (v.t - T[i - 1]) / (T[i] - T[i - 1]);
        const x = ts.logicalToCoordinate(lg); if (x == null || x < 0 || x > sz.width) return;
        ctx.strokeStyle = v.c; ctx.beginPath(); ctx.moveTo(Math.round(x) + 0.5, 0); ctx.lineTo(Math.round(x) + 0.5, sz.height); ctx.stroke();
        if (v.l) { ctx.fillStyle = v.c; ctx.fillText(v.l, x + 3, sz.height - 4); } });
      ctx.setLineDash([]);
    });
  }
}
if (D.bd.length || D.vl.length) S[0].api.attachPrimitive(new Bg());

// ---------- 범례 (십자선 위치 값, 없으면 마지막 값) ----------
const lg = document.getElementById('lg');
const dstr = t => { const s = new Date(t * 1000).toISOString(); return D.u === 1 && !s.endsWith('T00:00:00.000Z') ? s.slice(0, 16).replace('T', ' ') : s.slice(0, 10); };
function valAt(s, t) { let j = lb(s.tt, t + 1) - 1; if (j < 0) return null; return s.v[j]; }
function legend(t) {
  const tt = t == null ? T[N - 1] : t;
  lg.innerHTML = `<span class="d">${dstr(tt)}</span>` + S.map(s => {
    const v = t == null ? (() => { for (let j = s.v.length - 1; j >= 0; j--) if (s.v[j] != null) return s.v[j]; return null; })() : valAt(s, t);
    return `<span class="it"><span class="sw" style="background:${s.c}"></span>${s.n ? s.n + ' ' : ''}<b>${fx(v, s.nd)}${v == null ? '' : s.sx}</b></span>`; }).join('');
}
ch.subscribeCrosshairMove(p => legend(p && p.time != null && p.point && p.point.x >= 0 ? p.time : null));
legend(null);

// ---------- 버튼 ----------
const bar = document.getElementById('bar');
const mk = (txt, fn, cls) => { const b = document.createElement('button'); b.textContent = txt; if (cls) b.className = cls; b.onclick = () => fn(b); bar.appendChild(b); return b; };
const sep = () => { const s = document.createElement('span'); s.className = 'sep'; bar.appendChild(s); };
const span = (T[N - 1] - T[0]) / 86400;
function range(days) {
  if (!days || days >= span) { ch.timeScale().setVisibleLogicalRange({from: -0.5, to: N - 1 + 3}); return; }
  const i = lb(T, T[N - 1] - days * 86400);
  ch.timeScale().setVisibleLogicalRange({from: Math.max(-0.5, i - 0.5), to: N - 1 + 3});
}
const RB = [];
[['1개월', 31], ['3개월', 92], ['6개월', 183], ['1년', 366], ['3년', 1096], ['5년', 1827], ['전체', 0]].forEach(([t, d]) => {
  if (d && (d > span * 1.05 || N - lb(T, T[N - 1] - d * 86400) < 4)) return;
  const b = mk(t, () => { RB.forEach(x => x.classList.remove('on')); b.classList.add('on'); range(d); }); b.dataset.d = d; RB.push(b); });
sep();
function applyVZ() { ch.priceScale('right').applyOptions({autoScale: true}); if (HASLEFT) ch.priceScale('left').applyOptions({autoScale: true});
  vzb.textContent = vzOn() ? `↕ 자동 (${(1 / VZ).toFixed(1)}배)` : '↕ 자동'; vzb.classList.toggle('on', vzOn()); }
const vzoom = f => { VZ = Math.max(0.25, Math.min(3, VZ * f)); applyVZ(); };
mk('＋', () => vzoom(0.8)).title = '세로 확대';
mk('－', () => vzoom(1.25)).title = '세로 축소';
const vzb = mk('↕ 자동', () => { VZ = 1; VOFF = 0; applyVZ(); }); vzb.title = '세로 자동 맞춤';
sep();
mk('⤢', () => { VZ = 1; VOFF = 0; applyVZ(); ch.timeScale().fitContent(); RB.forEach(x => x.classList.toggle('on', x.dataset.d === '0')); }).title = '전체 맞춤';

// 휴대폰: 두 손가락을 '위아래로' 벌리거나 오므리면 세로 확대·축소 (좌우로 벌리면 시간 확대·축소)
let TZ = null;
el.addEventListener('touchstart', e => { if (e.touches.length !== 2) return; const [a, b] = e.touches;
  const dy = Math.abs(a.clientY - b.clientY) + 1, dx = Math.abs(a.clientX - b.clientX) + 1;
  TZ = {dy, vz: VZ, vert: dy > dx * 1.2}; if (TZ.vert) ch.applyOptions({handleScale: {pinch: false}}); }, {passive: true});
el.addEventListener('touchmove', e => { if (!TZ || !TZ.vert || e.touches.length !== 2) return; const [a, b] = e.touches;
  const dy = Math.abs(a.clientY - b.clientY) + 1; VZ = Math.max(0.25, Math.min(3, TZ.vz * TZ.dy / dy)); applyVZ(); }, {passive: true});
el.addEventListener('touchend', () => { if (TZ && TZ.vert) ch.applyOptions({handleScale: {pinch: true}}); TZ = null; }, {passive: true});
// 버튼 줄도 마우스로 끌어서 가로 이동
{ let d = false, x0 = 0, s0 = 0; bar.addEventListener('mousedown', e => { d = true; x0 = e.pageX; s0 = bar.scrollLeft; });
  window.addEventListener('mouseup', () => d = false); bar.addEventListener('mousemove', e => { if (d) bar.scrollLeft = s0 - (e.pageX - x0); }); }

// ---------- 시작 ----------
const d0 = D.rng && D.rng < span ? D.rng : 0;
range(d0);
const rb = RB.find(b => +b.dataset.d === d0) || (d0 ? null : RB.find(b => b.dataset.d === '0')); if (rb) rb.classList.add('on');
})();
</script></body></html>"""

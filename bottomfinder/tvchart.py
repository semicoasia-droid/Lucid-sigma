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


_SRC_TZ = {"crypto": "UTC", "us": "America/New_York", "kr": "Asia/Seoul", "jp": "Asia/Tokyo", "cn": "Asia/Shanghai", "hk": "Asia/Hong_Kong"}


def kst_offsets(idx: pd.Index, ticker: str) -> list[list[int]]:
    """분봉 시각(거래소 현지 벽시계)을 한국 시간으로 보여 주기 위한 더할 초 — [[시작 시각, 초], ...] (바뀌는 곳만).
    계산(하루 묶음 · 세션)은 현지 시각 그대로 두고 화면 글자만 KST로 바꾼다."""
    try:
        from . import data as D
        t = str(ticker or "").upper()
        if t.startswith("^") or "=" in t:
            return []
        src = _SRC_TZ.get(D.market_of(t))
        if not src or src == "Asia/Seoul" or len(idx) == 0:
            return []
        di = pd.DatetimeIndex(idx).tz_localize(None)
        loc = di.tz_localize(src, ambiguous="NaT", nonexistent="shift_forward")
        kst = loc.tz_convert("Asia/Seoul").tz_localize(None)
        off = ((kst - di) // pd.Timedelta(seconds=1)).to_numpy()
        ep = to_epoch_local(di)
        out: list[list[int]] = []
        for e, o in zip(ep, off):
            if pd.isna(o):
                continue
            o = int(o)
            if not out or out[-1][1] != o:
                out.append([int(e), o])
        return out
    except Exception:
        return []


def to_epoch_local(di: pd.DatetimeIndex):
    return ((di - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)).to_numpy()


def build(px: pd.DataFrame, bf: pd.DataFrame, tf: pd.DataFrame, plan: dict | None, *, key: str = "chart",
          tf_name: str = "일", intraday: bool = False, bars_per_day: float = 1.0, height: int = 720,
          currency: str = "USD", compare: dict[str, pd.Series] | None = None, events: list[dict] | None = None,
          default_days: float | None = None, show_score: bool = True, page: bool = False, name: str = "", extra: dict | None = None) -> str:
    px = px.dropna(subset=["open", "high", "low", "close"])
    px = px[~px.index.duplicated(keep="last")]
    bf, tf = bf.reindex(px.index), tf.reindex(px.index)
    mag = float(px["close"].abs().iloc[-250:].median() or 1)   # 최근 가격 기준 (주봉·월봉은 수십 년 전 1달러 미만 가격까지 있어 소수점 6자리가 되던 문제)
    nd = 0 if mag >= 1000 else 2 if mag >= 1 else 6   # 원화·엔화 같은 큰 가격은 소수점 없이
    times = CD.to_epoch(px.index)

    markers = []
    sig = bf["signal"].fillna(False).astype(bool).values if "signal" in bf else np.zeros(len(px), bool)
    for i in np.flatnonzero(sig):
        s = bf["score"].iloc[i]
        markers.append({"i": int(i), "k": "B", "text": f"바닥 {s:.0f}" if pd.notna(s) else "바닥"})
    tsig = tf["top_signal"].fillna(False).astype(bool).values if "top_signal" in tf else np.zeros(len(px), bool)
    for i in np.flatnonzero(tsig):
        s = tf["top_score"].iloc[i]
        markers.append({"i": int(i), "k": "T", "text": f"고점 {s:.0f}" if pd.notna(s) else "고점"})

    ev = []
    for e in events or []:
        i = _bar_index(times, e["date"])
        if i is not None and (intraday is False or abs(int(times[i]) - int((pd.Timestamp(e["date"]) - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1))) < 86400 * 4):
            if pd.Timestamp(e["date"]) >= px.index[0]:
                ev.append({"i": i, "k": e["kind"], "text": e["text"]})

    lines = []
    if plan:
        for e in plan.get("entries", []):
            lines.append({"price": float(e["가격"]), "color": "#00C853", "title": f"{e['차수']} 매수", "style": 2, "g": "buy"})
        if plan.get("stop"):
            lines.append({"price": float(plan["stop"]), "color": "#FF1744", "title": "손절", "style": 0, "g": "buy"})
        exits = plan.get("exits")
        if exits is None:     # 예전 계획 (1~3차 매도 없음) → 목표가로
            exits = [{"차수": f"{i + 1}차", "가격": t["가격"]} for i, t in enumerate(plan.get("targets", []))]
        for e in exits:
            lines.append({"price": float(e["가격"]), "color": "#FF9100", "title": f"{e['차수']} 매도", "style": 2, "g": "sell"})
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
        "days": default_days, "score": show_score, "page": page, "name": name,
        "koff": kst_offsets(px.index, key) if intraday else [],
    }
    data.update(extra or {})
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return _page_html().replace("__LIB__", LIB).replace("__H__", str(height)).replace("__DATA__", payload)


_HTML = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<script src="__LIB__"></script>
<style>
#tv-attr-logo, a[href*="tradingview.com"] {display: none !important;}
 html,body{margin:0;padding:0;background:#0E1117;font-family:'Pretendard Variable',Pretendard,-apple-system,'Segoe UI',sans-serif;color:#D1D4DC;overflow:hidden}
 .wrap{position:relative;border:1px solid #23283A;border-radius:12px;overflow:hidden;background:#131722;height:__H__px;display:flex;flex-direction:column;box-sizing:border-box}
 .bar{display:flex;gap:3px;align-items:center;padding:5px 6px;border-bottom:1px solid #1E2230;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;flex:none}
 .bar::-webkit-scrollbar{display:none}
 .bar button{background:transparent;border:1px solid transparent;color:#9AA0B4;font-size:12px;font-weight:700;padding:4px 8px;border-radius:6px;cursor:pointer;white-space:nowrap;font-family:inherit}
 .bar button:hover{background:#1E2230;color:#fff}
 .bar button.on{background:#1E2A4A;color:#fff;border-color:#2962FF}
 .bar button.draw.on{background:#3A2E12;border-color:#FFB300}
 .bar .lbl{font-size:11px;color:#5D6378;font-weight:800;padding:0 2px 0 4px;white-space:nowrap}
 .sep{width:1px;height:18px;background:#2A2E39;margin:0 3px;flex:none}
 #main{flex:1 1 auto;position:relative;min-height:120px}
 .pane{flex:none;border-top:1px solid #1E2230;position:relative}
 .ptabs{flex:none;display:flex;gap:4px;overflow-x:auto;scrollbar-width:none;padding:3px 6px;border-top:1px solid #1E2230;background:#131722}
 .ptabs::-webkit-scrollbar{display:none}
 .ptabs button{flex:none;max-width:120px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;background:transparent;border:1px solid #2A2E39;color:#9AA0B4;font-size:11px;font-weight:700;line-height:18px;padding:0 9px;border-radius:10px;font-family:inherit;cursor:pointer}
 .ptabs button.on{background:#1E2A4A;border-color:#2962FF;color:#fff}
 .rz{position:absolute;left:0;right:64px;height:16px;z-index:7;cursor:ns-resize;touch-action:none;display:flex;align-items:center;justify-content:center}
 .pane>.rz{top:-8px}
 /* 칸 크기 조절: 평소엔 안 보임(얇은 경계선만) · PC 는 커서만 ↕ · 휴대폰은 꾹 누르면 켜짐 */
 .rz i{display:block;width:100%;height:1px;background:transparent;transition:background .15s}
 .rz.on i{background:rgba(91,140,255,.55)}
 #vrz{left:0}
 .pane .x{position:absolute;right:62px;top:3px;z-index:6;background:#1E2230;border:0;color:#9AA0B4;border-radius:5px;font-size:11px;cursor:pointer;padding:1px 6px}
 .legend{position:absolute;left:8px;top:5px;z-index:5;font-size:12px;pointer-events:none;line-height:1.5;text-shadow:0 0 3px #131722}
 .legend b{color:#fff} .up{color:#ef5350} .dn{color:#5B9CFF}
 .tip{position:absolute;z-index:20;display:none;pointer-events:none;min-width:188px;max-width:260px;background:rgba(19,23,34,.96);
       border:1px solid #363A45;border-radius:10px;padding:9px 11px;font-size:12px;box-shadow:0 6px 24px rgba(0,0,0,.45)}
 .tip .d{font-weight:800;color:#fff;margin-bottom:5px;font-size:13px}
 .tip table{border-collapse:collapse;width:100%} .tip td{padding:1.5px 0;color:#9AA0B4;white-space:nowrap}
 .tip td.v{text-align:right;color:#E6E8EE;font-variant-numeric:tabular-nums;padding-left:14px;font-weight:600}
 .tip .hr{border-top:1px solid #2A2E39;margin:5px 0} .tip .sig{margin-top:5px;font-weight:800;white-space:normal}
 .toast{position:absolute;left:50%;top:44px;transform:translateX(-50%);background:#3A2E12;color:#FFD54F;border:1px solid #FFB300;
        font-size:12px;font-weight:700;padding:5px 12px;border-radius:8px;z-index:30;display:none;white-space:nowrap}
/*__FULL_CSS__*/
 @media (max-width:640px){ .tip{display:none!important} .legend{font-size:11px} .bar button{padding:4px 7px} }
</style></head><body><div class="wrap" id="wrap">
<div class="bar" id="bar0"></div>
<div class="bar" id="bar1"></div>
<div class="bar" id="bar2"></div>
<div id="body"><div id="tools"></div><div id="col">
<div id="main"><div class="legend" id="lgw"><div id="lg"></div><div id="lg2"></div></div><div class="tip" id="tip"></div><div class="toast" id="toast"></div>
<div id="selbar"></div><div id="tin"><input placeholder="메모 글자"><button class="btn p">확인</button></div></div>
</div></div>
<div class="bar" id="barB"></div>
/*__FULL_HTML__*/
</div>
<script>
const D = __DATA__;
// 분봉 시각을 한국 시간(KST)으로 보여 주기: 계산은 현지 시각 그대로, 글자만 바꿈
const KOFF = D.koff || []; const KCOIN = KOFF.length === 1 && KOFF[0][1] === 32400 && !/\.|=|\^/.test(String(D.key || ''));
const kst = t => { if (!KOFF.length) return t; let o = KOFF[0][1]; for (let k = 0; k < KOFF.length && KOFF[k][0] <= t; k++) o = KOFF[k][1]; return t + o; };
const escH = t => String(t ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
const LC = LightweightCharts;
const N = D.t.length;
const MOBILE = Math.max(window.innerWidth, (() => { try { return parent.innerWidth || 0; } catch (e) { return 0; } })()) < 640;   // 앱 화면 너비 기준 (처음 열릴 때 차트 칸이 잠깐 좁아도 PC 를 휴대폰으로 잘못 알지 않게)
// ---------- 저장 (이 기기 브라우저) ----------
const LS = {get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
            set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }};
// 휴대폰: 화면이 좁아 글자가 겹치므로 기본은 가격 · 이동평균 · 매수/손절선 · 신호 화살표만 (이벤트 · 추세선 · 매물대는 버튼으로 켬)
//   휴대폰 설정은 따로 저장 (ls_chart_prefs_m) → 휴대폰에서 끈 것이 PC 차트까지 꺼지지 않게. 처음엔 PC 설정을 가져와 셋만 끔.
const PKEY = MOBILE ? 'ls_chart_prefs_m' : 'ls_chart_prefs';
let _saved = LS.get(PKEY, null);
if (!_saved && MOBILE) { const d = LS.get('ls_chart_prefs', null);
  if (d) { _saved = JSON.parse(JSON.stringify(d)); _saved.ov = Object.assign({}, _saved.ov || {}, {ev: false, trend: false, sr: false}); } }
const PREF = Object.assign({ov: {ma5: true, plan: true, sig: true, ev: !MOBILE, trend: !MOBILE, sr: !MOBILE}, panels: D.score ? ['score'] : []}, _saved || {});
if (PREF.ov.buy === undefined) PREF.ov.buy = PREF.ov.plan !== false;     // 예전 '매매선' 설정을 매수·매도에 이어받기
if (PREF.ov.sell === undefined) PREF.ov.sell = PREF.ov.plan !== false;
const savePref = () => LS.set(PKEY, PREF);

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

/*__AXIS_JS__*/
// ---------- 메인 차트 ----------
const base = {
  layout: {background: {type: 'solid', color: '#131722'}, textColor: '#9AA0B4', fontSize: MOBILE ? 10 : 11},
  grid: {vertLines: {color: '#1A1E2A'}, horzLines: {color: '#1A1E2A'}},
  crosshair: {mode: LC.CrosshairMode.Normal, vertLine: {color: '#5D6378', labelBackgroundColor: '#2A2E39'}, horzLine: {color: '#5D6378', labelBackgroundColor: '#2A2E39'}},
  rightPriceScale: {borderColor: '#2A2E39', minimumWidth: 64},
  timeScale: {borderColor: '#2A2E39', timeVisible: D.intraday, secondsVisible: false, rightOffset: MOBILE ? 7 : 12, barSpacing: 7, minBarSpacing: 0.05},   // 0.05: 휴대폰에서도 3년 · 5년 · 전체가 다 들어가게 (기본값 0.5 면 540봉쯤에서 멈춤)
  handleScroll: {mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false},
  kineticScroll: {touch: false, mouse: false},   // 손을 뗀 뒤 미끄러짐은 아래 fling 이 맡음 (기본 동작은 짧게 튕겨도 한 화면이나 가고 1.7초나 움직였다)
  // 휴대폰: 꾹 누르면 십자선(가격 보기) · 손을 떼면 바로 끝 → 다음에 끌면 언제나 차트 이동 (십자선 모드가 남아 끌기가 섞이지 않게)
  trackingMode: {exitMode: LC.TrackingModeExitMode ? LC.TrackingModeExitMode.OnTouchEnd : 0},
  handleScale: {mouseWheel: true, pinch: false, axisPressedMouseMove: {time: true, price: true}, axisDoubleClickReset: true},
  autoSize: true, localization: {locale: 'ko-KR', ...(KOFF.length ? {timeFormatter: t => dstr(t)} : {})},
};
if (KOFF.length) base.timeScale.tickMarkFormatter = (t, type) => { const d = new Date(kst(t) * 1000), z = n => String(n).padStart(2, '0');   // 시간축 글자: 한국 시간
  const mid = d.getUTCHours() === 0 && d.getUTCMinutes() === 0, hm = `${z(d.getUTCHours())}:${z(d.getUTCMinutes())}`;
  // 24시간 시장(코인)은 날짜 표시를 한국 자정에 · 주식은 그날 장 시작 봉에 (그 시각의 한국 날짜)
  if (type === 0) return String(d.getUTCFullYear()); if (type === 1) return `${d.getUTCMonth() + 1}월`;
  if (type === 2) return mid || !KCOIN ? `${d.getUTCDate()}일` : hm; return mid ? `${d.getUTCDate()}일` : hm; };
const mainEl = document.getElementById('main');
// 화면 범위가 자리 잡기 전에는 차트를 숨겨 둔다 — 다시 그려질 때마다 엉뚱하게 확대된 화면이 먼저 보였다가 돌아오던 문제
let VREADY = false;
const reveal = () => { VREADY = true; document.getElementById('col').style.opacity = ''; };
document.getElementById('col').style.opacity = '0'; setTimeout(reveal, 2500);   // 무슨 일이 있어도 2.5초 뒤에는 보임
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
// (메인 차트의 가격 숫자 칸 조작은 아래 lsAxisTouch 가 맡는다)
const pf = {type: 'price', precision: D.nd, minMove: Math.pow(10, -D.nd)};
const candle = main.addCandlestickSeries({upColor: '#ef5350', downColor: '#2962ff', borderVisible: false, wickUpColor: '#ef5350', wickDownColor: '#2962ff', priceFormat: pf});
const CANDLES = D.t.map((t, i) => ({time: t, open: O[i], high: H[i], low: L[i], close: C[i]}));
candle.setData(CANDLES);
// 하이킨아시: 평균 봉으로 추세를 매끄럽게 (툴팁·범례 숫자는 실제 시고저종)
const HA = (() => { const o = []; let po = null, pc = null;
  for (let i = 0; i < N; i++) { const c = (O[i] + H[i] + L[i] + C[i]) / 4, op = po == null ? (O[i] + C[i]) / 2 : (po + pc) / 2;
    o.push({time: D.t[i], open: op, high: Math.max(H[i], op, c), low: Math.min(L[i], op, c), close: c}); po = op; pc = c; } return o; })();
// ---------- 차트 모양 (TradingView 처럼: 바 · 캔들 · 할로우 · 거래량 캔들 · 라인 · 영역 · 기준선 · 컬럼 · 하이-로우 · 하이킨아시 · 렌코 · 라인 브레이크 · 카기 · P&F · 레인지 …) ----------
// 기본 캔들(candle)은 그림 · 매매선 · 신호의 기준이라 그대로 두고(필요하면 투명하게), 고른 모양은 그 위에 따로 그린다.
const CT_UP = '#ef5350', CT_DN = '#2962ff', NOC = 'rgba(0,0,0,0)';
const CT_LIST = [
  ['', [['bar', '바'], ['c', '캔들'], ['hollow', '할로우 캔들'], ['volc', '거래량 캔들']]],
  ['', [['line', '라인'], ['linem', '마커 라인'], ['step', '스텝 라인']]],
  ['', [['area', '영역'], ['hlc', 'HLC 영역'], ['base', '기준선']]],
  ['', [['col', '컬럼'], ['hl', '하이-로우']]],
  ['', [['fp', '거래량 풋프린트'], ['tpo', 'TPO (시간 가격 분포)'], ['svp', '세션 거래량 프로파일']]],
  ['', [['ha', '하이킨아시'], ['renko', '렌코'], ['lb', '라인 브레이크'], ['kagi', '카기'], ['pnf', '포인트 & 피겨'], ['range', '레인지']]]];
const CT_NAME = Object.fromEntries(CT_LIST.flatMap(x => x[1]));
if (!PREF.ov.ct) PREF.ov.ct = PREF.ov.ha ? 'ha' : 'c';
let CT = 'c', XS = [];
const BOX = (() => { const n = Math.min(14, N - 1); let s = 0; for (let i = N - n; i < N; i++) s += Math.max(H[i] - L[i], Math.abs(H[i] - C[i - 1]), Math.abs(L[i] - C[i - 1]));
  const a = s / Math.max(1, n); return a > 0 ? a : (C[N - 1] || 1) * 0.01; })();   // 렌코·카기 등 상자 크기 = ATR(14)
const xs = (kind, opt) => { const s = main['add' + kind + 'Series']({priceFormat: pf, priceLineVisible: false, lastValueVisible: true, ...opt}); XS.push(s); return s; };
const bodyC = (t, o, c, up, hollow) => ({time: t, open: o, high: Math.max(o, c), low: Math.min(o, c), close: c,
  color: hollow ? NOC : up ? CT_UP : CT_DN, borderColor: up ? CT_UP : CT_DN, wickColor: NOC});
function ctBricks(kind) {   // 시간축에 맞춘 벽돌형 차트: 새 벽돌이 생긴 봉에만 그 봉에서 만들어진 벽돌들을 한 칸으로
  const out = [];
  const box = BOX;
  if (kind === 'renko') {   // 벽돌: 마지막 벽돌 위·아래로 한 칸 이상 넘으면 새 벽돌 (반대로는 두 칸)
    let lo = Math.round(C[0] / box) * box, hi = lo + box;
    for (let i = 0; i < N; i++) {
      if (C[i] >= hi + box) { const n = Math.floor((C[i] - hi) / box), o = hi; hi += n * box; lo = hi - box; out.push(bodyC(D.t[i], o, hi, true)); }
      else if (C[i] <= lo - box) { const n = Math.floor((lo - C[i]) / box), o = lo; lo -= n * box; hi = lo + box; out.push(bodyC(D.t[i], o, lo, false)); }
      else out.push({time: D.t[i]}); }
  } else if (kind === 'pnf') {   // X(오름) · O(내림) 열, 세 칸 반전
    let top = Math.round(C[0] / box) * box, bot = top, dir = 0;
    for (let i = 0; i < N; i++) { const c = C[i];
      if (dir >= 0 && c >= top + box) { const o = dir === 0 ? bot : top; top += Math.floor((c - top) / box) * box; dir = 1; out.push(bodyC(D.t[i], o, top, true)); }
      else if (dir <= 0 && c <= bot - box) { const o = dir === 0 ? top : bot; bot -= Math.floor((bot - c) / box) * box; dir = -1; out.push(bodyC(D.t[i], o, bot, false, true)); }
      else if (dir > 0 && c <= top - 3 * box) { const o = top - box; bot = top - Math.floor((top - c) / box) * box; dir = -1; out.push(bodyC(D.t[i], o, bot, false, true)); }
      else if (dir < 0 && c >= bot + 3 * box) { const o = bot + box; top = bot + Math.floor((c - bot) / box) * box; dir = 1; out.push(bodyC(D.t[i], o, top, true)); }
      else out.push({time: D.t[i]}); }
  } else if (kind === 'range') {
    let o = O[0], hi = H[0], lo = L[0];
    for (let i = 0; i < N; i++) { hi = Math.max(hi, H[i]); lo = Math.min(lo, L[i]);
      if (hi - lo >= BOX) { out.push({time: D.t[i], open: o, high: hi, low: lo, close: C[i], color: C[i] >= o ? CT_UP : CT_DN, borderColor: C[i] >= o ? CT_UP : CT_DN, wickColor: C[i] >= o ? CT_UP : CT_DN});
        o = C[i]; hi = C[i]; lo = C[i]; }
      else out.push({time: D.t[i]}); }
  } else if (kind === 'lb') {   // 3 라인 브레이크: 같은 방향은 직전 블록을 넘으면, 반대 방향은 최근 3블록을 모두 넘어야 새 블록
    const bl = [{o: O[0], c: C[0]}]; out.push({time: D.t[0]});
    for (let i = 1; i < N; i++) {
      const last = bl[bl.length - 1], top = Math.max(last.o, last.c), bot = Math.min(last.o, last.c), k = bl.slice(-3);
      const mx = Math.max(...k.map(b => Math.max(b.o, b.c))), mn = Math.min(...k.map(b => Math.min(b.o, b.c))), up = last.c >= last.o;
      let nb = null;
      if (up ? C[i] > top : C[i] > mx) nb = {o: top, c: C[i]};
      else if (up ? C[i] < mn : C[i] < bot) nb = {o: bot, c: C[i]};
      if (nb) { bl.push(nb); out.push(bodyC(D.t[i], nb.o, nb.c, nb.c >= nb.o)); } else out.push({time: D.t[i]}); }
  }
  return out;
}
function ctKagi() {
  const out = []; let dir = 0, ext = C[0], sh = null, wa = null, yang = true;
  for (let i = 0; i < N; i++) { const c = C[i];
    if (dir >= 0) { if (c >= ext) { ext = c; dir = 1; } else if (ext - c >= BOX) { sh = ext; dir = -1; ext = c; } }
    else { if (c <= ext) ext = c; else if (c - ext >= BOX) { wa = ext; dir = 1; ext = c; } }
    if (sh != null && ext > sh) yang = true; if (wa != null && ext < wa) yang = false;
    out.push({time: D.t[i], value: ext, color: yang ? CT_UP : CT_DN}); }
  return out;
}
// 세션 묶음 (분봉: 하루 · 일봉: 한 달 · 주/월봉: 한 해) — 세션 거래량 프로파일 · TPO · 풋프린트용
function ctSessions() {
  const key = i => { const d = new Date(D.t[i] * 1000); return D.intraday ? d.toISOString().slice(0, 10) : D.tf === '일' ? d.toISOString().slice(0, 7) : d.toISOString().slice(0, 4); };
  const ss = []; let cur = null;
  for (let i = 0; i < N; i++) { const k = key(i); if (!cur || cur.k !== k) { cur = {k, a: i, b: i}; ss.push(cur); } else cur.b = i; }
  return ss.map(s => { let lo = Infinity, hi = -Infinity; for (let i = s.a; i <= s.b; i++) { lo = Math.min(lo, L[i]); hi = Math.max(hi, H[i]); }
    const NB = 24, w = (hi - lo) / NB || 1, v = new Array(NB).fill(0), t = new Array(NB).fill(0), up = new Array(NB).fill(0);
    for (let i = s.a; i <= s.b; i++) { const a = Math.max(0, Math.floor((L[i] - lo) / w)), b = Math.min(NB - 1, Math.floor((H[i] - lo) / w)), sh = (V[i] || 0) / (b - a + 1);
      for (let k = a; k <= b; k++) { v[k] += sh; t[k] += 1; if (C[i] >= O[i]) up[k] += sh; } }
    return {...s, lo, w, v, t, up, poc: v.indexOf(Math.max(...v)), tpoc: t.indexOf(Math.max(...t))}; });
}
class CtLayer {   // HLC 영역 채우기 · 세션 프로파일 · TPO · 풋프린트 그리기
  constructor() { this.mode = null; this._req = null; const self = this;
    this._view = {zOrder: () => 'bottom', renderer: () => ({draw: () => {}, drawBackground: t => self._bg(t)})}; }
  attached({chart, series, requestUpdate}) { this.chart = chart; this.series = series; this._req = requestUpdate; }
  detached() {} updateAllViews() {} paneViews() { return [this._view]; }
  update() { if (this._req) this._req(); }
  _bg(target) { if (!this.mode) return;
    target.useMediaCoordinateSpace(({context: ctx, mediaSize: sz}) => {
      const ts = this.chart.timeScale(), s = this.series, r = ts.getVisibleLogicalRange(); if (!r) return;
      const from = Math.max(0, Math.floor(r.from) - 1), to = Math.min(N - 1, Math.ceil(r.to) + 1), X = i => ts.timeToCoordinate(D.t[i]), Y = p => s.priceToCoordinate(p);
      if (this.mode === 'hlc') {
        ctx.beginPath(); let st = false;
        for (let i = from; i <= to; i++) { const x = X(i), y = Y(H[i]); if (x == null || y == null) continue; st ? ctx.lineTo(x, y) : ctx.moveTo(x, y); st = true; }
        for (let i = to; i >= from; i--) { const x = X(i), y = Y(L[i]); if (x == null || y == null) continue; ctx.lineTo(x, y); }
        ctx.closePath(); ctx.fillStyle = 'rgba(41,98,255,.13)'; ctx.fill(); return;
      }
      const bs = ts.options().barSpacing || 6;
      if (this.mode === 'bricks') {   // 렌코 · P&F · 라인 브레이크 · 레인지: 앞 벽돌부터 이 벽돌까지의 시간 폭을 채워서 (시간을 압축한 것처럼 읽히게)
        const B = this.bricks, k0 = Math.max(0, B.findIndex(b => b.i >= from) - 1);
        for (let k = k0; k < B.length; k++) { const b = B[k]; if (b.i > to + 1) break;
          const xb = X(b.i), xa = k ? X(B[k - 1].i) : (xb == null ? null : xb - bs); if (xa == null || xb == null) continue;
          const n = this.kind === 'renko' || this.kind === 'pnf' ? Math.max(1, Math.round(Math.abs(b.c - b.o) / BOX)) : 1, dw = (xb - xa) / n, step = (b.c - b.o) / n;
          const col = b.up ? CT_UP : CT_DN;
          for (let q = 0; q < n; q++) { const x0 = xa + q * dw + 1, y0 = Y(b.o + q * step), y1 = Y(b.o + (q + 1) * step); if (y0 == null || y1 == null) continue;
            const top = Math.min(y0, y1), h = Math.max(1, Math.abs(y1 - y0)), w = Math.max(1, dw - 2);
            if (this.kind === 'pnf') { ctx.strokeStyle = col; ctx.lineWidth = 1.6; const cx = x0 + w / 2, cy = top + h / 2, rr = Math.min(w, h) / 2 - 1;
              if (rr < 1.5) { ctx.fillStyle = col; ctx.fillRect(x0, top, w, h); continue; }
              ctx.beginPath(); if (b.up) { ctx.moveTo(cx - rr, cy - rr); ctx.lineTo(cx + rr, cy + rr); ctx.moveTo(cx + rr, cy - rr); ctx.lineTo(cx - rr, cy + rr); } else ctx.arc(cx, cy, rr, 0, 7); ctx.stroke(); }
            else { ctx.fillStyle = b.up ? 'rgba(239,83,80,.85)' : 'rgba(41,98,255,.85)'; ctx.fillRect(x0, top, w, h);
              ctx.strokeStyle = col; ctx.lineWidth = 1; ctx.strokeRect(x0 + 0.5, top + 0.5, w - 1, h - 1); } }
          if (this.kind === 'range' && b.h != null) { const yh = Y(b.h), yl = Y(b.l), cx = (xa + xb) / 2; if (yh != null && yl != null) { ctx.strokeStyle = col; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(cx, yh); ctx.lineTo(cx, yl); ctx.stroke(); } } }
        return;
      }
      if (this.mode === 'fp') {   // 봉마다 가격대별 거래량 (오른쪽: 오른 봉 · 왼쪽: 내린 봉 추정)
        if (bs < 26) { ctx.fillStyle = 'rgba(154,160,180,.7)'; ctx.font = '600 11px Pretendard, sans-serif'; ctx.fillText('확대하면 봉마다 가격대별 거래량이 보여요', 10, 18); }
        for (let i = from; i <= to; i++) { const x = X(i); if (x == null) continue; const yh = Y(H[i]), yl = Y(L[i]); if (yh == null || yl == null) continue;
          const nb = Math.max(1, Math.min(8, Math.round((yl - yh) / 9))), h = (yl - yh) / nb, w = bs * 0.42;
          for (let k = 0; k < nb; k++) { const share = 1 - Math.abs((k + 0.5) / nb - 0.5) * 1.2; const a = 0.12 + 0.5 * share * Math.min(1, (V[i] || 0) / (this.vavg || 1));
            ctx.fillStyle = C[i] >= O[i] ? `rgba(239,83,80,${a})` : `rgba(41,98,255,${a})`;
            ctx.fillRect(C[i] >= O[i] ? x + 1 : x - w - 1, yh + k * h + 0.5, w, Math.max(1, h - 1)); } }
        return;
      }
      (this.ss || []).forEach(S => { if (S.b < from || S.a > to) return;
        const xa = X(S.a), xb = X(S.b); if (xa == null || xb == null) return;
        const span = Math.max(6, xb - xa + bs * 0.8), arr = this.mode === 'tpo' ? S.t : S.v, mx = Math.max(...arr) || 1, pk = this.mode === 'tpo' ? S.tpoc : S.poc;
        for (let k = 0; k < arr.length; k++) { const y1 = Y(S.lo + (k + 1) * S.w), y2 = Y(S.lo + k * S.w); if (y1 == null || y2 == null) continue;
          const w = arr[k] / mx * span * 0.9;
          if (this.mode === 'svp') { const uw = S.v[k] ? w * S.up[k] / S.v[k] : 0;
            ctx.fillStyle = k === pk ? 'rgba(255,171,64,.45)' : 'rgba(239,83,80,.22)'; ctx.fillRect(xa - bs * 0.4, y1 + 0.5, uw, Math.max(1, y2 - y1 - 1));
            ctx.fillStyle = k === pk ? 'rgba(255,171,64,.3)' : 'rgba(41,98,255,.22)'; ctx.fillRect(xa - bs * 0.4 + uw, y1 + 0.5, w - uw, Math.max(1, y2 - y1 - 1)); }
          else { ctx.fillStyle = k === pk ? 'rgba(255,171,64,.55)' : 'rgba(38,198,218,.28)';
            const cells = arr[k], cw = Math.max(2, w / Math.max(1, cells)); for (let c = 0; c < cells; c++) ctx.fillRect(xa - bs * 0.4 + c * cw, y1 + 1, Math.max(1, cw - 1), Math.max(1, y2 - y1 - 2)); } }
        const yp = Y(S.lo + (pk + 0.5) * S.w); if (yp != null) { ctx.strokeStyle = 'rgba(255,171,64,.8)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(xa - bs * 0.4, yp); ctx.lineTo(xa - bs * 0.4 + span, yp); ctx.stroke(); }
      });
    });
  }
}
const ctLayer = new CtLayer();
candle.attachPrimitive(ctLayer);
function setCT(t) {
  if (!CT_NAME[t]) t = 'c';
  CT = t; PREF.ov.ct = t; PREF.ov.ha = t === 'ha'; savePref();
  XS.forEach(s => { try { main.removeSeries(s); } catch (e) {} }); XS = [];
  ctLayer.mode = null;
  const show = {upColor: CT_UP, downColor: CT_DN, borderVisible: false, wickUpColor: CT_UP, wickDownColor: CT_DN, lastValueVisible: true};
  const hide = {upColor: NOC, downColor: NOC, wickUpColor: NOC, wickDownColor: NOC, borderVisible: false, lastValueVisible: false};
  const keep = ['c', 'ha', 'hollow', 'volc', 'svp', 'tpo', 'fp'].includes(t);
  candle.applyOptions(keep ? show : hide);
  if (t === 'ha') candle.setData(HA);
  else if (t === 'hollow') { candle.applyOptions({borderVisible: true});
    candle.setData(CANDLES.map((b, i) => { const col = i && C[i] < C[i - 1] ? CT_DN : CT_UP; return {...b, color: C[i] >= O[i] ? NOC : col, borderColor: col, wickColor: col}; })); }
  else if (t === 'volc') { const av = sma(V.map(v => v || 0), 20);
    candle.setData(CANDLES.map((b, i) => { const a = Math.max(0.25, Math.min(1, ((V[i] || 0) / (av[i] || V[i] || 1)) * 0.55)), up = C[i] >= O[i];
      const col = up ? `rgba(239,83,80,${a})` : `rgba(41,98,255,${a})`; return {...b, color: col, wickColor: col}; })); }
  else candle.setData(t === 'fp' ? CANDLES.map(b => ({...b, color: NOC, borderColor: b.close >= b.open ? CT_UP : CT_DN})) : CANDLES);
  if (t === 'fp') candle.applyOptions({borderVisible: true});
  const cl = D.t.map((x, i) => ({time: x, value: C[i]}));
  if (t === 'bar') xs('Bar', {upColor: CT_UP, downColor: CT_DN, thinBars: false}).setData(CANDLES);
  else if (t === 'line') xs('Line', {color: '#2962FF', lineWidth: 2}).setData(cl);
  else if (t === 'linem') xs('Line', {color: '#2962FF', lineWidth: 2, pointMarkersVisible: true, pointMarkersRadius: 2.5}).setData(cl);
  else if (t === 'step') xs('Line', {color: '#2962FF', lineWidth: 2, lineType: 1}).setData(cl);
  else if (t === 'area') xs('Area', {lineColor: '#2962FF', lineWidth: 2, topColor: 'rgba(41,98,255,.4)', bottomColor: 'rgba(41,98,255,0)'}).setData(cl);
  else if (t === 'hlc') { ctLayer.mode = 'hlc';
    xs('Line', {color: 'rgba(239,83,80,.8)', lineWidth: 1, lastValueVisible: false, crosshairMarkerVisible: false}).setData(D.t.map((x, i) => ({time: x, value: H[i]})));
    xs('Line', {color: 'rgba(41,98,255,.8)', lineWidth: 1, lastValueVisible: false, crosshairMarkerVisible: false}).setData(D.t.map((x, i) => ({time: x, value: L[i]})));
    xs('Line', {color: '#D1D4DC', lineWidth: 2}).setData(cl); }
  else if (t === 'base') { let lo = Infinity, hi = -Infinity; for (let i = Math.max(0, N - 150); i < N; i++) { lo = Math.min(lo, C[i]); hi = Math.max(hi, C[i]); }
    xs('Baseline', {baseValue: {type: 'price', price: (lo + hi) / 2}, topLineColor: CT_UP, topFillColor1: 'rgba(239,83,80,.28)', topFillColor2: 'rgba(239,83,80,.04)',
      bottomLineColor: CT_DN, bottomFillColor1: 'rgba(41,98,255,.04)', bottomFillColor2: 'rgba(41,98,255,.28)', lineWidth: 2}).setData(cl); }
  else if (t === 'col') { let lo = Infinity; for (let i = 0; i < N; i++) lo = Math.min(lo, L[i]);
    xs('Histogram', {base: lo}).setData(D.t.map((x, i) => ({time: x, value: C[i], color: i && C[i] < C[i - 1] ? 'rgba(41,98,255,.75)' : 'rgba(239,83,80,.75)'}))); }
  else if (t === 'hl') xs('Candlestick', {upColor: '#5B8CFF', downColor: '#5B8CFF', borderVisible: false, wickVisible: false})
    .setData(D.t.map((x, i) => ({time: x, open: L[i], high: H[i], low: L[i], close: H[i]})));
  else if (['renko', 'pnf', 'range', 'lb'].includes(t)) { ctLayer.mode = 'bricks'; ctLayer.kind = t;
    ctLayer.bricks = ctBricks(t).map((b, i) => b.open == null ? null : {i, o: b.open, c: b.close, up: b.close >= b.open, h: t === 'range' ? b.high : null, l: t === 'range' ? b.low : null}).filter(Boolean);
    xs('Line', {color: NOC, lineWidth: 1, crosshairMarkerVisible: false, lastValueVisible: false}).setData(D.t.map((x, i) => ({time: x, value: C[i]}))); }
  else if (t === 'kagi') xs('Line', {color: CT_UP, lineWidth: 2, lineType: 1}).setData(ctKagi());
  else if (t === 'svp' || t === 'tpo') { ctLayer.ss = ctSessions(); ctLayer.mode = t; }
  else if (t === 'fp') { ctLayer.vavg = V.reduce((a, b) => a + (b || 0), 0) / Math.max(1, N); ctLayer.mode = 'fp'; }
  ctLayer.update(); setMarkers();
  const b = document.getElementById('bHA'); if (b) b.classList.toggle('on', t === 'ha');
  legends();
}
function setHA(on) { setCT(on ? 'ha' : (CT === 'ha' ? 'c' : CT)); }
candle.priceScale().applyOptions({scaleMargins: {top: 0.06, bottom: 0.2}});
let VZ = 1, VOFF = 0;   // 세로 배율(1보다 작으면 확대) · 위아래 이동(가격 범위 대비 비율)
const vzOn = () => VZ !== 1 || VOFF !== 0;
// 세로 자동 맞춤은 캔들 기준 — 신호 화살표 · 글자(마커)가 여러 개 쌓여도 위아래 여유는 조금만 (캔들이 작게 눌리지 않게)
const capM = r => { if (r && r.margins) r.margins = {above: Math.min(r.margins.above || 0, 22), below: Math.min(r.margins.below || 0, 22)}; return r; };
// 옆으로 미는 동안 세로 눈금이 한 번에 튀지 않게 이어 준다 (예전엔 큰 봉이 화면에서 빠지는 순간 한 장면에 20% 넘게 확대됐다)
// 새 고점 · 저점이 들어올 때는 빨리 넓히고, 빠질 때는 천천히 좁힘. 버튼 · 처음 그리기는 바로 맞춤
let SMT = 0, SMRAF = 0;
const smTouch = ms => { SMT = Math.max(SMT, performance.now() + ms); };
function smKick() { if (SMRAF) return; SMRAF = requestAnimationFrame(() => { SMRAF = 0;
  ['right', 'vol'].forEach(k => { try { const ps = main.priceScale(k); if (ps.options().autoScale) ps.applyOptions({autoScale: true}); } catch (e) {} }); }); }
function smoother() { let st = null;
  return r => { if (!r || !r.priceRange) { st = null; return r; }
    const now = performance.now(), lo = r.priceRange.minValue, hi = r.priceRange.maxValue;
    if (!st || !VREADY || now > SMT || !(hi > lo)) { st = {lo, hi, t: now}; return r; }
    const dt = Math.min(50, now - st.t);
    if (dt >= 3) { const go = (a, b, wide) => a + (b - a) * (1 - Math.exp(-dt / (wide ? 60 : 180)));
      st = {lo: go(st.lo, lo, lo < st.lo), hi: go(st.hi, hi, hi > st.hi), t: now}; }
    if (Math.abs(st.lo - lo) + Math.abs(st.hi - hi) < (hi - lo) * 0.002) { st.lo = lo; st.hi = hi; return r; }
    smTouch(150); smKick();
    return {...r, priceRange: {minValue: st.lo, maxValue: st.hi}}; }; }
const smC = smoother();
candle.applyOptions({autoscaleInfoProvider: orig => { const r = smC(capM(orig())); if (!r || !r.priceRange || !vzOn()) return r;
  const lo = r.priceRange.minValue, hi = r.priceRange.maxValue, mid = (lo + hi) / 2 + VOFF * (hi - lo), half = (hi - lo) / 2 * VZ;
  return {priceRange: {minValue: mid - half, maxValue: mid + half}, margins: r.margins}; }});
function applyVZ() { main.priceScale('right').applyOptions({autoScale: true}); const b = document.getElementById('bVZ'); if (b) b.textContent = vzOn() ? `↕ 원래대로 (${(1 / VZ).toFixed(1)}배)` : '↕ 자동'; }
function vzoom(f) { VZ = Math.max(0.25, Math.min(3, VZ * f)); applyVZ(); }
function vpan(d) { VOFF += d * VZ; applyVZ(); }
// 휴대폰 (TradingView 방식): 두 손가락 = 가로 확대·축소만 · 가격 숫자 칸을 한 손가락으로 위아래로 끌기 = 세로 확대·축소 · 두 번 톡톡 = 자동
lsAxisTouch(mainEl, () => main, () => VZ, v => { if (v == null) { VZ = 1; VOFF = 0; } else VZ = v; applyVZ(); });
const smV = smoother();
const vol = main.addHistogramSeries({priceFormat: {type: 'volume'}, priceScaleId: 'vol', lastValueVisible: false, priceLineVisible: false, autoscaleInfoProvider: orig => smV(orig())});
// 가격 차트 안의 거래량 높이 — 거래량 위쪽 경계(⎯ 손잡이)를 위아래로 끌어 조절 (한국투자증권 앱처럼) · 두 번 톡톡 = 원래대로
let VOLTOP = Math.min(0.95, Math.max(0.45, +PREF.volTop || 0.84));
function applyVolTop() {
  main.priceScale('vol').applyOptions({scaleMargins: {top: VOLTOP, bottom: 0}});
  candle.priceScale().applyOptions({scaleMargins: {top: 0.06, bottom: Math.min(0.6, 1 - VOLTOP + 0.04)}});
  const h = document.getElementById('vrz'); if (h) h.style.top = Math.round(mainEl.clientHeight * VOLTOP - 8) + 'px';
}
{ const vr = mkResizer(mainEl, () => VOLTOP, (dy, v0) => { VOLTOP = Math.min(0.95, Math.max(0.45, v0 + dy / Math.max(100, mainEl.clientHeight))); applyVolTop(); },
    v => { PREF.volTop = +v.toFixed(3); savePref(); }, () => { VOLTOP = 0.84; delete PREF.volTop; savePref(); applyVolTop(); }, true);
  vr.id = 'vrz'; vr.title = '거래량 크기: 위아래로 끌기 · 두 번 누르면 원래대로'; }
applyVolTop();
try { new ResizeObserver(() => { try { applyVolTop(); } catch (e) {} }).observe(mainEl); } catch (e) {}
vol.setData(D.t.map((t, i) => ({time: t, value: V[i] || 0, color: C[i] >= O[i] ? 'rgba(239,83,80,.4)' : 'rgba(41,98,255,.4)'})));
const lopt = (c, w, dash, sm = smoother()) => ({color: c, lineWidth: w, lineStyle: dash ? LC.LineStyle.Dotted : LC.LineStyle.Solid, priceLineVisible: false,
  lastValueVisible: false, crosshairMarkerVisible: false, priceFormat: pf, autoscaleInfoProvider: orig => (vzOn() ? null : sm(capM(orig())))});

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
      if (this.heats) { const HS = this.heats, r = ts.getVisibleLogicalRange();
        if (HS.lqh && r) {   // 🔥 청산 히트맵 (봉마다 가격대별 색)
          const g = HS.lqh, from = Math.max(g.s, Math.floor(r.from) - 1), to = Math.min(N - 1, Math.ceil(r.to) + 1);
          const xa = ts.timeToCoordinate(D.t[from]), xb = ts.timeToCoordinate(D.t[Math.min(N - 1, from + 1)]), bw = Math.max(1, xa != null && xb != null ? xb - xa : 3);
          const ys = []; for (let b = 0; b <= g.B; b++) ys.push(s.priceToCoordinate(g.lo + b * g.w));
          for (let i = from; i <= to; i++) { const x = ts.timeToCoordinate(D.t[i]); if (x == null) continue;
            for (let b = 0; b < g.B; b++) { const v = g.grid[i * g.B + b]; if (v <= g.mx * 0.05) continue; const y1 = ys[b + 1], y2 = ys[b]; if (y1 == null || y2 == null) continue;
              const t = Math.min(1, v / g.mx); ctx.fillStyle = heatColor(t, 0.16 + 0.62 * t); ctx.fillRect(x - bw / 2, y1, bw + 0.6, Math.max(1, y2 - y1)); } }
          ctx.font = '700 11px Pretendard, sans-serif'; ctx.fillStyle = 'rgba(253,231,37,.85)'; ctx.fillText('🔥 청산 히트맵 (모델 · 밝을수록 청산 물량 많음)', 8, sz.height - 10);
        }
        if (HS.obh) {   // 🧱 호가 벽 (지금 호가창)
          const g = HS.obh, W = sz.width * 0.2;
          for (let b = 0; b < g.B; b++) { const y1 = s.priceToCoordinate(g.lo + (b + 1) * g.w), y2 = s.priceToCoordinate(g.lo + b * g.w); if (y1 == null || y2 == null) continue;
            const hgt = Math.max(1, y2 - y1), vb = g.bb[b] / g.mx, va = g.ab[b] / g.mx;
            if (vb > 0.06) { ctx.fillStyle = `rgba(0,230,118,${Math.min(.42, vb * .5)})`; ctx.fillRect(0, y1, sz.width, hgt); }
            if (va > 0.06) { ctx.fillStyle = `rgba(255,82,82,${Math.min(.42, va * .5)})`; ctx.fillRect(0, y1, sz.width, hgt); }
            if (vb > 0) { ctx.fillStyle = 'rgba(0,230,118,.55)'; ctx.fillRect(sz.width - vb * W - 2, y1, vb * W, hgt); }
            if (va > 0) { ctx.fillStyle = 'rgba(255,82,82,.55)'; ctx.fillRect(sz.width - va * W - 2, y1, va * W, hgt); } }
          ctx.font = '700 11px Pretendard, sans-serif'; ctx.fillStyle = 'rgba(0,229,255,.85)';
          ctx.fillText(`🧱 호가 벽 · OKX ${D.coin}-USDT 현물 · ${g.at.toLocaleTimeString()} (10초마다)`, 8, sz.height - (HS.lqh ? 26 : 10));
        }
      }
      if (this.zones) {   // 매물대: 회색 박스 (옅은 채움 + 1px 테두리 · 시작 봉부터 오른쪽 끝) · 오른쪽 회색 분포 막대 · POC 노랑 실선
        const z = this.zones, maxv = Math.max(...z.bins) || 1, W = sz.width * (MOBILE ? 0.2 : 0.16), LB = [];
        z.list.forEach(r => { const y1 = s.priceToCoordinate(r.hi), y2 = s.priceToCoordinate(r.lo); if (y1 == null || y2 == null) return;
          const xa = ts.logicalToCoordinate(r.a ?? 0), x0 = xa == null ? 0 : Math.max(0, xa), x1 = sz.width; if (x1 <= x0) return;
          ctx.fillStyle = 'rgba(120,123,134,.10)'; ctx.fillRect(x0, y1, x1 - x0, Math.max(2, y2 - y1));
          ctx.strokeStyle = 'rgba(120,123,134,.6)'; ctx.lineWidth = 1; ctx.strokeRect(Math.round(x0) + .5, Math.round(y1) + .5, Math.round(x1 - x0) - 1, Math.max(1, Math.round(y2 - y1) - 1));
          LB.push({a: r.a ?? 0, b: N + 400, lo: r.lo, hi: r.hi, c: '#B2B5BE', s: `${r.kind === 'S' ? '지지 매물대' : r.kind === 'R' ? '저항 매물대' : '현재가 매물대'} ${(r.share * 100).toFixed(0)}%`}); });
        z.bins.forEach((v, k) => { const y1 = s.priceToCoordinate(z.lo + (k + 1) * z.w), y2 = s.priceToCoordinate(z.lo + k * z.w); if (y1 == null || y2 == null) return;
          const w = v / maxv * W; ctx.fillStyle = k === z.poc ? 'rgba(255,235,59,.35)' : 'rgba(120,123,134,.25)';
          ctx.fillRect(sz.width - w - 2, y1 + 0.5, w, Math.max(1, y2 - y1 - 1)); });
        const pp = z.lo + (z.poc + 0.5) * z.w, yp = s.priceToCoordinate(pp);
        if (yp != null) { ctx.strokeStyle = 'rgba(255,235,59,.75)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(0, Math.round(yp) + .5); ctx.lineTo(sz.width, Math.round(yp) + .5); ctx.stroke();
          ctx.font = '600 10.5px Pretendard, sans-serif'; ctx.textAlign = 'right'; ctx.fillStyle = 'rgba(255,235,59,.95)'; ctx.textBaseline = 'bottom'; ctx.fillText(`POC ${f(pp)}`, sz.width - W - 8, yp - 2); ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic'; }
        if (LB.length && typeof boxLabels === 'function') boxLabels(ctx, sz, i => ts.logicalToCoordinate(i), p => s.priceToCoordinate(p), LB);
        else { ctx.font = '600 10.5px Pretendard, sans-serif'; ctx.fillStyle = 'rgba(178,181,190,.9)'; LB.forEach(o => { const y = s.priceToCoordinate(o.hi); if (y != null) ctx.fillText(o.s, 8, y + 12); }); }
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
  ma5: {lbl: '이동평균', make: () => [[5, '#FFD54F'], [20, '#FF5252'], [60, '#66BB6A'], [120, '#42A5F5'], [200, '#AB47BC']].map(([n, c]) => [ema(C, n), c, 1])},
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
       return [arr, t.isLow ? '#22AB94' : '#F7525F', 1, 0, '', false, false]; })},   // 추세선: 선만 (지지 청록 · 저항 빨강 1px)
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
  // 박스 시작 봉: 이 가격대에 거래가 쌓이기 시작한 봉 (구간 안 이 가격대 거래량의 앞쪽 10%를 넘는 첫 봉)
  list.forEach(z => { let tot2 = 0; const vz = [];
    for (let i = s0; i < N; i++) { const ov = Math.min(H[i], z.hi) - Math.max(L[i], z.lo), v = ov > 0 ? (V[i] || 1) * ov / Math.max(1e-12, H[i] - L[i]) : 0; vz.push(v); tot2 += v; }
    let acc = 0, a = s0; for (let k = 0; k < vz.length; k++) { acc += vz[k]; if (acc >= tot2 * 0.1) { a = s0 + k; break; } }
    z.a = a; });
  return {list, bins, lo, w, poc: sorted[0][1]};
}

// 매매선 · 매물대
let planLines = [];
// 매매선: 매수(1~3차 매수 · 손절) / 매도(1~3차 매도) 따로 켜고 끈다
function setPlan() { planLines.forEach(p => candle.removePriceLine(p)); planLines = [];
  D.lines.forEach(l => { if (!(l.g === 'sell' ? PREF.ov.sell : PREF.ov.buy)) return;
    planLines.push(candle.createPriceLine({price: l.price, color: l.color, lineWidth: 1, lineStyle: l.style, axisLabelVisible: true, title: l.title})); }); }
function setSR(on) { overlay.zones = on ? volZones() : null; overlay.update(); }

// 마커 (신호 + 이벤트)
function setMarkers() {
  const m = [];
  // 휴대폰: 글자가 겹치지 않게 신호 글자는 최근 2개씩만, 이벤트는 점만 (색 뜻은 차트 아래 '표시 설명')
  const lastB = D.mk.filter(x => x.k === 'B').slice(-2).map(x => x.i), lastT = D.mk.filter(x => x.k !== 'B').slice(-2).map(x => x.i);
  if (PREF.ov.sig) D.mk.forEach(x => m.push({time: D.t[x.i], position: x.k === 'B' ? 'belowBar' : 'aboveBar', color: x.k === 'B' ? '#00E676' : '#FF1744',
    shape: x.k === 'B' ? 'arrowUp' : 'arrowDown', text: !MOBILE || (x.k === 'B' ? lastB : lastT).includes(x.i) ? x.text : ''}));
  if (PREF.ov.ev) D.ev.forEach(x => m.push({time: D.t[x.i], position: 'aboveBar', color: x.k === 'E' ? '#FFD54F' : x.k === 'D' ? '#26A69A' : '#CE93D8',
    shape: 'circle', text: (MOBILE ? {E: '실', D: '배', S: '분'} : {E: '실적', D: '배당락', S: '분할'})[x.k] || x.k}));   // 휴대폰은 한 글자로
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
const wrap = document.getElementById('wrap'), col = document.getElementById('col');
function addPane(k) { mkPane(k, PANES[k].h, ch => PANES[k].build(ch), () => togglePane(k, false)); }
function mkPane(k, h0, build, onX, onGear, nm) {
  if (panes[k]) return;
  const el = document.createElement('div'); el.className = 'pane'; el.dataset.k = k; el.dataset.nm = nm || (PANES[k] && PANES[k].lbl) || '';
  const saved = (PREF.paneH || {})[k];
  el.dataset.h0 = saved || (MOBILE ? Math.round(h0 * 0.8) : h0); if (saved) el.dataset.user = '1'; el.style.height = el.dataset.h0 + 'px';
  mkResizer(el, () => +el.dataset.h0 || el.clientHeight, h => { el.dataset.h0 = h; el.dataset.user = '1'; el.style.height = h + 'px'; },
    h => { PREF.paneH = {...(PREF.paneH || {}), [k]: h}; savePref(); },
    () => { const p = {...(PREF.paneH || {})}; delete p[k]; PREF.paneH = p; savePref(); el.dataset.h0 = MOBILE ? Math.round(h0 * 0.8) : h0; delete el.dataset.user; fitPanes(); });
  const lg = document.createElement('div'); lg.className = 'legend'; el.appendChild(lg);
  const x = document.createElement('button'); x.className = 'x'; x.textContent = '✕'; x.title = '지우기'; x.onclick = onX; el.appendChild(x);
  if (onGear) { const g = document.createElement('button'); g.className = 'x g'; g.textContent = '⚙'; g.title = '설정'; g.onclick = onGear; el.appendChild(g); }
  col.appendChild(el);
  const ch = LC.createChart(el, {...base, layout: {...base.layout, attributionLogo: false}, timeScale: {...base.timeScale, visible: false}, rightPriceScale: {borderColor: '#2A2E39', minimumWidth: 64, scaleMargins: {top: 0.12, bottom: 0.06}}});
  const info = build(ch); axisTouch(ch, el);
  panes[k] = {el, ch, lg, ...info}; charts.push(ch);
  ch.timeScale().subscribeVisibleLogicalRangeChange(r => syncFrom(ch, r));
  ch.subscribeCrosshairMove(p => crossFrom(ch, p));
  const r = main.timeScale().getVisibleLogicalRange(); if (r) ch.timeScale().setVisibleLogicalRange(r);
  lg.innerHTML = info.leg(N - 1);
  fitPanes();
}
// 아래 칸이 많아져도 가격 차트 높이를 지킨다 — 휴대폰 55% 이상 · PC 50% 이상 (칸들을 고르게 줄임)
// 휴대폰에서 아래 칸이 3개 이상이면 탭(바닥 · RSI · MACD …)으로 하나씩 보여 준다 (낮은 칸 여러 개보다 읽기 쉬움)
let PTAB = null; const ptabs = document.createElement('div'); ptabs.className = 'ptabs';
ptabs.addEventListener('click', e => { const b = e.target.closest('[data-pk]'); if (!b) return; PTAB = b.dataset.pk; fitPanes(); });
function fitPanes() {
  const els = Object.values(panes).map(p => p.el);
  const tot = col.clientHeight || 0;
  const tabs = MOBILE && els.length >= 3;
  if (!tabs) { ptabs.remove(); els.forEach(e => { e.style.display = ''; }); }
  if (!els.length || tot < 200) return;
  const room = tot * (MOBILE ? 0.45 : 0.5);
  if (tabs) {
    if (!els.some(e => e.dataset.k === PTAB)) PTAB = els[els.length - 1].dataset.k;   // 처음엔 마지막에 켠 칸
    if (ptabs.parentNode !== col || ptabs.nextSibling !== els[0]) col.insertBefore(ptabs, els[0]);
    ptabs.innerHTML = els.map(e => `<button data-pk="${e.dataset.k}" class="${e.dataset.k === PTAB ? 'on' : ''}">${(e.dataset.nm || '').replace(/[<>&"]/g, '')}</button>`).join('');
    const h = Math.round(Math.max(70, Math.min(+els.find(e => e.dataset.k === PTAB).dataset.h0 || 100, room - 28)));
    els.forEach(e => { const on = e.dataset.k === PTAB; e.style.display = on ? '' : 'none'; if (on) e.style.height = h + 'px'; });
    return; }
  const want = els.reduce((a, e) => a + (+e.dataset.h0 || 100), 0);
  const k = want > room ? room / want : 1;
  els.forEach(e => { e.style.height = Math.max(MOBILE ? 34 : 44, Math.round((+e.dataset.h0 || 100) * k)) + 'px'; });
}
window.addEventListener('resize', () => { try { fitPanes(); applyVolTop(); } catch (e) {} });
// 패널 높이 조절 손잡이: 패널 위쪽 경계를 위아래로 끌기 (손가락 · 마우스) · 두 번 톡톡 = 원래 크기
function mkResizer(host, getH, setH, done, reset, isVol) {
  const r = document.createElement('div'); r.className = 'rz'; r.title = '위아래로 끌어 크기 조절 (휴대폰은 꾹 누른 채 밀기) · 두 번 누르면 원래대로';
  r.innerHTML = '<i></i>'; host.appendChild(r);
  let y0 = null, h0 = 0, last = 0, tm = null, sx = 0, sy = 0, pid = null;
  const start = y => { y0 = y; h0 = getH(); r.classList.add('on'); };
  const stop = () => { clearTimeout(tm); tm = null; };
  r.addEventListener('pointerdown', e => { e.preventDefault(); e.stopPropagation(); try { r.setPointerCapture(e.pointerId); } catch (x) {}
    const now = Date.now(); if (now - last < 350) { stop(); y0 = null; r.classList.remove('on'); reset(); last = 0; return; } last = now;
    if (e.pointerType === 'mouse') { start(e.clientY); return; }
    // 손가락: 0.4초 꾹 눌러야 조절 모드 (그 전에 움직이면 아무 일도 없음)
    sx = e.clientX; sy = e.clientY; pid = e.pointerId; stop();
    tm = setTimeout(() => { tm = null; start(sy); try { navigator.vibrate && navigator.vibrate(12); } catch (x) {} }, 400); });
  r.addEventListener('pointermove', e => {
    if (tm && Math.hypot(e.clientX - sx, e.clientY - sy) > 8) { stop(); return; }
    if (y0 == null) return; e.preventDefault();
    const tot = col.clientHeight || 600, dy = e.clientY - y0;
    if (isVol) setH(dy, h0); else setH(Math.round(Math.max(MOBILE ? 34 : 44, Math.min(tot * 0.75, h0 - dy)))); });
  const end = () => { stop(); if (y0 == null) return; y0 = null; r.classList.remove('on'); done(getH()); };
  r.addEventListener('pointerup', end); r.addEventListener('pointercancel', end); r.addEventListener('lostpointercapture', end);
  return r;
}
function removePane(k) { const p = panes[k]; if (!p) return; charts.splice(charts.indexOf(p.ch), 1); p.ch.remove(); p.el.remove(); delete panes[k]; fitPanes(); }
function togglePane(k, on) {
  on ? addPane(k) : removePane(k);
  PREF.panels = Object.keys(panes).filter(x => PANES[x]); if (k === 'score') PREF.noScore = !on; savePref();
  const b = document.querySelector(`[data-p="${k}"]`); if (b) b.classList.toggle('on', on);
}
// 시간축 · 십자선 동기화
let lock = false;
// 손가락 · 마우스가 지금 어느 차트를 움직이는지 (누르는 중 + 뗀 뒤 1.5초 관성) — 그 차트만 다른 칸을 따라오게 한다.
// (예전엔 아래 칸이 한 프레임 늦은 범위를 다시 위로 보내 끄는 중 화면이 앞뒤로 떨렸다)
let PDOWN = 0, ACT = null, ACT_T = 0; const PIDS = new Set();
const chartOf = el => { if (mainEl.contains(el)) return main; const p = Object.values(panes).find(x => x.el.contains(el)); return p ? p.ch : null; };
col.addEventListener('pointerdown', e => { if (e.isPrimary) PIDS.clear(); PIDS.add(e.pointerId); PDOWN = PIDS.size; ACT = chartOf(e.target); ACT_T = performance.now(); }, true);
col.addEventListener('wheel', e => { ACT = chartOf(e.target); ACT_T = performance.now(); }, {capture: true, passive: true});
['pointerup', 'pointercancel'].forEach(ev => window.addEventListener(ev, e => { PIDS.delete(e.pointerId); PDOWN = PIDS.size; ACT_T = performance.now(); }, true));
window.addEventListener('blur', () => { PIDS.clear(); PDOWN = 0; });   // 손가락 · 마우스를 창 밖에서 뗐을 때 '누르는 중'이 남지 않게
const driver = () => (ACT && (PDOWN || performance.now() - ACT_T < 1500)) ? ACT : main;
// 아래 칸은 시간축을 숨겨 두어 width() 가 늘 0 → 칸 너비로 봄 (예전엔 아래 칸에서 밀면 그 칸만 움직이고 위 차트는 그대로였다)
const okR = (ch, r) => { try { return r && r.to - r.from >= 2 && (ch === main ? ch.timeScale().width() : Object.values(panes).find(p => p.ch === ch).el.clientWidth) > 40; } catch (e) { return false; } };
function syncFrom(src, r) { if (lock || !r || src !== driver() || !okR(src, r)) return; lock = true; charts.forEach(c => { if (c !== src) c.timeScale().setVisibleLogicalRange(r); }); lock = false; }
main.timeScale().subscribeVisibleLogicalRangeChange(r => syncFrom(main, r));
// 움직이는 즉시 (같은 화면 갱신 안에서) 다른 칸도 같은 자리로 — 예전엔 아래 칸이 한 박자 늦어 최대 13봉 어긋나 보였다
// 양 끝을 넘겨 밀면 살짝만 더 가고 버팀 (예전엔 첫 봉보다 앞의 빈 화면까지 밀리고, 끝에 걸친 봉 한두 개가 화면 가득 확대됐다)
const syncNow = () => { if (!VREADY || (RANIM && !PDOWN)) return; const s = driver(); try { let r = s.timeScale().getVisibleLogicalRange(); if (!r || !okR(s, r)) return;
  const w = r.to - r.from, L = limits(w), give = o => w * 0.06 * (1 - Math.exp(-o / (w * 0.3)));
  const sh = r.from < L.lo ? L.lo - give(L.lo - r.from) - r.from : r.to > L.hi ? L.hi + give(r.to - L.hi) - r.to : 0;
  if (Math.abs(sh) < 0.01) { syncFrom(s, r); return; }
  r = {from: r.from + sh, to: r.to + sh}; lock = true; charts.forEach(c => { try { c.timeScale().setVisibleLogicalRange(r); } catch (x) {} }); lock = false; } catch (e) {} };
window.addEventListener('touchmove', e => { smTouch(300); if (FL.many) { pinchMove(e); return; } flMove(e); syncNow(); }, {passive: true});
window.addEventListener('mousemove', () => { if (PDOWN) { smTouch(300); syncNow(); } });
window.addEventListener('wheel', () => { if (performance.now() - ACT_T < 100) { smTouch(300); syncNow(); } }, {passive: true});
// 손가락으로 튕기면 놓은 순간의 빠르기로 짧게 미끄러짐 — 닿으면 바로 멈춤 · 양 끝을 넘지 않음 · 확대(두 손가락)나 십자선 보기 뒤에는 안 움직임
const FL = {id: 0, s: [], r0: null, many: false}, KN = {min: 0.2, max: 7, damp: 0.997, move: 15, wait: 50}, GO = {far: 0.45, avg: 0.3, wait: 120, lo: 1.2, hi: 2.5};   // GO: 화면 너비의 45% 넘게 쭉 밀면(평균 0.3px/ms 이상) 누르거나 끝에 닿을 때까지 1초에 1.2~2.5 화면으로 계속 감. 짧게 밀면 KN
// KN: 손을 뗀 뒤 움직임 = 트레이딩뷰와 같은 계산(lightweight-charts kinetic-animation · 속도 px/ms). 직접 하는 까닭: 아래 칸을 같은 순간에 움직이고 빈 화면 앞에서 세우려고
const flStop = () => { FL.id++; };
// 두 손가락: 손가락 사이 거리만큼 그대로 확대 · 축소하고, 잡은 봉이 손가락을 따라감 (기본 동작은 벌릴 때 너무 크고 오므릴 때 너무 작아 제자리로 안 돌아왔다)
const pinchPt = e => { const a = e.touches[0].clientX, b = e.touches[1].clientX, c = e.touches[0].clientY, d = e.touches[1].clientY, x = mainEl.getBoundingClientRect().left + (main.priceScale('left').width() || 0);
  return {d: Math.max(24, Math.hypot(a - b, c - d)), x: (a + b) / 2 - x}; };
function pinchStart(e) { FL.p = null; if (e.touches.length !== 2) return; const r = main.timeScale().getVisibleLogicalRange(), W = main.timeScale().width(); if (!r || W < 40) return;
  const q = pinchPt(e), w = r.to - r.from; FL.p = {d: q.d, w, a: r.from + q.x / W * w}; }
function pinchMove(e) { if (e.touches.length !== 2 || !FL.p || !main.options().handleScale.mouseWheel) return; const W = main.timeScale().width(), q = pinchPt(e);
  const w = Math.max(10, Math.min(N * 1.1 + RPAD(), FL.p.w * FL.p.d / q.d)), L = limits(w); let f0 = FL.p.a - q.x / W * w; f0 = Math.max(L.lo, Math.min(L.hi - w, f0));
  const nr = {from: f0, to: f0 + w}; lock = true; charts.forEach(c => { try { c.timeScale().setVisibleLogicalRange(nr); } catch (x) {} }); lock = false; }
col.addEventListener('touchstart', e => { flStop(); if (e.touches.length > 1) { FL.many = true; pinchStart(e); return; } FL.many = false; const t = e.touches[0]; FL.s = []; FL.o = [t.clientX, t.clientY, performance.now()]; FL.l = null; FL.f = null; FL.r0 = main.timeScale().getVisibleLogicalRange(); }, {capture: true, passive: true});
window.addEventListener('touchstart', flStop, {capture: true, passive: true}); window.addEventListener('mousedown', flStop, true); col.addEventListener('wheel', flStop, {capture: true, passive: true});
function flMove(e) { if (e.touches.length !== 1 || FL.many || !FL.o) return; const x = e.touches[0].clientX, y = e.touches[0].clientY, now = performance.now(), S = FL.s; if (!FL.l || Math.abs(x - FL.l[0]) >= 2) FL.l = [x, now];
  if (!FL.f) { if (Math.abs(x - FL.o[0]) + Math.abs(y - FL.o[1]) >= 5) FL.f = [x, now]; return; }   // 5px 움직인 때부터 시각을 재고
  if (!S.length) { if (x !== FL.f[0]) S.push([x, FL.f[1]]); return; }                               // 거리는 그다음 자리부터 (원래 부품과 같은 순서)
  if (Math.abs(x - S[S.length - 1][0]) < KN.move) return; S.push([x, now]); if (S.length > 4) S.shift(); }   // 15px 넘게 움직인 자리만, 최근 4개
function flSpeed(S) { let sum = 0, tot = 0, sg = 0;   // 최근 세 구간의 빠르기를 거리로 가중 평균, 방향이 바뀌면 거기까지만
  for (let i = S.length - 1; i > 0; i--) { const d = S[i][0] - S[i - 1][0], q = d / Math.max(1, S[i][1] - S[i - 1][1]), g = Math.sign(d); if (sg && g !== sg) break; sg = g;
    sum += d * g * Math.min(KN.max, Math.abs(q)); tot += d * g; }
  return tot ? sg * sum / tot : 0; }
window.addEventListener('touchend', e => { if (e.touches.length) return; const S = FL.s, o = FL.o, l = FL.l, now = performance.now(); FL.s = []; FL.o = null; if (FL.many || S.length < 2 || !FL.r0 || !o || !l) return;
  const r = driver().timeScale().getVisibleLogicalRange(), W = main.timeScale().width(); if (!r || W < 40 || Math.abs(r.from - FL.r0.from) < 0.5) return;
  const far = l[0] - o[0], av = far / Math.max(1, l[1] - o[2]), go = Math.abs(far) >= W * GO.far && Math.abs(av) >= GO.avg && now - l[1] <= GO.wait && (S[S.length - 1][0] - S[S.length - 2][0]) * far > 0;
  if (!go && now - S[S.length - 1][1] > KN.wait) return;
  const v = go ? Math.sign(far) * Math.max(Math.abs(flSpeed(S)), Math.abs(av)) : flSpeed(S), w = r.to - r.from, px = w / W; if (Math.abs(v) < KN.min) return;
  const dir = v > 0 ? -1 : 1, L = limits(w), home = (N - 1) + RPAD(), soft = go ? home : (N - 1) + Math.max(RPAD() + 2, w * 0.5),   // 과거에서 최근으로 올 때는 최근 봉이 보이는 자리에서 섬. 거기서 또 밀면 빈 미래로 끝까지
    end = dir > 0 ? (r.to < home ? soft : L.hi) - w : L.lo, ln = Math.log(KN.damp), dur = go ? Infinity : Math.log(ln / -Math.abs(v)) / ln, vc = Math.max(GO.lo, Math.min(GO.hi, Math.abs(v) * 1000 / W)) * w / 1000, v0 = Math.abs(v) * px,
    X = go ? t => vc * t + (v0 - vc) * 200 * (1 - Math.exp(-t / 200)) : t => v0 * (Math.pow(KN.damp, t) - 1) / ln;   // 봉
  const id = ++FL.id, t0 = performance.now(); let tp = 0, f0 = r.from;
  const step = () => { if (id !== FL.id || PDOWN) return; const t = Math.min(dur, performance.now() - t0), rem = (end - f0) * dir; if (!(rem > 0.05)) return;
    f0 += dir * Math.min(X(t) - X(tp), rem * (1 - Math.exp(-(t - tp) / 60))); tp = t;   // 끝이 가까우면 짧게 느려져 거기서 멈춤
    ACT_T = performance.now(); smTouch(300); const nr = {from: f0, to: f0 + w}; lock = true; charts.forEach(c => { try { c.timeScale().setVisibleLogicalRange(nr); } catch (x) {} }); lock = false;
    if (t < dur) requestAnimationFrame(step); };
  requestAnimationFrame(step); }, {passive: true});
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
function dstr(t) { if (D.intraday) t = kst(t); const d = new Date(t * 1000), s = d.toISOString(); if (D.intraday) return s.slice(0, 16).replace('T', ' ') + ` (${WK[d.getUTCDay()]})`;
  if (D.tf === '월') return s.slice(0, 7); return s.slice(0, 10) + ` (${WK[d.getUTCDay()]})`; }
const SIG = new Map(D.mk.map(m => [m.i, m])), EVI = new Map(); D.ev.forEach(e => EVI.set(e.i, (EVI.get(e.i) || []).concat([e])));
const E50 = ema(C, 50), E200 = ema(C, 200);
function legends(i) {
  if (i == null) i = N - 1;
  const prev = i > 0 ? C[i - 1] : O[i], ch = (C[i] / prev - 1) * 100, cls = ch >= 0 ? 'up' : 'dn';
  let cm = '';
  if (cmpSeries.length) cm = '<br>' + D.cmp.map((c, j) => `<span style="color:${CMPCOL[j % 4]}">${escH(c.name)}</span>`).join(' · ') + ' <span style="color:#5D6378">(% 비교)</span>';
  document.getElementById('lg').innerHTML = `<b style="color:#9AA0B4">${D.tf}${CT !== 'c' ? ' · ' + CT_NAME[CT] : ''}</b> 시 <b>${f(O[i])}</b> 고 <b>${f(H[i])}</b> 저 <b>${f(L[i])}</b> 종 <b class="${cls}">${f(C[i])}</b> <span class="${cls}">${ch >= 0 ? '+' : ''}${ch.toFixed(2)}%</span>${D.bot && D.bot[i] != null && !panes.score && !(MOBILE && innerWidth < 420) ? ` <span style="color:#00C853;font-size:.92em">바닥 ${D.bot[i].toFixed(0)}</span>` : ''}${D.top && D.top[i] != null && !panes.score && !(MOBILE && innerWidth < 420) ? ` <span style="color:#FF5252;font-size:.92em">고점 ${D.top[i].toFixed(0)}</span>` : ''}${cm}`;
  Object.values(panes).forEach(p => p.lg.innerHTML = p.leg(i));
  legCustom(i);
}
const tip = document.getElementById('tip');
function showTip(p) {
  if (!PREF.tipBox || !p.time || !p.point || p.point.x < 0 || p.point.y < 0) { tip.style.display = 'none'; return; }   // 따라다니는 봉 정보 상자: 기본 끔 (표시 메뉴에서 켬)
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
    ${s ? `<div class="sig" style="color:${s.k === 'B' ? '#00E676' : '#FF1744'}">${s.k === 'B' ? '▲ 바닥 신호' : '▼ 고점 신호'} ${escH(s.text.replace(/^\S+\s*/, ''))}점</div>` : ''}
    ${evs.map(e => `<div class="sig" style="color:${e.k === 'E' ? '#FFD54F' : e.k === 'D' ? '#26A69A' : '#CE93D8'}">● ${escH(e.text)}</div>`).join('')}`;
  tip.style.display = 'block';
  const W = mainEl.clientWidth, Hh = mainEl.clientHeight, w = tip.offsetWidth, h = tip.offsetHeight;
  let x = p.point.x + 18, y = p.point.y + 14;
  if (x + w > W - 70) x = p.point.x - w - 18;
  if (y + h > Hh - 30) y = Math.max(4, Hh - h - 30);
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
}
main.subscribeCrosshairMove(p => { crossFrom(main, p); if (TOOL === 'cursor' && !DRAG) showTip(p); else tip.style.display = 'none'; });

const toast = document.getElementById('toast');
const say = (m) => { toast.textContent = m; toast.style.display = m ? 'block' : 'none'; };

// ---------- 버튼 ----------
const bar1 = document.getElementById('bar1'), bar2 = document.getElementById('bar2');
const mkBtn = (parent, txt, attrs, on, fn, cls) => { const b = document.createElement('button'); b.textContent = txt; if (cls) b.className = cls;
  Object.entries(attrs || {}).forEach(([k, v]) => b.dataset[k] = v); if (on) b.classList.add('on'); b.onclick = () => fn(b); parent.appendChild(b); return b; };
const lbl = (p, t) => { const s = document.createElement('span'); s.className = 'lbl'; s.textContent = t; p.appendChild(s); };
const sep = p => { const s = document.createElement('span'); s.className = 'sep'; p.appendChild(s); };
// 기간
const span = (D.t[N - 1] - D.t[0]) / 86400;
const RANGES = [['1일', 1], ['5일', 5], ['1개월', 31], ['3개월', 92], ['6개월', 183], ['1년', 366], ['3년', 1096], ['5년', 1827], ['전체', 0]];
const RPAD = () => PREF.ov.ichi ? 28 : MOBILE ? 7 : 12;   // 오른쪽 빈 봉 (존 이름표 자리)
// 화면 가로 범위는 여기 하나로만 정한다 (처음 그리기 · 기간 버튼 · 저장 화면 · 더블탭 · 끝 제한 · 크기 변경)
let LASTV = null, RZ_T = 0;
function setView(r) { if (!r) return; flStop(); LASTV = {from: r.from, to: r.to}; charts.forEach(c => { try { c.timeScale().setVisibleLogicalRange(LASTV); } catch (e) {} }); }
function range(days) { if (!days) { setView({from: 0, to: N + RPAD()}); return; }
  const from = D.t[N - 1] - days * 86400; let i = D.t.findIndex(t => t >= from); if (i < 0) i = 0;
  setView({from: Math.max(0, i - 0.5), to: N + RPAD()}); }
// 크기 변경(주소창 숨김 · 전체화면 · 칸 높이)은 범위를 바꾸지 않고 폭만 — 직전 범위를 그대로 다시 적용
let PLOTW = 0;
main.timeScale().subscribeVisibleLogicalRangeChange(r => { if (!VREADY || !okR(main, r) || performance.now() - RZ_T <= 400) return;
  const w = main.timeScale().width(), wch = PLOTW && w !== PLOTW; PLOTW = w;
  if (wch && !RANIM && !PDOWN && performance.now() - ACT_T > 1500) { const v = LASTV; requestAnimationFrame(() => setView(v)); return; }   // 가격 숫자 칸 너비만 바뀜 → 보던 구간 그대로
  LASTV = {from: r.from, to: r.to}; });
{ let w0 = 0, h0 = 0, raf = 0;
  try { new ResizeObserver(() => { const w = mainEl.clientWidth, h = mainEl.clientHeight; if (w === w0 && h === h0) return;
    const wch = w !== w0; w0 = w; h0 = h; if (!wch) return;   // 높이만 바뀜 → 가로 범위는 그대로라 할 일 없음
    RZ_T = performance.now(); if (w < 60 || !LASTV) return;
    cancelAnimationFrame(raf); raf = requestAnimationFrame(() => { const v = LASTV; setView(v); setTimeout(() => setView(v), 120); });
  }).observe(mainEl); } catch (e) {} }
const minDays = D.intraday ? 0 : D.tf === '일' ? 20 : D.tf === '주' ? 150 : 700;
mkBtn(bar1, '⛶ 전체보기', {}, false, () => setFull(true), 'fullbtn').title = '크게 보기 — 드로잉 도구 · 지표 추가';
sep(bar1);
RANGES.forEach(([t, d]) => { if (d && (d < minDays || d > span * 1.05)) return;
  mkBtn(bar1, t, {r: d}, false, b => { document.querySelectorAll('[data-r]').forEach(x => x.classList.remove('on')); b.classList.add('on'); range(+b.dataset.r); }); });
sep(bar1);
// 가격 지표
lbl(bar1, '캔들');
mkBtn(bar1, '하이킨아시', {}, PREF.ov.ha, b => { PREF.ov.ha = !PREF.ov.ha; savePref(); setHA(PREF.ov.ha); }).id = 'bHA';
sep(bar1); lbl(bar1, '지표');
Object.entries(OV).forEach(([k, o]) => { if (o.only === 'intraday' && !D.intraday) return;
  mkBtn(bar1, o.lbl, {o: k}, PREF.ov[k], b => { b.classList.toggle('on'); PREF.ov[k] = b.classList.contains('on'); savePref(); setOv(k, PREF.ov[k]); }); });
mkBtn(bar1, '매물대', {f: 'sr'}, PREF.ov.sr, b => { b.classList.toggle('on'); PREF.ov.sr = b.classList.contains('on'); savePref(); setSR(PREF.ov.sr); });
if (D.lines.some(l => l.g === 'buy')) mkBtn(bar1, '매수', {f: 'buy'}, PREF.ov.buy, b => { b.classList.toggle('on'); PREF.ov.buy = b.classList.contains('on'); savePref(); setPlan(); });
if (D.lines.some(l => l.g === 'sell')) mkBtn(bar1, '매도', {f: 'sell'}, PREF.ov.sell, b => { b.classList.toggle('on'); PREF.ov.sell = b.classList.contains('on'); savePref(); setPlan(); });
mkBtn(bar1, '신호', {f: 'sig'}, PREF.ov.sig, b => { b.classList.toggle('on'); PREF.ov.sig = b.classList.contains('on'); savePref(); setMarkers(); }).title = '▲바닥 = 바닥 신호 (바닥 점수 60+ & 반등 봉) · ▼고점 = 고점 신호 (고점 점수 60+ & 꺾임 봉) — 숫자는 그 날 점수';
if (D.ev.length) mkBtn(bar1, '이벤트', {f: 'ev'}, PREF.ov.ev, b => { b.classList.toggle('on'); PREF.ov.ev = b.classList.contains('on'); savePref(); setMarkers(); }).title = '실적 = 실적 발표일 · 배당락 = 배당락일 · 분할 = 주식 분할일';
mkBtn(bar1, '로그', {}, PREF.ov.log, b => { b.classList.toggle('on'); PREF.ov.log = b.classList.contains('on'); savePref(); if (!cmpSeries.length) setCmp(false); });
// 아래 패널
lbl(bar2, '패널');
Object.entries(PANES).forEach(([k, p]) => { if (k === 'score' && !D.bot.length) return; mkBtn(bar2, p.lbl, {p: k}, false, () => togglePane(k, !panes[k])); });
sep(bar2); mkBtn(bar2, '⤢ 맞춤', {}, false, () => { VZ = 1; VOFF = 0; applyVZ(); setView({from: 0, to: N + RPAD()}); });
mkBtn(bar2, '↺ 초기화', {}, false, () => resetChart()).title = '차트 설정을 처음 상태로';

/*__FULL_JS__*/
// ---------- 시작 ----------
Object.keys(OV).forEach(k => { if (PREF.ov[k] && !(OV[k].only === 'intraday' && !D.intraday)) setOv(k, true); });
setPlan(); setSR(PREF.ov.sr); setMarkers(); setCmp(false); setCT(PREF.ov.ct);
[...new Set((PREF.noScore ? [] : ['score']).concat(PREF.panels || []))].forEach(k => { if (PANES[k] && !(k === 'score' && !D.bot.length)) addPane(k); });  // 바닥/고점 점수는 기본 표시 (끄면 꺼진 채로)
document.querySelectorAll('[data-p]').forEach(b => b.classList.toggle('on', !!panes[b.dataset.p]));
const dd = D.days || (D.intraday ? 5 : 366);
range(dd > span ? 0 : dd);
const rb = [...document.querySelectorAll('[data-r]')].find(b => +b.dataset.r === dd); if (rb) rb.classList.add('on');
legends();
// 같은 종목·봉을 곧바로 다시 그릴 때(뒤에서 받은 매수선·일정을 붙이는 등) 보던 구간을 그대로 (3분 안)
(function () {
  let SS = null; try { SS = window.sessionStorage; } catch (e) {}
  if (!SS) return;
  const VK = 'bf_vr2:' + D.key + ':' + D.tf;   // v2: 예전 키에 남은 잘못된 화면은 버림
  try {
    const v = JSON.parse(SS.getItem(VK) || 'null');
    if (v && Date.now() - v.at < 180000) {
      let i = D.t.findIndex(t => t >= v.t0); if (i < 0) i = 0;
      const fr = i + (v.f0 || 0), w = (N - 1) + (+v.tr || 0) - fr;
      if (v.vz > 0) { VZ = Math.max(0.25, Math.min(3, +v.vz)); VOFF = +v.vo || 0; if (vzOn()) applyVZ(); }   // 세로 확대도 그대로
      if (w >= 5) { const L = limits(w), f = Math.max(L.lo, Math.min(L.hi - w, fr)); setView({from: f, to: f + w}); }   // 보던 자리 · 확대 그대로, 양 끝 제한 안에서만
    }
  } catch (e) {}
  // 미는 도중에도 0.15초마다 + 차트가 바뀌기 직전에 적어 둔다 (예전엔 멈춘 뒤에만 적어서, 미는 도중 다시 그려지면 처음 자리로 돌아갔다)
  let tm = null;
  const saveV = () => { tm = null; if (!VREADY || !LASTV) return; try { const r = LASTV, i = Math.max(0, Math.min(N - 1, Math.round(r.from)));
    SS.setItem(VK, JSON.stringify({t0: D.t[i], f0: r.from - i, tr: r.to - (N - 1), vz: VZ, vo: VOFF, at: Date.now()})); } catch (e) {} };
  main.timeScale().subscribeVisibleLogicalRangeChange(() => { if (!tm) tm = setTimeout(saveV, 150); });
  window.addEventListener('pagehide', saveV);
})();
// 화면 범위는 늘 '실제 마지막 캔들 + 오른쪽 여백(PC 12봉 · 휴대폰 7봉)' 기준.
// 빈 미래 쪽은 캔들이 왼쪽에 8%(최소 5봉) 남을 때까지 자유롭게 — 더 밀면 손을 뗀 뒤 되돌림 (예전엔 절반에서 막혀 '더 안 간다'고 느껴졌다)
// 끄는 중 · 관성으로 미끄러지는 중에는 건드리지 않고, 손을 떼고 멈춘 뒤 한 번만 부드럽게 (0.2초) 제자리로
// (왼쪽도 같음: 첫 봉보다 앞은 화면의 10% 까지만 — 예전엔 빈 화면까지 계속 밀렸다)
let RCLAMP = 0, RANIM = 0;
function limits(w) { const lo = -Math.max(3, w * 0.1); return {lo: w >= N ? Math.min(lo, N + 1 + RPAD() - w - 3) : lo, hi: (N - 1) + Math.max(RPAD() + 2, w - Math.max(5, w * 0.08))}; }
function clampRight() { RCLAMP = 0; if (PDOWN) return; const r = main.timeScale().getVisibleLogicalRange(); if (!r) return;
  if (!okR(main, r)) return;
  const w = r.to - r.from, L = limits(w), d = r.to > L.hi ? r.to - L.hi : Math.min(0, r.from - L.lo);   // 마지막 캔들이 왼쪽 끝 가까이 올 때까지는 자유롭게 (트레이딩뷰처럼)
  if (w < 10) { const nf = Math.min((r.from + r.to) / 2 - 5, N - 6); setView({from: nf, to: nf + 10}); return; }   // 너무 확대 (캔들 몇 개뿐) → 최소 10봉 · 빈 미래 5봉 이하
  if (Math.abs(d) <= 0.5) return;
  smTouch(500); const t0 = performance.now(); let done = false;
  const put = e => { RANIM = 1; const nr = {from: r.from - d * e, to: r.to - d * e}; charts.forEach(c => { try { c.timeScale().setVisibleLogicalRange(nr); } catch (x) {} }); };
  const end = () => { done = true; LASTV = main.timeScale().getVisibleLogicalRange() || LASTV; setTimeout(() => { RANIM = 0; }, 50); };
  const step = () => { if (done) return; if (PDOWN) return end(); const k = Math.min(1, (performance.now() - t0) / 200); put(1 - Math.pow(1 - k, 3));
    if (k < 1) requestAnimationFrame(step); else end(); };
  requestAnimationFrame(step);
  setTimeout(() => { if (!done && !PDOWN) { put(1); end(); } }, 320); }   // 화면 갱신이 느린 때(백그라운드 등)에도 끝에는 꼭 제자리
main.timeScale().subscribeVisibleLogicalRangeChange(r => { if (!r || RANIM) return; clearTimeout(RCLAMP); RCLAMP = setTimeout(clampRight, 220); });   // 마지막 움직임 0.22초 뒤
window.addEventListener('pointerup', () => { if (!RANIM) { clearTimeout(RCLAMP); RCLAMP = setTimeout(clampRight, 220); } }, true);
// 범위가 제대로 들어간 것을 확인한 뒤에 차트를 보여 줌 (보통 0.1~0.2초 · 길어도 2.5초)
{ let ok = 0, same = 0, w = 0, f0 = 0, fr = 0;   // fr: 실제로 화면이 그려진 횟수 (느린 기기에서 그려지기도 전에 숨김이 풀리지 않게 시간 대신 셈)
  const cnt = () => { fr++; if (!VREADY) requestAnimationFrame(cnt); }; requestAnimationFrame(cnt);
  const chk = () => { if (VREADY) return; const r = main.timeScale().getVisibleLogicalRange(), W = main.timeScale().width();
    const st = r && W === w && W > 40; ok = st && LASTV && Math.abs(r.from - LASTV.from) < 1 && Math.abs(r.to - LASTV.to) < 1 ? ok + 1 : 0;
    same = st && Math.abs(r.from - f0) < 0.01 ? same + 1 : 0; w = W; f0 = r ? r.from : 0;
    if (fr >= 2 && ok >= 2 || fr >= 8 && same >= 6 || fr >= 50) return reveal();
    if (!ok) setView(LASTV); setTimeout(chk, 40); };
  chk(); }
// 두 번 톡톡 / 두 번 클릭 (빈 곳) = 처음 화면으로 — 이름표(색칠 강조) · 그림(설정) 위에서는 그쪽이 먼저
let HOME_T = 0;
function homeView() { if (Date.now() - HOME_T < 400) return; HOME_T = Date.now();
  try { VZ = 1; VOFF = 0; applyVZ(); } catch (e) {}
  range(dd > span ? 0 : dd); }
main.subscribeDblClick(prm => { const pt = prm && prm.point; if (!pt) return;
  try { if (typeof labAt === 'function' && labAt(pt)) return; } catch (e) {}
  if (FULL) { if (typeof TOOL !== 'undefined' && TOOL !== 'cursor') return;
    try { const q = {x: pt.x + (main.priceScale('left').width() || 0), y: pt.y}; if (typeof DRAWS === 'function' && DRAWS().some(d => hitOne(d, q, 7))) return; } catch (e) {} }
  homeView(); });
// 버튼 줄도 마우스로 끌어서 가로 이동
[bar1, bar2].forEach(el => { let d = false, x0 = 0, s0 = 0;   // 위 줄(bar0)은 tvfull 에서 (종목 고정 · 휠 · 클릭 구분)
  el.addEventListener('mousedown', e => { d = true; x0 = e.pageX; s0 = el.scrollLeft; });
  window.addEventListener('mouseup', () => d = false);
  el.addEventListener('mousemove', e => { if (d) el.scrollLeft = s0 - (e.pageX - x0); }); });
</script></body></html>"""

_TPL = _HTML
_CACHE: dict = {}


def _page_html() -> str:
    """차트 HTML 틀 + 전체보기(tvfull) · 축 터치 코드. 매번 지금 불러온 모듈에서 가져온다
    (서버가 tvfull 만 새로 불러오고 이 파일은 그대로 둘 때 예전 차트 코드가 나가던 문제 방지). 같은 코드면 캐시."""
    import sys
    from . import axistouch, tvfull  # noqa: F401
    tf, ax = sys.modules[tvfull.__name__], sys.modules[axistouch.__name__]
    k = (id(tf.FULL_JS), id(tf.FULL_CSS), id(tf.FULL_HTML), id(ax.AXIS_JS))
    if _CACHE.get("k") != k:
        _CACHE.update(k=k, v=_TPL.replace("/*__AXIS_JS__*/", ax.AXIS_JS).replace("/*__FULL_CSS__*/", tf.FULL_CSS)
                      .replace("/*__FULL_HTML__*/", tf.FULL_HTML).replace("/*__FULL_JS__*/", tf.FULL_JS))
    return _CACHE["v"]

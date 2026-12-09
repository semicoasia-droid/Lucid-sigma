"""차트 전체보기 — TradingView 처럼 많은 그리기 도구 (피보나치 · 갠 · 패턴 · 엘리어트 · 주기 · 도형 · 화살표 · 메모).

XT[키] = {n: 찍을 점 수 (99 = 여러 점, 마지막 점을 한 번 더 누르면 끝), nm: 이름, c: 기본 색, draw: 그리기}
선택(누르기) 판정은 그리기 함수를 '기록용 붓'으로 한 번 더 돌려 자동으로 계산한다 → 도구마다 따로 만들 필요 없음.
"""

XT_JS = r"""
// ================= 추가 그리기 도구 =================
const XL = (x, a, b) => { x.beginPath(); x.moveTo(a.x, a.y); x.lineTo(b.x, b.y); x.stroke(); };
const XPL = (x, ps, close) => { if (!ps.length) return; x.beginPath(); ps.forEach((p, i) => i ? x.lineTo(p.x, p.y) : x.moveTo(p.x, p.y)); if (close) x.closePath(); x.stroke(); };
const XF = (x, ps, col, a) => { if (ps.length < 3) return; x.save(); x.fillStyle = rgba(col, a); x.beginPath(); ps.forEach((p, i) => i ? x.lineTo(p.x, p.y) : x.moveTo(p.x, p.y)); x.closePath(); x.fill(); x.restore(); };
const XTX = (x, t, px, py, col, al, fs, bl) => { x.save(); x.font = `700 ${fs || 11.5}px Pretendard, sans-serif`; x.fillStyle = col; x.textAlign = al || 'left'; x.textBaseline = bl || 'middle'; x.fillText(t, px, py); x.restore(); };
const XD = (x, fn) => { x.save(); x.setLineDash([4, 4]); fn(); x.restore(); };
const XW = (x, w, fn) => { x.save(); x.lineWidth = w; fn(); x.restore(); };
const mid2 = (a, b) => ({x: (a.x + b.x) / 2, y: (a.y + b.y) / 2});
const lev = (a, b, k) => ({x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k});
const far = (o, p, both) => extend(o, p, both)[1];
const ray = (x, o, p) => XL(x, o, far(o, p));
const FCOL = ['#787B86', '#F23645', '#FF9800', '#4CAF50', '#089981', '#00BCD4', '#787B86', '#2962FF', '#F23645', '#9C27B0', '#E91E63', '#FF9800'];
const pr = (a, b) => { const dp = b - a; return `${dp >= 0 ? '+' : ''}${f(dp)} (${dp >= 0 ? '+' : ''}${(dp / a * 100).toFixed(2)}%)`; };
function tbox(x, txt, X, Y, bg, fg, fs, al) {   // 둥근 글자 상자 (al: 'c' 가운데 / 'r' 오른쪽 끝)
  fs = fs || 12.5; x.save(); x.font = `700 ${fs}px Pretendard, sans-serif`; const w = x.measureText(txt).width + 14, h = fs + 10;
  const x0 = al === 'c' ? X - w / 2 : al === 'r' ? X - w : X; x.fillStyle = bg; x.beginPath(); (x.roundRect ? x.roundRect(x0, Y - h / 2, w, h, 5) : x.rect(x0, Y - h / 2, w, h)); x.fill();
  x.fillStyle = fg || '#fff'; x.textBaseline = 'middle'; x.textAlign = 'left'; x.fillText(txt, x0 + 7, Y + 0.5); x.restore(); return {x: x0, y: Y - h / 2, w, h}; }
function hlvl(x, P, levels, priceOf, x0, x1, alpha) {   // 가로 레벨 줄 + 이름표 + 옅은 띠
  let py = null; levels.forEach((lv, i) => { const p = priceOf(lv), y = candle.priceToCoordinate(p); if (y == null) return; const col = FCOL[i % FCOL.length];
    if (py != null && alpha) { x.save(); x.fillStyle = rgba(col, alpha); x.fillRect(x0, Math.min(py, y), x1 - x0, Math.abs(y - py)); x.restore(); }
    x.save(); x.strokeStyle = col; x.lineWidth = 1; XL(x, {x: x0, y}, {x: x1, y}); x.restore(); XTX(x, `${lv} (${f(p)})`, x0 + 3, y - 2, col, 'left', 11, 'bottom'); py = y; }); }
function vlvl(x, l0, unit, levels, H, lbl) {   // 세로 시간 줄
  levels.forEach((lv, i) => { const X = l2x(l0 + unit * lv); if (X == null) return; const col = FCOL[i % FCOL.length];
    x.save(); x.strokeStyle = col; x.lineWidth = 1; XL(x, {x: X, y: 0}, {x: X, y: H}); x.restore(); XTX(x, lbl ? lbl(lv) : String(lv), X + 3, 12, col, 'left', 10.5); }); }
function ptLabels(x, P, labs, c) {   // 패턴 · 파동 꼭짓점 이름 (위쪽 꼭지는 위에, 아래쪽은 아래에)
  P.forEach((p, i) => { const t = labs[i]; if (!t) return; const nb = [P[i - 1], P[i + 1]].filter(Boolean), up = !nb.length || nb.every(q => q.y >= p.y);
    tbox(x, t, p.x, p.y + (up ? -15 : 15), c, '#fff', 11.5, 'c'); }); }
function ratioLine(x, a, b, r, c) { XD(x, () => { x.save(); x.strokeStyle = rgba(c, .7); x.lineWidth = 1; XL(x, a, b); x.restore(); });
  if (isFinite(r)) tbox(x, r.toFixed(3), (a.x + b.x) / 2, (a.y + b.y) / 2, '#2A2E39', '#D1D4DC', 10.5, 'c'); }
const PRC = (i, d) => d.pts[i] ? d.pts[i].p : 0;
function pattern(x, P, d, c, labs, tris, ratios) {
  (tris || []).forEach(t => { if (t.every(i => P[i])) XF(x, t.map(i => P[i]), c, d.fill ?? 0.16); });
  XPL(x, P); (ratios || []).forEach(([i, j, fn]) => { if (P[i] && P[j]) ratioLine(x, P[i], P[j], fn(), c); }); ptLabels(x, P, labs, c); }
const RT = (d, a, b, c2, e) => () => Math.abs(PRC(e, d) - PRC(c2, d)) / Math.abs(PRC(b, d) - PRC(a, d));
function pfork(x, o, b, c2, col, fillA) { const m = mid2(b, c2), dx = m.x - o.x, dy = m.y - o.y, K = 5000 / (Math.hypot(dx, dy) || 1), fr = p => ({x: p.x + dx * K, y: p.y + dy * K});
  XF(x, [b, fr(b), fr(c2), c2], col, fillA ?? 0.06); XL(x, o, fr(m)); XL(x, b, fr(b)); XL(x, c2, fr(c2)); XL(x, b, c2); }
function elliott(labs) { return {n: labs.length, part: true, c: '#2962FF', draw: (x, P, d, W, H, c) => { XPL(x, P); ptLabels(x, P, labs.map(t => t && `(${t})`), c); }}; }
const qbez = (x, a, cp, b) => { x.beginPath(); x.moveTo(a.x, a.y); x.quadraticCurveTo(cp.x, cp.y, b.x, b.y); x.stroke(); };
const nrm = (a, b) => { const dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy) || 1; return {ux: dx / L, uy: dy / L, nx: -dy / L, ny: dx / L, L}; };
function arrowHead(x, a, b, c, sz) { const {ux, uy, nx, ny} = nrm(a, b), s = sz || 11;
  x.save(); x.fillStyle = c; x.beginPath(); x.moveTo(b.x, b.y); x.lineTo(b.x - ux * s + nx * s * .55, b.y - uy * s + ny * s * .55); x.lineTo(b.x - ux * s - nx * s * .55, b.y - uy * s - ny * s * .55); x.closePath(); x.fill(); x.restore(); }
const FIBR = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
const XT = {
  // ----- 선 -----
  info: {n: 2, nm: '정보 선', draw: (x, [a, b], d) => { XL(x, a, b); const bars = Math.round(t2l(d.pts[1].t) - t2l(d.pts[0].t)), deg = Math.atan2(a.y - b.y, b.x - a.x) * 180 / Math.PI;
    tbox(x, `${pr(d.pts[0].p, d.pts[1].p)} · ${bars}봉 · ${deg.toFixed(1)}°`, b.x + 8, b.y, '#1E2230', '#fff', 11.5); }},
  extl: {n: 2, nm: '연장 선', draw: (x, [a, b]) => { const [u, v] = extend(a, b, true); XL(x, u, v); }},
  angle: {n: 2, nm: '추세 각도', draw: (x, [a, b], d, W, H, c) => { XL(x, a, b); const r = Math.max(24, Math.min(60, Math.hypot(b.x - a.x, b.y - a.y) * .6)), th = Math.atan2(b.y - a.y, b.x - a.x);
    XD(x, () => XL(x, a, {x: a.x + r * 1.5, y: a.y})); x.beginPath(); x.arc(a.x, a.y, r, Math.min(0, th), Math.max(0, th)); x.stroke();
    XTX(x, `${(-th * 180 / Math.PI).toFixed(1)}°`, a.x + r + 6, a.y + (th < 0 ? -9 : 9), c); }},
  cross: {n: 1, nm: '십자 선', c: '#2962FF', draw: (x, [a], d, W, H, c) => { XL(x, {x: 0, y: a.y}, {x: W, y: a.y}); XL(x, {x: a.x, y: 0}, {x: a.x, y: H}); label(x, f(d.pts[0].p), W - 2, a.y, c, '#fff', 'r'); }},
  // ----- 채널 -----
  regr: {n: 2, nm: '회귀 추세', c: '#2962FF', draw: (x, P, d, W, H, c) => {
    let i0 = Math.round(t2l(d.pts[0].t)), i1 = Math.round(t2l(d.pts[1].t)); if (i0 > i1) [i0, i1] = [i1, i0]; i0 = Math.max(0, i0); i1 = Math.min(N - 1, i1);
    if (i1 - i0 < 2) { XL(x, P[0], P[1]); return; }
    let n = 0, sx = 0, sy = 0, sxx = 0, sxy = 0; for (let i = i0; i <= i1; i++) { n++; sx += i; sy += C[i]; sxx += i * i; sxy += i * C[i]; }
    const k = (n * sxy - sx * sy) / ((n * sxx - sx * sx) || 1), b0 = (sy - k * sx) / n; let ss = 0; for (let i = i0; i <= i1; i++) ss += (C[i] - b0 - k * i) ** 2;
    const sd = Math.sqrt(ss / n) * 2, pt = (i, o) => ({x: l2x(i), y: candle.priceToCoordinate(b0 + k * i + o)});
    const u0 = pt(i0, sd), u1 = pt(i1, sd), l0 = pt(i0, -sd), l1 = pt(i1, -sd), m0 = pt(i0, 0), m1 = pt(i1, 0); if ([u0, u1, l0, l1].some(p => p.x == null || p.y == null)) return;
    XF(x, [u0, u1, m1, m0], '#2962FF', .1); XF(x, [m0, m1, l1, l0], '#F23645', .1); XL(x, u0, u1); XL(x, l0, l1); XD(x, () => XL(x, m0, m1)); }},
  flat: {n: 3, nm: '평평한 위/아래', c: '#FF9800', draw: (x, [a, b, c2], d, W, H, c) => { const A = {x: a.x, y: c2.y}, B = {x: b.x, y: c2.y};
    XF(x, [a, b, B, A], c, d.fill ?? 0.1); XL(x, a, b); XL(x, A, B); }},
  disj: {n: 4, nm: '분리 채널', c: '#FF9800', draw: (x, [a, b, c2, e], d, W, H, c) => { XF(x, [a, b, e, c2], c, d.fill ?? 0.1); XL(x, a, b); XL(x, c2, e); }},
  // ----- 피치포크 -----
  pf: {n: 3, nm: '피치포크', c: '#F23645', draw: (x, [a, b, c2], d, W, H, c) => pfork(x, a, b, c2, c, d.fill)},
  schiff: {n: 3, nm: '쉬프 피치포크', c: '#F23645', draw: (x, [a, b, c2], d, W, H, c) => { const o = {x: a.x, y: (a.y + b.y) / 2}; XD(x, () => XL(x, a, o)); pfork(x, o, b, c2, c, d.fill); }},
  mschiff: {n: 3, nm: '수정 쉬프 피치포크', c: '#F23645', draw: (x, [a, b, c2], d, W, H, c) => { const o = mid2(a, b); XD(x, () => XL(x, a, o)); pfork(x, o, b, c2, c, d.fill); }},
  inpf: {n: 3, nm: '안쪽 피치포크', c: '#F23645', draw: (x, [a, b, c2], d, W, H, c) => { const o = mid2(a, mid2(b, c2)); XD(x, () => XL(x, a, o)); pfork(x, o, mid2(b, a), mid2(c2, a), c, d.fill); }},
  // ----- 피보나치 -----
  fibext: {n: 3, nm: '추세 기반 피보나치 확장', c: '#787B86', draw: (x, P, d) => { XD(x, () => XPL(x, P)); const [A, B, Cc] = d.pts;
    hlvl(x, P, [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618, 2.618, 3.618, 4.236], lv => Cc.p + (B.p - A.p) * lv, P[2].x, P[2].x + Math.max(80, Math.abs(P[1].x - P[0].x)), 0.06); }},
  fibch: {n: 3, nm: '피보나치 채널', c: '#787B86', draw: (x, P, d) => { const off = chanOff(d);
    [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618, 2.618].forEach((lv, i) => { const a = sp({t: d.pts[0].t, p: d.pts[0].p + off * lv}), b = sp({t: d.pts[1].t, p: d.pts[1].p + off * lv});
      if (a.x == null || a.y == null || b.y == null) return; x.save(); x.strokeStyle = FCOL[i]; x.lineWidth = 1; XL(x, a, far(a, b)); x.restore(); XTX(x, String(lv), a.x - 4, a.y, FCOL[i], 'right', 10.5); }); }},
  fibtz: {n: 2, nm: '피보나치 시간대', c: '#787B86', draw: (x, P, d, W, H) => { let u = t2l(d.pts[1].t) - t2l(d.pts[0].t); if (Math.abs(u) < 1) u = u < 0 ? -1 : 1;
    vlvl(x, t2l(d.pts[0].t), u, [0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144], H); }},
  fibfan: {n: 2, nm: '피보나치 속도 저항 팬', c: '#787B86', draw: (x, [a, b]) => { XD(x, () => { x.save(); x.lineWidth = 1; x.strokeStyle = 'rgba(120,123,134,.5)'; x.strokeRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y)); x.restore(); });
    [0.25, 0.382, 0.5, 0.618, 0.75, 1].forEach((lv, i) => { x.save(); x.strokeStyle = FCOL[i + 1]; x.lineWidth = 1; ray(x, a, {x: b.x, y: a.y + (b.y - a.y) * lv}); if (lv < 1) ray(x, a, {x: a.x + (b.x - a.x) * lv, y: b.y}); x.restore();
      XTX(x, String(lv), b.x + 4, a.y + (b.y - a.y) * lv, FCOL[i + 1], 'left', 10.5); }); }},
  fibtime: {n: 3, nm: '추세 기반 피보나치 시간', c: '#787B86', draw: (x, P, d, W, H) => { XD(x, () => XPL(x, P)); const u = t2l(d.pts[1].t) - t2l(d.pts[0].t);
    vlvl(x, t2l(d.pts[2].t), u, [0, 0.382, 0.5, 0.618, 1, 1.382, 1.618, 2, 2.382, 2.618, 3], H); }},
  fibcirc: {n: 2, nm: '피보나치 원', c: '#787B86', draw: (x, [a, b]) => { const r = Math.hypot(b.x - a.x, b.y - a.y); XD(x, () => XL(x, a, b));
    [0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618].forEach((lv, i) => { x.save(); x.strokeStyle = FCOL[i + 1]; x.lineWidth = 1; x.beginPath(); x.arc(a.x, a.y, r * lv, 0, Math.PI * 2); x.stroke(); x.restore(); }); }},
  fibspiral: {n: 2, nm: '피보나치 나선', c: '#F23645', draw: (x, [a, b]) => { const r0 = Math.hypot(b.x - a.x, b.y - a.y), th0 = Math.atan2(b.y - a.y, b.x - a.x), phi = 1.618034;
    XD(x, () => XL(x, a, b)); x.beginPath(); for (let s = -8, k = 0; s <= 3; s += 0.04, k++) { const r = r0 * Math.pow(phi, s), th = th0 + s * Math.PI / 2, X = a.x + r * Math.cos(th), Y = a.y + r * Math.sin(th); k ? x.lineTo(X, Y) : x.moveTo(X, Y); } x.stroke(); }},
  fibarc: {n: 2, nm: '피보나치 속도 저항 호', c: '#787B86', draw: (x, [a, b]) => { const r = Math.hypot(b.x - a.x, b.y - a.y), base = Math.atan2(a.y - b.y, a.x - b.x); XD(x, () => XL(x, a, b));
    [0.382, 0.5, 0.618, 0.786, 1].forEach((lv, i) => { x.save(); x.strokeStyle = FCOL[i + 2]; x.lineWidth = 1; x.beginPath(); x.arc(b.x, b.y, r * lv, base - Math.PI / 2, base + Math.PI / 2); x.stroke(); x.restore(); }); }},
  fibwedge: {n: 3, nm: '피보나치 쐐기', c: '#787B86', draw: (x, [a, b, c2]) => { const r = Math.hypot(b.x - a.x, b.y - a.y); let t1 = Math.atan2(b.y - a.y, b.x - a.x), t2 = Math.atan2(c2.y - a.y, c2.x - a.x);
    if (t2 - t1 > Math.PI) t2 -= 2 * Math.PI; if (t1 - t2 > Math.PI) t2 += 2 * Math.PI; XL(x, a, b); XL(x, a, {x: a.x + r * Math.cos(t2), y: a.y + r * Math.sin(t2)});
    [0.236, 0.382, 0.5, 0.618, 0.786, 1].forEach((lv, i) => { x.save(); x.strokeStyle = FCOL[i + 1]; x.lineWidth = 1; x.beginPath(); x.arc(a.x, a.y, r * lv, Math.min(t1, t2), Math.max(t1, t2)); x.stroke(); x.restore(); }); }},
  pitchfan: {n: 3, nm: '피치팬', c: '#787B86', draw: (x, [a, b, c2]) => { XD(x, () => XL(x, b, c2));
    [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1].forEach((lv, i) => { x.save(); x.strokeStyle = FCOL[i]; x.lineWidth = 1; ray(x, a, lev(b, c2, lv)); x.restore(); }); }},
  // ----- 갠 -----
  gannbox: {n: 2, nm: '갠 박스', c: '#787B86', draw: (x, [a, b]) => { const L = [0, 0.25, 0.382, 0.5, 0.618, 0.75, 1];
    XF(x, [a, {x: b.x, y: a.y}, b, {x: a.x, y: b.y}], '#2962FF', .05);
    L.forEach((lv, i) => { x.save(); x.strokeStyle = FCOL[i]; x.lineWidth = 1; const X = a.x + (b.x - a.x) * lv, Y = a.y + (b.y - a.y) * lv; XL(x, {x: X, y: a.y}, {x: X, y: b.y}); XL(x, {x: a.x, y: Y}, {x: b.x, y: Y}); x.restore();
      XTX(x, String(lv), X, Math.min(a.y, b.y) - 7, FCOL[i], 'center', 10); XTX(x, String(lv), Math.min(a.x, b.x) - 4, Y, FCOL[i], 'right', 10); });
    XD(x, () => { XL(x, a, b); XL(x, {x: a.x, y: b.y}, {x: b.x, y: a.y}); }); }},
  gannsqf: {n: 2, nm: '갠 사각 (고정)', c: '#787B86', draw: (x, [a, b]) => { const s = Math.abs(b.x - a.x), B = {x: b.x, y: a.y + (b.y >= a.y ? s : -s)}; gsq(x, a, B); }},
  gannsq: {n: 2, nm: '갠 사각', c: '#787B86', draw: (x, [a, b]) => gsq(x, a, b)},
  gannfan: {n: 2, nm: '갠 팬', c: '#787B86', draw: (x, [a, b]) => { const vx = b.x - a.x, vy = b.y - a.y;
    [[1, 8], [1, 4], [1, 3], [1, 2], [1, 1], [2, 1], [3, 1], [4, 1], [8, 1]].forEach(([p, q], i) => { const t = {x: a.x + vx * q / Math.max(p, q), y: a.y + vy * p / Math.max(p, q)};
      x.save(); x.strokeStyle = FCOL[(i + 1) % FCOL.length]; x.lineWidth = p === q ? 1.6 : 1; ray(x, a, t); x.restore(); XTX(x, `${p}/${q}`, t.x + 4, t.y, FCOL[(i + 1) % FCOL.length], 'left', 10); }); }},
  // ----- 차트 패턴 -----
  xabcd: {n: 5, part: true, nm: 'XABCD 패턴', c: '#2962FF', draw: (x, P, d, W, H, c) => pattern(x, P, d, c, ['X', 'A', 'B', 'C', 'D'], [[0, 1, 2], [2, 3, 4]],
    [[0, 2, RT(d, 0, 1, 1, 2)], [1, 3, RT(d, 1, 2, 2, 3)], [2, 4, RT(d, 2, 3, 3, 4)], [0, 4, RT(d, 0, 1, 1, 4)]])},
  cypher: {n: 5, part: true, nm: '사이퍼 패턴', c: '#2962FF', draw: (x, P, d, W, H, c) => pattern(x, P, d, c, ['X', 'A', 'B', 'C', 'D'], [[0, 1, 2], [2, 3, 4]],
    [[0, 2, RT(d, 0, 1, 1, 2)], [0, 3, RT(d, 0, 1, 2, 3)], [2, 4, RT(d, 2, 3, 3, 4)]])},
  hs: {n: 7, part: true, nm: '헤드 앤 숄더', c: '#089981', draw: (x, P, d, W, H, c) => { XF(x, P, c, d.fill ?? 0.12); XPL(x, P);
    if (P[2] && P[4]) { const [u, v] = extend(P[2], P[4], true); XD(x, () => XL(x, u, v)); XTX(x, '목선', P[4].x + 6, P[4].y + 12, c); }
    ptLabels(x, P, ['', '왼쪽 어깨', '', '머리', '', '오른쪽 어깨', ''], c); }},
  abcd: {n: 4, part: true, nm: 'ABCD 패턴', c: '#089981', draw: (x, P, d, W, H, c) => pattern(x, P, d, c, ['A', 'B', 'C', 'D'], [], [[0, 2, RT(d, 0, 1, 1, 2)], [1, 3, RT(d, 1, 2, 2, 3)]])},
  tripat: {n: 4, part: true, nm: '삼각형 패턴', c: '#9C27B0', draw: (x, P, d, W, H, c) => { if (P[3]) { XF(x, [P[0], P[1], P[3], P[2]], c, d.fill ?? 0.12); XD(x, () => { XL(x, P[0], far(P[0], P[2])); XL(x, P[1], far(P[1], P[3])); }); }
    XPL(x, P); ptLabels(x, P, ['A', 'B', 'C', 'D'], c); }},
  threedr: {n: 7, part: true, nm: '세 번 밀기 패턴', c: '#2962FF', draw: (x, P, d, W, H, c) => pattern(x, P, d, c, ['', '1', '', '2', '', '3', ''], [], [[1, 3, () => NaN], [3, 5, () => NaN]])},
  // ----- 엘리어트 파동 -----
  ew5: Object.assign(elliott(['', '1', '2', '3', '4', '5']), {nm: '엘리어트 충격파 (1·2·3·4·5)'}),
  ewabc: Object.assign(elliott(['', 'A', 'B', 'C']), {nm: '엘리어트 조정파 (A·B·C)'}),
  ewtri: Object.assign(elliott(['', 'A', 'B', 'C', 'D', 'E']), {nm: '엘리어트 삼각파 (A·B·C·D·E)'}),
  ewwxy: Object.assign(elliott(['', 'W', 'X', 'Y']), {nm: '엘리어트 이중 복합파 (W·X·Y)'}),
  ewwxyxz: Object.assign(elliott(['', 'W', 'X', 'Y', 'X', 'Z']), {nm: '엘리어트 삼중 복합파 (W·X·Y·X·Z)'}),
  // ----- 주기 -----
  cyclic: {n: 2, nm: '주기 선', c: '#787B86', draw: (x, P, d, W, H) => { let u = t2l(d.pts[1].t) - t2l(d.pts[0].t); if (Math.abs(u) < 1) u = u < 0 ? -1 : 1; const l0 = t2l(d.pts[0].t);
    for (let k = 0; k < 400; k++) { const X = l2x(l0 + u * k); if (X == null || X < -2 || X > W + 2) { if (k > 2) break; continue; } XL(x, {x: X, y: 0}, {x: X, y: H}); } }},
  timecyc: {n: 2, nm: '시간 주기', c: '#787B86', draw: (x, [a, b], d, W) => { const w = Math.abs(b.x - a.x); if (w < 4) return; const ry = Math.max(8, Math.abs(b.y - a.y));
    for (let cx = a.x - Math.ceil(a.x / w) * w; cx < W + w; cx += w) { x.beginPath(); x.ellipse(cx + w / 2, a.y, w / 2, ry, 0, Math.PI, Math.PI * 2); x.stroke(); } }},
  sine: {n: 2, nm: '사인 곡선', c: '#2962FF', draw: (x, [a, b], d, W) => { const q = b.x - a.x; if (Math.abs(q) < 3) return; x.beginPath();
    for (let X = 0, k = 0; X <= W; X += 3, k++) { const Y = a.y + (b.y - a.y) * Math.sin(Math.PI / 2 * (X - a.x) / q); k ? x.lineTo(X, Y) : x.moveTo(X, Y); } x.stroke(); }},
  // ----- 붓 -----
  hl: {n: 0, nm: '형광펜', c: '#FFEB3B', w: 14, op: 0.35, draw: (x, P) => { x.save(); x.lineJoin = 'round'; x.lineCap = 'round'; XPL(x, P); x.restore(); }},
  // ----- 화살표 -----
  arrowmk: {n: 2, nm: '화살표 마커', c: '#2962FF', draw: (x, [a, b], d, W, H, c) => { const {ux, uy, nx, ny, L} = nrm(a, b), hl = Math.min(22, L * .45), t = 3.5, hw = 11, k = {x: b.x - ux * hl, y: b.y - uy * hl};
    const ps = [{x: a.x + nx * t, y: a.y + ny * t}, {x: k.x + nx * t, y: k.y + ny * t}, {x: k.x + nx * hw, y: k.y + ny * hw}, b, {x: k.x - nx * hw, y: k.y - ny * hw}, {x: k.x - nx * t, y: k.y - ny * t}, {x: a.x - nx * t, y: a.y - ny * t}];
    XF(x, ps, c, 1); }},
  arrow: {n: 2, nm: '화살표', c: '#2962FF', draw: (x, [a, b], d, W, H, c) => { XL(x, a, b); arrowHead(x, a, b, c, 10 + (d.w || 2) * 2); }},
  arrowup: {n: 1, nm: '위 화살표 표시', c: '#089981', draw: (x, [a], d, W, H, c) => { const y = a.y + 4;
    XF(x, [{x: a.x, y}, {x: a.x + 11, y: y + 12}, {x: a.x + 4.5, y: y + 12}, {x: a.x + 4.5, y: y + 26}, {x: a.x - 4.5, y: y + 26}, {x: a.x - 4.5, y: y + 12}, {x: a.x - 11, y: y + 12}], c, 1); }},
  arrowdn: {n: 1, nm: '아래 화살표 표시', c: '#F23645', draw: (x, [a], d, W, H, c) => { const y = a.y - 4;
    XF(x, [{x: a.x, y}, {x: a.x + 11, y: y - 12}, {x: a.x + 4.5, y: y - 12}, {x: a.x + 4.5, y: y - 26}, {x: a.x - 4.5, y: y - 26}, {x: a.x - 4.5, y: y - 12}, {x: a.x - 11, y: y - 12}], c, 1); }},
  // ----- 도형 -----
  rrect: {n: 3, nm: '회전 사각형', c: '#9C27B0', draw: (x, [a, b, c2], d, W, H, c) => { const {nx, ny, ux, uy} = nrm(a, b), h = (c2.x - a.x) * nx + (c2.y - a.y) * ny;
    const ps = [a, b, {x: b.x + nx * h, y: b.y + ny * h}, {x: a.x + nx * h, y: a.y + ny * h}]; XF(x, ps, c, d.fill ?? 0.14); XPL(x, ps, true); }},
  path: {n: 99, nm: '경로', c: '#2962FF', draw: (x, P, d, W, H, c) => { XPL(x, P); if (P.length > 1) arrowHead(x, P[P.length - 2], P[P.length - 1], c, 10 + (d.w || 2) * 2); }},
  poly: {n: 99, nm: '다각형', c: '#9C27B0', draw: (x, P, d, W, H, c) => { if (P.length > 2) XF(x, P, c, d.fill ?? 0.14); XPL(x, P, d !== TEMP); }},
  circle: {n: 2, nm: '원', c: '#9C27B0', draw: (x, [a, b], d, W, H, c) => { const r = Math.hypot(b.x - a.x, b.y - a.y); x.save(); x.fillStyle = rgba(c, d.fill ?? 0.14); x.beginPath(); x.arc(a.x, a.y, r, 0, Math.PI * 2); x.fill(); x.restore();
    x.beginPath(); x.arc(a.x, a.y, r, 0, Math.PI * 2); x.stroke(); }},
  ellipse: {n: 2, nm: '타원', c: '#9C27B0', draw: (x, [a, b], d, W, H, c) => { const m = mid2(a, b), rx = Math.abs(b.x - a.x) / 2 || 1, ry = Math.abs(b.y - a.y) / 2 || 1;
    x.save(); x.fillStyle = rgba(c, d.fill ?? 0.14); x.beginPath(); x.ellipse(m.x, m.y, rx, ry, 0, 0, Math.PI * 2); x.fill(); x.restore(); x.beginPath(); x.ellipse(m.x, m.y, rx, ry, 0, 0, Math.PI * 2); x.stroke(); }},
  tri: {n: 3, nm: '삼각형', c: '#9C27B0', draw: (x, P, d, W, H, c) => { XF(x, P, c, d.fill ?? 0.14); XPL(x, P, true); }},
  arc: {n: 3, nm: '호', c: '#9C27B0', draw: (x, [a, b, c2], d, W, H, c) => { const m = mid2(a, b), cp = {x: 2 * c2.x - m.x, y: 2 * c2.y - m.y};
    x.save(); x.fillStyle = rgba(c, d.fill ?? 0.14); x.beginPath(); x.moveTo(a.x, a.y); x.quadraticCurveTo(cp.x, cp.y, b.x, b.y); x.closePath(); x.fill(); x.restore(); qbez(x, a, cp, b); }},
  curve: {n: 2, nm: '곡선', c: '#2962FF', draw: (x, [a, b]) => { const {nx, ny, L} = nrm(a, b), m = mid2(a, b); qbez(x, a, {x: m.x + nx * L * .35, y: m.y + ny * L * .35}, b); }},
  dcurve: {n: 2, nm: '이중 곡선', c: '#2962FF', draw: (x, [a, b]) => { const {nx, ny, L} = nrm(a, b), h = L * .3, c1 = lev(a, b, 1 / 3), c2 = lev(a, b, 2 / 3);
    x.beginPath(); x.moveTo(a.x, a.y); x.bezierCurveTo(c1.x + nx * h, c1.y + ny * h, c2.x - nx * h, c2.y - ny * h, b.x, b.y); x.stroke(); }},
  // ----- 글자 · 메모 -----
  note: {n: 1, txt: true, nm: '메모', c: '#2962FF', draw: (x, [a], d, W, H, c) => { x.save(); x.fillStyle = c; x.beginPath(); x.arc(a.x, a.y, 4, 0, 7); x.fill(); x.restore();
    XL(x, a, {x: a.x, y: a.y - 18}); tbox(x, d.text || '메모', a.x - 10, a.y - 32, c, '#fff', d.fs || 12.5); }},
  pnote: {n: 2, nm: '가격 메모', c: '#2962FF', draw: (x, [a, b], d, W, H, c) => { x.save(); x.fillStyle = c; x.beginPath(); x.arc(a.x, a.y, 4, 0, 7); x.fill(); x.restore();
    XL(x, a, b); tbox(x, `${f(d.pts[0].p)}${d.text ? ' · ' + d.text : ''}`, b.x + (b.x >= a.x ? 4 : -4), b.y, c, '#fff', 12, b.x >= a.x ? '' : 'r'); }},
  pin: {n: 1, txt: true, nm: '핀', c: '#F23645', draw: (x, [a], d, W, H, c) => { x.save(); x.fillStyle = c; x.beginPath(); x.moveTo(a.x, a.y); x.bezierCurveTo(a.x - 11, a.y - 12, a.x - 9, a.y - 26, a.x, a.y - 26);
    x.bezierCurveTo(a.x + 9, a.y - 26, a.x + 11, a.y - 12, a.x, a.y); x.fill(); x.fillStyle = '#fff'; x.beginPath(); x.arc(a.x, a.y - 17, 3.5, 0, 7); x.fill(); x.restore();
    if (d.text) tbox(x, d.text, a.x, a.y - 42, '#1E2230', '#fff', d.fs || 12.5, 'c'); }},
  callout: {n: 2, txt: true, nm: '말풍선', c: '#2962FF', draw: (x, [a, b], d, W, H, c) => { x.save(); x.font = `700 ${d.fs || 13}px Pretendard, sans-serif`; const w = x.measureText(d.text || '말풍선').width + 18; x.restore();
    const r = {x: b.x - w / 2, y: b.y - 15, w, h: 30}, m = {x: b.x, y: b.y};
    XF(x, [a, {x: m.x - 8, y: m.y}, {x: m.x + 8, y: m.y}], c, 1); tbox(x, d.text || '말풍선', b.x, b.y, c, '#fff', d.fs || 13, 'c'); }},
  comment: {n: 1, txt: true, nm: '코멘트', c: '#089981', draw: (x, [a], d, W, H, c) => { const r = tbox(x, d.text || '코멘트', a.x, a.y - 22, c, '#fff', d.fs || 13);
    XF(x, [{x: a.x, y: a.y}, {x: a.x + 4, y: r.y + r.h - 1}, {x: a.x + 14, y: r.y + r.h - 1}], c, 1); }},
  plabel: {n: 1, nm: '가격 라벨', c: '#2962FF', draw: (x, [a], d, W, H, c) => { const t = f(d.pts[0].p); x.save(); x.font = '700 12px Pretendard, sans-serif'; const w = x.measureText(t).width + 14; x.restore();
    XF(x, [{x: a.x, y: a.y}, {x: a.x + 8, y: a.y - 11}, {x: a.x + 8 + w, y: a.y - 11}, {x: a.x + 8 + w, y: a.y + 11}, {x: a.x + 8, y: a.y + 11}], c, 1); XTX(x, t, a.x + 15, a.y, '#fff', 'left', 12); }},
  signpost: {n: 1, txt: true, nm: '이정표', c: '#2962FF', draw: (x, [a], d, W, H, c) => { XL(x, a, {x: a.x, y: a.y - 34}); x.save(); x.fillStyle = c; x.beginPath(); x.arc(a.x, a.y, 3.5, 0, 7); x.fill(); x.restore();
    tbox(x, d.text || '이정표', a.x, a.y - 46, c, '#fff', d.fs || 12.5, 'c'); }},
  flag: {n: 1, nm: '깃발 표시', c: '#F23645', draw: (x, [a], d, W, H, c) => { XW(x, 2, () => XL(x, a, {x: a.x, y: a.y - 30}));
    XF(x, [{x: a.x, y: a.y - 30}, {x: a.x + 20, y: a.y - 30}, {x: a.x + 15, y: a.y - 23}, {x: a.x + 20, y: a.y - 16}, {x: a.x, y: a.y - 16}], c, 1); }},
  // ----- 재기 -----
  prange: {n: 2, nm: '가격 범위', c: '#2962FF', draw: (x, [a, b], d) => { const up = d.pts[1].p >= d.pts[0].p, col = up ? '#2962FF' : '#F23645', mx = (a.x + b.x) / 2;
    x.save(); x.fillStyle = rgba(col, .15); x.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y)); x.strokeStyle = col; x.lineWidth = 1.5;
    XL(x, {x: a.x, y: a.y}, {x: b.x, y: a.y}); XL(x, {x: a.x, y: b.y}, {x: b.x, y: b.y}); XL(x, {x: mx, y: a.y}, {x: mx, y: b.y}); x.restore(); arrowHead(x, {x: mx, y: a.y}, {x: mx, y: b.y}, col, 9);
    tbox(x, pr(d.pts[0].p, d.pts[1].p), mx, up ? Math.min(a.y, b.y) - 14 : Math.max(a.y, b.y) + 14, col, '#fff', 11.5, 'c'); }},
  drange: {n: 2, nm: '기간 범위', c: '#2962FF', draw: (x, [a, b], d) => { const my = (a.y + b.y) / 2, bars = Math.round(t2l(d.pts[1].t) - t2l(d.pts[0].t)), days = Math.round((d.pts[1].t - d.pts[0].t) / 86400);
    x.save(); x.fillStyle = 'rgba(41,98,255,.15)'; x.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y)); x.strokeStyle = '#2962FF'; x.lineWidth = 1.5;
    XL(x, {x: a.x, y: a.y}, {x: a.x, y: b.y}); XL(x, {x: b.x, y: a.y}, {x: b.x, y: b.y}); XL(x, {x: a.x, y: my}, {x: b.x, y: my}); x.restore(); arrowHead(x, {x: a.x, y: my}, {x: b.x, y: my}, '#2962FF', 9);
    tbox(x, `${bars}봉${D.intraday ? '' : ` · ${days}일`}`, (a.x + b.x) / 2, Math.max(a.y, b.y) + 14, '#2962FF', '#fff', 11.5, 'c'); }},
};
function gsq(x, a, b) { const L = [0, 0.25, 0.5, 0.75, 1], c = {x: a.x, y: b.y}, e = {x: b.x, y: a.y};
  XF(x, [a, e, b, c], '#2962FF', .05); x.save(); x.lineWidth = 1;
  L.forEach((lv, i) => { x.strokeStyle = rgba(FCOL[i + 1], .8); const X = a.x + (b.x - a.x) * lv, Y = a.y + (b.y - a.y) * lv; XL(x, {x: X, y: a.y}, {x: X, y: b.y}); XL(x, {x: a.x, y: Y}, {x: b.x, y: Y}); });
  x.strokeStyle = '#FF9800'; [0.25, 0.5, 0.75].forEach(k => { XL(x, a, {x: b.x, y: a.y + (b.y - a.y) * k}); XL(x, a, {x: a.x + (b.x - a.x) * k, y: b.y}); });
  x.strokeStyle = '#2962FF'; XL(x, a, b); XL(x, c, e); x.restore(); }

// 기록용 붓 — 그린 선과 칠한 면을 모아 '이 그림을 눌렀나' 판정에 쓴다
function Rec() {
  const r = {segs: [], polys: [], path: [], cur: null, font: '12px', textAlign: 'left', textBaseline: 'middle', lineWidth: 1, globalAlpha: 1,
    save() {}, restore() {}, setLineDash() {}, clip() {},
    beginPath() { this.path = []; this.cur = null; },
    moveTo(x, y) { this.cur = [[x, y]]; this.path.push(this.cur); },
    lineTo(x, y) { if (!this.cur) { this.moveTo(x, y); return; } this.cur.push([x, y]); },
    closePath() { if (this.cur && this.cur.length) this.cur.push(this.cur[0].slice()); },
    rect(x, y, w, h) { this.moveTo(x, y); this.lineTo(x + w, y); this.lineTo(x + w, y + h); this.lineTo(x, y + h); this.closePath(); },
    roundRect(x, y, w, h) { this.rect(x, y, w, h); },
    _ell(cx, cy, rx, ry, a0, a1, ccw) { let s = a1 - a0; if (!ccw && s < 0) s += 2 * Math.PI; if (ccw && s > 0) s -= 2 * Math.PI; if (Math.abs(s) > 2 * Math.PI) s = 2 * Math.PI * Math.sign(s);
      const n = Math.max(8, Math.ceil(Math.abs(s) / 0.15)); for (let i = 0; i <= n; i++) { const a = a0 + s * i / n, X = cx + rx * Math.cos(a), Y = cy + ry * Math.sin(a); i || !this.cur ? (i ? this.lineTo(X, Y) : (this.cur ? this.lineTo(X, Y) : this.moveTo(X, Y))) : this.lineTo(X, Y); } },
    arc(cx, cy, rr, a0, a1, ccw) { this._ell(cx, cy, rr, rr, a0, a1, ccw); },
    ellipse(cx, cy, rx, ry, rot, a0, a1, ccw) { this._ell(cx, cy, rx, ry, a0, a1, ccw); },
    quadraticCurveTo(qx, qy, x, y) { const p = this.cur ? this.cur[this.cur.length - 1] : [x, y]; for (let i = 1; i <= 16; i++) { const t = i / 16, u = 1 - t; this.lineTo(u * u * p[0] + 2 * u * t * qx + t * t * x, u * u * p[1] + 2 * u * t * qy + t * t * y); } },
    bezierCurveTo(ax, ay, bx, by, x, y) { const p = this.cur ? this.cur[this.cur.length - 1] : [x, y]; for (let i = 1; i <= 20; i++) { const t = i / 20, u = 1 - t;
      this.lineTo(u * u * u * p[0] + 3 * u * u * t * ax + 3 * u * t * t * bx + t * t * t * x, u * u * u * p[1] + 3 * u * u * t * ay + 3 * u * t * t * by + t * t * t * y); } },
    stroke() { this.path.forEach(p => { for (let i = 1; i < p.length; i++) this.segs.push([p[i - 1], p[i]]); }); },
    fill() { this.path.forEach(p => { if (p.length > 2) this.polys.push(p.slice()); }); },
    fillRect(x, y, w, h) { this.polys.push([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]); },
    strokeRect(x, y, w, h) { const p = [[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y]]; for (let i = 1; i < 5; i++) this.segs.push([p[i - 1], p[i]]); },
    _fs() { const m = /([\d.]+)px/.exec(this.font); return m ? +m[1] : 12; },
    measureText(t) { return {width: String(t).length * this._fs() * 0.62}; },
    fillText(t, x, y) { const fs = this._fs(), w = this.measureText(t).width, al = this.textAlign, x0 = al === 'center' ? x - w / 2 : al === 'right' || al === 'end' ? x - w : x;
      const y0 = this.textBaseline === 'bottom' ? y - fs : this.textBaseline === 'top' ? y : y - fs / 2; this.polys.push([[x0, y0], [x0 + w, y0], [x0 + w, y0 + fs], [x0, y0 + fs]]); },
    strokeText(t, x, y) { this.fillText(t, x, y); } };
  return r; }
const inPoly = (q, p) => { let ins = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const [xi, yi] = p[i], [xj, yj] = p[j];
  if ((yi > q.y) !== (yj > q.y) && q.x < (xj - xi) * (q.y - yi) / ((yj - yi) || 1e-9) + xi) ins = !ins; } return ins; };
function xtHit(d, q, tol) { const r = Rec(), W = plotW(), H = mainEl.clientHeight; drawOne(r, W, H, d, false);
  const near = ([a, b]) => dseg(q, {x: a[0], y: a[1]}, {x: b[0], y: b[1]}) <= tol;
  return r.segs.some(near) || r.polys.some(p => inPoly(q, p) || p.some((v, i) => near([p[i ? i - 1 : p.length - 1], v]))); }
"""

# 아이콘 (24×24 얇은 선)
XT_ICONS = r"""
Object.assign(ICON, {
  info: '<path d="M4 19L18 6"/><circle cx="4" cy="19" r="1.6"/><circle cx="18" cy="6" r="1.6"/><rect x="12" y="14" width="9" height="6" rx="1.5"/>',
  extl: '<path d="M2 21L22 3"/><circle cx="8" cy="15.5" r="1.7"/><circle cx="16" cy="8.5" r="1.7"/>',
  angle: '<path d="M4 19L19 6M4 19h16"/><path d="M11 19a7 7 0 0 0-1.8-4.6"/><circle cx="19" cy="6" r="1.5"/>',
  cross: '<path d="M12 3v18M3 12h18"/><circle cx="12" cy="12" r="1.9"/>',
  regr: '<path d="M3 15L21 5M3 20L21 10M3 10L21 0" stroke-dasharray="0"/><path d="M3 15L21 5" stroke-dasharray="2 2"/>',
  flat: '<path d="M3 16L19 6M3 19h16"/><circle cx="3" cy="16" r="1.4"/><circle cx="19" cy="6" r="1.4"/>',
  disj: '<path d="M3 9L20 4M3 15L20 20"/><circle cx="3" cy="9" r="1.4"/><circle cx="20" cy="20" r="1.4"/>',
  pf: '<path d="M3 19L13 9M13 9l8-1M8 4l13 4M8 14l13-2M8 4v10"/><circle cx="3" cy="19" r="1.5"/>',
  schiff: '<path d="M3 19L13 9M13 9l8-1M8 4l13 4M8 14l13-2M8 4v10"/><path d="M3 19V12" stroke-dasharray="2 2"/>',
  mschiff: '<path d="M5 16L13 9M13 9l8-1M8 4l13 4M8 14l13-2M8 4v10"/><path d="M3 20l2-4" stroke-dasharray="2 2"/>',
  inpf: '<path d="M6 17L14 10M14 10l7-1M9 6l12 3M9 14l12-2"/><circle cx="6" cy="17" r="1.5"/>',
  fibext: '<path d="M3 5h18M3 10h18M3 15h18M3 20h18"/><path d="M5 18l4-10 4 6" stroke-dasharray="2 2"/>',
  fibch: '<path d="M3 13L13 3M3 17L17 3M3 21L21 3M7 21L21 7"/>',
  fibtz: '<path d="M4 3v18M7 3v18M10 3v18M14 3v18M20 3v18"/>',
  fibfan: '<path d="M4 20L20 4M4 20l16-6M4 20l16-11M4 20l6-16M4 20l11-16"/>',
  fibtime: '<path d="M6 3v18M10 3v18M13 3v18M20 3v18"/><path d="M2 18l3-6 3 4" stroke-dasharray="2 2"/>',
  fibcirc: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5.5"/><circle cx="12" cy="12" r="2.5"/>',
  fibspiral: '<path d="M12 12a2 2 0 0 1 2 2 4 4 0 0 1-4 4 6 6 0 0 1-6-6 8 8 0 0 1 8-8 10 10 0 0 1 10 10"/>',
  fibarc: '<path d="M20 20a8 8 0 0 0-8-8M20 20a12 12 0 0 0-12-12M20 20a16 16 0 0 0-16-16"/><path d="M4 4l16 16"/>',
  fibwedge: '<path d="M4 20L20 8M4 20h16"/><path d="M12 20a8 8 0 0 0-1.6-4.8M17 20a13 13 0 0 0-2.6-7.8"/>',
  pitchfan: '<path d="M4 20L20 4M4 20l16-6M4 20l16-11M4 20l10-16M14 4l6 10"/>',
  gannbox: '<rect x="3" y="3" width="18" height="18" rx="1"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/>',
  gannsqf: '<rect x="3" y="3" width="18" height="18" rx="1"/><path d="M3 21L21 3M3 3l18 18M3 21l18-9M3 21l9-18"/>',
  gannsq: '<rect x="3" y="3" width="18" height="18" rx="1"/><path d="M3 21L21 3M3 21l18-9M3 21l9-18M12 3v18M3 12h18"/>',
  gannfan: '<path d="M4 20L20 4M4 20l16-8M4 20l16-3M4 20l8-16M4 20l3-16"/>',
  xabcd: '<path d="M3 18L7 5l4 9 5-7 5 12"/><path d="M3 18l8-4M7 5l9 2M11 14l10 5" stroke-dasharray="2 2"/>',
  cypher: '<path d="M3 18L7 6l3 7 6-9 5 15"/><path d="M3 18l7-5M10 13l11 6" stroke-dasharray="2 2"/>',
  hs: '<path d="M2 18l4-7 3 4 3-11 3 11 3-4 4 7"/><path d="M2 15h20" stroke-dasharray="2 2"/>',
  abcd: '<path d="M3 19L9 5l5 8 7-8"/><path d="M3 19l11-6M9 5l12 0" stroke-dasharray="2 2"/>',
  tripat: '<path d="M3 4l5 15 5-11 4 7 4-4"/><path d="M3 4l18 8M8 19l13-7" stroke-dasharray="2 2"/>',
  threedr: '<path d="M2 20l4-7 3 3 4-8 3 3 4-8 2 2"/>',
  ew5: '<path d="M2 20l4-8 3 4 5-11 3 6 5-7"/><text x="13" y="4" font-size="5" fill="currentColor" stroke="none">5</text>',
  ewabc: '<path d="M3 5l6 12 5-6 7 9"/><text x="8" y="23" font-size="5" fill="currentColor" stroke="none">A</text>',
  ewtri: '<path d="M2 6l4 12 4-9 4 7 4-5 4 4"/>',
  ewwxy: '<path d="M3 5l5 11 4-6 4 4 5-9"/>',
  ewwxyxz: '<path d="M2 5l4 10 3-5 3 4 3-4 3 4 4-8"/>',
  cyclic: '<path d="M4 3v18M9 3v18M14 3v18M19 3v18"/>',
  timecyc: '<path d="M2 17a5 5 0 0 1 10 0M12 17a5 5 0 0 1 10 0"/><path d="M2 17h20"/>',
  sine: '<path d="M2 12c3-9 6-9 8 0s5 9 8 0 3-4 4-4"/>',
  hl: '<path d="M14 4l6 6-8 8H7v-4z" /><path d="M4 21h16" stroke-width="3" opacity=".6"/>',
  arrowmk: '<path d="M4 20l11-11-2-2h8v8l-2-2L8 24" />',
  arrow: '<path d="M4 20L19 5M11 5h8v8"/>',
  arrowup: '<path d="M12 3l7 8h-4v10H9V11H5z"/>',
  arrowdn: '<path d="M12 21l7-8h-4V3H9v10H5z"/>',
  rrect: '<path d="M8 2l14 8-6 11L2 13z"/>',
  path: '<path d="M3 20l5-9 6 5 7-11M17 5h4v4"/>',
  poly: '<path d="M4 18l3-12 9 2 4 9-8 4z"/>',
  circle: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="1.3"/>',
  ellipse: '<ellipse cx="12" cy="12" rx="10" ry="6.5"/>',
  tri: '<path d="M4 19L12 4l8 15z"/>',
  arc: '<path d="M3 19C5 8 19 8 21 19"/><path d="M3 19h18" opacity=".4"/>',
  curve: '<path d="M3 19C4 6 20 6 21 19"/>',
  dcurve: '<path d="M3 19c0-9 9-9 9-7s9 2 9-7"/>',
  note: '<rect x="4" y="3" width="16" height="11" rx="2"/><path d="M8 7h8M8 10h5M12 14v7"/>',
  pnote: '<rect x="8" y="3" width="13" height="9" rx="2"/><path d="M12 6.5h5M4 20l6-8"/><circle cx="4" cy="20" r="1.5"/>',
  pin: '<path d="M12 22s-7-7-7-12a7 7 0 0 1 14 0c0 5-7 12-7 12z"/><circle cx="12" cy="10" r="2.5"/>',
  callout: '<path d="M4 4h16v11h-9l-5 5v-5H4z"/>',
  comment: '<path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H9l-5 4V7a2 2 0 0 1 1-2z"/>',
  plabel: '<path d="M3 12l5-6h13v12H8z"/><path d="M11 12h7"/>',
  signpost: '<path d="M12 22V10"/><rect x="5" y="3" width="14" height="7" rx="3.5"/>',
  flag: '<path d="M5 22V3M5 4h13l-3 4 3 4H5"/>',
  prange: '<path d="M4 4h16M4 20h16M12 6v12M9 9l3-3 3 3M9 15l3 3 3-3"/>',
  drange: '<path d="M4 4v16M20 4v16M6 12h12M9 9l-3 3 3 3M15 9l3 3-3 3"/>',
  favs: '<path d="M12 3.8l2.5 5.1 5.6.8-4.1 4 1 5.6-5-2.7-5 2.7 1-5.6-4.1-4 5.6-.8z"/>',
  pattern: '<path d="M3 18L7 5l4 9 5-7 5 12"/>',
});
"""

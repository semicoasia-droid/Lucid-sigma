"""실시간 자동 분석 + AI 차트패턴 — 차트 위에 한 번에 그린다 (전체보기 차트 · 차트 메뉴).

- 실시간 자동: 추세선 · 지지/저항선(몇 번 닿았는지 · 이탈/돌파) · 평행 채널 · 피보나치(되돌림 · 확장) · 오더블록 · FVG(가격 빈틈, 몇 % 채웠는지)
  차트가 새 시세로 다시 그려질 때마다 새로 계산한다. ⚙ 로 항목별로 켜고 끔.
- AI 차트패턴: 유료 AI 없이 꼭짓점(지그재그) 계산으로 쌍바닥/쌍봉 · 헤드앤숄더(역) · 삼각수렴 · 쐐기 · 깃발을 찾아 이름표를 단다.
모두 브라우저에서 계산 (서버 · 외부 요청 없음).
"""

AUTO_CSS = r"""
 /* AI 차트 해설 — 큰 글씨 · 짧은 문장 · 카드 몇 개 */
 #aim .box.ai{width:min(560px,96vw);height:auto;max-height:88vh}
 .aih{display:inline-flex;align-items:center;gap:7px;font-size:16px;font-weight:800;color:#fff} .aih svg{color:#B388FF}
 .aib{overflow-y:auto;padding:4px 14px 16px;display:flex;flex-direction:column;gap:10px}
 .aisum{background:linear-gradient(135deg,#2A2350,#1C2340);border:1px solid #4A3F80;border-radius:14px;padding:14px 14px 12px}
 .aisum small{display:block;color:#B9B2E8;font-size:12px;font-weight:700;margin-bottom:4px}
 .aisum b{display:block;color:#fff;font-size:19px;font-weight:800;line-height:1.35}
 .aisum span{display:block;color:#C8CCD8;font-size:13px;margin-top:6px;line-height:1.5}
 .aic{background:#1A1E2A;border:1px solid #2A2E39;border-radius:12px;padding:12px 13px}
 .aic h4{margin:0 0 6px;font-size:13px;color:#8C92A6;font-weight:800;display:flex;align-items:center;gap:6px}
 .aic h4 i{font-style:normal;font-size:11px;font-weight:600;color:#6C7286}
 .aic .big{font-size:17px;font-weight:800;color:#fff;margin-bottom:4px}
 .aic p{margin:4px 0 0;font-size:14px;line-height:1.55;color:#D1D4DC}
 .aic .row{display:flex;align-items:baseline;justify-content:space-between;gap:10px;padding:5px 0;border-top:1px solid #23283A;font-size:14px;color:#D1D4DC}
 .aic .row:first-of-type{border-top:0}
 .aic .row b{color:#fff;font-variant-numeric:tabular-nums;white-space:nowrap}
 .aic .row em{font-style:normal;font-weight:800;white-space:nowrap}
 .aic ul{margin:2px 0 0;padding-left:18px} .aic li{font-size:14px;line-height:1.55;color:#D1D4DC;margin:3px 0}
 .aiup{color:#FF6B6B} .aidn{color:#5B9CFF} .aisd{color:#FFD54F}
 .aigo{display:block;width:100%;background:#2962FF;border:0;color:#fff;border-radius:12px;font-size:15px;font-weight:800;padding:13px;cursor:pointer;font-family:inherit}
 .aigo.off{background:#2A2E39;color:#E6E8EE}
 .ainote{font-size:12px;color:#7C8294;text-align:center;line-height:1.5}
 @media (max-width:640px){ #aim.modal{align-items:flex-end} #aim .box.ai{width:100%;max-height:90vh;max-height:90dvh;border-radius:16px 16px 0 0;border-bottom:0}
   #aim .sheetgrab{display:block;width:40px;height:4px;border-radius:2px;background:#3A4050;margin:8px auto 0;flex:none} }
 #bar0 .tb.aib0{color:#fff;background:linear-gradient(135deg,#5B3CC4,#2962FF);border-color:transparent;font-weight:800} #bar0 .tb.aib0 svg{color:#fff}
 #bar0 .tb .gear{display:inline-flex;align-items:center;margin-left:2px;padding:2px;border-radius:4px;color:#8C92A6}
 #bar0 .tb .gear:hover{background:#2A2E39;color:#fff}
 #bar0 .tb.on .gear{color:#C9D6FF}
 #autom .frm{gap:12px}
 .apills{display:flex;flex-wrap:wrap;gap:6px}
 .apill{display:inline-flex;align-items:center;gap:6px;background:#2A2E39;border:1px solid #363A45;color:#C8CCD8;border-radius:18px;font-size:13px;font-weight:700;padding:7px 13px;cursor:pointer;font-family:inherit;white-space:nowrap}
 .apill.on{background:#1E2A4A;border-color:#2962FF;color:#fff}
 .apill.on::before{content:'';width:7px;height:7px;border-radius:50%;background:#5B8CFF;flex:none}
 .apill .gear{display:inline-flex;margin:-3px -5px -3px 0;padding:3px;border-radius:10px;color:#9AA0B4} .apill .gear:hover{background:#363A45;color:#fff}
 .aswitch{display:flex;align-items:center;justify-content:space-between;gap:10px;background:#131722;border:1px solid #2A2E39;border-radius:10px;padding:10px 12px}
 .aswitch b{color:#fff;font-size:14px} .aswitch small{display:block;color:#7C8294;font-size:12px;font-weight:500;margin-top:2px}
 .aswitch .apill{flex:none}
"""

AUTO_HTML = r"""
<div class="modal" id="aim"><div class="box ai">
  <div class="sheetgrab"></div>
  <div class="bh"><span class="aih"><svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M12 2.5l2.2 6.3 6.3 2.2-6.3 2.2L12 19.5l-2.2-6.3L3.5 11l6.3-2.2z"/><path d="M19 15.5l.9 2.6 2.6.9-2.6.9-.9 2.6-.9-2.6-2.6-.9 2.6-.9z"/></svg>AI 차트 해설</span><span style="flex:1"></span><button class="cl cl2" data-close="aim">닫기</button></div>
  <div class="aib" id="aiB"></div>
</div></div>
<div class="modal" id="autom"><div class="box sm">
  <div class="bh"><b>실시간 자동 · 설정</b><span style="flex:1"></span><button class="cl" data-close="autom">닫기</button></div>
  <div class="frm" id="autoF"></div>
</div></div>
"""

AUTO_JS = r"""
// ================= 실시간 자동 분석 · AI 차트패턴 (모두 이 기기 브라우저에서 계산) =================
const AUTO_ITEMS = [['trend', '추세선'], ['sr', '지지·저항선'], ['chan', '평행 채널'], ['fib', '피보나치'], ['ob', '오더블록'], ['fvg', 'FVG (가격 빈틈)'], ['brk', '이탈·돌파 표시']];
PREF.auto = Object.assign({on: false, pat: false, trend: true, sr: true, chan: false, fib: false, fibBand: true, ob: false, fvg: false, brk: true, full: false},
  PREF.auto && typeof PREF.auto === 'object' && !Array.isArray(PREF.auto) ? PREF.auto : {});
// 예전 기본값(전부 켬)으로 저장된 경우 한 번만 정리: 기본은 추세선 · 가까운 지지·저항 · 패턴 1개 (나머지는 ⚙에서 켜기)
if (!PREF.auto.v2) Object.assign(PREF.auto, {chan: false, fib: false, ob: false, fvg: false, v2: 1});
const AFULL = () => !!(PREF.auto && PREF.auto.full);
Object.assign(ICON, {
  auto: '<path d="M3 18l5-6 4 3 8-9"/><path d="M15 6h5v5"/><path d="M3 21.5h18" stroke-dasharray="2 2.5"/>',
  pat: '<path d="M2.5 16.5l4-8 4 6 3-9 4 8 4-4"/><circle cx="6.5" cy="8.5" r="1.2"/><circle cx="13.5" cy="5.5" r="1.2"/>'});
let AUTO = null;
const A14 = (() => { try { return atr(14); } catch (e) { return []; } })();
const aNow = () => A14[N - 1] || Math.abs(C[N - 1]) * 0.02 || 1;
const AEND = () => N - 1 + (MOBILE ? 6 : 12);   // 선을 오른쪽 빈 곳까지 조금 늘림

// 꼭짓점 (좌우 k봉 안에서 가장 높음/낮음)
function aSwings(k, from) { const hs = [], ls = [];
  for (let i = Math.max(k, from); i < N - k; i++) { let isH = true, isL = true;
    for (let j = i - k; j <= i + k && (isH || isL); j++) { if (j === i) continue; if (H[j] > H[i]) isH = false; if (L[j] < L[i]) isL = false; }
    if (isH) hs.push(i); if (isL) ls.push(i); }
  return {hs, ls}; }
// 지그재그: th 만큼 반대로 움직여야 꼭짓점 확정 → 고점(H) · 저점(L) 이 번갈아 나옴 (마지막 것은 아직 진행 중일 수 있음)
function aZig(from, th) { const P = []; let t = 0, c = from, hi = from, lo = from;
  for (let i = from + 1; i < N; i++) {
    if (t === 0) { if (H[i] > H[hi]) hi = i; if (L[i] < L[lo]) lo = i;
      if (H[hi] - L[lo] >= th) { if (hi > lo) { P.push({i: lo, p: L[lo], k: 'L'}); t = 1; c = hi; } else { P.push({i: hi, p: H[hi], k: 'H'}); t = -1; c = lo; } } }
    else if (t === 1) { if (H[i] >= H[c]) c = i; else if (H[c] - L[i] >= th) { P.push({i: c, p: H[c], k: 'H'}); t = -1; c = i; } }
    else { if (L[i] <= L[c]) c = i; else if (H[i] - L[c] >= th) { P.push({i: c, p: L[c], k: 'L'}); t = 1; c = i; } } }
  if (t) P.push({i: c, p: t === 1 ? H[c] : L[c], k: t === 1 ? 'H' : 'L', open: true});
  return P; }

function autoCalc(force) {   // force: 설정과 관계없이 모두 계산 (AI 해설용)
  const A = aNow(), px = C[N - 1], W = Math.min(N, D.intraday ? 360 : 260), s0 = N - W, E = AEND();
  const tol = Math.max(A * 0.5, Math.abs(px) * 0.004);
  const R = {lines: [], tags: [], boxes: [], fib: [], chan: null, brk: null, pats: [], cnt: {}, info: {trend: [], levels: [], obs: [], fvgs: [], chan: null}};
  const brk = [];
  const on = k => force || (PREF.auto.on && (PREF.auto[k] || PREF.auto.full));
  // '자동 추세선'(가격 칸 이름표)이 이미 켜져 있으면 같은 선을 두 번 그리지 않음
  if (on('trend') && (force || !PREF.ov.trend)) { try { autoTrend().forEach(t => { const y = m => t.base + t.slope * (m - t.i), col = t.isLow ? '#26D07C' : '#FF5252';
      R.info.trend.push({isLow: t.isLow, touch: t.touch, now: y(N - 1)});
      R.lines.push({a: t.i, pa: y(t.i), b: E, pb: y(E), c: t.isLow ? '#22AB94' : '#F7525F', w: 1, dash: null});   // 추세선: 선만 (이름표 없음)
      const lv = y(N - 1);
      if (t.isLow && px < lv - tol * 0.3) brk.push({lv, dir: -1}); if (!t.isLow && px > lv + tol * 0.3) brk.push({lv, dir: 1}); });
    R.cnt.trend = R.lines.length; } catch (e) {} }
  if (on('sr') || on('brk')) {
    const sw = aSwings(W > 200 ? 4 : 3, s0);
    const pts = sw.hs.map(i => ({p: H[i], i, h: 1})).concat(sw.ls.map(i => ({p: L[i], i, h: 0}))).sort((a, b) => a.p - b.p);
    const cl = []; pts.forEach(q => { const g = cl[cl.length - 1]; if (g && q.p - g.hi <= tol) { g.m.push(q); g.hi = q.p; } else cl.push({m: [q], hi: q.p}); });
    const lv = cl.filter(g => g.m.length >= 2).map(g => { const n = g.m.length, hN = g.m.filter(q => q.h).length, p = g.m.reduce((s, q) => s + q.p, 0) / n;
      const is = g.m.map(q => q.i), last = Math.max(...is);
      // 최근 닿은 것을 보고 원래 역할(지지/저항)을 정함: 아래에서 받쳐 주던 선 = 지지, 위에서 눌러 주던 선 = 저항
      const role = hN * 2 > n ? 'R' : hN * 2 < n ? 'S' : (g.m.find(q => q.i === last).h ? 'R' : 'S');
      return {p, n, first: Math.min(...is), last, role, sc: n * 2 + (last - s0) / W * 3}; });
    const pick = arr => arr.slice(0, 4).sort((a, b) => b.sc - a.sc).slice(0, force || PREF.auto.full ? 2 : 1);   // 기본: 바로 위 · 아래 하나씩
    const sel = pick(lv.filter(l => l.p < px).sort((a, b) => b.p - a.p)).concat(pick(lv.filter(l => l.p >= px).sort((a, b) => a.p - b.p)));
    sel.forEach(l => { const now = l.p < px ? 'S' : 'R', broke = l.role !== now, col = l.role === 'S' ? '#089981' : '#F23645';   // 지지 청록 · 저항 빨강 (얇은 실선)
      if (on('sr')) { R.lines.push({a: l.first, pa: l.p, b: E, pb: l.p, c: col, w: 1, dash: null, al: 0.9, ext: 1});
        R.tags.push({p: l.p, txt: `${l.role === 'S' ? '지지' : '저항'} ${l.n}회${broke ? (l.role === 'S' ? ' · 이탈' : ' · 돌파') : ''}`, bg: col, fg: '#fff'}); }
      if (broke && l.last >= N - 60) brk.push({lv: l.p, dir: l.role === 'S' ? -1 : 1}); });
    R.cnt.sr = on('sr') ? sel.length : 0;
    R.info.levels = sel.map(l => ({p: l.p, n: l.n, role: l.role, broke: l.role !== (l.p < px ? 'S' : 'R')})); }
  if (on('chan')) {
    const M = Math.min(N, D.intraday ? 120 : 100), a0 = N - M; let sx = 0, sy = 0, sxx = 0, sxy = 0;
    for (let i = a0; i < N; i++) { const x = i - a0; sx += x; sy += C[i]; sxx += x * x; sxy += x * C[i]; }
    const sl = (M * sxy - sx * sy) / ((M * sxx - sx * sx) || 1), b0 = (sy - sl * sx) / M, reg = i => b0 + sl * (i - a0);
    let up = -Infinity, dn = Infinity; for (let i = a0; i < N; i++) { up = Math.max(up, H[i] - reg(i)); dn = Math.min(dn, L[i] - reg(i)); }
    const tot = sl * M / Math.abs(px || 1) * 100, kind = tot > 3 ? '상승' : tot < -3 ? '하락' : '횡보', col = '#2962FF';
    R.chan = {a: a0, b: E, reg, up, dn, c: col, txt: `${kind} 채널`}; R.cnt.chan = 1; R.info.chan = {kind, tot, M}; }
  if (on('fib')) {
    const M = Math.min(N, D.intraday ? 200 : 150), a0 = N - M; let hi = a0, lo = a0;
    for (let i = a0; i < N; i++) { if (H[i] > H[hi]) hi = i; if (L[i] < L[lo]) lo = i; }
    const Hh = H[hi], Ll = L[lo], rg = Hh - Ll;
    if (rg > 0 && hi !== lo) { const upMove = lo < hi, st = Math.min(hi, lo);
      [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1].forEach(r => R.fib.push({r, p: upMove ? Hh - r * rg : Ll + r * rg, a: st, b: E}));
      [1.272, 1.618].forEach(r => R.fib.push({r, p: upMove ? Ll + r * rg : Hh - r * rg, a: Math.max(hi, lo), b: E, ext: 1}));
      R.fibUp = upMove; R.fibD = [lo, Ll, hi, Hh]; R.cnt.fib = 1; } }
  if (on('ob')) {
    const sw = aSwings(3, Math.max(0, N - (D.intraday ? 400 : 300))), seen = new Set(), obs = [];
    const mk = (j, b, bull) => { if (j < 0 || seen.has(j)) return; seen.add(j);
      const lo = L[j], hi = H[j]; let end = -1;
      for (let m = b + 1; m < N; m++) if (bull ? C[m] < lo : C[m] > hi) { end = m; break; }
      obs.push({j, b, lo, hi, bull, end}); };
    sw.hs.forEach(sh => { let b = -1; for (let m = sh + 1; m < N; m++) if (C[m] > H[sh]) { b = m; break; } if (b < 0) return;
      let j = -1; for (let m = b - 1; m >= Math.max(0, sh - 8); m--) if (C[m] < O[m]) { j = m; break; } mk(j, b, true); });
    sw.ls.forEach(sl => { let b = -1; for (let m = sl + 1; m < N; m++) if (C[m] < L[sl]) { b = m; break; } if (b < 0) return;
      let j = -1; for (let m = b - 1; m >= Math.max(0, sl - 8); m--) if (C[m] > O[m]) { j = m; break; } mk(j, b, false); });
    const live = obs.filter(o => o.end < 0), dead = obs.filter(o => o.end >= N - 40).sort((a, b) => b.end - a.end).slice(0, 1);
    const pickOb = bull => live.filter(o => o.bull === bull && (bull ? o.hi <= px * 1.002 : o.lo >= px * 0.998)).sort((a, b) => Math.abs((a.lo + a.hi) / 2 - px) - Math.abs((b.lo + b.hi) / 2 - px)).slice(0, MOBILE ? 1 : 2);
    R.info.obs = pickOb(true).concat(pickOb(false)).concat(dead).map(o => ({lo: o.lo, hi: o.hi, bull: o.bull, broken: o.end >= 0}));
    pickOb(true).concat(pickOb(false)).forEach(o => R.boxes.push({a: o.j, b: bxEnd(o.j, o.b), mw: bxW('지지 OB'), lo: o.lo, hi: o.hi, kind: 'ob',
      c: o.bull ? '#2962FF' : '#FF9800', txt: o.bull ? '지지 OB' : '저항 OB'}));   // 강세 파랑 · 약세 주황 (지지·저항선과 다른 색)
    dead.forEach(o => R.boxes.push({a: o.j, b: bxEnd(o.j, o.b), mw: bxW('뚫린 지지 OB'), lo: o.lo, hi: o.hi, kind: 'ob', c: '#787B86', dead: 1, txt: o.bull ? '뚫린 지지 OB' : '뚫린 저항 OB'}));
    R.cnt.ob = R.boxes.length; }
  if (on('fvg')) {
    const a0 = Math.max(2, N - (D.intraday ? 300 : 200)), minG = A * 0.15, sMin = new Array(N + 1).fill(Infinity), sMax = new Array(N + 1).fill(-Infinity), gs = [];
    for (let i = N - 1; i >= 0; i--) { sMin[i] = Math.min(L[i], sMin[i + 1]); sMax[i] = Math.max(H[i], sMax[i + 1]); }
    for (let i = a0; i < N; i++) {
      if (L[i] - H[i - 2] > minG) { const bot = H[i - 2], top = L[i], m = sMin[i + 1]; if (m > bot) gs.push({i, lo: bot, hi: top, bull: true, fill: Math.max(0, Math.min(1, (top - m) / (top - bot)))}); }
      if (L[i - 2] - H[i] > minG) { const bot = H[i], top = L[i - 2], m = sMax[i + 1]; if (m < top) gs.push({i, lo: bot, hi: top, bull: false, fill: Math.max(0, Math.min(1, (m - bot) / (top - bot)))}); } }
    // 지금 가격에 가까운 빈틈부터 (휴대폰은 위·아래 하나씩)
    const take = bull => gs.filter(g => g.bull === bull).sort((a, b) => Math.abs((a.lo + a.hi) / 2 - px) - Math.abs((b.lo + b.hi) / 2 - px)).slice(0, MOBILE ? 1 : 3);
    const fv = take(true).concat(take(false));
    fv.forEach(g => R.boxes.push({a: g.i - 1, b: bxEnd(g.i - 1, g.i), mw: bxW('FVG 100% 채움'), lo: g.lo, hi: g.hi, kind: 'fvg', c: '#9C27B0', txt: `FVG ${Math.round(g.fill * 100)}% 채움`}));
    R.cnt.fvg = fv.length; R.info.fvgs = fv; }
  if (on('brk') && brk.length) { const b = brk.sort((x, y) => Math.abs(px - x.lv) - Math.abs(px - y.lv))[0], pc = (px / b.lv - 1) * 100;
    if (Math.abs(pc) < 15) R.brk = {dir: b.dir, txt: `${b.dir < 0 ? '이탈' : '돌파'} ${pc > 0 ? '+' : ''}${pc.toFixed(1)}%`}; }
  if (force || PREF.auto.pat) { try { R.pats = aPatterns(); } catch (e) { R.pats = []; } }
  return R;
}

// ---------- AI 차트패턴 (규칙 계산 — 유료 AI 없이) ----------
function aPatterns() {
  const A = aNow(), px = C[N - 1], M = Math.min(N, D.intraday ? 300 : 220), a0 = N - M;
  const P = aZig(a0, Math.max(A * 1.6, Math.abs(px) * 0.012)), out = [];
  const tolp = Math.max(A * 0.8, Math.abs(px) * 0.012), cf = x => Math.max(35, Math.min(95, Math.round(x)));
  const lineAt = (i1, p1, i2, p2) => i => p1 + (p2 - p1) / ((i2 - i1) || 1) * (i - i1);
  const recent = i => i >= N - Math.max(25, M * 0.25);
  // 쌍봉 · 쌍바닥 (마지막 꼭짓점이 아직 진행 중이어도 됨)
  for (let e = P.length - 1; e >= Math.max(2, P.length - 2); e--) { const x = P[e - 2], y = P[e - 1], z = P[e];
    if (!recent(z.i) || z.i - x.i < 6) continue;
    const top = x.k === 'H' && z.k === 'H', d = Math.abs(x.p - z.p), depth = top ? Math.min(x.p, z.p) - y.p : y.p - Math.max(x.p, z.p);
    if (d <= tolp && depth >= 2 * A) { const neck = y.p, done = top ? px < neck : px > neck, h = top ? (x.p + z.p) / 2 - neck : neck - (x.p + z.p) / 2;
      out.push({nm: top ? '쌍봉' : '쌍바닥', dir: top ? -1 : 1, conf: cf(58 + 22 * (1 - d / tolp) + Math.min(8, depth / A) + (done ? 8 : 0)), done,
        pts: [x, y, z].map(q => [q.i, q.p]), lines: [[x.i, neck, AEND(), neck]], at: [z.i, z.p], tgt: top ? neck - h : neck + h, neck, nkA: x.i, nkNm: '넥라인'}); break; } }
  // 헤드앤숄더 · 역헤드앤숄더
  for (let e = P.length - 1; e >= Math.max(4, P.length - 2); e--) { const [a, b, c, d, f] = P.slice(e - 4, e + 1);
    if (!recent(f.i)) continue;
    const top = a.k === 'H';
    const head = top ? c.p - Math.max(a.p, f.p) : Math.min(a.p, f.p) - c.p, sh = Math.abs(a.p - f.p);
    if (head >= 0.8 * A && sh <= 1.6 * tolp) { const nk = lineAt(b.i, b.p, d.i, d.p), done = top ? px < nk(N - 1) : px > nk(N - 1), hgt = Math.abs(c.p - nk(c.i));
      out.push({nm: top ? '헤드앤숄더' : '역헤드앤숄더', dir: top ? -1 : 1, conf: cf(60 + 15 * (1 - sh / (1.6 * tolp)) + Math.min(10, head / A * 2) + (done ? 8 : 0)), done,
        pts: [a, b, c, d, f].map(q => [q.i, q.p]), lines: [[b.i, b.p, AEND(), nk(AEND())]], at: [c.i, c.p], tgt: top ? nk(N - 1) - hgt : nk(N - 1) + hgt, neck: nk(N - 1), nkA: b.i, nkNm: '넥라인'}); break; } }
  // 삼각수렴 · 쐐기 (최근 고점 2~3개 · 저점 2~3개로 위·아래 선)
  { const hs = P.filter(q => q.k === 'H').slice(-3), ls = P.filter(q => q.k === 'L').slice(-3);
    if (hs.length >= 2 && ls.length >= 2) { const h1 = hs[0], h2 = hs[hs.length - 1], l1 = ls[0], l2 = ls[ls.length - 1];
      const st = Math.min(h1.i, l1.i), span = Math.max(1, N - 1 - st);
      if (h2.i - h1.i >= 4 && l2.i - l1.i >= 4 && span >= 10 && recent(Math.max(h2.i, l2.i))) {
        const up = lineAt(h1.i, h1.p, h2.i, h2.p), dn = lineAt(l1.i, l1.p, l2.i, l2.p), w0 = up(st) - dn(st), w1 = up(N - 1) - dn(N - 1);
        const su = (up(N - 1) - up(st)), sd = (dn(N - 1) - dn(st)), flat = v => Math.abs(v) < 0.9 * A;
        if (w1 > 0 && w0 > 0 && w1 < w0 * 0.8 && px < up(N - 1) + A && px > dn(N - 1) - A) {
          let nm = null, dir = 0;
          if (flat(su) && sd > 0) { nm = '상승 삼각형'; dir = 1; } else if (su < 0 && flat(sd)) { nm = '하락 삼각형'; dir = -1; }
          else if (su < 0 && sd > 0) { nm = '대칭 삼각수렴'; dir = 0; } else if (su > 0 && sd > 0) { nm = '상승 쐐기'; dir = -1; } else if (su < 0 && sd < 0) { nm = '하락 쐐기'; dir = 1; }
          if (nm) out.push({nm, dir, conf: cf(52 + 30 * (1 - w1 / w0) + Math.min(10, (hs.length + ls.length - 4) * 5)), done: false,
            pts: [], lines: [[st, up(st), AEND(), up(AEND())], [st, dn(st), AEND(), dn(AEND())]], at: [h2.i, up(h2.i)], tgt: null, neck: dir < 0 ? dn(N - 1) : dir > 0 ? up(N - 1) : null, nkNm: dir < 0 ? '아래 선' : '위 선'}); } } } }
  // 깃발: 짧고 강한 기둥 뒤 작은 되돌림
  for (let e = P.length - 1; e >= Math.max(1, P.length - 3); e--) { const u = P[e - 1], v = P[e];
    if (!v || v.open || v.i - u.i > 20 || Math.abs(v.p - u.p) < 5 * A) continue;
    const bull = v.p > u.p, after = N - 1 - v.i; if (after < 3 || after > 30) continue;
    let hi = -Infinity, lo = Infinity; for (let i = v.i + 1; i < N; i++) { hi = Math.max(hi, H[i]); lo = Math.min(lo, L[i]); }
    const pole = Math.abs(v.p - u.p), rng = hi - lo, back = bull ? v.p - lo : hi - v.p;
    if (rng <= pole * 0.5 && back <= pole * 0.5 && (bull ? lo > u.p : hi < u.p)) {
      out.push({nm: bull ? '상승 깃발' : '하락 깃발', dir: bull ? 1 : -1, conf: cf(55 + 30 * (1 - rng / (pole * 0.5)) * 0.6 + 10), done: bull ? px > hi : px < lo,
        pts: [[u.i, u.p], [v.i, v.p]], lines: [[v.i, hi, AEND(), hi], [v.i, lo, AEND(), lo]], at: [v.i, v.p], tgt: bull ? px + pole : px - pole, neck: bull ? hi : lo, nkA: v.i, nkNm: bull ? '깃발 위' : '깃발 아래'}); break; } }
  return out.sort((a, b) => b.conf - a.conf).slice(0, MOBILE ? 2 : 3);
}

// ---------- 그리기 ----------
const aRR = (ctx, x, y, w, h, r) => { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); };
function aPill(ctx, txt, x, y, bg, fg, align, small) {
  ctx.font = `700 ${small ? 10.5 : 11}px Pretendard, sans-serif`; const w = Math.ceil(ctx.measureText(txt).width) + 12, h = small ? 16 : 18;
  const x0 = Math.round(align === 'r' ? x - w : align === 'c' ? x - w / 2 : x), y0 = Math.round(y - h / 2);
  ctx.fillStyle = bg; aRR(ctx, x0, y0, w, h, 4); ctx.fill();
  ctx.fillStyle = fg; ctx.textBaseline = 'middle'; ctx.fillText(txt, x0 + 6, y0 + h / 2 + 0.5); ctx.textBaseline = 'alphabetic';
  return w; }
const aHatch = {};
function aPat(ctx, col) { if (aHatch[col]) return aHatch[col];
  const c = document.createElement('canvas'); c.width = c.height = 7; const g = c.getContext('2d'); g.strokeStyle = col; g.lineWidth = 1;
  g.beginPath(); g.moveTo(-1, 8); g.lineTo(8, -1); g.moveTo(-1, 1); g.lineTo(1, -1); g.moveTo(6, 8); g.lineTo(8, 6); g.stroke();
  return (aHatch[col] = ctx.createPattern(c, 'repeat')); }
const aAlpha = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`; };
// ---------- 말풍선 이름표: 꼬리 끝(●)이 가리키는 봉·가격에 정확히 닿음 · 겹치면 비켜 놓음 · 누르면 강조 ----------
// 봉 위치 → 화면 x (소수 위치는 두 봉 사이를 이어서 계산 · 차트 라이브러리는 소수면 0 을 돌려줌)
function lgX(ts, i) { const k = Math.floor(i), fr = i - k, a = ts.logicalToCoordinate(k); if (!fr || a == null) return a; const b = ts.logicalToCoordinate(k + 1); return b == null ? a : a + (b - a) * fr; }
// 박스 이름: 박스 안쪽 왼쪽 위 작은 글자 (TV 박스 글자처럼 · 말풍선 · 꼬리 없음 · 서로 겹치면 뒤의 것 생략)
let BOXLAB = [], BOXLAB_PEND = false;
// 오더블록 · FVG · 갭 = 생긴 자리에서 끝나는 닫힌 네모 (오른쪽 끝까지 늘리지 않음). 축소해서 봉이 가늘어도 이름이 들어갈 만큼은 넓게 (mw px)
const BXC = document.createElement('canvas').getContext('2d'), BXM = {};
function bxW(s) { if (BXM[s]) return BXM[s]; BXC.font = `600 ${MOBILE ? 10 : 10.5}px Pretendard, sans-serif`; return BXM[s] = Math.ceil(BXC.measureText(s).width) + 12; }
const bxEnd = (a, e) => Math.max(e, a + 8);   // 최소 8봉
const bxCap = xa => { const e = lgX(main.timeScale(), AEND()); return e == null ? Infinity : Math.max(e, xa + 14); };   // 막 생긴 것도 마지막 봉 조금 오른쪽에서 닫음
const bxR = (xa, xb, b, mw, W) => mw ? Math.min(Math.max(xb, xa + mw), bxCap(xa)) : b > N - 1 ? W : Math.min(xb, W);   // 네모의 오른쪽 끝 (px)
function boxLabels(ctx, sz, X, Y, list) {
  if (!BOXLAB_PEND) { BOXLAB_PEND = true; setTimeout(() => { BOXLAB = []; BOXLAB_PEND = false; }, 0); }
  bubBegin(); const fs = MOBILE ? 10 : 10.5; ctx.save(); ctx.font = `600 ${fs}px Pretendard, sans-serif`; ctx.textBaseline = 'top';
  const cur = C[N - 1]; list.slice().sort((p, q) => Math.abs((p.lo + p.hi) / 2 - cur) - Math.abs((q.lo + q.hi) / 2 - cur)).forEach(o => {
    const xa = X(o.a), y1 = Y(o.hi), y2 = Y(o.lo); if (xa == null || y1 == null || y2 == null) return;
    const xb = X(o.b); if (xb == null) return; const xe = bxR(xa, xb, o.b, o.mw, sz.width); if (xe < 20) return;
    const w = ctx.measureText(o.s).width, h = fs + 3, x = o.mw && xa >= 0 && xe <= sz.width ? Math.max(4, Math.min(xa + 4, xe - w - 4)) : Math.max(4, xa + 4), inside = y2 - y1 >= h + 2, y = inside ? y1 + 2 : y1 - h - 1;
    if (x + w > Math.min(sz.width - 2, xe + (inside ? 0 : 60)) || y < 0 || y + h > sz.height) return;
    if (BOXLAB.some(r => x < r.x + r.w + 4 && x + w + 4 > r.x && y < r.y + r.h && y + h > r.y)) return;
    BOXLAB.push({x, y, w, h}); ctx.fillStyle = aAlpha(o.c, .95); ctx.fillText(o.s, x, y + 1); txReg(x, y, w, h, o.s, o.c, {box: [o.a, o.b, o.lo, o.hi, o.mw]}, fs); });
  ctx.restore(); }
let BUB = [], BUB_LAST = [], BUB_PEND = false, BUB_HL = null, BUB_T0 = 0, BUB_FILL = null, TXL = [], TXL_LAST = [];
function bubBegin() { if (BUB_PEND) return; BUB_PEND = true; setTimeout(() => { BUB_LAST = BUB; BUB = []; TXL_LAST = TXL; TXL = []; BUB_PEND = false; }, 0); }
// 차트 위 작은 글자(박스 이름 · 넥라인 · 다이버 …)도 누를 수 있게 자리 기억 — 가리키는 대상(tg)과 함께
function txReg(x, y, w, h, txt, c, tg, fs) { bubBegin(); TXL.push({x, y, w, h, id: `t:${txt}@${Math.round(x)}`, b: {txt, c, tg}, fs: fs || 10.5, tx: 1}); }
const bubHit = (r, x, y, pad) => x >= r.x - pad && x <= r.x + r.w + pad && y >= r.y - pad && y <= r.y + r.h + pad;
// list: {txt, c, fg, i, p, dir(-1 위 · 1 아래), mode('c' 가운데 · 'r' 오른쪽 끝 가격표 · 'l' 오른쪽으로), tg: {box:[a,b,lo,hi]} | {seg:[a,pa,b,pb]} | {pts:[[i,v],...]} | {hl:p}}
const bubMode = () => PREF.bubMode || 'dim';   // dim 흐리게(기본) · full 진하게 · hide 숨기기
function bubTidy(list, Y) {   // 겹침 줄이기: 다 채워졌거나 뚫린 오래된 것 빼기 → 가까운 같은 이름 합치기 → 현재가에서 먼 것 줄이기
  const cur = C[N - 1];
  let L = list.filter(b => b && b.txt && !/뚫린|100% 채움|무효/.test(b.txt));
  const out = [];
  L.forEach(b => { const ay = Y(b.p); const m = out.find(o => o.txt0 === b.txt && o.mode === b.mode && Math.abs((o.i ?? 0) - (b.i ?? 0)) <= 25 && ay != null && o.ay0 != null && Math.abs(o.ay0 - ay) <= 40);
    if (m) { m.n++; return; } out.push({...b, txt0: b.txt, ay0: ay, n: 1}); });
  out.forEach(o => { if (o.n > 1) o.txt = `${o.txt0} ×${o.n}`; });
  const core = out.filter(o => o.key); for (let k = out.length - 1; k >= 0; k--) if (out[k].key) out.splice(k, 1);   // 핵심 숫자 (예상 범위 · 목표 · 손절 · 패턴) — 휴대폰에서도 항상
  if (!AFULL()) { const kind = t => t.split(/[0-9★×]/)[0].replace(/[\s·(]+$/, '').trim(), g = {};   // 종류 = 숫자 앞 이름 ('약세 OB', '저항 존', 'FVG')
    out.forEach(o => (g[kind(o.txt0)] = g[kind(o.txt0)] || []).push(o));
    const keepK = new Set(); Object.values(g).forEach(arr => { const u = arr.filter(o => o.p >= cur).sort((a, b) => a.p - b.p)[0], d = arr.filter(o => o.p < cur).sort((a, b) => b.p - a.p)[0]; if (u) keepK.add(u); if (d) keepK.add(d); });
    for (let k = out.length - 1; k >= 0; k--) if (!keepK.has(out[k])) out.splice(k, 1); }
  // 중요: 현재가 바로 위 · 아래의 지지/저항 하나씩, 진행 중인 패턴
  const sr = out.filter(o => /지지|저항|매물대|OB/.test(o.txt0));
  const up = sr.filter(o => o.p >= cur).sort((a, b) => a.p - b.p)[0], dn = sr.filter(o => o.p < cur).sort((a, b) => b.p - a.p)[0];
  out.forEach(o => { if (o === up || o === dn || /형성 중|진행/.test(o.txt0) || o.imp) o.imp = 1; });
  // 차트 전체에서 최대 개수 (먼저 그린 층 = 자동 분석이 우선) · 휴대폰 4개 · PC 8개
  const MAX = Math.max(0, (MOBILE ? (AFULL() ? 6 : 4) : (AFULL() ? 12 : 8)) - BUB.filter(r => !r.b.key).length); if (out.length <= MAX) return core.concat(out);
  const keep = out.filter(o => o.imp), rest = out.filter(o => !o.imp).sort((a, b) => Math.abs(a.p - cur) - Math.abs(b.p - cur));
  return core.concat(keep.concat(rest).slice(0, MAX));
}
function bubDraw(ctx, sz, X, Y, list) {
  bubBegin(); if (bubMode() === 'hide') return;
  const fs = MOBILE ? 10 : 11, h = MOBILE ? 16 : 17, pad = 5;
  ctx.font = `700 ${fs}px Pretendard, sans-serif`;
  const items = [];
  let PL = []; try { PL = (typeof planLines !== 'undefined' ? planLines : []).map(l => { const o = l.options(); return o.title ? {y: Y(o.price), w: ctx.measureText(o.title).width + 16} : null; }).filter(q => q && q.y != null); } catch (e) {}   // 매수·손절 선 이름(차트 오른쪽 끝)
  let TL = bubTidy(list, Y); const rows = Math.max(3, Math.floor((sz.height - 4) / (h + 3)) - BUB.length);   // 칸이 낮으면(휴대폰 가로) 들어갈 만큼만 — 핵심 숫자 · 현재가 가까운 것부터
  if (TL.length > rows) { const cur = C[N - 1], sc = o => (o.key ? 0 : o.imp ? 1 : 2) * 1e9 + Math.abs(o.p - cur) / Math.abs(cur || 1) * 1e6; TL = TL.slice().sort((a, b) => sc(a) - sc(b)).slice(0, rows); }
  TL.forEach(b => { const ay = Y(b.p); if (ay == null || ay < -2 || ay > sz.height + 2) return;
    const w = Math.ceil(ctx.measureText(b.txt).width) + pad * 2; let ax, x, y;
    if (b.mode === 'r') { const pl = PL.filter(q => Math.abs(q.y - ay) < h).reduce((m, q) => Math.max(m, q.w), 0);   // 같은 높이에 선 이름이 있으면 그 왼쪽에 (가려서 잘려 보이지 않게)
      x = sz.width - w - 1 - pl; ax = x - 5; y = ay - h / 2; }   // 가격 태그: 오른쪽 끝에 붙임 · 꼬리 없음
    else { ax = X(b.i); if (ax != null && b.i > N - 1 && ax > sz.width - 4) ax = sz.width - 4;   // 앞으로의 봉(예상 범위 끝)이 화면 밖이면 오른쪽 끝에
      if (ax == null || ax < -2 || ax > sz.width + 2) return;
      x = b.mode === 'l' ? ax + 6 : ax - w / 2; y = b.dir > 0 ? ay + 9 : ay - 9 - h;
      if (b.mode === 'l' && x + w > sz.width - 2) x = ax - 6 - w;   // 오른쪽 끝을 넘으면 꼬리 왼쪽으로 뒤집기
      if (y < 1) y = ay + 9; else if (y + h > sz.height - 1) y = ay - 9 - h; }   // 위 · 아래 경계도 반대쪽으로
    x = Math.max(2, Math.min(x, sz.width - w - 2));
    items.push({b, ax, ay, w, x, y}); });
  // 겹치면 위아래로 비켜 놓기 (먼저 놓인 다른 층 말풍선도 피함)
  items.forEach(it => { const ov = y => BUB.some(r => it.x < r.x + r.w + 2 && it.x + it.w + 2 > r.x && y < r.y + r.h + 2 && y + h + 2 > r.y);
    const d0 = it.b.mode === 'r' ? 1 : it.b.dir > 0 ? 1 : -1; let best = it.y;
    if (ov(it.y)) { for (let k = 1; k <= 10; k++) { const a = it.y + d0 * k * (h + 3), c = it.y - d0 * k * (h + 3);
        if (a > 0 && a < sz.height - h && !ov(a)) { best = a; break; } if (c > 0 && c < sz.height - h && !ov(c)) { best = c; break; } } }
    it.y = Math.max(1, Math.min(best, sz.height - h - 1));
    const id = `${it.b.txt}@${it.b.i ?? ''}:${it.b.p}`;
    BUB.push({x: it.x, y: it.y, w: it.w, h, id, b: it.b, ax: it.ax, ay: it.ay}); it.id = id; });
  items.filter(it => it.b.mode !== 'r').concat(items.filter(it => it.b.mode === 'r'))   // 가격 태그는 맨 위에 (가려져 잘려 보이지 않게)
    .forEach(it => bubOne(ctx, it.b, it.x, it.y, it.w, h, it.ax, it.ay, fs, pad, BUB_HL && BUB_HL !== it.id ? .75 : 1, BUB_FILL === it.id ? 2 : 0));
}
function bubOne(ctx, b, x, y, w, h, ax, ay, fs, pad, alpha, lit) {
  const col = b.c || '#9AA0B4', dim = !lit && bubMode() === 'dim', ba = dim ? (b.imp ? .36 : .28) : lit === 2 ? 1 : lit ? .85 : .95;   // lit 2 = 색칠 강조   // 배경 불투명도: 평소 반투명(뒤 캔들이 비침) · 가리키면 85%
  ctx.save(); ctx.globalAlpha = alpha;
  if (b.mode === 'r') {   // 가격 태그 (왼쪽 뾰족 · 꼬리선 없음)
    const tag = () => { ctx.beginPath(); ctx.moveTo(x - 5, y + h / 2); ctx.lineTo(x, y); ctx.lineTo(x + w, y); ctx.lineTo(x + w, y + h); ctx.lineTo(x, y + h); ctx.closePath(); };
    ctx.fillStyle = aAlpha(col, ba); tag(); ctx.fill();
    if (dim) { ctx.strokeStyle = aAlpha(col, .9); ctx.lineWidth = 1; tag(); ctx.stroke(); ctx.fillStyle = 'rgba(255,255,255,.95)'; } else ctx.fillStyle = b.fg || '#0E1117';
    ctx.font = `700 ${fs}px Pretendard, sans-serif`; ctx.textBaseline = 'middle'; ctx.fillText(b.txt, x + pad, y + h / 2 + .5); ctx.textBaseline = 'alphabetic'; ctx.restore(); return; }
  // 꼬리: 상자 가장자리 → 대상 점
  let bx, by, side;
  if (ax >= x + 3 && ax <= x + w - 3) { bx = ax; side = ay < y ? 't' : 'b'; by = side === 't' ? y : y + h; }
  else { side = ax < x ? 'l' : 'r'; bx = side === 'l' ? x : x + w; by = Math.max(y + 4, Math.min(ay, y + h - 4)); }
  const inside = ay >= y && ay <= y + h && ax >= x && ax <= x + w;
  if (!inside) {
    { const half = 4; ctx.fillStyle = aAlpha(col, ba); ctx.beginPath();   // 꼬리도 같은 투명도
      if (side === 't' || side === 'b') { const bx2 = Math.max(x + half + 2, Math.min(bx, x + w - half - 2)); ctx.moveTo(bx2 - half, by); ctx.lineTo(ax, ay); ctx.lineTo(bx2 + half, by); }
      else { const by2 = Math.max(y + half, Math.min(by, y + h - half)); ctx.moveTo(bx, by2 - half); ctx.lineTo(ax, ay); ctx.lineTo(bx, by2 + half); }
      ctx.closePath(); ctx.fill();
      ctx.beginPath(); ctx.arc(ax, ay, dim ? 2 : 2.6, 0, 7); ctx.fillStyle = aAlpha(col, dim ? .8 : .95); ctx.fill(); if (!dim) { ctx.strokeStyle = 'rgba(14,17,23,.9)'; ctx.lineWidth = 1; ctx.stroke(); } } }
  ctx.fillStyle = aAlpha(col, ba); aRR(ctx, x, y, w, h, 5); ctx.fill();
  if (dim) { ctx.strokeStyle = aAlpha(col, .9); ctx.lineWidth = 1; aRR(ctx, x + .5, y + .5, w - 1, h - 1, 5); ctx.stroke(); ctx.fillStyle = 'rgba(255,255,255,.95)'; }   // 반투명 배경 + 1px 테두리 + 또렷한 흰 글자
  else ctx.fillStyle = b.fg || '#0E1117';
  ctx.font = `700 ${fs}px Pretendard, sans-serif`; ctx.textBaseline = 'middle'; ctx.fillText(b.txt, x + pad, y + h / 2 + .5); ctx.textBaseline = 'alphabetic';
  ctx.restore(); }
// 강조 층: 말풍선에 마우스를 올리거나(PC) 누르면(휴대폰) 가리키는 존·선만 밝게
class BubHL {
  constructor() { this._req = null; const self = this; this._view = {zOrder: () => 'top', renderer: () => ({draw: t => self._draw(t)})}; }
  attached({requestUpdate}) { this._req = requestUpdate; } detached() {} updateAllViews() {} paneViews() { return [this._view]; }
  update() { if (this._req) this._req(); }
  _draw(tg) { if (!BUB_HL) return; const it = bubAll().find(r => r.id === BUB_HL); if (!it) return; const S = BUB_FILL === it.id;   // S = 색칠 강조 (두 번 누름)
    const k = Math.min(1, (performance.now() - BUB_T0) / 150); if (k < 1) requestAnimationFrame(() => bubHL.update());   // 150ms 동안 부드럽게
    tg.useMediaCoordinateSpace(({context: ctx, mediaSize: sz}) => { const ts = main.timeScale(), X = i => lgX(ts, i), Y = p => candle.priceToCoordinate(p), b = it.b, col = b.c || '#9AA0B4', t = b.tg || {};
      ctx.save(); ctx.fillStyle = `rgba(11,14,20,${((S ? .3 : .2) * k).toFixed(3)})`; ctx.fillRect(0, 0, sz.width, sz.height);   // 다른 그림은 살짝만 (약 80% 유지)
      ctx.strokeStyle = aAlpha(col, (S ? 1 : .85) * k); ctx.fillStyle = aAlpha(col, (S ? .33 : .12) * k); ctx.lineWidth = S ? 2 : 1; ctx.setLineDash(S ? [] : [4, 3]);
      const band = (x1, y1, x2, y2) => { if (!S) return; ctx.save(); ctx.setLineDash([]); ctx.lineCap = 'round'; ctx.strokeStyle = aAlpha(col, .18 * k); ctx.lineWidth = 12; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); ctx.restore(); ctx.lineWidth = 3; };
      const hline = (p, x0) => { const y = Y(p); if (y == null) return; const xa = x0 == null ? 0 : Math.max(0, x0); band(xa, y, sz.width, y); ctx.beginPath(); ctx.moveTo(xa, y); ctx.lineTo(sz.width, y); ctx.stroke(); };
      if (t.box) { const [a, e, lo, hi, mw] = t.box, x0 = X(a), x1 = X(e), y0 = Y(hi), y1 = Y(lo); if ([x0, x1, y0, y1].every(v => v != null)) { const xa = Math.max(0, Math.min(x0, x1)), xb = bxR(Math.min(x0, x1), Math.max(x0, x1), Math.max(a, e), mw, sz.width); if (xb > xa) { ctx.fillRect(xa, y0, xb - xa, y1 - y0); ctx.strokeRect(xa, y0, xb - xa, y1 - y0); } } }
      else if (t.seg) { const [a, pa, e, pb] = t.seg, p1 = [X(a), Y(pa)], p2 = [X(e), Y(pb)]; if (p1.concat(p2).every(v => v != null)) { band(...p1, ...p2); ctx.beginPath(); ctx.moveTo(...p1); ctx.lineTo(...p2); ctx.stroke(); } }
      else if (t.pts) { const P = t.pts.map(([i, v]) => [X(i), Y(v)]).filter(q => q[0] != null && q[1] != null);
        if (S && P.length > 2) { ctx.beginPath(); P.forEach((q, n) => n ? ctx.lineTo(...q) : ctx.moveTo(...q)); ctx.closePath(); ctx.fillStyle = aAlpha(col, .22 * k); ctx.fill(); }   // 패턴 점 안쪽 칠하기
        if (S && P.length === 1) { ctx.beginPath(); ctx.arc(P[0][0], P[0][1], 9, 0, 7); ctx.fillStyle = aAlpha(col, .3 * k); ctx.fill(); }
        if (S) ctx.lineWidth = 3; ctx.beginPath(); P.forEach((q, n) => n ? ctx.lineTo(...q) : ctx.moveTo(...q)); ctx.stroke();
        if (S && t.neck) hline(t.neck[1], X(t.neck[0]));   // 넥라인 · 목표선도 진하게
        if (S && t.tgt != null) { ctx.save(); ctx.setLineDash([6, 4]); hline(t.tgt, P.length > 2 ? P[P.length - 1][0] : P.length ? P[0][0] : null); ctx.restore(); } }
      else if (t.hl != null || b.mode === 'r') hline(t.hl ?? b.p);
      ctx.setLineDash([]); ctx.restore();
      if (it.tx) { ctx.save(); ctx.globalAlpha = Math.max(.35, k); ctx.fillStyle = aAlpha(col, S ? .95 : .3); aRR(ctx, it.x - 3, it.y - 1, it.w + 6, it.h + 2, 4); ctx.fill();   // 작은 글자: 배경을 칠해 또렷하게
        ctx.font = `700 ${it.fs}px Pretendard, sans-serif`; ctx.fillStyle = S ? '#0E1117' : '#fff'; ctx.textBaseline = 'middle'; ctx.fillText(b.txt, it.x, it.y + it.h / 2 + .5); ctx.restore(); return; }
      bubOne(ctx, b, it.x, it.y, it.w, it.h, it.ax, it.ay, MOBILE ? 10 : 11, 5, Math.max(.35, k), S ? 2 : true);
      if (b.tip) { ctx.save(); ctx.globalAlpha = k; ctx.font = `600 ${MOBILE ? 10.5 : 11.5}px Pretendard, sans-serif`; const tw = ctx.measureText(b.tip).width + 14, th = MOBILE ? 20 : 22;   // 자세한 설명 한 줄
        let tx = Math.max(2, Math.min(it.x, sz.width - tw - 2)), ty = it.y + it.h + 4; if (ty + th > sz.height - 2) ty = it.y - th - 4;
        ctx.fillStyle = 'rgba(19,23,34,.94)'; aRR(ctx, tx, ty, tw, th, 6); ctx.fill(); ctx.strokeStyle = aAlpha(col, .6); ctx.lineWidth = 1; aRR(ctx, tx + .5, ty + .5, tw - 1, th - 1, 6); ctx.stroke();
        ctx.fillStyle = '#E6E8EE'; ctx.textBaseline = 'middle'; ctx.fillText(b.tip, tx + 7, ty + th / 2 + .5); ctx.restore(); } }); }
}
const bubHL = new BubHL();
const TOUCHY = MOBILE || (window.matchMedia && matchMedia('(pointer:coarse)').matches);   // 손가락 화면 (휴대폰 가로 포함)
const bubAll = () => (BUB.length ? BUB : BUB_LAST).concat(TXL.length ? TXL : TXL_LAST);
const labAt = pt => { if (!pt) return null; const all = bubAll(), pd = TOUCHY ? 8 : 2;   // 이름표 자체 (손가락: 누르는 칸 32px 이상)
  for (let k = all.length - 1; k >= 0; k--) { const r = all[k], py = Math.max(pd, (32 - r.h) / 2 * (TOUCHY ? 1 : 0)); if (pt.x >= r.x - pd && pt.x <= r.x + r.w + pd && pt.y >= r.y - py && pt.y <= r.y + r.h + py) return r.id; } return null; };
function bubFill(id) { BUB_FILL = id; if (id) { BUB_HL = id; BUB_T0 = performance.now() - 200; } try { autoLayer.update(); } catch (e) {} try { proLayer.update(); } catch (e) {} bubHL.update(); }
function bubSet(id) { if (id === BUB_HL) return; BUB_HL = id; if (BUB_FILL && id !== BUB_FILL) BUB_FILL = null; BUB_T0 = performance.now(); try { autoLayer.update(); } catch (e) {} try { proLayer.update(); } catch (e) {} bubHL.update(); }
const bubAt = pt => { if (!pt) return null; const all = bubAll(), lid = labAt(pt); if (lid) return lid;
  // 말풍선이 아니면: 가리키는 존 안 · 선 가까이 (가장 작은 존 · 가장 가까운 선)
  const ts = main.timeScale(), X = i => lgX(ts, i), Y = p => candle.priceToCoordinate(p), tol = TOUCHY ? 8 : 5; let best = null, bs = 1e12;
  const dSeg = (x1, y1, x2, y2) => { const dx = x2 - x1, dy = y2 - y1, l = dx * dx + dy * dy, t = l ? Math.max(0, Math.min(1, ((pt.x - x1) * dx + (pt.y - y1) * dy) / l)) : 0; return Math.hypot(pt.x - x1 - t * dx, pt.y - y1 - t * dy); };
  all.forEach(r => { const t = r.b.tg || {}; let sc = null;
    if (t.box) { const [a, e, lo, hi, mw] = t.box, x0 = X(a), xe = X(e), x1 = mw && x0 != null && xe != null ? bxR(x0, xe, e, mw, 0) : xe, y0 = Y(hi), y1 = Y(lo); if ([x0, x1, y0, y1].every(v => v != null) && pt.x >= Math.min(x0, x1) && pt.x <= Math.max(x0, x1) && pt.y >= y0 && pt.y <= y1) sc = Math.abs(x1 - x0) * Math.abs(y1 - y0); }
    else if (t.seg) { const [a, pa, e, pb] = t.seg, x0 = X(a), y0 = Y(pa), x1 = X(e), y1 = Y(pb); if ([x0, y0, x1, y1].every(v => v != null)) { const d = dSeg(x0, y0, x1, y1); if (d <= tol) sc = d; } }
    else if (t.hl != null || r.b.mode === 'r') { const y = Y(t.hl ?? r.b.p); if (y != null && Math.abs(pt.y - y) <= tol) sc = Math.abs(pt.y - y); }
    if (sc != null && sc < bs) { bs = sc; best = r.id; } });
  return best; };
main.subscribeCrosshairMove(prm => { if (MOBILE || BUB_FILL) return; bubSet(bubAt(prm && prm.point)); });   // 색칠 중엔 마우스를 움직여도 유지
main.subscribeClick(prm => { const pt = prm && prm.point, lid = labAt(pt);
  if (BUB_FILL && lid !== BUB_FILL) { bubFill(null); if (!MOBILE) { bubSet(bubAt(pt)); return; } }   // 다른 곳을 한 번 누르면 원래대로
  if (!MOBILE || BUB_FILL) return; const id = bubAt(pt); bubSet(id && id !== BUB_HL ? id : null); });
// 이름표 두 번 톡톡(휴대폰) · 두 번 클릭(PC) = 색칠 강조 · 같은 이름표를 다시 두 번 = 끄기
main.subscribeDblClick(prm => { const lid = labAt(prm && prm.point); if (lid) bubFill(BUB_FILL === lid ? null : lid); });
// 이름표 위에서는 차트의 다른 두 번 클릭(그림 설정 · 보기 초기화)이 같이 일어나지 않게
mainEl.addEventListener('dblclick', e => { const r = mainEl.getBoundingClientRect(), pt = {x: e.clientX - r.left - (main.priceScale('left').width() || 0), y: e.clientY - r.top};
  if (labAt(pt)) e.bfLab = 1; }, true);
class AutoLayer {
  constructor() { this._req = null; const self = this;   // 겹침 순서: 박스 → 선 (캔들 아래) → 캔들 → 글자 (위)
    this._vb = {zOrder: () => 'bottom', renderer: () => ({draw: t => { self._bg(t); self._fg(t, true); }})};
    this._view = {zOrder: () => 'top', renderer: () => ({draw: t => self._fg(t, false)})}; }
  attached({requestUpdate}) { this._req = requestUpdate; } detached() {} updateAllViews() {} paneViews() { return [this._vb, this._view]; }
  update() { if (this._req) this._req(); }
  _bg(tg) { const R = AUTO; if (!R || !FULL) return;
    tg.useMediaCoordinateSpace(({context: ctx, mediaSize: sz}) => { const ts = main.timeScale(), X = i => lgX(ts, i), Y = p => candle.priceToCoordinate(p);
      if (R.chan) { const c = R.chan, xa = X(c.a), xb = X(c.b); if (xa != null && xb != null) {
        const pts = [[c.a, c.reg(c.a) + c.up], [c.b, c.reg(c.b) + c.up], [c.b, c.reg(c.b) + c.dn], [c.a, c.reg(c.a) + c.dn]].map(([i, p]) => [X(i), Y(p)]);
        if (pts.every(q => q[1] != null)) { ctx.fillStyle = aAlpha(c.c, 0.04); ctx.beginPath(); pts.forEach(([x, y], k) => k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.closePath(); ctx.fill(); } } }
      // 존 박스: 테두리 없는 옅은 채움 (OB 12% · FVG 8%) · 빗금은 뚫린 것만
      R.boxes.forEach(b => { const xa = X(b.a), xb0 = X(b.b), y1 = Y(b.hi), y2 = Y(b.lo); if (xa == null || xb0 == null || y1 == null || y2 == null) return;
        const xb = bxR(xa, xb0, b.b, b.mw, sz.width), x0 = Math.max(xa, -2); if (xb <= x0 || x0 > sz.width) return; const h = Math.max(2, y2 - y1);
        ctx.fillStyle = aAlpha(b.c, b.dead ? 0.06 : b.kind === 'fvg' ? 0.08 : 0.11); ctx.fillRect(x0, y1, xb - x0, h);
        if (b.dead) { ctx.fillStyle = aPat(ctx, aAlpha(b.c, 0.3)); ctx.fillRect(x0, y1, xb - x0, h); }
        ctx.strokeStyle = aAlpha(b.c, b.dead ? 0.4 : 0.6); ctx.lineWidth = 1; ctx.strokeRect(Math.round(x0) + .5, Math.round(y1) + .5, Math.round(xb - x0) - 1, Math.max(1, Math.round(h) - 1)); }); }); }
  _fg(tg, LN) { const R = AUTO; if (!R || !FULL) return;   // LN: 선만 (캔들 아래) · 아니면 글자 · 이름표만 (캔들 위)
    tg.useMediaCoordinateSpace(({context: ctx, mediaSize: sz}) => { const ts = main.timeScale(), X = i => lgX(ts, i), Y = p => candle.priceToCoordinate(p);
      const seg = (a, pa, b, pb, col, w, dash, ext) => { if (!LN) return; const x1 = X(a), x2 = ext ? sz.width : X(b), y1 = Y(pa), y2 = Y(pb); if ([x1, x2, y1, y2].some(v => v == null)) return;
        ctx.strokeStyle = col; ctx.lineWidth = w; ctx.setLineDash(dash || []); ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); ctx.setLineDash([]); };
      ctx.save(); const BL = [], vr = ts.getVisibleLogicalRange() || {from: 0}, vis = i => Math.min(N - 1, Math.max(i, Math.ceil(vr.from) + 2));
      if (R.chan) { const c = R.chan; seg(c.a, c.reg(c.a) + c.up, c.b, c.reg(c.b) + c.up, aAlpha(c.c, 0.9), 1); seg(c.a, c.reg(c.a) + c.dn, c.b, c.reg(c.b) + c.dn, aAlpha(c.c, 0.9), 1, [5, 4]);   // 채널: 실선 + 반대선 점선
        seg(c.a, c.reg(c.a), c.b, c.reg(c.b), aAlpha(c.c, 0.3), 1, [2, 4]);
      }   // 채널도 선만
      const fcol = r => (FIB_ALL.find(([lv]) => Math.abs(lv - r) < 1e-6) || [0, '#9AA0B4'])[1];
      if (LN && PREF.auto.fibBand !== false) { const core = R.fib.filter(q => !q.ext).slice().sort((a, b) => a.r - b.r);   // 레벨 사이 옅은 색 띠
        core.forEach((q, k) => { if (!k) return; const o = core[k - 1], xa = X(q.a), xb = X(q.b), y1 = Y(q.p), y2 = Y(o.p); if ([xa, xb, y1, y2].some(v => v == null)) return;
          ctx.fillStyle = aAlpha(fcol(q.r), 0.06); ctx.fillRect(Math.max(0, xa), Math.min(y1, y2), Math.min(sz.width, xb) - Math.max(0, xa), Math.abs(y2 - y1)); }); }
      if (LN && R.fibD) { const [ia, pa, ib, pb] = R.fibD, xa = X(ia), ya = Y(pa), xb = X(ib), yb = Y(pb);   // 저점~고점 얇은 점선
        if ([xa, ya, xb, yb].every(v => v != null)) { ctx.strokeStyle = 'rgba(154,160,180,.45)'; ctx.lineWidth = 1; ctx.setLineDash([4, 4]); ctx.beginPath(); ctx.moveTo(xa, ya); ctx.lineTo(xb, yb); ctx.stroke(); ctx.setLineDash([]); } }
      R.fib.forEach(q => { const xa = X(q.a), xb = X(q.b), y = Y(q.p); if (xa == null || xb == null || y == null || y < -20 || y > sz.height + 20) return;
        const col = fcol(q.r);
        if (LN) { ctx.strokeStyle = col; ctx.lineWidth = 1; ctx.setLineDash(q.ext ? [5, 4] : []); ctx.beginPath(); ctx.moveTo(Math.max(0, xa), Math.round(y) + .5); ctx.lineTo(Math.min(sz.width, xb), Math.round(y) + .5); ctx.stroke(); ctx.setLineDash([]); return; }
        // 말풍선 대신 선 왼쪽 끝 위에 작은 글자만 (상자 · 점 없음)
        ctx.font = '600 10.5px Pretendard, sans-serif'; ctx.textBaseline = 'bottom'; ctx.textAlign = 'left'; ctx.fillStyle = col; const lt = `${q.r} (${f(q.p)})`; ctx.fillText(lt, Math.max(2, Math.min(xa + 2, sz.width - ctx.measureText(lt).width - 4)), y - 2); ctx.textBaseline = 'alphabetic'; });
      R.lines.forEach(l => { ctx.globalAlpha = l.al || 1; seg(l.a, l.pa, l.b, l.pb, l.c, l.w, l.dash, l.ext); ctx.globalAlpha = 1; });
      if (!LN) boxLabels(ctx, sz, X, Y, R.boxes.filter(b => !/100% 채움/.test(b.txt)).map(b => ({a: b.a, b: b.b, mw: b.mw, lo: b.lo, hi: b.hi, c: b.c, s: b.txt})));   // 박스 이름: 안쪽 왼쪽 위
      // AI 패턴: 보라 선으로 점을 잇고 · 넥라인 · 목표는 점선 (진행 중 1개만 · 자세히 보기면 전부)
      (R.pats || []).slice(0, AFULL() ? 3 : 1).forEach(p => { const col = '#9C27B0', lab = '#CE93D8';
        if (LN && p.pts.length > 1) { ctx.strokeStyle = aAlpha(col, 0.95); ctx.lineWidth = 1.5; ctx.beginPath(); let st = false;
          p.pts.forEach(([i, v]) => { const x = X(i), y = Y(v); if (x == null || y == null) return; st ? ctx.lineTo(x, y) : ctx.moveTo(x, y); st = true; }); ctx.stroke();
          p.pts.forEach(([i, v]) => { const x = X(i), y = Y(v); if (x == null || y == null) return; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, 2.5, 0, 7); ctx.fill(); }); }
        p.lines.forEach(([a, pa, b, pb]) => seg(a, pa, b, pb, aAlpha(col, 0.8), 1, [6, 4]));
        const lp = p.pts.length ? p.pts[p.pts.length - 1] : p.at;
        if (p.tgt != null && LN) { const xa = X(lp[0]), xb = X(AEND()), y = Y(p.tgt);
          if (xa != null && xb != null && y != null) { ctx.strokeStyle = aAlpha(col, .55); ctx.lineWidth = 1; ctx.setLineDash([2, 4]); ctx.beginPath(); ctx.moveTo(xa, y); ctx.lineTo(xb, y); ctx.stroke(); ctx.setLineDash([]); } }
        if (LN) return;
        // 넥라인 · 목표 숫자는 선 위 작은 글자
        ctx.font = '600 10.5px Pretendard, sans-serif'; ctx.textBaseline = 'bottom';
        const ptg = {pts: p.pts.length ? p.pts : [p.at], neck: p.neck != null ? [p.nkA ?? lp[0], p.neck] : null, tgt: p.tgt};
        if (p.neck != null && p.nkA != null) { const x = X(p.nkA), y = Y(p.neck); if (x != null && y != null) { const t = `${p.nkNm} ${f(p.neck)}`, tx = Math.max(2, x + 2), w = ctx.measureText(t).width; ctx.fillStyle = lab; ctx.fillText(t, tx, y - 2); txReg(tx, y - 14, w, 12, t, '#9C27B0', ptg); } }
        if (p.tgt != null) { const xa = X(lp[0]), y = Y(p.tgt); if (xa != null && y != null) { const t = MOBILE ? `${p.dir < 0 ? '▼' : '▲'} 목표 ${f(p.tgt)}` : patTgt(p), w = ctx.measureText(t).width, tx = Math.max(2, Math.min(xa + 2, sz.width - w - 4)); ctx.fillStyle = aAlpha(lab, .85); ctx.fillText(t, tx, y - 2); txReg(tx, y - 14, w, 12, t, '#9C27B0', ptg); } }
        ctx.textBaseline = 'alphabetic';
        const txt = `AI ${p.nm} ${p.conf}% · ${p.done ? '완성' : '형성 중'}`;
        BL.push({txt, tip: [patCond(p), patTgt(p), '참고용' + (p.done ? '' : ' · 확정 전')].filter(Boolean).join(' · '), c: col, i: lp[0], p: lp[1], dir: p.dir < 0 || lp[1] >= C[N - 1] ? -1 : 1, imp: 1, key: 1, tg: ptg}); });
      if (LN) { ctx.restore(); return; }
      // 오른쪽 이름표 → 가격 칸 쪽 작은 가격 태그 (꼬리 없음)
      R.tags.forEach(t => BL.push({txt: t.txt, c: t.bg, fg: t.fg || '#fff', p: t.p, mode: 'r', tg: {hl: t.p}}));
      if (R.brk) BL.push({txt: R.brk.txt, c: R.brk.dir < 0 ? '#F23645' : '#089981', fg: '#fff', i: N - 1, p: R.brk.dir < 0 ? L[N - 1] : H[N - 1], dir: R.brk.dir < 0 ? 1 : -1});
      bubDraw(ctx, sz, X, Y, BL);
      ctx.restore(); }); }
}
const autoLayer = new AutoLayer(); candle.attachPrimitive(autoLayer);
let autoBtn = null;
function autoRefresh() { AUTO = null;
  if (PREF.auto.on || PREF.auto.pat) { try { AUTO = autoCalc(); } catch (e) { AUTO = null; } }
  autoLayer.update(); if (autoBtn) autoBtn.classList.toggle('on', !!PREF.auto.on); }
function autoSummary() { const R = AUTO; if (!R) return ''; const c = R.cnt, s = [];
  if (c.trend) s.push(`추세선 ${c.trend}`); if (c.sr) s.push(`지지·저항 ${c.sr}`); if (c.chan) s.push('채널'); if (c.fib) s.push('피보나치'); if (c.ob) s.push(`오더블록 ${c.ob}`); if (c.fvg) s.push(`FVG ${c.fvg}`);
  return s.join(' · '); }
function setAuto(on) { PREF.auto.on = !!on; savePref(); autoRefresh(); say2(on ? '실시간 자동 켬 — ' + (autoSummary() || '그릴 것을 찾지 못했어요') : '실시간 자동 끔'); }
function setPat(on) { PREF.auto.pat = !!on; savePref(); autoRefresh();
  if (on) { const ps = (AUTO && AUTO.pats) || []; say2(ps.length ? 'AI 차트패턴: ' + ps.map(p => `${p.nm} ${p.conf}%`).join(', ') : 'AI 차트패턴: 지금은 뚜렷한 패턴이 없어요'); } else say2('AI 차트패턴 끔'); }
// ⚙ 자동 분석 설정 창
const autom = document.getElementById('autom'), autoF = document.getElementById('autoF');
function renderAutoSet() {
  autoF.innerHTML = `<div class="aswitch"><div><b>실시간 자동</b><small>차트가 새 시세로 다시 그려질 때마다 새로 계산해요</small></div><button class="apill${PREF.auto.on ? ' on' : ''}" data-am="on">${PREF.auto.on ? '켜짐' : '꺼짐'}</button></div>
    <div class="aswitch"><div><b>자세히 보기</b><small>꺼짐(기본) = 추세선 · 가장 가까운 지지·저항 · 패턴 1개만 깔끔하게 · 켜면 아래 항목을 모두 그리고 이름표도 더 보여요</small></div><button class="apill${PREF.auto.full ? ' on' : ''}" data-am="full">${PREF.auto.full ? '켜짐' : '꺼짐'}</button></div>
    <div><div class="hint" style="padding:0 0 6px">그릴 것 고르기 (여러 개)</div><div class="apills">${AUTO_ITEMS.map(([k, n]) => `<button class="apill${PREF.auto[k] ? ' on' : ''}" data-am="${k}">${n}</button>`).join('')}<button class="apill${PREF.auto.fibBand !== false ? ' on' : ''}" data-am="fibBand">피보나치 색 띠</button></div></div>
    <div><div class="hint" style="padding:6px 0">이름표(말풍선) 보이기 · 가리키면 밝아져요</div><div class="apills">${[['dim', '흐리게 (기본)'], ['full', '진하게'], ['hide', '숨기기']].map(([v, n]) => `<button class="apill${bubMode() === v ? ' on' : ''}" data-am="lbl:${v}">${n}</button>`).join('')}</div></div>
    <div class="aswitch"><div><b>AI 차트패턴</b><small>쌍바닥·쌍봉 · 헤드앤숄더 · 삼각수렴 · 쐐기 · 깃발을 계산으로 찾아요 (유료 AI 없음)</small></div><button class="apill${PREF.auto.pat ? ' on' : ''}" data-am="pat">${PREF.auto.pat ? '켜짐' : '꺼짐'}</button></div>
    <div class="hint" style="padding:0">이름표 뜻: <b>지지 N회</b> = 그 가격에서 N번 받쳐 줌 · <b>이탈</b> = 지지선 아래로 내려감 · <b>돌파</b> = 저항선 위로 올라감 · <b>OB</b> = 큰 움직임이 시작된 봉(오더블록) · <b>FVG N% 채움</b> = 급하게 움직여 생긴 빈틈을 얼마나 메웠는지 · 공부·참고용이에요.</div>`; }
function openAutoSet() { renderAutoSet(); autom.classList.add('show'); }
autoF.addEventListener('click', e => { const b = e.target.closest('[data-am]'); if (!b) return; const k = b.dataset.am;
  if (k.startsWith('lbl:')) { PREF.bubMode = k.slice(4); savePref(); BUB_HL = null; try { autoLayer.update(); } catch (x) {} try { proLayer.update(); } catch (x) {} try { redraw(); } catch (x) {} bubHL.update(); }
  else if (k === 'on') setAuto(!PREF.auto.on); else if (k === 'pat') setPat(!PREF.auto.pat);
  else { PREF.auto[k] = !PREF.auto[k]; if (PREF.auto[k] && !PREF.auto.on) PREF.auto.on = true; savePref(); autoRefresh(); }
  renderAutoSet(); try { if (dlg.classList.contains('show')) { renderItems(); renderCats(); } } catch (err) {} });
autom.addEventListener('click', e => { if (e.target === autom) autom.classList.remove('show'); });
autom.querySelector('[data-close]').onclick = () => autom.classList.remove('show');

// ================= AI 차트 해설 — 앱 안 계산 결과로 쉬운 문장을 만든다 (외부 AI · 인터넷 요청 없음) =================
Object.assign(ICON, {ai: '<path d="M12 2.5l2.2 6.3 6.3 2.2-6.3 2.2L12 19.5l-2.2-6.3L3.5 11l6.3-2.2z" fill="currentColor" stroke="none"/><path d="M19 15.5l.9 2.6 2.6.9-2.6.9-.9 2.6-.9-2.6-2.6-.9 2.6-.9z" fill="currentColor" stroke="none"/>'});
// 패턴 문장: 방향이 드러나게 ("하락 시 예상 목표" · "넥라인 아래로 마감하면 유효")
const patTgt = p => p.tgt == null ? '' : `${p.dir < 0 ? '하락 시' : '상승 시'} 예상 목표 ${f(p.tgt)}`;
const patCond = p => p.neck == null ? '' : p.done ? `${p.nkNm} ${f(p.neck)} ${p.dir < 0 ? '아래로 내려가 유효해졌어요' : '위로 올라가 유효해졌어요'}` : `${p.nkNm} ${f(p.neck)} ${p.dir < 0 ? '아래로' : '위로'} 마감하면 유효`;
const PAT_MEAN = {
  '쌍바닥': '비슷한 높이의 바닥을 두 번 찍은 모양이에요. 가운데 봉우리(목선)를 위로 넘으면 오름으로 바뀌는 신호로 많이 봐요.',
  '쌍봉': '비슷한 높이의 꼭대기를 두 번 찍은 모양이에요. 가운데 골짜기(목선) 아래로 내려가면 내림으로 바뀌는 신호로 많이 봐요.',
  '헤드앤숄더': '가운데가 가장 높은 봉우리 세 개(머리와 양 어깨) 모양이에요. 아래 목선을 깨면 내림 신호로 봐요.',
  '역헤드앤숄더': '가운데가 가장 깊은 골짜기 세 개 모양이에요. 위 목선을 넘으면 오름 신호로 봐요.',
  '상승 삼각형': '위는 평평하고 아래가 점점 올라오는 모양이에요. 위쪽 선을 뚫고 오르는 경우가 많아요.',
  '하락 삼각형': '아래는 평평하고 위가 점점 내려오는 모양이에요. 아래쪽 선을 깨고 내리는 경우가 많아요.',
  '대칭 삼각수렴': '위아래 폭이 점점 좁아지는 모양이에요. 곧 한쪽으로 크게 움직일 수 있지만 방향은 아직 몰라요.',
  '상승 쐐기': '올라가면서 폭이 좁아지는 모양이에요. 힘이 빠져 아래로 꺾이는 경우가 많아요.',
  '하락 쐐기': '내려가면서 폭이 좁아지는 모양이에요. 파는 힘이 줄어 위로 꺾이는 경우가 많아요.',
  '상승 깃발': '빠르게 오른 뒤 잠깐 쉬어 가는 모양이에요. 쉬는 구간 위로 나가면 오름이 이어지는 경우가 많아요.',
  '하락 깃발': '빠르게 내린 뒤 잠깐 쉬어 가는 모양이에요. 쉬는 구간 아래로 나가면 내림이 이어지는 경우가 많아요.'};
const pc = (a, b) => (a / b - 1) * 100;
const pcs = v => `${v > 0 ? '+' : ''}${v.toFixed(1)}%`;
function aiExplain() {
  const R = autoCalc(true), I = R.info, px = C[N - 1], A = aNow();
  const e20 = ema(C, 20)[N - 1], e60 = ema(C, 60)[N - 1], r14 = (() => { try { return rsi(14)[N - 1]; } catch (e) { return null; } })();
  const M = Math.min(N - 1, 60); let sx = 0, sy = 0, sxx = 0, sxy = 0;
  for (let i = N - M; i < N; i++) { const x = i - (N - M); sx += x; sy += C[i]; sxx += x * x; sxy += x * C[i]; }
  const tot = ((M * sxy - sx * sy) / ((M * sxx - sx * sx) || 1)) * M / Math.abs(px || 1) * 100;
  const big = tot > 4 && px > (e60 || px) * 0.98 ? 1 : tot < -4 && px < (e60 || px) * 1.02 ? -1 : 0;
  const sh = N > 6 ? pc(px, C[N - 6]) : 0, shUp = sh > 0.5, shDn = sh < -0.5;
  const unit = D.intraday ? '봉' : D.tf === '주' ? '주' : D.tf === '월' ? '달' : '일';
  const sup = I.levels.filter(l => l.p < px).sort((a, b) => b.p - a.p)[0], res = I.levels.filter(l => l.p >= px).sort((a, b) => a.p - b.p)[0];
  const near = l => l && Math.abs(pc(px, l.p)) < Math.max(2, A / px * 100 * 1.2);
  // 한 줄 요약
  let zone = big > 0 ? (shDn ? '오름 흐름 속 쉬어 가는(눌림) 구간' : '오름 흐름이 이어지는 구간') : big < 0 ? (shUp ? '내림 흐름 속 반등을 시도하는 구간' : '내림 흐름이 이어지는 구간') : '옆으로 오가는(박스) 구간';
  if (R.brk && R.brk.dir < 0) zone = '받쳐 주던 가격을 아래로 뚫은(이탈) 구간'; else if (R.brk && R.brk.dir > 0) zone = '눌러 주던 가격을 위로 뚫은(돌파) 구간';
  const where = near(sup) ? '아래 받침(지지) 가격 바로 위에 있어요.' : near(res) ? '위 천장(저항) 가격 바로 아래에 있어요.' : sup && res ? '받침과 천장 사이 가운데쯤에 있어요.' : '';
  const trendTxt = big > 0 ? ['오름', 'aiup', '↗'] : big < 0 ? ['내림', 'aidn', '↘'] : ['옆으로', 'aisd', '→'];
  const maTxt = e20 && e60 ? (px > e20 && px > e60 ? '20·60' + unit + ' 평균선보다 위에 있어요 (힘이 센 편).' : px < e20 && px < e60 ? '20·60' + unit + ' 평균선보다 아래에 있어요 (힘이 약한 편).' : '20' + unit + '·60' + unit + ' 평균선 사이에 있어요.') : '';
  let h = `<div class="aisum"><small>한 줄 요약</small><b>지금은 ${zone}이에요</b><span>${where}</span></div>`;
  h += `<div class="aic"><h4>추세 <i>가격이 가는 방향</i></h4><div class="big ${trendTxt[1]}">${trendTxt[2]} ${trendTxt[0]}</div>
    <p>최근 ${M}${unit} 동안 ${pcs(pc(px, C[N - 1 - M]))}, 최근 5${unit} 동안 ${pcs(sh)} 움직였어요. ${maTxt}</p></div>`;
  const lvRow = (l, kind) => l ? `<div class="row"><span>${kind === 'S' ? '아래 받침 (지지)' : '위 천장 (저항)'} <small style="color:#7C8294">· ${l.n}번 닿음</small></span><span><b>${f(l.p)}</b> <em class="${kind === 'S' ? 'aidn' : 'aiup'}">${pcs(pc(l.p, px))}</em></span></div>` : '';
  h += `<div class="aic"><h4>지지 · 저항 <i>가격이 자주 멈춘 곳</i></h4>${lvRow(res, 'R')}${lvRow(sup, 'S')}${!sup && !res ? '<p>뚜렷하게 여러 번 멈춘 가격이 아직 없어요.</p>' : ''}
    ${R.brk ? `<p><b class="${R.brk.dir < 0 ? 'aidn' : 'aiup'}">${R.brk.dir < 0 ? '이탈' : '돌파'}</b> — 최근 ${R.brk.dir < 0 ? '받침 가격 아래로 내려갔어요' : '천장 가격 위로 올라갔어요'} (${R.brk.txt.split(' ')[1]}).</p>` : ''}</div>`;
  const ps = R.pats || [];
  h += `<div class="aic"><h4>차트 모양 (패턴) <i>과거에 자주 나온 모양</i></h4>` + (ps.length ? ps.map(p => `<div class="big ${p.dir > 0 ? 'aiup' : p.dir < 0 ? 'aidn' : 'aisd'}">${p.nm} <small style="font-size:13px;color:#8C92A6;font-weight:700">· 닮은 정도 ${p.conf}% · ${p.done ? '완성' : '아직 만드는 중'} · 참고용${p.done ? '' : ' · 확정 전'}</small></div><p>${PAT_MEAN[p.nm] || ''}</p>${p.neck != null || p.tgt != null ? `<p style="font-size:13.5px">${[patCond(p), patTgt(p)].filter(Boolean).join(' · ')}</p>` : ''}`).join('')
    : '<p>지금은 뚜렷한 모양이 보이지 않아요.</p>') + `</div>`;
  const ob = I.obs.filter(o => !o.broken).sort((a, b) => Math.abs((a.lo + a.hi) / 2 - px) - Math.abs((b.lo + b.hi) / 2 - px))[0];
  const fv = (I.fvgs || []).slice().sort((a, b) => Math.abs((a.lo + a.hi) / 2 - px) - Math.abs((b.lo + b.hi) / 2 - px))[0];
  h += `<div class="aic"><h4>눈여겨볼 가격대</h4>` +
    (ob ? `<div class="row"><span>오더블록 <small style="color:#7C8294">· 큰 움직임이 시작된 가격대</small></span><span><b>${f(ob.lo)}~${f(ob.hi)}</b> <em class="${ob.bull ? 'aidn' : 'aiup'}">${ob.bull ? '아래' : '위'}</em></span></div>` : '') +
    (fv ? `<div class="row"><span>FVG <small style="color:#7C8294">· 가격이 급하게 건너뛴 빈 구간</small></span><span><b>${f(fv.lo)}~${f(fv.hi)}</b> <em class="aisd">${Math.round(fv.fill * 100)}% 메움</em></span></div>` : '') +
    (!ob && !fv ? '<p>가까운 오더블록·빈 구간이 없어요.</p>' : '<p style="color:#9AA0B4;font-size:13px">이런 가격대는 가격이 다시 와서 멈추거나 빈 곳을 메우는 경우가 많아요.</p>') + `</div>`;
  const warn = [], ap = A / Math.abs(px || 1) * 100;
  if (ap >= 4) warn.push(`하루(한 봉) 평균 움직임이 ${ap.toFixed(1)}%로 커요. 생각보다 크게 흔들릴 수 있어요.`);
  if (r14 != null && r14 >= 70) warn.push(`RSI ${r14.toFixed(0)} — 짧은 기간에 많이 올라 과열된 편이에요.`);
  if (r14 != null && r14 <= 30) warn.push(`RSI ${r14.toFixed(0)} — 짧은 기간에 많이 내려 지나치게 눌린 편이에요.`);
  if (R.brk && R.brk.dir < 0) warn.push('받침 가격을 뚫고 내려가면 다음 받침까지 더 내려가는 경우가 있어요.');
  if (ps.some(p => !p.done)) warn.push('차트 모양은 아직 만드는 중이라 바뀔 수 있어요.');
  if (N < 120) warn.push('데이터가 짧아 분석이 덜 정확할 수 있어요.');
  warn.push('과거 모양으로 계산한 참고용 해설이에요. 사거나 팔라는 추천이 아니에요.');
  h += `<div class="aic"><h4>주의할 점</h4><ul>${warn.map(w => `<li>${w}</li>`).join('')}</ul></div>`;
  const drawn = PREF.auto.on && PREF.auto.pat;
  h += `<button class="aigo${drawn ? ' off' : ''}" data-ai="draw">${drawn ? '차트에서 선 지우기' : '이 내용을 차트에 그리기'}</button>
    <div class="ainote">앱 안에서 차트 숫자로 계산했어요 (외부 AI · 인터넷 사용 없음) · ${D.name || SYM} · ${D.tf}${D.tf.length === 1 ? '봉' : ''}</div>`;
  return h;
}
const aim = document.getElementById('aim'), aiB = document.getElementById('aiB');
function showAiSheet() { try { aiB.innerHTML = aiExplain(); } catch (e) { aiB.innerHTML = '<div class="aic"><p>해설을 만들지 못했어요. 데이터가 너무 짧을 수 있어요.</p></div>'; } aiB.scrollTop = 0; aim.classList.add('show'); }
aiB.addEventListener('click', e => { const b = e.target.closest('[data-ai]'); if (!b) return;
  const on = !(PREF.auto.on && PREF.auto.pat); PREF.auto.on = on; PREF.auto.pat = on; savePref(); autoRefresh();
  if (on) { aim.classList.remove('show'); say2('AI 해설 내용을 차트에 그렸어요'); } else { say2('차트의 자동 선을 지웠어요'); showAiSheet(); } });
aim.addEventListener('click', e => { if (e.target === aim) aim.classList.remove('show'); });
aim.querySelector('[data-close]').onclick = () => aim.classList.remove('show');
// 위쪽 버튼: [자동 ⚙] — 누르면 켜고 끔, ⚙ 는 설정
{ const b = tb('auto', '자동', '실시간 자동 — 추세선 · 지지/저항 · 채널 · 피보나치 · 오더블록 · FVG 를 한 번에 (⚙ 설정)', () => setAuto(!PREF.auto.on));
  const g = document.createElement('i'); g.className = 'gear'; g.title = '자동 분석 설정'; g.innerHTML = svg('gear', 15);
  g.addEventListener('click', e => { e.stopPropagation(); e.preventDefault(); openAutoSet(); }); b.appendChild(g); autoBtn = b;
  const bell = [...bar0.querySelectorAll('.tb')].find(x => (x.title || '').startsWith('가격 알림')); if (bell) bell.after(b);
  const ab = tb('ai', 'AI', 'AI 차트 해설 — 지금 차트를 쉬운 말로 풀어 줘요', () => showAiSheet()); ab.classList.add('aib0');
  (bell || b).before(ab); }
"""

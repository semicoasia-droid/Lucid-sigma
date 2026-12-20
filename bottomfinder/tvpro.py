"""차트 지표 추가분 — 트레이딩뷰 기본 지표 중 빠진 것 + 이 앱만의 '프리미엄' 분석 도구.

모두 이 기기 브라우저에서 차트 숫자로 계산한다 (외부 AI · 유료 API · 키 없음).
켠 지표만 계산하고(그림은 값이 바뀔 때만 다시 계산), 사거나 팔라는 추천이 아닌 참고 표시다.
지표 창의 묶음(이동평균 · 밴드/채널 · 추세 · 모멘텀 · 거래량 · 변동성)도 여기서 정한다.
"""

PRO_JS = r"""
// ================= 지표 추가분 (트레이딩뷰 기본 지표 보충 + 이 앱의 프리미엄 분석 도구) =================
const prA = n => { try { return atr(n); } catch (e) { return new Array(N).fill(null); } };
const prLast = a => { for (let i = a.length - 1; i >= 0; i--) if (a[i] != null && isFinite(a[i])) return a[i]; return null; };
function prSw(k, from) { const hs = [], ls = [];   // 꼭짓점: 좌우 k봉 안에서 가장 높음/낮음
  for (let i = Math.max(k, from || 0); i < N - k; i++) { let isH = true, isL = true;
    for (let j = i - k; j <= i + k && (isH || isL); j++) { if (j === i) continue; if (H[j] > H[i]) isH = false; if (L[j] < L[i]) isL = false; }
    if (isH) hs.push(i); if (isL) ls.push(i); }
  return {hs, ls}; }
const prDay = t => Math.floor(t / 86400), prWeek = t => Math.floor((t / 86400 + 3) / 7), prMon = t => { const d = new Date(t * 1000); return d.getUTCFullYear() * 12 + d.getUTCMonth(); };
const prPerKey = () => D.intraday ? prDay : D.tf === '일' ? prWeek : D.tf === '주' ? prMon : (t => new Date(t * 1000).getUTCFullYear());
function prPivots(kind) {   // 분봉: 전날 · 일봉: 전달 · 주/월봉: 전해 고·저·종으로 P · R1~3 · S1~3
  const key = i => { const d = new Date(D.t[i] * 1000); return D.intraday ? prDay(D.t[i]) : D.tf === '일' ? d.getUTCFullYear() * 12 + d.getUTCMonth() : d.getUTCFullYear(); };
  const out = [0, 1, 2, 3, 4, 5, 6].map(() => new Array(N).fill(null)); let ch = -Infinity, cl = Infinity, cur = null, lv = null;
  for (let i = 0; i < N; i++) { const k = key(i);
    if (k !== cur) { if (cur != null) { const ph = ch, pl = cl, pc = C[i - 1], R = ph - pl;
        if (kind === 'fib') { const P = (ph + pl + pc) / 3; lv = [P, P + .382 * R, P + .618 * R, P + R, P - .382 * R, P - .618 * R, P - R]; }
        else if (kind === 'cam') { const P = (ph + pl + pc) / 3; lv = [P, pc + R * 1.1 / 12, pc + R * 1.1 / 6, pc + R * 1.1 / 4, pc - R * 1.1 / 12, pc - R * 1.1 / 6, pc - R * 1.1 / 4]; }
        else { const P = kind === 'wood' ? (ph + pl + 2 * pc) / 4 : (ph + pl + pc) / 3; lv = [P, 2 * P - pl, P + R, ph + 2 * (P - pl), 2 * P - ph, P - R, pl - 2 * (ph - P)]; } }
      cur = k; ch = H[i]; cl = L[i]; if (lv) continue; }
    ch = Math.max(ch, H[i]); cl = Math.min(cl, L[i]); if (lv) lv.forEach((v, j) => out[j][i] = v); }
  return out.map(v => ({v})); }
function prPrevHL() { const key = prPerKey(), ph = new Array(N).fill(null), pl = new Array(N).fill(null); let cur = null, ch = 0, cl = 0, h0 = null, l0 = null;
  for (let i = 0; i < N; i++) { const k = key(D.t[i]); if (k !== cur) { if (cur != null) { h0 = ch; l0 = cl; } cur = k; ch = H[i]; cl = L[i]; if (h0 != null) continue; }
    ch = Math.max(ch, H[i]); cl = Math.min(cl, L[i]); if (h0 != null) { ph[i] = h0; pl[i] = l0; } }
  return [{v: ph}, {v: pl}]; }
function prTrail(n, m, src) {   // ATR 따라가는 손절선 (오르는 중 = 아래 선 · 내리는 중 = 위 선)
  const a = prA(n), up = new Array(N).fill(null), dn = new Array(N).fill(null); let dir = 1, st = null;
  const hi = src === 'hl' ? hh(H, n) : null, lo = src === 'hl' ? ll(L, n) : null;
  for (let i = 0; i < N; i++) { if (a[i] == null) continue;
    const bl = (hi ? hi[i] : C[i]) - m * a[i], bs = (lo ? lo[i] : C[i]) + m * a[i];
    if (st == null) { st = bl; dir = 1; }
    if (dir === 1) { st = Math.max(st, bl); if (C[i] < st) { dir = -1; st = bs; } } else { st = Math.min(st, bs); if (C[i] > st) { dir = 1; st = bl; } }
    if (dir === 1) up[i] = st; else dn[i] = st; }
  return [up, dn]; }
// 신호 합의 점수 (-6 ~ +6): 이평 배열 · MACD · RSI · 슈퍼트렌드 · 200일선 · ADX 방향
let PR_SC = null;
function prScore() { const key = N + ':' + C[N - 1]; if (PR_SC && PR_SC.k === key) return PR_SC.v;
  const e1 = ema(C, 20), e2 = ema(C, 50), s200 = sma(C, Math.min(200, Math.max(20, N - 1))), r = rsiA(C, 14), m1 = ema(C, 12), m2 = ema(C, 26);
  const md = m1.map((x, i) => x == null || m2[i] == null ? null : x - m2[i]), sg = ema(md.map(x => x ?? 0), 9);
  const [stu] = supertrend(10, 3), [ad, pdi, mdi] = adx(14);
  const v = C.map((c, i) => { if (e2[i] == null || r[i] == null) return null; let s = 0;
    s += e1[i] > e2[i] ? 1 : -1; s += md[i] != null && md[i] - sg[i] > 0 ? 1 : -1; s += r[i] > 50 ? 1 : -1;
    s += stu[i] != null ? 1 : -1; if (s200[i] != null) s += c > s200[i] ? 1 : -1;
    if (ad[i] != null && ad[i] > 20) s += pdi[i] > mdi[i] ? 1 : -1; return s; });
  PR_SC = {k: key, v}; return v; }
function prSignals(th) { const s = prScore(), ev = [];
  for (let i = 1; i < N; i++) { if (s[i] == null || s[i - 1] == null) continue;
    if (s[i] >= th && s[i - 1] < th) ev.push({i, dir: 1, s: s[i]}); else if (s[i] <= -th && s[i - 1] > -th) ev.push({i, dir: -1, s: s[i]}); }
  return ev; }
const prMax = () => MOBILE ? 5 : 9;
const prCol = (inst, j, d) => { try { return colOf(inst, j); } catch (e) { return d; } };

Object.assign(IND, {
  // ---- 트레이딩뷰 기본 지표 중 빠졌던 것 ----
  avwap: {nm: '앵커드 VWAP', al: 'anchored vwap 앵커 vwap 거래량 가중 평균', cat: 'trend', ov: 1, ps: [['k', '시작 (몇 봉 전부터)', 100]], cs: ['#E040FB'], w: 2,
    desc: '정한 봉부터 산 사람들의 평균 단가 — 가격이 위면 그때 산 사람들이 이익', sd: '그때부터 평균 단가',
    calc: p => { const s = Math.max(0, N - Math.max(2, Math.round(p.k))), o = new Array(N).fill(null); let a = 0, b = 0;
      for (let i = s; i < N; i++) { const tp = (H[i] + L[i] + C[i]) / 3, v = V[i] || 1; a += tp * v; b += v; o[i] = a / b; } return [{v: o}]; }, lab: p => `앵커드 VWAP ${p.k}봉`},
  pivfib: {nm: '피봇 포인트 (피보나치)', al: 'pivot fibonacci 피봇 피보나치', cat: 'trend', ov: 1, ps: [], w: 1, cs: ['#FFD54F', '#FF5252', '#FF7B7B', '#FFA5A5', '#00E676', '#5CF0A0', '#9DF5C6'],
    desc: '전 구간 고·저 폭에 0.382 · 0.618 · 1 을 곱한 지지·저항', sd: '피보나치 지지·저항', calc: () => prPivots('fib'), lab: () => 'Pivots Fib'},
  pivcam: {nm: '피봇 포인트 (카마릴라)', al: 'pivot camarilla 카마릴라 피봇', cat: 'trend', ov: 1, ps: [], w: 1, cs: ['#FFD54F', '#FF5252', '#FF7B7B', '#FFA5A5', '#00E676', '#5CF0A0', '#9DF5C6'],
    desc: '전 종가 가까이에 촘촘한 지지·저항 — 단타에서 많이 봐요', sd: '단타용 촘촘한 레벨', calc: () => prPivots('cam'), lab: () => 'Pivots Camarilla'},
  pivwood: {nm: '피봇 포인트 (우디)', al: 'pivot woodie 우디 피봇', cat: 'trend', ov: 1, ps: [], w: 1, cs: ['#FFD54F', '#FF5252', '#FF7B7B', '#FFA5A5', '#00E676', '#5CF0A0', '#9DF5C6'],
    desc: '종가에 무게를 더 둔 피봇', sd: '종가 중심 피봇', calc: () => prPivots('wood'), lab: () => 'Pivots Woodie'},
  pdhl: {nm: '이전 고가·저가 (전일·전주)', al: 'previous day week high low pdh pdl 전일 고가 저가 전주', cat: 'trend', ov: 1, ps: [], cs: ['#FF8A65', '#4FC3F7'], w: 1,
    desc: '분봉은 전날 · 일봉은 전주 · 주봉은 전달의 고가와 저가', sd: '전날·전주 고가/저가', calc: () => prPrevHL(), lab: () => D.intraday ? '전일 고·저' : D.tf === '일' ? '전주 고·저' : '전 구간 고·저'},
  atrb: {nm: 'ATR 밴드', al: 'atr bands 변동폭 밴드', cat: 'band', ov: 1, ps: [['n', 'ATR 기간', 14], ['m', '배수', 2]], cs: ['#80DEEA', '#80DEEA'],
    desc: '종가 ± ATR × 배수 — 하루 보통 움직임 밖이면 크게 움직인 것', sd: '평소 움직임 범위',
    calc: p => { const a = prA(p.n); return [{v: C.map((c, i) => a[i] == null ? null : c + p.m * a[i])}, {v: C.map((c, i) => a[i] == null ? null : c - p.m * a[i])}]; }, lab: p => `ATR 밴드 ${p.n} ${p.m}`},
  vstop: {nm: '변동성 스톱 (Volatility Stop)', al: 'volatility stop vstop 변동성 스톱 트레일링', cat: 'trend', ov: 1, ps: [['n', 'ATR 기간', 20], ['m', '배수', 2]], cs: ['#00E676', '#FF5252'], dots: 1,
    desc: '종가에서 ATR 만큼 떨어져 따라오는 점 — 뚫리면 방향이 바뀐 것', sd: '따라오는 손절 점',
    calc: p => { const [u, d] = prTrail(p.n, p.m, 'c'); return [{v: u}, {v: d}]; }, lab: p => `VStop ${p.n} ${p.m}`},
  pvo: {nm: '거래량 오실레이터 (PVO)', al: 'pvo percentage volume oscillator 거래량', cat: 'vol', ps: [['a', '짧은', 12], ['b', '긴', 26], ['s', '신호', 9]], cs: ['#26C6DA', '#FF9800'], lv: () => [0],
    desc: '짧은·긴 거래량 평균 차이(%) — 0 위면 거래가 늘어나는 중', sd: '거래량 늘어나는지',
    calc: p => { const a = ema(V, p.a), b = ema(V, p.b), o = a.map((x, i) => x == null || !b[i] ? null : (x - b[i]) / b[i] * 100), s = ema(o.map(x => x ?? 0), p.s);
      return [{v: o}, {v: s}, {h: o.map((x, i) => x == null ? null : x - s[i])}]; }, lab: p => `PVO ${p.a} ${p.b} ${p.s}`},
  nvipvi: {nm: 'NVI · PVI (거래량 지수)', al: 'nvi pvi negative positive volume index 거래량 지수', cat: 'vol', ps: [['s', '평균 기간', 255]], cs: ['#4FC3F7', '#FF8A65', '#7C8294'],
    desc: 'NVI = 거래가 줄 때의 흐름(큰손) · PVI = 거래가 늘 때의 흐름(개인)', sd: '큰손·개인 흐름',
    calc: p => { const nv = [1000], pv = [1000]; for (let i = 1; i < N; i++) { const r = C[i - 1] ? C[i] / C[i - 1] : 1;
        nv.push((V[i] || 0) < (V[i - 1] || 0) ? nv[i - 1] * r : nv[i - 1]); pv.push((V[i] || 0) > (V[i - 1] || 0) ? pv[i - 1] * r : pv[i - 1]); }
      return [{v: nv}, {v: pv}, {v: ema(nv, Math.min(p.s, N - 1))}]; }, lab: p => `NVI·PVI ${p.s}`},
  cvol: {nm: '차이킨 변동성', al: 'chaikin volatility 차이킨 변동성', cat: 'vol', ps: [['n', '평균', 10], ['r', '비교 봉', 10]], cs: ['#FFB74D'], lv: () => [0],
    desc: '고가−저가 폭이 얼마나 넓어졌나(%) — 크게 오르면 흔들림이 커진 것', sd: '흔들림이 커지는지',
    calc: p => { const e = ema(H.map((h, i) => h - L[i]), p.n); return [{v: e.map((x, i) => x == null || i < p.r || !e[i - p.r] ? null : (x - e[i - p.r]) / e[i - p.r] * 100)}]; }, lab: p => `Chaikin Vol ${p.n}`},
  ulcer: {nm: '얼서 지수 (하락 고통)', al: 'ulcer index 얼서 하락 고통', cat: 'vol', ps: [['n', '기간', 14]], cs: ['#EF5350'],
    desc: '최근 고점에서 얼마나 깊고 오래 빠졌나 — 높을수록 버티기 힘든 구간', sd: '빠진 깊이·기간',
    calc: p => { const mx = hh(C, p.n), dd = C.map((c, i) => mx[i] ? (c - mx[i]) / mx[i] * 100 : null);
      return [{v: dd.map((_, i) => { if (i < p.n * 2 - 2 || dd[i] == null) return null; let s = 0; for (let j = i - p.n + 1; j <= i; j++) s += (dd[j] || 0) ** 2; return Math.sqrt(s / p.n); })}]; }, lab: p => `Ulcer ${p.n}`},
  lrslope: {nm: '선형 회귀 기울기', al: 'linear regression slope 기울기 회귀', cat: 'osc', ps: [['n', '기간', 20]], cs: ['#9575CD'], lv: () => [0],
    desc: '최근 n봉 직선의 기울기(봉당 %) — 0 위면 오르는 쪽으로 기운 것', sd: '오르는 쪽으로 기울었나',
    calc: p => { const n = p.n; return [{v: C.map((_, i) => { if (i < n - 1) return null; let sx = 0, sy = 0, sxx = 0, sxy = 0;
      for (let j = 0; j < n; j++) { const y = C[i - n + 1 + j]; sx += j; sy += y; sxx += j * j; sxy += j * y; }
      const b = (n * sxy - sx * sy) / (n * sxx - sx * sx || 1); return C[i] ? b / C[i] * 100 : null; })}]; }, lab: p => `LR 기울기 ${p.n}`},
  rvol: {nm: '상대 거래량 (RVOL)', al: 'relative volume rvol 상대 거래량 거래량 배수', cat: 'vol', ps: [['n', '평균 기간', 20]], cs: ['#FFD54F'], lv: () => [1, 2],
    desc: '오늘 거래량 ÷ 평소 거래량 — 2 이상이면 평소의 두 배', sd: '평소 대비 거래량',
    calc: p => { const a = sma(V, p.n); return [{h: V.map((v, i) => a[i] ? (v || 0) / a[i] : null)}]; }, lab: p => `RVOL ${p.n}`},

  // ---- ★ 프리미엄 분석 도구 (이 앱 방식으로 새로 만든 것 · 참고용 표시) ----
  sig: {nm: '신호 합의 화살표', pro: 1, al: 'buy sell signal arrow consensus 매수 매도 신호 화살표 합의 강도', cat: 'trend', ov: 1, ps: [['th', '합의 기준 (6개 중)', 4]], cs: ['#00E676', '#FF5252'],
    desc: '이평 · MACD · RSI · 슈퍼트렌드 · 200일선 · ADX 6가지가 한쪽으로 모이면 화살표 (숫자 = 몇 개가 같은 방향)', sd: '6가지 지표가 같은 방향',
    calc: () => [], lab: p => `신호 합의 ${p.th}/6`,
    draw: (p, inst) => { const ev = prSignals(Math.max(2, Math.min(6, Math.round(p.th)))).filter(e => e.i > N - 260).slice(-prMax() * 2), fg = [];
      ev.forEach(e => fg.push({pill: {i: e.i, p: e.dir > 0 ? L[e.i] : H[e.i], dy: e.dir > 0 ? 16 : -16, txt: `${e.dir > 0 ? '▲ 상승' : '▼ 하락'} 합의 ${Math.abs(e.s)}/6`,
        c: e.dir > 0 ? prCol(inst, 0, '#00E676') : prCol(inst, 1, '#FF5252'), fg: '#0E1117', al: 'c', small: 1}}));
      return {fg}; }},
  tgt: {nm: '목표가 · 손절가 자동 (ATR)', pro: 1, al: 'target stop loss take profit atr 목표가 손절가 익절 tp sl', cat: 'trend', ov: 1, ps: [['m', '손절 거리 (ATR 배수)', 1.5], ['th', '신호 합의 기준', 4]], cs: ['#00E676', '#FF5252', '#90A4AE'],
    desc: '가장 최근 합의 신호 자리에서 손절(ATR × 배수)과 목표 1R · 2R · 3R 을 그어 줘요', sd: '최근 신호의 목표·손절',
    calc: () => [], lab: p => `목표·손절 ATR×${p.m}`,
    draw: (p, inst) => { const ev = prSignals(Math.max(2, Math.min(6, Math.round(p.th)))), e = ev[ev.length - 1], fg = [], E = N - 1 + (MOBILE ? 6 : 14);
      if (!e || e.i < N - 150) return {fg: [{note: '최근 150봉 안에 합의 신호가 없어요'}]};
      const a = prA(14)[e.i] || Math.abs(C[e.i]) * .02, en = C[e.i], r = p.m * a, d = e.dir, up = prCol(inst, 0, '#00E676'), dn = prCol(inst, 1, '#FF5252');
      const add = (pr, txt, c, dash) => { fg.push({seg: [e.i, pr, E, pr], c, w: 1.3, dash}); fg.push({tag: {p: pr, txt: `${txt} ${f(pr)}`, c}}); };
      add(en, '진입', prCol(inst, 2, '#90A4AE'), [2, 3]); add(en - d * r, '손절', dn, [6, 4]);
      [1, 2, 3].forEach(k => add(en + d * r * k, `목표 ${k}R`, up, [4, 4]));
      fg.push({pill: {i: e.i, p: d > 0 ? L[e.i] : H[e.i], dy: d > 0 ? 16 : -16, txt: d > 0 ? '▲ 기준 신호' : '▼ 기준 신호', c: d > 0 ? up : dn, fg: '#0E1117', al: 'c', small: 1}});
      return {fg}; }},
  smc: {nm: '시장 구조 (BOS · CHoCH)', pro: 1, al: 'smc smart money structure bos choch hh hl lh ll 스마트머니 구조 돌파 전환', cat: 'trend', ov: 1, ps: [['k', '꼭짓점 강도 (좌우 봉)', 5]], cs: ['#00E676', '#FF5252'],
    desc: '꼭짓점에 HH·HL·LH·LL 표시 + 구조 돌파(BOS: 같은 방향 이어짐) · 전환(CHoCH: 방향이 바뀜)', sd: '고점·저점 구조와 전환',
    calc: () => [], lab: p => `시장 구조 ${p.k}`,
    draw: (p, inst) => { const k = Math.max(2, Math.round(p.k)), sw = prSw(k, Math.max(0, N - 400)), fg = [], up = prCol(inst, 0, '#00E676'), dn = prCol(inst, 1, '#FF5252');
      const pts = sw.hs.map(i => ({i, p: H[i], hi: 1})).concat(sw.ls.map(i => ({i, p: L[i], hi: 0}))).sort((a, b) => a.i - b.i);
      let lh = null, ll0 = null; const labs = [];
      pts.forEach(q => { if (q.hi) { if (lh) labs.push({i: q.i, p: q.p, t: q.p > lh.p ? 'HH' : 'LH', hi: 1}); lh = q; } else { if (ll0) labs.push({i: q.i, p: q.p, t: q.p > ll0.p ? 'HL' : 'LL', hi: 0}); ll0 = q; } });
      labs.slice(-(MOBILE ? 8 : 14)).forEach(l => fg.push({pill: {i: l.i, p: l.p, dy: l.hi ? -12 : 12, txt: l.t, c: l.t === 'HH' || l.t === 'HL' ? up : dn, fg: '#0E1117', al: 'c', small: 1}}));
      // 구조 돌파: 확정된 꼭짓점(k봉 뒤)을 종가로 넘으면
      const ev = []; let sdir = 0;
      const hs = sw.hs.slice(), ls = sw.ls.slice(); let a = 0, b = 0, curH = null, curL = null;
      for (let i = Math.max(0, N - 400); i < N; i++) {
        while (a < hs.length && hs[a] + k <= i) { curH = hs[a]; a++; } while (b < ls.length && ls[b] + k <= i) { curL = ls[b]; b++; }
        if (curH != null && C[i] > H[curH]) { ev.push({a: curH, i, p: H[curH], up: 1, t: sdir === -1 ? 'CHoCH' : 'BOS'}); sdir = 1; curH = null; }
        if (curL != null && C[i] < L[curL]) { ev.push({a: curL, i, p: L[curL], up: 0, t: sdir === 1 ? 'CHoCH' : 'BOS'}); sdir = -1; curL = null; } }
      ev.slice(-(MOBILE ? 4 : 7)).forEach(e => { const c = e.up ? up : dn; fg.push({seg: [e.a, e.p, e.i, e.p], c, w: 1.2, dash: e.t === 'CHoCH' ? [] : [5, 3]});
        fg.push({pill: {i: (e.a + e.i) / 2, p: e.p, dy: e.up ? -10 : 10, txt: e.t === 'CHoCH' ? '전환 CHoCH' : '돌파 BOS', c, fg: '#0E1117', al: 'c', small: 1}}); });
      return {fg}; }},
  liq: {nm: '유동성 사냥 지도', pro: 1, al: 'liquidity sweep equal highs lows stop hunt 유동성 스톱 사냥 쓸고 감 eqh eql', cat: 'trend', ov: 1, ps: [['k', '꼭짓점 강도', 4], ['tol', '같은 높이로 볼 거리 (ATR 배수)', 0.25]], cs: ['#FFD54F', '#E040FB'],
    desc: '비슷한 높이의 고점·저점이 겹친 곳(손절 주문이 몰린 자리)과, 꼬리로 그 자리를 찌르고 돌아온 곳(쓸고 감)을 표시', sd: '손절 몰린 자리 · 쓸고 감',
    calc: () => [], lab: () => '유동성 지도',
    draw: (p, inst) => { const k = Math.max(2, Math.round(p.k)), sw = prSw(k, Math.max(0, N - 300)), a = prA(14), fg = [], E = N - 1 + (MOBILE ? 6 : 12), c1 = prCol(inst, 0, '#FFD54F'), c2 = prCol(inst, 1, '#E040FB');
      const tol = (prLast(a) || Math.abs(C[N - 1]) * .01) * p.tol, px = C[N - 1];
      const grp = (idx, hi) => { const out = []; idx.forEach(i => { const v = hi ? H[i] : L[i]; let alive = true;
          for (let j = i + 1; j < N; j++) if (hi ? H[j] > v + tol : L[j] < v - tol) { alive = false; break; } if (!alive) return;
          const g = out.find(q => Math.abs(q.p - v) <= tol); if (g) { g.n++; g.p = (g.p * (g.n - 1) + v) / g.n; g.a = Math.min(g.a, i); } else out.push({p: v, n: 1, a: i}); });
        return out.filter(g => g.n >= 2).sort((x, y) => Math.abs(x.p - px) - Math.abs(y.p - px)).slice(0, MOBILE ? 2 : 3); };
      grp(sw.hs, 1).forEach(g => { fg.push({seg: [g.a, g.p, E, g.p], c: c1, w: 1.2, dash: [2, 3]}); fg.push({tag: {p: g.p, txt: `위 손절 몰림 ×${g.n}`, c: c1}}); });
      grp(sw.ls, 0).forEach(g => { fg.push({seg: [g.a, g.p, E, g.p], c: c1, w: 1.2, dash: [2, 3]}); fg.push({tag: {p: g.p, txt: `아래 손절 몰림 ×${g.n}`, c: c1}}); });
      const sweeps = [];
      sw.hs.forEach(i => { const v = H[i]; for (let j = i + k + 1; j < Math.min(N, i + 60); j++) { if (C[j] > v) break; if (H[j] > v) { sweeps.push({j, p: H[j], hi: 1}); break; } } });
      sw.ls.forEach(i => { const v = L[i]; for (let j = i + k + 1; j < Math.min(N, i + 60); j++) { if (C[j] < v) break; if (L[j] < v) { sweeps.push({j, p: L[j], hi: 0}); break; } } });
      sweeps.sort((x, y) => x.j - y.j).slice(-(MOBILE ? 4 : 7)).forEach(s => fg.push({pill: {i: s.j, p: s.p, dy: s.hi ? -12 : 12, txt: s.hi ? '위 쓸고 감' : '아래 쓸고 감', c: c2, fg: '#fff', al: 'c', small: 1}}));
      return {fg}; }},
  pdz: {nm: '비싼 구간 · 싼 구간', pro: 1, al: 'premium discount equilibrium 프리미엄 디스카운트 균형 비싼 싼', cat: 'trend', ov: 1, ps: [['n', '범위 (최근 몇 봉)', 120]], cs: ['#FF5252', '#00E676'],
    desc: '최근 범위의 위쪽 절반 = 비싼 구간 · 아래쪽 절반 = 싼 구간 · 가운데 = 균형선', sd: '지금 비싼지 싼지',
    calc: () => [], lab: p => `비싼·싼 구간 ${p.n}`,
    draw: (p, inst) => { const n = Math.min(N, Math.max(10, Math.round(p.n))), a = N - n; let hi = -Infinity, lo = Infinity; for (let i = a; i < N; i++) { hi = Math.max(hi, H[i]); lo = Math.min(lo, L[i]); }
      const mid = (hi + lo) / 2, E = N - 1 + (MOBILE ? 6 : 12), r = prCol(inst, 0, '#FF5252'), g = prCol(inst, 1, '#00E676'), pos = hi > lo ? Math.round((C[N - 1] - lo) / (hi - lo) * 100) : 50;
      return {bg: [{box: [a, E, mid + (hi - mid) * .5, hi], c: r, al: .09}, {box: [a, E, lo, mid - (mid - lo) * .5], c: g, al: .09}],
        fg: [{seg: [a, mid, E, mid], c: '#B0BEC5', w: 1, dash: [6, 4]}, {tag: {p: hi, txt: '비싼 구간', c: r}}, {tag: {p: lo, txt: '싼 구간', c: g}}, {tag: {p: mid, txt: `균형 · 지금 ${pos}% 위치`, c: '#B0BEC5'}}]}; }},
  mtf: {nm: '다중 시간대 추세 표', pro: 1, al: 'mtf multi timeframe dashboard 다중 시간대 추세 표 대시보드', cat: 'trend', ov: 1, ps: [['a', '빠른 평균', 20], ['b', '느린 평균', 50]], cs: ['#00E676', '#FF5252'],
    desc: '지금 봉과 더 긴 봉(예: 1시간 · 4시간 · 일 · 주)의 추세를 한 줄씩 표로 — 같은 방향이 많을수록 힘이 센 것', sd: '여러 봉의 추세 한눈에',
    calc: () => [], lab: () => '다중 시간대 표',
    draw: (p, inst) => { const rows = [], TF = D.tf || '';
      const agg = key => { const cs = []; let cur = null; for (let i = 0; i < N; i++) { const k = key(D.t[i]); if (k !== cur) { cs.push(C[i]); cur = k; } else cs[cs.length - 1] = C[i]; } return cs; };
      const one = (nm, cs) => { if (cs.length < Math.max(p.b, 25)) { rows.push([nm, '데이터 부족', '', '#7C8294']); return; }
        const e1 = ema(cs, p.a), e2 = ema(cs, p.b), r = rsiA(cs, 14), n = cs.length - 1, c = cs[n];
        const st = c > e1[n] && e1[n] > e2[n] ? ['▲ 오름', prCol(inst, 0, '#00E676')] : c < e1[n] && e1[n] < e2[n] ? ['▼ 내림', prCol(inst, 1, '#FF5252')] : ['→ 옆으로', '#FFD54F'];
        rows.push([nm, st[0], r[n] != null ? `RSI ${r[n].toFixed(0)}` : '', st[1]]); };
      one(TF.length === 1 ? TF + '봉' : TF, C.slice());
      if (D.intraday) { const m = /(\d+)\s*분/.exec(TF), h = /(\d+)\s*시간/.exec(TF), mins = m ? +m[1] : h ? +h[1] * 60 : 60;
        if (mins * 4 < 1440) { const step = mins * 4 * 60; one(mins * 4 >= 60 ? `${mins * 4 / 60}시간` : `${mins * 4}분`, agg(t => Math.floor(t / step))); }
        one('일봉', agg(prDay)); one('주봉', agg(prWeek)); }
      else if (TF === '일') { one('주봉', agg(prWeek)); one('월봉', agg(prMon)); }
      else if (TF === '주') one('월봉', agg(prMon));
      const ups = rows.filter(r => r[1].startsWith('▲')).length, dns = rows.filter(r => r[1].startsWith('▼')).length;
      return {table: {title: `다중 시간대 추세 · 오름 ${ups} · 내림 ${dns}`, rows, pos: 'bl'}}; }},
  vspike: {nm: '거래량 급증 · 고래 발자국', pro: 1, al: 'volume spike whale unusual volume 거래량 급증 고래 대량 거래 이상 거래', cat: 'vol', ov: 1, ps: [['n', '평소 거래량 기간', 20], ['m', '몇 배부터', 2.5]], cs: ['#00E676', '#FF5252'],
    desc: '평소보다 거래량이 크게 터진 봉에 배수를 표시 — 큰손이 움직였을 수 있는 자리 (양봉 초록 · 음봉 빨강)', sd: '평소보다 거래 터진 봉',
    calc: () => [], lab: p => `거래량 급증 ×${p.m}`,
    draw: (p, inst) => { const a = sma(V, Math.max(2, Math.round(p.n))), ev = [];
      for (let i = Math.max(0, N - 250); i < N; i++) { if (!a[i - 1] || !V[i]) continue; const r = V[i] / a[i - 1]; if (r >= p.m) ev.push({i, r}); }
      const top = ev.sort((x, y) => y.r - x.r).slice(0, MOBILE ? 6 : 12), fg = [], bg = [];
      top.forEach(e => { const upc = C[e.i] >= O[e.i], c = upc ? prCol(inst, 0, '#00E676') : prCol(inst, 1, '#FF5252');
        bg.push({box: [e.i - .45, e.i + .45, L[e.i], H[e.i]], c, al: .22});
        fg.push({pill: {i: e.i, p: upc ? H[e.i] : L[e.i], dy: upc ? -12 : 12, txt: `×${e.r.toFixed(1)}`, c, fg: '#0E1117', al: 'c', small: 1}}); });
      return {fg, bg}; }},
  div: {nm: '다이버전스 자동 (RSI · MACD)', pro: 1, al: 'divergence rsi macd bullish bearish 다이버전스 괴리 강세 약세', cat: 'osc', ov: 1, ps: [['k', '꼭짓점 강도', 5], ['src', '기준 (1=RSI · 2=MACD · 3=둘 다)', 3]], cs: ['#00E676', '#FF5252'],
    desc: '가격은 더 내려갔는데 RSI·MACD 는 덜 내려가면 강세(반등 힘) · 반대면 약세 — 가격 위에 선으로', sd: '가격과 지표가 어긋난 곳',
    calc: () => [], lab: () => '다이버전스',
    draw: (p, inst) => { const k = Math.max(2, Math.round(p.k)), sw = prSw(k, Math.max(0, N - 300)), fg = [], up = prCol(inst, 0, '#00E676'), dn = prCol(inst, 1, '#FF5252');
      const r = rsiA(C, 14), m1 = ema(C, 12), m2 = ema(C, 26), md = m1.map((x, i) => x == null || m2[i] == null ? null : x - m2[i]);
      const srcs = []; if (p.src === 1 || p.src === 3) srcs.push(['RSI', r]); if (p.src === 2 || p.src === 3) srcs.push(['MACD', md]); if (!srcs.length) srcs.push(['RSI', r]);
      const found = [];
      const scan = (idx, hi) => { for (let t = 1; t < idx.length; t++) { const a = idx[t - 1], b = idx[t]; if (b - a < 4 || b - a > 80) continue;
        const pa = hi ? H[a] : L[a], pb = hi ? H[b] : L[b];
        const names = srcs.filter(([, s]) => s[a] != null && s[b] != null && (hi ? pb > pa && s[b] < s[a] : pb < pa && s[b] > s[a])).map(([n]) => n);
        if (names.length) found.push({a, b, pa, pb, hi, names}); } };
      scan(sw.ls, 0); scan(sw.hs, 1);
      found.sort((x, y) => x.b - y.b).slice(-(MOBILE ? 3 : 6)).forEach(d => { const c = d.hi ? dn : up;
        fg.push({seg: [d.a, d.pa, d.b, d.pb], c, w: 2});
        fg.push({pill: {i: d.b, p: d.pb, dy: d.hi ? -14 : 14, txt: `${d.hi ? '약세' : '강세'} 다이버전스 · ${d.names.join('·')}`, c, fg: '#0E1117', al: 'c', small: 1}}); });
      return {fg}; }},
  tcloud: {nm: '추세 구름 (리본)', pro: 1, al: 'trend cloud ribbon 추세 구름 리본 세기', cat: 'trend', ov: 1, ps: [['a', '빠른 EMA', 20], ['b', '느린 EMA', 50]], cs: ['#00E676', '#FF5252'],
    desc: '빠른·느린 평균 사이를 색으로 채움 — 초록 = 오름 · 빨강 = 내림, 진할수록 추세가 센 것', sd: '추세 방향과 세기를 색으로',
    calc: p => [{v: ema(C, p.a)}, {v: ema(C, p.b)}], lab: p => `추세 구름 ${p.a}·${p.b}`,
    draw: (p, inst) => { const e1 = ema(C, p.a), e2 = ema(C, p.b), a = prA(14), bg = [], up = prCol(inst, 0, '#00E676'), dn = prCol(inst, 1, '#FF5252');
      let s = null; const flush = (i) => { if (s && s.pts.length > 1) bg.push({poly: s.pts.concat(s.bot.reverse()), c: s.c, al: s.al}); s = null; };
      for (let i = Math.max(1, N - 500); i < N; i++) { if (e1[i] == null || e2[i] == null) { flush(i); continue; }
        const c = e1[i] >= e2[i] ? up : dn, w = a[i] ? Math.min(1, Math.abs(e1[i] - e2[i]) / a[i] / 2) : .5, al = +(0.07 + w * 0.2).toFixed(2);
        if (!s || s.c !== c || Math.abs(s.al - al) > 0.05) { const prev = s; flush(i); s = {c, al, pts: [], bot: []}; if (prev && e1[i - 1] != null) { s.pts.push([i - 1, e1[i - 1]]); s.bot.push([i - 1, e2[i - 1]]); } }
        s.pts.push([i, e1[i]]); s.bot.push([i, e2[i]]); }
      flush(N); return {bg}; }},
  sess: {nm: '세션 고가·저가 · 개장 범위', pro: 1, al: 'session high low asia london new york opening range orb 세션 아시아 런던 뉴욕 개장 30분', cat: 'trend', ov: 1, ps: [['d', '최근 며칠', 3], ['m', '개장 범위 (분)', 30]], cs: ['#FFB74D', '#4FC3F7', '#BA68C8'],
    desc: '분봉 전용 · 코인 = 아시아 · 런던 · 뉴욕 시간대 고가·저가 상자 · 주식 = 장 시작 후 30분 범위(돌파를 많이 봐요)', sd: '시간대별 고가·저가',
    calc: () => [], lab: () => D.coin ? '세션 고·저' : '개장 범위',
    draw: (p, inst) => { if (!D.intraday) return {fg: [{note: '세션 표시는 분봉 차트에서 보여요'}]};
      const bg = [], fg = [], days = Math.max(1, Math.round(p.d)), d0 = prDay(D.t[N - 1]) - days + 1;
      const box = (a, b, lo, hi, c, txt) => { bg.push({box: [a - .4, b + .4, lo, hi], c, al: .1, line: 1}); fg.push({pill: {i: a, p: hi, dy: -9, txt, c, fg: '#0E1117', al: 'l', small: 1}}); };
      if (D.coin) { const S = [['아시아', 0, 8, prCol(inst, 0, '#FFB74D')], ['런던', 7, 16, prCol(inst, 1, '#4FC3F7')], ['뉴욕', 13, 22, prCol(inst, 2, '#BA68C8')]];
        for (let d = d0; d <= d0 + days - 1; d++) S.forEach(([nm, h0, h1, c]) => { let a = -1, b = -1, hi = -Infinity, lo = Infinity;
          for (let i = 0; i < N; i++) { const t = D.t[i]; if (prDay(t) !== d) continue; const hr = (t % 86400) / 3600; if (hr < h0 || hr >= h1) continue; if (a < 0) a = i; b = i; hi = Math.max(hi, H[i]); lo = Math.min(lo, L[i]); }
          if (a >= 0) box(a, b, lo, hi, c, nm); }); }
      else { for (let d = d0; d <= d0 + days - 1; d++) { let a = -1, b = -1, e = -1, hi = -Infinity, lo = Infinity, t0 = null;
          for (let i = 0; i < N; i++) { const t = D.t[i]; if (prDay(t) !== d) continue; if (t0 == null) t0 = t; e = i; if (t - t0 < p.m * 60) { if (a < 0) a = i; b = i; hi = Math.max(hi, H[i]); lo = Math.min(lo, L[i]); } }
          if (a >= 0) { box(a, b, lo, hi, prCol(inst, 0, '#FFB74D'), `개장 ${Math.round(p.m)}분`); fg.push({seg: [b, hi, e, hi], c: prCol(inst, 0, '#FFB74D'), w: 1, dash: [3, 3]}); fg.push({seg: [b, lo, e, lo], c: prCol(inst, 0, '#FFB74D'), w: 1, dash: [3, 3]}); } } }
      return {bg, fg}; }},
  chex: {nm: '샹들리에 손절선 (ATR)', pro: 1, al: 'chandelier exit atr trailing stop 샹들리에 손절 트레일링', cat: 'trend', ov: 1, ps: [['n', '기간', 22], ['m', 'ATR 배수', 3]], cs: ['#00E676', '#FF5252'], w: 2,
    desc: '최근 최고가에서 ATR × 배수만큼 아래(오를 때) · 최저가에서 위(내릴 때) — 이 선이 깨지면 추세가 꺾였을 수 있어요', sd: '흔들림을 감안한 손절선',
    calc: p => { const [u, d] = prTrail(p.n, p.m, 'hl'); return [{v: u}, {v: d}]; }, lab: p => `샹들리에 ${p.n} ${p.m}`},
  conf: {nm: '컨플루언스 점수 (겹침 가격대)', pro: 1, al: 'confluence score zone 컨플루언스 겹침 점수 가격대', cat: 'trend', ov: 1, ps: [['min', '최소 점수', 3]], cs: ['#FFD54F'],
    desc: '꼭짓점 · 피봇 · 이평(20·50·200) · 전 구간 고저 · 피보나치 · 딱 떨어지는 가격이 여러 개 겹친 가격대를 점수로 (점수 높을수록 반응하기 쉬움)', sd: '여러 근거가 겹친 가격대',
    calc: () => [], lab: p => `겹침 점수 ≥${p.min}`,
    draw: (p, inst) => { const px = C[N - 1], a = prLast(prA(14)) || Math.abs(px) * .01, lv = [], add = (v, nm, w) => { if (v != null && isFinite(v) && Math.abs(v - px) / px < .2) lv.push({v, nm, w: w || 1}); };
      const sw = prSw(5, Math.max(0, N - 250)); sw.hs.forEach(i => add(H[i], '고점')); sw.ls.forEach(i => add(L[i], '저점'));
      try { prPivots('std').forEach((o, j) => { if (j < 3 || j === 4) add(prLast(o.v), '피봇'); }); } catch (e) {}
      [20, 50, 200].forEach(n => { if (N > n) add(prLast(ema(C, n)), `이평${n}`); });
      try { prPrevHL().forEach(o => add(prLast(o.v), '전 구간 고저')); } catch (e) {}
      { let hi = -Infinity, lo = Infinity; for (let i = Math.max(0, N - 120); i < N; i++) { hi = Math.max(hi, H[i]); lo = Math.min(lo, L[i]); } [.382, .5, .618].forEach(r => add(hi - (hi - lo) * r, '피보나치')); }
      { const st = Math.pow(10, Math.floor(Math.log10(Math.abs(px) || 1))) / 2; for (let k = -4; k <= 4; k++) add((Math.round(px / st) + k) * st, '딱 떨어지는 가격', .5); }
      lv.sort((x, y) => x.v - y.v); const zs = [];
      lv.forEach(l => { const z = zs[zs.length - 1]; if (z && l.v - z.hi <= a * .35) { z.hi = l.v; z.s += l.w; z.nm.add(l.nm); } else zs.push({lo: l.v, hi: l.v, s: l.w, nm: new Set([l.nm])}); });
      const best = zs.filter(z => z.s >= p.min).sort((x, y) => y.s - x.s).slice(0, MOBILE ? 3 : 5), c = prCol(inst, 0, '#FFD54F'), E = N - 1 + (MOBILE ? 6 : 12), bg = [], fg = [];
      best.forEach(z => { const h = Math.max(z.hi - z.lo, a * .15), mid = (z.lo + z.hi) / 2; bg.push({box: [N - 60, E, mid - h / 2, mid + h / 2], c, al: Math.min(.3, .07 + z.s * .025), line: 1});
        fg.push({tag: {p: mid, txt: `겹침 ${z.s % 1 ? z.s.toFixed(1) : z.s}점 · ${[...z.nm].slice(0, 3).join('·')}`, c}}); });
      if (!best.length) fg.push({note: '기준 점수 이상 겹친 가격대가 없어요'});
      return {bg, fg}; }},
  srz: {nm: '지지·저항 존 강도', pro: 1, al: 'support resistance zone strength 지지 저항 존 강도 매물', cat: 'trend', ov: 1, ps: [['k', '꼭짓점 강도', 4]], cs: ['#00E676', '#FF5252'],
    desc: '여러 번 멈춘 가격을 띠(존)로 — 닿은 횟수와 그때 거래량으로 강도 ★ 1~5', sd: '여러 번 멈춘 가격 띠',
    calc: () => [], lab: () => '지지·저항 존',
    draw: (p, inst) => { const k = Math.max(2, Math.round(p.k)), sw = prSw(k, Math.max(0, N - 400)), a = prLast(prA(14)) || Math.abs(C[N - 1]) * .01, px = C[N - 1], va = sma(V, 20);
      const pts = sw.hs.map(i => ({v: H[i], w: va[i] ? Math.min(3, (V[i] || 0) / va[i]) : 1})).concat(sw.ls.map(i => ({v: L[i], w: va[i] ? Math.min(3, (V[i] || 0) / va[i]) : 1}))).sort((x, y) => x.v - y.v);
      const zs = []; pts.forEach(q => { const z = zs[zs.length - 1]; if (z && q.v - z.hi <= a * .5) { z.hi = q.v; z.n++; z.w += q.w; } else zs.push({lo: q.v, hi: q.v, n: 1, w: q.w}); });
      const good = zs.filter(z => z.n >= 2), sup = good.filter(z => z.hi < px).sort((x, y) => y.hi - x.hi).slice(0, MOBILE ? 2 : 3), res = good.filter(z => z.lo >= px).sort((x, y) => x.lo - y.lo).slice(0, MOBILE ? 2 : 3);
      const E = N - 1 + (MOBILE ? 6 : 12), bg = [], fg = [];
      sup.concat(res).forEach(z => { const isS = z.hi < px, c = isS ? prCol(inst, 0, '#00E676') : prCol(inst, 1, '#FF5252'), st = Math.max(1, Math.min(5, Math.round(z.n + z.w / 2 - 1)));
        const h = Math.max(z.hi - z.lo, a * .25), mid = (z.lo + z.hi) / 2; bg.push({box: [Math.max(0, N - 300), E, mid - h / 2, mid + h / 2], c, al: .05 + st * .035});
        fg.push({tag: {p: mid, txt: `${isS ? '지지' : '저항'} 존 ${'★'.repeat(st)} (${z.n}번)`, c}}); });
      return {bg, fg}; }},
  bt: {nm: '신호 성적표 (과거 검증)', pro: 1, al: 'backtest win rate 백테스트 승률 성적 과거 검증', cat: 'trend', ov: 1, ps: [['h', '몇 봉 뒤 결과', 10], ['th', '신호 합의 기준', 4]], cs: ['#00E676', '#FF5252'],
    desc: "이 종목에서 '신호 합의'가 과거에 나온 뒤 h봉 뒤 결과 — 횟수 · 맞은 비율 · 평균 (과거일 뿐 미래를 보장하지 않아요)", sd: '이 종목에서 신호가 맞았나',
    calc: () => [], lab: p => `신호 성적표 ${p.h}봉`,
    draw: (p, inst) => { const h = Math.max(1, Math.round(p.h)), ev = prSignals(Math.max(2, Math.min(6, Math.round(p.th)))).filter(e => e.i + h < N), rows = [];
      [[1, '▲ 상승 합의', prCol(inst, 0, '#00E676')], [-1, '▼ 하락 합의', prCol(inst, 1, '#FF5252')]].forEach(([d, nm, c]) => {
        const rs = ev.filter(e => e.dir === d).map(e => (C[e.i + h] / C[e.i] - 1) * 100 * d);
        if (!rs.length) { rows.push([nm, '0번', '', c]); return; }
        const win = rs.filter(x => x > 0).length / rs.length * 100, avg = rs.reduce((s, x) => s + x, 0) / rs.length;
        rows.push([nm, `${rs.length}번 · 맞음 ${win.toFixed(0)}%`, `평균 ${avg >= 0 ? '+' : ''}${avg.toFixed(1)}%`, c]); });
      return {table: {title: `신호 성적표 · ${h}봉 뒤 · 참고용`, rows, pos: 'br'}}; }},
  rev: {nm: '반전 확률 점수', pro: 1, al: 'reversal probability score 반전 확률 바닥 꼭지 점수', cat: 'osc', ps: [['n', 'RSI 기간', 14]], cs: ['#00E676', '#FF5252'], rg: [0, 100], lv: () => [70],
    desc: 'RSI · 볼린저 밖 · 평균선에서 먼 거리 · 스토캐스틱 · 연속 하락/상승을 합친 0~100 점수 — 70 위면 되돌림이 나오기 쉬운 자리 (초록 = 바닥 쪽 · 빨강 = 꼭지 쪽)', sd: '되돌림이 나오기 쉬운지',
    calc: p => { const r = rsiA(C, p.n), m = sma(C, 20), e50 = ema(C, 50), a = prA(14), lo14 = ll(L, 14), hi14 = hh(H, 14), b = [], t = [];
      let dnRun = 0, upRun = 0;
      for (let i = 0; i < N; i++) { if (i > 0) { dnRun = C[i] < C[i - 1] ? dnRun + 1 : 0; upRun = C[i] > C[i - 1] ? upRun + 1 : 0; }
        if (r[i] == null || m[i] == null || e50[i] == null || !a[i]) { b.push(null); t.push(null); continue; }
        let sd = 0; for (let j = i - 19; j <= i; j++) sd += (C[j] - m[i]) ** 2; sd = Math.sqrt(sd / 20);
        const pb = sd ? (C[i] - (m[i] - 2 * sd)) / (4 * sd) : .5, k = hi14[i] > lo14[i] ? (C[i] - lo14[i]) / (hi14[i] - lo14[i]) * 100 : 50, dist = (C[i] - e50[i]) / a[i];
        const cl = x => Math.max(0, Math.min(1, x));
        b.push(Math.round(30 * cl((45 - r[i]) / 20) + 20 * cl(pb < 0 ? 1 : (0.15 - pb) / 0.15) + 20 * cl((-dist - 1) / 2) + 15 * cl((25 - k) / 25) + 15 * cl(dnRun / 5)));
        t.push(Math.round(30 * cl((r[i] - 55) / 20) + 20 * cl(pb > 1 ? 1 : (pb - .85) / .15) + 20 * cl((dist - 1) / 2) + 15 * cl((k - 75) / 25) + 15 * cl(upRun / 5))); }
      const sm = a => ema(a.map(x => x ?? 0), 3).map((x, i) => a[i] == null || x == null ? null : Math.round(x));
      return [{v: sm(b)}, {v: sm(t)}]; }, lab: p => `반전 점수 ${p.n}`},
  sigp: {nm: '신호 합의 점수 (막대)', pro: 1, al: 'signal strength consensus score 신호 강도 합의 점수', cat: 'osc', ps: [], cs: ['#9AA0B4'], lv: () => [4, -4, 0], rg: [-6, 6],
    desc: '6가지 지표가 오름(+) · 내림(−) 중 어느 쪽인지 합한 점수 — +4 위 · −4 아래면 한쪽으로 강하게 모인 것', sd: '지표들이 어느 쪽인지 합계',
    calc: () => [{h: prScore()}], lab: () => '신호 합의 점수'},
  whale: {nm: '고래 거래 누적', pro: 1, al: 'whale large volume accumulation 고래 대량 거래 누적 큰손', cat: 'vol', ps: [['n', '평소 거래량 기간', 20], ['m', '몇 배부터', 2]], cs: ['#FFD54F'], fv: 1,
    desc: '평소보다 크게 터진 봉의 거래량만 모아 더함 (양봉 +, 음봉 −) — 선이 오르면 큰 거래가 사는 쪽으로 몰린 것', sd: '큰 거래가 사는 쪽인지',
    calc: p => { const a = sma(V, Math.max(2, Math.round(p.n))), h = [], c = []; let s = 0;
      for (let i = 0; i < N; i++) { const big = a[i - 1] && V[i] / a[i - 1] >= p.m, v = big ? (C[i] >= O[i] ? 1 : -1) * (V[i] || 0) : 0; s += v; h.push(big ? v : null); c.push(s); }
      return [{h}, {v: c}]; }, lab: p => `고래 누적 ×${p.m}`},
});
// 다른 이름으로도 찾게
[['lrc', ' 표준편차 채널 standard deviation channel'], ['bbp', ' elder ray 엘더 레이 엘더레이'], ['vol2', ' volume ma 거래량 이평'], ['mom', ' momentum 모멘텀'], ['atr2', ' average true range']]
  .forEach(([id, a]) => { if (IND[id]) IND[id].al = (IND[id].al || '') + a; });
// 지표 창 묶음 · 짧은 설명
const GRPS = [['ma', '이동평균'], ['band', '밴드 · 채널'], ['trend', '추세 · 가격 레벨'], ['mom', '모멘텀 · 과열/침체'], ['volu', '거래량'], ['vola', '변동성']];
const VOLA = new Set(['atr2', 'adr', 'hv', 'rvi2', 'chop', 'mass', 'sd', 'cvol', 'ulcer']);
function grpOf(id) { const d = IND[id]; if (!d) return 'trend';
  if (d.cat === 'ma' || ['sma', 'ema', 'wma', 'ma5', 'ma3'].includes(id)) return 'ma';
  if (d.cat === 'band') return 'band'; if (d.cat === 'osc') return 'mom';
  if (d.cat === 'vol') return VOLA.has(id) ? 'vola' : 'volu'; return 'trend'; }
const POPRANK = ['ema', 'sma', 'ma5', 'bb', 'vwap', 'avwap', 'st', 'ichi2', 'psar', 'pivot', 'pdhl', 'kc', 'dc', 'rsi', 'macd', 'stoch', 'srsi', 'cci', 'adx', 'vol2', 'obv', 'mfi', 'cmf', 'rvol', 'atr2', 'hv'];
const popRank = id => { const k = POPRANK.indexOf(id); return k < 0 ? 999 : k; };
Object.entries({rsi: '과열·침체 (70/30)', macd: '추세 전환 교차', stoch: '단기 과열·침체', vol2: '거래량과 평균', adx: '추세가 센지', obv: '거래량 누적 흐름', ma5: '5·20·60·120·200', bb: '평소 범위 밴드',
  vwap: '분봉 평균 단가', st: '추세 따라가는 선', ichi2: '구름·전환선', psar: '추세 점', mfi: '돈이 들어오나', cmf: '사는 쪽 자금', ema: '최근 가중 평균', sma: '단순 평균',
  sqz: '조용하다 터지는 순간', wt: '과열·침체 물결', hma: '빠르고 부드러운 평균', vwma: '거래량 실은 평균', kama: '흔들림에 맞춰 바뀜', alma: '부드럽고 덜 늦음', ribbon: '여러 평균 띠',
  kc: 'ATR 로 만든 밴드', dc: 'n봉 최고·최저', lrc: '직선 ± 표준편차', env: '평균 ± 몇 %', pivot: '전 구간 기준 레벨', zz: '큰 꼭짓점만 잇기',
  srsi: 'RSI 의 스토캐스틱', cci: '평균에서 벗어난 정도', willr: '최근 범위 위치', ao: '5·34 중간값 차이', vdel: '사고판 양 추정', ad: '누적 매집·분산',
  atr2: '하루 평균 움직임', hv: '연 변동성 %', chop: '횡보인지 추세인지', adr: '하루 고저 폭', oi: '열린 선물 계약', fr: '롱·숏 비용', ls: '롱·숏 계정 비율', cvdx: '선물 매수−매도 누적', lqh: '청산 몰린 가격'})
  .forEach(([id, s]) => { if (IND[id] && !IND[id].sd) IND[id].sd = s; });
const PRO_NEW = Object.keys(IND).filter(id => IND[id].pro);
PRO_IDS.push(...PRO_NEW.filter(id => !PRO_IDS.includes(id)));
const GN = Object.fromEntries(GRPS);

// ---- 프리미엄 도구 그림 층 (값이 바뀔 때만 다시 계산) ----
const PR_CACHE = {};
class ProLayer {
  constructor() { this._req = null; const self = this; this._view = {zOrder: () => 'top', renderer: () => ({draw: t => self._draw(t, false), drawBackground: t => self._draw(t, true)})}; }
  attached({requestUpdate}) { this._req = requestUpdate; } detached() {} updateAllViews() {} paneViews() { return [this._view]; }
  update() { if (this._req) this._req(); }
  _items() { const out = [];
    (PREF.ind || []).forEach(inst => { const def = IND[inst.id]; if (!def || !def.draw || inst.hide) return; const p = pOf(inst);
      const key = JSON.stringify(p) + '|' + (inst.c || []).join(',') + '|' + N + '|' + C[N - 1] + '|' + H[N - 1] + '|' + L[N - 1] + '|' + D.tf + '|' + MOBILE;
      let c = PR_CACHE[inst.u]; if (!c || c.k !== key) { let v = {}; try { v = def.draw(p, inst) || {}; } catch (e) { v = {}; } c = PR_CACHE[inst.u] = {k: key, v}; }
      out.push(c.v); });
    return out; }
  _draw(tg, back) { const its = this._items(); if (!its.length) return;
    tg.useMediaCoordinateSpace(({context: ctx, mediaSize: sz}) => { const ts = main.timeScale(), X = i => ts.logicalToCoordinate(i), Y = p => candle.priceToCoordinate(p);
      ctx.save();
      if (back) { its.forEach(R => (R.bg || []).forEach(o => {
          if (o.box) { const [a, b, lo, hi] = o.box, xa = X(a), xb = X(b), y1 = Y(hi), y2 = Y(lo); if ([xa, xb, y1, y2].some(v => v == null)) return;
            const x0 = Math.max(-2, Math.min(xa, xb)), x1 = Math.min(sz.width, Math.max(xa, xb)); if (x1 <= x0) return;
            ctx.fillStyle = aAlpha(o.c, o.al || .1); ctx.fillRect(x0, y1, x1 - x0, Math.max(1, y2 - y1));
            if (o.line) { ctx.strokeStyle = aAlpha(o.c, .5); ctx.lineWidth = 1; ctx.strokeRect(Math.round(x0) + .5, Math.round(y1) + .5, Math.round(x1 - x0) - 1, Math.max(1, Math.round(y2 - y1) - 1)); } }
          else if (o.poly) { const pts = o.poly.map(([i, v]) => [X(i), Y(v)]); if (pts.some(q => q[0] == null || q[1] == null)) return;
            ctx.fillStyle = aAlpha(o.c, o.al || .1); ctx.beginPath(); pts.forEach(([x, y], k) => k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.closePath(); ctx.fill(); } }));
        ctx.restore(); return; }
      const tags = [], tables = [], notes = [];
      its.forEach(R => { (R.fg || []).forEach(o => {
        if (o.seg) { const [a, pa, b, pb] = o.seg, x1 = X(a), x2 = X(b), y1 = Y(pa), y2 = Y(pb); if ([x1, x2, y1, y2].some(v => v == null)) return;
          ctx.strokeStyle = o.c; ctx.lineWidth = o.w || 1; ctx.setLineDash(o.dash || []); ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); ctx.setLineDash([]); }
        else if (o.pill) { const q = o.pill, x = X(q.i), y = Y(q.p); if (x == null || y == null || x < -2 || x > sz.width + 2) return;
          ctx.font = `700 ${q.small ? 10.5 : 11}px Pretendard, sans-serif`; const pw = ctx.measureText(q.txt).width + 12;
          const px = q.al === 'l' ? Math.max(2, Math.min(x, sz.width - pw - 2)) : Math.max(pw / 2 + 2, Math.min(x, sz.width - pw / 2 - 2));
          aPill(ctx, q.txt, px, y + (q.dy || 0), aAlpha(q.c, .92), q.fg || '#0E1117', q.al || 'c', !!q.small); }
        else if (o.tag) tags.push(o.tag); else if (o.note) notes.push(o.note); });
        if (R.table) tables.push(R.table); });
      // 오른쪽 이름표: 겹치지 않게 위아래로 밀어 줌
      const tg2 = tags.map(t => ({...t, y: Y(t.p)})).filter(t => t.y != null && t.y > -10 && t.y < sz.height + 10).sort((a, b) => a.y - b.y);
      for (let k = 1; k < tg2.length; k++) if (tg2[k].y - tg2[k - 1].y < 19) tg2[k].y = tg2[k - 1].y + 19;
      tg2.forEach(t => aPill(ctx, t.txt, sz.width - 4, Math.max(10, Math.min(sz.height - 10, t.y)), aAlpha(t.c, .92), '#0E1117', 'r', true));
      // 표 (아래 왼쪽 · 아래 오른쪽에 차례로 쌓음 — 오른쪽 가격 이름표를 가리지 않게)
      let yTop = 30; const yB = {bl: sz.height - 8, br: sz.height - 8}; const fs = MOBILE ? 10.5 : 11.5, rh = MOBILE ? 17 : 19;
      tables.forEach(T => { ctx.font = `700 ${fs}px Pretendard, sans-serif`;
        const cw = [0, 1, 2].map(j => Math.max(...T.rows.map(r => r[j] ? ctx.measureText(r[j]).width : 0)));
        const w = Math.max(ctx.measureText(T.title).width + 16, cw[0] + cw[1] + cw[2] + 36), h = rh * (T.rows.length + 1) + 8, ps = sz.width < 720 ? 'br' : T.pos || 'br';
        const x = ps === 'bl' ? 8 : sz.width - w - 8, y = yB[ps] - h; yB[ps] -= h + 6;
        ctx.fillStyle = 'rgba(19,23,34,.9)'; aRR(ctx, x, y, w, h, 7); ctx.fill(); ctx.strokeStyle = '#2E3548'; ctx.lineWidth = 1; aRR(ctx, x + .5, y + .5, w - 1, h - 1, 7); ctx.stroke();
        ctx.textBaseline = 'middle'; ctx.fillStyle = '#9AA0B4'; ctx.fillText(T.title, x + 8, y + 4 + rh / 2);
        T.rows.forEach((r, k) => { const yy = y + 4 + rh * (k + 1.5); ctx.fillStyle = '#C8CCD8'; ctx.fillText(r[0], x + 8, yy); ctx.fillStyle = r[3] || '#fff'; ctx.fillText(r[1], x + 20 + cw[0], yy);
          ctx.fillStyle = '#8C92A6'; if (r[2]) ctx.fillText(r[2], x + 30 + cw[0] + cw[1], yy); });
        ctx.textBaseline = 'alphabetic'; });
      if (notes.length) { let y = yTop + 10; notes.forEach(n => { aPill(ctx, n, sz.width - 8, y, 'rgba(42,46,57,.95)', '#C8CCD8', 'r', true); y += 20; }); }
      ctx.restore(); }); }
}
const proLayer = new ProLayer(); candle.attachPrimitive(proLayer);
try { if (dlg.classList.contains('show')) renderItems(); } catch (e) {}
"""

PRO_CSS = r"""
 /* 지표 창 정리: 같은 크기 알약(이름 + 작은 설명) · 켜진 지표 줄 · 묶음 제목 */
 .ipills{display:grid!important;grid-template-columns:repeat(auto-fill,minmax(158px,1fr));gap:6px;padding:0 4px}
 .ipill{position:relative;display:flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:2px;min-width:0;min-height:50px;padding:7px 30px 7px 11px;background:#1A1E2A;border:1px solid #2A2E39;border-radius:10px;text-align:left;cursor:pointer;font-family:inherit;color:#E6E8EE}
 .ipill b{font-size:13px;font-weight:800;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .ipill small{font-size:11px;color:#7C8294;font-weight:600;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .ipill.on{background:#1E2A4A;border-color:#2962FF} .ipill.on small{color:#9DB4F0}
 .ipill.on::after{content:'';position:absolute;right:11px;top:11px;width:7px;height:7px;border-radius:50%;background:#5B8CFF}
 .ipill .gear{position:absolute;right:4px;bottom:4px;display:inline-flex;padding:3px;border-radius:7px;color:#9AA0B4}
 .ipill .gear:hover{background:#363A45;color:#fff}
 .ipill.pro b{color:#FFD54F} .ipill.pro.on b{color:#FFE082}
 @media (hover:hover){ .ipill:hover{border-color:#4A5A8A} }
 .onrow{display:flex;align-items:center;gap:6px;overflow-x:auto;padding:4px 4px 8px;margin-bottom:2px;border-bottom:1px solid #232838}
 .onrow .onl{flex:none;font-size:12px;font-weight:800;color:#8C92A6;padding-right:2px}
 .onc{flex:none;display:inline-flex;align-items:center;gap:5px;background:#1E2A4A;border:1px solid #2F4A8A;border-radius:16px;padding:3px 3px 3px 9px;font-size:12px;font-weight:700;color:#E6E8EE;white-space:nowrap}
 .onc i{width:7px;height:7px;border-radius:50%;flex:none}
 .onc em{font-style:normal;max-width:150px;overflow:hidden;text-overflow:ellipsis}
 .onc button{background:transparent;border:0;color:#9AA0B4;font-size:12px;cursor:pointer;padding:3px 5px;border-radius:10px;font-family:inherit;line-height:1}
 .onc button:hover{background:#2A3550;color:#fff}
 .ghd{display:flex;align-items:baseline;gap:6px;padding:14px 8px 4px;font-size:13px;font-weight:800;color:#E6E8EE}
 .ghd small{font-size:11px;font-weight:600;color:#6C7286}
 .ghd.pro{color:#FFD54F}
 .it .ds{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;line-height:1.4}
 .it > div:not(.bt){min-width:0}
 .items{overscroll-behavior:contain;-webkit-overflow-scrolling:touch}
 #dlg .items,#dlg .cats,.onrow{scrollbar-width:thin;scrollbar-color:#363A45 transparent}
 .onc button{display:inline-flex;align-items:center}
 @media (max-width:640px){
   .ipills{grid-template-columns:repeat(2,minmax(0,1fr))}
   .ipill{min-height:48px}
   .onrow{margin:0 -2px}
 }
"""

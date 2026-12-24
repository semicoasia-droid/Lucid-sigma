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
// 횡보장 판단: ADX 가 약하거나(18 미만) 초피니스가 높으면(61.8 초과) 신호를 거름
let PR_CH = null;
function prChoppy() { const key = N + ':' + C[N - 1]; if (PR_CH && PR_CH.k === key) return PR_CH.v;
  const [ad] = adx(14), t1 = tr(), n = 14, hi = hh(H, n), lo = ll(L, n), v = new Array(N).fill(false);
  for (let i = n; i < N; i++) { let s = 0; for (let j = i - n + 1; j <= i; j++) s += t1[j]; const rg = hi[i] - lo[i];
    const ch = rg > 0 ? 100 * Math.log10(s / rg) / Math.log10(n) : 100; v[i] = (ad[i] != null && ad[i] < 18) || ch > 61.8; }
  PR_CH = {k: key, v}; return v; }
// 신호는 마감된 봉으로만 (마지막 진행 중인 봉은 빼서 나중에 바뀌지 않음 = 리페인팅 없음)
function prSignals(th, flt) { const s = prScore(), ev = [], chop = flt ? prChoppy() : null;
  for (let i = 1; i < N - 1; i++) { if (s[i] == null || s[i - 1] == null || (chop && chop[i])) continue;
    if (s[i] >= th && s[i - 1] < th) ev.push({i, dir: 1, s: s[i]}); else if (s[i] <= -th && s[i - 1] > -th) ev.push({i, dir: -1, s: s[i]}); }
  return ev; }
const prMax = () => MOBILE ? 5 : 9;
// 장 시작 시각을 한국 시각으로 (한국 주식 09:00 · 미국 주식 23:30, 서머타임이면 22:30)
const prOpenKst = t => { const sym = String(typeof SYM !== 'undefined' ? SYM : '');
  if (/\.(KS|KQ)$/i.test(sym) || /^\d{6}$/.test(sym)) return ' · 09:00~';
  if (sym.includes('.') || sym.includes('=') || sym.startsWith('^')) return '';
  try { const z = new Intl.DateTimeFormat('en-US', {timeZone: 'America/New_York', timeZoneName: 'short'}).format(new Date(t * 1000 + 5 * 3600e3)); return z.includes('EDT') ? ' · KST 22:30~' : ' · KST 23:30~'; } catch (e) { return ''; } };
const prDate = i => { const d = new Date((D.intraday ? kst(D.t[i]) : D.t[i]) * 1000), z = n => String(n).padStart(2, '0'), s = `${String(d.getUTCFullYear()).slice(2)}.${z(d.getUTCMonth() + 1)}.${z(d.getUTCDate())}`;
  return D.intraday ? `${s} ${z(d.getUTCHours())}:${z(d.getUTCMinutes())}` : s; };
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
  sig: {nm: '신호 합의 화살표', pro: 1, al: 'buy sell signal arrow consensus 매수 매도 신호 화살표 합의 강도', cat: 'trend', ov: 1, ps: [['th', '합의 기준 (6개 중)', 4], ['flt', '횡보장 거르기 (1 켬 · 0 끔)', 1]], cs: ['#089981', '#F23645'],
    desc: '이평 · MACD · RSI · 슈퍼트렌드 · 200일선 · ADX 6가지가 한쪽으로 모이면 화살표 (숫자 = 강도) · 마감된 봉으로만 계산해 나중에 바뀌지 않고, 횡보장 신호는 걸러요', sd: '6가지 지표가 같은 방향',
    calc: () => [], lab: p => `신호 합의 ${p.th}/6`,
    draw: (p, inst) => { const ev = prSignals(Math.max(2, Math.min(6, Math.round(p.th))), p.flt).filter(e => e.i > N - 260).slice(-prMax() * 2), fg = [];
      ev.forEach(e => fg.push({tri: {i: e.i, p: e.dir > 0 ? L[e.i] : H[e.i], dir: e.dir, c: e.dir > 0 ? prCol(inst, 0, '#089981') : prCol(inst, 1, '#F23645')}}));
      return {fg}; }},
  tgt: {nm: '목표가 · 손절가 자동 (ATR)', pro: 1, al: 'target stop loss take profit atr 목표가 손절가 익절 tp sl', cat: 'trend', ov: 1, ps: [['m', '손절 거리 (ATR 배수)', 1.5], ['th', '신호 합의 기준', 4], ['flt', '횡보장 거르기 (1 켬 · 0 끔)', 1]], cs: ['#00E676', '#FF5252', '#90A4AE'],
    desc: '가장 최근 합의 신호 자리에서 손절(ATR × 배수)과 목표 1R · 2R · 3R 을 그어 줘요', sd: '최근 신호의 목표·손절',
    calc: () => [], lab: p => `목표·손절 ATR×${p.m}`,
    draw: (p, inst) => { const ev = prSignals(Math.max(2, Math.min(6, Math.round(p.th))), p.flt), e = ev[ev.length - 1], fg = [], E = N - 1 + (MOBILE ? 6 : 14);
      if (!e || e.i < N - 150) return {fg: [{note: '최근 150봉 안에 합의 신호가 없어요'}]};
      const a = prA(14)[e.i] || Math.abs(C[e.i]) * .02, en = C[e.i], r = p.m * a, d = e.dir, up = prCol(inst, 0, '#00E676'), dn = prCol(inst, 1, '#FF5252');
      const add = (pr, txt, c, dash) => { fg.push({seg: [e.i, pr, E, pr], c, w: 1.3, dash}); fg.push({tag: {p: pr, txt: `${txt} ${f(pr)}`, c, key: 1}}); };   // 핵심 숫자: 휴대폰에서도 항상
      add(en, '진입', prCol(inst, 2, '#90A4AE'), [2, 3]); add(en - d * r, '손절', dn, [6, 4]);
      [1, 2, 3].forEach(k => add(en + d * r * k, `목표 ${k}R`, up, [4, 4]));
      fg.push({pill: {i: e.i, p: d > 0 ? L[e.i] : H[e.i], dy: d > 0 ? 16 : -16, txt: d > 0 ? '▲ 기준 신호' : '▼ 기준 신호', c: d > 0 ? up : dn, fg: '#0E1117', al: 'c', small: 1}});
      return {fg}; }},
  smc: {nm: '시장 구조 (BOS · CHoCH)', pro: 1, al: 'smc smart money structure bos choch hh hl lh ll 스마트머니 구조 돌파 전환', cat: 'trend', ov: 1, ps: [['k', '꼭짓점 강도 (좌우 봉)', 5]], cs: ['#00E676', '#FF5252'],
    desc: '꼭짓점에 HH·HL·LH·LL 표시 + 구조 돌파(BOS: 같은 방향 이어짐) · 전환(CHoCH: 방향이 바뀜)', sd: '고점·저점 구조와 전환',
    calc: () => [], lab: p => `시장 구조 ${p.k}`,
    draw: (p, inst) => { const k = Math.max(2, Math.round(p.k)), sw = prSw(k, Math.max(0, N - 400)), fg = [], up = prCol(inst, 0, '#00BCD4'), dn = prCol(inst, 1, '#E91E63');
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
        fg.push({pill: {i: (e.a + e.i) / 2, p: e.p, dy: e.up ? -10 : 10, txt: e.t === 'CHoCH' ? '전환 CHoCH' : '돌파 BOS', c, fg: '#0E1117', al: 'c', small: 1, tg: {seg: [e.a, e.p, e.i, e.p]}}}); });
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
      sweeps.sort((x, y) => x.j - y.j).slice(-(MOBILE ? 4 : 7)).forEach(s => fg.push({pill: {i: s.j, p: s.p, dy: s.hi ? -12 : 12, txt: s.hi ? '위 쓸고 감' : '아래 쓸고 감', c: c2, fg: '#fff', tg: {hl: s.p}, al: 'c', small: 1}}));
      return {fg}; }},
  pdz: {nm: '비싼 구간 · 싼 구간', pro: 1, al: 'premium discount equilibrium 프리미엄 디스카운트 균형 비싼 싼', cat: 'trend', ov: 1, ps: [['n', '범위 (최근 몇 봉)', 120]], cs: ['#F23645', '#089981'],
    desc: '최근 범위의 위쪽 절반 = 비싼 구간 · 아래쪽 절반 = 싼 구간 · 가운데 = 균형선', sd: '지금 비싼지 싼지',
    calc: () => [], lab: p => `비싼·싼 구간 ${p.n}`,
    draw: (p, inst) => { const n = Math.min(N, Math.max(10, Math.round(p.n))), a = N - n; let hi = -Infinity, lo = Infinity; for (let i = a; i < N; i++) { hi = Math.max(hi, H[i]); lo = Math.min(lo, L[i]); }
      const mid = (hi + lo) / 2, E = N - 1 + (MOBILE ? 6 : 12), r = prCol(inst, 0, '#F23645'), g = prCol(inst, 1, '#089981'), pos = hi > lo ? Math.round((C[N - 1] - lo) / (hi - lo) * 100) : 50;
      return {bg: [{box: [a, E, mid + (hi - mid) * .5, hi], c: r, al: .06, lab: '비싼 구간'}, {box: [a, E, lo, mid - (mid - lo) * .5], c: g, al: .06, lab: '싼 구간'}],
        fg: [{seg: [a, mid, E, mid], c: '#B0BEC5', w: 1, dash: [6, 4]}, {lt: {p: mid, s: `균형 · 지금 ${pos}% 위치`, c: '#B0BEC5', i: a}}]}; }},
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
      const chip = rows.map(r => r[0].replace(/봉$/, '') + (r[1][0] === '▲' ? '↗' : r[1][0] === '▼' ? '↘' : r[1][0] === '→' ? '→' : '·')).join(' ');
      return {table: {title: `다중 시간대 추세 · 오름 ${ups} · 내림 ${dns}`, rows, pos: 'bl', short: '다중 시간대', chip}}; }},
  vspike: {nm: '거래량 급증 · 고래 발자국', pro: 1, al: 'volume spike whale unusual volume 거래량 급증 고래 대량 거래 이상 거래', cat: 'vol', ov: 1, ps: [['n', '평소 거래량 기간', 20], ['m', '몇 배부터', 2.5]], cs: ['#00E676', '#FF5252'],
    desc: '평소보다 거래량이 크게 터진 봉에 배수를 표시 — 큰손이 움직였을 수 있는 자리 (양봉 초록 · 음봉 빨강)', sd: '평소보다 거래 터진 봉',
    calc: () => [], lab: p => `거래량 급증 ×${p.m}`,
    draw: (p, inst) => { const a = sma(V, Math.max(2, Math.round(p.n))), ev = [];
      for (let i = Math.max(0, N - 250); i < N; i++) { if (!a[i - 1] || !V[i]) continue; const r = V[i] / a[i - 1]; if (r >= p.m) ev.push({i, r}); }
      const top = ev.sort((x, y) => y.r - x.r).slice(0, MOBILE ? 6 : 12), fg = [], bg = [];
      top.forEach(e => { const upc = C[e.i] >= O[e.i], c = upc ? prCol(inst, 0, '#00E676') : prCol(inst, 1, '#FF5252');
        bg.push({box: [e.i - .45, e.i + .45, L[e.i], H[e.i]], c, al: .22});
        fg.push({pill: {i: e.i, p: upc ? H[e.i] : L[e.i], dy: upc ? -12 : 12, txt: `×${e.r.toFixed(1)}`, c, fg: '#0E1117', al: 'c', small: 1, tg: {box: [e.i - .45, e.i + .45, L[e.i], H[e.i]]}}}); });
      return {fg, bg}; }},
  div: {nm: '다이버전스 자동 (RSI · MACD)', pro: 1, al: 'divergence rsi macd bullish bearish 다이버전스 괴리 강세 약세', cat: 'osc', ov: 1, ps: [['k', '꼭짓점 강도', 5], ['src', '기준 (1=RSI · 2=MACD · 3=둘 다)', 3]], cs: ['#00BCD4', '#E91E63'],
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
        fg.push({seg: [d.a, d.pa, d.b, d.pb], c, w: 1.2});
        if (!found.some(e => e !== d && e.hi === d.hi && e.b > d.b && e.b - d.b < 12)) fg.push({txt2: {i: d.b, p: d.pb, dy: d.hi ? -5 : 5, s: `${d.hi ? '약세' : '강세'} 다이버`, c, tg: {seg: [d.a, d.pa, d.b, d.pb]}}}); });   // 가까이 겹치면 마지막 것만 글자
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
  sess: {nm: '세션 고가·저가 · 개장 범위', pro: 1, al: 'session high low asia london new york opening range orb 세션 아시아 런던 뉴욕 개장 30분', cat: 'trend', ov: 1, ps: [['d', '최근 며칠 (거래일)', 3], ['m', '개장 범위 (분)', 30]], cs: ['#FFB74D', '#4FC3F7', '#BA68C8'],
    desc: '분봉 전용 · 코인 = 아시아 · 런던 · 뉴욕 시간대 고가·저가 상자 · 주식 = 장 시작 후 30분 범위(돌파를 많이 봐요)', sd: '시간대별 고가·저가',
    calc: () => [], lab: () => D.coin ? '세션 고·저' : '개장 범위',
    draw: (p, inst) => { if (!D.intraday) return {fg: [{note: '세션 표시는 분봉 차트에서 보여요'}]};
      // 시각: 코인 = UTC 벽시계 · 주식 = 그 거래소 현지 시각 (야후 기준). 이름표는 한국 시각(KST)으로 적어 줌
      const bg = [], fg = [], days = Math.max(1, Math.round(p.d)), dt = [];
      for (let i = Math.max(1, N - 400); i < N; i++) dt.push(D.t[i] - D.t[i - 1]); dt.sort((a, b) => a - b);
      const bi = dt.length ? dt[Math.floor(dt.length / 2)] : 3600;   // 봉 하나 길이(초)
      const dayList = []; for (let i = N - 1; i >= 0 && dayList.length < days; i--) { const d = prDay(D.t[i]); if (!dayList.includes(d)) dayList.push(d); }
      const box = (a, b, lo, hi, c, txt) => { bg.push({box: [a - .4, b + .4, lo, hi], c, al: .06, line: 1});
        fg.push({pill: {i: a, p: hi, dy: -1, txt, c, fg: '#0E1117', al: 'l', small: 1, tg: {box: [a - .4, b + .4, lo, hi]}}}); };
      if (D.coin) { if (bi > 3600) return {fg: [{note: '세션 상자는 1시간봉 이하에서 보여요 (봉 경계가 세션 시각과 안 맞음)'}]};
        const S = [['아시아', 0, 8, '09~17시', prCol(inst, 0, '#FFB74D')], ['런던', 7, 16, '16~01시', prCol(inst, 1, '#4FC3F7')], ['뉴욕', 13, 22, '22~07시', prCol(inst, 2, '#BA68C8')]];
        dayList.forEach(d => S.forEach(([nm, h0, h1, kst, c]) => { let a = -1, b = -1, hi = -Infinity, lo = Infinity;
          for (let i = 0; i < N; i++) { const t = D.t[i]; if (prDay(t) !== d) continue; const hr = (t % 86400) / 3600; if (hr < h0 || hr >= h1) continue; if (a < 0) a = i; b = i; hi = Math.max(hi, H[i]); lo = Math.min(lo, L[i]); }
          if (a >= 0) box(a, b, lo, hi, c, `${nm} (KST ${kst})`); })); }
      else { const mins = Math.max(Math.round(p.m), Math.round(bi / 60)), lab = bi / 60 > p.m ? `개장 첫 봉 ${mins >= 60 ? mins / 60 + '시간' : mins + '분'}` : `개장 ${mins}분`;
        dayList.forEach(d => { let a = -1, b = -1, e = -1, hi = -Infinity, lo = Infinity, t0 = null;
          for (let i = 0; i < N; i++) { const t = D.t[i]; if (prDay(t) !== d) continue; if (t0 == null) t0 = t; e = i; if (t - t0 < mins * 60) { if (a < 0) a = i; b = i; hi = Math.max(hi, H[i]); lo = Math.min(lo, L[i]); } }
          if (a >= 0 && e > b) { const c = prCol(inst, 0, '#FFB74D'); box(a, b, lo, hi, c, lab + prOpenKst(D.t[a])); fg.push({seg: [b, hi, e, hi], c, w: 1, dash: [3, 3]}); fg.push({seg: [b, lo, e, lo], c, w: 1, dash: [3, 3]}); } }); }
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
      best.forEach(z => { const h = Math.max(z.hi - z.lo, a * .15), mid = (z.lo + z.hi) / 2; bg.push({box: [N - 60, E, mid - h / 2, mid + h / 2], c, al: Math.min(.12, .06 + z.s * .01), lab: `겹침 ${z.s % 1 ? z.s.toFixed(1) : z.s}점 · ${[...z.nm].slice(0, 3).join('·')}`}); });
      if (!best.length) fg.push({note: '기준 점수 이상 겹친 가격대가 없어요'});
      return {bg, fg}; }},
  srz: {nm: '지지·저항 존 강도', pro: 1, al: 'support resistance zone strength 지지 저항 존 강도 매물', cat: 'trend', ov: 1, ps: [['k', '꼭짓점 강도', 4]], cs: ['#089981', '#F23645'],
    desc: '여러 번 멈춘 가격을 띠(존)로 — 닿은 횟수와 그때 거래량으로 강도 ★ 1~5', sd: '여러 번 멈춘 가격 띠',
    calc: () => [], lab: () => '지지·저항 존',
    draw: (p, inst) => { const k = Math.max(2, Math.round(p.k)), sw = prSw(k, Math.max(0, N - 400)), a = prLast(prA(14)) || Math.abs(C[N - 1]) * .01, px = C[N - 1], va = sma(V, 20);
      const pts = sw.hs.map(i => ({i, v: H[i], w: va[i] ? Math.min(3, (V[i] || 0) / va[i]) : 1})).concat(sw.ls.map(i => ({i, v: L[i], w: va[i] ? Math.min(3, (V[i] || 0) / va[i]) : 1}))).sort((x, y) => x.v - y.v);
      const zs = []; pts.forEach(q => { const z = zs[zs.length - 1]; if (z && q.v - z.hi <= a * .5) { z.hi = q.v; z.n++; z.w += q.w; z.a = Math.min(z.a, q.i); } else zs.push({lo: q.v, hi: q.v, n: 1, w: q.w, a: q.i}); });   // a = 이 존에 처음 닿은 봉
      const good = zs.filter(z => z.n >= 2), sup = good.filter(z => z.hi < px).sort((x, y) => y.hi - x.hi).slice(0, MOBILE ? 2 : 3), res = good.filter(z => z.lo >= px).sort((x, y) => x.lo - y.lo).slice(0, MOBILE ? 2 : 3);
      const E = N - 1 + (MOBILE ? 6 : 12), bg = [], fg = [];
      sup.concat(res).forEach(z => { const isS = z.hi < px, c = isS ? prCol(inst, 0, '#089981') : prCol(inst, 1, '#F23645'), st = Math.max(1, Math.min(5, Math.round(z.n + z.w / 2 - 1)));
        const h = Math.max(z.hi - z.lo, a * .25), mid = (z.lo + z.hi) / 2;   // 처음 닿은 봉부터 · 강할수록 조금 진하게 (8~12%)
        bg.push({box: [z.a, E, mid - h / 2, mid + h / 2], c, al: .07 + st * .01, lab: `${isS ? '지지' : '저항'} 존 ★${st} · ${z.n}번`}); });
      return {bg, fg}; }},
  bt: {nm: '신호 성적표 (과거 검증)', pro: 1, al: 'backtest win rate 백테스트 승률 성적 과거 검증', cat: 'trend', ov: 1, ps: [['h', '몇 봉 뒤 결과', 10], ['th', '신호 합의 기준', 4], ['flt', '횡보장 거르기 (1 켬 · 0 끔)', 1], ['k', '최근 신호 몇 개 보기', 5]], cs: ['#00E676', '#FF5252'],
    desc: "이 종목에서 '신호 합의'가 과거에 나온 뒤 h봉 뒤 결과 — 횟수 · 맞은 비율 · 평균 (과거일 뿐 미래를 보장하지 않아요)", sd: '이 종목에서 신호가 맞았나',
    calc: () => [], lab: p => `신호 성적표 ${p.h}봉`,
    draw: (p, inst) => { const h = Math.max(1, Math.round(p.h)), ev = prSignals(Math.max(2, Math.min(6, Math.round(p.th))), p.flt).filter(e => e.i + h < N), rows = []; let nAll = 0, nWin = 0;
      [[1, '▲ 상승 합의', prCol(inst, 0, '#00E676')], [-1, '▼ 하락 합의', prCol(inst, 1, '#FF5252')]].forEach(([d, nm, c]) => {
        const rs = ev.filter(e => e.dir === d).map(e => (C[e.i + h] / C[e.i] - 1) * 100 * d);
        if (!rs.length) { rows.push([nm, '0번', '', c]); return; }
        const win = rs.filter(x => x > 0).length / rs.length * 100, avg = rs.reduce((s, x) => s + x, 0) / rs.length; nAll += rs.length; nWin += rs.filter(x => x > 0).length;
        rows.push([nm, `${rs.length}번 · 맞음 ${win.toFixed(0)}%`, `평균 ${avg >= 0 ? '+' : ''}${avg.toFixed(1)}%`, c]); });
      const kk = Math.max(0, Math.min(10, Math.round(p.k ?? 5)));
      if (kk) { rows.push(['최근 신호', '결과 (손실 포함)', '', '#7C8294']);
        ev.slice(-kk).reverse().forEach(e => { const r = (C[e.i + h] / C[e.i] - 1) * 100 * e.dir;
          rows.push([prDate(e.i), `${e.dir > 0 ? '▲' : '▼'} ${r >= 0 ? '+' : ''}${r.toFixed(1)}%`, `${f(C[e.i])}에서`, r >= 0 ? '#00E676' : '#FF5252']); }); }
      return {table: {title: `신호 성적표 · ${h}봉 뒤 · 참고용`, rows, pos: 'br', short: '신호 성적', chip: nAll ? `${Math.round(nWin / nAll * 100)}%` : '없음'}}; }},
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
// ---- ★ 프리미엄 2차: 오실레이터 모음 · 예상 범위 · 오더블록 정밀 · 거래량 프로필 · 하모닉 · 갭 통계 ----
function prWT(n1, n2) { const ap = C.map((c, i) => (H[i] + L[i] + c) / 3), esa = ema(ap, n1), d = ema(ap.map((x, i) => esa[i] == null ? 0 : Math.abs(x - esa[i])), n1);
  const ci = ap.map((x, i) => esa[i] == null || !d[i] ? 0 : (x - esa[i]) / (0.015 * d[i])), w1 = ema(ci, n2), w2 = sma(w1.map(x => x ?? 0), 4);
  return [w1, w2.map((x, i) => w1[i] == null ? null : x)]; }
function prZig(m) {   // 지그재그 꼭짓점: ATR × m 만큼 반대로 움직여야 확정 (마지막 것은 진행 중 = live)
  const a = prA(14), pv = []; let dir = 0, ei = 0, ep = 0, hi = H[0], lo = L[0], hiI = 0, loI = 0;
  for (let i = 1; i < N; i++) { const th = (a[i] || Math.abs(C[i]) * .02) * m;
    if (dir === 0) { if (H[i] > hi) { hi = H[i]; hiI = i; } if (L[i] < lo) { lo = L[i]; loI = i; }
      if (hi - lo > th) { if (hiI > loI) { pv.push({i: loI, p: lo, hi: 0}); dir = 1; ep = hi; ei = hiI; } else { pv.push({i: hiI, p: hi, hi: 1}); dir = -1; ep = lo; ei = loI; } } continue; }
    if (dir === 1) { if (H[i] > ep) { ep = H[i]; ei = i; } else if (ep - L[i] > th) { pv.push({i: ei, p: ep, hi: 1}); dir = -1; ep = L[i]; ei = i; } }
    else { if (L[i] < ep) { ep = L[i]; ei = i; } else if (H[i] - ep > th) { pv.push({i: ei, p: ep, hi: 0}); dir = 1; ep = H[i]; ei = i; } } }
  if (dir) pv.push({i: ei, p: ep, hi: dir === 1 ? 1 : 0, live: 1});
  return pv; }
function prProfile(a, b, rows, vaPct) { let lo = Infinity, hi = -Infinity; for (let i = a; i <= b; i++) { lo = Math.min(lo, L[i]); hi = Math.max(hi, H[i]); }
  if (!(hi > lo)) return null; const w = (hi - lo) / rows, up = new Array(rows).fill(0), dn = new Array(rows).fill(0);
  for (let i = a; i <= b; i++) { const v = V[i] || 0; if (!v) continue; const r0 = Math.max(0, Math.floor((L[i] - lo) / w)), r1 = Math.min(rows - 1, Math.floor((H[i] - lo) / w)), share = v / (r1 - r0 + 1);
    for (let r = r0; r <= r1; r++) (C[i] >= O[i] ? up : dn)[r] += share; }
  const tot = up.map((x, r) => x + dn[r]), all = tot.reduce((s, x) => s + x, 0) || 1; let poc = 0; tot.forEach((x, r) => { if (x > tot[poc]) poc = r; });
  let va = tot[poc], u = poc, d = poc; while (va / all < vaPct / 100 && (u < rows - 1 || d > 0)) { const nu = u < rows - 1 ? tot[u + 1] : -1, nd = d > 0 ? tot[d - 1] : -1; if (nu >= nd) { u++; va += nu; } else { d--; va += nd; } }
  return {lo, hi, w, up, dn, tot, mx: Math.max(...tot) || 1, poc, vah: lo + (u + 1) * w, val: lo + d * w, pocP: lo + (poc + .5) * w}; }
const HARM = [['가틀리', [.618, .618], [.382, .886], [1.27, 1.618], [.786, .786]], ['배트', [.382, .5], [.382, .886], [1.618, 2.618], [.886, .886]],
  ['버터플라이', [.786, .786], [.382, .886], [1.618, 2.618], [1.27, 1.618]], ['크랩', [.382, .618], [.382, .886], [2.24, 3.618], [1.618, 1.618]]];
const hIn = (v, [a, b], t) => v >= a - t && v <= b + t;

Object.assign(IND, {
  omx: {nm: '오실레이터 모음 (웨이브 · 자금 · RSI · 다이버전스)', pro: 1, al: 'oscillator matrix wavetrend money flow rsi divergence cipher 오실레이터 모음 웨이브트렌드 자금 흐름 다이버전스 점', cat: 'osc',
    ps: [['a', '웨이브 기간 1', 10], ['b', '웨이브 기간 2', 21], ['mf', '자금 흐름 기간', 60], ['ob', '과열 선', 60]], cs: ['#4FC3F7', '#1565C0', '#9AA0B4', '#FFD54F', '#00E676', '#FF5252', '#69F0AE', '#FF8A80'],
    lv: p => [p.ob, -p.ob, 0], desc: '한 칸에 웨이브(파란 선 2개) · 자금 흐름(막대: 위 = 들어옴) · RSI(노란 선) · 교차 점(초록 = 위로 · 빨강 = 아래로) · 큰 점 = 다이버전스. 과열·침체 선 밖에서 나오는 교차가 더 의미 있어요', sd: '웨이브·자금·RSI 한 칸',
    calc: p => { const [w1, w2] = prWT(p.a, p.b), mf = sma(C.map((c, i) => H[i] > L[i] ? (c - O[i]) / (H[i] - L[i]) * 150 : 0), p.mf), r = rsiA(C, 14);
      const ux = new Array(N).fill(null), dx = new Array(N).fill(null), bd = new Array(N).fill(null), sd = new Array(N).fill(null);
      for (let i = 1; i < N; i++) { if (w1[i] == null || w2[i] == null || w1[i - 1] == null || w2[i - 1] == null) continue;
        if (w1[i - 1] <= w2[i - 1] && w1[i] > w2[i]) ux[i] = w2[i]; else if (w1[i - 1] >= w2[i - 1] && w1[i] < w2[i]) dx[i] = w2[i]; }
      let pl = null, ph = null;   // 웨이브 꼭짓점끼리 비교 (확정된 꼭짓점만)
      for (let i = 3; i < N - 2; i++) { if (w1[i] == null) continue;
        if (w1[i] < w1[i - 1] && w1[i] <= w1[i + 1] && w1[i] < w1[i - 2] && w1[i] <= w1[i + 2] && w1[i] < -20) { if (pl && i - pl.i < 60 && L[i] < pl.p && w1[i] > pl.w) bd[i] = w1[i]; pl = {i, p: L[i], w: w1[i]}; }
        if (w1[i] > w1[i - 1] && w1[i] >= w1[i + 1] && w1[i] > w1[i - 2] && w1[i] >= w1[i + 2] && w1[i] > 20) { if (ph && i - ph.i < 60 && H[i] > ph.p && w1[i] < ph.w) sd[i] = w1[i]; ph = {i, p: H[i], w: w1[i]}; } }
      return [{v: w1}, {v: w2}, {h: mf}, {v: r.map(x => x == null ? null : (x - 50) * 1.6)}, {v: ux, dot: 2.5}, {v: dx, dot: 2.5}, {v: bd, dot: 4.5}, {v: sd, dot: 4.5}]; },
    lab: p => `오실레이터 모음 ${p.a}·${p.b}`},
  fcr: {nm: '예상 범위 · 평균 회귀선', pro: 1, al: 'forecast range projection cone mean reversion 예상 범위 예측 평균 회귀 콘', cat: 'band', ov: 1,
    ps: [['k', '앞으로 몇 봉', 10], ['m', '범위 배수 (ATR)', 1], ['n', 'ATR 기간', 14], ['ml', '평균 회귀 기간', 20]], cs: ['#4DD0E1', '#B0BEC5'],
    desc: '최근 흔들림(ATR)으로 앞으로 k봉 동안 보통 움직일 위·아래 범위를 부채꼴로 그려요 (안쪽 = 1배 · 바깥 = 2배) + 가격이 돌아오려는 평균선. 과거에 이 범위 안에 머문 비율도 보여 줘요', sd: '앞으로 움직일 범위',
    calc: p => [{v: sma(C, p.ml)}], lab: p => `예상 범위 ${p.k}봉`,
    draw: (p, inst) => { const a = prA(p.n), k = Math.max(1, Math.round(p.k)), at = prLast(a) || Math.abs(C[N - 1]) * .02, c0 = C[N - 1], col = prCol(inst, 0, '#4DD0E1');
      const band = m => { const u = [[N - 1, c0]], d = [[N - 1, c0]]; for (let j = 1; j <= k; j++) { u.push([N - 1 + j, c0 + m * p.m * at * Math.sqrt(j)]); d.push([N - 1 + j, c0 - m * p.m * at * Math.sqrt(j)]); } return u.concat(d.reverse()); };
      let hit = 0, tot = 0; for (let i = Math.max(p.n, N - 500); i < N - k; i++) { if (!a[i]) continue; tot++; if (Math.abs(C[i + k] - C[i]) <= p.m * a[i] * Math.sqrt(k)) hit++; }
      const up = c0 + p.m * at * Math.sqrt(k), dn = c0 - p.m * at * Math.sqrt(k), mean = prLast(sma(C, p.ml)), E = N - 1 + k;
      return {bg: [{poly: band(2), c: col, al: .06}, {poly: band(1), c: col, al: .13}],
        fg: [{seg: [N - 1, c0, E, up], c: col, w: 1.2, dash: [4, 3]}, {seg: [N - 1, c0, E, dn], c: col, w: 1.2, dash: [4, 3]},
          {pill: {i: E, p: up, dy: -1, txt: MOBILE ? `▲ 예상 ${f(up)}` : `예상 위 ${f(up)}`, c: col, al: 'c', key: 1, tg: {pts: [[N - 1, c0], [E, up]], tgt: up}}},   // 핵심 숫자: 휴대폰은 짧게 · 항상 보임
          {pill: {i: E, p: dn, dy: 1, txt: MOBILE ? `▼ 예상 ${f(dn)}${tot ? ` · ${Math.round(hit / tot * 100)}%` : ''}` : `예상 아래 ${f(dn)}${tot ? ` · 과거 ${Math.round(hit / tot * 100)}% 범위 안` : ''}`, c: col, al: 'c', key: 1, tg: {pts: [[N - 1, c0], [E, dn]], tgt: dn}}},
          ...(mean != null ? [{tag: {p: mean, txt: `${MOBILE ? '평균' : '평균 회귀선'} ${f(mean)}`, c: prCol(inst, 1, '#B0BEC5'), key: 1}}] : [])]}; }},
  obx: {nm: '오더블록 정밀 (신뢰도 · 브레이커)', pro: 1, al: 'order block breaker mitigation smc ict 오더블록 브레이커 완화 미완화 신뢰도', cat: 'trend', ov: 1,
    ps: [['d', '급등락 기준 (ATR 배수)', 1.5], ['n', '최근 몇 봉에서', 300]], cs: ['#2962FF', '#FF9800', '#787B86'],
    desc: '크게 오르기(내리기) 직전 마지막 반대 캔들 = 오더블록. 점수(0~100) = 움직인 크기 · 거래량 · 구조 돌파 여부. 미완화 = 아직 안 돌아옴 · 완화 = 한 번 닿음 · 브레이커 = 뚫려서 역할이 바뀜', sd: '점수 붙은 오더블록',
    calc: () => [], lab: () => '오더블록 정밀',
    draw: (p, inst) => { const a = prA(14), va = sma(V, 20), E = N - 1 + (MOBILE ? 6 : 12), from = Math.max(12, N - Math.round(p.n)), obs = [];
      for (let i = from; i < N - 3; i++) { const at = a[i]; if (!at) continue;
        for (const bull of [1, 0]) { if (bull ? C[i] >= O[i] : C[i] <= O[i]) continue;
          let mv = 0, vr = 0, end = i; for (let j = i + 1; j <= Math.min(N - 1, i + 3); j++) { const m = bull ? C[j] - H[i] : L[i] - C[j]; if (m > mv) { mv = m; end = j; } vr = Math.max(vr, va[j] ? (V[j] || 0) / va[j] : 1); }
          if (mv < p.d * at) continue;
          let bos = false; const lb = Math.max(0, i - 15); if (bull) { let m = -Infinity; for (let j = lb; j < i; j++) m = Math.max(m, H[j]); bos = C[end] > m; } else { let m = Infinity; for (let j = lb; j < i; j++) m = Math.min(m, L[j]); bos = C[end] < m; }
          const o = {i, bull, lo: L[i], hi: H[i], st: 'fresh', end, sc: Math.min(40, mv / at * 13) + Math.min(30, (vr - 1) * 15) + (bos ? 20 : 0)};
          for (let j = end + 1; j < N; j++) { if (o.st !== 'brk') { if (bull ? C[j] < o.lo : C[j] > o.hi) { o.st = 'brk'; o.bj = j; continue; } if (bull ? L[j] <= o.hi : H[j] >= o.lo) o.st = 'mit'; }
            else if (bull ? C[j] > o.hi : C[j] < o.lo) { o.st = 'dead'; break; } }
          if (o.st === 'fresh') o.sc += 10; o.sc = Math.round(Math.max(5, Math.min(100, o.sc))); obs.push(o); } }
      const px = C[N - 1], keep = [];
      obs.filter(o => o.st !== 'dead').sort((x, y) => y.sc - x.sc).forEach(o => { if (!keep.some(k => k.lo <= o.hi && o.lo <= k.hi)) keep.push(o); });
      const pick = st => keep.filter(st).sort((x, y) => Math.abs((x.lo + x.hi) / 2 - px) - Math.abs((y.lo + y.hi) / 2 - px));
      const sel = pick(o => o.st !== 'brk' && o.bull).slice(0, MOBILE ? 1 : 2).concat(pick(o => o.st !== 'brk' && !o.bull).slice(0, MOBILE ? 1 : 2), pick(o => o.st === 'brk').slice(0, 1));   // 가까운 것만
      const bg = [], fg = [];
      sel.forEach(o => { const brk = o.st === 'brk', c = brk ? prCol(inst, 2, '#787B86') : o.bull ? prCol(inst, 0, '#2962FF') : prCol(inst, 1, '#FF9800');
        const role = brk ? (o.bull ? '브레이커 (이제 저항)' : '브레이커 (이제 지지)') : `${o.bull ? '강세' : '약세'} OB`;
        const lab = `${role} ${o.sc}점 · ${o.st === 'fresh' ? '미완화' : o.st === 'mit' ? '완화' : '뚫림'}`;
        bg.push({box: [o.i - .4, bxEnd(o.i, o.end), o.lo, o.hi, bxW(lab)], c, al: brk ? .06 : o.st === 'fresh' ? .12 : .08, hatch: brk ? 1 : 0, lab}); });
      return {bg, fg}; }},
  vprof: {nm: '거래량 프로필 (POC · VAH · VAL)', pro: 1, al: 'volume profile vpvr fixed range session poc vah val value area 거래량 프로필 매물대 가치 영역', cat: 'vol', ov: 1, vis: 1,
    ps: [['mode', '범위 (1 보이는 화면 · 2 최근 n봉 · 3 구간별)', 1], ['n', '최근 몇 봉 (2번)', 200], ['rows', '가격 칸 수', 24], ['va', '가치 영역 %', 70]], cs: ['#FFEB3B', '#787B86', '#787B86'],
    desc: '가격대별로 거래된 양을 막대로 — POC = 가장 많이 거래된 가격 · VAH/VAL = 거래의 70%가 몰린 위·아래 끝. 보이는 화면 · 고정 범위 · 하루(주)별로 고를 수 있어요', sd: '가격대별 거래량 막대',
    calc: () => [], lab: p => `거래량 프로필 ${['', '보이는 화면', `최근 ${p.n}봉`, '구간별'][Math.round(p.mode)] || ''}`,
    draw: (p, inst) => { const rows = Math.max(8, Math.min(60, Math.round(p.rows))), mode = Math.round(p.mode), bg = [], fg = [], cP = prCol(inst, 0, '#FFEB3B'), cV = prCol(inst, 1, '#787B86'), cB = prCol(inst, 2, '#787B86'), E = N - 1 + (MOBILE ? 6 : 12);
      const one = (a, b, x0, len, lab) => { const pr = prProfile(a, b, rows, p.va); if (!pr) return;
        for (let r = 0; r < rows; r++) { const lo = pr.lo + r * pr.w, hi = lo + pr.w * .92, inVA = lo >= pr.val - 1e-9 && lo < pr.vah - 1e-9, fr = pr.tot[r] / pr.mx;
          if (len == null) bg.push({hbar: [lo, hi, fr], c: r === pr.poc ? cP : inVA ? cV : cB, al: r === pr.poc ? .35 : inVA ? .3 : .16});
          else bg.push({noext: 1, box: [x0, x0 + fr * len, lo, hi], c: r === pr.poc ? cP : inVA ? cV : cB, al: r === pr.poc ? .5 : inVA ? .3 : .18}); }
        const x1 = len == null ? E : x0 + len;
        fg.push({seg: [a, pr.pocP, x1, pr.pocP], c: aAlpha(cP, .85), w: 1}, {seg: [a, pr.vah, x1, pr.vah], c: aAlpha('#B2B5BE', .6), w: 1, dash: [2, 3]}, {seg: [a, pr.val, x1, pr.val], c: aAlpha('#B2B5BE', .6), w: 1, dash: [2, 3]});
        if (lab) { const dx = len == null ? sz0() * (MOBILE ? .3 : .22) + 8 : null, at = len == null ? null : a;
          fg.push({lt: {p: pr.pocP, s: `POC ${f(pr.pocP)}`, c: cP, i: at, dx}}, {lt: {p: pr.vah, s: `VAH ${f(pr.vah)}`, c: '#B2B5BE', i: at, dx}}, {lt: {p: pr.val, s: `VAL ${f(pr.val)}`, c: '#B2B5BE', i: at, dx}}); } };
      if (mode === 3) { const key = prPerKey(), segs = []; let s0 = 0; for (let i = 1; i <= N; i++) if (i === N || key(D.t[i]) !== key(D.t[i - 1])) { segs.push([s0, i - 1]); s0 = i; }
        segs.slice(-(MOBILE ? 4 : 8)).forEach(([a, b], k, arr) => one(a, b, a, Math.max(2, (b - a + 1) * .9), k === arr.length - 1)); }
      else { let a, b = N - 1; if (mode === 2) a = Math.max(0, N - Math.round(p.n)); else { const vr = main.timeScale().getVisibleLogicalRange(); a = vr ? Math.max(0, Math.floor(vr.from)) : Math.max(0, N - 150); b = vr ? Math.min(N - 1, Math.ceil(vr.to)) : N - 1; }
        if (b - a >= 5) one(a, b, a, null, true); }
      return {bg, fg}; }},
  harm: {nm: '하모닉 패턴 (가틀리 · 배트 · 버터플라이 · 크랩)', pro: 1, al: 'harmonic pattern gartley bat butterfly crab xabcd prz 하모닉 가틀리 배트 버터플라이 크랩', cat: 'trend', ov: 1,
    ps: [['m', '꼭짓점 크기 (ATR 배수)', 1.5], ['t', '비율 허용 오차', 0.08]], cs: ['#00E676', '#FF5252', '#FFD54F'],
    desc: '꼭짓점 5개(X·A·B·C·D)의 피보나치 비율로 가틀리 · 배트 · 버터플라이 · 크랩을 찾아요. 완성된 패턴 + 지금 만들어지는 중이면 D 가 올 만한 반전 예상 구간(PRZ)을 노란 상자로', sd: 'XABCD 비율 패턴',
    calc: () => [], lab: () => '하모닉 패턴',
    draw: (p, inst) => { const pv = prZig(Math.max(.5, p.m)).filter(q => q.i > N - 600), fg = [], bg = [], t = Math.max(.01, p.t), found = [], up = prCol(inst, 0, '#00E676'), dn = prCol(inst, 1, '#FF5252'), yl = prCol(inst, 2, '#FFD54F');
      for (let k = 4; k < pv.length; k++) { const [X, A, B, Cc, Dd] = pv.slice(k - 4, k + 1), XA = Math.abs(A.p - X.p), AB = Math.abs(B.p - A.p), BC = Math.abs(Cc.p - B.p), CD = Math.abs(Dd.p - Cc.p);
        if (!XA || !AB || !BC) continue; const r = [AB / XA, BC / AB, CD / BC, Math.abs(A.p - Dd.p) / XA];
        HARM.forEach(([nm, ...rg]) => { if (rg.every((g, j) => hIn(r[j], g, t))) found.push({nm, pts: [X, A, B, Cc, Dd], bull: !Dd.hi, live: !!Dd.live, xad: r[3]}); }); }
      const done = found.filter(h => !h.live).slice(-(MOBILE ? 1 : 2));
      done.forEach(h => { const c = h.bull ? up : dn, P = h.pts.map(q => [q.i, q.p]);
        for (let j = 0; j < 4; j++) fg.push({seg: [P[j][0], P[j][1], P[j + 1][0], P[j + 1][1]], c, w: 1.6});
        fg.push({seg: [P[0][0], P[0][1], P[2][0], P[2][1]], c, w: 1, dash: [4, 3]}, {seg: [P[2][0], P[2][1], P[4][0], P[4][1]], c, w: 1, dash: [4, 3]});
        bg.push({poly: [P[0], P[1], P[2]], c, al: .08}, {poly: [P[2], P[3], P[4]], c, al: .08});
        fg.push({pill: {i: P[4][0], p: P[4][1], dy: h.bull ? 1 : -1, txt: `${h.bull ? '강세' : '약세'} ${h.nm} · XAD ${h.xad.toFixed(2)}`, c, al: 'c', tg: {pts: P}}}); });
      // 만들어지는 중: X·A·B·C 가 맞으면 D 예상 구간
      if (pv.length >= 4) { const [X, A, B, Cc] = pv.slice(-4), XA = Math.abs(A.p - X.p), AB = Math.abs(B.p - A.p), BC = Math.abs(Cc.p - B.p);
        if (XA && AB) { const zs = HARM.filter(([, g1, g2]) => hIn(AB / XA, g1, t) && hIn(BC / AB, g2, t)).map(([nm, , , , g4]) => {
            return {nm, a: A.p + (X.p < A.p ? -1 : 1) * XA * g4[0], b: A.p + (X.p < A.p ? -1 : 1) * XA * g4[1]}; });
          if (zs.length && Cc.hi === (X.p < A.p ? 1 : 0)) { const lo = Math.min(...zs.map(z => Math.min(z.a, z.b))), hi = Math.max(...zs.map(z => Math.max(z.a, z.b))), pad = (prLast(prA(14)) || 0) * .15, E = N - 1 + (MOBILE ? 6 : 12);
            bg.push({box: [Cc.i, E, lo - pad, hi + pad], c: yl, al: .12, line: 1});
            [[X.i, X.p], [A.i, A.p], [B.i, B.p], [Cc.i, Cc.p]].forEach((q, j, arr) => { if (j) fg.push({seg: [arr[j - 1][0], arr[j - 1][1], q[0], q[1]], c: yl, w: 1.2, dash: [5, 3]}); });
            fg.push({pill: {i: Cc.i, p: X.p < A.p ? lo - pad : hi + pad, dy: X.p < A.p ? 1 : -1, txt: `${zs.map(z => z.nm).join('·')} 만들어지는 중 · D 예상 ${f(lo)}~${f(hi)}`, c: yl, al: 'c', tg: {box: [Cc.i, E, lo - pad, hi + pad]}}}); } } }
      if (!done.length && !bg.length) fg.push({note: '최근 600봉에 맞는 하모닉 패턴이 없어요 (설정에서 오차를 넓혀 보세요)'});
      return {bg, fg}; }},
  gapst: {nm: '갭 메움 통계', pro: 1, al: 'gap fill probability statistics 갭 메움 확률 통계 갭상승 갭하락', cat: 'trend', ov: 1, ps: [['th', '갭 최소 크기 %', 0.5], ['n', '몇 봉 안에 메우나', 20]], cs: ['#00E676', '#FF5252'],
    desc: '시가가 전날 종가보다 크게 뛴(빠진) 갭이 이 종목에서 n봉 안에 다시 메워진 비율과 걸린 봉 수 + 아직 안 메운 최근 갭 상자. 24시간 거래되는 코인은 갭이 거의 없어요', sd: '갭이 메워질 확률',
    calc: () => [], lab: p => `갭 통계 ${p.th}%`,
    draw: (p, inst) => { const n = Math.max(1, Math.round(p.n)), st = {1: [0, 0, 0], [-1]: [0, 0, 0]}, open = [], E = N - 1 + (MOBILE ? 6 : 12), up = prCol(inst, 0, '#00E676'), dn = prCol(inst, 1, '#FF5252');
      for (let i = 1; i < N; i++) { const g = (O[i] / C[i - 1] - 1) * 100; if (Math.abs(g) < p.th) continue; const d = g > 0 ? 1 : -1, lvl = C[i - 1]; let fj = -1;
        for (let j = i; j < N; j++) if (d > 0 ? L[j] <= lvl : H[j] >= lvl) { fj = j; break; }
        if (i + n < N) { st[d][0]++; if (fj >= 0 && fj - i <= n) { st[d][1]++; st[d][2] += fj - i; } }
        if (fj < 0 && i > N - 250) open.push({i, d, lvl, g}); }
      const bg = [], fg = [], rows = [];
      [[1, '▲ 위로 갭', up], [-1, '▼ 아래로 갭', dn]].forEach(([d, nm, c]) => { const [cnt, fl, sb] = st[d];
        rows.push([nm, cnt ? `${cnt}번 · ${n}봉 안 메움 ${Math.round(fl / cnt * 100)}%` : '없음', fl ? `평균 ${(sb / fl).toFixed(1)}봉` : '', c]); });
      open.slice(-(MOBILE ? 3 : 5)).forEach(o => { const c = o.d > 0 ? up : dn, lo = Math.min(o.lvl, O[o.i]), hi = Math.max(o.lvl, O[o.i]);
        const bx = [o.i - .5, bxEnd(o.i, o.i), lo, hi, 60]; bg.push({box: bx, c, al: .12, line: 1});
        fg.push({pill: {i: o.i, p: o.d > 0 ? lo : hi, dy: o.d > 0 ? 1 : -1, txt: `안 메운 갭 ${o.g > 0 ? '+' : ''}${o.g.toFixed(1)}%`, c, al: 'c', tg: {box: bx}}}); });
      const gN = st[1][0] + st[-1][0], gF = st[1][1] + st[-1][1];
      return {bg, fg, table: {title: `갭 메움 통계 · 갭 ${p.th}% 이상 · 참고용`, rows, pos: 'bl', short: '갭 메움', chip: gN ? `${Math.round(gF / gN * 100)}%` : '없음'}}; }},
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
const sz0 = () => { try { return main.paneSize().width; } catch (e) { return 800; } };   // 차트 칸 너비 (가격 칸 제외)
// 정보 표 (다중 시간대 · 신호 성적 · 갭 통계 …): 차트를 가리지 않게 '지표 N' 아래에 접힌 작은 칩으로 둔다.
// 칩을 누르면 그 표만 펼침(반투명 · 작은 글자 · 왼쪽에 세로로 쌓음) · 다시 누르거나 차트 다른 곳을 누르면 접힘. 처음엔 늘 접힌 상태.
let TBL_SIG = '', TBL_PEND = [], TBL_Q = 0;
const TBL_OPEN = new Set(), tblc = document.createElement('div'); tblc.id = 'tblc';
try { const l2 = document.getElementById('lg2'); l2.parentNode.insertBefore(tblc, l2.nextSibling); } catch (e) { mainEl.appendChild(tblc); }
const tblKey = t => t.key || String(t.title || '').split(' · ')[0];
const tblEsc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
tblc.addEventListener('click', e => { const b = e.target.closest('[data-tk]'); e.stopPropagation(); if (!b) return;
  const k = b.dataset.tk; TBL_OPEN.has(k) ? TBL_OPEN.delete(k) : TBL_OPEN.add(k); tblRender(); });
['pointerdown', 'mousedown', 'touchstart', 'dblclick'].forEach(ev => tblc.addEventListener(ev, e => e.stopPropagation()));
document.addEventListener('pointerdown', e => { if (!TBL_OPEN.size || tblc.contains(e.target)) return; TBL_OPEN.clear(); tblRender(); }, true);   // 바깥을 누르면 접힘
function tblSync(tables) { TBL_PEND = tables; if (TBL_Q) return; TBL_Q = 1; requestAnimationFrame(() => { TBL_Q = 0; tblRender(); }); }
function tblRender() { const T = TBL_PEND || [];
  const keys = new Set(T.map(tblKey)); [...TBL_OPEN].forEach(k => { if (!keys.has(k)) TBL_OPEN.delete(k); });
  const sig = JSON.stringify(T) + '|' + [...TBL_OPEN].join('|') + '|' + mainEl.clientHeight; if (sig === TBL_SIG) return; TBL_SIG = sig;
  if (!T.length) { tblc.innerHTML = ''; tblc.style.display = 'none'; return; }
  tblc.style.display = '';
  const chips = T.map(t => { const k = tblKey(t), on = TBL_OPEN.has(k);
    return `<button class="tchip${on ? ' on' : ''}" data-tk="${tblEsc(k)}" title="${tblEsc(t.title)} — 누르면 ${on ? '접기' : '펼치기'}">${tblEsc(t.short || k)} ${on ? '▴' : '▾'}${t.chip ? ` <b>${tblEsc(t.chip)}</b>` : ''}</button>`; }).join('');
  const open = T.filter(t => TBL_OPEN.has(tblKey(t))).map(t => `<div class="tbx"><div class="tt">${tblEsc(t.title)}</div><table>` +
    t.rows.map(r => `<tr><td>${tblEsc(r[0])}</td><td style="color:${tblEsc(r[3] || '#fff')}">${tblEsc(r[1])}</td><td class="m">${tblEsc(r[2] || '')}</td></tr>`).join('') + '</table></div>').join('');
  tblc.innerHTML = `<div class="tchips">${chips}</div>` + (open ? `<div class="tbs">${open}</div>` : '');
  const tbs = tblc.querySelector('.tbs');
  if (tbs) { const top = tbs.getBoundingClientRect().top - mainEl.getBoundingClientRect().top; tbs.style.maxHeight = Math.max(90, mainEl.clientHeight - top - 34) + 'px'; } }

class ProLayer {
  constructor() { this._req = null; const self = this;   // 겹침 순서: 박스 · 선 (캔들 아래) → 캔들 → 글자 (위)
    this._vb = {zOrder: () => 'bottom', renderer: () => ({draw: t => self._draw(t, true)})}; this._view = {zOrder: () => 'top', renderer: () => ({draw: t => self._draw(t, false)})}; }
  attached({requestUpdate}) { this._req = requestUpdate; } detached() {} updateAllViews() {} paneViews() { return [this._vb, this._view]; }
  update() { if (this._req) this._req(); }
  _items() { const out = [];
    (PREF.ind || []).forEach(inst => { const def = IND[inst.id]; if (!def || !def.draw || inst.hide) return; const p = pOf(inst);
      let vk = ''; if (def.vis) { const vr = main.timeScale().getVisibleLogicalRange(); vk = vr ? Math.round(vr.from) + ':' + Math.round(vr.to) : ''; }
      const key = JSON.stringify(p) + '|' + (inst.c || []).join(',') + '|' + N + '|' + C[N - 1] + '|' + H[N - 1] + '|' + L[N - 1] + '|' + D.tf + '|' + MOBILE + '|' + vk;
      let c = PR_CACHE[inst.u]; if (!c || c.k !== key) { let v = {}; try { v = def.draw(p, inst) || {}; } catch (e) { v = {}; } c = PR_CACHE[inst.u] = {k: key, v}; }
      out.push(c.v); });
    return out; }
  _draw(tg, back) { const its = this._items(); if (!its.length) { if (!back) tblSync([]); return; }
    tg.useMediaCoordinateSpace(({context: ctx, mediaSize: sz}) => { const ts = main.timeScale(), X = i => lgX(ts, i), Y = p => candle.priceToCoordinate(p);
      ctx.save();
      if (back) { its.forEach(R => (R.bg || []).forEach(o => {
          if (o.box) { const [a, b, lo, hi, mw] = o.box, xa = X(a), xb = X(b), y1 = Y(hi), y2 = Y(lo); if ([xa, xb, y1, y2].some(v => v == null)) return;
            const live = !o.noext && Math.max(a, b) > N - 1, x0 = Math.max(-2, Math.min(xa, xb)), x1 = mw ? bxR(xa, xb, b, mw, sz.width) : live ? sz.width : Math.min(sz.width, Math.max(xa, xb)); if (x1 <= x0) return;   // 지지·저항 존은 오른쪽 끝까지 · 오더블록 · 갭(mw 있음)은 닫힌 네모
            ctx.fillStyle = aAlpha(o.c, o.al || .1); ctx.fillRect(x0, y1, x1 - x0, Math.max(1, y2 - y1));
            if (o.hatch) { ctx.fillStyle = aPat(ctx, aAlpha(o.c, .3)); ctx.fillRect(x0, y1, x1 - x0, Math.max(1, y2 - y1)); }   // 빗금 = 뚫린(무효) 존만
            if (!o.noext && !o.noline) { ctx.strokeStyle = aAlpha(o.c, o.hatch ? .4 : .6); ctx.lineWidth = 1; ctx.strokeRect(Math.round(x0) + .5, Math.round(y1) + .5, Math.round(x1 - x0) - 1, Math.max(1, Math.round(y2 - y1) - 1)); }   // 1px 같은 색 테두리
            else if (o.line) { ctx.strokeStyle = aAlpha(o.c, .5); ctx.lineWidth = 1; ctx.strokeRect(Math.round(x0) + .5, Math.round(y1) + .5, Math.round(x1 - x0) - 1, Math.max(1, Math.round(y2 - y1) - 1)); } }
          else if (o.hbar) { const [lo, hi, fr] = o.hbar, y1 = Y(hi), y2 = Y(lo); if (y1 == null || y2 == null) return; const w = fr * sz.width * (MOBILE ? .3 : .22);
            ctx.fillStyle = aAlpha(o.c, o.al || .2); ctx.fillRect(sz.width - w - 2, Math.min(y1, y2), w, Math.max(1, Math.abs(y2 - y1))); }
          else if (o.poly) { const pts = o.poly.map(([i, v]) => [X(i), Y(v)]); if (pts.some(q => q[0] == null || q[1] == null)) return;
            ctx.fillStyle = aAlpha(o.c, o.al || .1); ctx.beginPath(); pts.forEach(([x, y], k) => k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.closePath(); ctx.fill(); } }));
        its.forEach(R => (R.fg || []).forEach(o => { if (!o.seg) return; const [a, pa, b, pb] = o.seg, x1 = X(a), x2 = o.ext ? sz.width : X(b), y1 = Y(pa), y2 = Y(pb); if ([x1, x2, y1, y2].some(v => v == null)) return;
          ctx.strokeStyle = o.c; ctx.lineWidth = o.w || 1; ctx.setLineDash(o.dash || []); ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); ctx.setLineDash([]); }));
        ctx.restore(); return; }
      const tags = [], tables = [], notes = [], BL = [];
      const LB = []; its.forEach(R => (R.bg || []).forEach(o => { if (o.box && o.lab) LB.push({a: o.box[0], b: o.box[1], mw: o.box[4], lo: o.box[2], hi: o.box[3], c: o.c, s: o.lab}); }));
      if (LB.length) boxLabels(ctx, sz, X, Y, LB);   // 존 이름: 박스 안 왼쪽 위
      its.forEach(R => { (R.fg || []).forEach(o => {
        if (o.seg) return;
        if (o.lt) { const q = o.lt, y = Y(q.p); if (y == null) return; ctx.font = '600 10.5px Pretendard, sans-serif'; const w = ctx.measureText(q.s).width;   // 선 위 작은 글자 (말풍선 아님)
          const tx = q.i != null && X(q.i) != null ? Math.max(2, Math.min(X(q.i) + 3, sz.width - w - 4)) : sz.width - w - (q.dx || 6);
          ctx.fillStyle = aAlpha(q.c, .95); ctx.textBaseline = 'bottom'; ctx.fillText(q.s, tx, y - 2); ctx.textBaseline = 'alphabetic'; txReg(tx, y - 14, w, 12, q.s, q.c, q.tg || {hl: q.p}); }
        else if (o.txt2) { const q = o.txt2, x = X(q.i), y = Y(q.p); if (x == null || y == null) return; ctx.font = '600 10px Pretendard, sans-serif';   // 점 옆 작은 글자
          ctx.fillStyle = q.c; ctx.textAlign = 'center'; ctx.textBaseline = q.dy > 0 ? 'top' : 'bottom'; ctx.fillText(q.s, x, y + q.dy); ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
          const w = ctx.measureText(q.s).width; txReg(x - w / 2, q.dy > 0 ? y + q.dy : y + q.dy - 11, w, 11, q.s, q.c, q.tg || {pts: [[q.i, q.p]]}, 10); }
        else if (o.tri) { const q = o.tri, x = X(q.i), y0 = Y(q.p); if (x == null || y0 == null) return; const y = y0 + (q.dir > 0 ? 9 : -9), s = MOBILE ? 4 : 4.5;   // 작은 ▲▼
          ctx.fillStyle = q.c; ctx.beginPath(); if (q.dir > 0) { ctx.moveTo(x, y); ctx.lineTo(x - s, y + s * 1.6); ctx.lineTo(x + s, y + s * 1.6); } else { ctx.moveTo(x, y); ctx.lineTo(x - s, y - s * 1.6); ctx.lineTo(x + s, y - s * 1.6); } ctx.closePath(); ctx.fill(); }
        else if (o.pill) { const q = o.pill; BL.push({txt: q.txt, c: q.c, fg: q.fg, i: q.i, p: q.p, dir: (q.dy || -1) > 0 ? 1 : -1, mode: q.al === 'l' ? 'l' : 'c', tg: q.tg, key: q.key}); }
        else if (o.tag) tags.push(o.tag); else if (o.note) notes.push(o.note); });
        if (R.table) tables.push(R.table); });
      // 말풍선 이름표 (꼬리 끝이 가리키는 봉·가격 · 겹치면 비켜 놓음)
      tags.forEach(t => BL.push({txt: t.txt, c: t.c, p: t.p, i: t.i, mode: 'r', tg: t.tg || {hl: t.p}, key: t.key}));
      bubDraw(ctx, sz, X, Y, BL);
      tblSync(tables);   // 정보 표는 캔버스에 그리지 않고 접힌 칩으로 (위 tblSync)
      const yTop = 30;
      if (notes.length) { let y = yTop + 10; notes.forEach(n => { aPill(ctx, n, sz.width - 8, y, 'rgba(42,46,57,.95)', '#C8CCD8', 'r', true); y += 20; }); }
      ctx.restore(); }); }
}
const proLayer = new ProLayer(); candle.attachPrimitive(proLayer);
candle.attachPrimitive(bubHL);   // 말풍선 강조는 맨 위에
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
 /* 정보 표 칩 (지표 이름표 아래) */
 #tblc{margin-top:4px;pointer-events:none;max-width:min(380px,calc(100vw - 96px))}
 #tblc .tchips{display:flex;flex-wrap:wrap;gap:4px}
 #tblc .tchip{pointer-events:auto;background:rgba(30,34,48,.88);border:1px solid #2E3548;color:#C8CCD8;border-radius:11px;font-size:11px;font-weight:700;line-height:18px;padding:0 8px;cursor:pointer;font-family:inherit;white-space:nowrap}
 #tblc .tchip b{color:#fff;font-weight:800}
 #tblc .tchip.on{border-color:#2962FF;background:rgba(30,42,74,.92)}
 #tblc .tbs{pointer-events:auto;margin-top:4px;display:flex;flex-direction:column;gap:4px;overflow-y:auto;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:#363A45 transparent}
 #tblc .tbx{background:rgba(19,23,34,.8);border:1px solid #2E3548;border-radius:8px;padding:5px 8px;font-size:11px;line-height:1.45;text-shadow:none}
 #tblc .tt{color:#9AA0B4;font-weight:700;margin-bottom:2px;white-space:nowrap}
 #tblc table{border-collapse:collapse} #tblc td{padding:0 8px 0 0;color:#C8CCD8;white-space:nowrap;font-weight:600;font-variant-numeric:tabular-nums} #tblc td.m{color:#8C92A6;padding-right:0}
 @media (max-width:640px){
   .ipills{grid-template-columns:repeat(2,minmax(0,1fr))}
   .ipill{min-height:48px}
   .onrow{margin:0 -2px}
   #tblc .tchip{font-size:10.5px;line-height:20px;padding:0 7px} #tblc .tbx{font-size:10.5px;padding:4px 7px}
 }
"""

"""직접 만든 화면 부품 (Streamlit 양방향 컴포넌트 v2 — iframe 없이 페이지 안에서 동작).

- search_box : 입력하면 후보 목록이 뜨고, 각 줄 앞의 ☆ 로 관심종목 등록 / 줄 클릭으로 열기
- stock_table: ☆ 열 + 더블클릭으로 종목 열기 + 머리글 클릭 정렬 (시가총액·관심종목 표)
- card_grid  : 같은 줄 카드 높이가 똑같이 맞는 카드 격자 (바닥권 종목)
"""
from __future__ import annotations

import math

import streamlit as st


def _clean(x):
    """JSON 으로 보낼 수 있게: NaN/inf → None, numpy 숫자 → 파이썬 숫자."""
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if hasattr(x, "item") and not isinstance(x, (str, bytes)):
        try:
            x = x.item()
        except Exception:
            pass
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return None
    return x


_FONT = "'Pretendard Variable',Pretendard,-apple-system,'Segoe UI',sans-serif"

# ---------------------------------------------------------------------------
# 1. 검색창
# ---------------------------------------------------------------------------

_SEARCH_CSS = f"""
:host {{ display:block; font-family:{_FONT}; }}
.sbx {{ position:relative; }}
.inp {{ width:100%; box-sizing:border-box; height:56px; border-radius:16px; border:1px solid #2B3245;
        background:linear-gradient(180deg,#171C2A 0%,#121624 100%); color:#F1F3F8; font-size:16px; font-weight:500;
        padding:0 92px 0 50px; outline:none; font-family:inherit; letter-spacing:-.01em;
        box-shadow:0 1px 0 rgba(255,255,255,.04) inset, 0 8px 24px rgba(0,0,0,.28); transition:border-color .15s, box-shadow .15s; }}
.inp::placeholder {{ color:#6E7489; font-weight:400; }}
.inp:hover {{ border-color:#3A4360; }}
.inp:focus {{ border-color:#2962FF; box-shadow:0 0 0 4px rgba(41,98,255,.16), 0 8px 24px rgba(0,0,0,.28); }}
.ico {{ position:absolute; left:17px; top:17px; width:22px; height:22px; color:#8A93AD; pointer-events:none; transition:color .15s; }}
.sbx:focus-within .ico {{ color:#5B8CFF; }}
.kbd {{ position:absolute; right:14px; top:16px; height:24px; padding:0 8px; border-radius:7px; border:1px solid #2E3548; background:#1A2030;
        color:#7D86A0; font-size:12px; font-weight:700; line-height:22px; box-sizing:border-box; pointer-events:none; }}
.sbx:focus-within .kbd, .sbx.has .kbd {{ display:none; }}
.clr {{ position:absolute; right:12px; top:14px; width:28px; height:28px; border:none; background:#232A3B; color:#AEB4C6;
        cursor:pointer; border-radius:50%; display:none; padding:0; align-items:center; justify-content:center; }}
.clr svg {{ width:14px; height:14px; }}
.clr:hover {{ background:#2F3850; color:#fff; }}
@media (max-width:640px) {{ .kbd {{ display:none; }} .inp {{ padding-right:46px; height:52px; font-size:16px; }} .ico {{ top:15px; }} .clr {{ top:12px; }} }}
.list {{ margin-top:6px; background:#131722; border:1px solid #2A2E39; border-radius:12px; overflow:hidden; display:none;
         max-height:440px; overflow-y:auto; }}
.row {{ display:flex; align-items:center; gap:10px; padding:9px 12px; cursor:pointer; border-bottom:1px solid #1A1E2A; }}
.row:last-child {{ border-bottom:none; }}
.row.hi, .row:hover {{ background:#1A2340; }}
.star {{ flex:none; width:30px; height:30px; border-radius:8px; border:1px solid #2A2E39; background:#0E1117; color:#6B7085;
         font-size:16px; cursor:pointer; line-height:1; }}
.star:hover {{ border-color:#FFD600; color:#FFD600; }}
.star.on {{ color:#FFD600; border-color:#5c5320; background:#1d1b10; }}
/* 종목 이름을 첫 줄에 크게 (두 줄까지 줄바꿈 · 잘리지 않게), 티커 · 종류 · 거래소는 둘째 줄에 작게 */
.mid {{ flex:1; min-width:0; display:flex; flex-direction:column; gap:2px; }}
.nm {{ color:#fff; font-weight:700; font-size:15px; line-height:1.3; overflow-wrap:anywhere;
       display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }}
.sub {{ color:#6B7085; font-size:12px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.sym {{ font-weight:800; color:#9AA0B4; }}
.tag {{ font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; background:#1E2230; color:#9AA0B4; flex:none; }}
.empty {{ padding:14px; color:#6B7085; font-size:13px; }}
.hint {{ padding:6px 12px; font-size:11px; color:#5D6378; border-top:1px solid #1A1E2A; background:#10141d; }}
"""

_SEARCH_JS = r"""
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let root = parentElement.querySelector('.sbx');
  // 즉시 검색 색인 (static/search_index.json) — 한 번만 받아 둔다
  const mkRow = (r, i) => ({s: r[0], n: r[1], a: r[2], t: r[3], e: r[4], g: r[5], i,
                             S: r[0].toUpperCase(), B: r[0].toUpperCase().split(/[.\-=]/)[0].replace('^', ''),
                             N: (r[1] + ' ' + r[2]).toLowerCase().replace(/\s+/g, ' ')});
  if (!window.__bfIdx) {
    window.__bfIdx = fetch('app/static/search_index.json', {cache: 'no-cache'}).then(r => r.ok ? r.json() : {rows: []})
      .then(j => (j.rows || []).map(mkRow))
      .catch(() => []);
    // 전체 종목 (한국 전 종목 · 미국 상장 전부 · 업비트/빗썸 코인) — 첫 화면이 느려지지 않게 잠시 뒤 받아 같은 목록 뒤에 덧붙임
    window.__bfIdx.then(rows => { window.__bfRows = rows;
      const more = () => fetch('app/static/search_index_ext.json', {cache: 'no-cache'}).then(r => r.ok ? r.json() : {rows: []})
        .then(j => { const n0 = rows.length; (j.rows || []).forEach((r, k) => rows.push(mkRow(r, n0 + k))); window.__bfExt = true; }).catch(() => {});
      setTimeout(() => (window.requestIdleCallback || (f => f()))(more, {timeout: 3000}), 1500); });
  }
  const CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';   // 초성 검색 (ㅅㅅㅈㅈ → 삼성전자)
  const choOf = t => [...String(t || '')].map(ch => { const c = ch.charCodeAt(0) - 0xAC00; return c >= 0 && c < 11172 ? CHO[Math.floor(c / 588)] : ch; }).join('').replace(/\s/g, '');
  const tvNorm = q => {   // 트레이딩뷰 표기: NASDAQ:AAPL → AAPL · BTCUSDT / BINANCE:BTCUSDT / KRW-BTC → BTC-USD
    let u = q.trim().toUpperCase().replace(/\s+/g, ''); if (u.includes(':')) u = u.split(':').pop();
    u = u.replace(/\.P$/, '');
    const m = u.match(/^(?:KRW-?)?([A-Z0-9]{2,12}?)[-\/_]?(USDT|USDC|BUSD|FDUSD|USD|KRW|PERP)$/);
    if (m && !/^[A-Z]{3}$/.test(m[1]) || m && ['BTC', 'ETH', 'SOL', 'XRP', 'BNB', 'ADA', 'TRX', 'LTC', 'BCH', 'DOT', 'UNI', 'ETC'].includes(m[1])) return m[1] + '-USD';
    return u;
  };
  const local = q0 => {
    const rows = window.__bfRows || []; if (!rows.length) return [];
    const tm = tvMap(q0); let top = null;   // 트레이딩뷰 표기(GOLD · BTCUSDT · SPX · USDKRW …) → 맨 위에
    if (tm) { const r0 = tm.code ? rows.find(r => r.B === tm.s && /\.(KS|KQ)$/.test(r.s)) : rows.find(r => r.S === tm.s.toUpperCase());
      const sym = r0 ? r0.s : tm.code ? tm.s + '.KS' : tm.s;
      top = {symbol: sym, name: tm.tv + ' · ' + (tm.n || (r0 ? (r0.a && /[가-힣]/.test(r0.a) ? r0.a : r0.n) : sym)), type: r0 ? r0.t : '트레이딩뷰',
             exchange: r0 ? r0.e : '-', region: r0 ? r0.g : '', tv: tm.tv}; }
    const q = tvNorm(q0);
    const Q = q.toUpperCase(), ql = q.toLowerCase().replace(/\s+/g, ' '), qn = ql.replace(/\s/g, ''), cho = /^[ㄱ-ㅎ]{2,}$/.test(qn);
    const out = [];
    for (const r of rows) {
      let sc = -1;
      if (cho) { if (r.C == null) r.C = choOf(r.n) + ' ' + choOf(r.a); if (r.C.startsWith(qn)) sc = 2; else if (r.C.includes(qn)) sc = 3; if (sc >= 0) out.push([sc, r.i, r]); continue; }
      if (r.S === Q || r.B === Q) sc = 0;
      else if (r.S.startsWith(Q)) sc = 1;
      else if (r.N.startsWith(ql) || r.N.replace(/\s/g, '').startsWith(qn)) sc = 2;
      else if (q.length >= 2 && r.N.includes(ql)) sc = 3;
      if (sc >= 0) out.push([sc, r.i, r]);
    }
    out.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
    const res = out.slice(0, 12).map(x => ({symbol: x[2].s, name: x[2].a && /[가-힣]/.test(x[2].a) ? x[2].a + ' · ' + x[2].n : x[2].n,
                                       type: x[2].t, exchange: x[2].e, region: x[2].g}));
    return top ? [top].concat(res.filter(r => r.symbol !== top.symbol)).slice(0, 12) : res;
  };
  if (!root) {
    root = document.createElement('div');
    root.className = 'sbx';
    root.innerHTML = `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/></svg><input class="inp" autocomplete="off" spellcheck="false" enterkeyhint="search">
      <span class="kbd">/ 검색</span><button class="clr" title="지우기"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg></button><div class="list"></div>`;
    parentElement.appendChild(root);
    const inp = root.querySelector('.inp'), list = root.querySelector('.list'), clr = root.querySelector('.clr');
    if (!window.__bfSlash) { window.__bfSlash = true;   // '/' 키 = 검색창으로
      document.addEventListener('keydown', e => { const t = e.target; if (e.key !== '/' || (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA'))) return;
        const r = [...document.querySelectorAll('*')].find(el => el.shadowRoot && el.shadowRoot.querySelector && el.shadowRoot.querySelector('.sbx .inp'));
        const ip = (r && r.shadowRoot.querySelector('.sbx .inp')) || document.querySelector('.sbx .inp'); if (ip) { e.preventDefault(); ip.focus(); } }); }
    root.__hi = 0;
    let timer = null;
    const send = (k, v) => root.__set(k, v);
    const pick = sym => {
      try { const tm = tvMap(inp.value), r0 = local(inp.value)[0];   // 트레이딩뷰 표기로 골랐으면 차트 왼쪽 위에 그 표기를 보여 주도록 기억
        tvRemember(sym, tm && r0 && r0.tv && r0.symbol === sym ? tm.tv : ''); } catch (e) {}
      // 화면 전체가 계산 중이어도 바로 열리도록, 페이지에 있는 '열기' 통로(bf_nav)가 있으면 그쪽으로 보낸다
      inp.value = ''; clr.style.display = 'none'; list.style.display = 'none'; inp.blur(); root.__picked = true;
      if (root.__mode === 'open' && typeof window.__bfNav === 'function') window.__bfNav(sym);
      else send('pick', sym);
    };
    root.__showLocal = q => {           // 서버 결과가 오기 전에 색인 결과를 바로 보여 준다
      const res = local(q);
      if (res.length) root.__draw(res, true);
      else if (!(window.__bfRows || []).length || root.__srvq !== q) { list.innerHTML = `<div class="empty">검색 중…</div>`; list.style.display = 'block'; }
    };
    inp.addEventListener('input', () => {
      clr.style.display = inp.value ? 'flex' : 'none'; root.classList.toggle('has', !!inp.value);
      clearTimeout(timer);
      const q = inp.value.trim();
      if (!q) { list.style.display = 'none'; root.__q = ''; send('query', ''); return; }
      root.__showLocal(q);
      if (!window.__bfRows) window.__bfIdx.then(() => { if (inp.value.trim() === q && root.__srvq !== q) root.__showLocal(q); });
      timer = setTimeout(() => { root.__q = q; send('query', q); }, 220);
    });
    inp.addEventListener('keydown', e => {
      const rows = [...list.querySelectorAll('.row')];
      if (e.key === 'ArrowDown') { root.__hi = Math.min(rows.length - 1, root.__hi + 1); paint(rows); e.preventDefault(); }
      else if (e.key === 'ArrowUp') { root.__hi = Math.max(0, root.__hi - 1); paint(rows); e.preventDefault(); }
      else if (e.key === 'Enter') { if (rows[root.__hi]) pick(rows[root.__hi].dataset.s); e.preventDefault(); }
      else if (e.key === 'Escape') { list.style.display = 'none'; }
    });
    inp.addEventListener('focus', () => { if (list.children.length && inp.value) list.style.display = 'block'; });
    clr.addEventListener('click', () => { inp.value = ''; clr.style.display = 'none'; list.style.display = 'none'; send('query', ''); inp.focus(); });
    list.addEventListener('mousedown', e => e.preventDefault());   // 입력창 포커스 유지
    list.addEventListener('click', e => {
      const st = e.target.closest('.star');
      if (st) { e.stopPropagation(); st.classList.toggle('on'); const on = st.classList.contains('on'); st.textContent = on ? '★' : '☆';
                const s = st.dataset.s.toUpperCase(); if (on) root.__starred.add(s); else root.__starred.delete(s);
                const nm = (st.closest('.row')?.querySelector('.nm')?.textContent || '').split(' · ').pop();
                if (typeof window.__bfStar === 'function') window.__bfStar(st.dataset.s, on, nm);
                else send('star', st.dataset.s + '|' + (on ? 1 : 0) + '|' + Date.now()); return; }
      const r = e.target.closest('.row'); if (r) pick(r.dataset.s);
    });
    function paint(rows) { rows.forEach((r, i) => r.classList.toggle('hi', i === root.__hi)); if (rows[root.__hi]) rows[root.__hi].scrollIntoView({block: 'nearest'}); }
    root.__paint = paint;
    root.__draw = (res, quick) => {
      const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
      const on = r => root.__starred.has(String(r.symbol).toUpperCase());
      list.innerHTML = res.length ? res.map(r => `<div class="row" data-s="${esc(r.symbol)}">
          <button class="star ${on(r) ? 'on' : ''}" data-s="${esc(r.symbol)}" title="관심종목 ${on(r) ? '해제' : '등록'}">${on(r) ? '★' : '☆'}</button>
          <span class="mid"><span class="nm">${esc(r.name || r.symbol)}</span>
          <span class="sub"><b class="sym">${esc(r.symbol)}</b> · ${esc(r.type)} · ${esc(r.exchange)}</span></span>
          <span class="tag">${esc(r.region)}</span></div>`).join('')
          + `<div class="hint">☆ = 관심종목 등록 · 줄 클릭/Enter = 종목 열기 · ↑↓ 이동${quick ? ' · 전체 검색 중…' : ''}</div>`
        : `<div class="empty">검색 결과가 없습니다</div>`;
      root.__hi = 0; root.__paint([...list.querySelectorAll('.row')]);
      list.style.display = 'block';
    };
  }
  root.__set = setTriggerValue;
  root.__mode = data.mode || 'open';
  if (!root.__starred || data.starred_v !== root.__starred_v) {   // 서버가 아는 관심종목 (별 표시)
    root.__starred = new Set((data.starred || []).map(s => String(s).toUpperCase())); root.__starred_v = data.starred_v;
  }
  const inp = root.querySelector('.inp'), list = root.querySelector('.list'), clr = root.querySelector('.clr');
  inp.placeholder = data.placeholder || '';
  if (data.clear && root.__clear !== data.clear) {   // 선택 후 입력창 비우기
    root.__clear = data.clear;
    if (root.__picked) { root.__picked = false; }    // 고를 때 이미 비웠다 — 그 사이 새로 입력한 글자는 지우지 않는다
    else { inp.value = ''; clr.style.display = 'none'; list.style.display = 'none'; return; }
  }
  const q = inp.value.trim();
  if (!q) { list.style.display = 'none'; return; }
  if (data.query !== q) return;                      // 서버 결과가 지금 입력과 다르면(아직 타이핑 중) 그대로 둔다
  if (root.__srvq === q && root.__srvn === (data.results || []).length && list.style.display === 'block') return;
  root.__srvq = q; root.__srvn = (data.results || []).length;
  let res = data.results || [];
  const lt = local(q)[0];
  if (lt && lt.tv) res = [lt].concat(res.filter(r => r.symbol !== lt.symbol));
  if (res.length || !local(q).length) root.__draw(res, false);
}
"""

from .search import tv_js as _tv_js  # noqa: E402
_SEARCH_JS = _tv_js() + _SEARCH_JS   # 트레이딩뷰 표기 표 (tvMap · tvRemember)
_search = st.components.v2.component("bf_search", css=_SEARCH_CSS, js=_SEARCH_JS)


def search_box(key: str, results: list[dict], query: str, placeholder: str, clear: int = 0, mode: str = "open",
               starred: list[str] | None = None):
    st_list = sorted({str(t).upper() for t in (starred or [])})
    return _search(key=key, data=_clean({"results": results, "query": query, "placeholder": placeholder, "clear": clear, "mode": mode,
                                         "starred": st_list, "starred_v": "|".join(st_list)}),
                   on_query_change=lambda: None, on_pick_change=lambda: None, on_star_change=lambda: None)


# 1-1. 열기 통로 — fragment 밖에 두어, 검색에서 고른 종목이 '계산 중인 화면'을 끊고 바로 열리게 한다.
#      (fragment 안 위젯은 화면 전체 계산이 끝날 때까지 기다리므로)
_NAV_JS = r"""
export default function (component) {
  const { setTriggerValue } = component;
  window.__bfNav = sym => setTriggerValue('pick', sym + '|' + Date.now());
}
"""
_nav = st.components.v2.component("bf_nav", js=_NAV_JS)


# 화면에 보이지 않는 도우미(기기 ID · 별 통로 · 번역 · 이동) 자리.
# 사이드바는 휴대폰·일부 버전에서 아예 그려지지 않아 그 안의 도우미가 동작하지 않으므로 본문에 두고,
# 감싸는 칸까지 통째로 숨겨 본문 간격에 영향이 없게 한다.
def _hidden(key: str):
    box = st.container(key=f"{key}_hid")
    k = f".st-key-{key}_hid"
    box.markdown(f"<style>{k}, [data-testid='stLayoutWrapper']:has(> {k}), [data-testid='stElementContainer']:has(> {k})"
                 f"{{display:none!important}}</style>", unsafe_allow_html=True)
    return box


# 1-2. 기기 ID — 브라우저 localStorage 에 보관하고 서버로 알려 준다.
#      (Streamlit Cloud 는 브라우저 쿠키를 앱에 넘겨 주지 않아 쿠키만으로는 기기를 알아볼 수 없다)
_UID_JS = r"""
export default function (component) {
  const { data, setStateValue } = component;
  const clean = s => String(s || '').replace(/[^a-zA-Z0-9-]/g, '').slice(0, 64);
  let id = '';
  try {
    if (data.force) localStorage.setItem('ls_uid', clean(data.force));
    id = clean(localStorage.getItem('ls_uid'));
    if (!id) {
      const m = document.cookie.match(/(?:^|; )ls_uid=([^;]+)/);
      id = clean(m ? m[1] : (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2)));
      localStorage.setItem('ls_uid', id);
    }
    const attrs = '; max-age=63072000; path=/; SameSite=None; Secure';
    if (!document.cookie.includes('ls_uid=' + id)) { document.cookie = 'ls_uid=' + id + attrs + '; Partitioned'; }
  } catch (e) {}
  if (id && data.current !== id) setStateValue('uid', id);
}
"""
_uid = st.components.v2.component("bf_uid", js=_UID_JS)


def device_uid(current: str | None, force: str | None = None, key: str = "bf_uid") -> str | None:
    """브라우저가 알려 준 기기 ID (아직이면 None). force 를 주면 그 ID 로 바꿔 저장한다(기기 연결·새로 시작)."""
    with _hidden(key):
        res = _uid(key=key, data={"current": current or "", "force": force or ""}, on_uid_change=lambda: None)
    v = getattr(res, "uid", None)
    return v if v and len(v) <= 64 and v.replace("-", "").isalnum() else None


# 1-2b. 기기 사이 설정 맞추기 — 차트 설정처럼 브라우저(localStorage)에만 있던 값을 서버(내 설정)에도 저장해
#       '기기 연결'로 같은 사용자가 된 다른 기기에서도 똑같이 쓰게 한다.
#       이 기기에서 바뀌면 → 서버로 보냄 · 서버 값이 다르고 이 기기에서 안 바뀌었으면 → 서버 값으로 바꿈.
_SYNC_JS = r"""
export default function (component) {
  const { data, setTriggerValue } = component;
  const srvAll = data.server || {};
  const keys = data.keys || [];
  const snapK = k => 'bf_sync_snap:' + k, seenK = k => 'bf_sync_seen:' + k, mineK = k => 'bf_sync_mine:' + k;
  // seen = 이 기기가 마지막으로 본 서버 값 · mine = 이 기기가 보낸 값들(지문).
  //   서버 값이 새로 바뀌었고, 그게 이 기기가 보낸 값이 아닐 때만(= 다른 기기에서 바꿈) 받아 온다.
  //   (보낸 값이 늦게 되돌아오거나, 예전 서버 값이 내려와도 이 기기의 새 설정을 덮어쓰지 않게)
  const fp = v => { let h = 0; for (let i = 0; i < v.length; i++) h = (h * 31 + v.charCodeAt(i)) | 0; return v.length + ':' + h; };
  const mine = k => { try { return JSON.parse(localStorage.getItem(mineK(k)) || '[]'); } catch (e) { return []; } };
  const addMine = (k, v) => { const m = mine(k).filter(x => x !== fp(v)); m.push(fp(v)); localStorage.setItem(mineK(k), JSON.stringify(m.slice(-30))); };
  function check() {
    for (const k of keys) {
      const local = localStorage.getItem(k), snap = localStorage.getItem(snapK(k)), srv = srvAll[k] || null, seen = localStorage.getItem(seenK(k));
      if (snap === null && srv) {                       // 이 기기에서 처음 맞추기 → 서버(다른 기기) 값을 따른다
        localStorage.setItem(k, srv); localStorage.setItem(snapK(k), srv); localStorage.setItem(seenK(k), srv); continue;
      }
      if (local !== null && local !== snap) {            // 이 기기에서 바뀜 → 서버로
        localStorage.setItem(snapK(k), local);
        addMine(k, local);
        if (local !== srv) { setTriggerValue('push', JSON.stringify({k: k, v: local, ts: Date.now()})); return; }
        continue;
      }
      if (!srv || srv === seen) continue;
      localStorage.setItem(seenK(k), srv);
      if (seen === null || mine(k).includes(fp(srv))) continue;   // 예전 버전에서 넘어옴 · 이 기기가 보낸 값 → 덮어쓰지 않음
      if (srv !== local) { localStorage.setItem(k, srv); localStorage.setItem(snapK(k), srv); }   // 다른 기기에서 바뀜 → 받기
    }
  }
  window.__bfSyncCheck = () => { try { check(); } catch (e) {} };
  window.__bfSyncCheck();
  if (!window.__bfSyncL) {                               // 차트(같은 사이트의 다른 창)에서 값이 바뀌면 바로 알 수 있다
    window.__bfSyncL = true;
    let t = null;
    window.addEventListener('storage', e => {
      if (!e.key || e.key.startsWith('bf_sync_snap:')) return;
      clearTimeout(t); t = setTimeout(() => window.__bfSyncCheck && window.__bfSyncCheck(), 1500);
    });
  }
}
"""
_sync = st.components.v2.component("bf_lsync", js=_SYNC_JS)
SYNC_KEYS = ("ls_chart_prefs", "ls_chart_prefs_m", "ls_chart_draw")   # PC 차트 설정 · 휴대폰 차트 설정 · 그림


def sync_settings(server: dict, key: str = "bf_lsync") -> dict | None:
    """브라우저 설정 ↔ 서버 설정. 이 기기에서 바뀐 값이 있으면 {"k","v"} 를 돌려준다 (호출한 쪽이 서버에 저장)."""
    import json as _json
    with _hidden(key):
        res = _sync(key=key, data={"keys": list(SYNC_KEYS), "server": {k: server.get(k) for k in SYNC_KEYS if server.get(k)}},
                    on_push_change=lambda: None)
    v = getattr(res, "push", None)
    if not v:
        return None
    try:
        d = _json.loads(v)
        return d if d.get("k") in SYNC_KEYS and isinstance(d.get("v"), str) and len(d["v"]) < 300000 else None
    except Exception:  # noqa: BLE001
        return None


# 1-2c. 관심종목 · 설정 복사본 — 서버 파일로 저장하는 사이트에서 서버가 새로 만들어져도 되살릴 수 있게 이 브라우저에 둔다.
_BK_JS = r"""
export default function (component) {
  const { data, setTriggerValue } = component;
  if (!data.dev) return;
  const K = 'bf_backup:' + data.dev;
  try {
    if (data.need) {
      if (window.__bfBkAsked === data.dev) return;
      window.__bfBkAsked = data.dev;
      setTriggerValue('bk', JSON.stringify({dev: data.dev, v: localStorage.getItem(K) || ''}));
    } else if (data.save && localStorage.getItem(K) !== data.save) localStorage.setItem(K, data.save);
  } catch (e) {}
}
"""
_bk = st.components.v2.component("bf_backup", js=_BK_JS)


def backup_channel(dev: str, save: str, need: bool, key: str = "bf_backup") -> dict | None:
    """need=True 면 브라우저에 둔 복사본을 물어본다 → {"dev", "v"} · 아니면 save 를 복사본으로 저장."""
    import json as _json
    with _hidden(key):
        res = _bk(key=key, data={"dev": dev, "save": "" if need else save, "need": need}, on_bk_change=lambda: None)
    try:
        d = _json.loads(getattr(res, "bk", None) or "null")
        return d if isinstance(d, dict) and d.get("dev") == dev else None
    except Exception:  # noqa: BLE001
        return None


# 1-3. 브라우저 번역 — 서버가 번역하지 못한 영어 뉴스(.bf-tr)를 사용자 브라우저에서 번역해 바꿔 끼운다.
#      (클라우드 서버에서는 번역 서비스가 느리거나 막히는 일이 많다) 번역 결과는 기기에 저장해 다시 요청하지 않는다.
_TR_JS = r"""
export default function () {
  if (window.__bfTr) { window.__bfTr(); return; }
  const KEY = 'bf_tr_cache_v1';
  let cache = {};
  try { cache = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { cache = {}; }
  const save = () => { try { const ks = Object.keys(cache); if (ks.length > 4000) ks.slice(0, ks.length - 4000).forEach(k => delete cache[k]);
                             localStorage.setItem(KEY, JSON.stringify(cache)); } catch (e) {} };
  let busy = false, timer = null;
  const apply = el => { const src = el.dataset.src || el.textContent; const t = cache[src];
    if (t && t !== src) { el.textContent = t; el.title = src; el.dataset.tr = '1'; } };
  async function run() {
    const els = [...document.querySelectorAll('.bf-tr:not([data-tr])')];
    els.forEach(el => { if (!el.dataset.src) el.dataset.src = el.textContent.trim(); apply(el); });
    if (busy) return;
    const todo = [...new Set(els.filter(el => !el.dataset.tr).map(el => el.dataset.src).filter(s => s && !(s in cache)))];
    if (!todo.length) return;
    busy = true;
    try {
      const chunks = []; let cur = [], n = 0;
      for (const s of todo.slice(0, 120)) { if (cur.length && n + s.length > 1500) { chunks.push(cur); cur = []; n = 0; } cur.push(s.replace(/\n/g, ' ')); n += s.length + 1; }
      if (cur.length) chunks.push(cur);
      for (const ch of chunks) {
        try {
          const r = await fetch('https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ko&dt=t&q=' + encodeURIComponent(ch.join('\n')));
          if (!r.ok) break;
          const j = await r.json();
          const parts = (j[0] || []).map(x => x && x[0] || '').join('').split('\n').map(x => x.trim());
          if (parts.length === ch.length) ch.forEach((s, i) => { if (parts[i]) cache[s] = parts[i]; });
          else for (const s of ch) {                               // 줄이 어긋나면 한 줄씩
            const r1 = await fetch('https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ko&dt=t&q=' + encodeURIComponent(s));
            if (!r1.ok) break;
            const t = ((await r1.json())[0] || []).map(x => x && x[0] || '').join('').trim();
            if (t) cache[s] = t;
          }
        } catch (e) { break; }
      }
      save();
      document.querySelectorAll('.bf-tr:not([data-tr])').forEach(apply);
    } finally { busy = false; }
  }
  window.__bfTr = () => { clearTimeout(timer); timer = setTimeout(run, 300); };
  new MutationObserver(() => window.__bfTr()).observe(document.body, {childList: true, subtree: true});
  window.__bfTr();
}
"""
_tr = st.components.v2.component("bf_tr", js=_TR_JS)

from .noemo import BOOT as _NOEMO_BOOT  # noqa: E402
_NOEMO_JS = "export default function () {\n  if (window.__bfNoEmo) return;\n  window.__bfNoEmo = true;\n" + _NOEMO_BOOT + "\n}\n"
_noemo = st.components.v2.component("bf_noemo", js=_NOEMO_JS)


def no_emoji(key: str = "bf_noemo"):
    """화면 전체에서 장식용 이모지를 숨긴다 (한 번만 심으면 이후 바뀌는 글자도 계속 정리)."""
    with _hidden(key):
        _noemo(key=key, data={})


def browser_translate(key: str = "bf_tr"):
    with _hidden(key):
        _tr(key=key, data={})


# 1-4. 관심종목 별 통로 — 어느 화면의 ☆ 이든 여기로 보낸다. fragment 밖이라 화면이 계산 중이어도 바로 저장된다.
_STAR_JS = r"""
export default function (component) {
  const { setTriggerValue } = component;
  window.__bfStar = (sym, on, name) => setTriggerValue('star', JSON.stringify({t: sym, on: !!on, n: name || '', ts: Date.now()}));
}
"""
_star = st.components.v2.component("bf_star", js=_STAR_JS)


def star_channel(key: str = "bf_star") -> dict | None:
    """반환: {"t": 티커, "on": bool, "n": 이름} (별을 눌렀을 때) 또는 None."""
    import json
    with _hidden(key):
        res = _star(key=key, data={}, on_star_change=lambda: None)
    v = getattr(res, "star", None)
    try:
        d = json.loads(v) if v else None
    except Exception:
        d = None
    return d if d and d.get("t") else None


# 1-5. 뒤로가기 = 이전 메뉴 — 메뉴를 바꿀 때마다 브라우저 방문 기록에 한 칸을 남기고,
#      휴대폰 뒤로가기(앱 포함)로 그 칸을 되돌리면 그때의 메뉴로 돌아간다. 기록 맨 처음에서 뒤로가기하면 앱이 닫힌다.
_HIST_JS = r"""
export default function (component) {
  const { data, setTriggerValue } = component;
  window.__bfHistSet = setTriggerValue;
  const page = data.page || '';
  if (!window.__bfHistOn) {
    window.__bfHistOn = true;
    window.addEventListener('popstate', e => {
      const p = e.state && e.state.bfPage;
      if (!p || p === window.__bfCur) return;
      window.__bfPop = p;
      try { window.parent.__bfPopAt = Date.now(); } catch (err) {}
      window.__bfHistSet('back', JSON.stringify({ p, ts: Date.now() }));
    });
    // Streamlit Cloud 바깥 화면(같은 주소)이 스스로 남기는 방문 기록 칸은 화면이 바뀌지 않으므로 건너뛴다
    // (안 그러면 뒤로가기를 두 번 눌러야 이전 메뉴로 간다)
    try {
      const P = window.parent;
      if (P && P !== window && P.history && !P.__bfSkipOn) {
        P.__bfSkipOn = true;
        // 뒤로가기 직후 바깥 화면이 새 칸을 쌓으면(앞쪽 기록이 지워지고 빈 칸이 생김) 새 칸 대신 지금 칸을 고쳐 쓰게 한다
        const H = P.history, push0 = H.pushState.bind(H), repl0 = H.replaceState.bind(H);
        H.pushState = function (st, t, u) {
          if (Date.now() - (P.__bfPopAt || 0) < 3000) return repl0(st, t, u);
          return push0(st, t, u);
        };
        P.addEventListener('popstate', e => {
          const s = e.state || {};
          if (s.bfPage || typeof s.idx !== 'number') return;
          const last = P.__bfLastIdx;
          const dir = typeof last !== 'number' ? -1 : (s.idx <= last ? -1 : 1);
          P.__bfLastIdx = s.idx;
          setTimeout(() => { try { dir < 0 ? history.back() : history.forward(); } catch (err) {} }, 0);
        });
      }
    } catch (e) {}
  }
  try { const P = window.parent; const st = P !== window && P.history.state;   // 바깥 화면의 지금 위치 (뒤로/앞으로 판단용)
        if (st && typeof st.idx === 'number') P.__bfLastIdx = st.idx; } catch (e) {}
  if (!page || page === window.__bfCur) return;
  try {
    if (window.__bfCur === undefined) history.replaceState({ ...(history.state || {}), bfPage: page }, '');
    else if (window.__bfPop === page) { /* 뒤로가기로 온 메뉴 — 기록을 더 쌓지 않는다 */ }
    else history.pushState({ bfPage: page }, '');
  } catch (e) {}
  window.__bfPop = null;
  window.__bfCur = page;
}
"""
_hist = st.components.v2.component("bf_hist", js=_HIST_JS)


def history_channel(page: str, key: str = "bf_hist") -> str | None:
    """지금 메뉴를 브라우저 방문 기록에 남긴다. 뒤로가기를 눌렀으면 돌아갈 메뉴 이름을 돌려준다."""
    import json
    with _hidden(key):
        res = _hist(key=key, data={"page": page}, on_back_change=lambda: None)
    v = getattr(res, "back", None)
    try:
        d = json.loads(v) if v else None
    except Exception:
        d = None
    return d.get("p") if d and d.get("p") else None


# 1-6. 앱 전체 도우미(가로 끌어 이동 · 단축키 · 앱 설치 정보 · Streamlit 배지 숨김) — 예전엔 숨은 iframe 안에서
#      window.parent 를 고쳤지만, iframe 은 다시 그려질 때 방문 기록 칸을 늘려 뒤로가기를 두 번 눌러야 했다. 이제 본문에서 바로 실행.
_HELPERS_JS = r"""
export default function (component) {
  const src = component.data.src || '';
  if (!src || window.__bfHelpers === src) return;
  window.__bfHelpers = src;
  try { new Function(src)(); } catch (e) { console.warn('bf helpers', e); }
}
"""
_helpers = st.components.v2.component("bf_helpers", js=_HELPERS_JS)


def _money_fmt(v: float | None, decimals: int) -> str:
    if v is None:
        return ""
    if decimals <= 0:
        return f"{v:,.0f}"
    s = f"{v:,.{decimals}f}".rstrip("0").rstrip(".")
    return s


def _money_parse(s) -> float | None:
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).replace(",", "").replace(" ", "").strip()
    try:
        return float(t) if t else None
    except ValueError:
        return None


def money_input(container, label: str, value: float | None, key: str, decimals: int = 0, help: str | None = None,
                on_change=None, args: tuple = (), in_form: bool = False) -> float:
    """금액 입력칸 — 입력하는 동안 천 단위 쉼표가 자동으로 들어간다 (1000 → 1,000). 숫자(float)를 돌려준다.
    쉼표 넣기는 APP_JS 가 칸 이름 끝의 보이지 않는 표시(U+2060, 소수 허용은 U+2061 추가)로 찾아서 한다."""
    def _cb():
        v = _money_parse(st.session_state.get(key))
        st.session_state[key] = _money_fmt(v, decimals) if v is not None else ""
        if on_change:
            on_change(*args)
    if key in st.session_state and not isinstance(st.session_state[key], str):   # 예전 숫자 칸 값이 남아 있으면 글자로
        st.session_state[key] = _money_fmt(_money_parse(st.session_state[key]), decimals)
    mark = ("⁡" if decimals > 0 else "") + "⁠"
    kw = {} if key in st.session_state else {"value": _money_fmt(value, decimals)}   # 상태가 있으면 그 값 (경고 방지)
    if not in_form:                     # 폼 안의 칸은 콜백을 못 단다 (쉼표는 화면에서 넣어 줌)
        kw["on_change"] = _cb
    s = container.text_input(label + mark, key=key, help=help, **kw)
    return _money_parse(s) or 0.0


def page_helpers(script_html: str, key: str = "bf_helpers"):
    """<script> 블록(들)을 iframe 없이 본문 문서에서 한 번 실행한다. 스크립트 안의 window.parent → window, window.parent.parent → window.parent."""
    import re
    body = "\n".join(re.findall(r"<script>(.*?)</script>", script_html, re.S))
    body = body.replace("window.parent.parent", "__BF_OUTER__").replace("window.parent", "window").replace("__BF_OUTER__", "window.parent")
    with _hidden(key):
        _helpers(key=key, data={"src": body})


def nav_channel(key: str = "bf_nav"):
    """반환값 .pick = '티커|시각' (검색창에서 종목을 골랐을 때)."""
    with _hidden(key):
        return _nav(key=key, data={}, on_pick_change=lambda: None)


# ---------------------------------------------------------------------------
# 2. 종목 표 (☆ + 더블클릭 열기 + 정렬)
# ---------------------------------------------------------------------------

_TABLE_CSS = f"""
:host {{ display:block; font-family:{_FONT}; }}
.wrap {{ overflow-anchor:none; border:1px solid #23283A; border-radius:12px; overflow:auto; background:#131722; }}
table {{ border-collapse:separate; border-spacing:0; width:100%; font-size:13px; color:#D1D4DC; }}
th {{ position:sticky; top:0; z-index:2; background:#161A23; color:#8C92A6; font-weight:700; font-size:12px; text-align:right;
      padding:9px 10px; border-bottom:1px solid #23283A; white-space:nowrap; cursor:pointer; user-select:none; }}
th.l, td.l {{ text-align:left; }} th.c, td.c {{ text-align:center; }}
th:hover {{ color:#fff; }} th .ar {{ color:#2962FF; }}
td {{ padding:7px 10px; border-bottom:1px solid #1A1E2A; white-space:nowrap; text-align:right; font-variant-numeric:tabular-nums; }}
tr:hover td {{ background:#182033; }}
tr {{ cursor:default; }}
.star {{ width:28px; height:28px; border-radius:8px; border:1px solid #2A2E39; background:#0E1117; color:#6B7085; font-size:15px; cursor:pointer; }}
.star:hover {{ border-color:#FFD600; color:#FFD600; }} .star.on {{ color:#FFD600; border-color:#5c5320; background:#1d1b10; }}
.logo {{ width:22px; height:22px; border-radius:50%; vertical-align:middle; background:#fff; object-fit:contain; }}
.nm {{ font-weight:700; color:#fff; max-width:260px; overflow:hidden; text-overflow:ellipsis; display:inline-block; vertical-align:middle; }}
.tk {{ color:#8C92A6; font-size:12px; }}
.up {{ color:#EF5350; }} .dn {{ color:#5B9CFF; }}
.bar {{ display:inline-block; width:70px; height:6px; border-radius:3px; background:#1E2230; vertical-align:middle; margin-right:6px; overflow:hidden; }}
.bar > i {{ display:block; height:100%; }}
.chip {{ font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; background:#1E2230; }}
.rng {{ position:relative; display:inline-block; width:64px; height:6px; border-radius:3px; vertical-align:middle; margin-right:6px;
        background:linear-gradient(90deg,#2962FF55,#363A45 50%,#EF535055); }}
.rng > i {{ position:absolute; top:-3px; width:4px; height:12px; margin-left:-2px; border-radius:2px; background:#fff; box-shadow:0 0 4px #000; }}
.hot {{ color:#FFB300; font-weight:800; }}
th[title] {{ text-decoration:underline dotted #5D6378; text-underline-offset:3px; }}
.hint {{ font-size:11px; color:#5D6378; padding:6px 2px; }}
"""

_TABLE_JS = r"""
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let root = parentElement.querySelector('.root');
  if (!root) {
    root = document.createElement('div'); root.className = 'root';
    root.innerHTML = `<div class="wrap"><table><thead></thead><tbody></tbody></table></div><div class="hint"></div>`;
    parentElement.appendChild(root);
    root.__sort = null;
    const tb = root.querySelector('tbody');
    tb.addEventListener('click', e => {
      const s = e.target.closest('.star');
      if (s) { e.stopPropagation(); s.classList.toggle('on'); const on = s.classList.contains('on'); s.textContent = on ? '★' : '☆';
               if (typeof window.__bfStar === 'function') window.__bfStar(s.dataset.t, on, s.dataset.n || '');
               else root.__set('star', s.dataset.t + '|' + (on ? 1 : 0) + '|' + Date.now()); }
    });
    tb.addEventListener('dblclick', e => { if (e.target.closest('.star')) return; const tr = e.target.closest('tr'); if (tr) root.__set('open', tr.dataset.t + '|' + Date.now()); });
    root.querySelector('thead').addEventListener('click', e => {
      const th = e.target.closest('th'); if (!th || !th.dataset.k) return;
      const k = th.dataset.k; root.__sort = (root.__sort && root.__sort[0] === k) ? [k, -root.__sort[1]] : [k, th.dataset.num === '1' ? -1 : 1];
      render();
    });
    function render() {
      const D = root.__data, cols = D.columns;
      let rows = D.rows.slice();
      if (root.__sort) { const [k0, dir] = root.__sort; const k = (cols.find(c => c.k === k0) || {}).sk || k0;
        rows.sort((a, b) => { const x = a[k], y = b[k];
        if (x == null) return 1; if (y == null) return -1; return (x > y ? 1 : x < y ? -1 : 0) * dir; }); }
      const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
      const num = (v, d) => v == null || isNaN(v) ? '-' : Number(v).toLocaleString(undefined, {minimumFractionDigits: d, maximumFractionDigits: d});
      const pdec = v => v == null ? 2 : Math.abs(v) >= 1000 ? 0 : Math.abs(v) >= 1 ? 2 : Math.abs(v) >= 0.01 ? 4 : 8;
      const spark = arr => { if (!arr || arr.length < 2) return ''; const lo = Math.min(...arr), hi = Math.max(...arr), r = (hi - lo) || 1;
        const pts = arr.map((v, i) => `${(i * 90 / (arr.length - 1)).toFixed(1)},${(22 - (v - lo) / r * 20).toFixed(1)}`).join(' ');
        const c = arr[arr.length - 1] >= arr[0] ? '#EF5350' : '#5B9CFF';
        return `<svg width="90" height="24"><polyline fill="none" stroke="${c}" stroke-width="1.5" points="${pts}"/></svg>`; };
      const scol = v => v >= 85 ? '#FF1744' : v >= 70 ? '#00C853' : v >= 60 ? '#64DD17' : v >= 40 ? '#FFD600' : '#78909C';
      const tcol = v => v >= 70 ? '#FF1744' : v >= 55 ? '#FF9100' : v >= 40 ? '#FFD600' : '#78909C';
      const cell = (c, r) => { const v = r[c.k];
        switch (c.t) {
          case 'star': return `<td class="c"><button class="star ${r._star ? 'on' : ''}" data-t="${esc(r._t)}" data-n="${esc(r.name || r._n || '')}" title="관심종목">${r._star ? '★' : '☆'}</button></td>`;
          case 'logo': return `<td class="c">${v ? `<img class="logo" src="${esc(v)}" loading="lazy">` : ''}</td>`;
          case 'name': return `<td class="l"><span class="nm">${esc(v)}</span></td>`;
          case 'tk': return `<td class="l tk">${esc(v)}</td>`;
          case 'price': return `<td>${num(v, pdec(v))}</td>`;
          case 'pct': return `<td class="${v == null ? '' : v >= 0 ? 'up' : 'dn'}">${v == null ? '-' : (v >= 0 ? '+' : '') + num(v, c.d ?? 2) + '%'}</td>`;
          case 'num': return `<td>${num(v, c.d ?? 1)}</td>`;
          case 'rank': return `<td class="c">${v == null ? '<span class="tk">-</span>' : `<b style="color:${v <= 3 ? '#FFD600' : '#D1D4DC'}">${v}위</b>`}</td>`;
          case 'score': return `<td>${v == null ? '<span class="tk">-</span>' : `<span class="bar"><i style="width:${Math.min(100, v)}%;background:${scol(v)}"></i></span><b style="color:${scol(v)}">${num(v, 0)}</b>`}</td>`;
          case 'top': return `<td>${v == null ? '-' : `<b style="color:${tcol(v)}">${num(v, 0)}</b>`}</td>`;
          case 'spark': return `<td class="c">${spark(v)}</td>`;
          case 'nm2': return `<td class="l"><span class="nm">${esc(v)}</span><br><span class="tk">${esc(r[c.sub] || '')}</span></td>`;
          case 'range': return `<td>${v == null ? '-' : `<span class="rng" title="52주 최저 0 · 최고 100"><i style="left:${Math.max(0, Math.min(100, v))}%"></i></span>${num(v, 0)}`}</td>`;
          case 'chip': return `<td class="l">${v ? `<span class="chip" style="color:${esc(r[c.k + '_c'] || '#B0B4C0')};border:1px solid ${esc(r[c.k + '_c'] || '#363A45')}55">${esc(v)}</span>` : '<span class="tk">-</span>'}</td>`;
          case 'x': return `<td class="${v != null && v >= 2 ? 'hot' : ''}">${v == null ? '-' : num(v, 1) + '배'}</td>`;
          default: return `<td class="${c.a || 'l'}">${esc(v)}</td>`;
        } };
      const ar = k => root.__sort && root.__sort[0] === k ? `<span class="ar">${root.__sort[1] > 0 ? ' ▲' : ' ▼'}</span>` : '';
      root.querySelector('thead').innerHTML = '<tr>' + cols.map(c => `<th class="${['star','logo','spark','rank'].includes(c.t) ? 'c' : ['name','tk','text'].includes(c.t) && !c.a ? 'l' : ''}"
         data-k="${['star','logo','spark'].includes(c.t) ? '' : c.k}" data-num="${['price','pct','num','score','top','range','x'].includes(c.t) || c.sk ? 1 : 0}"${c.tip ? ` title="${esc(c.tip)}"` : ''}>${esc(c.l)}${ar(c.k)}</th>`).join('') + '</tr>';
      root.querySelector('tbody').innerHTML = rows.map(r => `<tr data-t="${esc(r._t)}">${cols.map(c => cell(c, r)).join('')}</tr>`).join('');
      root.querySelector('.hint').textContent = D.hint || '';
      try { root.__clean(root); } catch (e) {}   // 표 안 글자도 장식 이모지 없이
    }
    root.__render = render;
    root.__clean = (() => { /*__NOEMO_CORE__*/ return clean; })();
  }
  root.__set = setTriggerValue; root.__data = data;
  root.querySelector('.wrap').style.maxHeight = (data.height || 640) + 'px';
  root.__render();
}
"""

from .noemo import CORE as _NOEMO_CORE  # noqa: E402
_TABLE_JS = _TABLE_JS.replace("/*__NOEMO_CORE__*/", _NOEMO_CORE)
_table = st.components.v2.component("bf_table", css=_TABLE_CSS, js=_TABLE_JS)


def stock_table(key: str, columns: list[dict], rows: list[dict], height: int = 640, hint: str = ""):
    """columns: [{"k": 키, "l": 머리글, "t": star|logo|name|tk|price|pct|num|rank|score|top|spark|text, "d": 소수점}]
    rows: 각 행 dict (+ "_t": 티커, "_star": bool). 반환값 .star / .open 은 '티커|시각' 문자열."""
    return _table(key=key, data=_clean({"columns": columns, "rows": rows, "height": height, "hint": hint}),
                  on_star_change=lambda: None, on_open_change=lambda: None)


# ---------------------------------------------------------------------------
# 2-1. 섹터 지도 (finviz 스타일 트리맵, 종목 칸 클릭 → 열기)
# ---------------------------------------------------------------------------

PLOTLY_JS = "https://cdn.jsdelivr.net/npm/plotly.js-dist-min@3.0.1/plotly.min.js"

_TREEMAP_JS = r"""
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let el = parentElement.querySelector('.bf-tm');
  if (!el) { el = document.createElement('div'); el.className = 'bf-tm'; el.style.width = '100%'; parentElement.appendChild(el); }
  el.style.height = (data.height || 640) + 'px';
  el.__set = setTriggerValue;
  const draw = () => {
    const fig = JSON.parse(data.fig);
    window.Plotly.react(el, fig.data, fig.layout, {displayModeBar: false, responsive: true});
    if (!el.__bound) {
      el.__bound = true;
      el.on('plotly_click', ev => {
        const p = ev.points && ev.points[0];
        if (p && p.customdata && p.customdata[0]) { el.__set('open', p.customdata[0] + '|' + Date.now()); return false; }
      });
    }
  };
  if (window.Plotly) { draw(); return; }
  if (!window.__bfPlotlyLoading) {
    window.__bfPlotlyLoading = new Promise((res, rej) => {
      const s = document.createElement('script'); s.src = data.lib; s.onload = res; s.onerror = rej; document.head.appendChild(s);
    });
  }
  window.__bfPlotlyLoading.then(draw);
}
"""

_treemap = st.components.v2.component("bf_treemap", js=_TREEMAP_JS, isolate_styles=False)


def treemap(key: str, fig_json: str, height: int = 640):
    """반환값 .open = '티커|시각' (종목 칸을 클릭했을 때). 섹터 칸 클릭은 확대/축소."""
    return _treemap(key=key, data={"fig": fig_json, "height": height, "lib": PLOTLY_JS}, on_open_change=lambda: None)


# ---------------------------------------------------------------------------
# 3. 카드 격자 (같은 줄 높이 정렬)
# ---------------------------------------------------------------------------

_CARD_CSS = f"""
:host {{ display:block; font-family:{_FONT}; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(250px, 1fr)); gap:14px; align-items:stretch; }}
.card {{ background:#131722; border:1px solid #23283A; border-radius:14px; padding:14px 16px 12px; display:flex; flex-direction:column;
         cursor:pointer; transition:border-color .15s, transform .15s; min-width:0; }}
.card:hover {{ border-color:#2962FF; transform:translateY(-1px); }}
.top {{ display:flex; justify-content:space-between; align-items:flex-start; gap:8px; }}
.t {{ font-size:16px; font-weight:800; color:#fff; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.n {{ font-size:12px; color:#8C92A6; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-top:2px; }}
.s {{ font-size:30px; font-weight:800; line-height:1; flex:none; }}
.chips {{ display:flex; gap:5px; flex-wrap:nowrap; overflow:hidden; height:22px; margin:8px 0 6px; }}
.chip {{ font-size:11px; font-weight:800; padding:3px 7px; border-radius:6px; background:#1E2230; color:#9AA0B4; white-space:nowrap; }}
.bar {{ height:6px; border-radius:3px; background:#1E2230; overflow:hidden; }} .bar > i {{ display:block; height:100%; }}
.sp {{ margin:8px 0 4px; height:38px; }}
.m {{ font-size:12px; color:#8C92A6; line-height:1.55; margin-top:auto; }}
.foot {{ display:flex; justify-content:space-between; align-items:center; margin-top:10px; padding-top:9px; border-top:1px solid #1E2230; }}
.open {{ font-size:12px; font-weight:700; color:#5B9CFF; }}
.star {{ width:40px; height:40px; border-radius:10px; border:1px solid #2A2E39; background:#0E1117; color:#6B7085; font-size:15px; cursor:pointer; }}
.star:hover {{ border-color:#FFD600; color:#FFD600; }} .star.on {{ color:#FFD600; border-color:#5c5320; background:#1d1b10; }}
"""

_CARD_JS = r"""
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let root = parentElement.querySelector('.grid');
  if (!root) {
    root = document.createElement('div'); root.className = 'grid'; parentElement.appendChild(root);
    root.addEventListener('click', e => {
      const s = e.target.closest('.star');
      if (s) { e.stopPropagation(); s.classList.toggle('on'); const on = s.classList.contains('on'); s.textContent = on ? '★' : '☆';
               if (typeof window.__bfStar === 'function') window.__bfStar(s.dataset.t, on, s.dataset.n || '');
               else root.__set('star', s.dataset.t + '|' + (on ? 1 : 0) + '|' + Date.now()); return; }
      const c = e.target.closest('.card'); if (c) root.__set('open', c.dataset.t + '|' + Date.now());
    });
  }
  root.__set = setTriggerValue;
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const spark = (arr, c) => { if (!arr || arr.length < 2) return ''; const lo = Math.min(...arr), hi = Math.max(...arr), r = (hi - lo) || 1;
    const pts = arr.map((v, i) => `${(i * 200 / (arr.length - 1)).toFixed(1)},${(36 - (v - lo) / r * 32).toFixed(1)}`).join(' ');
    return `<svg width="100%" height="38" viewBox="0 0 200 38" preserveAspectRatio="none"><polyline fill="none" stroke="${c}" stroke-width="1.6" points="${pts}"/></svg>`; };
  root.innerHTML = (data.cards || []).map(c => `<div class="card" data-t="${esc(c.t)}">
     <div class="top"><div style="min-width:0"><div class="t">${esc(c.title)}</div><div class="n">${esc(c.name)}</div></div>
       <div class="s" style="color:${c.color}">${esc(c.score)}</div></div>
     <div class="chips">${(c.chips || []).map(x => `<span class="chip" style="color:${x[1]}">${esc(x[0])}</span>`).join('')}</div>
     <div class="bar"><i style="width:${Math.min(100, c.score)}%;background:${c.color}"></i></div>
     <div class="sp">${spark(c.spark, '#5B9CFF')}</div>
     <div class="m">${esc(c.line1)}<br>${esc(c.line2)}</div>
     <div class="foot"><span class="open">상세 분석 →</span>
       <button class="star ${c.starred ? 'on' : ''}" data-t="${esc(c.t)}" data-n="${esc(c.name || '')}" title="관심종목">${c.starred ? '★' : '☆'}</button></div>
   </div>`).join('');
}
"""

_cards = st.components.v2.component("bf_cards", css=_CARD_CSS, js=_CARD_JS)


def card_grid(key: str, cards: list[dict]):
    """cards: [{"t","title","name","score","color","chips":[[글자,색]],"spark","line1","line2","starred"}]"""
    return _cards(key=key, data=_clean({"cards": cards}), on_star_change=lambda: None, on_open_change=lambda: None)


_NAME_SUFFIX = __import__("re").compile(
    r"[,\s]+(Corporation|Corp\.?|Incorporated|Inc\.?|Holdings?|Group|Company|Co\.?|Limited|Ltd\.?|plc|PLC|N\.V\.|S\.A\.|AG|SE|L\.P\.|LP)$")


def short_name(name, limit: int = 22) -> str:
    """'Permian Resources Corporation' → 'Permian Resources' — 영문 회사명 꼬리(Inc., Corp. …)를 떼고, 길면 … 로 줄인다."""
    s = str(name or "").strip()
    for _ in range(3):
        s2 = _NAME_SUFFIX.sub("", s).strip(" ,")
        if s2 == s or not s2:
            break
        s = s2
    return s if len(s) <= limit else s[:limit - 1].rstrip() + "…"

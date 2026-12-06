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
.inp {{ width:100%; box-sizing:border-box; height:48px; border-radius:12px; border:1px solid #2A2E39; background:#131722;
        color:#D1D4DC; font-size:16px; padding:0 40px 0 42px; outline:none; font-family:inherit; }}
.inp:focus {{ border-color:#2962FF; box-shadow:0 0 0 2px rgba(41,98,255,.18); }}
.ico {{ position:absolute; left:15px; top:14px; font-size:16px; opacity:.75; pointer-events:none; }}
.clr {{ position:absolute; right:10px; top:10px; width:28px; height:28px; border:none; background:transparent; color:#6B7085;
        font-size:18px; cursor:pointer; border-radius:6px; display:none; }}
.clr:hover {{ background:#1E2230; color:#fff; }}
.list {{ margin-top:6px; background:#131722; border:1px solid #2A2E39; border-radius:12px; overflow:hidden; display:none;
         max-height:440px; overflow-y:auto; }}
.row {{ display:flex; align-items:center; gap:10px; padding:9px 12px; cursor:pointer; border-bottom:1px solid #1A1E2A; }}
.row:last-child {{ border-bottom:none; }}
.row.hi, .row:hover {{ background:#1A2340; }}
.star {{ flex:none; width:30px; height:30px; border-radius:8px; border:1px solid #2A2E39; background:#0E1117; color:#6B7085;
         font-size:16px; cursor:pointer; line-height:1; }}
.star:hover {{ border-color:#FFD600; color:#FFD600; }}
.star.on {{ color:#FFD600; border-color:#5c5320; background:#1d1b10; }}
.sym {{ font-weight:800; color:#fff; min-width:92px; }}
.nm {{ color:#C6CAD6; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; flex:1; min-width:0; }}
.meta {{ color:#6B7085; font-size:12px; white-space:nowrap; flex:none; }}
.tag {{ font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; background:#1E2230; color:#9AA0B4; flex:none; }}
.empty {{ padding:14px; color:#6B7085; font-size:13px; }}
.hint {{ padding:6px 12px; font-size:11px; color:#5D6378; border-top:1px solid #1A1E2A; background:#10141d; }}
"""

_SEARCH_JS = r"""
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let root = parentElement.querySelector('.sbx');
  // 즉시 검색 색인 (static/search_index.json) — 한 번만 받아 둔다
  if (!window.__bfIdx) {
    window.__bfIdx = fetch('app/static/search_index.json', {cache: 'force-cache'}).then(r => r.ok ? r.json() : {rows: []})
      .then(j => (j.rows || []).map((r, i) => ({s: r[0], n: r[1], a: r[2], t: r[3], e: r[4], g: r[5], i,
                                             S: r[0].toUpperCase(), B: r[0].toUpperCase().split(/[.\-=]/)[0].replace('^', ''),
                                             N: (r[1] + ' ' + r[2]).toLowerCase().replace(/\s+/g, ' ')})))
      .catch(() => []);
    window.__bfIdx.then(rows => { window.__bfRows = rows; });
  }
  const local = q => {
    const rows = window.__bfRows || []; if (!rows.length) return [];
    const Q = q.toUpperCase(), ql = q.toLowerCase().replace(/\s+/g, ' '), qn = ql.replace(/\s/g, '');
    const out = [];
    for (const r of rows) {
      let sc = -1;
      if (r.S === Q || r.B === Q) sc = 0;
      else if (r.S.startsWith(Q)) sc = 1;
      else if (r.N.startsWith(ql) || r.N.replace(/\s/g, '').startsWith(qn)) sc = 2;
      else if (q.length >= 2 && r.N.includes(ql)) sc = 3;
      if (sc >= 0) out.push([sc, r.i, r]);
    }
    out.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
    return out.slice(0, 12).map(x => ({symbol: x[2].s, name: x[2].a && /[가-힣]/.test(x[2].a) ? x[2].a + ' · ' + x[2].n : x[2].n,
                                       type: x[2].t, exchange: x[2].e, region: x[2].g}));
  };
  if (!root) {
    root = document.createElement('div');
    root.className = 'sbx';
    root.innerHTML = `<span class="ico">🔍</span><input class="inp" autocomplete="off" spellcheck="false">
      <button class="clr" title="지우기">✕</button><div class="list"></div>`;
    parentElement.appendChild(root);
    const inp = root.querySelector('.inp'), list = root.querySelector('.list'), clr = root.querySelector('.clr');
    root.__hi = 0;
    let timer = null;
    const send = (k, v) => root.__set(k, v);
    const pick = sym => {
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
      clr.style.display = inp.value ? 'block' : 'none';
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
                send('star', st.dataset.s + '|' + (on ? 1 : 0) + '|' + Date.now()); return; }
      const r = e.target.closest('.row'); if (r) pick(r.dataset.s);
    });
    function paint(rows) { rows.forEach((r, i) => r.classList.toggle('hi', i === root.__hi)); if (rows[root.__hi]) rows[root.__hi].scrollIntoView({block: 'nearest'}); }
    root.__paint = paint;
    root.__draw = (res, quick) => {
      const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
      const on = r => root.__starred.has(String(r.symbol).toUpperCase());
      list.innerHTML = res.length ? res.map(r => `<div class="row" data-s="${esc(r.symbol)}">
          <button class="star ${on(r) ? 'on' : ''}" data-s="${esc(r.symbol)}" title="관심종목 ${on(r) ? '해제' : '등록'}">${on(r) ? '★' : '☆'}</button>
          <span class="sym">${esc(r.symbol)}</span><span class="nm">${esc(r.name)}</span>
          <span class="meta">${esc(r.type)} · ${esc(r.exchange)}</span><span class="tag">${esc(r.region)}</span></div>`).join('')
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
  const res = data.results || [];
  if (res.length || !local(q).length) root.__draw(res, false);
}
"""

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


def nav_channel(key: str = "bf_nav"):
    """반환값 .pick = '티커|시각' (검색창에서 종목을 골랐을 때)."""
    with st.container(key=f"{key}_box"):
        st.markdown(f"<style>.st-key-{key}_box{{display:none!important}}</style>", unsafe_allow_html=True)
        return _nav(key=key, data={}, on_pick_change=lambda: None)


# ---------------------------------------------------------------------------
# 2. 종목 표 (☆ + 더블클릭 열기 + 정렬)
# ---------------------------------------------------------------------------

_TABLE_CSS = f"""
:host {{ display:block; font-family:{_FONT}; }}
.wrap {{ border:1px solid #23283A; border-radius:12px; overflow:auto; background:#131722; }}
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
               root.__set('star', s.dataset.t + '|' + (on ? 1 : 0) + '|' + Date.now()); }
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
          case 'star': return `<td class="c"><button class="star ${r._star ? 'on' : ''}" data-t="${esc(r._t)}" title="관심종목">${r._star ? '★' : '☆'}</button></td>`;
          case 'logo': return `<td class="c">${v ? `<img class="logo" src="${esc(v)}" loading="lazy">` : ''}</td>`;
          case 'name': return `<td class="l"><span class="nm">${esc(v)}</span></td>`;
          case 'tk': return `<td class="l tk">${esc(v)}</td>`;
          case 'price': return `<td>${num(v, pdec(v))}</td>`;
          case 'pct': return `<td class="${v == null ? '' : v >= 0 ? 'up' : 'dn'}">${v == null ? '-' : (v >= 0 ? '+' : '') + num(v, c.d ?? 2) + '%'}</td>`;
          case 'num': return `<td>${num(v, c.d ?? 1)}</td>`;
          case 'score': return `<td>${v == null ? '<span class="tk">-</span>' : `<span class="bar"><i style="width:${Math.min(100, v)}%;background:${scol(v)}"></i></span><b style="color:${scol(v)}">${num(v, 0)}</b>`}</td>`;
          case 'top': return `<td>${v == null ? '-' : `<b style="color:${tcol(v)}">${num(v, 0)}</b>`}</td>`;
          case 'spark': return `<td class="c">${spark(v)}</td>`;
          default: return `<td class="${c.a || 'l'}">${esc(v)}</td>`;
        } };
      const ar = k => root.__sort && root.__sort[0] === k ? `<span class="ar">${root.__sort[1] > 0 ? ' ▲' : ' ▼'}</span>` : '';
      root.querySelector('thead').innerHTML = '<tr>' + cols.map(c => `<th class="${['star','logo','spark'].includes(c.t) ? 'c' : ['name','tk','text'].includes(c.t) && !c.a ? 'l' : ''}"
         data-k="${['star','logo','spark'].includes(c.t) ? '' : c.k}" data-num="${['price','pct','num','score','top'].includes(c.t) || c.sk ? 1 : 0}">${esc(c.l)}${ar(c.k)}</th>`).join('') + '</tr>';
      root.querySelector('tbody').innerHTML = rows.map(r => `<tr data-t="${esc(r._t)}">${cols.map(c => cell(c, r)).join('')}</tr>`).join('');
      root.querySelector('.hint').textContent = D.hint || '';
    }
    root.__render = render;
  }
  root.__set = setTriggerValue; root.__data = data;
  root.querySelector('.wrap').style.maxHeight = (data.height || 640) + 'px';
  root.__render();
}
"""

_table = st.components.v2.component("bf_table", css=_TABLE_CSS, js=_TABLE_JS)


def stock_table(key: str, columns: list[dict], rows: list[dict], height: int = 640, hint: str = ""):
    """columns: [{"k": 키, "l": 머리글, "t": star|logo|name|tk|price|pct|num|score|top|spark|text, "d": 소수점}]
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
.s {{ font-size:32px; font-weight:800; line-height:1; flex:none; }}
.chips {{ display:flex; gap:5px; flex-wrap:nowrap; overflow:hidden; height:22px; margin:8px 0 6px; }}
.chip {{ font-size:11px; font-weight:800; padding:3px 7px; border-radius:6px; background:#1E2230; color:#9AA0B4; white-space:nowrap; }}
.bar {{ height:6px; border-radius:3px; background:#1E2230; overflow:hidden; }} .bar > i {{ display:block; height:100%; }}
.sp {{ margin:8px 0 4px; height:38px; }}
.m {{ font-size:12px; color:#8C92A6; line-height:1.55; margin-top:auto; }}
.foot {{ display:flex; justify-content:space-between; align-items:center; margin-top:10px; padding-top:9px; border-top:1px solid #1E2230; }}
.open {{ font-size:12px; font-weight:700; color:#5B9CFF; }}
.star {{ width:30px; height:30px; border-radius:8px; border:1px solid #2A2E39; background:#0E1117; color:#6B7085; font-size:15px; cursor:pointer; }}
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
               root.__set('star', s.dataset.t + '|' + (on ? 1 : 0) + '|' + Date.now()); return; }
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
       <button class="star ${c.starred ? 'on' : ''}" data-t="${esc(c.t)}" title="관심종목">${c.starred ? '★' : '☆'}</button></div>
   </div>`).join('');
}
"""

_cards = st.components.v2.component("bf_cards", css=_CARD_CSS, js=_CARD_JS)


def card_grid(key: str, cards: list[dict]):
    """cards: [{"t","title","name","score","color","chips":[[글자,색]],"spark","line1","line2","starred"}]"""
    return _cards(key=key, data=_clean({"cards": cards}), on_star_change=lambda: None, on_open_change=lambda: None)

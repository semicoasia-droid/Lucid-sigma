"""화면 글자에서 장식용 이모지를 빼는 브라우저 코드 (앱 화면 · 차트 iframe 공용)."""

CORE = r"""
// 화면 글자에서 장식용 이모지·국기·₿ 를 뺀다 (전문가 화면 느낌) — 상태 색 점(🟢🟡🔴🟠)과 ★☆✕▲▼ 같은 기호는 남김
const KEEP = new Set(['🟢', '🟡', '🔴', '🟠', '🔵', '★', '☆', '✕', '✓', '▲', '▼', '▶', '◀', '©', '®', '™', '↑', '↓', '→', '←', '↔', '↕', '↗', '↘']);
const RX = /(?:[\u{1F1E6}-\u{1F1FF}]{2}|₿|\p{Extended_Pictographic}(?:️|⃣|[\u{1F3FB}-\u{1F3FF}]|‍\p{Extended_Pictographic}️?)*)(?:[  ](?=\S))?/gu;
const SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'INPUT', 'CODE', 'PRE']);
function clean(node) {
  if (node.nodeType === 3) {
    const v = node.nodeValue; if (!v || !RX.test(v)) return; RX.lastIndex = 0;
    const p = node.parentElement; if (!p || SKIP.has(p.tagName) || p.isContentEditable || p.closest('[data-keep-emoji]')) return;
    const nv = v.replace(RX, m => { const e = m.trimEnd(); return KEEP.has(e) || KEEP.has(e.replace('️', '')) ? m : ''; });
    if (nv !== v) node.nodeValue = nv; return;
  }
  if (node.nodeType !== 1 || SKIP.has(node.tagName)) return;
  const w = document.createTreeWalker(node, NodeFilter.SHOW_TEXT); let n; const all = [];
  while ((n = w.nextNode())) all.push(n); all.forEach(clean);
}

"""

BOOT = CORE + r"""
clean(document.body);
new MutationObserver(ms => { for (const m of ms) { if (m.type === 'characterData') clean(m.target); else m.addedNodes.forEach(clean); } })
  .observe(document.body, {childList: true, subtree: true, characterData: true});
"""

"""차트 터치 조작 (TradingView 와 같은 방식) — 여러 차트(분석 · 단타 · 선 차트)가 함께 쓰는 자바스크립트.

- 두 손가락 벌리기/오므리기 : 가로(시간) 확대·축소만 (Lightweight Charts 기본 동작)
- 오른쪽 가격 숫자 칸을 한 손가락으로 위아래로 끌기 : 세로 확대·축소 (아래로 = 축소, 위로 = 확대) · 옆으로 끌면 차트 이동
- 가격 숫자 칸을 두 번 톡톡 : 세로 자동 맞춤
"""

AXIS_JS = r"""
// el: 차트를 담은 요소 · chartFn(): 지금 차트 · getVZ(): 지금 세로 배율 · setVZ(v): 배율 적용 (null = 자동 맞춤)
function lsAxisTouch(el, chartFn, getVZ, setVZ) {
  if (!el || el.__lsAxisT) return; el.__lsAxisT = true;
  let T = null, lastTap = 0;
  const inAxis = (x, y) => {
    const r = el.getBoundingClientRect(), ch = chartFn(); let w = 0, h = 0;
    try { w = ch.priceScale('right').width(); h = ch.timeScale().height(); } catch (e) {}
    return w > 0 && x >= r.right - w - 4 && x <= r.right && y >= r.top && y <= r.bottom - h;
  };
  // 손가락 방향을 먼저 정한 뒤 한 가지만: 위아래로 8px 이상 = 세로 배율 · 옆으로 = 차트 좌우 이동
  // (예전엔 옆으로 밀어도 손가락이 조금만 위아래로 흔들리면 세로 배율이 매번 바뀌어 화면이 떨리고 커졌다 작아졌다 했다)
  el.addEventListener('touchstart', e => {
    if (e.touches.length !== 1) { T = null; return; }
    const t = e.touches[0]; if (!inAxis(t.clientX, t.clientY)) return;
    e.preventDefault(); e.stopPropagation();
    const now = Date.now();
    if (now - lastTap < 320) { lastTap = 0; T = null; setVZ(null); return; }
    lastTap = now; let r0 = null; try { r0 = chartFn().timeScale().getVisibleLogicalRange(); } catch (x) {}
    T = { x: t.clientX, y: t.clientY, vz: getVZ(), mode: '', r0 };
  }, { capture: true, passive: false });
  el.addEventListener('touchmove', e => {
    if (!T) return;
    if (e.touches.length !== 1) { T = null; return; }
    e.preventDefault(); e.stopPropagation();
    const t = e.touches[0], dx = t.clientX - T.x, dy = t.clientY - T.y;
    if (!T.mode) { if (Math.hypot(dx, dy) < 8) return; T.mode = Math.abs(dy) > Math.abs(dx) * 1.2 ? 'v' : 'h'; T.x = t.clientX; T.y = t.clientY; lastTap = 0; return; }
    if (T.mode === 'v') { setVZ(Math.max(0.25, Math.min(3, T.vz * Math.exp((t.clientY - T.y) / 160)))); return; }
    const ch = chartFn(), r = T.r0; if (!ch || !r) return;
    let w = 0; try { w = el.clientWidth - ch.priceScale('right').width(); } catch (x) {}
    if (w <= 0) return; let sh = -(t.clientX - T.x) * (r.to - r.from) / w;
    if (typeof limits === 'function') { const L = limits(r.to - r.from); sh = Math.max(Math.min(0, L.lo - r.from), Math.min(Math.max(0, L.hi - r.to), sh)); }   // 양 끝의 빈 화면까지 밀리지 않게
    try { ch.timeScale().setVisibleLogicalRange({ from: r.from + sh, to: r.to + sh }); } catch (x) {}
  }, { capture: true, passive: false });
  const end = e => { if (T) { e.stopPropagation(); T = null; } };
  el.addEventListener('touchend', end, { capture: true });
  el.addEventListener('touchcancel', end, { capture: true });
}
"""

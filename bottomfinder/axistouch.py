"""차트 터치 조작 (TradingView 와 같은 방식) — 여러 차트(분석 · 단타 · 선 차트)가 함께 쓰는 자바스크립트.

- 두 손가락 벌리기/오므리기 : 가로(시간) 확대·축소만 (Lightweight Charts 기본 동작)
- 오른쪽 가격 숫자 칸을 한 손가락으로 위아래로 끌기 : 세로 확대·축소 (아래로 = 축소, 위로 = 확대)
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
  el.addEventListener('touchstart', e => {
    if (e.touches.length !== 1) { T = null; return; }
    const t = e.touches[0]; if (!inAxis(t.clientX, t.clientY)) return;
    e.preventDefault(); e.stopPropagation();
    const now = Date.now();
    if (now - lastTap < 320) { lastTap = 0; T = null; setVZ(null); return; }
    lastTap = now; T = { y: t.clientY, vz: getVZ() };
  }, { capture: true, passive: false });
  el.addEventListener('touchmove', e => {
    if (!T) return;
    if (e.touches.length !== 1) { T = null; return; }
    e.preventDefault(); e.stopPropagation();
    setVZ(Math.max(0.08, Math.min(6, T.vz * Math.exp((e.touches[0].clientY - T.y) / 160))));
  }, { capture: true, passive: false });
  const end = e => { if (T) { e.stopPropagation(); T = null; } };
  el.addEventListener('touchend', end, { capture: true });
  el.addEventListener('touchcancel', end, { capture: true });
}
"""

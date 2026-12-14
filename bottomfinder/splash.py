"""앱을 켤 때 잠깐 보이는 시작 화면 — 반도체 칩(다이) 위로 회로가 그려지고 Lucid-sigma 가 떠오른다.

자바스크립트 없이 CSS 애니메이션만 쓴다 (화면이 다시 그려져도 같은 요소라 한 번만 재생).
뒤에 있는 앱은 그대로 쓸 수 있도록 눌림은 통과시킨다.
"""
import math

import streamlit as st


def _chip_svg() -> str:
    C, half, n, gap = 200, 62, 7, 15            # 가운데 · 칩 반 크기 · 한 변 핀 수 · 핀 간격
    traces, pins, vias = [], [], []
    k = 0
    for side in range(4):
        for i in range(n):
            o = (i - (n - 1) / 2) * gap
            # 칩 가장자리 핀 끝 → 밖으로 곧게 → 45° 꺾임 → 다시 곧게
            L1, L2, L3 = 14 + (i % 3) * 6, 16 + (i * 7 % 4) * 6, 34 + (i * 11 % 5) * 10
            sgn = -1 if o < 0 else 1 if o > 0 else (1 if side % 2 else -1)
            pts = [(half, o), (half + 9, o), (half + 9 + L1, o), (half + 9 + L1 + L2, o + sgn * L2), (half + 9 + L1 + L2 + L3, o + sgn * L2)]
            ang = side * math.pi / 2
            ca, sa = math.cos(ang), math.sin(ang)
            P = [(C + x * ca - y * sa, C + x * sa + y * ca) for x, y in pts]
            pins.append(f"M{P[0][0]:.1f} {P[0][1]:.1f}L{P[1][0]:.1f} {P[1][1]:.1f}")
            d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in P[1:])
            dl = f"{(k % 9) * 0.07 + 0.25:.2f}s"
            traces.append(f"<path class='tr' d='{d}' style='animation-delay:{dl}'/>"
                          f"<path class='pl' d='{d}' style='animation-delay:{(k % 11) * 0.11 + 0.9:.2f}s'/>")
            vias.append(f"<circle class='via' cx='{P[-1][0]:.1f}' cy='{P[-1][1]:.1f}' r='2.6' style='animation-delay:{(k % 9) * 0.07 + 0.85:.2f}s'/>")
            k += 1
    grid = "".join(f"<path d='M{C - half + 8 + j * 14} {C - half + 6}V{C + half - 6}M{C - half + 6} {C - half + 8 + j * 14}H{C + half - 6}'/>" for j in range(9))
    return f"""<svg class='chip' viewBox='0 0 400 400' xmlns='http://www.w3.org/2000/svg'>
<defs>
 <linearGradient id='bfg' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='#3D7BFF'/><stop offset='1' stop-color='#00E0C0'/></linearGradient>
 <radialGradient id='bfd' cx='.5' cy='.45' r='.7'><stop offset='0' stop-color='#16213A'/><stop offset='1' stop-color='#0A0F1C'/></radialGradient>
 <filter id='bfgl' x='-50%' y='-50%' width='200%' height='200%'><feGaussianBlur stdDeviation='3.2' result='b'/><feMerge><feMergeNode in='b'/><feMergeNode in='SourceGraphic'/></feMerge></filter>
</defs>
<g class='wafer'><circle cx='200' cy='200' r='186'/><circle cx='200' cy='200' r='170' stroke-dasharray='2 7'/></g>
<g fill='none' stroke='url(#bfg)' stroke-width='1.4' stroke-linecap='round' stroke-linejoin='round'>{''.join(traces)}</g>
<g fill='#0A0F1C' stroke='#5FD6FF' stroke-width='1.2'>{''.join(vias)}</g>
<g class='pins' stroke='#9FB4D8' stroke-width='3' stroke-linecap='round'><path d='{''.join(pins)}'/></g>
<g class='die'>
 <rect x='{C - half}' y='{C - half}' width='{2 * half}' height='{2 * half}' rx='10' fill='url(#bfd)' stroke='url(#bfg)' stroke-width='1.6'/>
 <g stroke='#2A3A5E' stroke-width='.6' opacity='.55'>{grid}</g>
 <rect x='{C - half + 5}' y='{C - half + 5}' width='{2 * half - 10}' height='{2 * half - 10}' rx='6' fill='none' stroke='#2B3C63' stroke-width='.8'/>
 <circle cx='{C - half + 13}' cy='{C - half + 13}' r='2.6' fill='#5FD6FF' opacity='.8'/>
 <text x='200' y='226' text-anchor='middle' font-size='78' font-weight='300' fill='url(#bfg)' filter='url(#bfgl)'
   font-family='"Times New Roman",Georgia,serif' font-style='italic'>σ</text>
</g>
</svg>"""


_CSS = """
<style>
.st-key-bfsplash, [data-testid="stElementContainer"]:has(#bfsp){position:absolute!important;height:0!important;margin:0!important;padding:0!important;overflow:visible}
#bfsp{position:fixed;inset:0;z-index:2147483000;pointer-events:none;display:flex;flex-direction:column;align-items:center;justify-content:center;
  background:radial-gradient(1200px 700px at 50% 42%,#0E1A33 0%,#070B15 55%,#04060C 100%);
  animation:bfOut .55s cubic-bezier(.4,0,.2,1) 2.85s forwards;font-family:Pretendard,-apple-system,'Segoe UI',sans-serif}
#bfsp::before{content:'';position:absolute;inset:0;opacity:.35;
  background-image:linear-gradient(rgba(80,130,255,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(80,130,255,.07) 1px,transparent 1px);
  background-size:28px 28px;mask-image:radial-gradient(circle at 50% 42%,#000 0,transparent 70%);-webkit-mask-image:radial-gradient(circle at 50% 42%,#000 0,transparent 70%)}
#bfsp::after{content:'';position:absolute;left:0;right:0;height:120px;top:-120px;
  background:linear-gradient(180deg,transparent,rgba(0,224,192,.08),transparent);animation:bfScan 2.2s ease-in-out .3s 1}
#bfsp .chip{width:min(80vw,340px);height:auto;position:relative;background:none!important;padding:0!important;border:0!important;border-radius:0!important;filter:drop-shadow(0 0 28px rgba(41,98,255,.25))}
#bfsp .wafer{fill:none;stroke:#1B2A4A;stroke-width:1;transform-origin:200px 200px;animation:bfSpin 9s linear infinite,bfFade .8s ease-out both}
#bfsp .tr{stroke-dasharray:200;stroke-dashoffset:200;opacity:.85;animation:bfDraw .9s cubic-bezier(.6,0,.2,1) forwards}
#bfsp .pl{stroke:#E8FFFF;stroke-width:2;stroke-dasharray:10 400;stroke-dashoffset:10;opacity:0;filter:drop-shadow(0 0 3px #00E0C0);
  animation:bfPulse 1.3s ease-in forwards}
#bfsp .via{opacity:0;transform-box:fill-box;transform-origin:center;animation:bfPop .35s ease-out forwards}
#bfsp .pins{opacity:0;animation:bfFade .4s ease-out .15s forwards}
#bfsp .die{transform-box:fill-box;transform-origin:center;animation:bfDie .7s cubic-bezier(.2,.9,.3,1.2) both}
#bfsp .wm{margin-top:18px;font-size:clamp(30px,8vw,46px);font-weight:800;color:#F2F5FA;letter-spacing:-.02em;position:relative;
  animation:bfWm .9s cubic-bezier(.2,.8,.2,1) .7s both}
#bfsp .wm b{font-weight:800;background:linear-gradient(90deg,#3D7BFF,#00E0C0);-webkit-background-clip:text;background-clip:text;color:transparent}
#bfsp .tg{margin-top:8px;font-size:12px;letter-spacing:.38em;color:#7E8BA8;font-weight:600;text-transform:uppercase;animation:bfFade .8s ease-out 1.1s both}
#bfsp .ko{margin-top:6px;font-size:14px;color:#AEB7CB;font-weight:500;animation:bfFade .8s ease-out 1.25s both}
#bfsp .ft{position:absolute;left:0;right:0;bottom:calc(34px + env(safe-area-inset-bottom));padding:0 9vw;color:#8A93A8;font-size:12px;animation:bfFade .5s ease-out .4s both}
#bfsp .ft .row{display:flex;justify-content:space-between;margin-bottom:8px}
#bfsp .ft .bar{height:2px;background:#1A2236;border-radius:2px;overflow:hidden}
#bfsp .ft .bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,#3D7BFF,#00E0C0);box-shadow:0 0 10px #00E0C0;animation:bfLoad 2.5s cubic-bezier(.5,0,.2,1) .3s forwards}
@property --bfp{syntax:'<integer>';inherits:false;initial-value:0}
#bfsp .pct{--bfp:0;counter-reset:bfp var(--bfp);animation:bfCnt 2.5s cubic-bezier(.5,0,.2,1) .3s forwards;font-variant-numeric:tabular-nums}
#bfsp .pct::after{content:counter(bfp) '%'}
@keyframes bfCnt{to{--bfp:100}}
@keyframes bfLoad{to{width:100%}}
@keyframes bfDraw{to{stroke-dashoffset:0}}
@keyframes bfPulse{0%{opacity:0;stroke-dashoffset:10}10%{opacity:1}100%{opacity:0;stroke-dashoffset:-190}}
@keyframes bfPop{0%{opacity:0;transform:scale(.2)}70%{opacity:1;transform:scale(1.5)}100%{opacity:1;transform:scale(1)}}
@keyframes bfDie{0%{opacity:0;transform:scale(.6)}100%{opacity:1;transform:scale(1)}}
@keyframes bfWm{0%{opacity:0;letter-spacing:.4em;filter:blur(8px)}100%{opacity:1;letter-spacing:-.02em;filter:blur(0)}}
@keyframes bfFade{from{opacity:0}to{opacity:1}}
@keyframes bfSpin{to{transform:rotate(360deg)}}
@keyframes bfScan{0%{top:-120px}100%{top:100%}}
@keyframes bfOut{0%{opacity:1;transform:none}100%{opacity:0;transform:scale(1.04);visibility:hidden}}
@media (prefers-reduced-motion:reduce){#bfsp{animation-delay:.6s}#bfsp *{animation-duration:.01s!important;animation-delay:0s!important}}
</style>
"""


def show():
    """맨 처음 그리는 요소로 부른다. 접속하고 처음 5초 동안만 시작 화면을 넣고, 그 뒤로는 같은 자리에 빈 칸만 둔다
    (같은 종류 요소라 다른 화면 요소는 그대로 · 메뉴를 옮길 때 시작 화면이 다시 재생되던 문제 방지)."""
    import time
    t0 = st.session_state.setdefault("_splash_t0", time.time())
    back = "state" in st.query_params and ("code" in st.query_params or "error" in st.query_params)   # 카카오 로그인에서 돌아옴
    if back:
        st.session_state["_splash_t0"] = 0.0
    if back or time.time() - t0 > 5:
        st.markdown("<div id='bfsp-done' style='display:none'></div>", unsafe_allow_html=True)
        return
    st.markdown(_CSS + f"""<div id="bfsp" aria-hidden="true">{_chip_svg()}
<div class="wm">Lucid<b>-sigma</b></div>
<div class="tg">Market Intelligence</div>
<div class="ko">바닥에서 사고 · 추세 끝에서 판다</div>
<div class="ft"><div class="row"><span>실행 준비 중입니다</span><span class="pct"></span></div><div class="bar"><i></i></div></div>
</div>""", unsafe_allow_html=True)


def static_html() -> tuple[str, str]:
    """앱(설치형) 바깥 틀(docs/index.html)에 넣는 같은 시작 화면 — (CSS, HTML).
    사이트가 준비될 때까지 그대로 떠 있고(저절로 사라지지 않음), 진행 막대는 90% 근처에서 천천히 기다린다."""
    css = (_CSS.replace("<style>", "").replace("</style>", "")
           .replace(".st-key-bfsplash, [data-testid=\"stElementContainer\"]:has(#bfsp){position:absolute!important;height:0!important;margin:0!important;padding:0!important;overflow:visible}\n", "")
           .replace("animation:bfOut .55s cubic-bezier(.4,0,.2,1) 2.85s forwards;", "transition:opacity .45s ease, transform .45s ease;")
           .replace("animation:bfLoad 2.5s cubic-bezier(.5,0,.2,1) .3s forwards", "animation:bfLoad2 14s cubic-bezier(.1,.6,.2,1) .3s forwards")
           .replace("animation:bfCnt 2.5s cubic-bezier(.5,0,.2,1) .3s forwards", "animation:bfCnt2 14s cubic-bezier(.1,.6,.2,1) .3s forwards")
           .replace("@keyframes bfLoad{to{width:100%}}", "@keyframes bfLoad{to{width:100%}}\n@keyframes bfLoad2{to{width:94%}}\n@keyframes bfCnt2{to{--bfp:94}}")
           .replace("pointer-events:none;", "")
           + "#bfsp.done{opacity:0;transform:scale(1.03);pointer-events:none}\n"
           + "#bfsp.done .ft .bar i{width:100%!important;animation:none}\n")
    html = f"""<div id="bfsp" aria-hidden="true">{_chip_svg()}
<div class="wm">Lucid<b>-sigma</b></div>
<div class="tg">Market Intelligence</div>
<div class="ko">바닥에서 사고 · 추세 끝에서 판다</div>
<div class="ft"><div class="row"><span id="bfspMsg">실행 준비 중입니다</span><span class="pct"></span></div><div class="bar"><i></i></div></div>
</div>"""
    return css, html

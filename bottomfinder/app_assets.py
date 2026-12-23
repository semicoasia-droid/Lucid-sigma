"""app.py 에서 쓰는 큰 글자 덩어리 — 화면 꾸밈(CSS) · 브라우저 스크립트(JS) · 로고 이미지.

코드(파이썬 로직)와 섞여 있으면 app.py 가 너무 길어져 고치기 어려워서 따로 모았다 (2026-12-12).
여기 있는 것은 모두 그냥 글자이고, 파이썬 변수를 끼워 넣지 않는다.
"""

APP_CSS = """
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable.min.css">
<style>
html, body, [class*="css"], .stMarkdown, .stText, input, textarea, button, select { font-family: "Pretendard Variable", Pretendard, -apple-system, sans-serif !important; }
.block-container {padding-top: 3.4rem; max-width: 1600px;}
[data-testid="stSidebar"] {background: linear-gradient(180deg,#121621 0%,#0E1117 100%); border-right: 1px solid #1E2230;}
[data-testid="stHeader"] {background: rgba(14,17,23,.6); backdrop-filter: blur(6px);}
h1, h2, h3 {letter-spacing: -0.02em;}
.big-score {font-size: 60px; font-weight: 800; line-height: 1; letter-spacing: -0.03em;}
.grade {font-size: 20px; font-weight: 700;}
.card {background: linear-gradient(160deg,#171B26 0%,#131722 100%); border: 1px solid #23283A; border-radius: 14px; padding: 12px 16px;
       min-width: 0; margin-bottom: 8px; box-shadow: 0 2px 10px rgba(0,0,0,.25);}
.card h4 {margin: 0 0 4px 0; font-size: 13px; color: #8B90A0; white-space: nowrap; padding: 0; font-weight: 600;}
.card .v {font-size: 30px; font-weight: 800;}
.small {font-size: 12px; color: #8B90A0;}
.action {font-size: 18px; font-weight: 800; padding: 10px 14px; border-radius: 12px; border: 1.5px solid; background: rgba(255,255,255,.02);}
.badge {display:inline-block; padding: 3px 10px; border-radius: 999px; font-weight: 700; font-size: 12px; border: 1px solid;}
.hero {background: radial-gradient(1200px 200px at 0% 0%, rgba(41,98,255,.18), transparent), #131722; border: 1px solid #23283A;
       border-radius: 16px; padding: 18px 22px; margin-bottom: 14px;}
.sym {font-size: 30px; font-weight: 800; letter-spacing: -0.02em;}
.live-dot {display:inline-block; width:8px; height:8px; border-radius:50%; background:#00E676; margin-right:6px; vertical-align: 1px;
            box-shadow: 0 0 0 0 rgba(0,230,118,.7); animation: pulse 1.6s infinite;}
@keyframes pulse {0% {box-shadow: 0 0 0 0 rgba(0,230,118,.6);} 70% {box-shadow: 0 0 0 8px rgba(0,230,118,0);} 100% {box-shadow: 0 0 0 0 rgba(0,230,118,0);}}
.chip {display:inline-block; padding: 2px 8px; border-radius: 6px; background:#1E2230; color:#9AA0B4; font-size: 11px; font-weight:700; margin-left:6px;}
.bcard {background:#131722; border:1px solid #23283A; border-radius:14px; padding:14px 16px; margin-bottom:12px; transition: border-color .15s;}
.bcard:hover {border-color:#2962FF;}
.bcard .t {font-size:18px; font-weight:800;} .bcard .n {font-size:12px; color:#8B90A0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.bcard .s {font-size:34px; font-weight:800; line-height:1.1;}
.bar {height:6px; border-radius:3px; background:#1E2230; overflow:hidden; margin-top:6px;} .bar > div {height:100%;}
div[data-testid="stMetric"] {background:#131722; border:1px solid #23283A; border-radius:12px; padding:8px 12px;}
.stTabs [data-baseweb="tab-list"] {gap: 2px; scrollbar-width: none; cursor: grab;}
.stTabs [data-baseweb="tab-list"]::-webkit-scrollbar {display: none;}
.stTabs [data-testid="stTab"]:last-child {margin-right:36px;}   /* 탭 줄 오른쪽 화살표가 마지막 탭 글자를 가리지 않게 */
/* 버튼 줄(시장·기준 선택 등)이 화면보다 넓으면 줄바꿈 대신 가로 스크롤 + 마우스 드래그 */
[data-testid="stButtonGroup"] {max-width: 100%; min-width: 0;}
[data-testid="stButtonGroup"] [role="radiogroup"] {flex-wrap: nowrap !important; overflow-x: auto; max-width: 100%;
    scrollbar-width: none; cursor: grab; -webkit-mask-image: linear-gradient(90deg, #000 92%, transparent);}
[data-testid="stButtonGroup"] [role="radiogroup"]::-webkit-scrollbar {display: none;}
[data-testid="stButtonGroup"] [role="radiogroup"] > button {flex: 0 0 auto; white-space: nowrap;}
.dragging, .dragging * {cursor: grabbing !important; user-select: none !important;}
.stTabs [data-baseweb="tab"] {background:#131722; border-radius:8px 8px 0 0; padding: 6px 14px;}
/* ---- 전체 공통 다듬기 (2026-12-21) ---- */
/* 한글은 단어 중간에서 끊지 않음 · 너무 긴 숫자/영문만 넘칠 때 끊음 (anywhere 는 좁은 칸을 한 글자 폭까지 줄여 버려서 쓰지 않음) */
[data-testid="stMarkdownContainer"], [data-testid="stCaption"], [data-testid="stCaptionContainer"], [data-testid="stExpander"] summary,
.stButton button p, [data-testid="stAlert"], [data-testid="stMetricLabel"] {word-break: keep-all; overflow-wrap: break-word;}
:is([data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"], [data-testid="stAlert"], [data-testid="stExpander"] summary, .stButton button)
  :is(p, li, span, div, b, strong, em, a, td, th, label, small) {word-break: keep-all !important; overflow-wrap: break-word;}
/* 카드 · 접는 칸 · 알림 · 숫자 칸: 같은 모서리 · 테두리 · 간격 */
.card {margin-bottom: 12px;}
[data-testid="stExpander"] details {border: 1px solid #23283A !important; border-radius: 12px !important; background: #121620;}
[data-testid="stExpander"] summary {padding-top: .55rem; padding-bottom: .55rem;}
[data-testid="stExpander"] summary:hover {color: #F2F4F8;}
[data-testid="stAlert"] > div {border-radius: 12px;}
div[data-testid="stMetric"] {border-radius: 12px; padding: 10px 14px;}
[data-testid="stMetricValue"] {font-variant-numeric: tabular-nums; letter-spacing: -0.01em;}
[data-testid="stDataFrame"], [data-testid="stTable"] {border-radius: 12px; overflow: hidden;}
.stButton button, [data-testid="stDownloadButton"] button, [data-testid="stLinkButton"] a {border-radius: 10px;}
.stButton button p {line-height: 1.35;}
/* 표(st.table · 마크다운 표)가 화면보다 넓으면 표 안에서만 옆으로 밀기 */
[data-testid="stMarkdownContainer"] table {display: block; max-width: 100%; overflow-x: auto;}
[data-testid="stTable"] {overflow-x: auto;}
</style>
"""

SIDEBAR_CSS = """
<style>
[data-testid="stSidebar"] {background: linear-gradient(180deg,#10141E 0%,#0B0E14 100%) !important; border-right: 1px solid #1B2030;}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-top: 1.2rem;}
[data-testid="stSidebar"] hr {margin: 10px 0; border-color: #1B2030;}
.sb-brand, a.sb-brand {display:flex !important; flex-direction:row; align-items:center; gap:12px; padding: 2px 2px 14px 2px;
  text-decoration:none !important; color:inherit !important; cursor:pointer;}
a.sb-brand:hover .tt {opacity:.85;} a.sb-brand img {flex:none;} a.sb-brand > div {display:block;}
a.sb-brand .tt, a.sb-brand .tt * {text-decoration:none !important;} a.sb-brand .st {color:#7C8296 !important;}
.sb-brand .tt {font-size: 20px; font-weight: 800; letter-spacing: -0.02em; color:#E8EAF0; line-height:1.1;}
.sb-brand .pro {font-size: 10px; font-weight: 800; padding: 2px 6px; border-radius: 5px; margin-left: 6px; vertical-align: 3px;
                background: linear-gradient(90deg,#2962FF,#00C2A8); color:#fff; letter-spacing: .06em;}
.sb-brand .st {font-size: 12px; color:#7C8296; margin-top: 3px;}
.sb-sec {font-size: 11.5px; font-weight: 800; letter-spacing: .08em; color:#5D6378; margin: 18px 12px 8px 12px; text-transform: uppercase;}
/* 내비게이션 */
[data-testid="stSidebar"] [data-testid="stRadioGroup"] {gap: 3px; width: 100%;}
[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]),
[data-testid="stSidebar"] [data-testid="stRadio"], [data-testid="stSidebar"] [data-testid="stRadio"] > div {width: 100% !important;}
[data-testid="stSidebar"] [data-testid="stRadioGroup"] > div {width: 100%; display: flex;}
[data-testid="stSidebarHeader"] {height: 2.2rem; padding-top: .6rem;}
[data-testid="stSidebar"] [data-testid="stRadioOption"] {margin: 0; padding: 9px 12px; border-radius: 10px; width: 100%; flex: 1 1 auto;
     border: 1px solid transparent; transition: background .12s, border-color .12s; cursor: pointer;}
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child {display: none !important;}
[data-testid="stSidebar"] [data-testid="stRadioOption"] p {font-size: 15px; font-weight: 500; color: #8E94A6; margin: 0; letter-spacing: -0.01em; transition: color .15s;}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover p {color: #D6DAE4;}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:not([data-selected="true"]):focus-within {background: transparent;}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] {background: rgba(91,156,255,.12); border-color: rgba(91,156,255,.28);
     box-shadow: inset 3px 0 0 #5B9CFF;}   /* 지금 보고 있는 화면 = 파란 띠 하나로만 표시 */
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p {color: #FFFFFF; font-weight: 800;}
[data-testid="stSidebar"] [data-testid="stRadio"] [data-testid="stWidgetLabel"] {display:none;}
.st-key-sbnav {gap: 2px !important;}
/* 메뉴 항목: 크게 누르기 · 아이콘 칸 정렬 · 마우스 올리면 옅게 강조 · 지금 화면은 파란 띠 + 파란 아이콘 */
.st-key-sbnav button {min-height: 44px !important; padding: 10px 12px !important;
     transition: background .16s ease, border-color .16s ease, color .16s ease, transform .08s ease !important;}
.st-key-sbnav button [data-testid="stIconMaterial"] {font-size: 20px !important; width: 22px; flex: none; margin-right: 8px; color: #6A7186; transition: color .16s ease;}
@media (hover: hover) {.st-key-sbnav button:hover {background: rgba(255,255,255,.045) !important; border-color: rgba(255,255,255,.05) !important;}
  .st-key-sbnav button:hover [data-testid="stIconMaterial"] {color: #C9CEDB;}
  .st-key-sbnav button[data-testid="stBaseButton-primary"]:hover {background: rgba(91,156,255,.16) !important;}}
.st-key-sbnav button:active {transform: scale(.985);}
.st-key-sbnav button:focus-visible {outline: 2px solid rgba(91,156,255,.6) !important; outline-offset: 1px;}
.st-key-sbnav button[data-testid="stBaseButton-primary"] [data-testid="stIconMaterial"] {color: #5B9CFF;}
.st-key-sbnav button {justify-content: flex-start !important; padding: 9px 12px !important; min-height: 0 !important; border-radius: 10px !important;
     background: transparent !important; border: 1px solid transparent !important; box-shadow: none !important; transition: background .12s, border-color .12s;}
.st-key-sbnav button > div {justify-content: flex-start !important;}
.st-key-sbnav button p {font-size: 15px !important; font-weight: 500 !important; color: #8E94A6 !important; margin: 0; letter-spacing: -0.01em;}
.st-key-sbnav button:hover p {color: #D6DAE4 !important;}
.st-key-sbnav button[data-testid="stBaseButton-primary"] {background: rgba(91,156,255,.12) !important; border-color: rgba(91,156,255,.28) !important;
     box-shadow: inset 3px 0 0 #5B9CFF !important;}
.st-key-sbnav button[data-testid="stBaseButton-primary"] p {color: #FFFFFF !important; font-weight: 800 !important;}
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-testid="stWidgetLabel"] p {font-size: 12px; color:#8C92A6;}
/* 카드 */
.sb-card {background:#121722; border:1px solid #1E2433; border-radius: 12px; padding: 10px 12px; margin-bottom: 8px;}
.sb-q {display:grid; grid-template-columns: minmax(0,1fr) auto 58px; column-gap:8px; align-items:center; padding: 4px 0; font-size: 13px; border-bottom: 1px dashed #1B2030;}
.sb-q:last-child {border-bottom: none;}
.sb-q .n {color:#8C92A6; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;} .sb-q .v {color:#D9DCE5; font-weight:700; text-align:right; font-variant-numeric: tabular-nums;}
.sb-q .c {font-weight:700; font-size: 12px; min-width: 52px; text-align:right; font-variant-numeric: tabular-nums;}
.sb-reg {display:flex; align-items:center; gap:8px; font-weight:800; font-size: 14px;}
.sb-dot {width:9px; height:9px; border-radius:50%; box-shadow: 0 0 10px currentColor;}
.sb-fg {margin: 6px 0 2px 0;} .sb-fg .l {display:flex; justify-content:space-between; font-size: 12px; color:#8C92A6; font-weight:600;}
.sb-track {height:6px; background:#1B2030; border-radius: 3px; margin-top: 4px; position: relative;}
.sb-track > div {height:100%; border-radius:3px;}
.sb-fg .l i {font-style:normal; color:#5C6378; font-weight:500; font-size:11px;}
.sb-fgp {display:flex; justify-content:space-between; font-size:11px; color:#5C6378; margin-top:3px;}
.sb-fgn {font-size:11px; color:#7C8296; line-height:1.5; margin-top:8px;}
@media (max-width: 640px) {section[data-testid="stSidebar"] {width: min(88vw, 360px) !important; min-width: min(88vw, 360px) !important;}
  section[data-testid="stSidebar"][data-collapsed="true"] {transform: translateX(-100%) !important; box-shadow: none !important;}
  [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-bottom: 96px !important;}}
.sb-w {display:flex; height: 8px; border-radius: 4px; overflow: hidden; margin: 4px 0 2px 0;}
.sb-wl {font-size: 12px; color:#8C92A6; font-weight: 700; margin-top: 7px;}
.sb-leg {display:flex; flex-wrap: wrap; gap: 5px; font-size: 11px; font-weight: 700; color:#C6CAD6;}
.sb-leg span {padding: 2px 7px; border-radius: 6px; background:#161B27; border: 1px solid #23293A;}
.sb-leg i {display:inline-block; width:7px; height:7px; border-radius:50%; margin-right:5px; vertical-align: 1px;}
.sb-foot {font-size: 11px; color:#555B6E; line-height: 1.5; margin-top: 14px;}
[data-testid="stAppDeployButton"] {display:none !important;}
</style>"""

MOBILE_CSS = """<style>
/* 실시간 갱신 때 깜빡임 없애기: 다시 계산하는 동안 이전 화면을 흐리게 만드는 효과를 끄고, 오른쪽 위 실행 표시도 숨김 */
[data-stale="true"], .stale-element, [data-testid="stElementContainer"][data-stale="true"] {opacity: 1 !important; transition: none !important;}
[data-testid="stStatusWidget"] {visibility: hidden !important;}
[data-testid="stAppViewBlockContainer"] * {transition-property: none;}
/* 위쪽 머리줄(>> 메뉴 · ⋮)은 숨기고 그 공간을 화면으로 씀 — 메뉴는 '☰ 전체메뉴' 버튼으로 */
[data-testid="stHeader"] {display: none !important;}
.block-container {padding-top: 1.4rem !important;}
#bf-all {position: fixed; left: 12px; bottom: 14px; z-index: 999991; display: none; align-items: center; gap: 7px; cursor: pointer;
    background: #1E2333; border: 1px solid #2E3548; border-radius: 12px; padding: 9px 14px; color: #E6E8EE; font-weight: 700; font-size: 14px;
    font-family: Pretendard, -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif; box-shadow: 0 4px 16px rgba(0,0,0,.35);
    -webkit-tap-highlight-color: transparent; user-select: none;}
#bf-all {transition: background .16s ease, border-color .16s ease, transform .08s ease;}
@media (hover: hover) {#bf-all:hover {background: #262C3F; border-color: #3B4560;}}
#bf-all:active {transform: scale(.97);}
#bf-all .ic {font-size: 16px; line-height: 1;}
body:has([data-testid="stSidebar"][data-collapsed="true"]) #bf-all {display: inline-flex;}
/* 차트가 화면 가득일 때(넓은 화면): 떠 있는 ☰ 대신 차트 아래 막대 맨 앞 칸의 ☰ 를 씀 · 전체메뉴는 차트 위로 열림 */
@media (min-width: 769px) {body:has(iframe[style*="999989"]) #bf-all {display: none !important;}
  body:has(iframe[style*="999989"]) section[data-testid="stSidebar"] {z-index: 999995 !important;}}
/* 휴대폰 (폭 768px 이하) */
.st-key-mnav {display: none !important;}
.st-key-subnav {margin: -4px 0 6px;}
.st-key-subnav {flex-wrap: nowrap !important; overflow-x: auto; scrollbar-width: none;}
.st-key-subnav::-webkit-scrollbar {display: none;}
.hs-more {-webkit-mask-image: linear-gradient(to right, #000 calc(100% - 44px), transparent); mask-image: linear-gradient(to right, #000 calc(100% - 44px), transparent);}
.st-key-subnav button {white-space: nowrap; padding: 4px 13px !important; min-height: 32px !important; border-radius: 8px !important;}
.st-key-subnav button p {white-space: nowrap; font-size: 14px !important;}
.st-key-subnav [data-testid="stElementContainer"] {width: auto !important; flex: none !important;}
@media (max-width: 768px) {
  .block-container {padding: .9rem .7rem 5.5rem .7rem !important;}
  #bf-all {display: inline-flex !important; bottom: calc(6px + env(safe-area-inset-bottom)); left: 6px; padding: 8px 11px; font-size: 14px; border-radius: 10px;
      background: #2962FF; border-color: #2962FF; color: #fff;}
  /* 아래 막대: 맨 앞 칸 = ☰ 전체메뉴(고정) | 얇은 구분선 | 옆으로 밀리는 메뉴 — 차트 화면 아래 막대와 같은 모양 */
  .st-key-mnav {left: 110px !important; right: 0 !important; width: auto !important; max-width: calc(100vw - 110px) !important; padding-left: 4px !important; border-left: 1px solid #23283A !important;}
  body:has(.st-key-mnav)::after {content: ''; position: fixed; left: 0; bottom: 0; width: 110px; height: calc(49px + env(safe-area-inset-bottom));
      background: rgba(11,14,22,.97); border-top: 1px solid rgba(255,255,255,.06); z-index: 999990; pointer-events: none;}
  body:has([data-testid="stSidebar"][data-collapsed="false"])::after {display: none;}
  body:has([data-testid="stSidebar"][data-collapsed="false"]) #bf-all {display: none !important;}
  .big-score {font-size: 44px;} .sym {font-size: 22px;} .hero {padding: 12px 14px; border-radius: 12px;}
  .hero span[style*="float:right"] {float: none !important; display: block; text-align: left !important; margin-top: 6px;}
  .card .v {font-size: 22px !important;} .card {padding: 10px 12px;}
  h2 {font-size: 1.35rem !important;}
  [data-testid="stHorizontalBlock"] {gap: .9rem !important;}
  .big-score {line-height: 1.1; margin-bottom: 2px;} [data-testid="stColumn"] .small {line-height: 1.45;}
  .st-key-mnav {display: flex !important; position: fixed; left: 0; right: 0; bottom: 0; z-index: 999990;
      background: rgba(11,14,22,.97); backdrop-filter: blur(10px); border-top: 1px solid rgba(255,255,255,.06);
      padding: 2px 6px calc(2px + env(safe-area-inset-bottom)) 6px;}
  .st-key-mnav {flex-wrap: nowrap !important; overflow-x: auto; gap: 0 !important; scrollbar-width: none; -webkit-overflow-scrolling: touch;}
  .st-key-mnav::-webkit-scrollbar {display: none;}
  .st-key-mnav [data-testid="stElementContainer"] {flex: 1 0 auto !important; width: auto !important;}
  .st-key-mnav button {width: 100%; background: transparent !important; border: 0 !important; box-shadow: none !important;
      padding: 12px 4px 11px !important; min-height: 0 !important; height: auto !important; border-radius: 0 !important;}
  .st-key-mnav button p {font-family: Pretendard, "Pretendard Variable", -apple-system, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif !important;
      font-size: 14.5px !important; font-weight: 500 !important; color: #7D8496 !important; letter-spacing: -0.025em; white-space: nowrap; margin: 0 !important;
      -webkit-font-smoothing: antialiased;}
  .st-key-mnav button[data-testid="stBaseButton-primary"] p {color: #FFFFFF !important; font-weight: 700 !important;}
}
</style>"""

CHART_KEY_HTML = """<details class='ck-box'><summary>차트 표시 설명 — <b style='color:#00E676'>▲바닥</b> · <b style='color:#FF5252'>▼고점</b> · <b style='color:#FFD54F'>실적</b> · <b style='color:#26A69A'>배당락</b> · <b style='color:#CE93D8'>분할</b> 은 뭔가요?</summary>
<div class='ck-row'><span class='ck-ic' style='color:#00E676'>▲ 바닥 72</span><div><b>바닥 신호</b> (초록 화살표 · 봉 아래) — 그 날 <b>바닥 점수가 60점 이상</b>이고, 반등을 알리는 봉
(망치형 · 상승 장악형 · RSI가 다시 오름 · 볼린저 밴드 아래에서 복귀)이 함께 나온 날이에요. 숫자는 그 날의 바닥 점수(0~100).
한 번 뜨면 점수가 40점 아래로 내려갔다 다시 올라오기 전까지는 다시 뜨지 않아요. <span class='ck-m'>= 많이 떨어진 뒤 반등을 시작하는 자리</span></div></div>
<div class='ck-row'><span class='ck-ic' style='color:#FF5252'>▼ 고점 68</span><div><b>고점 신호</b> (빨간 화살표 · 봉 위) — <b>고점 점수가 60점 이상</b>이고, 꺾임을 알리는 봉
(유성형 · 하락 장악형 · RSI가 꺾임 · 볼린저 밴드 위에서 되돌아옴)이 함께 나온 날이에요. 숫자는 그 날의 고점 점수.
<span class='ck-m'>= 많이 오른 뒤 힘이 빠지는 자리 · 보유 중이면 일부 팔기를 생각해 볼 때</span></div></div>
<div class='ck-row'><span class='ck-ic'><b style='color:#FFD54F'>● 실적</b></span><div><b>실적 발표일</b> — 회사가 분기 실적을 발표한 (또는 발표 예정인) 날. 이 날 전후로 주가가 크게 움직이기 쉬워요.</div></div>
<div class='ck-row'><span class='ck-ic'><b style='color:#26A69A'>● 배당락</b></span><div><b>배당락일</b> — 배당이 <b>들어오는 날이 아니라</b>, 이번 배당을 받을 사람이 정해지는 <b>마감선</b>이에요. 이 날 <b>전날까지</b> 갖고 있던 사람만 배당을 받고, 이 날부터 산 사람은 못 받아요. 그래서 이 날은 배당만큼 주가가 내려 시작하는 게 보통이에요. 실제 배당금은 보통 몇 주~한두 달 뒤에 계좌로 들어와요.</div></div>
<div class='ck-row'><span class='ck-ic'><b style='color:#CE93D8'>● 분할</b></span><div><b>주식 분할(또는 병합)일</b> — 주식 수와 가격 단위가 바뀐 날. 차트는 분할을 반영해 이어 그려져요.</div></div>
<div class='ck-row'><span class='ck-ic' style='color:#8B90A0'>버튼</span><div>차트 위 <b>신호</b> 버튼 = ▲바닥 ▼고점 화살표 켜고 끄기 · <b>이벤트</b> 버튼 = 실적·배당락·분할 점 켜고 끄기 ·
⛶ 전체보기 = 그리기 도구 · 지표 추가 (켠 지표·그림은 저장돼요)</div></div>
<div class='ck-row'><span class='ck-ic' style='color:#8B90A0'>주의</span><div>신호는 과거 데이터로 계산한 참고 표시예요. 신호가 뜬 뒤에도 더 내려가거나 더 오를 수 있어요.</div></div>
</details>
<style>.ck-box{margin:-4px 0 6px;background:#131722;border:1px solid #23283A;border-radius:12px;padding:0 12px;font-size:13px;color:#C9CED9}
.ck-box summary{cursor:pointer;padding:9px 0;color:#AEB4C6;font-size:13px;list-style:none}.ck-box summary::-webkit-details-marker{display:none}
.ck-box summary::before{content:'ⓘ ';color:#64B5F6}.ck-box[open] summary{border-bottom:1px solid #23283A;margin-bottom:6px}
.ck-row{display:flex;gap:10px;padding:6px 0;line-height:1.6}.ck-ic{flex:none;width:66px;font-weight:800;font-size:13px;padding-top:1px}
.ck-m{display:block;color:#8B90A0;font-size:12px}</style>"""

ANX_CSS = """<style>
.anx-h{font-size:22px;font-weight:800;color:#F2F4F8;letter-spacing:-.02em;margin:6px 2px 2px}
.anx-sub{font-size:13px;color:#7C8296;margin:0 2px 14px}
.anx-sec{display:flex;align-items:baseline;justify-content:space-between;font-size:15px;font-weight:800;color:#E6E8EE;margin:20px 2px 8px;letter-spacing:-.01em}
.anx-sec span{font-size:12px;font-weight:600;color:#6C7286}
.anx-chips{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;padding:2px 1px 4px}
.anx-chips::-webkit-scrollbar{display:none}
.anx-chip{flex:none;display:flex;align-items:center;gap:8px;padding:7px 14px 7px 7px;border-radius:999px;background:#151A26;border:1px solid #232A3B;cursor:pointer;
  color:#E6E8EE;font-size:14px;font-weight:700;white-space:nowrap;transition:background .15s,border-color .15s}
.anx-chip:hover{background:#1B2233;border-color:#2F3A55}
.anx-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 18px;background:#121722;border:1px solid #1E2433;border-radius:16px;padding:4px 14px}
.anx-r{display:flex;align-items:center;gap:12px;padding:12px 2px;border-bottom:1px solid #1A2030;cursor:pointer;transition:opacity .15s;-webkit-tap-highlight-color:transparent}
.anx-r:active{opacity:.6}
.anx-list .anx-r:nth-last-child(-n+2){border-bottom:0}
.anx-lg{width:36px;height:36px;flex:none;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;font-size:14px;font-weight:800;
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.08)}
.anx-chip .anx-lg{width:26px;height:26px;font-size:12px}
.anx-nm{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
.anx-nm b{font-size:15px;color:#F2F4F8;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;letter-spacing:-.01em}
.anx-nm small{font-size:12px;color:#6C7286;font-weight:500}
.anx-px{display:flex;flex-direction:column;align-items:flex-end;gap:2px;font-variant-numeric:tabular-nums}
.anx-px b{font-size:15px;color:#F2F4F8;font-weight:700}
.anx-px small{font-size:13px;font-weight:700}
.anx-up{color:#EF5350}.anx-dn{color:#5B9CFF}.anx-fl{color:#8C92A6}
.skel{display:inline-block;border-radius:6px;background:linear-gradient(90deg,#1B2030 25%,#272E42 37%,#1B2030 63%);background-size:400% 100%;animation:skel 1.4s ease infinite}
@keyframes skel{0%{background-position:100% 50%}100%{background-position:0 50%}}
.anx-sc{font-size:13px;font-weight:800;padding:4px 9px;border-radius:999px;background:rgba(0,200,140,.12);color:#2BD9A0}
@media (max-width:768px){ .anx-list{grid-template-columns:1fr;padding:2px 14px} .anx-list .anx-r:nth-last-child(2){border-bottom:1px solid #1A2030}
  .anx-h{font-size:22px} }
</style>"""

DRAG_SCROLL_JS = """<script>
(function () {
  const doc = window.parent.document;
  if (doc.__dragScrollInit) return;   // 한 번만 설치
  doc.__dragScrollInit = true;
  const SEL = '[data-testid="stButtonGroup"] [role="radiogroup"], .stTabs [data-baseweb="tab-list"], .stTabs [role="tablist"], .st-key-subnav';
  let el = null, x0 = 0, s0 = 0, moved = false;
  doc.addEventListener('mousedown', e => {
    const t = e.target.closest(SEL);
    if (!t || t.scrollWidth <= t.clientWidth + 2) return;
    el = t; x0 = e.pageX; s0 = t.scrollLeft; moved = false;
  }, true);
  doc.addEventListener('mousemove', e => {
    if (!el) return;
    const dx = e.pageX - x0;
    if (Math.abs(dx) > 4) { moved = true; el.classList.add('dragging'); }
    if (moved) { el.scrollLeft = s0 - dx; e.preventDefault(); }
  }, true);
  doc.addEventListener('mouseup', () => { if (el) { el.classList.remove('dragging'); setTimeout(() => moved = false, 0); } el = null; }, true);
  // 드래그로 끝난 경우엔 버튼 클릭으로 처리하지 않음
  doc.addEventListener('click', e => { if (moved && e.target.closest(SEL)) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
  // 휠(세로)로도 가로 이동
  doc.addEventListener('wheel', e => {
    const t = e.target.closest(SEL);
    if (!t || t.scrollWidth <= t.clientWidth + 2 || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    t.scrollLeft += e.deltaY; e.preventDefault();
  }, {capture: true, passive: false});
  // 고른 탭·버튼이 화면 밖으로 잘려 보이면 가로로 당겨서 다 보이게 (휴대폰에서 '성과 분…' 처럼 잘리는 것 방지)
  const reveal = () => doc.querySelectorAll(SEL).forEach(t => {
    if (t.scrollWidth <= t.clientWidth + 2 || t.classList.contains('dragging')) return;
    const a = t.querySelector('[aria-selected="true"], [aria-checked="true"], [kind$="Active"]');
    if (!a || t.__rv === a) return;                    // 같은 선택은 한 번만 (사용자가 옆으로 밀어 둔 건 그대로)
    t.__rv = a;
    const r = a.getBoundingClientRect(), p = t.getBoundingClientRect();
    if (r.left < p.left - 1 || r.right > p.right + 1) t.scrollLeft += (r.left < p.left ? r.left - p.left - 24 : r.right - p.right + 24);
  });
  // 가로로 더 있는 줄은 오른쪽 끝을 흐리게 (밀면 더 있다는 표시 · 끝까지 밀면 사라짐)
  const fade = () => doc.querySelectorAll(SEL).forEach(t => {
    const more = t.scrollWidth > t.clientWidth + 4 && t.scrollLeft + t.clientWidth < t.scrollWidth - 4;
    t.classList.toggle('hs-more', more);
    if (!t.__fd) { t.__fd = true; t.addEventListener('scroll', () => t.classList.toggle('hs-more', t.scrollLeft + t.clientWidth < t.scrollWidth - 4), {passive: true}); }
  });
  window.parent.addEventListener('resize', () => setTimeout(fade, 100));
  let rq = 0;
  new MutationObserver(() => { if (!rq) rq = setTimeout(() => { rq = 0; reveal(); fade(); }, 150); })
    .observe(doc.body, {subtree: true, attributes: true, attributeFilter: ['aria-selected', 'aria-checked'], childList: true});
})();
</script>"""

APP_JS = """<script>
(function () {
  if (!document.getElementById('bf-all')) {
    const a = document.createElement('div'); a.id = 'bf-all'; a.setAttribute('role', 'button'); a.title = '전체 메뉴 열기';
    a.innerHTML = '<span class="ic">☰</span><span>전체메뉴</span>';
    a.addEventListener('click', e => { e.stopPropagation();
      const ex = document.querySelector('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button, button[aria-label="Expand sidebar"]');
      if (ex) ex.click(); });
    document.body.appendChild(a);
  }
  // 설치형 앱 틀(docs/index.html) 안에서 열렸으면: 사이트 안 시작 화면은 건너뛰고(틀이 같은 화면을 이미 보여 줌), 첫 화면이 다 그려지면 틀에 알림
  const bfWrapped = window.top !== window && ([...(location.ancestorOrigins || [])].some(o => !/streamlit[.]app|localhost|127[.]0[.]0[.]1/.test(o))
                    || /[?&]embed=true/.test(location.search + (document.referrer || '')));
  if (bfWrapped && !window.__bfReady) { window.__bfReady = true;
    const st = document.createElement('style'); st.textContent = '#bfsp{display:none!important}'; document.head.appendChild(st);
    const t0 = Date.now();
    const iv = setInterval(() => {
      const main = document.querySelector('[data-testid="stMain"]');
      const busy = document.querySelector('[data-testid="stStatusWidget"] [data-testid="stStatusWidgetRunningIcon"], .stSkeleton');
      const ok = main && main.innerText.trim().length > 200 && !busy;
      if (ok || Date.now() - t0 > 40000) { clearInterval(iv); try { window.top.postMessage({bf: 'ready'}, '*'); } catch (e) {} }
    }, 250);
  }
  if (!window.__bfGuard) { window.__bfGuard = true;   // 화면이 통째로 비는 일 막기 (2026-12-24 한 번 확인 · 드묾)
    // ① 브라우저 번역 등이 옮겨 놓은 조각을 화면 엔진(React)이 치우다 멈추지 않게
    const rc = Node.prototype.removeChild, ib = Node.prototype.insertBefore;
    Node.prototype.removeChild = function (c) { if (c && c.parentNode !== this) { if (c.parentNode) rc.call(c.parentNode, c); return c; } return rc.call(this, c); };
    Node.prototype.insertBefore = function (n, r) { return ib.call(this, n, r && r.parentNode !== this ? null : (r || null)); };
    // ② 그래도 비면 스스로 다시 열기 (1분에 한 번까지) · 까닭은 이 기기에만 남김
    let last = '', seen = false, empty = 0;
    window.addEventListener('error', e => { last = String(e.message || '').slice(0, 300); });
    setInterval(() => { const r = document.getElementById('root'); if (!r) return;
      if (r.childElementCount) { seen = true; empty = 0; return; }
      if (!seen || ++empty < 2) return;
      try { const t = +sessionStorage.getItem('bf_blank_t') || 0; if (Date.now() - t < 60000) return;
        sessionStorage.setItem('bf_blank_t', Date.now()); localStorage.setItem('bf_blank_log', new Date().toISOString() + ' ' + last); } catch (e) { return; }
      location.reload(); }, 2000);
  }
  if (!window.__bfSwipe) { window.__bfSwipe = true;   // 전체메뉴: 왼쪽으로 밀면 닫힘
    let sx = null, sy = 0, sb = null;
    document.addEventListener('touchstart', e => { sb = e.target.closest && e.target.closest('[data-testid="stSidebar"]');
      if (!sb || sb.getAttribute('data-collapsed') === 'true') { sx = null; return; }
      sx = e.touches[0].clientX; sy = e.touches[0].clientY; }, {passive: true});
    document.addEventListener('touchmove', e => { if (sx == null || !sb) return; const dx = e.touches[0].clientX - sx, dy = e.touches[0].clientY - sy;
      if (dx < 0 && Math.abs(dx) > Math.abs(dy)) { sb.style.transition = 'none'; sb.style.transform = `translateX(${dx}px)`; } }, {passive: true});
    document.addEventListener('touchend', e => { if (sx == null || !sb) return; const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy;
      sb.style.transition = 'transform .2s ease'; sb.style.transform = '';
      if (dx < -60 && Math.abs(dx) > Math.abs(dy) * 1.2) {
        const c = document.querySelector('[data-testid="stSidebarCollapseButton"] button, button[aria-label="Collapse sidebar"]'); if (c) c.click(); }
      setTimeout(() => { if (sb) sb.style.transition = ''; }, 250); sx = null; }, {passive: true});
  }
  if (!window.__bfSbClose2) { window.__bfSbClose2 = true;   // PC·휴대폰: 전체메뉴에서 메뉴 항목을 고르면 메뉴를 저절로 닫음 (검색칸·토글 등 다른 조작은 그대로)
    document.addEventListener('click', e => {
      const r = e.target.closest && e.target.closest('.st-key-sbnav button, [data-testid="stSidebar"] a[href^="?home"]');
      if (!r) return;
      setTimeout(() => { const sb = document.querySelector('[data-testid="stSidebar"]');
        if (!sb || sb.getAttribute('data-collapsed') === 'true') return;
        const c = document.querySelector('[data-testid="stSidebarCollapseButton"] button, button[aria-label="Collapse sidebar"]'); if (c) c.click(); }, 60); }, true); }
  if (!window.__bfNavClick) { window.__bfNavClick = true;
    document.addEventListener('click', e => { const el = e.target.closest && e.target.closest('[data-bfnav]');
      if (el && typeof window.__bfNav === 'function') { e.preventDefault(); window.__bfNav(el.getAttribute('data-bfnav')); } }); }
  // 긴 설명은 ? 로 접어 두고, 누르면 펼침 (화면이 덜 복잡하게)
  if (!window.__bfQ) { window.__bfQ = true;
    const qs = document.createElement('style');
    qs.textContent = '[data-bfq="c"]{position:relative!important;display:block!important;height:24px!important;min-height:24px!important;max-height:24px!important;width:62px!important;overflow:hidden!important;cursor:pointer;margin:2px 0 8px!important;padding:0!important;border:0!important;background:none!important;font-size:0!important;line-height:0!important}'
      + '[data-bfq="c"] *{visibility:hidden!important}'
      + '[data-bfq="c"]::before{content:"?  설명";white-space:pre;visibility:visible;position:absolute;left:0;top:0;height:22px;padding:0 10px;border-radius:999px;border:1px solid #2A3245;background:#141925;color:#8C92A6;font:700 11.5px/22px Pretendard,sans-serif;box-sizing:border-box}'
      + '[data-bfq="c"]:hover::before{color:#fff;border-color:#5B8CFF}'
      + '[data-bfq="o"]{position:relative!important;cursor:pointer;padding:9px 12px 9px 34px!important;background:#121722!important;border:1px solid #1E2433!important;border-radius:10px!important;margin:2px 0 10px!important}'
      + '[data-bfq="o"]::before{content:"?";position:absolute;left:9px;top:9px;width:18px;height:18px;border-radius:50%;background:#1E2A4A;border:1px solid #5B8CFF;color:#fff;font:800 11px/18px Pretendard,sans-serif;text-align:center}'
      + '[data-bfq="g"],[data-bfqh="1"]:has([data-bfq="g"]){display:none!important}'
      + '[data-bfq="m"]{position:relative!important;cursor:pointer;padding:9px 12px 9px 34px!important;background:#121722!important;border:1px solid #1E2433!important;border-radius:10px!important;margin:2px 0 10px!important}';
    document.head.appendChild(qs);
    // 바로 붙어 있는 설명들은 '? 설명' 하나로 묶는다 (첫째가 대표 · 나머지는 같이 열리고 닫힘)
    const hold = el => el.closest('[data-testid="stElementContainer"]') || el;
    const alone = el => { const h = hold(el); return h !== el && (h.innerText || '').trim() === (el.innerText || '').trim(); };   // 설명만 들어 있는 칸
    const prevFolded = el => { let p = hold(el).previousElementSibling;
      while (p && p.offsetHeight === 0 && !p.querySelector('[data-bfq="g"]')) p = p.previousElementSibling;
      if (!p) return null; const q = p.matches('[data-bfq]') ? p : p.querySelector('[data-bfq]'); return q && q.dataset.bfq !== 's' ? q : null; };
    const fold = () => document.querySelectorAll('[data-testid="stCaptionContainer"], .td-note').forEach(el => {
      if (el.dataset.bfq || el.closest('[data-testid="stSidebar"], .st-key-mnav')) return;
      if ((el.innerText || '').trim().length < 60) { el.dataset.bfq = 's'; return; }
      const pf = alone(el) ? prevFolded(el) : null;
      if (!pf || !alone(pf)) { el.dataset.bfq = 'c'; return; }
      hold(el).dataset.bfqh = '1';
      const lead = pf._lead || pf; el._lead = lead; (lead._grp = lead._grp || []).push(el);
      el.dataset.bfq = lead.dataset.bfq === 'o' ? 'm' : 'g'; });
    let qt = null; new MutationObserver(() => { clearTimeout(qt); qt = setTimeout(fold, 60); }).observe(document.body, {childList: true, subtree: true}); fold();
    document.addEventListener('click', e => { const el = e.target.closest && e.target.closest('[data-bfq="c"], [data-bfq="o"], [data-bfq="m"]'); if (!el || e.target.closest('a, button')) return;
      const lead = el._lead || el, st = lead.dataset.bfq === 'c' ? 'o' : 'c'; lead.dataset.bfq = st;
      (lead._grp || []).forEach(m => { if (m.isConnected) m.dataset.bfq = st === 'o' ? 'm' : 'g'; }); }); }
  // 누르는 즉시 반응: 위쪽 얇은 진행 막대 + 메뉴를 옮기면 맨 위로 · 새 화면 부드럽게 나타나기 (앱처럼 느껴지게)
  if (!window.__bfBar) {
    window.__bfBar = true;
    const css = document.createElement('style');
    css.textContent = '#bf-bar{position:fixed;top:0;left:0;height:3px;width:0;z-index:1000001;pointer-events:none;opacity:0;'
      + 'background:linear-gradient(90deg,#2962FF,#00C2A8);box-shadow:0 0 8px rgba(41,98,255,.7);border-radius:0 2px 2px 0}'
      + '@keyframes bfIn{from{opacity:.35;transform:translateY(8px)}to{opacity:1;transform:none}}'
      + '.bf-in [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :not(.st-key-mnav):not(:has(.st-key-mnav)){animation:bfIn .28s ease-out}'
      + '.bf-nav [data-testid="stMain"] [data-stale="true"]{display:none!important}'
      + '.bf-nav0 [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :not(.st-key-mnav):not(:has(.st-key-mnav)){opacity:0!important}'
      + 'button:active,[role="radio"]:active,label:active{transform:scale(.98)}';
    document.head.appendChild(css);
    const bar = document.createElement('div');
    bar.id = 'bf-bar';
    document.body.appendChild(bar);
    let on = false, seen = false, t0 = 0, nav = false, timer = null, shown = false, showT = null, navT0 = 0;
    // 새 화면이 다 그려졌는지: 이전 화면의 남은 요소(data-stale)가 모두 사라지면 보여 줌 · 다시 그리지 않는 클릭이면 0.7초 · 최대 5초
    let sawStale = false;
    const reveal = () => { const ap = document.querySelector('.stApp'); if (ap) ap.classList.remove('bf-nav', 'bf-nav0'); };
    setInterval(() => { if (!navT0) return; const el = Date.now() - navT0;
      const stale = document.querySelectorAll('[data-testid="stMain"] [data-stale="true"]').length;
      if (stale && !sawStale) { sawStale = true; const ap = document.querySelector('.stApp'); if (ap) ap.classList.remove('bf-nav0'); }   // 새 화면이 그려지기 시작 → 이전 화면 조각만 숨김
      if ((sawStale && !stale && el > 120) || (!sawStale && el > 2500) || (!sawStale && el > 700 && !running()) || el > 30000) { navT0 = 0; sawStale = false; reveal(); } }, 40);
    const SHOW_AFTER = 700;   // 이보다 빨리 끝나는 화면 갱신은 막대를 보여 주지 않는다 (금방 끝나는 클릭마다 깜빡이지 않게)
    const running = () => !!document.querySelector('[data-testid="stStatusWidgetRunningIcon"]');
    const done = () => {
      if (!on) return;
      on = false; clearInterval(timer); clearTimeout(showT);
      if (shown) {
        bar.style.transition = 'width .2s ease, opacity .35s ease .2s';
        bar.style.width = '100%'; bar.style.opacity = '0';
      }
      shown = false;
      if (!navT0) { const app0 = document.querySelector('.stApp'); if (app0) app0.classList.remove('bf-nav', 'bf-nav0'); }
      if (nav) {
        nav = false;
        const m = document.querySelector('[data-testid="stMain"]');
        if (m) m.scrollTo({top: 0}); window.scrollTo(0, 0);

      }
    };
    const start = (isNav) => {
      nav = nav || isNav; t0 = Date.now(); seen = false;
      if (isNav) { const ap = document.querySelector('.stApp'); if (ap) ap.classList.add('bf-nav', 'bf-nav0'); navT0 = Date.now(); sawStale = false;
        const m = document.querySelector('[data-testid="stMain"]'); if (m) m.scrollTo({top: 0}); window.scrollTo(0, 0); }   // 메뉴 이동: 이전 화면이 섞여 깜빡이지 않게 잠깐 숨김
      if (!on) {
        on = true; shown = false;
        clearTimeout(showT);
        showT = setTimeout(() => {               // 오래 걸릴 때만 막대를 보여 준다
          if (!on) return;
          shown = true;
          bar.style.transition = 'none'; bar.style.width = '12%'; bar.style.opacity = '1';
          void bar.offsetWidth;
          bar.style.transition = 'width 6s cubic-bezier(.08,.8,.25,1)'; bar.style.width = '88%';
        }, SHOW_AFTER);
      }
      clearInterval(timer);
      timer = setInterval(() => {
        if (running()) seen = true;
        else if (seen || Date.now() - t0 > (nav ? 600 : 1500)) done();   // 다시 그리기가 끝났거나, 다시 그리지 않는 클릭이면 멈춤
        if (Date.now() - t0 > 60000) done();
      }, 120);
    };
    document.addEventListener('click', e => {
      const t = e.target.closest('button, [role="radio"], label, [role="option"], a[href^="?"]');
      if (!t || t.closest('[role="tablist"], summary, [data-testid="stExpander"] > details > summary, #bf-bar, #bf-all, [data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapsedControl"], button[aria-label="Expand sidebar"], button[aria-label="Collapse sidebar"]')) return;
      if (t.closest('[data-testid="stSidebar"]') && t.closest('label') && !t.closest('[role="radiogroup"]')) return;   // 토글·체크박스 글자
      const more = t.closest('.st-key-mnav button');
      if (more && more.innerText.trim() === '더보기') { const ex = doc.querySelector('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button, button[aria-label="Expand sidebar"]'); if (ex) setTimeout(() => ex.click(), 0); }
      const isNav = !!t.closest('.st-key-sbnav, .st-key-mnav, .st-key-subnav, a[href^="?home"]');
      if (isNav) start(true);   // 같은 메뉴 안의 버튼(차트 주봉·일봉 등)은 위 로딩 막대를 띄우지 않음
    }, true);
  }
  // 금액 입력칸(UI.money_input): 입력하는 동안 천 단위 쉼표를 자동으로 (1000 → 1,000). 칸 이름 끝의 보이지 않는 표시(U+2060)로 찾는다.
  if (!window.__bfMoney) {
    window.__bfMoney = true;
    const fmt = (raw, dec) => {
      let s = raw.replace(/[^0-9.]/g, '');
      const i = s.indexOf('.');
      if (i >= 0) s = s.slice(0, i + 1) + s.slice(i + 1).replace(/\\./g, '');
      let [a, b] = s.split('.');
      a = (a || '').replace(/^0+(?=\\d)/, '').replace(/\\B(?=(\\d{3})+(?!\\d))/g, ',');
      return b !== undefined && dec ? a + '.' + b.slice(0, 8) : a;
    };
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    document.addEventListener('input', e => {
      const el = e.target;
      if (!el || el.tagName !== 'INPUT' || !(el.getAttribute('aria-label') || '').endsWith('\\u2060')) return;
      const old = el.value, pos = el.selectionStart || old.length;
      const digitsBefore = old.slice(0, pos).replace(/[^0-9.]/g, '').length;
      const nv = fmt(old, (el.getAttribute('aria-label') || '').includes('\\u2061'));
      if (nv === old) return;
      setter.call(el, nv);
      el.dispatchEvent(new Event('input', {bubbles: true}));
      let p = 0, k = 0;                               // 커서를 같은 숫자 뒤로
      while (p < nv.length && k < digitsBefore) { if (/[0-9.]/.test(nv[p])) k++; p++; }
      try { el.setSelectionRange(p, p); } catch (x) {}
    }, true);
    document.addEventListener('focusin', e => {       // 휴대폰에서 숫자 키패드
      const el = e.target;
      if (el && el.tagName === 'INPUT' && (el.getAttribute('aria-label') || '').endsWith('\\u2060'))
        el.setAttribute('inputmode', (el.getAttribute('aria-label') || '').includes('\\u2061') ? 'decimal' : 'numeric');
    }, true);
  }
  // Streamlit Cloud 가 앱 바깥에 붙이는 배지(왕관·제작자 사진)와 임베드 하단 바(Built with Streamlit · Fullscreen)를 숨겨 항상 꽉 찬 화면으로
  try {
    const outer = window.parent.parent;
    if (outer && outer !== window.parent && outer.document && !outer.document.__lsClean) {
      const od = outer.document; od.__lsClean = true;
      const st = od.createElement('style');
      st.textContent = 'a[href="https://streamlit.io/cloud"],[class*="_viewerBadge_"],[class*="_profileContainer_"],' +
        'a[href^="https://share.streamlit.io/user/"]{display:none!important}' +
        'iframe[title="streamlitApp"]{position:fixed!important;inset:0!important;width:100%!important;height:100%!important;' +
        'max-height:none!important;border:0!important;z-index:2147483000!important}' +
        'html,body{margin:0;background:#0E1117}';
      od.head.appendChild(st);
      const clean = () => {
        od.querySelectorAll('a[href*="utm_medium=oembed"]').forEach(a => {
          const bar = a.closest('[class*="_container_"]') || a.parentElement && a.parentElement.parentElement;
          if (bar && bar.style.display !== 'none') bar.style.display = 'none';
        });
      };
      clean();
      new MutationObserver(clean).observe(od.body, {childList: true, subtree: true});
    }
  } catch (e) {}
  const doc = window.parent.document, head = doc.head;
  if (!doc.__bfApp) {
    doc.__bfApp = true;
    // 기기 ID 는 bf_uid 부품(ui.device_uid)이 localStorage 에 보관하고 서버로 알려 준다
    const add = (tag, attrs) => { const e = doc.createElement(tag); Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v)); head.appendChild(e); };
    add('link', {rel: 'manifest', href: 'app/static/manifest.json'});
    add('link', {rel: 'apple-touch-icon', href: 'app/static/icon-192.png'});
    add('meta', {name: 'theme-color', content: '#0E1117'});
    add('meta', {name: 'mobile-web-app-capable', content: 'yes'});
    add('meta', {name: 'apple-mobile-web-app-capable', content: 'yes'});
    add('meta', {name: 'apple-mobile-web-app-status-bar-style', content: 'black-translucent'});
    add('meta', {name: 'apple-mobile-web-app-title', content: 'Lucid-sigma'});
    doc.addEventListener('keydown', e => {
      const t = e.target, typing = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable);
      if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === '/') { const i = doc.querySelector('input[placeholder*="검색"]'); if (i) { e.preventDefault(); i.focus(); i.scrollIntoView({block: 'center'}); } }
      else if (e.key === 'w' || e.key === 'W' || e.key === 'ㅈ') {
        const b = [...doc.querySelectorAll('button')].find(x => /관심종목 (등록|해제)/.test(x.innerText)); if (b) b.click(); }
      else if (/^[1-9]$/.test(e.key)) { const o = doc.querySelectorAll('.st-key-sbnav button');
        const el = o[+e.key - 1]; if (el) el.click(); }
      else if (e.key === '?') alert('단축키\\n\\n/  검색창으로 이동\\nW  지금 종목 관심종목 등록/해제\\n1~9  메뉴 이동\\n?  이 도움말');
    });
  }
  // 'Connection error' 창 대신 — 서버와 잠깐 끊기면(사이트 재시작·휴대폰 화면 꺼짐·네트워크 흔들림) 작은 안내만 보여 주고,
  // 서버가 돌아오면 저절로 다시 불러온다. Streamlit 이 스스로 다시 연결하면 그대로 둔다.
  if (!window.__bfConn) {
    window.__bfConn = true;
    const health = new URL('_stcore/health', location.href).toString();
    let pill = null, poll = null, since = 0;
    const errBox = () => [...document.querySelectorAll('[role="dialog"]')].find(d => /Connection error|Is Streamlit still running/i.test(d.innerText || ''));
    const hideBox = d => { const root = d.closest('[data-baseweb="modal"]') || d.parentElement || d; root.style.setProperty('display', 'none', 'important'); };
    const showPill = () => {
      if (pill) return;
      pill = document.createElement('div');
      pill.textContent = '🔄 서버와 다시 연결하는 중…';
      pill.style.cssText = 'position:fixed;left:50%;top:10px;transform:translateX(-50%);z-index:1000002;background:#1E2A4A;color:#fff;'
        + 'border:1px solid #2962FF;border-radius:999px;padding:6px 14px;font:600 13px sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.4)';
      document.body.appendChild(pill);
    };
    const stop = () => { clearInterval(poll); poll = null; if (pill) { pill.remove(); pill = null; } };
    const watch = () => {
      if (poll) return;
      since = Date.now();
      poll = setInterval(async () => {
        const d = errBox();
        if (!d) { stop(); return; }                       // Streamlit 이 스스로 다시 연결함
        hideBox(d); showPill();
        try {
          const r = await fetch(health, {cache: 'no-store'});
          if (r.ok && Date.now() - since > 2500) location.reload();   // 서버가 돌아옴 → 다시 불러오기
        } catch (e) {}
      }, 2000);
    };
    new MutationObserver(() => { const d = errBox(); if (d) { hideBox(d); showPill(); watch(); } })
      .observe(document.body, {childList: true, subtree: true});
  }
})();
</script>"""

LOGO_SVG = "<img src='data:image/png;base64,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' width='40' height='40' style='display:block;border-radius:50%' alt='Lucid-sigma'>"


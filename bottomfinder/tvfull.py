"""⛶ 전체보기 (+ 🧠 전문가 지표: 코인 선물 · 주문 흐름 · 히트맵) — 차트를 화면 가득 키우고, 그때만 드로잉 도구 · 지표 추가 창을 보여 준다 (TradingView 를 띄우지 않음).

- 드로잉: 추세선 · 레이 · 수평선 · 수평 레이 · 수직선 · 평행 채널 · 피보나치 · 사각형 · 롱/숏 포지션(손익비) · 가격·기간 재기 · 글자 · 붓
  선택·이동·색·굵기·복제·삭제 · 되돌리기 · 자석 · 잠금 · 숨기기 · 도구 유지 (종목마다 저장, '기기 연결'하면 다른 기기와 같이 씀)
- 지표: 검색 · 즐겨찾기 · 기술적 지표 · 이 앱 전용 · 추천 조합 · 많이 쓰는 지표 · 내 지표 세트 · 지금 켠 지표
  같은 지표를 기간만 바꿔 여러 개, 기간·색·굵기 설정, 개수 제한 없음 (설정은 저장)
"""

FULL_CSS = r"""
.alrov{position:absolute;inset:0;z-index:30;cursor:crosshair;touch-action:none}
.alrov .alrh{position:absolute;left:50%;top:8px;transform:translateX(-50%);background:#1E2230;border:1px solid #FFD54F;color:#FFE082;border-radius:10px;padding:6px 10px;font-size:13px;white-space:nowrap;z-index:2}
.alrov .alrh button{margin-left:8px;background:#2A2E39;color:#fff;border:0;border-radius:6px;padding:3px 8px;cursor:pointer}
.alrov .alrl{display:none;position:absolute;left:0;right:0;border-top:2px dashed #FFD54F;color:#FFD54F;font-size:12px;text-align:right;padding-right:70px;pointer-events:none}

 .fullbtn{background:#2962FF!important;color:#fff!important;border-color:#2962FF!important}
 #bar0{display:none;background:#0E1117}
 .wrap.full{height:100vh;height:100dvh;border-radius:0;border:0}
 .wrap.full #bar0{display:flex}
 .wrap.full.inl{height:__H__px;border:1px solid #23283A;border-radius:12px}
 .wrap.full .fullbtn{display:none}
 #body{flex:1 1 auto;display:flex;min-height:0}
 #col{flex:1 1 auto;display:flex;flex-direction:column;min-width:0}
 #tools{display:none;flex:none;width:42px;flex-direction:column;align-items:center;gap:2px;padding:4px 0;border-right:1px solid #1E2230;overflow-y:auto;scrollbar-width:none}
 #tools::-webkit-scrollbar{display:none}
 .wrap.full #tools{display:flex}
 #tools button.on{color:#5B8CFF!important;background:#1E2A4A!important;border-color:transparent!important}
 #tools button{width:36px;height:36px;flex:none;background:transparent;border:1px solid transparent;color:#C8CCD8;border-radius:6px;cursor:pointer;font-size:15px;padding:0;font-family:inherit}
 #tools button:hover{background:#1E2230}
 #tools button.on{background:#1E2A4A;border-color:#2962FF;color:#fff}
 #tools .tsep{width:24px;height:1px;background:#2A2E39;margin:3px 0;flex:none}
 #lg2{margin-top:2px}
 .it.mset .bt{display:flex;flex-wrap:wrap;gap:4px;justify-content:flex-end;align-items:center} .it.mset .bt button{display:inline-flex;align-items:center;gap:3px;white-space:nowrap}
 .it.mset .bt .sdel{color:#F23645} .it.mset .bt .sdel:hover{background:rgba(242,54,69,.15)} .it.undo{background:rgba(41,98,255,.08)}
 @media (max-width:640px){ .it.mset{flex-wrap:wrap} .it.mset .bt{width:100%;justify-content:flex-start;padding-top:4px} }
 #lg2 .li{display:flex;align-items:center;gap:4px;white-space:nowrap;pointer-events:auto;cursor:default}
 #lg2 .li button{visibility:hidden} #lg2 .li:hover button,#lg2 .li.act button,#lg2 .li.off button[data-a=eye]{visibility:visible}   /* 눈·톱니·X 는 올렸을 때만 (TV 처럼) */
 #lg2 .li.off{opacity:.45}
 #lg2.fold .li{display:none} #lg2 .lgc button{color:#D1D4DC;font-weight:700;background:rgba(42,46,57,.9);line-height:18px;padding:0 7px}
 #lg2 button{pointer-events:auto;background:rgba(30,34,48,.85);border:0;color:#9AA0B4;border-radius:4px;font-size:11px;cursor:pointer;padding:0 5px;line-height:17px}
 #lg2 button:hover{color:#fff;background:#2A2E39}
 .pane .x.g{right:88px}
 #selbar{position:absolute;right:74px;top:6px;max-width:calc(100% - 90px);flex-wrap:wrap;z-index:25;display:none;gap:3px;align-items:center;background:#1E2230;border:1px solid #363A45;border-radius:9px;padding:4px 6px;box-shadow:0 4px 16px rgba(0,0,0,.45)}
 #selbar button{background:transparent;border:1px solid transparent;color:#D1D4DC;border-radius:5px;cursor:pointer;font-size:12px;font-weight:700;padding:2px 6px;font-family:inherit;white-space:nowrap}
 #selbar button:hover{background:#2A2E39}
 #selbar button.on{border-color:#2962FF}
 #selbar .cur{display:inline-block;width:14px;height:14px;border-radius:3px;vertical-align:-2px;border:1px solid #fff4}
 #selbar .sp{width:1px;height:18px;background:#363A45;margin:0 2px}
 #selbar button{display:inline-flex;align-items:center;gap:3px} #selbar button svg{flex:none}
 #selbar button.del{color:#FF6B6B} #selbar button.del:hover{background:#3A1E22}
 @media (max-width:640px),(pointer:coarse){ #selbar{left:6px;right:60px;max-width:none;padding:4px} #selbar button{min-height:34px;min-width:34px;justify-content:center;font-size:13px;padding:2px 7px} #selbar .sp{height:24px} }
 .pop{position:absolute;top:calc(100% + 6px);left:0;background:#1E2230;border:1px solid #363A45;border-radius:9px;padding:8px;box-shadow:0 6px 20px rgba(0,0,0,.5);z-index:26}
 .pal{display:grid;grid-template-columns:repeat(10,18px);gap:4px}
 .pal button{width:18px;height:18px;padding:0!important;border-radius:3px!important;border:1px solid #0003!important}
 .pal button.on{outline:2px solid #fff;outline-offset:1px}
 .pop .row2{display:flex;align-items:center;gap:8px;margin-top:8px;font-size:12px;color:#B2B5BE;white-space:nowrap}
 .pop input[type=range]{flex:1;min-width:90px}
 .pop input[type=color]{width:30px;height:22px;border:0;background:transparent;padding:0;cursor:pointer}
 .pop .opt{display:flex;align-items:center;gap:8px;width:100%;padding:5px 8px!important;text-align:left}
 .pop .opt i{display:inline-block;width:44px}
 #barB{display:none;border-top:1px solid #1E2230;border-bottom:0;background:#0E1117;gap:4px;padding:6px 6px calc(6px + env(safe-area-inset-bottom))}
 .wrap.full #barB{display:flex}
 #barB button{flex:none;font-size:13px;padding:6px 9px}
 .tkb{flex:1 1 auto;min-width:0;max-width:340px;overflow:hidden;text-overflow:ellipsis;text-align:left;background:#1E2230;border-color:#363A45;color:#fff}
 .tkb.on{border-color:#2962FF}
 .tkb{display:flex;align-items:center;gap:6px} .tkb span{overflow:hidden;text-overflow:ellipsis}
 @media (max-width:640px){ #barB{gap:2px;padding-left:4px;padding-right:4px} #barB button{padding:6px 6px;font-size:12px} .tkb{max-width:none} }
 #symm .box.sym{width:min(640px,96vw);height:min(620px,86vh)}
 .sq{display:flex;align-items:center;gap:8px;margin:10px 12px 6px;background:#131722;border:1px solid #363A45;border-radius:10px;padding:0 10px;color:#8C92A6}
 .sq:focus-within{border-color:#2962FF}
 .sq input{flex:1;min-width:0;background:transparent;border:0;outline:none;color:#fff;font-size:16px;padding:11px 0;font-family:inherit}
 .sq button{background:transparent;border:0;color:#8C92A6;font-size:15px;cursor:pointer;padding:4px}
 .chips{display:flex;gap:5px;padding:2px 12px 4px;overflow-x:auto;scrollbar-width:none;flex:none}
 .chips::-webkit-scrollbar{display:none}
 .chips button{flex:none;background:#2A2E39;border:1px solid transparent;color:#B2B5BE;border-radius:14px;font-size:12px;font-weight:700;padding:4px 11px;cursor:pointer;font-family:inherit}
 .chips button.on{background:#E6E8EE;color:#131722}
 #srs{flex:1;overflow-y:auto;padding:4px 0 6px;border-top:1px solid #2A2E39;margin-top:6px}
 .sh{font-size:12px;font-weight:800;color:#7C8294;padding:10px 16px 4px}
 .sr{display:flex;align-items:center;gap:10px;padding:8px 16px;cursor:pointer;min-height:24px}
 .sr.hi{background:#2A2E39}
 .sr .lg{width:26px;height:26px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;color:#fff;font-size:12px;font-weight:800}
 .sr .sy{width:78px;flex:none;color:#fff;font-weight:800;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .sr .nm{flex:1;min-width:0;color:#D1D4DC;font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .sr .nm small{color:#7C8294;font-size:12px;margin-left:6px}
 .sr mark{background:transparent;color:#5B8CFF;font-weight:800}
 .sr .ty{flex:none;color:#9AA0B4;font-size:12px}
 .sr.now .ty{color:#00E676;font-weight:800}
 .sr .ex{flex:none;color:#7C8294;font-size:12px;width:62px;text-align:right;overflow:hidden;white-space:nowrap}
 .sr .fl{flex:none;width:22px;text-align:center;font-size:10px;font-weight:800;color:#B2B5BE;background:#2A2E39;border-radius:3px;padding:1px 0}
 .sr .fl:empty{background:transparent}
 .sempty{padding:40px 16px;text-align:center;color:#9AA0B4;font-size:14px;line-height:1.7}
 .sempty small{color:#6C7286}
 .sft{font-size:12px;color:#6C7286;padding:7px 14px;border-top:1px solid #2A2E39;flex:none}
 @media (max-width:640px){ #symm .box.sym{width:100%;height:100%;border-radius:0;border:0} #symm.modal{align-items:stretch}
   .sr{padding:9px 12px;gap:8px} .sr .sy{width:64px;font-size:13px} .sr .ex{display:none} .sft{display:none} }
 #tools button{position:relative;display:flex;align-items:center;justify-content:center}
 #tools .more{position:absolute;right:0;bottom:0;width:13px;height:13px}
 #tools .more::after{content:'';position:absolute;right:2px;bottom:2px;border:3px solid transparent;border-right-color:#8C92A6;border-bottom-color:#8C92A6}
 #tools button:hover .more::after{border-right-color:#fff;border-bottom-color:#fff}
 #fly{position:absolute;z-index:46;display:none;min-width:220px;background:#1E2230;border:1px solid #363A45;border-radius:8px;padding:4px 0;box-shadow:0 8px 24px rgba(0,0,0,.55)}
 #fly.show{display:block}
 #fly .fh{font-size:11px;font-weight:800;color:#7C8294;padding:6px 12px 4px}
 #fly .fi{display:flex;align-items:center;gap:10px;padding:7px 12px;cursor:pointer;color:#D1D4DC;font-size:13px}
 #fly .fi:hover{background:#2A2E39;color:#fff}
 #fly .fi.on{color:#5B8CFF}
 #fly .kb{margin-left:auto;color:#6C7286;font-size:11px;padding-left:14px}
 #fly{max-height:calc(100% - 8px);overflow-y:auto;min-width:250px}
 #fly .fs{color:#5D6378;font-size:15px;padding:0 2px 0 10px;cursor:pointer} #fly .fs.on{color:#FFD54F} #fly .fs:hover{color:#fff}
 #fly .fsep,#tbm .fsep{height:1px;background:#2A2E39;margin:4px 0}
 #tools .favb{margin-bottom:4px}
 #tbm{position:absolute;z-index:47;display:none;min-width:200px;background:#1E2230;border:1px solid #363A45;border-radius:8px;padding:4px 0;box-shadow:0 8px 24px rgba(0,0,0,.55);overflow-y:auto}
 #tbm.show{display:block}
 #tbm .fh{font-size:11px;font-weight:800;color:#7C8294;padding:6px 12px 4px}
 #tbm .mi{display:flex;align-items:center;padding:7px 14px;cursor:pointer;color:#D1D4DC;font-size:13px;white-space:nowrap}
 #tbm .mi svg{margin-right:10px;flex:none;color:#9AA0B4} #tbm .mi.on svg{color:#5B8CFF}
 #tbm .mi:hover{background:#2A2E39;color:#fff} #tbm .mi.on{color:#5B8CFF;font-weight:800} #tbm .mi b{margin-left:auto;padding-left:16px}
 #bar0 .tfv{color:#fff;font-weight:800}
 .wrap.full #bar1{display:none!important}
 #barB .navs{display:flex;gap:0;overflow-x:auto;scrollbar-width:none;flex:1 1 auto;min-width:0;cursor:grab}
 #barB .navs::-webkit-scrollbar{display:none}
 #bar0 .tkb{flex:none!important;max-width:44vw!important;padding:5px 9px;font-weight:700;border-radius:8px}
 .wrap.hasnav #barB{display:none!important}
 #tools button{-webkit-touch-callout:none;-webkit-user-select:none;user-select:none}
 .sr .ws{color:#FFD54F;font-style:normal;margin-right:3px}
 #bar0 .tb{display:inline-flex;align-items:center;gap:5px;color:#D1D4DC;font-size:13px}
 #bar0 .tb svg{flex:none}
 #bar0 .sp1{flex:1 1 auto;min-width:6px}
 #bar0{touch-action:pan-x;overscroll-behavior-x:contain}
 html,body{touch-action:manipulation}   /* 두 번 톡톡 = 이름표 색칠 · 브라우저 확대 안 됨 */
 #bar0 .fixL{position:sticky;left:-6px;z-index:3;display:flex;align-items:center;gap:3px;flex:none;align-self:stretch;margin:-5px 0 -5px -6px;padding:0 5px 0 6px;background:#0E1117;border-right:1px solid #1E2230}
 #bar0.scl .fixL{box-shadow:7px 0 8px -5px rgba(0,0,0,.85);border-right-color:#2A2E39}
 #bar0.more{-webkit-mask-image:linear-gradient(to right,#000 calc(100% - 30px),rgba(0,0,0,.15));mask-image:linear-gradient(to right,#000 calc(100% - 30px),rgba(0,0,0,.15))}
 #bar0.drag{cursor:grabbing} #bar0.drag button{cursor:grabbing}
 .wrap.full #bar0{order:1} .wrap.full #bar2{order:2} .wrap.full #body{order:3}
 .wrap.full #bar1{order:4;border-top:1px solid #1E2230;border-bottom:0} .wrap.full #barB{order:5}
 #barB .nav{color:#8E94A6;font-weight:500;font-size:14px!important;background:transparent!important;border-color:transparent!important;padding:6px 11px!important;border-radius:8px!important;transition:color .15s,background .15s}
 #barB .nav.cur{color:#fff;font-weight:800}
 @media (hover:hover){ #barB .nav:not(.cur):hover{color:#D6DAE4;background:rgba(255,255,255,.05)!important} }
 #barB{align-items:center;background:rgba(11,14,22,.97)!important;border-top:1px solid rgba(255,255,255,.06)!important}
 #barB .allm{flex:none;display:inline-flex;align-items:center;gap:6px;background:#2962FF!important;border-color:#2962FF!important;color:#fff!important;font-weight:700;font-size:13px!important;padding:6px 11px!important;border-radius:9px!important;margin-right:6px}
 #barB .allm svg{flex:none}
 @media (hover:hover){ #barB .allm:hover{background:#3D72FF!important} }
 #barB .allm + .navs{border-left:1px solid #23283A;padding-left:4px}
 #bar0 .tk{font-size:13px;font-weight:800;color:#fff;white-space:nowrap;padding:0 4px}
 .modal{position:absolute;inset:0;z-index:40;display:none;background:rgba(0,0,0,.55);align-items:center;justify-content:center}
 .modal.show{display:flex}
 .box{background:#1A1E2A;border:1px solid #363A45;border-radius:12px;width:min(760px,96vw);height:min(560px,88vh);display:flex;flex-direction:column;overflow:hidden;box-shadow:0 10px 40px rgba(0,0,0,.6)}
 .box.sm{width:min(380px,94vw);height:auto;max-height:88vh}
 .bh{display:flex;align-items:center;gap:8px;padding:10px 12px;border-bottom:1px solid #2A2E39}
 .bh b{font-size:15px;color:#fff;white-space:nowrap}
 .bh input{flex:1;min-width:0;background:#131722;border:1px solid #363A45;border-radius:8px;color:#fff;padding:7px 10px;font-size:14px;font-family:inherit}
 .bh .cl{background:transparent;border:0;color:#9AA0B4;font-size:18px;cursor:pointer;padding:0 4px}
 .bb{flex:1;display:flex;min-height:0}
 .cats{width:170px;flex:none;border-right:1px solid #2A2E39;overflow-y:auto;padding:6px}
 .cats button{display:block;width:100%;text-align:left;background:transparent;border:0;color:#B2B5BE;font-size:13px;font-weight:700;padding:8px 10px;border-radius:7px;cursor:pointer;font-family:inherit;white-space:nowrap}
 .cats button.on,.cats button:hover{background:#2A2E39;color:#fff}
 .items{flex:1;overflow-y:auto;padding:6px}
 .it{display:flex;align-items:center;gap:8px;padding:8px 8px;border-radius:7px;cursor:pointer}
 .it:hover{background:#232838}
 .it .st{background:transparent;border:0;font-size:16px;cursor:pointer;color:#5D6378;padding:0 2px}
 .it .st.on{color:#FFD54F}
 .it .nm{font-size:14px;color:#E6E8EE;font-weight:700}
 .it .ds{font-size:12px;color:#7C8294;margin-top:1px}
 .it .ok{margin-left:auto;font-size:12px;color:#00E676;font-weight:800;white-space:nowrap}
 .it .bt{margin-left:auto;display:flex;gap:4px}
 .it .bt button,.btn{background:#2A2E39;border:0;color:#E6E8EE;border-radius:6px;font-size:12px;font-weight:700;padding:5px 9px;cursor:pointer;font-family:inherit;white-space:nowrap}
 .btn.p,.it .bt button.p{background:#2962FF;color:#fff}
 .hint{font-size:12px;color:#7C8294;padding:8px 10px;line-height:1.5}
 .frm{padding:12px;display:flex;flex-direction:column;gap:9px;overflow-y:auto}
 .frm label{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:13px;color:#C8CCD8}
 .frm input[type=number],.frm input[type=text],.frm select{width:110px;background:#131722;border:1px solid #363A45;border-radius:6px;color:#fff;padding:5px 7px;font-size:13px;font-family:inherit}
 .frm input[type=color]{width:44px;height:26px;border:0;background:transparent;padding:0;cursor:pointer}
 .fb{display:flex;gap:6px;justify-content:flex-end;padding:10px 12px;border-top:1px solid #2A2E39}
 .rpop{position:fixed;top:44px;left:8px;max-width:min(440px,94vw);max-height:70vh;overflow:auto;background:#1E2230;border:1px solid #363A45;border-radius:10px;padding:10px 12px;color:#D1D4DC;font-size:12px;line-height:1.5;z-index:60;display:none;box-shadow:0 6px 20px rgba(0,0,0,.5)}
 .rpop b{color:#F2F4F8}
 .toast2{position:absolute;left:50%;top:96px;transform:translateX(-50%);background:#1E2A4A;color:#fff;border:1px solid #2962FF;font-size:13px;font-weight:700;padding:6px 14px;border-radius:8px;z-index:50;display:none;white-space:nowrap}
 #tin{position:absolute;z-index:30;display:none;gap:4px;background:#1E2230;border:1px solid #363A45;border-radius:8px;padding:5px}
 #tin input{background:#131722;border:1px solid #363A45;border-radius:6px;color:#fff;padding:5px 8px;font-size:13px;width:180px;font-family:inherit}
 @media (max-width:640px){
   .cats{width:auto;border-right:0;border-bottom:1px solid #2A2E39;display:flex;overflow-x:auto;overflow-y:hidden;padding:5px;scrollbar-width:none}
   .cats button{width:auto;flex:none;padding:6px 9px;font-size:12px}
   .bb{flex-direction:column}
   .box{height:90vh}
   #tools{width:38px} #tools button{width:34px;height:34px}
 }
 /* 지표 창: 분류 카드 · 빠른 지표 알약 · 휴대폰은 아래에서 올라오는 시트 */
 .bh .cl2{font-size:13px;font-weight:700;background:#2A2E39;color:#E6E8EE;border-radius:8px;padding:6px 12px;font-family:inherit}
 .sheetgrab{display:none}
 .hmc{display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:6px 4px 0}
 .hcard{display:flex;flex-direction:column;align-items:flex-start;gap:4px;text-align:left;background:#20253A;border:1px solid #2E3550;border-radius:12px;padding:12px 12px;cursor:pointer;font-family:inherit;min-height:64px}
 .hcard:hover{border-color:#4A5A8A}
 .hcard b{color:#fff;font-size:14px;font-weight:800}
 .hcard span{color:#8C92A6;font-size:12px;line-height:1.4}
 .hcard.prem{background:linear-gradient(135deg,#2B2440,#1F2238);border-color:#4A3F70} .hcard.prem b{color:#FFD54F}
 .hcard .n{color:#5B8CFF;font-weight:800}
 .hall{display:flex;align-items:center;justify-content:space-between;width:calc(100% - 8px);margin:8px 4px 0;background:#1A1E2A;border:1px solid #2A2E39;border-radius:12px;padding:12px;color:#fff;cursor:pointer;font-family:inherit;font-size:14px;font-weight:800}
 .hall span{color:#8C92A6;font-size:12px;font-weight:600}
 .hsec{padding:16px 6px 2px;font-size:14px;font-weight:800;color:#fff} .hsec small{color:#7C8294;font-size:12px;font-weight:600;margin-left:6px}
 .hgrp{padding:10px 6px 6px;font-size:12px;font-weight:800;color:#8C92A6}
 .ipills{display:flex;flex-wrap:wrap;gap:6px;padding:0 4px}
 .rcard{display:flex;align-items:center;gap:10px;background:#1A1E2A;border:1px solid #2A2E39;border-radius:12px;padding:12px;margin:6px 4px;cursor:pointer}
 .rcard:hover{border-color:#4A5A8A}
 .rcard .ic{width:34px;height:34px;flex:none;border-radius:9px;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:800;font-size:13px}
 .rcard .nm{font-size:14px;color:#fff;font-weight:800} .rcard .ds{font-size:12px;color:#8C92A6;margin-top:2px;line-height:1.45}
 .rcard .btn{margin-left:auto;flex:none}
 @media (max-width:640px){
   #dlg.modal{align-items:flex-end}
   #dlg .box{width:100%;height:88vh;height:88dvh;border-radius:16px 16px 0 0;border-bottom:0}
   #dlg .sheetgrab{display:block;width:40px;height:4px;border-radius:2px;background:#3A4050;margin:8px auto 0;flex:none}
   #dlg .bh b{display:none}
   .hcard{min-height:58px;padding:10px}
 }
 /* 도구 막대: 더 있으면 위·아래에 파란 그림자 (밀어서 보기) */
 #tools{background:linear-gradient(#131722 30%,#13172200) top/100% 18px no-repeat local,linear-gradient(#13172200,#131722 70%) bottom/100% 18px no-repeat local,radial-gradient(farthest-side at 50% 0,#5B8CFF88,#5B8CFF00) top/100% 9px no-repeat scroll,radial-gradient(farthest-side at 50% 100%,#5B8CFF88,#5B8CFF00) bottom/100% 9px no-repeat scroll}
 /* 휴대폰 가로 화면처럼 낮은 화면: 도구를 두 줄로 펼쳐 한 화면에 다 보이게 */
 @media (max-height:560px){ .wrap.full #tools{display:grid;grid-template-columns:repeat(2,32px);grid-auto-rows:32px;gap:2px;width:auto;padding:4px 3px;align-content:start;justify-content:center}
   #tools button{width:32px;height:32px} #tools .tsep,#tools .tsp{display:none} #tools .favb{margin:0} }
"""

FULL_HTML = r"""
<div class="modal" id="dlg"><div class="box">
  <div class="sheetgrab"></div><div class="bh"><b>지표</b><input id="q" placeholder="지표 이름·초성·영문 — 예: RSI, ㅂㄹㅈ, 이평" autocomplete="off" spellcheck="false"><button class="cl cl2" data-close="dlg">닫기</button></div>
  <div class="bb"><div class="cats" id="cats"></div><div class="items" id="items"></div></div>
</div></div>
<div class="modal" id="setm"><div class="box sm">
  <div class="bh"><b id="setT">설정</b><span style="flex:1"></span><button class="cl" data-close="setm">✕</button></div>
  <div class="frm" id="setF"></div>
  <div class="fb"><button class="btn" id="setDef">기본값</button><button class="btn" id="setDel" style="color:#FF6B6B">삭제</button><button class="btn p" data-close="setm">확인</button></div>
</div></div>
<div class="modal" id="dsetm"><div class="box sm">
  <div class="bh"><b id="dsetT">그림 설정</b><span style="flex:1"></span><button class="cl" data-close="dsetm">✕</button></div>
  <div class="frm" id="dsetF"></div>
  <div class="fb"><button class="btn" id="dsetDef">↺ 기본값</button><button class="btn" id="dsetDel" style="color:#FF6B6B">삭제</button><button class="btn p" data-close="dsetm">확인</button></div>
</div></div>
<div class="modal" id="symm"><div class="box sym">
  <div class="bh"><b>종목 검색</b><span style="flex:1"></span><button class="cl" data-close="symm">✕</button></div>
  <div class="sq"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="6"/><path d="M20 20l-5-5"/></svg>
    <input id="sq" placeholder="종목명 · 코드 · 티커 — 예: 삼성전자, 005930, NVDA" autocomplete="off" spellcheck="false" enterkeyhint="search"><button id="sqx" title="지우기">✕</button></div>
  <div class="chips" id="stype"></div><div class="chips" id="scty"></div>
  <div id="srs"></div>
  <div class="sft">↑ ↓ 로 고르고 Enter 로 열기 · Esc 닫기 · 차트에서 바로 글자를 쳐도 검색이 열려요</div>
</div></div>
<div class="modal" id="almm"><div class="box sm">
  <div class="bh"><b>🔔 가격 알림</b><span style="flex:1"></span><button class="cl" data-close="almm">✕</button></div>
  <div class="frm" id="almF"></div>
</div></div>
<div class="modal" id="askm"><div class="box sm">
  <div class="frm" id="askT" style="font-size:14px;line-height:1.6;color:#E6E8EE;white-space:pre-line"></div>
  <div class="fb"><button class="btn" id="askN">취소</button><button class="btn p" id="askY">확인</button></div>
</div></div>
<div id="fly"></div>
<div class="toast2" id="toast2"></div>
"""

FULL_JS = r"""
// ================= ⛶ 전체보기 — 드로잉 · 지표 (전체보기 때만 보임) =================
let FULL = false;
const SYM = D.key;
const uid = () => Math.random().toString(36).slice(2, 9);
const toast2 = document.getElementById('toast2'); let t2t = null;
const say2 = m => { toast2.textContent = m; toast2.style.display = 'block'; clearTimeout(t2t); t2t = setTimeout(() => toast2.style.display = 'none', 1800); };
PREF.ind = Array.isArray(PREF.ind) ? PREF.ind : [];
// 같은 지표가 두 개 생기지 않게: 분석 차트의 버튼 지표를 ƒx 지표 목록으로 합친다 (버튼과 ƒx 가 같은 것을 켜고 끔)
const BMAP = {ov: {ma5: ['ma5', {}], bb: ['bb', {}], vwap: ['vwap', {}]},
              pane: {rsi: ['rsi', {}], macd: ['macd', {}], stoch: ['stoch', {}], atr: ['atr2', {}], vol: ['vol2', {}]}};
const bKey = (kind, k) => 'b_' + k;
if (!PREF.mig1) {
  Object.entries(BMAP.ov).forEach(([k, [id, p]]) => { if (PREF.ov[k]) PREF.ind.push({u: bKey('ov', k), id, p}); PREF.ov[k] = false; });
  Object.entries(BMAP.pane).forEach(([k, [id, p]]) => { if ((PREF.panels || []).includes(k)) PREF.ind.push({u: bKey('pane', k), id, p}); });
  PREF.panels = (PREF.panels || []).filter(k => !BMAP.pane[k]); PREF.mig1 = 1; savePref();
}
if (!PREF.mig2) {   // EMA 20·50·200 따로 켜던 것 → '이동평균선 5개' 하나로
  const old = PREF.ind.filter(x => x.id === 'ema' && [20, 50, 200].includes((x.p || {}).n) && !x.c && !x.w);
  const had = old.length > 0 || ['ema20', 'ema50', 'ema200'].some(k => PREF.ov[k]);
  PREF.ind = PREF.ind.filter(x => !old.includes(x));
  ['ema20', 'ema50', 'ema200'].forEach(k => delete PREF.ov[k]);
  if (had && !PREF.ind.some(x => x.id === 'ma5')) PREF.ind.unshift({u: 'b_ma5', id: 'ma5', p: {}});
  PREF.ov.ma5 = false; PREF.mig2 = 1; savePref();
}
PREF.fav = Array.isArray(PREF.fav) ? PREF.fav : ['rsi', 'macd', 'bb', 'ema'];
PREF.sets = Array.isArray(PREF.sets) ? PREF.sets : [];
PREF.sets.forEach(s => { if (!s.id) s.id = Math.random().toString(36).slice(2, 9); });   // 내 지표 세트: 켜고 끄기 기록용 고유 번호

// ---------- 그림 저장 (종목마다 · '기기 연결'하면 같이 씀) ----------
const DRAWKEY = 'ls_chart_draw';
const ALLDRAW = (() => { const a = LS.get(DRAWKEY, {}); return a && typeof a === 'object' && !Array.isArray(a) ? a : {}; })();
(() => { const old = LS.get('bf_draw_' + SYM, null);      // 예전 수평선 그림 이어받기
  if (Array.isArray(old) && old.length && !ALLDRAW[SYM]) ALLDRAW[SYM] = old.filter(d => d.type === 'h').map(d => ({id: uid(), type: 'hline', pts: [{t: D.t[N - 1], p: d.p}], c: '#FFD54F', w: 1})); })();
const DRAWS = () => ALLDRAW[SYM] || (ALLDRAW[SYM] = []);
const saveDraw = () => { if (!DRAWS().length) delete ALLDRAW[SYM]; LS.set(DRAWKEY, ALLDRAW); };
let UNDO = [], REDO = [];
const snapU = () => { UNDO.push(JSON.stringify(DRAWS())); if (UNDO.length > 60) UNDO.shift(); REDO = []; };
function redo() { if (!REDO.length) { say2('다시 할 게 없어요'); return; } UNDO.push(JSON.stringify(DRAWS())); ALLDRAW[SYM] = JSON.parse(REDO.pop()); SEL = null; saveDraw(); redraw(); }
function undo() { if (!UNDO.length) { say2('되돌릴 게 없어요'); return; } REDO.push(JSON.stringify(DRAWS())); ALLDRAW[SYM] = JSON.parse(UNDO.pop()); SEL = null; saveDraw(); redraw(); }

// ---------- 시각 ↔ 화면 위치 ----------
function t2l(t) { if (t <= D.t[0]) return (t - D.t[0]) / STEP; if (t >= D.t[N - 1]) return N - 1 + (t - D.t[N - 1]) / STEP;
  let lo = 0, hi = N - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (D.t[m] <= t) lo = m; else hi = m; } return lo + (t - D.t[lo]) / (D.t[hi] - D.t[lo]); }
function l2t(l) { if (l <= 0) return D.t[0] + l * STEP; if (l >= N - 1) return D.t[N - 1] + (l - (N - 1)) * STEP;
  const i = Math.floor(l); return D.t[i] + (l - i) * (D.t[i + 1] - D.t[i]); }
function xa() { const ts = main.timeScale(), a = ts.logicalToCoordinate(0), b = ts.logicalToCoordinate(1); return a == null || b == null || a === b ? null : [a, b - a]; }
const l2x = l => { const k = xa(); return k ? k[0] + l * k[1] : null; };
const x2l = x => { const k = xa(); return k ? (x - k[0]) / k[1] : null; };
const sp = pt => ({x: l2x(t2l(pt.t)), y: candle.priceToCoordinate(pt.p)});
const plotW = () => main.timeScale().width();
function toPt(x, y) { let l = x2l(x), p = candle.coordinateToPrice(y); if (l == null || p == null) return null;
  if (PREF.magnet) { const i = Math.max(0, Math.min(N - 1, Math.round(l)));
    let best = null; [O[i], H[i], L[i], C[i]].forEach(v => { const yy = candle.priceToCoordinate(v); if (yy != null && (best == null || Math.abs(yy - y) < Math.abs(best[1] - y))) best = [v, yy]; });
    if (best && Math.abs(best[1] - y) < 16) { p = best[0]; l = i; } }
  return {t: l2t(l), p: +p.toFixed(D.nd + 3)}; }

// ---------- 선 아이콘 (직접 그린 얇은 선 아이콘) ----------
const ICON = {
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
  cursor: '<path d="M12 3v18M3 12h18"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/>',
  trend: '<path d="M5 19L19 5"/><circle cx="5" cy="19" r="1.9"/><circle cx="19" cy="5" r="1.9"/>',
  ray: '<path d="M6 18L21 3"/><circle cx="6" cy="18" r="1.9"/><circle cx="12.5" cy="11.5" r="1.9"/>',
  hline: '<path d="M3 12h18"/><circle cx="12" cy="12" r="1.9"/>',
  hray: '<path d="M7 12h14"/><circle cx="7" cy="12" r="1.9"/>',
  vline: '<path d="M12 3v18"/><circle cx="12" cy="12" r="1.9"/>',
  chan: '<path d="M3 15L15 3M9 21L21 9"/><circle cx="3" cy="15" r="1.4"/><circle cx="21" cy="9" r="1.4"/>',
  fib: '<path d="M3 5h18M3 9.5h18M3 14h18M3 19h18"/><circle cx="6" cy="19" r="1.6"/><circle cx="18" cy="5" r="1.6"/>',
  rect: '<rect x="4" y="6.5" width="16" height="11" rx="1"/><circle cx="4" cy="6.5" r="1.6"/><circle cx="20" cy="17.5" r="1.6"/>',
  pen: '<path d="M14.5 5.5l4 4L9 19H5v-4z"/><path d="M12.5 7.5l4 4"/>',
  text: '<path d="M5 6V4.5h14V6M12 4.5V19.5M9 19.5h6"/>',
  long: '<rect x="4" y="4" width="16" height="8" rx="1"/><path d="M4 12h16"/><rect x="4" y="12" width="16" height="7" rx="1" stroke-dasharray="2 2"/><path d="M8 9l2-2 2 2 3-3"/>',
  short: '<rect x="4" y="5" width="16" height="7" rx="1" stroke-dasharray="2 2"/><path d="M4 12h16"/><rect x="4" y="12" width="16" height="8" rx="1"/><path d="M8 15l2 2 2-2 3 3"/>',
  measure: '<path d="M3 16.5L16.5 3 21 7.5 7.5 21z"/><path d="M7 12.5l1.8 1.8M10 9.5l1.8 1.8M13 6.5l1.8 1.8"/>',
  magnet: '<path d="M6 4v8a6 6 0 0 0 12 0V4h-3.5v8a2.5 2.5 0 0 1-5 0V4z"/><path d="M6 7.5h3.5M14.5 7.5H18"/>',
  pin: '<path d="M9 3.5h6l-1 6 3 3.5H7l3-3.5z"/><path d="M12 13v7.5"/>',
  lock: '<rect x="5" y="11" width="14" height="9.5" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
  trash: '<path d="M4 7h16M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13M10 11v5.5M14 11v5.5"/>',
  unlock: '<rect x="5" y="11" width="14" height="9.5" rx="2"/><path d="M8 11V8a4 4 0 0 1 7.6-1.7"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7"/><circle cx="12" cy="12" r="6.3"/>',
  copy: '<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="1.5"/><path d="M15.5 8.5V5.5A1.5 1.5 0 0 0 14 4H5.5A1.5 1.5 0 0 0 4 5.5V14a1.5 1.5 0 0 0 1.5 1.5h3"/>',
  undo: '<path d="M9 5L4 10l5 5"/><path d="M4 10h10a6 6 0 0 1 0 12h-3"/>',
  redo: '<path d="M15 5l5 5-5 5"/><path d="M20 10H10a6 6 0 0 0 0 12h3"/>',
  candles: '<path d="M8 3v4M8 16v5M16 5v3M16 17v3"/><rect x="6" y="7" width="4" height="9" rx=".5"/><rect x="14" y="8" width="4" height="9" rx=".5" fill="currentColor"/>',
  ha: '<path d="M8 4v4M8 15v5M16 6v3M16 16v3"/><rect x="6" y="8" width="4" height="7" rx="2"/><rect x="14" y="9" width="4" height="7" rx="2" fill="currentColor"/>',
  tmpl: '<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/><rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/>',
  camera: '<path d="M4 8.5h3.5l2-3h5l2 3H20V19H4z"/><circle cx="12" cy="13.3" r="3.4"/>',
  reset: '<path d="M4.5 12a7.5 7.5 0 1 0 2.4-5.5"/><path d="M4 3.5v4.5h4.5"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  search: '<circle cx="10.5" cy="10.5" r="6"/><path d="M20 20l-5-5"/>',
  star: '<path d="M12 3.8l2.5 5.1 5.6.8-4.1 4 1 5.6-5-2.7-5 2.7 1-5.6-4.1-4 5.6-.8z"/>',
  fx: '<path d="M12.5 4.5c-2 0-2.8 1.2-3.1 3L7.5 19.5M5.5 10h6M13 11l6 7M19 11l-6 7"/>',
};
const svg = (k, s) => `<svg viewBox="0 0 24 24" width="${s || 22}" height="${s || 22}" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">${ICON[k] || ''}</svg>`;

// ---------- 그리기 ----------
const NEED = {trend: 2, ray: 2, hline: 1, hray: 1, vline: 1, chan: 3, fib: 2, rect: 2, measure: 2, long: 2, short: 2, text: 1, pen: 0};
const TNAME = {cursor: '십자선 (선택·이동)', trend: '추세선', ray: '레이', hline: '수평선', hray: '수평 레이', vline: '수직선', chan: '평행 채널',
  fib: '피보나치 되돌림', rect: '사각형', pen: '붓', text: '글자', long: '롱 포지션', short: '숏 포지션', measure: '가격·기간 재기'};
const TKEY = {trend: 'Alt+T', hline: 'Alt+H', hray: 'Alt+J', vline: 'Alt+V', cross: 'Alt+C', fib: 'Alt+F', rect: 'Alt+Shift+R', text: 'Alt+Shift+T', measure: 'Alt+M'};
Object.entries(XT).forEach(([k, v]) => { NEED[k] = v.n; TNAME[k] = v.nm; });
TNAME.pen = '붓'; TNAME.fib = '피보나치 되돌림'; TNAME.measure = '날짜·가격 범위';
const FREE = new Set(['pen', 'hl']);
const isTxt = t => t === 'text' || !!(XT[t] && XT[t].txt);
const defColor = t => (XT[t] && XT[t].c) || ({hline: '#FFD54F', hray: '#FFD54F', fib: '#9AA0B4', rect: '#CE93D8', text: '#FFFFFF', pen: '#FF9100', chan: '#26C6DA'})[t] || '#2962FF';
const HUES = ['#F23645', '#FF9800', '#FFEB3B', '#4CAF50', '#089981', '#00BCD4', '#2962FF', '#673AB7', '#9C27B0', '#E91E63'];
const mix = (hex, t, k) => { const n = parseInt(hex.slice(1), 16), c = [n >> 16 & 255, n >> 8 & 255, n & 255].map(v => Math.round(v + (t - v) * k));
  return '#' + c.map(v => v.toString(16).padStart(2, '0')).join('').toUpperCase(); };
const PALETTE = ['#FFFFFF', '#D1D4DC', '#B2B5BE', '#9598A1', '#787B86', '#5D606B', '#434651', '#2A2E39', '#131722', '#000000']
  .concat(HUES, HUES.map(h => mix(h, 255, 0.55)), HUES.map(h => mix(h, 255, 0.3)), HUES.map(h => mix(h, 0, 0.35)));
PREF.dstyle = PREF.dstyle && typeof PREF.dstyle === 'object' && !Array.isArray(PREF.dstyle) ? PREF.dstyle : {};
const baseStyle = t => ({c: defColor(t), w: (XT[t] && XT[t].w) || (t === 'hline' || t === 'hray' ? 1.5 : 2), ls: 0, op: (XT[t] && XT[t].op) || 1});
const styleOf = t => Object.assign(baseStyle(t), PREF.dstyle[t] || {});
const rememberStyle = d => { PREF.dstyle[d.type] = {c: d.c, w: d.w, ls: d.ls || 0, op: d.op ?? 1}; savePref(); };
let CUR = null, TOOL = 'cursor', TEMP = null, SEL = null, DRAG = null, FIXED = 0, DOWN = null, BLOCK = false;
// 피보나치 레벨별 색 (흔히 쓰는 기본 배색) · 기본은 0~1, 확장(1.272 · 1.618 · 2.618)은 설정에서 켬
const FIB_ALL = [[0, '#787B86'], [0.236, '#F23645'], [0.382, '#FF9800'], [0.5, '#4CAF50'], [0.618, '#089981'], [0.786, '#00BCD4'], [1, '#787B86'], [1.272, '#2962FF'], [1.618, '#9C27B0'], [2.618, '#E040FB']];
const FIB_DEF = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
const FIB = FIB_ALL.filter(([lv]) => FIB_DEF.includes(lv));
const fibOf = d => { const L = Array.isArray(d.flv) && d.flv.length ? d.flv : FIB_DEF; return FIB_ALL.filter(([lv]) => L.includes(lv)); };
const rgba = (hex, a) => { const h = hex.replace('#', ''); const n = parseInt(h.length === 3 ? h.split('').map(c => c + c).join('') : h, 16); return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`; };
function posPts(d) {   // 롱/숏: [진입, 손절, 목표] (그리는 중이면 손익비 2 로 목표 계산)
  if (d.pts.length >= 3) return d.pts; const e = d.pts[0], s = d.pts[1] || e, long = d.type === 'long';
  let stop = s.p; if (long ? stop >= e.p : stop <= e.p) stop = e.p - (s.p - e.p);
  if (stop === e.p) stop = e.p * (long ? 0.97 : 1.03);
  let t2 = s.t; if (t2l(t2) - t2l(e.t) < 3) t2 = l2t(t2l(e.t) + 20);
  return [e, {t: t2, p: stop}, {t: t2, p: e.p + 2 * (e.p - stop)}]; }
function label(ctx, txt, x, y, bg, fg, align) { ctx.font = '700 11.5px Pretendard, sans-serif'; const w = ctx.measureText(txt).width + 10;
  const x0 = align === 'r' ? x - w : align === 'c' ? x - w / 2 : x; ctx.fillStyle = bg; ctx.beginPath(); (ctx.roundRect ? ctx.roundRect(x0, y - 9, w, 18, 4) : ctx.rect(x0, y - 9, w, 18)); ctx.fill();
  ctx.fillStyle = fg || '#fff'; ctx.textBaseline = 'middle'; ctx.fillText(txt, x0 + 5, y + 0.5); }
function extend(a, b, both) { const dx = b.x - a.x, dy = b.y - a.y, k = 5000 / (Math.hypot(dx, dy) || 1);
  return [both ? {x: a.x - dx * k, y: a.y - dy * k} : a, {x: b.x + dx * k, y: b.y + dy * k}]; }
function chanOff(d) { const [a, b, c] = d.pts; if (!c) return 0; const la = t2l(a.t), lb = t2l(b.t), lc = t2l(c.t);
  const at = lb === la ? a.p : a.p + (b.p - a.p) * (lc - la) / (lb - la); return c.p - at; }
function drawOne(ctx, W, Hh, d, sel) {
  const c = d.c || '#2962FF', LS_ = d.ls === 1 ? [7, 5] : d.ls === 2 ? [2, 4] : d.dash ? [6, 4] : [];
  ctx.globalAlpha = d.op ?? 1; ctx.strokeStyle = c; ctx.lineWidth = d.w || 2; ctx.setLineDash(LS_);
  const line = (a, b) => { ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); };
  const P = d.pts.map(sp); if (P.some(p => p.x == null || p.y == null)) return;
  const t = d.type;
  if (XT[t]) { if (P.length < XT[t].n && XT[t].n < 99 && !XT[t].part) { ctx.beginPath(); P.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.stroke(); } else XT[t].draw(ctx, P, d, W, Hh, c); }
  else if (t === 'trend' || t === 'ray') { const [a, b] = P; if (t === 'ray' || d.ext) { const [u, v] = extend(a, b, d.ext === 2); line(u, v); } else line(a, b); }
  else if (t === 'hline') { line({x: 0, y: P[0].y}, {x: W, y: P[0].y}); if (!d.nolbl) label(ctx, f(d.pts[0].p), W - 2, P[0].y, c, '#000', 'r'); }
  else if (t === 'hray') { line(P[0], {x: W, y: P[0].y}); if (!d.nolbl) label(ctx, f(d.pts[0].p), W - 2, P[0].y, c, '#000', 'r'); }
  else if (t === 'vline') line({x: P[0].x, y: 0}, {x: P[0].x, y: Hh});
  else if (t === 'chan') { const [a, b] = P, off = chanOff(d);
    const a2 = sp({t: d.pts[0].t, p: d.pts[0].p + off}), b2 = sp({t: d.pts[1].t, p: d.pts[1].p + off});
    ctx.fillStyle = rgba(c, d.fill ?? 0.1); ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.lineTo(b2.x, b2.y); ctx.lineTo(a2.x, a2.y); ctx.closePath(); ctx.fill();
    line(a, b); if (d.pts[2]) { line(a2, b2); ctx.setLineDash([4, 4]); const ga = ctx.globalAlpha; ctx.globalAlpha = ga * 0.6;
      line({x: a.x, y: (a.y + a2.y) / 2}, {x: b.x, y: (b.y + b2.y) / 2}); ctx.globalAlpha = ga; ctx.setLineDash(LS_); } }
  else if (t === 'fib') { const p0 = d.pts[0].p, p1 = d.pts[1].p, x0 = Math.min(P[0].x, P[1].x), x1 = d.fext ? W : Math.max(P[0].x, P[1].x, x0 + 40);
    ctx.setLineDash([4, 4]); ctx.lineWidth = 1; ctx.strokeStyle = 'rgba(154,160,180,.45)'; line(P[0], P[1]); ctx.setLineDash([]);   // 시작~끝 점선
    const lvs = fibOf(d).map(([lv, col]) => ({lv, col, pr: p1 + (p0 - p1) * lv})).map(o => ({...o, y: candle.priceToCoordinate(o.pr)})).filter(o => o.y != null);
    if (!d.nofband) lvs.forEach((o, k) => { if (!k) return; const q = lvs[k - 1]; ctx.fillStyle = rgba(o.col, d.fill ?? 0.1); ctx.fillRect(x0, Math.min(q.y, o.y), x1 - x0, Math.abs(o.y - q.y)); });
    // 얇은 1px 실선 + 왼쪽 끝 위에 작은 글자 (상자 · 점 · 말풍선 없음)
    ctx.font = '600 11px Pretendard, sans-serif'; ctx.textBaseline = 'bottom'; ctx.textAlign = 'left';
    lvs.forEach(o => { ctx.strokeStyle = o.col; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(x0, Math.round(o.y) + .5); ctx.lineTo(x1, Math.round(o.y) + .5); ctx.stroke();
      ctx.fillStyle = o.col; ctx.fillText(`${o.lv} (${f(o.pr)})`, x0 + 2, o.y - 2); }); }
  else if (t === 'rect') { const x = Math.min(P[0].x, P[1].x), y = Math.min(P[0].y, P[1].y), w = Math.abs(P[1].x - P[0].x), h = Math.abs(P[1].y - P[0].y);
    ctx.fillStyle = rgba(c, d.fill ?? 0.14); ctx.fillRect(x, y, w, h); ctx.strokeRect(x, y, w, h); }
  else if (t === 'measure') { const [a, b] = P, up = d.pts[1].p >= d.pts[0].p, col = up ? '#ef5350' : '#2962FF';
    ctx.fillStyle = rgba(col, 0.16); ctx.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
    ctx.strokeStyle = col; ctx.lineWidth = 1.5; line({x: (a.x + b.x) / 2, y: a.y}, {x: (a.x + b.x) / 2, y: b.y}); line({x: a.x, y: (a.y + b.y) / 2}, {x: b.x, y: (a.y + b.y) / 2});
    const dp = d.pts[1].p - d.pts[0].p, pc = dp / d.pts[0].p * 100, bars = Math.round(t2l(d.pts[1].t) - t2l(d.pts[0].t)), days = Math.round((d.pts[1].t - d.pts[0].t) / 86400);
    const s = (dp >= 0 ? '+' : '') ; label(ctx, `${s}${pc.toFixed(2)}% (${s}${f(dp)}) · ${bars}봉${D.intraday ? '' : ` · ${days}일`}`, (a.x + b.x) / 2, up ? Math.min(a.y, b.y) - 13 : Math.max(a.y, b.y) + 13, col, '#fff', 'c'); }
  else if (t === 'long' || t === 'short') { const [e, s, g] = posPts(d), E = sp(e), S = sp(s), G = sp(g); if ([E, S, G].some(p => p.x == null || p.y == null)) return;
    const x0 = Math.min(E.x, S.x), w = Math.max(20, Math.abs(S.x - E.x));
    ctx.fillStyle = 'rgba(0,200,83,.18)'; ctx.fillRect(x0, Math.min(E.y, G.y), w, Math.abs(G.y - E.y));
    ctx.fillStyle = 'rgba(255,23,68,.18)'; ctx.fillRect(x0, Math.min(E.y, S.y), w, Math.abs(S.y - E.y));
    ctx.strokeStyle = '#9AA0B4'; ctx.lineWidth = 1; line({x: x0, y: E.y}, {x: x0 + w, y: E.y});
    const gp = (g.p / e.p - 1) * 100, lp = (s.p / e.p - 1) * 100, rr = Math.abs(g.p - e.p) / (Math.abs(e.p - s.p) || 1);
    label(ctx, `목표 ${f(g.p)} (${gp >= 0 ? '+' : ''}${gp.toFixed(2)}%)`, x0 + w / 2, G.y + (G.y < E.y ? -11 : 11), '#00A152', '#fff', 'c');
    label(ctx, `손절 ${f(s.p)} (${lp >= 0 ? '+' : ''}${lp.toFixed(2)}%)`, x0 + w / 2, S.y + (S.y > E.y ? 11 : -11), '#D50000', '#fff', 'c');
    label(ctx, `${t === 'long' ? '롱' : '숏'} 진입 ${f(e.p)} · 손익비 ${rr.toFixed(2)}`, x0 + w / 2, E.y, '#363A45', '#fff', 'c'); }
  else if (t === 'text') { const fs = d.fs || 13; ctx.font = `700 ${fs}px Pretendard, sans-serif`; const tw = ctx.measureText(d.text || '').width;
    if (!d.nobg) { ctx.fillStyle = 'rgba(19,23,34,.8)'; ctx.fillRect(P[0].x - 3, P[0].y - fs * 0.8, tw + 8, fs * 1.6); } ctx.fillStyle = c; ctx.textBaseline = 'middle'; ctx.fillText(d.text || '', P[0].x + 1, P[0].y); }
  else if (t === 'pen') { ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.beginPath(); P.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.stroke(); }
  ctx.setLineDash([]); ctx.globalAlpha = 1;
  if (sel) handles(d).forEach(h => { ctx.fillStyle = '#131722'; ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(h.x, h.y, 5, 0, 7); ctx.fill(); ctx.stroke(); });
}
function handles(d) {
  if (FREE.has(d.type)) { const P = d.pts.map(sp); return P.length ? [P[0], P[P.length - 1]].map((p, i) => ({...p, i: -1})) : []; }
  if (d.type === 'long' || d.type === 'short') return posPts(d).map((p, i) => ({...sp(p), i}));
  return d.pts.map((p, i) => ({...sp(p), i}));
}
const dseg = (q, a, b) => { const dx = b.x - a.x, dy = b.y - a.y, L2 = dx * dx + dy * dy; let u = L2 ? ((q.x - a.x) * dx + (q.y - a.y) * dy) / L2 : 0; u = Math.max(0, Math.min(1, u));
  return Math.hypot(q.x - a.x - u * dx, q.y - a.y - u * dy); };
const inBox = (q, a, b, pad) => q.x >= Math.min(a.x, b.x) - pad && q.x <= Math.max(a.x, b.x) + pad && q.y >= Math.min(a.y, b.y) - pad && q.y <= Math.max(a.y, b.y) + pad;
function hitOne(d, q, tol) {
  const P = d.pts.map(sp); if (P.some(p => p.x == null || p.y == null)) return false; const t = d.type, W = plotW();
  if (XT[t]) return xtHit(d, q, tol);
  if (t === 'trend' || t === 'ray') { const [a, b] = t === 'ray' || d.ext ? extend(P[0], P[1], d.ext === 2) : P; return dseg(q, a, b) <= tol; }
  if (t === 'hline') return Math.abs(q.y - P[0].y) <= tol;
  if (t === 'hray') return Math.abs(q.y - P[0].y) <= tol && q.x >= P[0].x - tol;
  if (t === 'vline') return Math.abs(q.x - P[0].x) <= tol;
  if (t === 'chan') { const off = chanOff(d), a2 = sp({t: d.pts[0].t, p: d.pts[0].p + off}), b2 = sp({t: d.pts[1].t, p: d.pts[1].p + off});
    return dseg(q, P[0], P[1]) <= tol || dseg(q, a2, b2) <= tol; }
  if (t === 'fib') { const p0 = d.pts[0].p, p1 = d.pts[1].p, x0 = Math.min(P[0].x, P[1].x) - tol, x1 = Math.max(P[0].x, P[1].x, x0 + 40) + tol;
    return q.x >= x0 && q.x <= x1 && fibOf(d).some(([lv]) => { const y = candle.priceToCoordinate(p1 + (p0 - p1) * lv); return y != null && Math.abs(q.y - y) <= tol; }); }
  if (t === 'rect' || t === 'measure') return inBox(q, P[0], P[1], tol);
  if (t === 'long' || t === 'short') { const [e, s, g] = posPts(d).map(sp), w = Math.max(20, Math.abs(s.x - e.x));
    return inBox(q, {x: Math.min(e.x, s.x), y: Math.min(s.y, g.y)}, {x: Math.min(e.x, s.x) + w, y: Math.max(s.y, g.y)}, tol); }
  if (t === 'text') return q.x >= P[0].x - tol && q.x <= P[0].x + 10 + (d.fs || 13) * 0.62 * (d.text || '').length && Math.abs(q.y - P[0].y) <= (d.fs || 13);
  if (t === 'pen') { for (let i = 1; i < P.length; i++) if (dseg(q, P[i - 1], P[i]) <= tol) return true; return false; }
  return false;
}
class DrawLayer {
  constructor() { this._req = null; const self = this; this._view = {zOrder: () => 'top', renderer: () => ({draw: tg => self._draw(tg)})}; }
  attached({requestUpdate}) { this._req = requestUpdate; } detached() {} updateAllViews() {} paneViews() { return [this._view]; }
  update() { if (this._req) this._req(); }
  _draw(tg) { if (!FULL) return; tg.useMediaCoordinateSpace(({context: ctx, mediaSize: sz}) => {
    if (!PREF.drawHide) DRAWS().forEach(d => drawOne(ctx, sz.width, sz.height, d, d.id === SEL));
    if (TEMP) drawOne(ctx, sz.width, sz.height, TEMP, false);
    if (CUR && TOOL !== 'cursor' && !FREE.has(TOOL)) { const pt = toPt(CUR.x, CUR.y), P = pt ? sp(pt) : CUR; if (P.x == null || P.y == null) return;
      ctx.save(); ctx.strokeStyle = 'rgba(209,212,220,.8)'; ctx.lineWidth = 1; ctx.setLineDash([4, 4]);
      ctx.beginPath(); ctx.moveTo(Math.round(P.x) + .5, 0); ctx.lineTo(Math.round(P.x) + .5, sz.height); ctx.moveTo(0, Math.round(P.y) + .5); ctx.lineTo(sz.width, Math.round(P.y) + .5); ctx.stroke();
      ctx.setLineDash([]); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(P.x, P.y, 3, 0, 7); ctx.fill();
      if (LASTPT === 'touch') { ctx.strokeStyle = 'rgba(255,255,255,.7)'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(P.x, P.y, 11, 0, 7); ctx.stroke(); }
      if (pt) { label(ctx, f(pt.p), sz.width - 2, P.y, '#363A45', '#fff', 'r');
        const dt = new Date((D.intraday ? kst(pt.t) : pt.t) * 1000).toISOString(); label(ctx, D.intraday ? dt.slice(5, 16).replace('T', ' ') : dt.slice(0, 10), P.x, sz.height - 11, '#363A45', '#fff', 'c'); }
      ctx.restore(); } }); }
}
const drawLayer = new DrawLayer(); candle.attachPrimitive(drawLayer);
function redraw() { drawLayer.update(); selBar(); }

// ---------- 마우스 · 손가락 ----------
const relQ = e => { const r = mainEl.getBoundingClientRect(); return {x: e.clientX - r.left, y: e.clientY - r.top}; };
const freeze = on => main.applyOptions(on ? {handleScroll: false, handleScale: false} :
  {handleScroll: {mouseWheel: true, pressedMouseMove: TOOL === 'cursor', horzTouchDrag: TOOL === 'cursor', vertTouchDrag: OVL && TOOL === 'cursor'},
   handleScale: {mouseWheel: true, pinch: false, axisPressedMouseMove: {time: true, price: true}, axisDoubleClickReset: true}});
let OVL = false;   // 화면 가득 (차트 메뉴 안에 그대로 있을 때는 false)
const touchMode = () => { mainEl.style.touchAction = FULL && (OVL || TOOL !== 'cursor') ? 'none' : ''; col.style.touchAction = FULL && OVL ? 'none' : ''; };   // 화면 가득일 땐 아래 칸에서도 브라우저가 끌기 · 확대를 가로채지 않게
// ---------- 그리기: TradingView 처럼 — 도구를 고르면 점선 십자선, 클릭 → 클릭 ----------
// 마우스: 십자선이 마우스를 따라다니고 클릭할 때마다 점이 찍힘 (누른 채 끌어도 됨)
// 손가락: 화면을 끌면 십자선이 따라 움직이고(손가락에 가리지 않게), 톡 누르면 그 자리에 점이 찍힘
let LASTPT = matchMedia('(pointer: coarse)').matches ? 'touch' : 'mouse', TDOWN = null, CURMOVED = false;
window.addEventListener('pointerdown', e => { if (e.pointerType) LASTPT = e.pointerType; }, true);
const XH = hide => main.applyOptions({crosshair: {vertLine: {visible: !hide, labelVisible: !hide}, horzLine: {visible: !hide, labelVisible: !hide}}});
function setTool(t) {
  TOOL = t || 'cursor'; TEMP = null; FIXED = 0; if (TOOL !== 'cursor') SEL = null; selBar();
  markTools();
  const drawing = TOOL !== 'cursor' && !FREE.has(TOOL);
  XH(drawing);
  if (drawing && LASTPT === 'touch' && !CUR) CUR = {x: plotW() / 2, y: mainEl.clientHeight / 2};
  if (!drawing) CUR = null; CURMOVED = false;
  const nm = TNAME[TOOL] || '';
  const n = NEED[TOOL];
  say('');
  freeze(false); touchMode(); drawLayer.update();
}
function finish() {
  if (!TEMP) return; const d = TEMP; TEMP = null; FIXED = 0;
  if (d.type === 'long' || d.type === 'short') d.pts = posPts(d);
  if (FREE.has(d.type) && d.pts.length < 2) { redraw(); return; }
  if (NEED[d.type] >= 99 && d.pts.length < 2) { redraw(); return; }
  if (isTxt(d.type)) { askText(d, txt => { if (!txt) return; d.text = txt; snapU(); DRAWS().push(d); SEL = d.id; saveDraw(); redraw(); }); }
  else { snapU(); DRAWS().push(d); SEL = d.id; saveDraw(); }
  if (!PREF.keepTool) setTool('cursor'); else { XH(TOOL !== 'cursor' && !FREE.has(TOOL)); }
  redraw();
}
function placeAt(q) {   // 십자선 자리에 점 하나 찍기
  const pt = toPt(q.x, q.y); if (!pt) return;
  if (TEMP && NEED[TOOL] >= 99 && FIXED > 0) { const pv = sp(TEMP.pts[FIXED - 1]), p0 = sp(TEMP.pts[0]);   // 여러 점: 마지막 점 · 첫 점을 다시 누르면 끝
    const near = p => p.x != null && Math.hypot(p.x - q.x, p.y - q.y) < (LASTPT === 'touch' ? 16 : 9);
    if (near(pv) || (FIXED >= 3 && near(p0))) { TEMP.pts.length = FIXED; finish(); return; } }
  if (!TEMP) { TEMP = {id: uid(), type: TOOL, pts: [pt], ...styleOf(TOOL)}; FIXED = 1; }
  else { TEMP.pts[TEMP.pts.length - 1] = pt; FIXED = TEMP.pts.length; }
  if (FIXED >= NEED[TOOL]) { finish(); return; }
  TEMP.pts.push({...pt}); drawLayer.update();
}
function follow(q) {    // 십자선 옮기기 (그리는 중이면 다음 점도 따라옴)
  CUR = q;
  if (TEMP && !FREE.has(TEMP.type) && TEMP.pts.length > FIXED) { const pt = toPt(q.x, q.y); if (pt) TEMP.pts[TEMP.pts.length - 1] = pt; }
  drawLayer.update();
}
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
mainEl.addEventListener('pointerdown', e => {
  if (!FULL || e.button > 0) return; if (e.target.closest && e.target.closest('#selbar,#tin,#lg2,#tblc')) return;
  const q = relQ(e); if (q.x > plotW()) return;
  LASTPT = e.pointerType || 'mouse';
  if (TOOL !== 'cursor') {
    BLOCK = true; e.preventDefault(); e.stopPropagation(); freeze(true);
    if (FREE.has(TOOL)) { const pt = toPt(q.x, q.y); if (!pt) return; TEMP = {id: uid(), type: TOOL, pts: [pt], ...styleOf(TOOL)}; DRAG = {pen: true}; return; }
    if (e.pointerType === 'touch') { TDOWN = {f: q, c: CUR ? {...CUR} : null, moved: false}; DRAG = {touch: true}; return; }
    const had = !!TEMP; CUR = q; placeAt(q); DOWN = q; DRAG = {mk: true, created: !had && !!TEMP}; return;
  }
  const tol = e.pointerType === 'touch' ? 14 : 7, cur = DRAWS().find(d => d.id === SEL);
  let h = null;
  if (cur) { const hh = handles(cur).find(p => p.i >= 0 && Math.hypot(p.x - q.x, p.y - q.y) <= tol + 3); if (hh) h = {d: cur, i: hh.i}; }
  if (!h && !PREF.drawHide) { const d = [...DRAWS()].reverse().find(d => hitOne(d, q, tol)); if (d) h = {d, i: -1}; }
  if (!h) { if (SEL) { SEL = null; redraw(); } return; }
  // 손가락: 아직 선택 안 된 그림 위에서 끌면 차트가 움직이고 (그림이 딸려 오지 않게), 톡 누르면 선택만
  if (e.pointerType === 'touch' && h.d.id !== SEL) { TSEL = {id: h.d.id, x: e.clientX, y: e.clientY}; return; }
  BLOCK = true; e.preventDefault(); e.stopPropagation(); SEL = h.d.id; redraw();
  if (PREF.drawLock || h.d.lock) { say2(h.d.lock ? '🔒 이 그림은 잠겨 있어요 (메뉴의 🔒 를 누르면 풀려요)' : '🔒 그림이 잠겨 있어요 (왼쪽 자물쇠를 누르면 풀려요)'); return; }
  freeze(true);
  DRAG = {d: h.d, i: h.i, q0: q, orig: JSON.parse(JSON.stringify(h.d.pts)), scr: h.d.pts.map(sp), moved: false};
}, true);
['mousedown', 'touchstart'].forEach(ev => mainEl.addEventListener(ev, e => { if (BLOCK) e.stopPropagation(); }, {capture: true, passive: true}));
mainEl.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse' && TOOL !== 'cursor' && !DRAG) { CUR = null; drawLayer.update(); } });
mainEl.addEventListener('pointermove', e => {
  if (!FULL) return; const q = relQ(e);
  if (!DRAG && e.pointerType === 'mouse') mainEl.style.cursor = TOOL !== 'cursor' ? 'none' : !PREF.drawHide && DRAWS().some(d => hitOne(d, q, 6)) ? 'pointer' : '';
  if (TOOL !== 'cursor') {
    if (TEMP && FREE.has(TEMP.type)) { if (DRAG) { const pt = toPt(q.x, q.y), last = sp(TEMP.pts[TEMP.pts.length - 1]); if (pt && Math.hypot(last.x - q.x, last.y - q.y) > 3) TEMP.pts.push(pt); drawLayer.update(); } return; }
    if (DRAG && DRAG.touch && TDOWN) { const dx = q.x - TDOWN.f.x, dy = q.y - TDOWN.f.y;
      if (!TDOWN.moved && Math.hypot(dx, dy) < 8) return; TDOWN.moved = true; CURMOVED = true;
      const b = TDOWN.c || TDOWN.f;   // 십자선이 있으면 손가락이 움직인 만큼만 옮김 (손가락에 가리지 않게)
      follow({x: clamp(b.x + dx, 0, plotW() - 1), y: clamp(b.y + dy, 0, mainEl.clientHeight - 1)}); return; }
    if (e.pointerType !== 'touch') follow({x: Math.min(q.x, plotW() - 1), y: q.y});
    return; }
  if (DRAG && DRAG.d) { const dx = q.x - DRAG.q0.x, dy = q.y - DRAG.q0.y; if (Math.abs(dx) + Math.abs(dy) > 2) DRAG.moved = true; if (!DRAG.moved) return;
    const d = DRAG.d, mv = (k, s) => { const np = toPtRaw(s.x + dx, s.y + dy); if (np) d.pts[k] = np; };
    if (!DRAG.snapped) { snapU(); DRAG.snapped = true; }
    if (DRAG.i < 0) DRAG.scr.forEach((s, k) => mv(k, s));
    else if ((d.type === 'long' || d.type === 'short') && DRAG.i > 0) { const np = toPt(q.x, q.y); if (np) { d.pts[DRAG.i] = {t: np.t, p: np.p}; d.pts[3 - DRAG.i].t = np.t; } }
    else { const np = toPt(q.x, q.y); if (np) d.pts[DRAG.i] = np; }
    redraw(); }
});
function toPtRaw(x, y) { const l = x2l(x), p = candle.coordinateToPrice(y); return l == null || p == null ? null : {t: l2t(l), p: +p.toFixed(D.nd + 3)}; }
let TSEL = null;
window.addEventListener('pointerup', e => {
  if (TSEL) { const t = TSEL; TSEL = null; if (FULL && Math.hypot(e.clientX - t.x, e.clientY - t.y) < 10) { SEL = t.id; redraw(); } }
  const was = DRAG; DRAG = null; setTimeout(() => BLOCK = false, 0);
  if (!FULL || !was) return;
  if (was.touch) { const td = TDOWN; TDOWN = null;
    if (td && !td.moved) {   // 톡: 십자선을 옮겨 두었으면 그 자리에, 아니면 누른 자리에 점
      if (CURMOVED && CUR) placeAt(CUR); else { const q = {x: Math.min(td.f.x, plotW() - 1), y: td.f.y}; follow(q); placeAt(q); }
      CURMOVED = false; }
    freeze(false); return; }
  if (was.pen) { finish(); freeze(false); return; }
  if (was.mk) { const q = relQ(e);
    if (was.created && TEMP && DOWN && Math.hypot(q.x - DOWN.x, q.y - DOWN.y) > 10) placeAt({x: Math.min(q.x, plotW() - 1), y: q.y});   // 누른 채 끌어서 그리기
    freeze(false); return; }
  if (was.d) saveDraw();
  freeze(false);
});
// ---------- 선택한 그림 떠 있는 메뉴 (TradingView 처럼: 색 · 굵기 · 선 종류 · 설정 · 잠금 · 복제 · 삭제) ----------
const selbar = document.getElementById('selbar');
let POP = null;
const LSN = ['실선', '파선', '점선'], LSB = ['solid', 'dashed', 'dotted'];
const NOLINE = ['fib', 'measure', 'long', 'short'];
function selBar() {
  const d = FULL && DRAWS().find(x => x.id === SEL); if (!d) { selbar.style.display = 'none'; POP = null; return; }
  let h = `<button data-p="c" title="색"><span class="cur" style="background:${d.c || '#2962FF'};opacity:${d.op ?? 1}"></span> ▾</button>`;
  if (!NOLINE.includes(d.type) && d.type !== 'text') h += `<button data-p="w" title="굵기">━ ${d.w || 2}px ▾</button><button data-p="s" title="선 종류">${LSN[d.ls || 0]} ▾</button>`;
  if (d.type === 'trend' || d.type === 'ray') h += `<button data-a="ext" title="선 늘리기">${['↔ 늘리기 없음', '→ 오른쪽으로', '⟷ 양쪽으로'][d.ext || 0]}</button>`;
  if (isTxt(d.type)) h += `<button data-a="edit">✎ 글자</button>`;
  h += `<span class="sp"></span><button data-a="set" title="자세한 설정 (그림을 두 번 눌러도 돼요)" aria-label="설정">${svg('gear', 18)}</button><button data-a="lock" title="${d.lock ? '잠금 풀기' : '위치 잠그기'}" aria-label="${d.lock ? '잠금 풀기' : '잠그기'}">${svg(d.lock ? 'lock' : 'unlock', 18)}</button>` +
       `<button data-a="dup" title="복제" aria-label="복제">${svg('copy', 18)}</button><button data-a="del" class="del" title="이 그림 지우기 (Delete 키)" aria-label="삭제">${svg('trash', 18)}삭제</button>`;
  if (POP === 'c') h += `<div class="pop"><div class="pal">${PALETTE.map(c => `<button data-c="${c}" class="${(d.c || '').toUpperCase() === c ? 'on' : ''}" style="background:${c}"></button>`).join('')}</div>
    <div class="row2">직접 <input type="color" data-cc="1" value="${/^#[0-9a-f]{6}$/i.test(d.c || '') ? d.c.toLowerCase() : '#2962ff'}"> 불투명도 <input type="range" min="10" max="100" step="5" data-op="1" value="${Math.round((d.op ?? 1) * 100)}"> <span>${Math.round((d.op ?? 1) * 100)}%</span></div></div>`;
  if (POP === 'w') h += `<div class="pop" style="left:40px">${[1, 2, 3, 4].map(w => `<button class="opt${(d.w || 2) === w ? ' on' : ''}" data-w="${w}"><i style="border-top:${w}px solid #D1D4DC"></i>${w}px</button>`).join('')}</div>`;
  if (POP === 's') h += `<div class="pop" style="left:100px">${[0, 1, 2].map(k => `<button class="opt${(d.ls || 0) === k ? ' on' : ''}" data-ls="${k}"><i style="border-top:2px ${LSB[k]} #D1D4DC"></i>${LSN[k]}</button>`).join('')}</div>`;
  selbar.innerHTML = h; selbar.style.display = 'flex';
}
selbar.addEventListener('pointerdown', e => e.stopPropagation());
selbar.addEventListener('input', e => { const d = DRAWS().find(x => x.id === SEL); if (!d) return; const el = e.target;
  if (el.dataset.op) { d.op = +el.value / 100; el.nextElementSibling.textContent = el.value + '%'; selbar.querySelector('.cur').style.opacity = d.op; }
  else if (el.dataset.cc) { d.c = el.value.toUpperCase(); selbar.querySelector('.cur').style.background = d.c; }
  drawLayer.update(); });
selbar.addEventListener('change', () => { const d = DRAWS().find(x => x.id === SEL); if (!d) return; rememberStyle(d); saveDraw(); });
selbar.addEventListener('click', e => {
  const b = e.target.closest('button'); const d = DRAWS().find(x => x.id === SEL); if (!b || !d) return;
  if (b.dataset.p) { POP = POP === b.dataset.p ? null : b.dataset.p; selBar(); return; }
  snapU();
  if (b.dataset.c) { d.c = b.dataset.c; rememberStyle(d); POP = null; }
  else if (b.dataset.w) { d.w = +b.dataset.w; rememberStyle(d); POP = null; }
  else if (b.dataset.ls != null) { d.ls = +b.dataset.ls; delete d.dash; rememberStyle(d); POP = null; }
  else if (b.dataset.a === 'ext') d.ext = ((d.ext || 0) + 1) % 3;
  else if (b.dataset.a === 'lock') { d.lock = !d.lock; say2(d.lock ? '🔒 이 그림을 잠갔어요' : '🔓 잠금을 풀었어요'); }
  else if (b.dataset.a === 'set') { openDSet(d.id); return; }
  else if (b.dataset.a === 'edit') { askText(d, txt => { if (txt) { d.text = txt; saveDraw(); redraw(); } }, d.text); return; }
  else if (b.dataset.a === 'dup') { const c = JSON.parse(JSON.stringify(d)); c.id = uid(); delete c.lock; c.pts.forEach(p => p.t = l2t(t2l(p.t) + 5)); DRAWS().push(c); SEL = c.id; }
  else if (b.dataset.a === 'del') { ALLDRAW[SYM] = DRAWS().filter(x => x.id !== d.id); SEL = null; say2('지웠어요 (되돌리기로 살릴 수 있어요)'); }
  saveDraw(); redraw();
});
// ---------- 그림 자세한 설정 (두 번 누르거나 ⚙) ----------
const dsetm = document.getElementById('dsetm'), dsetF = document.getElementById('dsetF');
let DSETU = null;
function openDSet(id) {
  const d = DRAWS().find(x => x.id === id); if (!d) return; DSETU = id; SEL = id; POP = null; redraw();
  document.getElementById('dsetT').textContent = `${TNAME[d.type] || '그림'} 설정`;
  let h = `<label>색<input type="color" data-k="c" value="${/^#[0-9a-f]{6}$/i.test(d.c || '') ? d.c.toLowerCase() : '#2962ff'}"></label>
    <label>불투명도 (%)<input type="number" min="10" max="100" step="5" data-k="op" value="${Math.round((d.op ?? 1) * 100)}"></label>`;
  if (!NOLINE.includes(d.type) && d.type !== 'text') h += `<label>굵기<select data-k="w">${[1, 1.5, 2, 3, 4].map(w => `<option ${(d.w || 2) === w ? 'selected' : ''}>${w}</option>`).join('')}</select></label>
    <label>선 종류<select data-k="ls">${LSN.map((n, k) => `<option value="${k}" ${(d.ls || 0) === k ? 'selected' : ''}>${n}</option>`).join('')}</select></label>`;
  if (d.type === 'rect' || d.type === 'chan') h += `<label>배경 진하기 (%)<input type="number" min="0" max="80" step="5" data-k="fill" value="${Math.round((d.fill ?? (d.type === 'rect' ? 0.14 : 0.1)) * 100)}"></label>`;
  if (d.type === 'fib') { const L = Array.isArray(d.flv) && d.flv.length ? d.flv : FIB_DEF;
    h += `<label>레벨 사이 색 띠<input type="checkbox" data-k="fband" ${d.nofband ? '' : 'checked'}></label>
    <label>오른쪽으로 늘리기<input type="checkbox" data-k="fext" ${d.fext ? 'checked' : ''}></label>
    <label>띠 진하기 (%)<input type="number" min="0" max="40" step="2" data-k="fill" value="${Math.round((d.fill ?? 0.1) * 100)}"></label>
    <div style="display:flex;flex-wrap:wrap;gap:6px 10px;font-size:13px;color:#C8CCD8">${FIB_ALL.map(([lv, col]) => `<label style="display:inline-flex;gap:4px;align-items:center"><input type="checkbox" data-k="flv:${lv}" ${L.includes(lv) ? 'checked' : ''}><span style="color:${col};font-weight:800">${lv}</span></label>`).join('')}</div>`; }
  if (d.type === 'trend' || d.type === 'ray') h += `<label>선 늘리기<select data-k="ext">${['없음', '오른쪽으로', '양쪽으로'].map((n, k) => `<option value="${k}" ${(d.ext || 0) === k ? 'selected' : ''}>${n}</option>`).join('')}</select></label>`;
  if (isTxt(d.type)) h += `<label>글자<input type="text" data-k="text" value="${(d.text || '').replace(/"/g, '&quot;')}" style="width:170px"></label>
    <label>글자 크기<select data-k="fs">${[11, 13, 16, 20, 24, 30].map(v => `<option ${(d.fs || 13) === v ? 'selected' : ''}>${v}</option>`).join('')}</select></label>
    <label>배경 상자<input type="checkbox" data-k="bg" ${d.nobg ? '' : 'checked'}></label>`;
  if (d.type === 'hline' || d.type === 'hray') h += `<label>가격<input type="number" step="any" data-k="p0" value="${d.pts[0].p}"></label>
    <label>오른쪽 가격표<input type="checkbox" data-k="lbl" ${d.nolbl ? '' : 'checked'}></label>`;
  if (['trend', 'ray', 'rect', 'fib', 'measure'].includes(d.type)) h += d.pts.map((p, i) => `<label>${i + 1}번 점 가격<input type="number" step="any" data-k="p${i}" value="${p.p}"></label>`).join('');
  if (d.type === 'long' || d.type === 'short') { const pp = posPts(d); h += `<label>진입가<input type="number" step="any" data-k="p0" value="${pp[0].p}"></label>
    <label>손절가<input type="number" step="any" data-k="p1" value="${pp[1].p}"></label><label>목표가<input type="number" step="any" data-k="p2" value="${pp[2].p}"></label>`; }
  h += `<label>위치 잠금<input type="checkbox" data-k="lock" ${d.lock ? 'checked' : ''}></label>`;
  dsetF.innerHTML = h; dsetm.classList.add('show');
}
dsetF.addEventListener('keydown', e => e.stopPropagation());
dsetF.addEventListener('input', e => {
  const d = DRAWS().find(x => x.id === DSETU); if (!d) return; const el = e.target, k = el.dataset.k, v = el.value;
  if (k === 'c') d.c = v.toUpperCase(); else if (k === 'op') d.op = Math.max(0.1, Math.min(1, (+v || 100) / 100));
  else if (k === 'w') d.w = +v; else if (k === 'ls') { d.ls = +v; delete d.dash; } else if (k === 'fill') d.fill = Math.max(0, Math.min(0.8, (+v || 0) / 100));
  else if (k === 'ext') d.ext = +v; else if (k === 'text') d.text = v.slice(0, 80); else if (k === 'fs') d.fs = +v;
  else if (k === 'fband') d.nofband = !el.checked; else if (k === 'fext') d.fext = el.checked;
  else if (k && k.startsWith('flv:')) { const lv = +k.slice(4), L = (Array.isArray(d.flv) && d.flv.length ? d.flv : FIB_DEF).filter(x => x !== lv); if (el.checked) L.push(lv); d.flv = L.sort((a, b) => a - b); }
  else if (k === 'bg') d.nobg = !el.checked; else if (k === 'lbl') d.nolbl = !el.checked; else if (k === 'lock') d.lock = el.checked;
  else if (/^p\d$/.test(k) && isFinite(parseFloat(v))) { if (d.type === 'long' || d.type === 'short') d.pts = posPts(d); d.pts[+k[1]].p = parseFloat(v); }
  redraw();
});
dsetF.addEventListener('change', e => { const d = DRAWS().find(x => x.id === DSETU); if (!d) return; if (['c', 'op', 'w', 'ls'].includes(e.target.dataset.k)) rememberStyle(d); saveDraw(); });
document.getElementById('dsetDef').onclick = () => { const d = DRAWS().find(x => x.id === DSETU); if (!d) return; snapU();
  Object.assign(d, baseStyle(d.type)); ['dash', 'fill', 'fs', 'nobg', 'nolbl', 'ext'].forEach(k => delete d[k]); delete PREF.dstyle[d.type]; savePref(); saveDraw(); redraw(); openDSet(d.id);
  say2('처음 모양으로 되돌렸어요'); };
document.getElementById('dsetDel').onclick = () => { dsetm.classList.remove('show'); SEL = DSETU; delSel(); };
dsetm.addEventListener('click', e => { if (e.target === dsetm) dsetm.classList.remove('show'); });
mainEl.addEventListener('dblclick', e => { if (!FULL || TOOL !== 'cursor' || e.bfLab) return; const q = relQ(e);
  const d = [...DRAWS()].reverse().find(d => hitOne(d, q, 7)); if (d) openDSet(d.id); });
function delSel() { if (!SEL) return; snapU(); ALLDRAW[SYM] = DRAWS().filter(x => x.id !== SEL); SEL = null; saveDraw(); redraw(); }
// 글자 입력 칸
const tin = document.getElementById('tin'), tinI = tin.querySelector('input');
function askText(d, cb, val) {
  const P = sp(d.pts[0]); tin.style.left = Math.max(4, Math.min(mainEl.clientWidth - 260, (P.x || 20))) + 'px'; tin.style.top = Math.max(4, (P.y || 40) - 46) + 'px';
  tin.style.display = 'flex'; tinI.value = val || ''; setTimeout(() => tinI.focus(), 30);
  const done = ok => { tin.style.display = 'none'; tinI.onkeydown = null; tin.querySelector('button').onclick = null; cb(ok ? tinI.value.trim().slice(0, 80) : ''); };
  tinI.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') done(true); if (e.key === 'Escape') done(false); };
  tin.querySelector('button').onclick = () => done(true);
}
tin.addEventListener('pointerdown', e => e.stopPropagation());

// ---------- 왼쪽 도구 줄 (TradingView 처럼 묶음 + 펼침 목록) ----------
const toolsEl = document.getElementById('tools'), fly = document.getElementById('fly');
PREF.lastTool = PREF.lastTool && typeof PREF.lastTool === 'object' && !Array.isArray(PREF.lastTool) ? PREF.lastTool : {};
const tbtn = (html, title, fn) => { const b = document.createElement('button'); b.innerHTML = html; b.title = title; b.setAttribute('aria-label', title);
  b.onclick = e => fn(b, e); toolsEl.appendChild(b); return b; };
const tsep = () => { const s = document.createElement('div'); s.className = 'tsep'; toolsEl.appendChild(s); };
const GROUPS = [
  ['cursor', [['', ['cursor']]]],
  ['lines', [['선', ['trend', 'ray', 'info', 'extl', 'angle', 'hline', 'hray', 'vline', 'cross']], ['채널', ['chan', 'regr', 'flat', 'disj']], ['피치포크', ['pf', 'schiff', 'mschiff', 'inpf']]]],
  ['fib', [['피보나치', ['fib', 'fibext', 'fibch', 'fibtz', 'fibfan', 'fibtime', 'fibcirc', 'fibspiral', 'fibarc', 'fibwedge', 'pitchfan']], ['갠', ['gannbox', 'gannsqf', 'gannsq', 'gannfan']]]],
  ['pattern', [['차트 패턴', ['xabcd', 'cypher', 'hs', 'abcd', 'tripat', 'threedr']], ['엘리어트 파동', ['ew5', 'ewabc', 'ewtri', 'ewwxy', 'ewwxyxz']], ['주기', ['cyclic', 'timecyc', 'sine']]]],
  ['fore', [['예측', ['long', 'short']], ['재기', ['prange', 'drange', 'measure']]]],
  ['shape', [['붓', ['pen', 'hl']], ['화살표', ['arrowmk', 'arrow', 'arrowup', 'arrowdn']], ['도형', ['rect', 'rrect', 'path', 'circle', 'ellipse', 'poly', 'tri', 'arc', 'curve', 'dcurve']]]],
  ['text', [['글자 · 메모', ['text', 'note', 'pnote', 'pin', 'callout', 'comment', 'plabel', 'signpost', 'flag']]]],
  ['ruler', [['', ['measure']]]]];
PREF.favTools = Array.isArray(PREF.favTools) ? PREF.favTools : ['trend', 'hline', 'fib', 'rect'];
const gBtns = [];
const gCur = (g, list) => list.includes(PREF.lastTool[g]) ? PREF.lastTool[g] : list[0];
function openFly(g, secs, b) {
  if (fly.classList.contains('show') && fly.dataset.g === g) { fly.classList.remove('show'); return; }
  fly.dataset.g = g;
  const row = k => `<div class="fi${k === TOOL ? ' on' : ''}" data-k="${k}">${svg(k, 20)}<span class="nm">${TNAME[k] || k}</span>`
    + `<span class="fs${PREF.favTools.includes(k) ? ' on' : ''}" data-fav="${k}" title="즐겨찾는 도구">${PREF.favTools.includes(k) ? '★' : '☆'}</span></div>`;
  fly.innerHTML = secs.map(([t, l]) => (t ? `<div class="fh">${t}</div>` : '') + (l.length ? l.map(row).join('') : '<div class="hint">도구 목록의 ☆ 를 누르면 여기에 모여요</div>')).join('<div class="fsep"></div>');
  const r = b.getBoundingClientRect(), w = wrap.getBoundingClientRect();
  fly.style.left = (r.right - w.left + 4) + 'px'; fly.style.top = '4px'; fly.style.maxHeight = (w.height - 8) + 'px';
  fly.classList.add('show');
  const h = fly.offsetHeight; fly.style.top = Math.max(4, Math.min(r.top - w.top, w.height - h - 4)) + 'px';
  fly.querySelectorAll('.fi').forEach(el => el.onclick = e => { const k = el.dataset.k;
    if (e.target.closest('[data-fav]')) { e.stopPropagation(); PREF.favTools = PREF.favTools.includes(k) ? PREF.favTools.filter(x => x !== k) : PREF.favTools.concat(k); savePref();
      const st = el.querySelector('.fs'); st.classList.toggle('on'); st.textContent = st.classList.contains('on') ? '★' : '☆'; return; }
    if (g !== 'favs') PREF.lastTool[g] = k; savePref(); fly.classList.remove('show'); setTool(k); });
}
GROUPS.forEach(([g, secs]) => {
  const list = secs.flatMap(x => x[1]);
  const b = tbtn('', '', (b, e) => { if (b._lp) { b._lp = false; return; }
    if (list.length > 1 && e.target.closest('.more')) { openFly(g, secs, b); return; }
    fly.classList.remove('show'); const k = gCur(g, list); setTool(TOOL === k && k !== 'cursor' ? 'cursor' : k); });
  b._g = g; b._list = list;
  b._paint = () => { const k = gCur(g, list); b.innerHTML = svg(k) + (list.length > 1 ? '<i class="more"></i>' : ''); b.title = TNAME[k] || k; };
  b._paint(); gBtns.push(b);
  if (list.length > 1) { let tm = null;
    let p0 = null;
    b.addEventListener('pointerdown', e => { clearTimeout(tm); p0 = [e.clientX, e.clientY];
      tm = setTimeout(() => { b._lp = true; try { navigator.vibrate && navigator.vibrate(12); } catch (_) {} openFly(g, secs, b); }, 380); });
    b.addEventListener('pointermove', e => { if (p0 && Math.hypot(e.clientX - p0[0], e.clientY - p0[1]) > 12) clearTimeout(tm); });
    ['pointerup', 'pointercancel'].forEach(ev => b.addEventListener(ev, () => { clearTimeout(tm); p0 = null; }));
    b.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') clearTimeout(tm); });
    b.addEventListener('contextmenu', e => { e.preventDefault(); openFly(g, secs, b); }); }
  if (g === 'cursor' || g === 'text') tsep();
});
function markTools() { gBtns.forEach(b => { const on = b._list.includes(TOOL);
  if (on && b._list.length > 1 && PREF.lastTool[b._g] !== TOOL) { PREF.lastTool[b._g] = TOOL; savePref(); }
  b._paint(); b.classList.toggle('on', on); }); }
document.addEventListener('pointerdown', e => { if (fly.classList.contains('show') && !e.target.closest('#fly,#tools')) fly.classList.remove('show'); }, true);
const flag = (k, ic, on, off) => { const b = tbtn(svg(ic), on, () => { PREF[k] = !PREF[k]; savePref(); b.classList.toggle('on', !!PREF[k]); say2(PREF[k] ? on : off); redraw(); }); b.classList.toggle('on', !!PREF[k]); };
flag('magnet', 'magnet', '자석 켬 — 점이 가까운 시가·고가·저가·종가에 붙어요', '자석 끔');
flag('keepTool', 'keep', '그리기 모드 유지 — 그린 뒤에도 같은 도구가 계속 선택돼요', '그리기 모드 유지 끔');
flag('drawLock', 'lock', '그림 모두 잠금 — 실수로 옮겨지지 않아요', '그림 잠금 풀림');
flag('drawHide', 'eye', '그림 모두 숨김', '그림 보임');
// 확인 창 (휴대폰 앱에서는 브라우저 confirm() 창이 안 뜨고 그냥 '취소'가 되는 경우가 있어 화면 안 창으로)
const askm = document.getElementById('askm');
function askYes(msg, yes, cb) { document.getElementById('askT').textContent = msg; const y = document.getElementById('askY'); y.textContent = yes || '확인';
  y.onclick = () => { askm.classList.remove('show'); cb(); }; document.getElementById('askN').onclick = () => askm.classList.remove('show'); askm.classList.add('show'); }
askm.addEventListener('click', e => { if (e.target === askm) askm.classList.remove('show'); });
tbtn(svg('trash'), '이 종목 그림 모두 지우기', () => { if (!DRAWS().length) { say2('지울 그림이 없어요'); return; }
  askYes(`이 종목에 그린 그림 ${DRAWS().length}개를 모두 지울까요?\n(되돌리기로 살릴 수 있어요)`, '모두 지우기', () => { snapU(); ALLDRAW[SYM] = []; SEL = null; saveDraw(); redraw(); say2('그림을 모두 지웠어요'); }); });
{ const sp2 = document.createElement('div'); sp2.className = 'tsp'; sp2.style.flex = '1 1 auto'; toolsEl.appendChild(sp2);
  const fb = tbtn(svg('favs'), '즐겨찾는 도구', () => openFly('favs', [['즐겨찾는 도구', PREF.favTools.filter(k => TNAME[k])]], fb)); fb.classList.add('favb'); }

// ================= 지표 =================
function wma(a, n) { const o = new Array(a.length).fill(null), den = n * (n + 1) / 2; for (let i = n - 1; i < a.length; i++) { let s = 0; for (let j = 0; j < n; j++) s += a[i - j] * (n - j); o[i] = s / den; } return o; }
const hh = (a, n) => a.map((_, i) => { if (i < n - 1) return null; let m = -Infinity; for (let j = i - n + 1; j <= i; j++) m = Math.max(m, a[j]); return m; });
const ll = (a, n) => a.map((_, i) => { if (i < n - 1) return null; let m = Infinity; for (let j = i - n + 1; j <= i; j++) m = Math.min(m, a[j]); return m; });
const nz = a => a.map(x => x ?? 0);
const mapN = (a, fn) => a.map((x, i) => x == null ? null : fn(x, i));
function rsiA(a, n) { const g = [0], l = [0]; for (let i = 1; i < a.length; i++) { const d = (a[i] ?? 0) - (a[i - 1] ?? 0); g.push(Math.max(d, 0)); l.push(Math.max(-d, 0)); }
  const ag = rma(g, n), al = rma(l, n); return ag.map((x, i) => x == null || al[i] == null ? null : al[i] === 0 ? 100 : 100 - 100 / (1 + x / al[i])); }
function smaN(a, n) { const o = new Array(a.length).fill(null); let s = 0, c = 0; const q = [];
  for (let i = 0; i < a.length; i++) { const x = a[i]; q.push(x); if (x != null) { s += x; c++; } if (q.length > n) { const y = q.shift(); if (y != null) { s -= y; c--; } } if (q.length === n && c === n) o[i] = s / n; } return o; }
function emaN(a, n) { return ema(a, n); }
function psar(st, mx) { const o = new Array(N).fill(null); if (N < 3) return o; let up = C[1] >= C[0], af = st, ep = up ? H[0] : L[0], s = up ? L[0] : H[0];
  for (let i = 1; i < N; i++) { s = s + af * (ep - s);
    if (up) { s = Math.min(s, L[i - 1], i > 1 ? L[i - 2] : L[i - 1]); if (L[i] < s) { up = false; s = ep; ep = L[i]; af = st; } else if (H[i] > ep) { ep = H[i]; af = Math.min(mx, af + st); } }
    else { s = Math.max(s, H[i - 1], i > 1 ? H[i - 2] : H[i - 1]); if (H[i] > s) { up = true; s = ep; ep = H[i]; af = st; } else if (L[i] < ep) { ep = L[i]; af = Math.min(mx, af + st); } }
    o[i] = s; } return o; }
function supertrend(n, m) { const a = rma(tr(), n), up = new Array(N).fill(null), dn = new Array(N).fill(null); let fu = null, fl = null, dir = 1;
  for (let i = 0; i < N; i++) { if (a[i] == null) continue; const mid = (H[i] + L[i]) / 2, bu = mid + m * a[i], bl = mid - m * a[i];
    fu = fu == null || bu < fu || C[i - 1] > fu ? bu : fu; fl = fl == null || bl > fl || C[i - 1] < fl ? bl : fl;
    if (dir === 1 && C[i] < fl) dir = -1; else if (dir === -1 && C[i] > fu) dir = 1;
    if (dir === 1) up[i] = fl; else dn[i] = fu; } return [up, dn]; }
function adx(n) { const pd = [0], md = [0]; for (let i = 1; i < N; i++) { const u = H[i] - H[i - 1], d = L[i - 1] - L[i]; pd.push(u > d && u > 0 ? u : 0); md.push(d > u && d > 0 ? d : 0); }
  const a = rma(tr(), n), P = rma(pd, n), M = rma(md, n), pdi = P.map((x, i) => x == null || !a[i] ? null : 100 * x / a[i]), mdi = M.map((x, i) => x == null || !a[i] ? null : 100 * x / a[i]);
  const dx = pdi.map((x, i) => x == null || mdi[i] == null || x + mdi[i] === 0 ? null : 100 * Math.abs(x - mdi[i]) / (x + mdi[i]));
  const first = dx.findIndex(x => x != null), ad = new Array(N).fill(null); if (first >= 0) { const r = rma(dx.slice(first), n); r.forEach((v, k) => ad[first + k] = v); }
  return [ad, pdi, mdi]; }
function cci(n) { const tp = C.map((c, i) => (H[i] + L[i] + c) / 3), m = sma(tp, n); return tp.map((x, i) => { if (m[i] == null) return null; let md = 0; for (let j = i - n + 1; j <= i; j++) md += Math.abs(tp[j] - m[i]); md /= n; return md ? (x - m[i]) / (0.015 * md) : 0; }); }
function mfi(n) { const tp = C.map((c, i) => (H[i] + L[i] + c) / 3); return tp.map((_, i) => { if (i < n) return null; let p = 0, q = 0;
  for (let j = i - n + 1; j <= i; j++) { const f2 = tp[j] * (V[j] || 0); if (tp[j] > tp[j - 1]) p += f2; else if (tp[j] < tp[j - 1]) q += f2; } return q === 0 ? 100 : 100 - 100 / (1 + p / q); }); }
function obv() { const o = [0]; for (let i = 1; i < N; i++) o.push(o[i - 1] + (C[i] > C[i - 1] ? (V[i] || 0) : C[i] < C[i - 1] ? -(V[i] || 0) : 0)); return o; }
function stochRsi(n, m, k, d) { const r = rsiA(C, n), hi = hh(r.map(x => x ?? -Infinity), m), lo = ll(r.map(x => x ?? Infinity), m);
  const raw = r.map((x, i) => x == null || hi[i] == null || !isFinite(hi[i]) || !isFinite(lo[i]) ? null : hi[i] === lo[i] ? 50 : (x - lo[i]) / (hi[i] - lo[i]) * 100);
  const K = smaN(raw, k), Dd = smaN(K, d); return [K, Dd]; }
function cmf(n) { const mfv = C.map((c, i) => H[i] === L[i] ? 0 : ((c - L[i]) - (H[i] - c)) / (H[i] - L[i]) * (V[i] || 0));
  return C.map((_, i) => { if (i < n - 1) return null; let a = 0, b = 0; for (let j = i - n + 1; j <= i; j++) { a += mfv[j]; b += V[j] || 0; } return b ? a / b : 0; }); }

// 지표 목록 — ov: 가격 위 / 아래 패널 · ps: [키, 이름, 기본값] · cs: 선 색 · calc → [{v: 값}] 또는 {h: 막대}
const IND = {
  sma: {nm: '단순 이동평균 (SMA)', al: 'sma ma moving average 이평 이동평균', cat: 'trend', ov: 1, ps: [['n', '기간', 20]], cs: ['#FFD54F'], desc: '정해진 기간 종가 평균 — 추세 방향',
        calc: p => [{v: sma(C, p.n)}], lab: p => `SMA ${p.n}`},
  ema: {nm: '지수 이동평균 (EMA)', al: 'ema exponential 이평 지수', cat: 'trend', ov: 1, ps: [['n', '기간', 20]], cs: ['#26C6DA'], desc: '최근 가격에 더 무게를 둔 평균선',
        calc: p => [{v: ema(C, p.n)}], lab: p => `EMA ${p.n}`},
  wma: {nm: '가중 이동평균 (WMA)', al: 'wma weighted 이평', cat: 'trend', ov: 1, ps: [['n', '기간', 20]], cs: ['#F06292'], desc: '최근일수록 비중을 크게 한 평균',
        calc: p => [{v: wma(C, p.n)}], lab: p => `WMA ${p.n}`},
  ma5: {nm: '이동평균선 5개 (EMA)', al: 'ma ema 이평 이동평균 이동평균선 5 20 60 120 200 정배열', cat: 'trend', ov: 1, w: 1,
        ps: [['a', '1번 기간', 5], ['b', '2번 기간', 20], ['c', '3번 기간', 60], ['d', '4번 기간', 120], ['e', '5번 기간', 200]],
        cs: ['#FFD54F', '#FF5252', '#66BB6A', '#42A5F5', '#AB47BC'], desc: 'EMA 5·20·60·120·200 다섯 줄을 한 번에 — 색이 모두 달라요',
        calc: p => [{v: ema(C, p.a)}, {v: ema(C, p.b)}, {v: ema(C, p.c)}, {v: ema(C, p.d)}, {v: ema(C, p.e)}], lab: p => `EMA ${p.a}·${p.b}·${p.c}·${p.d}·${p.e}`},
  ma3: {nm: '이동평균 3개 묶음', al: 'ma ribbon 이평 정배열 역배열 5 20 60', cat: 'trend', ov: 1, ps: [['a', '짧은 기간', 5], ['b', '중간 기간', 20], ['c', '긴 기간', 60]], cs: ['#FFD54F', '#26C6DA', '#AB47BC'],
        desc: '짧은·중간·긴 이평 한 번에 — 정배열/역배열 보기', calc: p => [{v: sma(C, p.a)}, {v: sma(C, p.b)}, {v: sma(C, p.c)}], lab: p => `이평 ${p.a}·${p.b}·${p.c}`},
  bb: {nm: '볼린저 밴드', al: 'bollinger bands bb 밴드', cat: 'band', ov: 1, ps: [['n', '기간', 20], ['k', '표준편차 배수', 2]], cs: ['#5B9CFF', '#9AA0B4', '#5B9CFF'], desc: '평균 ± 변동폭 — 밴드 밖은 과열·과매도',
        calc: p => { const m = sma(C, p.n), s = stdev(C, p.n); return [{v: mapN(m, (x, i) => x + p.k * s[i])}, {v: m}, {v: mapN(m, (x, i) => x - p.k * s[i])}]; }, lab: p => `BB ${p.n}, ${p.k}`},
  env: {nm: '엔벨로프', al: 'envelope 엔벨로프 이격 밴드', cat: 'band', ov: 1, ps: [['n', '기간', 20], ['pct', '폭 %', 5]], cs: ['#FF9100', '#9AA0B4', '#FF9100'], desc: '이평선 위아래 일정 % 띠',
        calc: p => { const m = sma(C, p.n); return [{v: mapN(m, x => x * (1 + p.pct / 100))}, {v: m}, {v: mapN(m, x => x * (1 - p.pct / 100))}]; }, lab: p => `엔벨로프 ${p.n}, ${p.pct}%`},
  kc: {nm: '켈트너 채널', al: 'keltner channel kc 채널', cat: 'band', ov: 1, ps: [['n', '기간', 20], ['m', 'ATR 배수', 2]], cs: ['#26A69A', '#9AA0B4', '#26A69A'], desc: 'EMA ± ATR — 추세 돌파 확인',
        calc: p => { const m = ema(C, p.n), a = atr(p.n); return [{v: mapN(m, (x, i) => a[i] == null ? null : x + p.m * a[i])}, {v: m}, {v: mapN(m, (x, i) => a[i] == null ? null : x - p.m * a[i])}]; }, lab: p => `켈트너 ${p.n}, ${p.m}`},
  dc: {nm: '돈치안 채널', al: 'donchian channel 터틀 신고가', cat: 'band', ov: 1, ps: [['n', '기간', 20]], cs: ['#00E676', '#9AA0B4', '#FF5252'], desc: 'N일 최고가·최저가 — 신고가 돌파 매매',
        calc: p => { const a = hh(H, p.n), b = ll(L, p.n); return [{v: a}, {v: mapN(a, (x, i) => (x + b[i]) / 2)}, {v: b}]; }, lab: p => `돈치안 ${p.n}`},
  psar: {nm: '파라볼릭 SAR', al: 'parabolic sar psar 파라볼릭', cat: 'trend', ov: 1, ps: [['st', '가속', 0.02], ['mx', '최대', 0.2]], cs: ['#FFB74D'], desc: '점이 가격 아래면 상승, 위면 하락 추세', dots: 1,
        calc: p => [{v: psar(p.st, p.mx)}], lab: p => `SAR ${p.st}, ${p.mx}`},
  st: {nm: '슈퍼트렌드', al: 'supertrend 슈퍼트렌드 추세', cat: 'trend', ov: 1, ps: [['n', 'ATR 기간', 10], ['m', '배수', 3]], cs: ['#00E676', '#FF5252'], desc: '초록 선 위면 상승, 빨간 선 아래면 하락',
        calc: p => supertrend(p.n, p.m).map(v => ({v})), lab: p => `슈퍼트렌드 ${p.n}, ${p.m}`},
  vwap: {nm: 'VWAP (거래량 가중 평균가)', al: 'vwap 브이왑', cat: 'trend', ov: 1, ps: [], cs: ['#FFD54F'], desc: '분봉 전용 — 그날 평균 매수 단가', calc: () => [{v: vwap()}], lab: () => 'VWAP'},
  rsi: {nm: 'RSI (상대강도지수)', al: 'rsi relative strength 과매수 과매도', cat: 'osc', ps: [['n', '기간', 14], ['hi', '과열선', 70], ['lo', '침체선', 30]], cs: ['#B388FF'], desc: '70 위 과열 · 30 아래 침체',
        calc: p => [{v: rsiA(C, p.n)}], lv: p => [p.hi, p.lo], rg: [0, 100], lab: p => `RSI ${p.n}`},
  macd: {nm: 'MACD', al: 'macd 엠에이씨디 골든크로스', cat: 'osc', ps: [['f', '빠른 선', 12], ['s', '느린 선', 26], ['g', '시그널', 9]], cs: ['#2962FF', '#FF9800'], desc: 'MACD 가 시그널 위로 = 상승 전환',
        calc: p => { const a = ema(C, p.f), b = ema(C, p.s), m = mapN(a, (x, i) => b[i] == null ? null : x - b[i]), g = ema(m, p.g); return [{v: m}, {v: g}, {h: mapN(m, (x, i) => g[i] == null ? null : x - g[i])}]; },
        lab: p => `MACD ${p.f}, ${p.s}, ${p.g}`, nd: 1},
  stoch: {nm: '스토캐스틱', al: 'stochastic 스토캐스틱 slow', cat: 'osc', ps: [['n', '기간', 14], ['k', '%K', 3], ['d', '%D', 3]], cs: ['#26C6DA', '#FF9800'], desc: '80 위 과열 · 20 아래 침체',
        calc: p => { const s = stoch(p.n, p.k, p.d); return [{v: s.K}, {v: s.D}]; }, lv: () => [80, 20], rg: [0, 100], lab: p => `스토캐스틱 ${p.n}, ${p.k}, ${p.d}`},
  srsi: {nm: '스토캐스틱 RSI', al: 'stochastic rsi stochrsi', cat: 'osc', ps: [['n', 'RSI 기간', 14], ['m', '스토캐스틱 기간', 14], ['k', '%K', 3], ['d', '%D', 3]], cs: ['#26C6DA', '#FF9800'],
        desc: 'RSI 를 한 번 더 민감하게', calc: p => stochRsi(p.n, p.m, p.k, p.d).map(v => ({v})), lv: () => [80, 20], rg: [0, 100], lab: p => `Stoch RSI ${p.n}`},
  cci: {nm: 'CCI', al: 'cci commodity channel', cat: 'osc', ps: [['n', '기간', 20]], cs: ['#FFB74D'], desc: '+100 위 강세 · −100 아래 약세', calc: p => [{v: cci(p.n)}], lv: () => [100, -100], lab: p => `CCI ${p.n}`},
  willr: {nm: '윌리엄스 %R', al: 'williams %r willr', cat: 'osc', ps: [['n', '기간', 14]], cs: ['#CE93D8'], desc: '−20 위 과열 · −80 아래 침체',
        calc: p => { const a = hh(H, p.n), b = ll(L, p.n); return [{v: C.map((c, i) => a[i] == null || a[i] === b[i] ? null : (a[i] - c) / (a[i] - b[i]) * -100)}]; }, lv: () => [-20, -80], rg: [-100, 0], lab: p => `%R ${p.n}`},
  adx: {nm: 'ADX · DMI (추세 강도)', al: 'adx dmi di 추세강도', cat: 'osc', ps: [['n', '기간', 14]], cs: ['#FFFFFF', '#00E676', '#FF5252'], desc: 'ADX 25 위 = 추세가 강함 · +DI>−DI 상승',
        calc: p => adx(p.n).map(v => ({v})), lv: () => [25], lab: p => `ADX ${p.n}`},
  atr2: {nm: 'ATR (평균 변동폭)', al: 'atr average true range 변동성', cat: 'vol', ps: [['n', '기간', 14]], cs: ['#FFB74D'], desc: '하루 평균 움직이는 폭 — 손절 폭 정할 때', calc: p => [{v: atr(p.n)}], lab: p => `ATR ${p.n}`, pr: 1},
  obv: {nm: 'OBV (거래량 누적)', al: 'obv on balance volume', cat: 'vol', ps: [], cs: ['#5B9CFF'], desc: '오른 날 거래량 +, 내린 날 − 누적', calc: () => [{v: obv()}], lab: () => 'OBV', fv: 1},
  mfi: {nm: 'MFI (자금 흐름)', al: 'mfi money flow', cat: 'vol', ps: [['n', '기간', 14]], cs: ['#9CCC65'], desc: '거래량 반영 RSI — 80 과열 · 20 침체', calc: p => [{v: mfi(p.n)}], lv: () => [80, 20], rg: [0, 100], lab: p => `MFI ${p.n}`},
  cmf: {nm: 'CMF (차이킨 자금 흐름)', al: 'cmf chaikin money flow', cat: 'vol', ps: [['n', '기간', 20]], cs: ['#26A69A'], desc: '0 위 = 돈이 들어오는 중', calc: p => [{v: cmf(p.n)}], lv: () => [0], lab: p => `CMF ${p.n}`},
  vol2: {nm: '거래량 + 평균', al: 'volume 거래량', cat: 'vol', ps: [['n', '평균 기간', 20]], cs: ['#FFD54F'], desc: '막대 = 거래량 · 선 = 평균 거래량', fv: 1,
        calc: p => [{h: V.map(x => x || 0), vol: 1}, {v: sma(V, p.n)}], lab: p => `거래량 (평균 ${p.n})`},
  mom: {nm: '모멘텀', al: 'momentum 모멘텀', cat: 'osc', ps: [['n', '기간', 10]], cs: ['#4DD0E1'], desc: 'N봉 전보다 얼마나 올랐나', calc: p => [{v: C.map((c, i) => i < p.n ? null : c - C[i - p.n])}], lv: () => [0], lab: p => `모멘텀 ${p.n}`, pr: 1},
  roc: {nm: 'ROC (변화율 %)', al: 'roc rate of change 변화율', cat: 'osc', ps: [['n', '기간', 12]], cs: ['#F06292'], desc: 'N봉 전 대비 몇 % 변했나', calc: p => [{v: C.map((c, i) => i < p.n ? null : (c / C[i - p.n] - 1) * 100)}], lv: () => [0], lab: p => `ROC ${p.n}`},
  disp: {nm: '이격도', al: 'disparity 이격도 이격', cat: 'osc', ps: [['n', '이평 기간', 20]], cs: ['#FFB74D'], desc: '이평선 대비 몇 % 위·아래 (100 = 같음)',
        calc: p => { const m = sma(C, p.n); return [{v: mapN(m, (x, i) => C[i] / x * 100)}]; }, lv: () => [100], lab: p => `이격도 ${p.n}`},
};
const CATN = {ma: '이동평균', trend: '추세', band: '밴드·채널', osc: '모멘텀·오실레이터', vol: '거래량·변동성'};
// ---------- 트레이딩뷰 기본 지표 (추가분) ----------
function rmaN(a, n) { const o = new Array(a.length).fill(null); let p = null, s = 0, c = 0;
  for (let i = 0; i < a.length; i++) { const x = a[i]; if (x == null || !isFinite(x)) { if (p != null) o[i] = p; continue; }
    if (p == null) { s += x; c++; if (c === n) { p = s / n; o[i] = p; } continue; } p = (p * (n - 1) + x) / n; o[i] = p; } return o; }
function wmaN(a, n) { const o = new Array(a.length).fill(null), den = n * (n + 1) / 2;
  for (let i = n - 1; i < a.length; i++) { let s = 0, ok = true; for (let j = 0; j < n; j++) { const x = a[i - j]; if (x == null) { ok = false; break; } s += x * (n - j); } if (ok) o[i] = s / den; } return o; }
const zip = (a, b, fn) => a.map((x, i) => x == null || b[i] == null ? null : fn(x, b[i], i));
const sumN = (a, n) => mapN(smaN(a, n), x => x * n);
const lagN = (a, k) => a.map((_, i) => i - k >= 0 ? a[i - k] : null);
const chg = (a, k = 1) => a.map((x, i) => i < k || x == null || a[i - k] == null ? null : x - a[i - k]);
const HL2 = H.map((h, i) => (h + L[i]) / 2), HLC3 = C.map((c, i) => (H[i] + L[i] + c) / 3);
function stdN(a, n) { const m = smaN(a, n), m2 = smaN(a.map(x => x == null ? null : x * x), n); return zip(m, m2, (x, y) => Math.sqrt(Math.max(0, y - x * x))); }
function hhN(a, n) { return a.map((_, i) => { if (i < n - 1) return null; let m = -Infinity; for (let j = i - n + 1; j <= i; j++) { if (a[j] == null) return null; m = Math.max(m, a[j]); } return m; }); }
function llN(a, n) { return a.map((_, i) => { if (i < n - 1) return null; let m = Infinity; for (let j = i - n + 1; j <= i; j++) { if (a[j] == null) return null; m = Math.min(m, a[j]); } return m; }); }
function linreg(a, n, off = 0) { return a.map((_, i) => { if (i < n - 1) return null; let sx = 0, sy = 0, sxy = 0, sxx = 0;
  for (let k = 0; k < n; k++) { const y = a[i - n + 1 + k]; if (y == null) return null; sx += k; sy += y; sxy += k * y; sxx += k * k; }
  const b = (n * sxy - sx * sy) / (n * sxx - sx * sx), c0 = (sy - b * sx) / n; return c0 + b * (n - 1 - off); }); }
function rciA(a, n) { return a.map((_, i) => { if (i < n - 1) return null; const w = a.slice(i - n + 1, i + 1); if (w.some(x => x == null)) return null;
  const ord = w.map((v, k) => [v, k]).sort((x, y) => y[0] - x[0]); const rk = new Array(n); let k = 0;
  while (k < n) { let e = k; while (e + 1 < n && ord[e + 1][0] === ord[k][0]) e++; for (let m = k; m <= e; m++) rk[ord[m][1]] = (k + e) / 2 + 1; k = e + 1; }
  let d = 0; for (let t = 0; t < n; t++) d += (rk[t] - (n - t)) ** 2; return (1 - 6 * d / (n * (n * n - 1))) * 100; }); }
const pctLevels = a => a;
function tsiA(src, lo, sh) { const m = chg(src), a = m.map(x => x == null ? null : Math.abs(x));
  return zip(ema(ema(m, lo), sh), ema(ema(a, lo), sh), (x, y) => y ? 100 * x / y : 0); }
function adLine() { const o = []; let s = 0; for (let i = 0; i < N; i++) { const r = H[i] - L[i]; s += r ? ((C[i] - L[i]) - (H[i] - C[i])) / r * (V[i] || 0) : 0; o.push(s); } return o; }
function zigzag(dev, depth) { const o = new Array(N).fill(null), pv = []; let dir = 0, ei = 0;
  for (let i = 1; i < N; i++) {
    if (dir >= 0 && H[i] >= H[ei]) { ei = i; if (dir === 0) dir = 1; }
    else if (dir <= 0 && L[i] <= L[ei]) { ei = i; if (dir === 0) dir = -1; }
    if (dir === 1 && L[i] <= H[ei] * (1 - dev / 100) && i - ei >= 1) { pv.push([ei, H[ei]]); dir = -1; ei = i; }
    else if (dir === -1 && H[i] >= L[ei] * (1 + dev / 100) && i - ei >= 1) { pv.push([ei, L[ei]]); dir = 1; ei = i; } }
  pv.push([ei, dir === 1 ? H[ei] : L[ei]]);
  const p2 = pv.filter((p, k) => k === 0 || p[0] - pv[k - 1][0] >= Math.max(1, depth / 4));
  for (let k = 1; k < p2.length; k++) { const [a, va] = p2[k - 1], [b, vb] = p2[k]; for (let i = a; i <= b; i++) o[i] = va + (vb - va) * (i - a) / Math.max(1, b - a); }
  return o; }
function pivotsStd() {   // 분봉: 전날 · 일봉: 전달 · 주/월봉: 전해 고·저·종 → P, R1~3, S1~3
  const key = i => { const d = new Date(D.t[i] * 1000); return D.intraday ? Math.floor(D.t[i] / 86400) : D.tf === '일' ? d.getUTCFullYear() * 12 + d.getUTCMonth() : d.getUTCFullYear(); };
  const out = [[], [], [], [], [], [], []].map(() => new Array(N).fill(null)); let ph = null, pl = null, pc = null, ch = -Infinity, cl = Infinity, cur = null, lv = null;
  for (let i = 0; i < N; i++) { const k = key(i);
    if (k !== cur) { if (cur != null) { ph = ch; pl = cl; pc = C[i - 1]; const P = (ph + pl + pc) / 3;
        lv = [P, 2 * P - pl, P + (ph - pl), ph + 2 * (P - pl), 2 * P - ph, P - (ph - pl), pl - 2 * (ph - P)]; }
      cur = k; ch = -Infinity; cl = Infinity; if (lv) { ch = H[i]; cl = L[i]; continue; } }   // 새 구간 첫 봉은 비워서 선이 이어지지 않게
    ch = Math.max(ch, H[i]); cl = Math.min(cl, L[i]); if (lv) lv.forEach((v, j) => out[j][i] = v); }
  return out; }
function lrChannel(n, k) { const o = [new Array(N).fill(null), new Array(N).fill(null), new Array(N).fill(null)]; n = Math.min(n, N); if (n < 3) return o;
  const s = N - n; let sx = 0, sy = 0, sxy = 0, sxx = 0; for (let j = 0; j < n; j++) { sx += j; sy += C[s + j]; sxy += j * C[s + j]; sxx += j * j; }
  const b = (n * sxy - sx * sy) / (n * sxx - sx * sx), a = (sy - b * sx) / n; let e = 0; for (let j = 0; j < n; j++) e += (C[s + j] - (a + b * j)) ** 2;
  const sd = Math.sqrt(e / n); for (let j = 0; j < n; j++) { const m = a + b * j; o[0][s + j] = m + k * sd; o[1][s + j] = m; o[2][s + j] = m - k * sd; } return o; }
const annual = () => D.tf === '주' ? 365 / 7 : D.tf === '월' ? 12 : 365;
const bbOf = (n, k) => { const m = sma(C, n), s = stdev(C, n); return {m, u: mapN(m, (x, i) => x + k * s[i]), l: mapN(m, (x, i) => x - k * s[i])}; };
const swma = a => a.map((x, i) => i < 3 || [0, 1, 2, 3].some(j => a[i - j] == null) ? null : (a[i] + 2 * a[i - 1] + 2 * a[i - 2] + a[i - 3]) / 6);
const GUP = ['#00E5FF', '#18D3F0', '#30C1E1', '#48AFD2', '#609DC3', '#788BB4', '#FF8A65', '#F47B5C', '#E96C53', '#DE5D4A', '#D34E41', '#C83F38'];

Object.assign(IND, {
  // ── 이동평균
  dema: {nm: '이중 지수 이동평균 (DEMA)', al: 'dema double ema', cat: 'ma', ov: 1, ps: [['n', '기간', 9]], cs: ['#4DD0E1'], desc: 'EMA 의 늦음을 줄인 평균선',
         calc: p => { const e1 = ema(C, p.n), e2 = ema(e1, p.n); return [{v: zip(e1, e2, (a, b) => 2 * a - b)}]; }, lab: p => `DEMA ${p.n}`},
  tema: {nm: '삼중 지수 이동평균 (TEMA)', al: 'tema triple ema', cat: 'ma', ov: 1, ps: [['n', '기간', 9]], cs: ['#80DEEA'], desc: '더 빠르게 따라오는 평균선',
         calc: p => { const e1 = ema(C, p.n), e2 = ema(e1, p.n), e3 = ema(e2, p.n); return [{v: e1.map((a, i) => a == null || e2[i] == null || e3[i] == null ? null : 3 * a - 3 * e2[i] + e3[i])}]; }, lab: p => `TEMA ${p.n}`},
  hma: {nm: '헐 이동평균 (Hull MA)', al: 'hma hull moving average', cat: 'ma', ov: 1, ps: [['n', '기간', 9]], cs: ['#FFEE58'], desc: '부드러우면서 빠른 평균선',
        calc: p => { const a = wmaN(C, Math.max(1, Math.round(p.n / 2))), b = wmaN(C, p.n); return [{v: wmaN(zip(a, b, (x, y) => 2 * x - y), Math.max(1, Math.round(Math.sqrt(p.n))))}]; }, lab: p => `HMA ${p.n}`},
  smma: {nm: '평활 이동평균 (SMMA · RMA)', al: 'smma rma smoothed', cat: 'ma', ov: 1, ps: [['n', '기간', 7]], cs: ['#CE93D8'], desc: '천천히 움직이는 평균선', calc: p => [{v: rmaN(C, p.n)}], lab: p => `SMMA ${p.n}`},
  vwma: {nm: '거래량 가중 이동평균 (VWMA)', al: 'vwma volume weighted moving average', cat: 'ma', ov: 1, ps: [['n', '기간', 20]], cs: ['#FFAB40'], desc: '거래가 많았던 가격에 더 무게',
         calc: p => [{v: zip(sumN(C.map((c, i) => c * (V[i] || 0)), p.n), sumN(V.map(v => v || 0), p.n), (a, b) => b ? a / b : null)}], lab: p => `VWMA ${p.n}`},
  alma: {nm: '아르노 르구 이동평균 (ALMA)', al: 'alma arnaud legoux', cat: 'ma', ov: 1, ps: [['n', '기간', 9], ['off', '오프셋', 0.85], ['sg', '시그마', 6]], cs: ['#69F0AE'], desc: '잡음이 적은 평균선',
         calc: p => { const m = p.off * (p.n - 1), s = p.n / p.sg, w = []; for (let k = 0; k < p.n; k++) w.push(Math.exp(-((k - m) ** 2) / (2 * s * s))); const ws = w.reduce((x, y) => x + y, 0);
           return [{v: C.map((_, i) => { if (i < p.n - 1) return null; let t = 0; for (let k = 0; k < p.n; k++) t += w[k] * C[i - p.n + 1 + k]; return t / ws; })}]; }, lab: p => `ALMA ${p.n}`},
  lsma: {nm: '최소제곱 이동평균 (LSMA)', al: 'lsma least squares linear regression curve 회귀', cat: 'ma', ov: 1, ps: [['n', '기간', 25]], cs: ['#FF80AB'], desc: '회귀선 끝값을 이은 평균선', calc: p => [{v: linreg(C, p.n)}], lab: p => `LSMA ${p.n}`},
  mcg: {nm: '맥기니 다이내믹', al: 'mcginley dynamic', cat: 'ma', ov: 1, ps: [['n', '기간', 14]], cs: ['#B2FF59'], desc: '속도에 맞춰 스스로 조절하는 평균선',
        calc: p => { const o = new Array(N).fill(null); let m = null; for (let i = 0; i < N; i++) { m = m == null ? C[i] : m + (C[i] - m) / (p.n * Math.pow(C[i] / m, 4)); if (i >= p.n - 1) o[i] = m; } return [{v: o}]; }, lab: p => `McGinley ${p.n}`},
  kama: {nm: '적응형 이동평균 (KAMA)', al: 'kama kaufman adaptive moving average', cat: 'ma', ov: 1, ps: [['n', '기간', 10], ['f', '빠른', 2], ['s', '느린', 30]], cs: ['#18FFFF'], desc: '추세 땐 빠르게, 횡보 땐 느리게',
         calc: p => { const o = new Array(N).fill(null), fs = 2 / (p.f + 1), ss = 2 / (p.s + 1); let k = null;
           for (let i = p.n; i < N; i++) { let vol = 0; for (let j = i - p.n + 1; j <= i; j++) vol += Math.abs(C[j] - C[j - 1]); const er = vol ? Math.abs(C[i] - C[i - p.n]) / vol : 0, sc = (er * (fs - ss) + ss) ** 2;
             k = k == null ? C[i] : k + sc * (C[i] - k); o[i] = k; } return [{v: o}]; }, lab: p => `KAMA ${p.n}`},
  macross: {nm: '이동평균 교차 (MA Cross)', al: 'ma cross golden dead cross 골든크로스 데드크로스', cat: 'ma', ov: 1, ps: [['a', '짧은 기간', 9], ['b', '긴 기간', 21]], cs: ['#00E676', '#FF5252'],
            desc: '짧은 선이 긴 선을 위로 뚫으면 골든크로스', calc: p => [{v: sma(C, p.a)}, {v: sma(C, p.b)}], lab: p => `MA Cross ${p.a}·${p.b}`},
  ribbon: {nm: '이동평균 리본', al: 'moving average ribbon 리본 20 50 100 200', cat: 'ma', ov: 1, ps: [['a', '1', 20], ['b', '2', 50], ['c', '3', 100], ['d', '4', 200]], cs: ['#F6E05E', '#F6AD55', '#ED8936', '#E53E3E'],
           desc: '평균선 4개 — 펼쳐지면 추세, 엉키면 횡보', calc: p => [p.a, p.b, p.c, p.d].map(n => ({v: sma(C, n)})), lab: p => `리본 ${p.a}·${p.b}·${p.c}·${p.d}`},
  gmma: {nm: '구피 다중 이동평균 (GMMA)', al: 'guppy multiple moving average gmma', cat: 'ma', ov: 1, ps: [], cs: GUP, desc: '단기 6개 · 장기 6개 EMA 묶음',
         calc: () => [3, 5, 8, 10, 12, 15, 30, 35, 40, 45, 50, 60].map(n => ({v: ema(C, n)})), lab: () => 'GMMA', w: 1},
  median: {nm: '미디언 (중앙값)', al: 'median 중앙값', cat: 'ma', ov: 1, ps: [['n', '기간', 3], ['a', 'ATR 기간', 14], ['m', 'ATR 배수', 2]], cs: ['#FF9100', '#9AA0B4', '#9AA0B4'], desc: '중간값 ± ATR 띠',
           calc: p => { const md = HL2.map((_, i) => { if (i < p.n - 1) return null; const w = HL2.slice(i - p.n + 1, i + 1).sort((x, y) => x - y); return p.n % 2 ? w[(p.n - 1) / 2] : (w[p.n / 2 - 1] + w[p.n / 2]) / 2; }), a = atr(p.a);
             return [{v: md}, {v: zip(md, a, (x, y) => x + p.m * y)}, {v: zip(md, a, (x, y) => x - p.m * y)}]; }, lab: p => `Median ${p.n}`},
  // ── 추세
  alli: {nm: '윌리엄스 앨리게이터', al: 'williams alligator 악어', cat: 'trend', ov: 1, ps: [['j', '턱', 13], ['t', '이빨', 8], ['l', '입술', 5]], cs: ['#2962FF', '#E91E63', '#66BB6A'],
         desc: '세 선이 벌어지면 추세 시작', calc: p => [{v: lagN(rmaN(HL2, p.j), 8)}, {v: lagN(rmaN(HL2, p.t), 5)}, {v: lagN(rmaN(HL2, p.l), 3)}], lab: p => `Alligator ${p.j}·${p.t}·${p.l}`},
  fract: {nm: '윌리엄스 프랙탈', al: 'williams fractals 프랙탈', cat: 'trend', ov: 1, ps: [['n', '좌우 봉 수', 2]], cs: ['#FF5252', '#00E676'], dots: 1, desc: '위 점 = 꼭대기 · 아래 점 = 바닥',
          calc: p => { const up = new Array(N).fill(null), dn = new Array(N).fill(null);
            for (let i = p.n; i < N - p.n; i++) { let u = true, d = true; for (let j = 1; j <= p.n; j++) { if (!(H[i] > H[i - j] && H[i] > H[i + j])) u = false; if (!(L[i] < L[i - j] && L[i] < L[i + j])) d = false; }
              if (u) up[i] = H[i]; if (d) dn[i] = L[i]; } return [{v: up}, {v: dn}]; }, lab: p => `Fractals ${p.n}`},
  zz: {nm: '지그재그', al: 'zig zag zigzag 지그재그 파동', cat: 'trend', ov: 1, ps: [['d', '변동 %', 5], ['n', '최소 봉 수', 10]], cs: ['#FFD54F'], desc: '작은 흔들림을 빼고 큰 파동만', calc: p => [{v: zigzag(p.d, p.n)}], lab: p => `ZigZag ${p.d}%`},
  ckstop: {nm: '샹드 크롤 스톱', al: 'chande kroll stop 손절', cat: 'trend', ov: 1, ps: [['p', 'ATR 기간', 10], ['x', '배수', 1], ['q', '기간', 9]], cs: ['#FF5252', '#00E676'], desc: '빨강 = 매도 쪽 손절선 · 초록 = 매수 쪽 손절선',
           calc: p => { const a = atr(p.p), fh = zip(hh(H, p.p), a, (x, y) => x - p.x * y), fl = zip(ll(L, p.p), a, (x, y) => x + p.x * y); return [{v: hhN(fh, p.q)}, {v: llN(fl, p.q)}]; }, lab: p => `Chande Kroll ${p.p}, ${p.x}, ${p.q}`},
  pivot: {nm: '피봇 포인트 (스탠다드)', al: 'pivot points standard 피봇 지지 저항', cat: 'trend', ov: 1, ps: [], cs: ['#FFD54F', '#FF5252', '#FF7B7B', '#FFA5A5', '#00E676', '#5CF0A0', '#9DF5C6'],
          desc: '분봉은 전날 · 일봉은 전달 · 주/월봉은 전해 고·저·종으로 P · R1~3 · S1~3', calc: () => pivotsStd().map(v => ({v})), lab: () => 'Pivots', w: 1},
  hl52: {nm: '52주 최고·최저', al: '52 week high low 신고가 신저가', cat: 'trend', ov: 1, ps: [['n', '봉 수', 252]], cs: ['#00E676', '#FF5252'], desc: '기간 안 가장 높은·낮은 가격 (일봉 252 = 1년)',
         calc: p => [{v: hh(H, Math.min(p.n, N))}, {v: ll(L, Math.min(p.n, N))}], lab: p => `최고·최저 ${p.n}`},
  // ── 밴드·채널
  lrc: {nm: '선형 회귀 채널', al: 'linear regression channel 회귀 채널', cat: 'band', ov: 1, ps: [['n', '기간', 100], ['k', '표준편차 배수', 2]], cs: ['#5B9CFF', '#FF9800', '#5B9CFF'], desc: '최근 N봉 추세선 ± 흔들림 폭',
        calc: p => lrChannel(p.n, p.k).map(v => ({v})), lab: p => `회귀 채널 ${p.n}`},
  mac: {nm: '이동평균 채널', al: 'moving average channel', cat: 'band', ov: 1, ps: [['n', '기간', 20]], cs: ['#26A69A', '#EF5350'], desc: '고가 평균 · 저가 평균 띠', calc: p => [{v: sma(H, p.n)}, {v: sma(L, p.n)}], lab: p => `MA 채널 ${p.n}`},
  bbpb: {nm: '볼린저 %B', al: 'bollinger %b percent b', cat: 'band', ps: [['n', '기간', 20], ['k', '배수', 2]], cs: ['#26C6DA'], desc: '1 위 = 밴드 위 · 0 아래 = 밴드 아래',
         calc: p => { const b = bbOf(p.n, p.k); return [{v: C.map((c, i) => b.u[i] == null || b.u[i] === b.l[i] ? null : (c - b.l[i]) / (b.u[i] - b.l[i]))}]; }, lv: () => [1, 0.5, 0], lab: p => `%B ${p.n}`},
  bbw: {nm: '볼린저 밴드폭', al: 'bollinger bandwidth bbw 스퀴즈 squeeze', cat: 'band', ps: [['n', '기간', 20], ['k', '배수', 2]], cs: ['#FF9800'], desc: '좁아지면(스퀴즈) 곧 크게 움직일 수 있음',
        calc: p => { const b = bbOf(p.n, p.k); return [{v: b.m.map((m, i) => m == null ? null : (b.u[i] - b.l[i]) / m * 100)}]; }, lab: p => `BBW ${p.n}`},
  bbtrend: {nm: 'BB 트렌드', al: 'bbtrend bollinger trend', cat: 'band', ps: [['a', '짧은', 20], ['b', '긴', 50], ['k', '배수', 2]], cs: ['#26A69A'], desc: '+ 상승 추세 · − 하락 추세 (막대)',
            calc: p => { const s = bbOf(p.a, p.k), l = bbOf(p.b, p.k); return [{h: s.m.map((m, i) => m == null || l.u[i] == null ? null : (Math.abs(s.l[i] - l.l[i]) - Math.abs(s.u[i] - l.u[i])) / m * 100)}]; }, lv: () => [0], lab: p => `BBTrend ${p.a}, ${p.b}`},
  adr: {nm: '평균 하루 범위 (ADR)', al: 'average day range adr', cat: 'vol', ps: [['n', '기간', 14]], cs: ['#FFB74D'], desc: '봉 하나의 평균 고저 폭', pr: 1, calc: p => [{v: sma(H.map((h, i) => h - L[i]), p.n)}], lab: p => `ADR ${p.n}`},
  hv: {nm: '역사적 변동성 (HV)', al: 'historical volatility hv 변동성', cat: 'vol', ps: [['n', '기간', 10]], cs: ['#F06292'], desc: '연 환산 변동성 %',
       calc: p => { const lr = C.map((c, i) => i ? Math.log(c / C[i - 1]) : null); return [{v: mapN(stdN(lr, p.n), x => x * Math.sqrt(annual()) * 100)}]; }, lab: p => `HV ${p.n}`},
  rvi2: {nm: '상대 변동성 지수 (RVI)', al: 'relative volatility index', cat: 'vol', ps: [['n', '표준편차 기간', 10], ['m', '평활', 14]], cs: ['#7E57C2'], desc: '50 위 = 오를 때 변동성이 큼',
         calc: p => { const s = stdev(C, p.n), d = chg(C), up = ema(s.map((x, i) => x == null || d[i] == null ? null : d[i] > 0 ? x : 0), p.m), dn = ema(s.map((x, i) => x == null || d[i] == null ? null : d[i] <= 0 ? x : 0), p.m);
           return [{v: zip(up, dn, (a, b) => a + b ? a / (a + b) * 100 : 50)}]; }, lv: () => [80, 50, 20], rg: [0, 100], lab: p => `RVI ${p.n}`},
  chop: {nm: '초피니스 지수 (횡보 지수)', al: 'choppiness index chop 횡보', cat: 'vol', ps: [['n', '기간', 14]], cs: ['#4DB6AC'], desc: '61.8 위 = 횡보 · 38.2 아래 = 추세',
         calc: p => { const s = sumN(tr(), p.n), a = hh(H, p.n), b = ll(L, p.n); return [{v: s.map((x, i) => x == null || a[i] == null || a[i] === b[i] ? null : 100 * Math.log10(x / (a[i] - b[i])) / Math.log10(p.n))}]; },
         lv: () => [61.8, 38.2], rg: [0, 100], lab: p => `CHOP ${p.n}`},
  mass: {nm: '매스 인덱스', al: 'mass index', cat: 'vol', ps: [['n', '기간', 10]], cs: ['#FF8A65'], desc: '27 넘었다 26.5 아래로 = 반전 가능',
         calc: p => { const sp = H.map((h, i) => h - L[i]), e1 = ema(sp, 9), e2 = ema(e1, 9); return [{v: sumN(zip(e1, e2, (a, b) => b ? a / b : null), p.n)}]; }, lab: p => `Mass ${p.n}`},
  // ── 모멘텀·오실레이터
  ao: {nm: '어썸 오실레이터 (AO)', al: 'awesome oscillator ao', cat: 'osc', ps: [], cs: ['#26A69A'], desc: '0 위 상승 힘 · 막대 색 = 늘어남/줄어듦',
       calc: () => [{h: zip(sma(HL2, 5), sma(HL2, 34), (a, b) => a - b)}], lv: () => [0], lab: () => 'AO'},
  ac: {nm: '가속 오실레이터 (AC)', al: 'accelerator oscillator ac', cat: 'osc', ps: [], cs: ['#26A69A'], desc: 'AO 의 가속도',
       calc: () => { const ao = zip(sma(HL2, 5), sma(HL2, 34), (a, b) => a - b); return [{h: zip(ao, smaN(ao, 5), (a, b) => a - b)}]; }, lv: () => [0], lab: () => 'AC'},
  aroon: {nm: '아룬 (Aroon)', al: 'aroon up down', cat: 'osc', ps: [['n', '기간', 14]], cs: ['#FF9800', '#2962FF'], desc: '주황(위) > 파랑(아래) = 상승 우위',
          calc: p => { const up = new Array(N).fill(null), dn = new Array(N).fill(null);
            for (let i = p.n; i < N; i++) { let hi = i, lo = i; for (let j = i - p.n; j <= i; j++) { if (H[j] >= H[hi]) hi = j; if (L[j] <= L[lo]) lo = j; } up[i] = 100 * (p.n - (i - hi)) / p.n; dn[i] = 100 * (p.n - (i - lo)) / p.n; }
            return [{v: up}, {v: dn}]; }, rg: [0, 100], lab: p => `Aroon ${p.n}`},
  bop: {nm: '힘의 균형 (BOP)', al: 'balance of power bop', cat: 'osc', ps: [], cs: ['#EF5350'], desc: '+ 매수 우위 · − 매도 우위', calc: () => [{v: C.map((c, i) => H[i] === L[i] ? 0 : (c - O[i]) / (H[i] - L[i]))}], lv: () => [0], lab: () => 'BOP'},
  bbp: {nm: '불 베어 파워', al: 'bull bear power elder', cat: 'osc', ps: [['n', '기간', 13]], cs: ['#26A69A'], desc: '+ 매수세 · − 매도세 (막대)',
        calc: p => { const e = ema(C, p.n); return [{h: e.map((x, i) => x == null ? null : H[i] - x + L[i] - x)}]; }, lv: () => [0], lab: p => `BBP ${p.n}`},
  cmo: {nm: '샹드 모멘텀 오실레이터 (CMO)', al: 'chande momentum oscillator cmo', cat: 'osc', ps: [['n', '기간', 9]], cs: ['#4FC3F7'], desc: '+50 과열 · −50 침체',
        calc: p => { const d = chg(C), u = sumN(d.map(x => x == null ? null : Math.max(x, 0)), p.n), w = sumN(d.map(x => x == null ? null : Math.max(-x, 0)), p.n); return [{v: zip(u, w, (a, b) => a + b ? 100 * (a - b) / (a + b) : 0)}]; },
        lv: () => [50, 0, -50], rg: [-100, 100], lab: p => `CMO ${p.n}`},
  crsi: {nm: '코너스 RSI', al: 'connors rsi crsi', cat: 'osc', ps: [['a', 'RSI', 3], ['b', '연속 RSI', 2], ['c', '순위 기간', 100]], cs: ['#2962FF'], desc: '90 위 과열 · 10 아래 침체 (단기 반등)',
         calc: p => { const st = [0]; for (let i = 1; i < N; i++) { const pr = st[i - 1]; st.push(C[i] > C[i - 1] ? (pr > 0 ? pr + 1 : 1) : C[i] < C[i - 1] ? (pr < 0 ? pr - 1 : -1) : 0); }
           const r1 = chg(C).map((x, i) => x == null ? null : x / C[i - 1] * 100), pr = r1.map((x, i) => { if (i < p.c) return null; let c = 0; for (let j = i - p.c; j < i; j++) if (r1[j] != null && r1[j] < x) c++; return c / p.c * 100; });
           const a = rsiA(C, p.a), b = rsiA(st, p.b); return [{v: a.map((x, i) => x == null || b[i] == null || pr[i] == null ? null : (x + b[i] + pr[i]) / 3)}]; }, lv: () => [90, 10], rg: [0, 100], lab: p => `CRSI ${p.a}, ${p.b}, ${p.c}`},
  copp: {nm: '코폭 커브', al: 'coppock curve', cat: 'osc', ps: [['w', 'WMA', 10], ['l', '긴 ROC', 14], ['s', '짧은 ROC', 11]], cs: ['#2962FF'], desc: '0 아래에서 위로 꺾이면 장기 바닥 신호',
         calc: p => { const roc = n => C.map((c, i) => i < n ? null : (c / C[i - n] - 1) * 100); return [{v: wmaN(zip(roc(p.l), roc(p.s), (a, b) => a + b), p.w)}]; }, lv: () => [0], lab: p => `Coppock ${p.w}`},
  dpo: {nm: '추세 제거 가격 오실레이터 (DPO)', al: 'detrended price oscillator dpo', cat: 'osc', ps: [['n', '기간', 21]], cs: ['#43A047'], desc: '추세를 뺀 짧은 사이클', pr: 1,
        calc: p => { const m = sma(C, p.n), k = Math.floor(p.n / 2) + 1; return [{v: C.map((c, i) => i < k || m[i - k] == null ? null : c - m[i - k])}]; }, lv: () => [0], lab: p => `DPO ${p.n}`},
  fisher: {nm: '피셔 변환', al: 'fisher transform', cat: 'osc', ps: [['n', '기간', 9]], cs: ['#2962FF', '#FF6D00'], desc: '두 선 교차 = 전환 신호',
           calc: p => { const a = hh(HL2, p.n), b = ll(HL2, p.n), F = new Array(N).fill(null); let v = 0, f0 = 0;
             for (let i = 0; i < N; i++) { if (a[i] == null) continue; const r = a[i] === b[i] ? 0 : (HL2[i] - b[i]) / (a[i] - b[i]) - 0.5; v = Math.max(-0.999, Math.min(0.999, 0.66 * r + 0.67 * v));
               f0 = 0.5 * Math.log((1 + v) / (1 - v)) + 0.5 * f0; F[i] = f0; } return [{v: F}, {v: lagN(F, 1)}]; }, lv: () => [1.5, 0, -1.5], lab: p => `Fisher ${p.n}`},
  kst: {nm: 'KST (Know Sure Thing)', al: 'know sure thing kst', cat: 'osc', ps: [], cs: ['#009688', '#F44336'], desc: '초록이 빨강 위로 = 상승 전환',
        calc: () => { const roc = n => C.map((c, i) => i < n ? null : (c / C[i - n] - 1) * 100), k = [[10, 10, 1], [15, 10, 2], [20, 10, 3], [30, 15, 4]].map(([r, s, w]) => mapN(smaN(roc(r), s), x => x * w));
          const v = k[0].map((x, i) => k.some(a => a[i] == null) ? null : k[0][i] + k[1][i] + k[2][i] + k[3][i]); return [{v}, {v: smaN(v, 9)}]; }, lv: () => [0], lab: () => 'KST'},
  ppo: {nm: '가격 오실레이터 (PPO)', al: 'percentage price oscillator ppo price oscillator', cat: 'osc', ps: [['f', '빠른', 12], ['s', '느린', 26], ['g', '시그널', 9]], cs: ['#2962FF', '#FF9800'], desc: 'MACD 를 % 로',
        calc: p => { const v = zip(ema(C, p.f), ema(C, p.s), (a, b) => (a - b) / b * 100), g = ema(v, p.g); return [{v}, {v: g}, {h: zip(v, g, (a, b) => a - b)}]; }, lv: () => [0], lab: p => `PPO ${p.f}, ${p.s}, ${p.g}`},
  rvgi: {nm: '상대 활력 지수 (RVGI)', al: 'relative vigor index rvgi rvi', cat: 'osc', ps: [['n', '기간', 10]], cs: ['#008FFF', '#FF0000'], desc: '파랑이 빨강 위로 = 상승 힘',
         calc: p => { const v = zip(sumN(swma(C.map((c, i) => c - O[i])), p.n), sumN(swma(H.map((h, i) => h - L[i])), p.n), (a, b) => b ? a / b : 0); return [{v}, {v: swma(v)}]; }, lv: () => [0], lab: p => `RVGI ${p.n}`},
  rci: {nm: 'RCI (순위 상관 지수)', al: 'rank correlation index rci', cat: 'osc', ps: [['n', '기간', 9]], cs: ['#2962FF'], desc: '+80 과열 · −80 침체', calc: p => [{v: rciA(C, p.n)}], lv: () => [80, 0, -80], rg: [-100, 100], lab: p => `RCI ${p.n}`},
  rcir: {nm: 'RCI 리본', al: 'rci ribbon', cat: 'osc', ps: [['a', '짧은', 10], ['b', '중간', 30], ['c', '긴', 50]], cs: ['#F44336', '#2962FF', '#4CAF50'], desc: 'RCI 3개 — 같이 꺾이면 강한 신호',
         calc: p => [p.a, p.b, p.c].map(n => ({v: rciA(C, n)})), lv: () => [80, -80], rg: [-100, 100], lab: p => `RCI 리본 ${p.a}·${p.b}·${p.c}`},
  smi: {nm: '스토캐스틱 모멘텀 지수 (SMI)', al: 'stochastic momentum index smi', cat: 'osc', ps: [['k', '%K', 10], ['d', '%D', 3], ['e', '시그널', 10]], cs: ['#2962FF', '#FF6D00'], desc: '+40 과열 · −40 침체',
        calc: p => { const a = hh(H, p.k), b = ll(L, p.k), rel = C.map((c, i) => a[i] == null ? null : c - (a[i] + b[i]) / 2), df = a.map((x, i) => x == null ? null : x - b[i]);
          const v = zip(ema(ema(rel, p.d), p.d), ema(ema(df, p.d), p.d), (x, y) => y ? x / (y / 2) * 100 : 0); return [{v}, {v: ema(v, p.e)}]; }, lv: () => [40, -40], lab: p => `SMI ${p.k}, ${p.d}`},
  smio: {nm: 'SMI 에르고딕 지표·오실레이터', al: 'smi ergodic indicator oscillator', cat: 'osc', ps: [['s', '짧은', 5], ['l', '긴', 20], ['g', '시그널', 5]], cs: ['#2962FF', '#FF6D00'], desc: '선 교차 · 막대 = 차이',
         calc: p => { const v = tsiA(C, p.l, p.s), g = ema(v, p.g); return [{v}, {v: g}, {h: zip(v, g, (a, b) => a - b)}]; }, lv: () => [0], lab: p => `SMI Ergodic ${p.s}, ${p.l}`},
  tsi: {nm: '트루 스트렝스 지수 (TSI)', al: 'true strength index tsi', cat: 'osc', ps: [['l', '긴', 25], ['s', '짧은', 13], ['g', '시그널', 13]], cs: ['#2962FF', '#E91E63'], desc: '0 위 상승 · 선 교차 = 전환',
        calc: p => { const v = tsiA(C, p.l, p.s); return [{v}, {v: ema(v, p.g)}]; }, lv: () => [0], lab: p => `TSI ${p.l}, ${p.s}`},
  trix: {nm: 'TRIX', al: 'trix triple exponential', cat: 'osc', ps: [['n', '기간', 18]], cs: ['#F44336'], desc: '0 위 상승 · 0 아래 하락',
         calc: p => { const t = ema(ema(ema(C.map(Math.log), p.n), p.n), p.n); return [{v: mapN(chg(t), x => x * 10000)}]; }, lv: () => [0], lab: p => `TRIX ${p.n}`},
  uo: {nm: '얼티밋 오실레이터', al: 'ultimate oscillator uo', cat: 'osc', ps: [['a', '짧은', 7], ['b', '중간', 14], ['c', '긴', 28]], cs: ['#F44336'], desc: '70 과열 · 30 침체',
       calc: p => { const bp = C.map((c, i) => i ? c - Math.min(L[i], C[i - 1]) : null), t = tr().map((x, i) => i ? x : null), av = n => zip(sumN(bp, n), sumN(t, n), (a, b) => b ? a / b : 0);
         const a = av(p.a), b = av(p.b), c = av(p.c); return [{v: a.map((x, i) => x == null || b[i] == null || c[i] == null ? null : 100 * (4 * x + 2 * b[i] + c[i]) / 7)}]; }, lv: () => [70, 30], rg: [0, 100], lab: p => `UO ${p.a}, ${p.b}, ${p.c}`},
  vortex: {nm: '보텍스 지표', al: 'vortex indicator vi', cat: 'osc', ps: [['n', '기간', 14]], cs: ['#2962FF', '#E91E63'], desc: '파랑(VI+) > 빨강(VI−) = 상승 추세',
           calc: p => { const t = sumN(tr(), p.n), vp = sumN(H.map((h, i) => i ? Math.abs(h - L[i - 1]) : null), p.n), vm = sumN(L.map((l, i) => i ? Math.abs(l - H[i - 1]) : null), p.n);
             return [{v: zip(vp, t, (a, b) => b ? a / b : null)}, {v: zip(vm, t, (a, b) => b ? a / b : null)}]; }, lv: () => [1], lab: p => `Vortex ${p.n}`},
  wcci: {nm: '우디스 CCI', al: 'woodies cci turbo', cat: 'osc', ps: [['n', 'CCI', 14], ['t', '터보', 6]], cs: ['#9C27B0', '#FFC107'], desc: 'CCI + 빠른 터보 CCI',
         calc: p => { const c = cci(p.n); return [{v: c}, {v: cci(p.t)}, {h: c}]; }, lv: () => [100, 0, -100], lab: p => `Woodies CCI ${p.n}, ${p.t}`},
  // ── 거래량
  ad: {nm: '누적/분산 (A/D)', al: 'accumulation distribution ad 매집', cat: 'vol', ps: [], cs: ['#999915'], fv: 1, desc: '오르면 매집 · 내리면 분산', calc: () => [{v: adLine()}], lab: () => 'A/D'},
  chosc: {nm: '차이킨 오실레이터', al: 'chaikin oscillator', cat: 'vol', ps: [['f', '빠른', 3], ['s', '느린', 10]], cs: ['#EC407A'], fv: 1, desc: '0 위 = 매집이 빨라짐',
          calc: p => { const a = adLine(); return [{v: zip(ema(a, p.f), ema(a, p.s), (x, y) => x - y)}]; }, lv: () => [0], lab: p => `Chaikin Osc ${p.f}, ${p.s}`},
  eom: {nm: '이동 용이성 (EOM)', al: 'ease of movement eom emv', cat: 'vol', ps: [['n', '기간', 14]], cs: ['#43A047'], desc: '+ = 적은 거래량으로 쉽게 오름',
        calc: p => [{v: smaN(HL2.map((x, i) => i && V[i] ? 10000 * (x - HL2[i - 1]) * (H[i] - L[i]) / V[i] : null), p.n)}], lv: () => [0], lab: p => `EOM ${p.n}`},
  efi: {nm: '엘더 강도 지수 (EFI)', al: 'elder force index efi', cat: 'vol', ps: [['n', '기간', 13]], cs: ['#F44336'], fv: 1, desc: '0 위 = 사는 힘이 큼', calc: p => [{v: ema(chg(C).map((x, i) => x == null ? null : x * (V[i] || 0)), p.n)}], lv: () => [0], lab: p => `EFI ${p.n}`},
  kvo: {nm: '클링거 오실레이터', al: 'klinger oscillator kvo', cat: 'vol', ps: [['f', '빠른', 34], ['s', '느린', 55], ['g', '시그널', 13]], cs: ['#2962FF', '#43A047'], fv: 1, desc: '선 교차 = 자금 흐름 전환',
        calc: p => { const sv = chg(HLC3).map((x, i) => x == null ? null : x >= 0 ? (V[i] || 0) : -(V[i] || 0)), k = zip(ema(sv, p.f), ema(sv, p.s), (a, b) => a - b); return [{v: k}, {v: ema(k, p.g)}]; }, lv: () => [0], lab: p => `Klinger ${p.f}, ${p.s}`},
  nvol: {nm: '순 거래량 (Net Volume)', al: 'net volume', cat: 'vol', ps: [], cs: ['#2962FF'], fv: 1, desc: '오른 봉 거래량 + · 내린 봉 −', calc: () => [{h: C.map((c, i) => !i ? 0 : c > C[i - 1] ? (V[i] || 0) : c < C[i - 1] ? -(V[i] || 0) : 0)}], lab: () => 'Net Volume'},
  pvt: {nm: '가격 거래량 추세 (PVT)', al: 'price volume trend pvt', cat: 'vol', ps: [], cs: ['#2962FF'], fv: 1, desc: '등락률 × 거래량 누적',
        calc: () => { const o = [0]; for (let i = 1; i < N; i++) o.push(o[i - 1] + (C[i] / C[i - 1] - 1) * (V[i] || 0)); return [{v: o}]; }, lab: () => 'PVT'},
  vo: {nm: '거래량 오실레이터', al: 'volume oscillator', cat: 'vol', ps: [['f', '짧은', 5], ['s', '긴', 10]], cs: ['#2962FF'], desc: '+ = 거래량이 늘어나는 중 (%)',
       calc: p => { const v = V.map(x => x || 0); return [{v: zip(ema(v, p.f), ema(v, p.s), (a, b) => b ? 100 * (a - b) / b : 0)}]; }, lv: () => [0], lab: p => `Volume Osc ${p.f}, ${p.s}`},
});
['sma', 'ema', 'wma', 'ma3'].forEach(k => { if (IND[k]) IND[k].cat = 'ma'; });
IND.ichi2 = {nm: '일목균형표 (선만)', al: 'ichimoku cloud 일목 구름', cat: 'trend', ov: 1, ps: [['a', '전환선', 9], ['b', '기준선', 26], ['c', '선행 B', 52]], cs: ['#29B6F6', '#EF5350', '#66BB6A', '#E57373', '#CE93D8'],
  desc: '전환·기준·선행 A/B·후행 (구름 색칠은 이 앱 전용의 일목균형표)',
  calc: p => { const a = midHL(p.a), b = midHL(p.b), c = midHL(p.c), A = lagN(zip(a, b, (x, y) => (x + y) / 2), p.b), B = lagN(c, p.b), lag = C.map((_, i) => i + p.b < N ? C[i + p.b] : null);
    return [{v: a}, {v: b}, {v: A}, {v: B}, {v: lag}]; }, lab: p => `Ichimoku ${p.a}, ${p.b}, ${p.c}`, w: 1};

// 이 앱 전용 (예전 버튼들을 그대로 켜고 끔)
const APPI = [
  ['score', '바닥/고점 점수', '이 앱이 계산한 바닥·고점 점수 (60↑ 바닥권, 85↑ 고점 경계)', 'pane'],
  ['sr', '매물대 (지지·저항 가격대)', '거래가 많이 몰린 가격대 형광펜 + 오른쪽 분포', 'flag'],
  ['buy', '매수 선 (1~3차 매수 · 손절)', '분석 결과의 분할 매수 가격', 'plan'], ['sell', '매도 선 (1~3차 매도)', '분석 결과의 분할 매도 가격', 'plan'],
  ['sig', '바닥/고점 신호 화살표', '▲바닥 = 바닥 점수 60+ & 반등 봉 · ▼고점 = 고점 점수 60+ & 꺾임 봉 (숫자 = 그 날 점수)', 'mk'], ['ev', '이벤트 (실적·배당·분할)', '실적 = 실적 발표일 · 배당락 = 이 날부터 사면 배당 없음 · 분할 = 주식 분할일', 'mk'],
  ['trend', '자동 추세선', '최근 저점·고점을 이은 지지·저항 추세선', 'ov'], ['ichi', '일목균형표', '구름대 위 = 상승 우위', 'ov'],
];
// 더 많은 조합 — [이름, 한 줄 설명, 지표, 앱 표시(APPI 키)] · 위 추천 카드와 겹치는 것은 두지 않음
const PICKS = [
  ['🚀 돌파 매매', '돈치안 20 · 거래량 급증 + ADX — 박스 위로 뚫는 순간을 볼 때', [['dc', {}], ['vspike', {}], ['adx', {}]]],
  ['🛡 손절 관리', '슈퍼트렌드 · ATR — 들고 있는 종목의 손절선을 정할 때', [['st', {}], ['atr2', {}]]],
  ['📐 이평 정배열', '이평 5·20·60 · 이격도 — 이평 순서와 과열을 볼 때', [['ma3', {}], ['disp', {}]]],
  ['☁ 일목균형표', '구름대 · 전환·기준선 · 후행 스팬 — 큰 흐름과 지지 구름을 볼 때', [], ['ichi']],
  ['🎛 오실레이터 종합', '웨이브 · 자금 흐름 · RSI · 다이버전스를 한 칸에 — 과열·바닥을 한눈에', [['omx', {}]]],
];
// ================= 🧠 전문가 지표 (코인글래스식) — 코인 파생 · 주문 흐름 · 히트맵 · 빠져 있던 기술적 지표 =================
const DX = (() => { const o = {}, dx = D.dx || {};
  Object.keys(dx).forEach(k => { const v = dx[k]; if (!Array.isArray(v) || v.length !== 2 || !Array.isArray(v[1])) return;
    const a = new Array(N).fill(null); v[1].forEach((x, j) => { if (v[0] + j < N) a[v[0] + j] = x; }); o[k] = a; });
  return o; })();
const fsv = v => v == null || !isFinite(v) ? '-' : (v < 0 ? '-' : '+') + fvol(Math.abs(v));
const fpc = d => v => v == null || !isFinite(v) ? '-' : (v > 0 ? '+' : '') + v.toFixed(d) + '%';
const f2 = d => v => v == null || !isFinite(v) ? '-' : v.toFixed(d);
function needOk(def) {
  if (!def.need) return true;
  if (!D.coin) { say2('🪙 코인 차트에서만 볼 수 있어요 (선물 · 거래소 데이터)'); return false; }
  const dx = D.dx || {};
  if (def.need === 'coin') return true;
  if (dx.wait) { say2('🪙 코인 선물 데이터를 받는 중이에요 — 몇 초 뒤 저절로 보여요'); return false; }
  if (dx.none) { say2('🪙 이 코인은 OKX 선물이 없어 볼 수 없어요'); return false; }
  const ok = (Array.isArray(def.need) ? def.need : [def.need]).every(k => DX[k]);
  if (!ok) say2(def.need === 'kp' ? '🇰🇷 이 코인은 업비트 원화 마켓이 없어 김치 프리미엄을 볼 수 없어요' : '이 봉에서는 아직 데이터가 없어요');
  return ok; }
const diff = a => a.map((x, i) => x == null || i === 0 || a[i - 1] == null ? null : x - a[i - 1]);
const cum = a => { let s = null; return a.map(x => x == null ? s : (s = (s || 0) + x)); };
const tkd = () => DX.tb.map((b, i) => b == null || DX.ts[i] == null ? null : b - DX.ts[i]);
// 캔들로 추정한 매수·매도 거래량 (모든 종목) — 종가가 봉의 위쪽일수록 매수 쪽
const vdel = () => C.map((c, i) => { const r = H[i] - L[i]; return r > 0 ? (V[i] || 0) * ((c - L[i]) - (H[i] - c)) / r : 0; });

Object.assign(CATN, {deriv: '🪙 코인 선물 (OI · 펀딩비 · 롱숏)', flow: '🌊 주문 흐름 (CVD · 델타)', heat: '🔥 히트맵'});
Object.assign(IND, {
  // ---- 🔥 히트맵 (가격 위에 색으로) ----
  lqh: {nm: '청산 히트맵 (모델)', al: 'liquidation heatmap 청산 히트맵 coinglass 코인글래스 liq', cat: 'heat', ov: 1, heat: 'lqh', need: 'oi',
    ps: [['s', '세기 (1~5)', 3]], cs: ['#FDE725'], desc: '코인 · 미결제약정이 늘어난 봉마다 10·25·50·100배 레버리지 청산 가격을 쌓아 색칠 — 밝을수록 청산 물량이 몰린 가격 (자석처럼 끌려가기 쉬움)',
    calc: () => [], lab: () => '청산 히트맵'},
  obh: {nm: '호가 히트맵 (실시간 호가 벽)', al: 'liquidity heatmap orderbook 호가 히트맵 유동성 벽 depth', cat: 'heat', ov: 1, heat: 'obh', need: 'coin',
    ps: [], cs: ['#00E5FF'], desc: '코인 · OKX 현물 호가창(위·아래 ±12%)을 10초마다 받아 큰 주문이 쌓인 가격을 띠로 — 초록 = 매수 벽 · 빨강 = 매도 벽',
    calc: () => [], lab: () => '호가 벽'},
  // ---- 🪙 코인 선물 ----
  oi: {nm: '미결제약정 (OI)', al: 'open interest oi 미결제 약정', cat: 'deriv', need: 'oi', ps: [], cs: ['#FFB300'], desc: '코인 · 아직 청산 안 된 선물 계약 총액($) — 가격과 같이 오르면 새 돈이 추세를 밀어 줌', fmt: v => '$' + fvol(v),
    calc: () => [{v: DX.oi}], lab: () => 'OI (OKX USDT 무기한)'},
  oid: {nm: '미결제약정 변화 (OI Delta)', al: 'open interest delta oi change 변화', cat: 'deriv', need: 'oi', ps: [], cs: ['#FFB300'], desc: '코인 · 봉마다 늘어난(+)/줄어든(−) 계약 — 급감 = 청산·포지션 정리', fmt: v => '$' + fsv(v),
    calc: () => [{h: diff(DX.oi)}], lab: () => 'OI 변화'},
  fr: {nm: '펀딩비', al: 'funding rate 펀딩 펀딩비 funding', cat: 'deriv', need: 'fr', ps: [], cs: ['#FF7043'], desc: '코인 · + = 롱이 숏에게 이자(롱 과열) · − = 숏 과열 — 극단이면 반대로 꺾이기 쉬움 (8시간마다)', fmt: fpc(4),
    calc: () => [{h: DX.fr}], lv: () => [0.01, 0, -0.01], lab: () => '펀딩비 %'},
  ls: {nm: '롱/숏 계정 비율', al: 'long short ratio accounts 롱숏 비율 계정', cat: 'deriv', need: 'ls', ps: [], cs: ['#26C6DA'], desc: '코인 · 롱 계정 수 ÷ 숏 계정 수 (개인 심리) — 너무 높으면 개미 롱 쏠림', fmt: f2(2),
    calc: () => [{v: DX.ls}], lv: () => [1], lab: () => '롱/숏 계정'},
  topls: {nm: '상위 트레이더 롱/숏 (계정·포지션)', al: 'top trader long short positions accounts 고래 상위 큰손', cat: 'deriv', need: ['ta', 'tp'], ps: [], cs: ['#AB47BC', '#FFD54F'],
    desc: '코인 · 큰손(상위 트레이더)의 롱/숏 — 보라 = 계정 수 비율 · 노랑 = 포지션 크기 비율', fmt: f2(2),
    calc: () => [{v: DX.ta}, {v: DX.tp}], lv: () => [1], lab: () => '상위 트레이더 롱/숏 (계정 · 포지션)'},
  tkd: {nm: '테이커 매수−매도 (선물)', al: 'taker buy sell delta volume 테이커 매수 매도 델타', cat: 'flow', need: ['tb', 'ts'], ps: [], cs: ['#9AA0B4'],
    desc: '코인 · 시장가로 산 돈 − 판 돈($) — 빨강 = 공격적 매수 우위', fmt: v => '$' + fsv(v), calc: () => [{h: tkd()}], lab: () => '테이커 델타'},
  cvdx: {nm: 'CVD (선물 누적 델타)', al: 'cvd cumulative volume delta futures 누적 델타', cat: 'flow', need: ['tb', 'ts'], ps: [], cs: ['#00E5FF'],
    desc: '코인 · 테이커 델타를 계속 더한 선 — 가격은 오르는데 CVD 가 내리면 힘 빠진 상승', fmt: v => '$' + fsv(v), calc: () => [{v: cum(tkd())}], lab: () => '선물 CVD'},
  tkr: {nm: '테이커 매수/매도 비율', al: 'taker buy sell ratio 테이커 비율', cat: 'flow', need: ['tb', 'ts'], ps: [], cs: ['#66BB6A'], desc: '코인 · 1 위 = 매수 우위', fmt: f2(3),
    calc: () => [{v: DX.tb.map((b, i) => b == null || !DX.ts[i] ? null : b / DX.ts[i])}], lv: () => [1], lab: () => '테이커 매수/매도'},
  cbp: {nm: '코인베이스 프리미엄', al: 'coinbase premium index 코인베이스 프리미엄 미국', cat: 'deriv', need: 'cbp', ps: [], cs: ['#2962FF'],
    desc: '코인 · 코인베이스(미국) 가격이 해외보다 비싼 정도 — + 면 미국 큰손 매수세', fmt: fpc(3), calc: () => [{h: DX.cbp}], lv: () => [0], lab: () => '코인베이스 프리미엄 %'},
  kp: {nm: '김치 프리미엄', al: 'kimchi premium 김프 김치 프리미엄 업비트', cat: 'deriv', need: 'kp', ps: [], cs: ['#EF5350'],
    desc: '코인 · 업비트 원화 가격이 해외(OKX × 원/달러)보다 비싼 정도 — 너무 높으면 국내 과열 · 마이너스(역프)면 국내 공포', fmt: fpc(2), calc: () => [{h: DX.kp}], lv: () => [0], lab: () => '김치 프리미엄 %'},
  fng: {nm: '공포·탐욕 지수 (코인)', al: 'fear greed index 공포 탐욕', cat: 'deriv', need: 'fng', ps: [], cs: ['#FFCA28'],
    desc: '코인 · 0 극단 공포 ~ 100 극단 탐욕 (하루 단위) — 공포에 사고 탐욕에 팔기', fmt: f2(0), calc: () => [{v: DX.fng}], lv: () => [75, 50, 25], rg: [0, 100], lab: () => '공포·탐욕'},
  // ---- 🌊 주문 흐름 (모든 종목 · 캔들로 추정) ----
  vdel: {nm: '거래량 델타 (추정)', al: 'volume delta buy sell 매수 매도 델타 추정', cat: 'flow', ps: [], cs: ['#9AA0B4'],
    desc: '모든 종목 · 봉 안에서 종가 위치로 매수·매도 거래량을 나눈 추정치 — 빨강 = 매수 우위', fmt: fsv, calc: () => [{h: vdel()}], lab: () => '거래량 델타 (추정)'},
  cvd: {nm: 'CVD (누적 거래량 델타 · 추정)', al: 'cvd cumulative volume delta 누적 델타 추정', cat: 'flow', ps: [], cs: ['#00E5FF'],
    desc: '모든 종목 · 거래량 델타를 계속 더한 선 — 가격과 반대로 가면 다이버전스', fmt: fsv, calc: () => [{v: cum(vdel())}], lab: () => 'CVD (추정)'},
  // ---- 빠져 있던 기술적 지표 ----
  kdj: {nm: 'KDJ', al: 'kdj 스토캐스틱 j', cat: 'osc', ps: [['n', '기간', 9], ['a', 'K 평활', 3], ['b', 'D 평활', 3]], cs: ['#FFD54F', '#26C6DA', '#EC407A'], desc: 'K·D 교차 + J(=3K−2D) 로 과열·침체를 빨리',
    calc: p => { const hi = hh(H, p.n), lo = ll(L, p.n); let k = 50, d = 50; const K = [], Dd = [], J = [];
      C.forEach((c, i) => { if (hi[i] == null) { K.push(null); Dd.push(null); J.push(null); return; } const rsv = hi[i] === lo[i] ? 50 : (c - lo[i]) / (hi[i] - lo[i]) * 100;
        k = ((p.a - 1) * k + rsv) / p.a; d = ((p.b - 1) * d + k) / p.b; K.push(k); Dd.push(d); J.push(3 * k - 2 * d); });
      return [{v: K}, {v: Dd}, {v: J}]; }, lv: () => [80, 20], lab: p => `KDJ ${p.n}, ${p.a}, ${p.b}`},
  psy: {nm: '심리선 (PSY)', al: 'psychological line psy 심리도', cat: 'osc', ps: [['n', '기간', 12], ['m', '평균', 6]], cs: ['#FF7043', '#9AA0B4'], desc: 'N봉 중 오른 봉 비율 — 75 위 과열 · 25 아래 침체',
    calc: p => { const up = C.map((c, i) => i && c > C[i - 1] ? 1 : 0), s = sma(up, p.n).map(x => x == null ? null : x * 100); return [{v: s}, {v: smaN(s, p.m)}]; }, lv: () => [75, 25], rg: [0, 100], lab: p => `PSY ${p.n}`},
  vr: {nm: '거래량 비율 (VR)', al: 'volume ratio vr 거래량 비율', cat: 'vol', ps: [['n', '기간', 26]], cs: ['#42A5F5'], desc: '오른 날 거래량 ÷ 내린 날 거래량 ×100 — 70 아래 바닥권 · 300 위 과열',
    calc: p => [{v: C.map((c, i) => { if (i < p.n) return null; let u = 0, d = 0; for (let j = i - p.n + 1; j <= i; j++) { const v = V[j] || 0; if (C[j] > C[j - 1]) u += v; else if (C[j] < C[j - 1]) d += v; else { u += v / 2; d += v / 2; } } return d ? u / d * 100 : null; })}],
    lv: () => [300, 150, 70], lab: p => `VR ${p.n}`},
  cr: {nm: '에너지 지표 (CR)', al: 'cr energy index 중간값', cat: 'osc', ps: [['n', '기간', 26]], cs: ['#AB47BC'], desc: '전날 중간값 대비 오늘 힘 — 40 아래 바닥 · 300 위 과열',
    calc: p => [{v: C.map((_, i) => { if (i < p.n) return null; let a = 0, b = 0; for (let j = i - p.n + 1; j <= i; j++) { const m = (H[j - 1] + L[j - 1]) / 2; a += Math.max(0, H[j] - m); b += Math.max(0, m - L[j]); } return b ? a / b * 100 : null; })}],
    lv: () => [300, 100, 40], lab: p => `CR ${p.n}`},
  brar: {nm: 'BRAR (인기·의욕 지표)', al: 'brar ar br 인기 의욕', cat: 'osc', ps: [['n', '기간', 26]], cs: ['#FFD54F', '#26C6DA'], desc: 'AR = 시가 기준 매수 인기 · BR = 전날 종가 기준 의욕 — 둘 다 50 아래 바닥권',
    calc: p => { const ar = [], br = []; C.forEach((_, i) => { if (i < p.n) { ar.push(null); br.push(null); return; } let a1 = 0, a2 = 0, b1 = 0, b2 = 0;
      for (let j = i - p.n + 1; j <= i; j++) { a1 += H[j] - O[j]; a2 += O[j] - L[j]; b1 += Math.max(0, H[j] - C[j - 1]); b2 += Math.max(0, C[j - 1] - L[j]); }
      ar.push(a2 ? a1 / a2 * 100 : null); br.push(b2 ? b1 / b2 * 100 : null); }); return [{v: ar}, {v: br}]; }, lv: () => [150, 100, 50], lab: p => `BRAR ${p.n}`},
  sqz: {nm: '스퀴즈 모멘텀 (LazyBear)', al: 'squeeze momentum lazybear ttm 스퀴즈', cat: 'osc', ps: [['n', 'BB 기간', 20], ['k', 'KC 배수', 1.5]], cs: ['#9AA0B4'],
    desc: '볼린저가 켈트너 안으로 좁아지면 에너지 응축 → 막대 방향으로 터지기 쉬움', fmt: f2(2),
    calc: p => { const hi = hh(H, p.n), lo = ll(L, p.n), m = sma(C, p.n); const x = C.map((c, i) => hi[i] == null || m[i] == null ? null : c - ((hi[i] + lo[i]) / 2 + m[i]) / 2);
      return [{h: linreg(x.map(v => v ?? 0), p.n).map((v, i) => x[i] == null ? null : v)}]; }, lv: () => [0], lab: p => `Squeeze ${p.n}, ${p.k}`},
  wt: {nm: '웨이브트렌드 (LazyBear)', al: 'wavetrend wave trend lazybear 웨이브', cat: 'osc', ps: [['a', '채널', 10], ['b', '평균', 21]], cs: ['#26C6DA', '#EF5350'],
    desc: '두 선 교차 — +60 위 과열에서 아래로 꺾이면 매도 · −60 아래에서 위로 꺾이면 매수',
    calc: p => { const ap = C.map((c, i) => (H[i] + L[i] + c) / 3), esa = ema(ap, p.a), dd = ema(ap.map((v, i) => esa[i] == null ? null : Math.abs(v - esa[i])), p.a);
      const ci = ap.map((v, i) => esa[i] == null || !dd[i] ? null : (v - esa[i]) / (0.015 * dd[i])), w1 = ema(ci, p.b); return [{v: w1}, {v: smaN(w1, 4)}]; },
    lv: () => [60, 0, -60], lab: p => `WaveTrend ${p.a}, ${p.b}`},
  sd: {nm: '표준편차', al: 'standard deviation stdev 표준편차 변동성', cat: 'vol', ps: [['n', '기간', 20]], cs: ['#FF9800'], desc: '가격이 평균에서 흩어진 정도 — 커지면 변동성 확대', calc: p => [{v: stdev(C, p.n)}], lab: p => `StdDev ${p.n}`},
  bbi: {nm: '불·베어 지수 (BBI)', al: 'bbi bull bear index 다空', cat: 'trend', ov: 1, ps: [], cs: ['#E040FB'], desc: '3·6·12·24 이평 평균 — 가격이 위면 강세',
    calc: () => { const a = sma(C, 3), b = sma(C, 6), c = sma(C, 12), d = sma(C, 24); return [{v: C.map((_, i) => d[i] == null ? null : (a[i] + b[i] + c[i] + d[i]) / 4)}]; }, lab: () => 'BBI'},
});
PICKS.push(['🧲 청산 사냥 (코인)', '청산 히트맵 + 미결제약정 + 펀딩비 — 코인글래스 인기 조합', [['lqh', {}], ['oi', {}], ['fr', {}]]],
           ['🌊 주문 흐름 (코인)', '호가 벽 + 선물 CVD + 테이커 델타', [['obh', {}], ['cvdx', {}], ['tkd', {}]]],
           ['🐋 큰손 따라가기 (코인)', '상위 트레이더 롱숏 + 롱숏 계정 + 코인베이스 프리미엄', [['topls', {}], ['ls', {}], ['cbp', {}]]]);

// ---- 🔥 히트맵 계산 ----
const HEATS = {};
function liqHeat(p) {   // 코인글래스 방식 모델: OI 가 늘어난 봉 = 새 포지션 → 레버리지별 청산 가격에 쌓고, 가격이 지나가면 지움
  const oi = DX.oi; let s = oi.findIndex(x => x != null); if (s < 1) s = 1;
  let lo = Infinity, hi = -Infinity; for (let i = s; i < N; i++) { lo = Math.min(lo, L[i]); hi = Math.max(hi, H[i]); }
  lo *= 0.88; hi *= 1.12; const B = 180, w = (hi - lo) / B, LEV = [[10, .3], [25, .3], [50, .25], [100, .15]];
  const lb = new Float64Array(B), sb = new Float64Array(B), grid = new Float32Array(N * B); let mx = 0; const vals = [];
  for (let i = s; i < N; i++) {
    for (let b = 0; b < B; b++) { const pb = lo + (b + .5) * w; if (pb >= L[i]) lb[b] = 0; if (pb <= H[i]) sb[b] = 0; lb[b] *= 0.997; sb[b] *= 0.997; }
    const d = oi[i] != null && oi[i - 1] != null ? oi[i] - oi[i - 1] : 0;
    if (d > 0) { const ls = DX.ls && DX.ls[i] ? DX.ls[i] / (1 + DX.ls[i]) : 0.5;
      LEV.forEach(([lv, wt]) => { const pl = C[i] * (1 - 1 / lv + 0.005), ps = C[i] * (1 + 1 / lv - 0.005);
        const bl = Math.floor((pl - lo) / w), bs = Math.floor((ps - lo) / w);
        if (bl >= 0 && bl < B) lb[bl] += d * wt * ls; if (bs >= 0 && bs < B) sb[bs] += d * wt * (1 - ls); }); }
    for (let b = 0; b < B; b++) { const v = lb[b] + sb[b]; grid[i * B + b] = v; if (v > 0) vals.push(v); }
  }
  vals.sort((a, b) => a - b); mx = vals.length ? vals[Math.floor(vals.length * (0.995 - (p.s - 3) * 0.02))] || vals[vals.length - 1] : 1;
  return {kind: 'grid', lo, w, B, grid, s, mx};
}
function heatColor(t, a) {   // 보라 → 청록 → 노랑 (코인글래스와 비슷한 색)
  t = Math.max(0, Math.min(1, t)); const st = [[59, 15, 112], [33, 145, 140], [94, 201, 98], [253, 231, 37]]; const x = t * 3, k = Math.min(2, Math.floor(x)), f = x - k;
  const c = st[k].map((v, j) => Math.round(v + (st[k + 1][j] - v) * f)); return `rgba(${c[0]},${c[1]},${c[2]},${a})`; }
let obTimer = null;
async function obPoll() {   // OKX 현물 호가 (브라우저에서 바로 · 10초마다)
  try { const r = await fetch(`https://www.okx.com/api/v5/market/books-full?instId=${D.coin}-USDT&sz=5000`); const j = await r.json(); const b = j.data && j.data[0]; if (!b) return;
    const bid = +b.bids[0][0], ask = +b.asks[0][0], mid = (bid + ask) / 2, k = C[N - 1] / mid;   // 원화 차트면 원화로 바꿈
    const lo = mid * 0.88, hi = mid * 1.12, B = 160, w = (hi - lo) / B, bb = new Float64Array(B), ab = new Float64Array(B);
    b.bids.forEach(([p, s]) => { const i = Math.floor((+p - lo) / w); if (i >= 0 && i < B) bb[i] += +p * +s; });
    b.asks.forEach(([p, s]) => { const i = Math.floor((+p - lo) / w); if (i >= 0 && i < B) ab[i] += +p * +s; });
    const mx = Math.max(...bb, ...ab) || 1;
    if (!obTimer) return;   // 받는 동안 꺼졌으면 다시 그리지 않음
    HEATS.obh = {kind: 'band', lo: lo * k, w: w * k, B, bb, ab, mx, at: new Date()}; overlay.heats = HEATS; overlay.update();
  } catch (e) {} }
function setHeats() {
  const on = new Set(PREF.ind.filter(x => IND[x.id] && IND[x.id].heat && !x.hide).map(x => x.id));
  Object.keys(HEATS).forEach(k => { if (!on.has(k)) delete HEATS[k]; });
  if (on.has('lqh')) { const inst = PREF.ind.find(x => x.id === 'lqh'); if (DX.oi) HEATS.lqh = liqHeat(pOf(inst)); }
  if (on.has('obh') && D.coin) { if (!obTimer) { obPoll(); obTimer = setInterval(obPoll, 10000); } } else if (obTimer) { clearInterval(obTimer); obTimer = null; }
  overlay.heats = HEATS; overlay.update(); }

const POPULAR = ['rsi', 'macd', 'bb', 'ema', 'sma', 'vol2', 'stoch', 'ma3', 'st', 'adx', 'hma', 'vwma', 'pivot', 'ao', 'tsi', 'vortex'];
const pOf = inst => { const o = {}; (IND[inst.id].ps || []).forEach(([k, , dv]) => o[k] = inst.p && inst.p[k] != null && isFinite(inst.p[k]) ? +inst.p[k] : dv); return o; };
const MAPAL = ['#FFD54F', '#FF5252', '#66BB6A', '#42A5F5', '#AB47BC', '#FF9800', '#26C6DA', '#F06292'];
const colOf = (inst, j) => (inst.c && inst.c[j]) ||
  (['ema', 'sma', 'wma'].includes(inst.id) ? MAPAL[Math.max(0, PREF.ind.filter(x => x.id === inst.id).indexOf(inst)) % MAPAL.length]   // 같은 EMA 여러 개 = 모두 다른 색
   : IND[inst.id].cs[j] || IND[inst.id].cs[0] || '#9AA0B4');
let indSeries = [], indPanes = [];
function clearInds() { indSeries.forEach(s => { try { main.removeSeries(s); } catch (e) {} }); indSeries = []; indPanes.forEach(k => removePane(k)); indPanes = []; }
function fmtV(def, v) { return v == null || !isFinite(v) ? '-' : def.fmt ? def.fmt(v) : def.fv ? fvol(v) : def.pr ? f(v) : fx(v, def.nd != null ? D.nd + def.nd : Math.abs(v) >= 1000 ? 0 : 2); }
function applyInds() {
  clearInds();
  PREF.ind.filter(x => IND[x.id]).forEach(inst => {
    const def = IND[inst.id];
    if (def.need && !needOk(def)) return;
    if (def.heat) return;   // 히트맵은 그림 레이어에 (아래 setHeats)
    const p = pOf(inst), out = def.calc(p);
    if (!out.length) return;
    if (def.ov) { if (inst.hide) return; out.forEach((o, j) => { if (!o.v) return;
        const s = main.addLineSeries({...lopt(colOf(inst, j), inst.w || def.w || 1, false), ...(def.dots ? {lineVisible: false, pointMarkersVisible: true, pointMarkersRadius: 1.5} : {})});
        s.setData(ser(o.v)); indSeries.push(s); }); return; }
    const k = 'u:' + inst.u; indPanes.push(k);
    mkPane(k, def.fv ? 90 : 105, ch => { let first = null; const vals = [];
      out.forEach((o, j) => { let s;
        if (o.h) { s = ch.addHistogramSeries({priceLineVisible: false, lastValueVisible: false, ...(o.vol ? {priceFormat: {type: 'volume'}} : def.fmt ? {priceFormat: {type: 'custom', formatter: def.fmt, minMove: 1e-6}} : {})});
          s.setData(o.h.map((v, i) => v == null ? {time: D.t[i]} : {time: D.t[i], value: v, color: o.vol ? (C[i] >= O[i] ? 'rgba(239,83,80,.6)' : 'rgba(41,98,255,.6)') : v >= 0 ? 'rgba(239,83,80,.7)' : 'rgba(41,98,255,.7)'})); }
        else { s = ch.addLineSeries({color: colOf(inst, j), lineWidth: inst.w || 1.5, priceLineVisible: false, ...(o.dot ? {lineVisible: false, pointMarkersVisible: true, pointMarkersRadius: o.dot, lastValueVisible: false, crosshairMarkerVisible: false} : {}), ...(def.pr ? {priceFormat: pf} : def.fv ? {priceFormat: {type: 'volume'}} : def.fmt ? {priceFormat: {type: 'custom', formatter: def.fmt, minMove: 1e-6}} : {})}); s.setData(ser(o.v)); }
        if (!first) first = s; vals.push(o.v || o.h); });
      (def.lv ? def.lv(p) : []).forEach(v => first.createPriceLine({price: v, color: '#5D6378', lineWidth: 1, lineStyle: LC.LineStyle.Dotted, axisLabelVisible: false}));
      if (def.rg) first.applyOptions({autoscaleInfoProvider: () => ({priceRange: {minValue: def.rg[0], maxValue: def.rg[1]}})});
      return {first, val: i => vals[0][i], leg: i => `${def.lab(p)} ` + vals.map((a, j) => `<b style="color:${out[j].h && !out[j].vol ? '#9AA0B4' : colOf(inst, j)}">${fmtV(def, a[i])}</b>`).join(' ')};
    }, () => removeInd(inst.u), () => openSet(inst.u), def.lab(p));
  });
  try { setHeats(); } catch (e) {}
  try { proLayer.update(); } catch (e) {}
  renderLg2(); legends(); try { btnSync(); } catch (e) {}
}
function addInd(id, p) { PREF.ind.push({u: uid(), id, p: p || {}}); savePref(); applyInds(); }
function removeInd(u) { PREF.ind = PREF.ind.filter(x => x.u !== u); savePref(); applyInds(); if (dlg.classList.contains('show')) renderItems(); }
// 가격 위 지표 이름표 (👁 숨기기 · ⚙ 설정 · ✕ 지우기)
const lg2 = document.getElementById('lg2');
function renderLg2() {
  const ovs = PREF.ind.filter(x => IND[x.id] && IND[x.id].ov);   // '지표 N ▾' 칩: 눌러서 이름표를 접고 펼침
  const fold = PREF.lgFold ?? ovs.length >= 4;   // 4개 이상이면 처음엔 접어 둠
  lg2.classList.toggle('fold', !!fold);
  lg2.innerHTML = (ovs.length ? `<div class="lgc"><button data-a="fold" title="지표 이름표 접기/펴기">지표 ${ovs.length} ${fold ? '▸' : '▾'}</button></div>` : '') + ovs.map(inst => { const def = IND[inst.id], p = pOf(inst);
    return `<div class="li${inst.hide ? ' off' : ''}" data-u="${inst.u}"><span style="color:${colOf(inst, 0)}">●</span> <span>${def.lab(p)}</span> <span class="lv"></span>
      <button data-a="eye" title="숨기기/보이기" style="opacity:${inst.hide ? .45 : 1}">${svg('eye', 13)}</button><button data-a="set" title="설정">${svg('gear', 13)}</button><button data-a="del" title="지우기">✕</button></div>`; }).join('');
  legCustom();
}
function legCustom(i) {
  if (!lg2.childElementCount) return; if (i == null) i = N - 1;
  lg2.querySelectorAll('.li').forEach(el => { const inst = PREF.ind.find(x => x.u === el.dataset.u); if (!inst || inst.hide) return;
    const def = IND[inst.id], out = el.__out || (el.__out = def.calc(pOf(inst)));
    el.querySelector('.lv').innerHTML = out.filter(o => o.v).map((o, j) => `<b style="color:${colOf(inst, j)}">${fmtV(def, o.v[i])}</b>`).join(' '); });
}
lg2.addEventListener('click', e => { const b = e.target.closest('button'), row = e.target.closest('.li');
  if (b && b.dataset.a === 'fold') { PREF.lgFold = !lg2.classList.contains('fold'); savePref(); renderLg2(); return; }
  if (!b && row) { const on = !row.classList.contains('act'); lg2.querySelectorAll('.li.act').forEach(x => x.classList.remove('act')); row.classList.toggle('act', on); return; }   // 휴대폰: 이름을 누르면 아이콘 보이기
  if (!b || !row) return; const u = row.dataset.u;
  if (b.dataset.a === 'del') removeInd(u); else if (b.dataset.a === 'set') openSet(u);
  else { const inst = PREF.ind.find(x => x.u === u); if (inst) { inst.hide = !inst.hide; savePref(); applyInds(); } } });
lg2.addEventListener('pointerdown', e => { if (e.target.closest('button')) e.stopPropagation(); }, true);

// 버튼 ↔ ƒx 지표: 같은 지표(같은 기간)가 켜져 있으면 버튼도 켜짐
const sameInd = ([id, p]) => x => x.id === id && Object.entries(p).every(([k, v]) => pOf(x)[k] === v);
function btnSync() {
  document.querySelectorAll('[data-o],[data-p]').forEach(b => { const m = b.dataset.o ? BMAP.ov[b.dataset.o] : BMAP.pane[b.dataset.p];
    if (m) b.classList.toggle('on', PREF.ind.some(sameInd(m))); });
}
function togMapped(m) { const f = sameInd(m);
  if (PREF.ind.some(f)) PREF.ind = PREF.ind.filter(x => !f(x)); else PREF.ind.push({u: uid(), id: m[0], p: m[1]});
  savePref(); applyInds(); btnSync(); }
document.querySelectorAll('[data-o],[data-p]').forEach(b => { const m = b.dataset.o ? BMAP.ov[b.dataset.o] : BMAP.pane[b.dataset.p];
  if (m) b.onclick = () => togMapped(m); });
// ---------- 지표 창 (검색 · 즐겨찾기 · 분류) ----------
const dlg = document.getElementById('dlg'), qEl = document.getElementById('q'), catsEl = document.getElementById('cats'), itemsEl = document.getElementById('items');
let CAT = 'home';
const CATS = [['home', '홈'], ['rec', '추천 세팅'], ['ovl', '차트 위 지표'], ['sub', '하단 보조지표'], ['prem', '★ 프리미엄 지표'], ['all', '지표 전체보기'], ['fav', '즐겨찾기'], ['mine', '내 지표 세트'], ['on', '지금 켠 지표']];
const CAT_ALIAS = {pick: 'rec', pop: 'home', pro: 'prem', app: 'prem'};
function openDlg(cat) { if (cat) CAT = CAT_ALIAS[cat] || cat; dlg.classList.add('show'); qEl.value = ''; renderCats(); renderItems(); if (!MOBILE) setTimeout(() => qEl.focus(), 30); }
// 초성 검색 (예: ㅂㄹㅈ → 볼린저)
const CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';
const choOf = t => [...t].map(ch => { const c = ch.charCodeAt(0) - 0xAC00; return c >= 0 && c < 11172 ? CHO[Math.floor(c / 588)] : ch; }).join('');
const qHit = (hay, q) => { hay = hay.toLowerCase(); if (hay.includes(q)) return true; const qq = q.replace(/\s/g, ''); return /^[ㄱ-ㅎ]+$/.test(qq) && choOf(hay).replace(/\s/g, '').includes(qq); };
// 분류별 켜진 개수
const PRO_IDS = ['lqh', 'obh', 'oi', 'oid', 'fr', 'ls', 'topls', 'cbp', 'kp', 'fng', 'tkd', 'cvdx', 'tkr', 'vdel', 'cvd', 'kdj', 'sqz', 'wt', 'psy', 'cr', 'brar', 'vr', 'sd', 'bbi'];
const onOv = () => PREF.ind.filter(x => IND[x.id] && IND[x.id].ov && !PRO_IDS.includes(x.id)).length + Object.keys(OV).filter(k => PREF.ov[k] && !(OV[k].only === 'intraday' && !D.intraday)).length;
const onSub = () => PREF.ind.filter(x => IND[x.id] && !IND[x.id].ov && !PRO_IDS.includes(x.id)).length + Object.keys(panes).filter(k => PANES[k] && k !== 'score').length;
const onPrem = () => (PREF.auto && PREF.auto.on ? 1 : 0) + (PREF.auto && PREF.auto.pat ? 1 : 0) + PREF.ind.filter(x => PRO_IDS.includes(x.id)).length
  + APPI.filter(a => a[3] !== 'ov' || a[0] === 'trend').filter(a => !(a[3] === 'plan' && !D.lines.some(l => l.g === a[0])) && !(a[0] === 'ev' && !D.ev.length) && appOn(a)).length;
// 용도별 추천 세팅 (지표 + 실시간 자동에서 그릴 것)
// 규칙: 역할마다 1개 (추세 1 · 모멘텀 1 · 거래량/수급 1 · 가격대 자동 1~2) · 차트 위 지표 4개 이하 · 아래 칸 1개 이하 · 표는 접힌 칩
// [이름, 색, 한 줄 설명(무엇을 · 언제), 지표, 자동 분석, AI 차트패턴, 앱 표시(APPI 키)]
const RECS = [
  ['단타', '#F57C00', 'VWAP · 전일 고·저 · 거래량 급증 + 스토캐스틱 RSI — 분봉에서 오늘 안에 사고팔 때', [['vwap', {}], ['pdhl', {}], ['vspike', {}], ['srsi', {}]], ['sr'], false],
  ['스윙', '#2962FF', 'EMA 20·60 · 시장 구조 + RSI(다이버전스) — 며칠~몇 주 들고 갈 자리를 찾을 때', [['ema', {n: 20}], ['ema', {n: 60}], ['smc', {}], ['div', {}], ['rsi', {}]], ['trend', 'sr', 'fib'], false],
  ['추세', '#00A86B', '추세 구름 · 슈퍼트렌드 + ADX · 다중 시간대 칩 — 오르는 종목을 계속 들고 갈지 볼 때', [['tcloud', {}], ['st', {}], ['mtf', {}], ['adx', {}]], ['trend', 'chan'], false],
  ['바닥 찾기', '#8E24AA', '볼린저 · 지지·저항 존 · 바닥 신호 화살표 + RSI(다이버전스) — 많이 빠진 자리에서 반등을 노릴 때', [['bb', {}], ['srz', {}], ['div', {}], ['rsi', {}]], ['sr', 'fib'], true, ['sig']],
  ['신호 + 목표가', '#C62828', '신호 합의 화살표 · 목표가/손절가 · 성적표 칩 — 들어갈 자리와 나갈 가격을 정할 때 (참고용)', [['sig', {}], ['tgt', {}], ['bt', {}]], ['sr'], false],
  ['스마트머니 (SMC)', '#6A1B9A', '시장 구조 · 오더블록 · 유동성 지도 · 비싼·싼 구간 + FVG · 다중 시간대 칩 — 큰손이 노리는 가격대를 볼 때', [['smc', {}], ['obx', {}], ['liq', {}], ['pdz', {}], ['mtf', {}]], ['fvg'], false],
  ['거래량 분석', '#00838F', '거래량 프로필 · 앵커드 VWAP · 거래량 급증 + OBV — 거래가 몰린 가격과 돈의 흐름을 볼 때', [['vprof', {}], ['avwap', {}], ['vspike', {}], ['obv', {}]], [], false],
];
const SETV = 2;   // 조합 구성 버전 — 예전 구성으로 '적용됨'이었던 조합도 그대로 적용됨으로 보이고, 누르면 그때 켰던 것만 꺼짐

// 추천 조합 (위 카드 RECS + 더 많은 조합 PICKS) — 모두 같은 규칙: 켜기는 더하기 · 다시 누르면 그 조합이 켰던 것만 끔
let SET_UNDO = null;   // 방금 지운 세트 (8초 동안 되돌리기)
const SETS = () => RECS.map(r => ({key: 'r:' + r[0], nm: r[0], inds: r[3], auto: r[4], pat: r[5], app: r[6] || []}))
  .concat(PICKS.map(p => ({key: 'p:' + p[0], nm: p[0].replace(/^[^\w가-힣]+\s*/, ''), inds: p[2], auto: [], pat: false, app: p[3] || []})))
  .concat(PREF.sets.map(s => ({key: 'm:' + s.id, nm: s.nm, inds: s.ind.map(x => [x.id, x.p || {}, x.c]), auto: [], pat: false})));   // 내 지표 세트 (색까지)
const setOf = key => SETS().find(x => x.key === key);
const specHit = (x, [id, pp]) => x.id === id && Object.entries(pp || {}).every(([k, v]) => x.p && x.p[k] === v);
// 켜짐 = 그 조합의 지표가 지금 모두 켜져 있음 (+ 자동 분석 항목도 켜져 있음)
const appKOn = k => { const a = APPI.find(x => x[0] === k); return !!a && appOn(a); };
const setOn = S => { const inds = S.inds.filter(([id]) => IND[id]), app = S.app || []; if (!inds.length && !app.length) return false;
  const rec = PREF.setAdd && PREF.setAdd[S.key];   // 예전 구성으로 켰던 조합: 그때 켠 지표가 남아 있으면 '적용됨'
  if (rec && rec.v !== SETV && !rec.left && (rec.u || []).some(u => PREF.ind.some(x => x.u === u))) return true;
  return inds.every(sp => PREF.ind.some(x => specHit(x, sp))) && app.every(appKOn) && (!S.auto.length || (PREF.auto.on && S.auto.every(a => PREF.auto[a]))) && (!S.pat || PREF.auto.pat); };
function toggleSet(key) { const S = setOf(key); if (!S) return; PREF.setAdd = PREF.setAdd || {};
  if (setOn(S)) {   // 끄기: 이 조합이 켰던 것만 · 다른 켜진 조합이 쓰는 건 남김
    const rec = PREF.setAdd[key] || {u: [], a: [], pat: false, score: false}, others = SETS().filter(o => o.key !== key && setOn(o));
    PREF.ind = PREF.ind.filter(x => !(rec.u || []).includes(x.u) || others.some(o => o.inds.some(sp => specHit(x, sp))));
    (rec.a || []).forEach(a => { if (!others.some(o => o.auto.includes(a))) PREF.auto[a] = false; });
    if (rec.pat && !others.some(o => o.pat)) PREF.auto.pat = false;
    if (rec.on && !others.some(o => o.auto.length)) PREF.auto.on = false;
    if (rec.score && panes.score && !others.some(o => o.score)) togglePane('score', false);
    (rec.app || []).forEach(k => { if (appKOn(k) && !others.some(o => (o.app || []).includes(k))) toggleApp(k); });
    const left = (rec.u || []).filter(u => PREF.ind.some(x => x.u === u));   // 다른 조합이 같이 써서 남긴 것은 기록 유지 → 나중에 끌 수 있음
    if (left.length) PREF.setAdd[key] = {...rec, u: left, a: [], pat: false, score: false, on: false, app: [], left: 1}; else delete PREF.setAdd[key]; savePref(); applyInds(); autoRefresh();
    const keep = others.filter(o => o.inds.some(sp => S.inds.some(q => q[0] === sp[0])));
    say2(setOn(S) && keep.length ? `'${S.nm}' 지표는 켜져 있는 '${keep[0].nm}' 조합이 같이 써서 남겨 두었어요` : `'${S.nm}' 조합을 껐어요`); return; }
  // 켜기: 빠진 것만 더함 (이미 켠 지표 · 다른 조합은 그대로)
  const rec = {u: [], a: [], pat: false, score: false, on: false, app: [], ...(PREF.setAdd[key] || {}), v: SETV}; delete rec.left;
  S.inds.filter(([id]) => IND[id]).forEach(sp => { if (PREF.ind.some(x => specHit(x, sp))) return; const u = uid(); PREF.ind.push({u, id: sp[0], p: {...(sp[1] || {})}, ...(sp[2] ? {c: sp[2].slice()} : {})}); rec.u.push(u); });
  if (S.auto.length) { if (!PREF.auto.on) { PREF.auto.on = true; rec.on = true; } S.auto.forEach(a => { if (!PREF.auto[a]) { PREF.auto[a] = true; rec.a.push(a); } }); }
  if (S.pat && !PREF.auto.pat) { PREF.auto.pat = true; rec.pat = true; }
  if (S.score && D.bot.length && !panes.score) { togglePane('score', true); rec.score = true; }
  (S.app || []).forEach(k => { if (!appKOn(k)) { toggleApp(k); rec.app.push(k); } });
  PREF.setAdd[key] = rec; savePref(); applyInds(); autoRefresh();
  say2(key === 'r:단타' && !D.intraday ? '단타는 분봉이 좋아요 · 카드의 5분봉 버튼' : `'${S.nm}' 조합을 켰어요 · 다시 누르면 꺼져요`); }
const setBtn = key => { const S = setOf(key), on = S && setOn(S); return `<button class="btn${on ? ' p' : ''}">${on ? '✓ 적용됨' : '적용'}</button>`; };
function applyRec(k) { const r = RECS[k]; if (r) toggleSet('r:' + r[0]); }
// 빠른 지표 (알약 버튼으로 여러 개 이어서 켜고 끔)
const QUICK = () => [
  ['자동 분석', [['auto', '실시간 자동', '추세선·지지/저항 한 번에'], ['pat', 'AI 차트패턴', '쌍바닥·삼각수렴 등'], ['app:sr', '매물대', '거래 많이 된 가격'], ['app:trend', '자동 추세선', '꼭짓점 이어 긋기'], ['app:score', '바닥/고점 점수', '이 앱의 점수']]],
  ['★ 프리미엄 분석', [['ind:sig', '신호 합의 화살표'], ['ind:tgt', '목표가·손절가'], ['ind:smc', '시장 구조 BOS'], ['ind:div', '다이버전스'], ['ind:liq', '유동성 지도'], ['ind:mtf', '다중 시간대 표'],
    ['ind:srz', '지지·저항 존'], ['ind:conf', '겹침 점수'], ['ind:vspike', '거래량 급증'], ['ind:tcloud', '추세 구름'], ['ind:chex', '샹들리에 손절'], ['ind:pdz', '비싼·싼 구간'],
    ['ind:sess', '세션 고·저'], ['ind:sqz', '스퀴즈 모멘텀'], ['ind:rev', '반전 점수'], ['ind:bt', '신호 성적표'], ['ind:whale', '고래 누적'], ['ind:sigp', '합의 점수 막대'],
    ['ind:omx', '오실레이터 모음'], ['ind:fcr', '예상 범위'], ['ind:obx', '오더블록 정밀'], ['ind:vprof', '거래량 프로필'], ['ind:harm', '하모닉 패턴'], ['ind:gapst', '갭 메움 통계']]],
  ['이동평균', [['ind:ema', 'EMA'], ['ind:sma', 'SMA'], ['ind:ma5', '이평선 5개'], ['ind:hma', '헐 이평 (HMA)'], ['ind:vwma', 'VWMA'], ['ind:kama', 'KAMA'], ['ind:alma', 'ALMA'], ['ind:ribbon', '이평 리본']]],
  ['밴드 · 채널', [['ind:bb', '볼린저 밴드'], ['ind:kc', '켈트너 채널'], ['ind:dc', '돈치안 채널'], ['ind:lrc', '회귀 채널'], ['ind:env', '엔벨로프'], ['ind:atrb', 'ATR 밴드']]],
  ['추세 · 가격 레벨', [['ind:vwap', 'VWAP'], ['ind:avwap', '앵커드 VWAP'], ['ind:st', '슈퍼트렌드'], ['ind:ichi2', '일목균형표'], ['ind:psar', '파라볼릭 SAR'], ['ind:pivot', '피봇 포인트'], ['ind:pdhl', '전일·전주 고저'], ['ind:zz', '지그재그']]],
  ['모멘텀 · 과열/침체', [['ind:rsi', 'RSI'], ['ind:macd', 'MACD'], ['ind:stoch', '스토캐스틱'], ['ind:srsi', '스토캐스틱 RSI'], ['ind:cci', 'CCI'], ['ind:willr', '윌리엄스 %R'], ['ind:adx', 'ADX · DMI'], ['ind:ao', '어썸 오실레이터']]],
  ['거래량', [['ind:vol2', '거래량 + 평균'], ['ind:obv', 'OBV'], ['ind:mfi', 'MFI'], ['ind:cmf', 'CMF'], ['ind:rvol', '상대 거래량'], ['ind:vdel', '매수·매도 거래량'], ['ind:ad', 'A/D 라인'], ['ind:pvo', 'PVO']]],
  ['변동성', [['ind:atr2', 'ATR'], ['ind:hv', '역사적 변동성'], ['ind:chop', '횡보 지수'], ['ind:adr', '하루 범위 ADR'], ['ind:sd', '표준편차'], ['ind:ulcer', '얼서 지수']]],
  ...(D.coin ? [['고래 · 코인 선물', [['ind:oi', '미결제약정'], ['ind:fr', '펀딩비'], ['ind:ls', '롱숏 비율'], ['ind:cvdx', 'CVD'], ['ind:lqh', '청산 히트맵']]]] : [])];
const pillOn = k => k === 'auto' ? !!PREF.auto.on : k === 'pat' ? !!PREF.auto.pat : k.startsWith('ind:') ? cnt(k.slice(4)) > 0
  : (() => { const a = APPI.find(x => x[0] === k.slice(4)); return !!a && appOn(a); })();
const pillOk = k => !k.startsWith('ind:') ? !(k === 'app:score' && !D.bot.length) : !!IND[k.slice(4)] && !(k === 'ind:vwap' && !D.intraday);
const pill = ([k, nm, sd]) => { const on = pillOn(k), id = k.startsWith('ind:') ? k.slice(4) : null, d = id ? IND[id] : null;
  const gear = k === 'auto' ? `<i class="gear" data-aset="1" title="설정">${svg('gear', 14)}</i>` : on && d && (d.ps || []).length ? `<i class="gear" data-pset="${id}" title="설정">${svg('gear', 14)}</i>` : '';
  return `<button class="ipill${on ? ' on' : ''}${d && (d.pro || PRO_IDS.includes(id)) ? ' pro' : ''}" data-pill="${k}" title="${esc(d ? d.desc : sd || '')}"><b>${nm}</b><small>${esc(sd || (d && d.sd) || (d ? d.nm : ''))}</small>${gear}</button>`; };
function homeHtml() {
  const tot = onOv() + onSub() + onPrem();
  return `<div class="hmc"><button class="hcard" data-go="rec"><b>추천 세팅</b><span>용도별 ${RECS.length}가지</span></button>
    <button class="hcard" data-go="ovl"><b>차트 위 지표</b><span>이평·볼린저처럼 가격 위 · 켜짐 <i class="n">${onOv()}</i></span></button>
    <button class="hcard" data-go="sub"><b>하단 보조지표</b><span>RSI처럼 차트 아래 칸 · 켜짐 <i class="n">${onSub()}</i></span></button>
    <button class="hcard prem" data-go="prem"><b>★ 프리미엄 지표</b><span>실시간 자동 · AI 차트패턴 · 전문가 · 켜짐 <i class="n">${onPrem()}</i></span></button></div>
    <button class="hall" data-go="all">지표 전체보기 <span>켜짐 ${tot} ›</span></button>
    <div class="hsec">자주 쓰는 지표<small>눌러서 켜고 끄기 · 여러 개 함께 돼요</small></div>` +
    QUICK().map(([t, l]) => { const ps = l.filter(([k]) => pillOk(k)); return ps.length ? `<div class="ghd${t.startsWith('★') ? ' pro' : ''}">${t}</div><div class="ipills">${ps.map(pill).join('')}</div>` : ''; }).join('') +
    `<button class="hall" data-go="all" style="margin-top:12px">더 많은 지표 (${Object.keys(IND).length}개) 전체보기 <span>›</span></button>`; }
const autoRow = (k, nm, ds) => { const on = k === 'auto' ? PREF.auto.on : PREF.auto.pat;
  return `<div class="it" data-pill="${k}"><div><div class="nm">${nm}</div><div class="ds">★ 프리미엄 · ${ds}</div></div><span class="bt" style="margin-left:auto">${k === 'auto' ? '<button data-aset="1">설정</button>' : ''}</span><span class="ok" style="margin-left:6px;color:${on ? '#00E676' : '#5D6378'}">${on ? '✓ 켜짐' : '꺼짐'}</span></div>`; };
const AUTO_SEARCH = [['auto', '실시간 자동', '추세선 · 지지/저항 · 평행 채널 · 피보나치 · 오더블록 · FVG 를 한 번에', 'auto 자동 실시간 추세선 지지 저항 채널 피보나치 fib fibonacci 오더블록 order block ob fvg 갭 빈틈'],
  ['pat', 'AI 차트패턴', '쌍바닥·쌍봉 · 헤드앤숄더 · 삼각수렴 · 쐐기 · 깃발 (계산으로 찾음)', 'ai 차트 패턴 pattern 쌍바닥 쌍봉 헤드앤숄더 head shoulders 삼각수렴 triangle 깃발 flag 쐐기 wedge']];
// 위쪽 버튼 · 이 앱 전용으로 켠 것 (가격 위 선 · 아래 패널 · 매물대/매매선/신호)
function builtOn() { const out = [], seen = new Set();
  Object.keys(OV).forEach(k => { if (PREF.ov[k] && !(OV[k].only === 'intraday' && !D.intraday)) { out.push(['ov', k, OV[k].lbl, '가격 위']); seen.add(k); } });
  Object.keys(panes).forEach(k => { if (PANES[k]) { out.push(['pane', k, PANES[k].lbl, '아래 패널']); seen.add(k); } });
  APPI.forEach(a => { if (!seen.has(a[0]) && a[3] !== 'pane' && a[3] !== 'ov' && appOn(a) && !(a[3] === 'plan' && !D.lines.some(l => l.g === a[0])) && !(a[0] === 'ev' && !D.ev.length))
    out.push(['app', a[0], a[1], '이 앱 전용']); });
  return out; }
const onCount = () => PREF.ind.filter(x => IND[x.id]).length + builtOn().length;
function renderCats() { catsEl.innerHTML = CATS.map(([k, t]) => `<button data-k="${k}" class="${CAT === k ? 'on' : ''}">${t}${k === 'on' ? ` (${onCount()})` : ''}</button>`).join(''); }
const indGroups = test => GRPS.map(([g, t]) => { const ids = Object.keys(IND).filter(id => grpOf(id) === g && test(IND[id], id)).sort((a, b) => popRank(a) - popRank(b));
  return ids.length ? `<div class="ghd">${t}<small>${ids.length}개</small></div>` + ids.map(indRow).join('') : ''; }).join('');
const premRows = () => `<div class="ghd pro">전문가 분석 도구<small>이 앱 방식 · 참고용</small></div>` + PRO_NEW.map(indRow).join('');
catsEl.onclick = e => { const b = e.target.closest('button'); if (!b) return; CAT = b.dataset.k; qEl.value = ''; renderCats(); renderItems(); };
qEl.oninput = () => renderItems();
qEl.onkeydown = e => e.stopPropagation();
const cnt = id => PREF.ind.filter(x => x.id === id).length;
const appOn = ([k, , , kind]) => kind === 'pane' ? !!panes[k] : kind === 'flag' || kind === 'plan' || kind === 'mk' || kind === 'ov' ? !!PREF.ov[k] : false;
function indRow(id) { const d = IND[id], n = cnt(id);
  return `<div class="it" data-add="${id}"><button class="st${PREF.fav.includes(id) ? ' on' : ''}" data-fav="${id}" title="즐겨찾기">${PREF.fav.includes(id) ? '★' : '☆'}</button>
    <div><div class="nm">${d.nm}</div><div class="ds">${d.pro || PRO_IDS.includes(id) ? '★ 프리미엄' : GN[grpOf(id)] || ''} · ${d.desc}${d.ov ? ' · 가격 위' : ' · 아래 패널'}</div></div>${n ? `<span class="ok">✓ ${n > 1 ? n + '개 ' : ''}켜짐</span><span class="bt" style="margin-left:6px"><button data-more="${id}" title="기간을 다르게 해서 하나 더 켜기">＋ 하나 더</button></span>` : ''}</div>`; }
function renderItems() {
  const q = qEl.value.trim().toLowerCase(); let h = '';
  if (q) { const ids = Object.keys(IND).filter(id => qHit(IND[id].nm + ' ' + IND[id].al + ' ' + IND[id].desc, q));
    const apps = APPI.filter(a => qHit(a[1] + ' ' + a[2], q)), au = AUTO_SEARCH.filter(a => qHit(a[1] + ' ' + a[2] + ' ' + a[3], q));
    h = au.map(a => autoRow(a[0], a[1], a[2])).join('') + ids.map(indRow).join('') + apps.map(appRow).join(''); if (!h) h = `<div class="hint">'${esc(qEl.value)}' 와 맞는 지표가 없어요. 다른 이름(영어 약자 · 초성도 돼요)으로 찾아보세요.</div>`; }
  else if (CAT === 'home') h = homeHtml();
  else if (CAT === 'rec') h = `<div class="hint">누르면 지금 켠 지표에 이 조합이 더해져요 · 다시 누르면 그 조합만 꺼져요.</div>` +
    RECS.map((r, i) => `<div class="rcard" data-rec="${i}"><span class="ic" style="background:${r[1]}">${r[0].slice(0, 1)}</span><div><div class="nm">${r[0]}</div><div class="ds">${r[2]}</div>` +
      (r[0] === '단타' && !D.intraday && TFS.some(t => t.endsWith('분')) ? `<div class="ds" style="color:#FFB74D">단타는 분봉에서 보는 게 좋아요 <button class="btn" data-gotf="${TFS.includes('5분') ? '5분' : TFS.find(t => t.endsWith('분'))}" style="margin-left:4px;padding:1px 8px">${TFS.includes('5분') ? '5분' : TFS.find(t => t.endsWith('분'))}봉으로</button></div>` : '') +
      `</div>${setBtn('r:' + r[0])}</div>`).join('') +
    `<div class="hint" style="font-weight:800;color:#B2B5BE;margin-top:6px">더 많은 조합</div>` + PICKS.map((p, i) => `<div class="it" data-pick="${i}"><div><div class="nm">${p[0]}</div><div class="ds">${p[1]}</div></div><span class="bt">${setBtn('p:' + p[0])}</span></div>`).join('');
  else if (CAT === 'ovl') h = `<div class="hint">가격 캔들 위에 함께 그려지는 지표예요. 눌러서 켜고, 한 번 더 누르면 꺼져요.</div>` + indGroups((d, id) => d.ov && !PRO_IDS.includes(id));
  else if (CAT === 'sub') h = `<div class="hint">RSI · MACD 처럼 차트 아래 칸에 따로 그려지는 지표예요.</div>` + indGroups((d, id) => !d.ov && !PRO_IDS.includes(id));
  else if (CAT === 'prem') h = `<div class="hint" style="font-weight:800;color:#FFD54F">자동 분석</div>` + autoRow('auto', '실시간 자동', '추세선 · 지지/저항 · 평행 채널 · 피보나치 · 오더블록 · FVG 를 한 번에') +
    autoRow('pat', 'AI 차트패턴', '쌍바닥·쌍봉 · 헤드앤숄더 · 삼각수렴 · 쐐기 · 깃발을 계산으로 찾아요') + premRows() +
    `<div class="hint" style="font-weight:800;color:#FFD54F">이 앱 전용</div>` + APPI.filter(a => !(a[0] === 'score' && !D.bot.length) && !(a[3] === 'plan' && !D.lines.some(l => l.g === a[0])) && !(a[0] === 'ev' && !D.ev.length)).map(appRow).join('') +
    `<div class="hint" style="font-weight:800;color:#FFD54F">전문가 지표</div><div class="hint">코인 선물 · 주문 흐름 · 히트맵 — 표시가 있는 것은 코인 차트 전용이에요.</div>` +
    [['heat', ['lqh', 'obh']], ['deriv', ['oi', 'oid', 'fr', 'ls', 'topls', 'cbp', 'kp', 'fng']], ['flow', ['tkd', 'cvdx', 'tkr', 'vdel', 'cvd']],
     ['osc', ['kdj', 'sqz', 'wt', 'psy', 'cr', 'brar']], ['vol', ['vr', 'sd']], ['trend', ['bbi']]]
      .map(([c, ids]) => { const ok = ids.filter(id => IND[id]); return ok.length ? `<div class="hint" style="font-weight:800;color:#B2B5BE">${CATN[c]}</div>` + ok.map(indRow).join('') : ''; }).join('');
  else if (CAT === 'fav') h = PREF.fav.filter(id => IND[id]).map(indRow).join('') || `<div class="hint">☆ 를 눌러 자주 쓰는 지표를 모아 두세요.</div>`;
  else if (CAT === 'pop') h = POPULAR.map(indRow).join('');
  else if (CAT === 'pro') h = `<div class="hint">코인글래스 같은 전문가 차트에서 많이 보는 것들 — 🪙 표시는 코인 차트 전용 (OKX 선물 · 코인베이스 · 업비트 데이터)</div>` +
    [['heat', ['lqh', 'obh']], ['deriv', ['oi', 'oid', 'fr', 'ls', 'topls', 'cbp', 'kp', 'fng']], ['flow', ['tkd', 'cvdx', 'tkr', 'vdel', 'cvd']],
     ['osc', ['kdj', 'sqz', 'wt', 'psy', 'cr', 'brar']], ['vol', ['vr', 'sd']], ['trend', ['bbi']]]
      .map(([c, ids]) => `<div class="hint" style="font-weight:800;color:#B2B5BE">${CATN[c]}</div>` + ids.map(indRow).join('')).join('');
  else if (CAT === 'all') h = indGroups((d, id) => !PRO_IDS.includes(id)) + premRows() + `<div class="ghd pro">코인 선물 · 주문 흐름 · 기타 전문가</div>` + PRO_IDS.filter(id => IND[id] && !IND[id].pro).map(indRow).join('');
  else if (CAT === 'app') h = APPI.filter(a => !(a[0] === 'score' && !D.bot.length) && !(a[3] === 'plan' && !D.lines.some(l => l.g === a[0])) && !(a[0] === 'ev' && !D.ev.length)).map(appRow).join('');
  else if (CAT === 'pick') h = `<div class="hint">누르면 이 조합의 지표가 더해져요. 다시 누르면 이 조합이 켠 것만 꺼져요.</div>` + PICKS.map((p, i) => `<div class="it" data-pick="${i}"><div><div class="nm">${p[0]}</div><div class="ds">${p[1]}</div></div><span class="bt">${setBtn('p:' + p[0])}</span></div>`).join('');
  else if (CAT === 'mine') h = `<div class="it" style="cursor:default"><div style="flex:1"><div class="nm">지금 켠 지표를 세트로 저장</div><div class="ds">기간·색까지 그대로 저장돼요 (${PREF.ind.length}개)</div></div><span class="bt"><button data-save="1" class="btn p">저장</button></span></div>` +
    (SET_UNDO ? `<div class="it undo" style="cursor:default"><div style="flex:1"><div class="nm">'${esc(SET_UNDO.s.nm)}' 세트를 지웠어요</div></div><span class="bt"><button data-sundo="1" class="btn">${svg('undo', 15)} 되돌리기</button></span></div>` : '') +
    (PREF.sets.map((s, i) => { const S = setOf('m:' + s.id), on = S && setOn(S);   // 적용 / ✓ 적용됨 (추천 조합과 같은 규칙) · 이름 바꾸기 · 덮어쓰기 · 삭제
      return `<div class="it mset" data-set="${i}"><div><div class="nm">${esc(s.nm)}</div><div class="ds">${s.ind.map(x => IND[x.id] ? IND[x.id].lab(pOf(x)) : '').join(' · ')}</div></div>
      <span class="bt"><button class="btn${on ? ' p' : ''}" data-apply="${i}">${on ? '✓ 적용됨' : '적용'}</button><button data-sren="${i}" title="이름 바꾸기" aria-label="이름 바꾸기">${svg('pen', 15)}</button><button data-sover="${i}" title="지금 켠 지표로 덮어쓰기">덮어쓰기</button><button data-del="${i}" class="sdel" title="세트 지우기" aria-label="삭제">${svg('trash', 15)} 삭제</button></span></div>`; }).join('') ||
     `<div class="hint">아직 저장한 세트가 없어요.</div>`);
  else if (CAT === 'on') h = PREF.ind.filter(x => IND[x.id]).map(inst => `<div class="it" style="cursor:default"><span style="color:${colOf(inst, 0)};font-size:16px">●</span><div><div class="nm">${IND[inst.id].lab(pOf(inst))}</div><div class="ds">${IND[inst.id].nm}</div></div>
      <span class="bt"><button data-set="${inst.u}">⚙ 설정</button><button data-rm="${inst.u}">✕</button></span></div>`).join('')
    + builtOn().map(([kind, k, nm, where]) => `<div class="it" style="cursor:default"><span style="color:#5B9CFF;font-size:16px">●</span><div><div class="nm">${nm}</div><div class="ds">${where} · 위쪽 버튼으로 켠 지표</div></div>
      <span class="bt"><button data-off="${kind}:${k}" title="끄기">✕</button></span></div>`).join('')
    || `<div class="hint">켠 지표가 없어요. 왼쪽 분류에서 골라 보세요.</div>`;
  itemsEl.innerHTML = (!q && ['home', 'ovl', 'sub', 'prem', 'all', 'fav'].includes(CAT) ? onRow() : '') + h;
}
function onRow() { const ch = [];
  if (PREF.auto.on) ch.push(`<span class="onc"><i style="background:#FFD54F"></i><em>실시간 자동</em><button data-aset="1" title="설정">${svg('gear', 13)}</button><button data-pill="auto" title="끄기">✕</button></span>`);
  if (PREF.auto.pat) ch.push(`<span class="onc"><i style="background:#FFD54F"></i><em>AI 차트패턴</em><button data-pill="pat" title="끄기">✕</button></span>`);
  PREF.ind.filter(x => IND[x.id]).forEach(inst => ch.push(`<span class="onc"><i style="background:${colOf(inst, 0)}"></i><em>${esc(IND[inst.id].lab(pOf(inst)))}</em><button data-oset="${inst.u}" title="설정">${svg('gear', 13)}</button><button data-rm="${inst.u}" title="끄기">✕</button></span>`));
  builtOn().forEach(([kind, k, nm]) => ch.push(`<span class="onc"><i style="background:#5B9CFF"></i><em>${esc(nm)}</em><button data-off="${kind}:${k}" title="끄기">✕</button></span>`));
  return ch.length ? `<div class="onrow"><span class="onl">켜진 지표 ${ch.length}</span>${ch.join('')}</div>` : ''; }
function appRow(a) { const on = appOn(a); return `<div class="it" data-app="${a[0]}"><div><div class="nm">${a[1]}</div><div class="ds">이 앱 전용 · ${a[2]}</div></div><span class="ok" style="color:${on ? '#00E676' : '#5D6378'}">${on ? '✓ 켜짐' : '꺼짐'}</span></div>`; }
function toggleApp(k) { const a = APPI.find(x => x[0] === k); if (!a) return; const kind = a[3];
  if (kind === 'pane') togglePane(k, !panes[k]);
  else { PREF.ov[k] = !PREF.ov[k]; savePref(); if (kind === 'flag') setSR(PREF.ov.sr); else if (kind === 'plan') setPlan(); else if (kind === 'mk') setMarkers(); else if (kind === 'ov') setOv(k, PREF.ov[k]); }
  syncBar(); }
function syncBar() {   // 위쪽 버튼 줄의 켜짐 표시도 맞추기
  document.querySelectorAll('[data-o]').forEach(b => b.classList.toggle('on', !!PREF.ov[b.dataset.o]));
  document.querySelectorAll('[data-f]').forEach(b => b.classList.toggle('on', !!PREF.ov[b.dataset.f]));
  document.querySelectorAll('[data-p]').forEach(b => b.classList.toggle('on', !!panes[b.dataset.p])); }
function pillTog(k) {
  if (k === 'auto') setAuto(!PREF.auto.on); else if (k === 'pat') setPat(!PREF.auto.pat);
  else if (k.startsWith('ind:')) { const id = k.slice(4);
    if (cnt(id)) { PREF.ind = PREF.ind.filter(x => x.id !== id); savePref(); applyInds(); say2(`${IND[id].nm} 끔`); } else { addInd(id); say2(`${IND[id].nm} 켬`); } }
  else if (k.startsWith('app:')) toggleApp(k.slice(4));
  renderItems(); renderCats(); }
itemsEl.onclick = e => {
  const t = e.target, fav = t.closest('[data-fav]');
  if (t.closest('[data-aset]')) { e.stopPropagation(); openAutoSet(); return; }
  const ps = t.closest('[data-pset]'); if (ps) { e.stopPropagation(); const inst = PREF.ind.find(x => x.id === ps.dataset.pset); if (inst) openSet(inst.u); return; }
  const os = t.closest('[data-oset]'); if (os) { openSet(os.dataset.oset); return; }
  const go = t.closest('[data-go]'); if (go) { CAT = go.dataset.go; renderCats(); renderItems(); itemsEl.scrollTop = 0; return; }
  const pl = t.closest('[data-pill]'); if (pl) { pillTog(pl.dataset.pill); return; }
  const gt = t.closest('[data-gotf]'); if (gt) { goTf(gt.dataset.gotf); return; }
  const rc = t.closest('[data-rec]'); if (rc) { applyRec(+rc.dataset.rec); renderItems(); renderCats(); return; }
  if (fav) { const id = fav.dataset.fav; PREF.fav = PREF.fav.includes(id) ? PREF.fav.filter(x => x !== id) : PREF.fav.concat([id]); savePref(); renderItems(); return; }
  const b = t.closest('button');
  if (b && b.dataset.more) { addInd(b.dataset.more); renderItems(); renderCats(); say2('하나 더 켰어요 · 이름표의 ⚙ 로 기간을 바꾸세요'); return; }
  if (b && b.dataset.rm) { removeInd(b.dataset.rm); renderCats(); return; }
  if (b && b.dataset.off) { const [kind, k] = b.dataset.off.split(':');
    if (kind === 'ov') { PREF.ov[k] = false; savePref(); setOv(k, false); syncBar(); }
    else if (kind === 'pane') togglePane(k, false);
    else toggleApp(k);
    renderItems(); renderCats(); return; }
  if (b && b.dataset.set && CAT === 'on') { openSet(b.dataset.set); return; }
  if (b && b.dataset.save) { const nm = prompt('세트 이름 (예: 내 단타 세트)', `내 세트 ${PREF.sets.length + 1}`); if (!nm) return;
    PREF.sets.push({id: Math.random().toString(36).slice(2, 9), nm: nm.slice(0, 30), ind: JSON.parse(JSON.stringify(PREF.ind))}); savePref(); renderItems(); say2('저장했어요'); return; }
  if (b && b.dataset.apply != null) { const s = PREF.sets[+b.dataset.apply]; if (!s) return; toggleSet('m:' + s.id); renderItems(); renderCats(); return; }   // 다시 누르면 이 세트가 켠 것만 꺼짐
  if (b && b.dataset.sren != null) { const s = PREF.sets[+b.dataset.sren]; if (!s) return; const nm = prompt('새 세트 이름', s.nm); if (!nm || !nm.trim()) return;
    s.nm = nm.trim().slice(0, 30); savePref(); renderItems(); say2('이름을 바꿨어요'); return; }
  if (b && b.dataset.sover != null) { const s = PREF.sets[+b.dataset.sover]; if (!s) return;
    if (!PREF.ind.length) { say2('지금 켠 지표가 없어요'); return; }
    askYes(`'${s.nm}' 세트를 지금 켠 지표 ${PREF.ind.length}개로 바꿀까요?`, '덮어쓰기', () => { s.ind = JSON.parse(JSON.stringify(PREF.ind)); if (PREF.setAdd) delete PREF.setAdd['m:' + s.id]; savePref(); renderItems(); say2('지금 켠 지표로 덮어썼어요'); }); return; }
  if (b && b.dataset.del != null) { const k = +b.dataset.del, s = PREF.sets[k]; if (!s) return;
    askYes(`'${s.nm}' 세트를 지울까요?`, '지우기', () => { const i = PREF.sets.indexOf(s); if (i < 0) return; PREF.sets.splice(i, 1); if (PREF.setAdd) delete PREF.setAdd['m:' + s.id];
      clearTimeout(SET_UNDO && SET_UNDO.t); SET_UNDO = {s, i, t: setTimeout(() => { SET_UNDO = null; if (CAT === 'mine') renderItems(); }, 8000)}; savePref(); renderItems(); say2('지웠어요 · 8초 안에 되돌릴 수 있어요'); }); return; }
  if (b && b.dataset.sundo) { if (!SET_UNDO) return; clearTimeout(SET_UNDO.t); PREF.sets.splice(Math.min(SET_UNDO.i, PREF.sets.length), 0, SET_UNDO.s); SET_UNDO = null; savePref(); renderItems(); say2('되돌렸어요'); return; }
  const row = t.closest('.it'); if (!row) return;
  if (row.dataset.add) { const id = row.dataset.add;
    if (cnt(id)) { PREF.ind = PREF.ind.filter(x => x.id !== id); savePref(); applyInds(); say2(`${IND[id].nm} 끔`); }
    else { addInd(id); say2(`${IND[id].nm} 켬 · 한 번 더 누르면 꺼져요`); }
    renderItems(); renderCats(); }
  else if (row.dataset.app) { toggleApp(row.dataset.app); renderItems(); }
  else if (row.dataset.pick != null) { const p = PICKS[+row.dataset.pick]; if (p) toggleSet('p:' + p[0]); renderItems(); renderCats(); }
};
document.querySelectorAll('[data-close]').forEach(b => b.onclick = () => document.getElementById(b.dataset.close).classList.remove('show'));
[dlg, document.getElementById('setm')].forEach(m => m.addEventListener('click', e => { if (e.target === m) m.classList.remove('show'); }));

// ---------- 지표 설정 창 ----------
const setm = document.getElementById('setm'), setF = document.getElementById('setF');
let SETU = null;
function openSet(u) {
  const inst = PREF.ind.find(x => x.u === u); if (!inst) return; SETU = u; const def = IND[inst.id], p = pOf(inst);
  document.getElementById('setT').textContent = def.nm;
  setF.innerHTML = (def.ps || []).map(([k, nm]) => `<label>${nm}<input type="number" step="any" data-k="${k}" value="${p[k]}"></label>`).join('') +
    def.cs.map((c, j) => `<label>선 색 ${def.cs.length > 1 ? j + 1 : ''}<input type="color" data-c="${j}" value="${colOf(inst, j)}"></label>`).join('') +
    `<label>선 굵기<select data-w="1">${[1, 1.5, 2, 3, 4].map(w => `<option value="${w}" ${(inst.w || (IND[inst.id].ov ? (IND[inst.id].w || 1) : 1.5)) === w ? 'selected' : ''}>${w}</option>`).join('')}</select></label>` +
    `<div class="hint" style="padding:0">${def.desc}</div>`;
  setm.classList.add('show');
}
setF.addEventListener('keydown', e => e.stopPropagation());
setF.addEventListener('change', e => { const inst = PREF.ind.find(x => x.u === SETU); if (!inst) return; const el = e.target;
  if (el.dataset.k) { const v = parseFloat(el.value); if (isFinite(v)) { inst.p = inst.p || {}; inst.p[el.dataset.k] = el.dataset.k === 'st' || el.dataset.k === 'mx' || el.dataset.k === 'k' && inst.id === 'bb' || el.dataset.k === 'm' && inst.id !== 'srsi' || el.dataset.k === 'pct' || !Number.isInteger(+(((IND[inst.id].ps || []).find(x => x[0] === el.dataset.k) || [])[2] ?? 1)) ? v : Math.max(1, Math.round(v)); } }   // 기본값이 소수(예: 배수 2.5)인 칸은 반올림하지 않음
  else if (el.dataset.c != null) { inst.c = inst.c || []; inst.c[+el.dataset.c] = el.value; }
  else if (el.dataset.w) inst.w = +el.value;
  savePref(); applyInds(); });
document.getElementById('setDef').textContent = '↺ 기본값';
document.getElementById('setDef').onclick = () => { const inst = PREF.ind.find(x => x.u === SETU); if (!inst) return; inst.p = {}; inst.c = []; inst.w = 1.5; savePref(); applyInds(); openSet(SETU); };
document.getElementById('setDel').onclick = () => { setm.classList.remove('show'); removeInd(SETU); };

// ---------- 종목 검색 창 (아래 종목 버튼 · 차트에서 글자를 치면 열림) ----------
const symm = document.getElementById('symm'), csI = document.getElementById('sq'), csR = document.getElementById('srs');
let csHi = 0, csList = [], sType = '', sCty = '';
async function idxRows() {
  try { if (parent.__bfRows && parent.__bfRows.length) return parent.__bfRows;
    if (parent.__bfIdx) { await parent.__bfIdx; if (parent.__bfRows && parent.__bfRows.length) return parent.__bfRows; } } catch (e) {}
  const mk = (r, i) => ({s: r[0], n: r[1], a: r[2], t: r[3], e: r[4], g: r[5], i, S: r[0].toUpperCase(),
      B: r[0].toUpperCase().split(/[.\-=]/)[0].replace('^', ''), N: (r[1] + ' ' + r[2]).toLowerCase().replace(/\s+/g, ' ')});
  const get = f => fetch(new URL('app/static/' + f, parent.location.href), {cache: 'no-cache'}).then(r => r.json()).then(j => j.rows || []).catch(() => []);
  if (!window.__rows) window.__rows = get('search_index.json').then(b => b.map(mk)).then(rows => {   // 전체 종목은 뒤이어 받아 덧붙임
    get('search_index_ext.json').then(x => { const n0 = rows.length; x.forEach((r, k) => rows.push(mk(r, n0 + k))); }); return rows; });
  return window.__rows; }
const esc = t => String(t || '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const korName = r => r.a && /[가-힣]/.test(r.a) ? r.a : r.n;
let ROWMAP = null;
function WATCH() { const rows = window.__rowsNow || []; if (!ROWMAP) { ROWMAP = new Map(rows.map(r => [r.s, r])); }
  return (D.watch || []).map(w => ROWMAP.get(w.t) || {s: w.t, n: w.n || w.t, a: w.n || '', t: '', e: '', g: '', i: 1e9}); }
const okF = r => (!sType || r.t === sType) && (!sCty || r.g === sCty);
const POPSYM = ['005930.KS', '000660.KS', '^KS11', '^KQ11', 'NVDA', 'AAPL', 'TSLA', 'MSFT', 'BTC-USD', 'ETH-USD', '069500.KS', 'QQQ'];
PREF.recent = Array.isArray(PREF.recent) ? PREF.recent.filter(x => typeof x === 'string') : [];
async function csFind(q) {
  const rows = await idxRows(); if (window.__rowsNow !== rows) { window.__rowsNow = rows; ROWMAP = null; }
  if (!q) { const by = s => rows.find(r => r.s === s);
    if (sType === '★') return {groups: [['관심종목', WATCH()]]};
    if (!sType && !sCty) { const rec = PREF.recent.filter(s => s !== SYM).map(by).filter(Boolean).slice(0, 8), pop = POPSYM.map(by).filter(r => r && !rec.includes(r));
      return {groups: [['관심종목', WATCH().slice(0, 12)], ['최근 본 종목', rec], ['많이 찾는 종목', pop]]}; }
    return {groups: [['', rows.filter(okF).slice(0, 60)]]}; }
  let top = null; const tm = tvMap(q);   // 트레이딩뷰 표기(GOLD · BTCUSDT · SPX · USDKRW · BINANCE:ETHUSDT …) → 맨 위에
  if (tm) { const r0 = tm.code ? rows.find(r => r.B === tm.s && /\.(KS|KQ)$/.test(r.s)) : rows.find(r => r.S === tm.s.toUpperCase());
    top = Object.assign({}, r0 || {s: tm.code ? tm.s + '.KS' : tm.s, n: tm.n || tm.s, a: '', t: /코인/.test(tm.n) ? '코인' : /지수/.test(tm.n) ? '지수' : '', e: '', g: '', i: -1}, {tv: tm.tv}); }
  const Q = q.toUpperCase().replace(/\s/g, ''), ql = q.toLowerCase().replace(/\s+/g, ' '), qn = ql.replace(/\s/g, ''), out = [], cho = /^[ㄱ-ㅎ]{2,}$/.test(qn);
  const wl = sType === '★' ? new Set((D.watch || []).map(w => w.t)) : null;
  for (const r of rows) { if (wl ? !wl.has(r.s) : !okF(r)) continue; let sc = -1;
    if (cho) { if (r.C == null) r.C = choOf(r.n).replace(/\s/g, '') + ' ' + choOf(r.a).replace(/\s/g, ''); if (r.C.startsWith(qn)) sc = 2; else if (r.C.includes(qn)) sc = 3; if (sc >= 0) out.push([sc, r.i, r]); continue; }   // 초성 (ㅅㅅㅈㅈ → 삼성전자)
    if (r.S === Q || r.B === Q) sc = 0; else if (r.S.startsWith(Q) || r.B.startsWith(Q)) sc = 1;
    else if (r.N.startsWith(ql) || r.N.replace(/\s/g, '').startsWith(qn)) sc = 2;
    else if (r.N.split(' ').some(w => w.startsWith(ql))) sc = 3; else if (qn.length >= 2 && r.N.replace(/\s/g, '').includes(qn)) sc = 4;
    if (sc >= 0) out.push([sc, r.i, r]); }
  out.sort((x, y) => x[0] - y[0] || x[1] - y[1]); let res = out.slice(0, 60).map(x => x[2]);
  if (top) res = [top].concat(res.filter(r => r.s !== top.s));
  return {groups: [['', res]]}; }
const HUE = s => { let h = 0; for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) % 360; return `hsl(${h},55%,42%)`; };
const mark = (txt, q) => { const t = String(txt || ''); if (!q) return esc(t); const i = t.toLowerCase().indexOf(q.toLowerCase());
  return i < 0 ? esc(t) : esc(t.slice(0, i)) + '<mark>' + esc(t.slice(i, i + q.length)) + '</mark>' + esc(t.slice(i + q.length)); };
const showSym = s => s.replace(/\.(KS|KQ)$/, '').replace(/^\^/, '');
const WSET = new Set((D.watch || []).map(w => w.t));
const CTY = {'한국': 'KR', '미국': 'US', '일본': 'JP', '중국': 'CN', '홍콩': 'HK', '코인': '₿', '지수': ''};
function rowHtml(r, i, q) { const nm = korName(r), sub = r.tv ? showSym(r.s) + ' 시세로 보여 줘요' : nm !== r.n ? r.n : '';
  return `<div class="sr${r.s === SYM ? ' now' : ''}" data-i="${i}"><span class="lg" style="background:${HUE(r.s)}">${esc((nm || r.s).replace(/^[^0-9A-Za-z가-힣]+/, '').slice(0, 1).toUpperCase())}</span>`
    + `<span class="sy">${WSET.has(r.s) ? '<i class="ws">★</i>' : ''}${mark(r.tv || showSym(r.s), q)}</span><span class="nm">${mark(nm, q)}${sub ? `<small>${mark(sub, q)}</small>` : ''}</span>`
    + `<span class="ty">${r.s === SYM ? '보는 중' : esc(r.t)}</span><span class="ex">${esc(r.e === '-' ? '' : r.e)}</span><span class="fl">${esc(CTY[r.g] ?? '')}</span></div>`; }
let csT = null, csQ = '';
async function csRun() { const q = csI.value.trim(); csQ = q; const res = await csFind(q); if (csI.value.trim() !== q) return;
  csList = []; let html = '';
  res.groups.forEach(([title, list]) => { if (!list.length) return; if (title) html += `<div class="sh">${title}</div>`;
    html += list.map(r => rowHtml(r, csList.push(r) - 1, q)).join(''); });
  csR.innerHTML = html || `<div class="sempty">${q ? `‘${esc(q)}’ 에 맞는 종목이 없어요<br><small>종목명 · 코드(005930) · 티커(NVDA) 로 찾아보세요</small>` : '종목이 없어요'}</div>`;
  csHi = 0; csPaint(); }
const csPaint = () => csR.querySelectorAll('.sr').forEach((el, i) => { el.classList.toggle('hi', i === csHi); if (i === csHi) el.scrollIntoView({block: 'nearest'}); });
csI.addEventListener('input', () => { clearTimeout(csT); csT = setTimeout(csRun, 90); });
document.getElementById('sqx').onclick = () => { csI.value = ''; csRun(); csI.focus(); };
function chips(id, list, get, set) { const el = document.getElementById(id);
  el.innerHTML = list.map(([v, t]) => `<button data-v="${v}" class="${get() === v ? 'on' : ''}">${t}</button>`).join('');
  el.onclick = e => { const b = e.target.closest('button'); if (!b) return; set(b.dataset.v); el.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); csRun(); csI.focus(); }; }
chips('stype', [['', '전체'], ['★', '★ 관심종목'], ['주식', '주식'], ['ETF', 'ETF'], ['지수', '지수'], ['코인', '코인']], () => sType, v => sType = v);
chips('scty', [['', '모든 나라'], ['한국', '한국'], ['미국', '미국'], ['일본', '일본'], ['중국', '중국'], ['홍콩', '홍콩']], () => sCty, v => sCty = v);
function openSearch(on, pre) { if (on == null) on = !symm.classList.contains('show'); symm.classList.toggle('show', on);
  const b = document.querySelector('.tkb'); if (b) b.classList.toggle('on', on);
  if (on) { csI.value = pre || ''; csRun(); setTimeout(() => { csI.focus(); const n = csI.value.length; csI.setSelectionRange(n, n); }, 30); } else csI.blur(); }
function csPick(r) { if (!r) return; openSearch(false);
  tvRemember(r.s, r.tv || '');   // 트레이딩뷰 표기로 골랐으면 차트 왼쪽 위에 그 표기(GOLD · BTCUSDT)
  if (r.s === SYM) { const l = document.querySelector('.tkb .lf'); if (l) l.textContent = tvShow(SYM); return; }
  PREF.recent = [r.s].concat(PREF.recent.filter(s => s !== r.s)).slice(0, 12); savePref();
  say2(`${korName(r)} 불러오는 중…`);
  try { if (!D.page && OVL) setOvl(false);
    if (typeof parent.__bfNav === 'function') parent.__bfNav(r.s); else say2('여기서는 종목을 바꿀 수 없어요'); } catch (e) {} }
csI.addEventListener('keydown', e => { e.stopPropagation(); const n = csList.length;
  if (e.key === 'ArrowDown') { csHi = Math.min(n - 1, csHi + 1); csPaint(); e.preventDefault(); }
  else if (e.key === 'ArrowUp') { csHi = Math.max(0, csHi - 1); csPaint(); e.preventDefault(); }
  else if (e.key === 'Enter' && !e.isComposing) { csPick(csList[csHi]); e.preventDefault(); }
  else if (e.key === 'Escape') openSearch(false); });
csR.addEventListener('click', e => { const el = e.target.closest('.sr[data-i]'); if (el) csPick(csList[+el.dataset.i]); });
csR.addEventListener('mousemove', e => { const el = e.target.closest('.sr[data-i]'); if (el && +el.dataset.i !== csHi) { csHi = +el.dataset.i; csR.querySelectorAll('.sr').forEach((x, i) => x.classList.toggle('hi', i === csHi)); } });
symm.addEventListener('pointerdown', e => { if (e.target === symm) openSearch(false); });
symm.querySelector('[data-close]').addEventListener('click', () => openSearch(false));
if (!PREF.recent.includes(SYM) || PREF.recent[0] !== SYM) { PREF.recent = [SYM].concat(PREF.recent.filter(s => s !== SYM)).slice(0, 12); savePref(); }

// ---------- 전체보기 켜고 끄기 ----------
const fe = (() => { try { return window.frameElement; } catch (e) { return null; } })();
function setOvl(on) {   // 차트를 브라우저 화면 가득 덮기 (원래 모양은 iframe 에 기억 → 차트가 다시 그려져도 안전)
  OVL = on; wrap.classList.toggle('inl', !on && !!D.page);
  if (fe) { try { const pd = fe.ownerDocument;
      if (on) { if (fe.dataset.bfOrig == null) fe.dataset.bfOrig = fe.getAttribute('style') || '';
        const nv = pd.querySelector('.st-key-mnav'), nh = nv && getComputedStyle(nv).display !== 'none' ? Math.round(nv.getBoundingClientRect().height) : 0;
        wrap.classList.toggle('hasnav', nh > 0);
        fe.setAttribute('style', fe.dataset.bfOrig + `;position:fixed!important;left:0!important;top:0!important;width:100vw!important;height:calc(100vh - ${nh}px)!important;height:calc(100dvh - ${nh}px)!important;max-width:none!important;z-index:999989!important;border:0!important;background:#131722`);   // 전체메뉴(999991)·하단 메뉴 아래
        pd.documentElement.style.overflow = 'hidden'; }
      else if (fe.dataset.bfOrig != null) { fe.setAttribute('style', fe.dataset.bfOrig); delete fe.dataset.bfOrig; pd.documentElement.style.overflow = ''; }
    } catch (e) {} }
  else if (on && wrap.requestFullscreen) wrap.requestFullscreen().catch(() => {});
  else if (!on && document.fullscreenElement) document.exitFullscreen().catch(() => {});
  touchMode(); freeze(false);
  setTimeout(() => { charts.forEach(c => c.timeScale().applyOptions({})); legends(); }, 60);
}
window.addEventListener('pagehide', () => { try { if (fe) fe.ownerDocument.documentElement.style.overflow = ''; } catch (e) {} });
try { parent.addEventListener('resize', () => { if (OVL && fe) { delete fe.dataset.bfOrigKeep; const o = fe.dataset.bfOrig; fe.setAttribute('style', o); delete fe.dataset.bfOrig; setOvl(true); } }); } catch (e) {}
function setFull(on) {
  if (D.page && !on) return;          // 차트 메뉴는 늘 화면 가득
  FULL = on; wrap.classList.toggle('full', on); setOvl(on);
  if (!on) { setTool('cursor'); SEL = null; dlg.classList.remove('show'); symm.classList.remove('show'); fly.classList.remove('show'); setm.classList.remove('show'); tin.style.display = 'none'; }
  applyInds(); redraw(); try { autoRefresh(); } catch (e) {}
}
// 위쪽 전체보기 전용 버튼 줄
const bar0 = document.getElementById('bar0');
if (!D.page) { mkBtn(bar0, '✕ 닫기', {}, false, () => setFull(false)); sep(bar0); }
const barB = document.getElementById('barB');
{ const b = mkBtn(bar0, '', {}, false, () => openSearch(), 'tkb');   // 왼쪽 위: 티커만 (NVDA · 005930 · BTC) — 회사 이름은 검색 창에서
  const tk = tvShow(SYM);
  b.innerHTML = svg('search', 16) + `<span class="lf">${esc(tk)}</span> ▾`;
  b.title = '눌러서 다른 종목으로 바꾸기';
  // 종목 버튼(과 닫기)은 왼쪽에 고정 · 나머지 메뉴만 좌우로 밀기 (터치 밀기 · 마우스 휠 · 끌기)
  const fx = document.createElement('div'); fx.className = 'fixL';
  [...bar0.children].forEach(c => fx.appendChild(c)); bar0.appendChild(fx);
  const upd = () => { const m = bar0.scrollWidth - bar0.clientWidth; bar0.classList.toggle('scl', bar0.scrollLeft > 1); bar0.classList.toggle('more', m > 2 && bar0.scrollLeft < m - 2); };
  bar0.addEventListener('scroll', upd, {passive: true}); window.addEventListener('resize', upd);
  try { new ResizeObserver(upd).observe(bar0); new MutationObserver(upd).observe(bar0, {childList: true}); } catch (e) {}
  setTimeout(upd, 0); setTimeout(upd, 600);
  bar0.addEventListener('wheel', e => { if (bar0.scrollWidth <= bar0.clientWidth + 1) return;
    const d = Math.abs(e.deltaY) > Math.abs(e.deltaX) ? e.deltaY : e.deltaX; if (!d) return;
    e.preventDefault(); bar0.scrollLeft += d * (e.deltaMode === 1 ? 16 : 1); }, {passive: false});
  let dn = false, mv = false, x0 = 0, s0 = 0;
  bar0.addEventListener('mousedown', e => { if (e.button !== 0 || e.target.closest('.fixL')) return; dn = true; mv = false; x0 = e.clientX; s0 = bar0.scrollLeft; });
  window.addEventListener('mousemove', e => { if (!dn) return; const dx = e.clientX - x0;
    if (!mv && Math.abs(dx) > 5) { mv = true; bar0.classList.add('drag'); }
    if (mv) { bar0.scrollLeft = s0 - dx; e.preventDefault(); } });
  window.addEventListener('mouseup', () => { if (!dn) return; dn = false; bar0.classList.remove('drag'); if (mv) setTimeout(() => { mv = false; }, 0); });
  bar0.addEventListener('click', e => { if (mv) { e.stopPropagation(); e.preventDefault(); mv = false; } }, true); }   // 끌다 놓으면 클릭 아님
if (D.rating && D.rating.short) {   // 📊 기술 등급 (트레이딩뷰 방식) — 눌러서 지표별 판정
  const rpop = document.createElement('div'); rpop.className = 'rpop'; rpop.innerHTML = D.rating.html; document.body.appendChild(rpop);
  rpop.onclick = () => { rpop.style.display = 'none'; };
  const rb = mkBtn(bar0, '', {}, false, () => { rpop.style.display = rpop.style.display === 'block' ? 'none' : 'block'; });
  rb.innerHTML = `<span style="color:#9AA0B4">${esc(D.rating.lead || '기술')}</span> <b style="color:${D.rating.color}">${esc(D.rating.short)}</b>`;
  rb.title = '종합 (추세 + 바닥/고점 점수) — 눌러서 무엇을 하면 좋을지 · 기술 등급 자세히'; }
function goPage(lbl) {   // 앱 메뉴로 이동 (사이드바 메뉴를 대신 누름)
  try { const pd = parent.document, nz = t => t.replace(/\s/g, ''), L = nz(lbl), opts = [...pd.querySelectorAll('[data-testid="stSidebar"] [data-testid="stRadioOption"]')];
    const opt = opts.find(o => nz(o.innerText) === L) || opts.find(o => nz(o.innerText).includes(L));
    if (OVL) setOvl(false);
    if (opt) { (opt.querySelector('input') || opt).click(); return; }
    const nb = [...pd.querySelectorAll('.st-key-sbnav button, .st-key-subnav button')];   // 메뉴 버튼(사이드바 묶음 · 묶음 안 탭)부터
    const b = nb.find(x => nz(x.innerText) === L) || [...pd.querySelectorAll('button')].find(x => nz(x.innerText) === L); if (b) b.click();
  } catch (e) { say2('메뉴로 이동하지 못했어요'); } }
function openAppMenu() {   // 앱의 전체메뉴(사이드바) 열기
  try { const pd = parent.document, ex = pd.querySelector('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button, button[aria-label="Expand sidebar"]');
    const sb = pd.querySelector('[data-testid="stSidebar"]');
    if (ex && (!sb || sb.getAttribute('data-collapsed') !== 'false')) ex.click();
    else { const c = pd.querySelector('[data-testid="stSidebarCollapseButton"] button, button[aria-label="Collapse sidebar"]'); if (c) c.click(); } } catch (e) { say2('메뉴를 열지 못했어요'); } }
if (fe) { const mb = mkBtn(barB, '', {}, false, openAppMenu, 'allm'); mb.innerHTML = svg('menu', 16) + '<span>전체메뉴</span>'; mb.title = '전체 메뉴 열기'; }
const navs = document.createElement('div'); navs.className = 'navs'; barB.appendChild(navs);
const MENUS = Array.isArray(D.menus) && D.menus.length ? D.menus : [['홈', '홈'], ['분석', '종목 분석'], ['차트', '차트'], ['단타', '단타']];
MENUS.forEach(([t, full]) => { const cur = D.page ? t === '차트' : t === '분석';
  const b = mkBtn(navs, t, {}, false, () => { if (cur) { if (!D.page) setFull(false); return; } goPage(full); }, 'nav' + (cur ? ' cur' : ''));
  if (cur) setTimeout(() => b.scrollIntoView({inline: 'center', block: 'nearest'}), 50); });
{ let d0 = false, x0 = 0, s0 = 0, mv = false;   // 마우스로 끌어서 옆으로
  navs.addEventListener('mousedown', e => { d0 = true; mv = false; x0 = e.pageX; s0 = navs.scrollLeft; });
  window.addEventListener('mouseup', () => d0 = false);
  navs.addEventListener('mousemove', e => { if (d0) { if (Math.abs(e.pageX - x0) > 4) mv = true; navs.scrollLeft = s0 - (e.pageX - x0); } });
  navs.addEventListener('click', e => { if (mv) { e.stopPropagation(); e.preventDefault(); mv = false; } }, true); }

const tb = (ic, txt, title, fn) => { const b = mkBtn(bar0, '', {}, false, fn, 'tb'); b.innerHTML = (ic ? svg(ic, 18) : '') + (txt ? `<span>${txt}</span>` : ''); b.title = title; return b; };
const tbm = document.createElement('div'); tbm.id = 'tbm'; wrap.appendChild(tbm);
function dropMenu(btn, secs, onPick) {   // 위 메뉴 펼침 목록 · secs = [[구역 이름, [[값, 이름, 켜짐?]]]]
  if (tbm.classList.contains('show') && tbm._b === btn) { tbm.classList.remove('show'); return; }
  tbm._b = btn;
  tbm.innerHTML = secs.filter(s => s[1].length).map(([t, l]) => (t ? `<div class="fh">${t}</div>` : '') + l.map(([v, n, on]) => `<div class="mi${on ? ' on' : ''}" data-v="${v}">${n}${on ? '<b>✓</b>' : ''}</div>`).join('')).join('<div class="fsep"></div>');
  const r = btn.getBoundingClientRect(), w = wrap.getBoundingClientRect();
  tbm.style.left = Math.max(4, Math.min(r.left - w.left, w.width - 230)) + 'px'; tbm.style.top = (r.bottom - w.top + 4) + 'px'; tbm.style.maxHeight = (w.height - (r.bottom - w.top) - 12) + 'px';
  tbm.classList.add('show');
  tbm.onclick = e => { const el = e.target.closest('.mi'); if (!el) return; tbm.classList.remove('show'); onPick(el.dataset.v); };
}
document.addEventListener('pointerdown', e => { if (tbm.classList.contains('show') && !e.target.closest('#tbm') && !(tbm._b && tbm._b.contains(e.target))) tbm.classList.remove('show'); }, true);
// 봉 (분 · 시간 · 일 · 주 · 월) — 앱의 봉 선택 버튼을 대신 누름
const TFS = Array.isArray(D.tfs) && D.tfs.length ? D.tfs : [D.tf];
function goTf(tf) { if (tf === D.tf) return;
  try { const pd = parent.document, b = [...pd.querySelectorAll('[data-testid="stButtonGroup"] button')].find(x => !x.closest('.st-key-mnav') && x.innerText.trim() === tf);
    if (b) { say2(`${tf}${tf.length === 1 ? '봉' : ''} 불러오는 중…`); b.click(); } else say2('봉을 바꾸지 못했어요'); } catch (e) { say2('봉을 바꾸지 못했어요'); } }
const tfName = t => t.length === 1 ? t + '봉' : t;
const tfBtn = tb('', `<b class="tfv">${tfName(D.tf)}</b> ▾`, '봉 바꾸기', b => dropMenu(b, [
  ['분', TFS.filter(t => t.endsWith('분')).map(t => [t, t, t === D.tf])], ['시간', TFS.filter(t => t.endsWith('시간')).map(t => [t, t, t === D.tf])],
  ['일 · 주 · 월', TFS.filter(t => t.length === 1).map(t => [t, tfName(t), t === D.tf])]], goTf));
// 캔들 종류
Object.assign(ICON, {ct_bar: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M7 4v15M4 7h3M7 16h3M16 6v14M13 10h3M16 17h3"/></g>', ct_c: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3v4M8 16v5M16 5v3M16 17v3"/><rect x="6" y="7" width="4" height="9" rx=".5"/><rect x="14" y="8" width="4" height="9" rx=".5" fill="currentColor"/></g>', ct_hollow: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3v4M8 16v5M16 5v3M16 17v3"/><rect x="6" y="7" width="4" height="9" rx=".5"/><rect x="14" y="8" width="4" height="9" rx=".5"/></g>', ct_volc: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3v4M7 17v4M17 6v3M17 16v3"/><rect x="4" y="7" width="6" height="10" rx=".5"/><rect x="15" y="9" width="4" height="7" rx=".5" fill="currentColor"/></g>', ct_line: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 17l5-6 4 3 8-9"/></g>', ct_linem: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 17l5-6 4 3 8-9"/><circle cx="8" cy="11" r="1.6" fill="currentColor"/><circle cx="12" cy="14" r="1.6" fill="currentColor"/><circle cx="20" cy="5" r="1.6" fill="currentColor"/></g>', ct_step: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 18h5v-6h5v-5h8"/></g>', ct_area: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 18l5-6 4 3 8-9v15H3z" fill="currentColor" fill-opacity=".3"/><path d="M3 18l5-6 4 3 8-9"/></g>', ct_hlc: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 13l5-5 5 3 8-7M3 19l5-4 5 2 8-6"/><path d="M3 16l5-4 5 3 8-7" stroke-dasharray="2 2"/></g>', ct_base: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h18" stroke-dasharray="2 2"/><path d="M3 15l4-6 4 3 3 4 4-9 3 4"/></g>', ct_col: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 20v-7M10 20v-11M15 20v-5M20 20v-14" stroke-width="3"/></g>', ct_hl: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6v12M12 4v10M18 9v11" stroke-width="3"/></g>', ct_fp: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="1"/><path d="M12 4v16M4 9h16M4 14h16"/></g>', ct_tpo: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4v16h16"/><path d="M7 7h3M7 10h8M7 13h11M7 16h6"/></g>', ct_svp: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4v16"/><path d="M4 7h5M4 10h9M4 13h13M4 16h7" stroke-width="2.4"/></g>', ct_ha: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M8 4v4M8 15v5M16 6v3M16 16v3"/><rect x="6" y="8" width="4" height="7" rx="2"/><rect x="14" y="9" width="4" height="7" rx="2" fill="currentColor"/></g>', ct_renko: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="14" width="5" height="5"/><rect x="9" y="9" width="5" height="5"/><rect x="15" y="4" width="5" height="5" fill="currentColor"/></g>', ct_lb: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="12" width="4" height="8"/><rect x="9" y="6" width="4" height="6"/><rect x="15" y="9" width="4" height="9" fill="currentColor"/></g>', ct_kagi: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19V8h5v9h5V4h6v10"/></g>', ct_pnf: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5l4 4M8 5l-4 4M4 11l4 4M8 11l-4 4"/><circle cx="16" cy="9" r="2.3"/><circle cx="16" cy="15" r="2.3"/></g>', ct_range: '<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 4v16M12 6v12M18 4v16M4 8h2M6 16h2M10 8h2M12 15h2M16 6h2M18 18h2"/></g>'});
const ctBtn = tb('ct_' + (CT || 'c'), '', '차트 모양', b => dropMenu(b, CT_LIST.map(([t, l]) => [t, l.map(([v, n]) => [v, svg('ct_' + v, 18) + n, CT === v])]), v => {
  setCT(v); ctBtn.innerHTML = svg('ct_' + CT, 18); say2(CT_NAME[CT] + (['renko', 'pnf', 'kagi', 'range', 'lb'].includes(CT) ? ` — 상자 크기 ${BOX.toFixed(D.nd)} (ATR 14)` : '')); }));
sep(bar0);
// ================= 📍 가격 알림 (선 · 구간을 지날 때마다) =================
let ALR = (D.alerts || []).map(a => ({...a})), alrLines = [];
const pfx = v => Number(v).toLocaleString(undefined, {maximumFractionDigits: Math.max(0, D.nd)});
function drawAlerts() {
  alrLines.forEach(l => { try { candle.removePriceLine(l); } catch (e) {} }); alrLines = [];
  ALR.forEach(a => { const z = a.lo !== a.hi;
    [a.lo].concat(z ? [a.hi] : []).forEach((p, j) => alrLines.push(candle.createPriceLine({price: p, color: '#FFD54F', lineWidth: z ? 1 : 2, lineStyle: 2,
      axisLabelVisible: true, title: z ? (j ? '🔔 구간 위' : '🔔 구간 아래') : '🔔'}))); });
}
function alrBus(msg) {   // 앱(서버)에 저장: 부모 화면의 숨은 입력칸에 적고 Enter
  try { const pd = parent.document, inp = pd.querySelector('.st-key-chart_alert_bus input'); if (!inp) return false;
    const set = Object.getOwnPropertyDescriptor(parent.HTMLInputElement.prototype, 'value').set;
    set.call(inp, JSON.stringify({...msg, at: Date.now()})); inp.dispatchEvent(new parent.Event('input', {bubbles: true}));
    inp.dispatchEvent(new parent.KeyboardEvent('keydown', {key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true})); return true; } catch (e) { return false; } }
function alrAdd(lo, hi) {
  if (!isFinite(lo) || !isFinite(hi) || lo <= 0) return; [lo, hi] = [Math.min(lo, hi), Math.max(lo, hi)];
  const r = 10 ** D.nd; lo = Math.round(lo * r) / r; hi = Math.round(hi * r) / r;
  const a = {id: 'c' + Math.random().toString(36).slice(2, 10), lo, hi};
  if (!alrBus({op: 'add', id: a.id, t: D.key, n: D.name || D.key, lo, hi})) { say2('저장하지 못했어요 — 차트 메뉴에서 다시 시도해 주세요'); return; }
  ALR.push(a); drawAlerts(); renderAlm(); say2(lo === hi ? `🔔 ${pfx(lo)} 지날 때마다 알림` : `🔔 ${pfx(lo)} ~ ${pfx(hi)} 구간 지날 때마다 알림`);
}
function alrDel(id) { if (!alrBus({op: 'del', id})) { say2('지우지 못했어요'); return; } ALR = ALR.filter(a => a.id !== id); drawAlerts(); renderAlm(); }
// 차트에서 가격 찍기: 화면을 한 번(구간은 두 번) 누르면 그 높이의 가격
let alrPick = null;
function alrStart(n) {
  document.getElementById('almm').classList.remove('show');
  const ov = document.createElement('div'); ov.className = 'alrov';
  ov.innerHTML = `<div class="alrh">${n === 1 ? '🔔 알림 걸 가격을 누르세요' : '🔔 구간의 한쪽 끝을 누르세요'} <button>취소</button></div><div class="alrl"></div>`;
  mainEl.appendChild(ov); alrPick = {n, pts: [], ov};
  const ln = ov.querySelector('.alrl');
  ov.querySelector('button').onclick = e => { e.stopPropagation(); ov.remove(); alrPick = null; };
  ov.addEventListener('pointermove', e => { const y = e.clientY - mainEl.getBoundingClientRect().top; ln.style.top = y + 'px'; ln.style.display = 'block';
    const p = candle.coordinateToPrice(y); ln.textContent = p != null ? pfx(p) : ''; });
  ov.addEventListener('pointerup', e => { if (e.target.closest('button')) return; const y = e.clientY - mainEl.getBoundingClientRect().top, p = candle.coordinateToPrice(y);
    if (p == null) return; alrPick.pts.push(p);
    if (alrPick.pts.length < alrPick.n) { ov.querySelector('.alrh').firstChild.textContent = '🔔 구간의 다른 쪽 끝을 누르세요 '; return; }
    const pts = alrPick.pts; ov.remove(); alrPick = null; alrAdd(Math.min(...pts), Math.max(...pts)); });
}
function renderAlm() {
  const f = document.getElementById('almF'); if (!f) return; const last = C[N - 1];
  f.innerHTML = `<div class="hint" style="margin:0 0 8px">가격이 선(또는 구간)을 <b>지날 때마다</b> 알려 드려요. 앱이 열려 있으면 1분마다 화면·소리·휴대폰 알림, 앱을 닫아도 휴대폰 알림을 연결해 두면 서버가 확인해 보내 드려요.</div>
    <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px"><button class="btn p" data-al="1">📍 차트에서 가격 찍기</button><button class="btn" data-al="2">▭ 구간 찍기 (두 번)</button></div>
    <div style="display:flex;gap:6px;align-items:center;margin-bottom:10px"><input id="alrIn" type="number" step="any" placeholder="가격 직접 입력" value="${last}" style="flex:1;min-width:0">
      <button class="btn" data-al="in">추가</button></div>
    <div style="color:#9AA0B4;font-size:12px;margin-bottom:4px">${D.name || D.key} 알림 ${ALR.length}개 · 현재가 ${pfx(last)}</div>` +
    (ALR.map(a => `<div class="it" style="cursor:default"><span style="color:#FFD54F">🔔</span><div style="flex:1"><div class="nm">${a.lo === a.hi ? pfx(a.lo) : pfx(a.lo) + ' ~ ' + pfx(a.hi) + ' 구간'}</div>
      <div class="ds">${a.lo === a.hi ? (last >= a.lo ? '지금 선 위 · 내려가며 지나면 알림' : '지금 선 아래 · 올라가며 지나면 알림') : (last > a.hi ? '지금 구간 위' : last < a.lo ? '지금 구간 아래' : '지금 구간 안')}</div></div>
      <span class="bt"><button data-ald="${a.id}" title="지우기">✕</button></span></div>`).join('') || '<div class="hint">아직 알림이 없어요.</div>');
}
function openAlm() { renderAlm(); document.getElementById('almm').classList.add('show'); }
document.getElementById('almF').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.ald) alrDel(b.dataset.ald);
  else if (b.dataset.al === 'in') { const v = parseFloat(document.getElementById('alrIn').value); alrAdd(v, v); }
  else if (b.dataset.al) alrStart(+b.dataset.al); });
document.getElementById('almF').addEventListener('keydown', e => e.stopPropagation());
document.getElementById('almm').addEventListener('click', e => { if (e.target.id === 'almm') e.target.classList.remove('show'); });
drawAlerts();

tb('bell', '알림', '가격 알림 — 선·구간을 지날 때마다', () => openAlm());
if (!D.easy) {   // 🙂 쉬운 화면: 지표 추가 · 템플릿 · 그리기 도구를 숨김 (설정에서 끄면 다시 보임)
  tb('fx', '지표', '지표 추가 ( / )', () => openDlg());
  tb('tmpl', '템플릿', '추천 조합 · 내 지표 세트', () => openDlg('pick'));
  tb('star', '즐겨찾기', '즐겨찾는 지표', () => openDlg('fav'));
} else { try { document.getElementById('tools').style.display = 'none'; } catch (e) {} }
// 차트 위에 보이는 것 (이평선 · 매물대 · 매수/매도 선 · 신호 …) — 원래 아래 줄 버튼을 대신 누름
const showBtns = () => [...bar1.querySelectorAll('button')].filter(b => b.dataset.o || b.dataset.f || b.textContent === '로그');
tb('eye', '표시', '차트에 보일 것 고르기', b => { const pick = () => dropMenu(b, [['차트에 보일 것', showBtns().map((x, i) => [i, x.textContent === '로그' ? '로그 눈금' : x.textContent, x.classList.contains('on')])],
  ['커서 정보', [['tip', '봉 정보 상자', !!PREF.tipBox]]]], v => { if (v === 'tip') { PREF.tipBox = !PREF.tipBox; savePref(); if (!PREF.tipBox) tip.style.display = 'none'; } else showBtns()[+v].click(); setTimeout(pick, 0); }); pick(); });
const rngBtns = () => [...bar1.querySelectorAll('button[data-r]')];
tb('', '기간 ▾', '보이는 기간', b => dropMenu(b, [['보이는 기간', rngBtns().map((x, i) => [i, x.textContent, x.classList.contains('on')])]], v => rngBtns()[+v].click()));
sep(bar0);
tb('undo', '', '되돌리기', undo); tb('redo', '', '다시 하기', redo);
{ const s1 = document.createElement('span'); s1.className = 'sp1'; bar0.appendChild(s1); }
function resetChart() {
  askYes('차트 설정을 처음 상태로 되돌릴까요?\n\n켠 지표 버튼 · 아래 패널 · 추가한 지표 · 자석 같은 설정과 그림 모양 기본값이 처음으로 돌아가요.\n(그린 그림 · 즐겨찾기 · 내 지표 세트는 그대로예요)', '되돌리기', () => {
  LS.set(PKEY, {fav: PREF.fav, sets: PREF.sets, recent: PREF.recent}); location.reload(); }); }
tb('reset', '초기화', '차트 설정을 처음 상태로', resetChart);
tb('camera', '', '차트 사진 저장', () => { try { const cv = main.takeScreenshot(); const a = document.createElement('a'); a.href = cv.toDataURL('image/png'); a.download = `${SYM}_${D.tf}.png`; a.click(); } catch (e) { say2('사진 저장을 못 했어요'); } });

document.addEventListener('keydown', e => {
  if (!FULL) return; const tg = e.target; if (tg && (tg.tagName === 'INPUT' || tg.tagName === 'SELECT')) return;
  if (e.key === 'Escape' && symm.classList.contains('show')) { openSearch(false); return; }
  if (e.key === 'Escape' && fly.classList.contains('show')) { fly.classList.remove('show'); return; }
  if (e.key === 'Enter' && TEMP && NEED[TOOL] >= 99) { e.preventDefault(); TEMP.pts.length = FIXED; finish(); return; }
  if (e.key === 'Escape' && TEMP && NEED[TOOL] >= 99 && FIXED >= 2) { TEMP.pts.length = FIXED; finish(); return; }
  if (e.altKey && !e.ctrlKey && !e.metaKey) { const k = e.shiftKey ? {KeyR: 'rect', KeyT: 'text'}[e.code] : {KeyT: 'trend', KeyH: 'hline', KeyJ: 'hray', KeyV: 'vline', KeyC: 'cross', KeyF: 'fib', KeyM: 'measure'}[e.code];
    if (k) { e.preventDefault(); setTool(k); return; } }
  if ((e.ctrlKey || e.metaKey) && (e.code === 'KeyY' || (e.shiftKey && e.code === 'KeyZ'))) { e.preventDefault(); redo(); return; }
  if (!e.ctrlKey && !e.metaKey && !e.altKey && e.key.length === 1 && /[0-9A-Za-z가-힣]/.test(e.key) && !document.querySelector('.modal.show')) { e.preventDefault(); openSearch(true, e.key); return; }
  if (e.key === 'Escape') { if (dsetm.classList.contains('show')) dsetm.classList.remove('show'); else if (setm.classList.contains('show')) setm.classList.remove('show'); else if (dlg.classList.contains('show')) dlg.classList.remove('show');
    else if (TEMP || TOOL !== 'cursor') setTool('cursor'); else if (SEL) { SEL = null; redraw(); } else if (OVL && !D.page) setFull(false); }
  else if ((e.key === 'Delete' || e.key === 'Backspace') && SEL) { e.preventDefault(); delSel(); }
  else if ((e.ctrlKey || e.metaKey) && (e.key === 'z' || e.key === 'Z')) { e.preventDefault(); undo(); }
  else if (e.key === '/' ) { e.preventDefault(); openDlg(); }
});
// 휴대폰: 아이콘만 있는 버튼은 꾹 누르면 이름(마우스를 올렸을 때 나오는 설명)을 보여 줌
if (MOBILE || (window.matchMedia && matchMedia('(pointer:coarse)').matches)) { let lpT = null, lpB = null;
  document.addEventListener('pointerdown', e => { const b = e.target.closest && e.target.closest('button[title],[data-a][title]'); clearTimeout(lpT); lpB = null;
    if (!b || !b.title || (b.textContent || '').trim().length > 1 || b.querySelector('.more')) return;
    lpT = setTimeout(() => { lpB = b; try { navigator.vibrate && navigator.vibrate(10); } catch (_) {} say2(b.title); }, 480); }, true);
  ['pointerup', 'pointercancel', 'pointermove'].forEach(ev => document.addEventListener(ev, e => { if (ev !== 'pointermove' || Math.abs(e.movementX) + Math.abs(e.movementY) > 6) clearTimeout(lpT); }, true));
  document.addEventListener('click', e => { if (lpB && e.target.closest && e.target.closest('button,[data-a]') === lpB) { e.stopPropagation(); e.preventDefault(); } lpB = null; }, true);
  document.addEventListener('contextmenu', e => { if (e.target.closest && e.target.closest('button')) e.preventDefault(); }, true); }
// 차트 메뉴: 처음부터 그리기 도구 · 지표가 보이는 큰 차트
if (D.page) { FULL = true; wrap.classList.add('full'); bar2.style.display = 'none'; setOvl(true); setTimeout(() => { applyInds(); redraw(); autoRefresh(); }, 0); }
else if (fe && fe.dataset.bfOrig != null) setOvl(false);
if (!D.page) setTimeout(() => applyInds(), 0);   // 분석 차트도 ƒx 지표를 그림
"""

from .tvtools import XT_ICONS as _XI, XT_JS as _XJ  # noqa: E402
FULL_JS = FULL_JS.replace("// ---------- 그리기 ----------\n", "ICON.keep = ICON.pin;\n" + _XI + _XJ + "// ---------- 그리기 ----------\n", 1)
from .search import tv_js as _tv_js
FULL_JS = _tv_js() + FULL_JS
from .tvauto import AUTO_CSS as _AC, AUTO_HTML as _AH, AUTO_JS as _AJ  # noqa: E402
FULL_CSS += _AC
FULL_HTML += _AH
FULL_JS = FULL_JS.replace("// 차트 메뉴: 처음부터 그리기 도구 · 지표가 보이는 큰 차트\n", _AJ + "// 차트 메뉴: 처음부터 그리기 도구 · 지표가 보이는 큰 차트\n", 1)
from .tvpro import PRO_CSS as _PC, PRO_JS as _PJ  # noqa: E402
FULL_CSS += _PC
FULL_JS = FULL_JS.replace("// 차트 메뉴: 처음부터 그리기 도구 · 지표가 보이는 큰 차트\n", _PJ + "// 차트 메뉴: 처음부터 그리기 도구 · 지표가 보이는 큰 차트\n", 1)
from .noemo import BOOT as _NB  # noqa: E402
FULL_JS += "\ntry { (() => {\n" + _NB + "\n})(); } catch (e) {}\n"   # 차트 안 글자도 이모지 없이

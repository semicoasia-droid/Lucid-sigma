"""🏠 홈 — 오늘 시장을 한눈에: 지수 · 시장 상태 · 주요 뉴스 · 다가오는 일정 · 매수 타이밍/바닥권 상위 · 관심종목 · 바로가기."""
from __future__ import annotations

import html
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import streamlit as st

from .. import deepscan as DS
from .. import momentum as MO
from .. import ui as UI
from .. import watchlist as W
from ..common import UP, DOWN, fmt_px

KST = timezone(timedelta(hours=9))

CSS = """<style>
.hm-hero{background:radial-gradient(900px 240px at 0% 0%,rgba(255,182,213,.16),transparent),radial-gradient(800px 240px at 100% 0%,rgba(170,215,255,.16),transparent),
  radial-gradient(700px 220px at 50% 120%,rgba(180,240,220,.12),transparent),#131722;border:1px solid #23283A;border-radius:18px;padding:20px 22px;margin-bottom:12px}
.hm-hero h1{font-size:28px;margin:0;color:#F2F4F8;letter-spacing:-.02em}.hm-hero .s{color:#8B90A0;font-size:13px;margin-top:4px}
.hm-sess{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.hm-sess span{font-size:12px;font-weight:700;padding:4px 10px;border-radius:999px;border:1px solid #2A2E39;color:#C6CAD6;background:#161B27}
.hm-sess span.on{border-color:#00C853;color:#00E676;background:rgba(0,200,83,.08)}
.hm-strip{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:8px;margin-bottom:12px}
.hm-q{background:#131722;border:1px solid #23283A;border-radius:12px;padding:8px 10px;min-width:0}.hm-q .l{font-size:11px;color:#8B90A0;white-space:nowrap}
.hm-q .v{font-size:15px;font-weight:800;color:#E6E8EE;font-variant-numeric:tabular-nums}.hm-q .c{font-size:12px;font-weight:700}
.hm-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:12px}
.hm-card{background:linear-gradient(160deg,#171B26 0%,#131722 100%);border:1px solid #23283A;border-radius:16px;padding:14px 16px;min-width:0}
.hm-card h5{margin:0 0 10px;font-size:13px;color:#8B90A0;font-weight:700}
.hm-row{display:flex;justify-content:space-between;gap:10px;align-items:center;padding:6px 0;border-bottom:1px dashed #1E2433;font-size:13px}
.hm-row:last-child{border-bottom:none}.hm-row .n{color:#E6E8EE;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.hm-row .r{color:#9AA0B4;white-space:nowrap;font-variant-numeric:tabular-nums}
.hm-news a{display:block;text-decoration:none;padding:7px 0;border-bottom:1px dashed #1E2433}.hm-news a:last-child{border-bottom:none}
.hm-news .t{color:#E6E8EE;font-size:13.5px;font-weight:700;line-height:1.45}.hm-news .m{color:#6B7085;font-size:11.5px;margin-top:2px}
.hm-badge{font-size:10.5px;font-weight:800;padding:1px 6px;border-radius:5px;margin-right:5px}
@media (max-width:1100px){.hm-strip{grid-template-columns:repeat(4,minmax(0,1fr))}.hm-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:640px){.hm-strip{grid-template-columns:repeat(2,minmax(0,1fr))}.hm-grid{grid-template-columns:1fr}.hm-hero h1{font-size:22px}}
</style>"""


def _sessions() -> list[tuple[str, bool]]:
    now = datetime.now(KST)
    wd, hm = now.weekday(), now.hour * 60 + now.minute
    kr = wd < 5 and 9 * 60 <= hm < 15 * 60 + 30
    # 미국 정규장(서머타임 무시 근사: 23:30~06:00 KST, 겨울 기준)
    us = (wd < 5 and hm >= 23 * 60 + 30) or (0 < wd <= 5 and hm < 6 * 60)
    return [("🇰🇷 한국 정규장", kr), ("🇺🇸 미국 정규장", us), ("₿ 코인 24시간", True)]


@st.cache_data(ttl=60, show_spinner=False)
def _strip():
    try:
        from .. import news_feed as NF
        return NF.market_strip()
    except Exception:
        return []


@st.cache_data(ttl=120, show_spinner=False)
def _news(watch: tuple = ()):
    try:
        from .. import news_feed as NF
        feed = NF.get_feed([{"ticker": t, "name": n} for t, n in watch], translate_limit=30)
        return NF.top_stories(feed.get("items", []), n=6)
    except Exception:
        return []


@st.cache_data(ttl=1800, show_spinner=False)
def _events():
    try:
        from . import calendar as CAL
        return CAL.upcoming_events(7)[:8]
    except Exception:
        return []


def _go(page: str, ticker: str | None = None):
    st.session_state["page"] = page
    if ticker:
        st.session_state["ticker"] = ticker


def render():
    st.markdown(CSS, unsafe_allow_html=True)
    UI.browser_translate()
    now = datetime.now(KST)
    # 지수 · 뉴스 · 일정을 동시에 받되, 오래 걸리는 것은 기다리지 않고 먼저 화면을 보여 준 뒤 다음 갱신 때 채운다
    # (서버가 막 깨어난 직후엔 뉴스 수집·번역이 1분 넘게 걸릴 수 있음)
    ex = ThreadPoolExecutor(max_workers=3)
    futs = {"strip": ex.submit(_strip), "news": ex.submit(_news, tuple((d["ticker"], d.get("name") or "") for d in W.load())), "events": ex.submit(_events)}
    got, pending = {}, []
    with st.spinner("오늘의 시장 정보를 불러오는 중…"):
        for k, f in futs.items():
            try:
                got[k] = f.result(timeout={"strip": 8, "news": 10, "events": 8}[k])
            except Exception:
                got[k] = []
                pending.append(k)
    ex.shutdown(wait=False)
    strip, news, events = got["strip"], got["news"], got["events"]
    sess = "".join(f"<span class='{'on' if on else ''}'>{'● ' if on else ''}{nm}{' 진행 중' if on else ' 휴장'}</span>" for nm, on in _sessions())
    st.markdown(f"<div class='hm-hero'><h1>오늘의 시장 한눈에</h1><div class='s'>{now:%Y년 %m월 %d일 %H:%M} KST · Lucid-sigma</div>"
                f"<div class='hm-sess'>{sess}</div></div>", unsafe_allow_html=True)

    if pending:
        st.caption("⏳ " + " · ".join({"strip": "지수", "news": "뉴스", "events": "일정"}[k] for k in pending)
                   + " 를 불러오는 중입니다. 잠시 후 자동으로 채워집니다.")
    if strip:
        cells = ""
        for r in strip[:8]:
            ch = r.get("chg") if r.get("chg") is not None else r.get("chg_pct")
            col = "#8B90A0" if ch is None else UP if ch >= 0 else DOWN
            val = r.get("last") if r.get("last") is not None else r.get("value")
            cells += (f"<div class='hm-q'><div class='l'>{html.escape(str(r.get('label', '')))}</div>"
                      f"<div class='v'>{fmt_px(val) if val is not None else '-'}</div>"
                      f"<div class='c' style='color:{col}'>{'' if ch is None else f'{ch:+.2f}%'}</div></div>")
        st.markdown(f"<div class='hm-strip'>{cells}</div>", unsafe_allow_html=True)

    # ① 뉴스 · 일정 · 관심종목
    nh = "".join(
        f"<a href='{html.escape(n.get('url') or '#')}' target='_blank'><div class='t'>"
        f"{'<span class=hm-badge style=background:#EF535033;color:#FF8A80>속보</span>' if n.get('breaking') else ''}"
        + (html.escape(n['title_ko']) if n.get('title_ko') else
           f"<span class='{'bf-tr' if n.get('lang') != 'ko' else ''}'>{html.escape(n.get('title') or '')}</span>") + "</div>"
        f"<div class='m'>{html.escape(str(n.get('source', '')))}</div></a>" for n in news[:6]) or "<div class='small'>뉴스를 불러오지 못했습니다.</div>"
    eh = "".join(
        f"<div class='hm-row'><span class='n'>{'📊' if e.get('kind') == 'earnings' else '🏛'} {html.escape(str(e.get('title', '')))}</span>"
        f"<span class='r'>{'오늘' if e.get('days') == 0 else 'D-' + str(e.get('days'))}</span></div>"
        for e in events) or "<div class='small'>7일 안에 주요 일정이 없습니다.</div>"
    wl = W.load()[:8]
    try:
        from .. import watchscores as WS
        sc, _ = WS.get([d["ticker"] for d in wl], max_age_sec=10 ** 9)
    except Exception:
        sc = {}
    wh = ""
    for d in wl:
        s = sc.get(d["ticker"]) or {}
        b = s.get("bottom")
        wh += (f"<div class='hm-row'><span class='n'>{html.escape(s.get('name') or d.get('name') or d['ticker'])}</span>"
               f"<span class='r'>{fmt_px(s.get('close')) if s.get('close') else ''} · 바닥 {'-' if b is None else f'{b:.0f}'}</span></div>")
    wh = wh or "<div class='small'>관심종목이 없습니다. 종목 분석에서 ☆ 를 눌러 등록하세요.</div>"
    st.markdown(f"<div class='hm-grid'><div class='hm-card hm-news'><h5>📡 지금 중요한 뉴스</h5>{nh}</div>"
                f"<div class='hm-card'><h5>📅 다가오는 일정 (7일)</h5>{eh}</div>"
                f"<div class='hm-card'><h5>⭐ 관심종목</h5>{wh}</div></div>", unsafe_allow_html=True)

    # ② 매수 타이밍 · 바닥권 상위
    picks = []
    for mk in ("us", "kr"):
        res = MO.load(mk) or {}
        picks += [dict(r, _mk=mk) for r in res.get("rows", []) if r.get("label_key") == "buy"][:4]
    ph = "".join(f"<div class='hm-row'><span class='n'>{html.escape(str(r.get('name') or r['ticker']))[:22]}</span>"
                 f"<span class='r'>{r['ticker']} · {r.get('score', 0):.0f}점</span></div>" for r in picks[:8]) or "<div class='small'>지금 '매수 적기' 종목이 없습니다.</div>"
    res = DS.load() or {}
    bots = sorted([r for r in res.get("rows", []) if r.get("total") is not None], key=lambda r: -r["total"])[:8]
    bh = "".join(f"<div class='hm-row'><span class='n'>{html.escape(str(r.get('name') or r['ticker']))[:22]}</span>"
                 f"<span class='r'>{r['ticker']} · {r['total']:.0f}점</span></div>" for r in bots) or "<div class='small'>바닥권 스캔 결과가 없습니다.</div>"
    st.markdown(f"<div class='hm-grid'><div class='hm-card'><h5>🚀 성장주 매수 적기 (미국·한국)</h5>{ph}</div>"
                f"<div class='hm-card'><h5>🔥 바닥권 상위</h5>{bh}</div>"
                f"<div class='hm-card'><h5>🧭 오늘 이렇게 써 보세요</h5>"
                f"<div class='hm-row'><span class='n'>⚡ 단타 추천</span><span class='r'>지금 살 종목 · 매수/매도 가격</span></div>"
                f"<div class='hm-row'><span class='n'>📈 종목 분석</span><span class='r'>바닥·고점 점수 · 매매 플랜</span></div>"
                f"<div class='hm-row'><span class='n'>🧠 스마트머니</span><span class='r'>외국인·기관이 사는 종목</span></div>"
                f"<div class='hm-row'><span class='n'>🌐 매크로</span><span class='r'>금리 확률 · 시장 체력</span></div></div></div>",
                unsafe_allow_html=True)

    # ③ 바로가기 (누르면 해당 메뉴로)
    st.markdown("<div class='small' style='margin:4px 0 6px'>바로가기</div>", unsafe_allow_html=True)
    links = [("⚡ 단타 추천", "⚡ 단타"), ("📈 종목 분석", "종목 분석"), ("📡 실시간 뉴스", "📡 실시간 뉴스"), ("🏆 시가총액", "🏆 시가총액"),
             ("🚀 매수 타이밍", "🚀 모멘텀"), ("🔥 바닥권", "🔥 바닥권 종목"), ("🧠 스마트머니", "스마트머니"), ("🌐 매크로", "매크로·심리")]
    cols = st.columns(4)
    for i, (lbl, pg) in enumerate(links):
        if cols[i % 4].button(lbl, key=f"hm_go_{i}", width="stretch"):
            _go(pg)
            st.rerun(scope="app")   # 홈은 실시간 갱신 영역 안에 있어서, 메뉴 이동은 앱 전체를 다시 그려야 함
    st.caption("공개 데이터를 규칙대로 계산한 참고 정보입니다. 미래 수익을 보장하지 않으며 투자 권유가 아닙니다.")

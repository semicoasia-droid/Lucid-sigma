"""🏠 홈 — 오늘 시장을 한눈에: 지수 · 시장 상태 · 주요 뉴스 · 다가오는 일정 · 매수 타이밍/바닥권 상위 · 관심종목 · 바로가기."""
from __future__ import annotations

import html
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import streamlit as st

from .. import deepscan as DS
from .. import momentum as MO
from .. import signals as SG
from .. import sizer as SZ
from .. import ui as UI
from .. import userstore as US
from .. import watchlist as W
from ..common import UP, DOWN, fmt_px

KST = timezone(timedelta(hours=9))

CSS = """<style>
.hm-hero{background:radial-gradient(900px 240px at 0% 0%,rgba(255,182,213,.16),transparent),radial-gradient(800px 240px at 100% 0%,rgba(170,215,255,.16),transparent),
  radial-gradient(700px 220px at 50% 120%,rgba(180,240,220,.12),transparent),#131722;border:1px solid #23283A;border-radius:18px;padding:20px 22px;margin-bottom:12px}
.hm-hero h1{font-size:28px;margin:0;color:#F2F4F8;letter-spacing:-.02em}.hm-hero .s{color:#8B90A0;font-size:13px;margin-top:4px}
.hm-sess{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.hm-sess span{font-size:12px;font-weight:700;padding:4px 10px;border-radius:999px;border:1px solid #2A2E39;color:#C6CAD6;background:#161B27}
.hm-sess span.on{border-color:#00C853;color:#00E676;background:rgba(0,200,83,.08)}.hm-sess small{font-size:11.5px;font-weight:600;opacity:.75}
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
.td-h{display:flex;align-items:center;gap:8px;margin:14px 0 8px;font-size:17px;font-weight:800;color:#F2F4F8;flex-wrap:wrap}
.td-h .no{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:50%;background:#FFD54F;color:#131722;font-size:13px}
.td-h .sub{font-size:12px;color:#8B90A0;font-weight:500}
.td-lights{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.td-light{border-radius:14px;padding:12px 14px;border:1px solid #23283A;background:#131722;min-width:0}
.td-light .t{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:#C6CAD6;font-weight:700}
.td-light .big{font-size:20px;font-weight:900;margin:4px 0 2px}.td-light .a{font-size:12.5px;color:#C6CAD6;line-height:1.55}
.td-light .rk{font-size:11.5px;color:#8B90A0;margin-top:6px}
.td-pick{background:linear-gradient(160deg,#171B26 0%,#131722 100%);border:1px solid #23283A;border-radius:14px;padding:12px 14px;margin-bottom:6px}
.td-pick .n{font-size:16px;font-weight:800;color:#F2F4F8}.td-pick .tk{font-size:12px;color:#8B90A0;margin-left:6px}
.td-pick .why{font-size:12.5px;color:#9AA0B4;margin:4px 0 8px}
.td-lv{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.td-lv div{background:#0F131C;border-radius:8px;padding:6px 8px;min-width:0}.td-lv span{display:block;font-size:11px;color:#8B90A0}
.td-lv b{font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}
.td-note{font-size:12px;color:#8B90A0;margin:2px 0 8px;line-height:1.5}
.td-tab{display:grid;grid-template-columns:minmax(0,1fr) auto;column-gap:14px}
.td-chk{display:contents}.td-chk>span{padding:7px 0;border-bottom:1px dashed #1E2433;font-size:13.5px;white-space:nowrap}
.td-chk:last-child>span{border-bottom:none}.td-chk .n{color:#E6E8EE;font-weight:700;min-width:0;overflow:hidden;text-overflow:ellipsis}
@media (max-width:640px){.td-lights{grid-template-columns:1fr}.td-lv{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:1100px){.hm-strip{grid-template-columns:repeat(4,minmax(0,1fr))}.hm-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:640px){.hm-strip{grid-template-columns:repeat(2,minmax(0,1fr))}.hm-grid{grid-template-columns:1fr}.hm-hero h1{font-size:22px}}
</style>"""


SESSIONS = [("🇰🇷 한국 프리장", "kr_pre"), ("🇰🇷 한국 정규장", "kr"), ("🇺🇸 미국 프리장", "us_pre"), ("🇺🇸 미국 정규장", "us"),
            ("₿ 코인 24시간", "")]


def _sessions() -> list[tuple[str, str, str]]:
    """(이름, 상태, 시장 키) — 상태: open · pre(개장 전) · post(장 마감) · holiday(주말·공휴일만). 미국은 뉴욕 시각·서머타임 반영.
    한국 프리장 = 넥스트레이드(NXT) 08:00~08:50 · 미국 프리장 = 뉴욕 04:00~09:30 (한국 18:00, 서머타임 17:00)."""
    from .. import market_hours as MH
    return [(nm, MH.state_kst(mk) if mk else "open", mk) for nm, mk in SESSIONS]


_IPO_POOL = ThreadPoolExecutor(max_workers=1)


def _ipo_today():
    """④ 공모주 — 오늘 청약 중이거나 내일 시작하는 한국 공모주가 있을 때만 보인다 (불러오기가 늦으면 이번엔 건너뜀)."""
    try:
        from .. import ipo_data as I
        rows = _IPO_POOL.submit(I.kr_schedule).result(timeout=4)
    except Exception:  # noqa: BLE001
        return
    mine = US.setting("ipo_brokers", []) or []
    hot = [r for r in rows if r["status"][0] == 0 or r["status"][1] == "내일 청약"]
    if not hot:
        return
    st.markdown("<div class='td-h'><span class='no'>4</span>공모주 청약 <span class='sub'>계좌만 있으면 소액으로 넣을 수 있어요</span></div>",
                unsafe_allow_html=True)
    body = ""
    for r in hot[:6]:
        v = r["verdict"]
        col = {"good": "#00E676", "bad": "#FF8A80", "soso": "#FFB74D"}.get(v["key"], "#8B90A0")
        brs = [b for b in r["brokers"] if b in mine] or r["brokers"]
        body += (f"<div class='td-chk'><span class='n'>{html.escape(r['name'])} <span style='color:#8B90A0;font-weight:600'>"
                 f"· {html.escape(r['status'][1])} · {html.escape(', '.join(brs[:2]))}</span></span>"
                 f"<span style='color:{col}'>{html.escape(v['label'])}</span></div>")
    st.markdown(f"<div class='hm-card td-tab'>{body}</div>", unsafe_allow_html=True)
    if st.button("🎟️ 공모주 자세히 보기", key="td_ipo", width="stretch"):
        _go("📅 일정")
        st.rerun(scope="app")


@st.fragment(run_every=30)
def _hero():
    """맨 위 '오늘의 시장 한눈에' — 시각·장 상태·남은 시간을 30초마다 스스로 갱신 (실시간 자동 갱신을 꺼 둬도)."""
    from .. import market_hours as MH
    now = datetime.now(timezone(timedelta(hours=9)))
    lab = {"open": "진행 중", "pre": "개장 전", "post": "장 마감", "holiday": "휴장"}
    cells = []
    for nm, s, mk in _sessions():
        left = ""
        if mk:
            left = f" · {MH.countdown(mk)}"
            if s != "open":   # 개장 전이면 한국 시각으로 몇 시에 여는지
                nx = MH.next_open(mk).astimezone(MH.KST)
                left += f" ({'' if nx.date() == now.date() else '내일 ' if (nx.date() - now.date()).days == 1 else f'{nx:%m/%d} '}{nx:%H:%M})"
            left = f" <small>{left}</small>"
        word = "끝" if mk.endswith("_pre") and s == "post" else lab[s]
        cells.append(f"<span class='{'on' if s == 'open' else ''}'>{'● ' if s == 'open' else ''}{nm} {word}{left}</span>")
    st.markdown(f"<div class='hm-hero'><h1>오늘의 시장 한눈에</h1><div class='s'>{now:%Y년 %m월 %d일 %H:%M} KST · Lucid-sigma</div>"
                f"<div class='hm-sess'>{''.join(cells)}</div></div>", unsafe_allow_html=True)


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


@st.cache_data(ttl=1800, show_spinner=False)
def _lights():
    out = {}
    for mk in ("kr", "us", "crypto"):
        try:
            out[mk] = SG.light(mk)
        except Exception:
            out[mk] = None
    return out


def _fmt_lv(v, mk: str) -> str:
    if v is None:
        return "-"
    return f"{v:,.0f}" if mk == "kr" else f"${v:,.2f}"


def _today(lights: dict):
    """✅ 오늘 할 일 — ① 시장 신호등 ② 오늘의 후보 3개 ③ 내 관심종목 점검."""
    try:   # 화면에 뜬 추천을 성적표용으로 기록 (원본이 바뀐 경우에만 저장, 화면을 막지 않게)
        import threading
        threading.Thread(target=SG.log_signals, daemon=True).start()
        SG.resolve_async()
    except Exception:
        pass
    st.markdown("<div class='td-h'>✅ 오늘 할 일 <span class='sub'>위에서부터 순서대로 확인하세요</span></div>", unsafe_allow_html=True)

    # ① 시장 신호등
    st.markdown("<div class='td-h'><span class='no'>1</span>오늘 시장 상태 <span class='sub'>색깔에 따라 살지 말지, 얼마나 살지 정합니다</span></div>",
                unsafe_allow_html=True)
    cells = ""
    for mk in ("kr", "us", "crypto"):
        L = lights.get(mk)
        if not L:
            cells += f"<div class='td-light'><div class='t'>{SG.INDEX[mk][1]}</div><div class='a'>불러오는 중…</div></div>"
            continue
        chg = f" ({'+' if L['chg5'] > 0 else ''}{L['chg5']}, 5일)" if L.get("chg5") else ""
        cells += (f"<div class='td-light' style='border-color:{L['color']}66;background:linear-gradient(160deg,{L['color']}14,#131722 70%)'>"
                  f"<div class='t'><span>{html.escape(L['label'])}</span><span style='color:#8B90A0;font-weight:500'>{L['score']}점{chg}</span></div>"
                  f"<div class='big' style='color:{L['color']}'>{L['emoji']} {L['name']}</div><div class='a'>{html.escape(L['advice'])}</div>"
                  f"<div class='rk'>1번에 잃어도 되는 돈: 총액의 {L['risk']:g}% · 주식 비중 최대 {L['expo']}%</div></div>")
    st.markdown(f"<div class='td-lights'>{cells}</div>", unsafe_allow_html=True)
    with st.expander("🚦 신호등은 어떻게 정하나요?"):
        for mk in ("kr", "us", "crypto"):
            L = lights.get(mk)
            if L:
                st.markdown(f"**{L['label']} — {L['emoji']} {L['score']}점** ({L['asof']} 종가 기준)  \n"
                            + "  \n".join(f"{'✅' if ok else '❌'} {html.escape(t)}" for ok, t in L["checks"]))
        st.caption("200일선 위 35 · 50일선>200일선 20 · 50일선 상승 15 · 50일선 위 15 · 변동성 15점 → 70점 이상 🟢, 40~69 🟡, 40 미만 🔴. "
                   "과거 10년 재현에서 🔴 일 때 추세 매수 신호의 성적이 크게 떨어졌습니다 (📊 신호 성적표 참고).")

    # ② 오늘의 후보 3개
    st.markdown("<div class='td-h'><span class='no'>2</span>오늘의 후보 3개 <span class='sub'>매수 구간 · 손절가 · 목표가를 정해 두고 그대로만</span></div>",
                unsafe_allow_html=True)
    rows = []
    for mk in ("kr", "us"):
        res = MO.load(mk) or {}
        rows += [dict(r, _mk=mk) for r in res.get("rows", []) if r.get("label_key") == "buy" and r.get("stop") and r.get("price")]
    rank = {"g": 0, "y": 1, "r": 2}
    rows.sort(key=lambda r: (rank.get((lights.get(r["_mk"]) or {}).get("code", "y"), 1), -(r.get("score") or 0)))
    picks = rows[:3]
    note = SG.track_note("mom_buy")
    if note:
        st.markdown(f"<div class='td-note'>📊 이 신호(추세 눌림)의 과거 성적 — {html.escape(note)}. "
                    "우위가 크지 않으니 <b>손절가를 꼭 지키는 것</b>이 핵심입니다.</div>", unsafe_allow_html=True)
    if not picks:
        st.info("오늘은 조건(성장·추세·타이밍)을 모두 만족하는 종목이 없습니다. **쉬는 것도 매매입니다.** "
                "🔥 바닥권 종목이나 ⭐ 관심종목을 지켜보세요.")
    for i, r in enumerate(picks):
        mk = r["_mk"]
        px, stop, tgt = float(r["price"]), float(r["stop"]), float(r.get("target") or 0)
        L = lights.get(mk) or {}
        red = L.get("code") == "r"
        lo, hi = r.get("entry_lo"), r.get("entry_hi")
        flag = (f"<div class='td-note' style='color:#FF8A80'>🔴 {html.escape(L.get('label', ''))} 시장이 '쉬기' 상태라 오늘은 지켜보기만 권합니다.</div>"
                if red else "")
        rr = r.get("rr") or 0
        st.markdown(
            f"<div class='td-pick'><div><span class='n'>{'🇺🇸' if mk == 'us' else '🇰🇷'} {html.escape(UI.short_name(r.get('name') or r['ticker'], 26))}</span>"
            f"<span class='tk'>{html.escape(r['ticker'])} · 점수 {r.get('score', 0):.0f}</span></div>"
            f"<div class='why'>{html.escape(str(r.get('reason') or ''))}</div>"
            f"<div class='td-lv'><div><span>현재가</span><b>{_fmt_lv(px, mk)}</b></div>"
            f"<div><span>매수 구간</span><b style='color:#90CAF9'>{_fmt_lv(lo, mk)}~{_fmt_lv(hi, mk)}</b></div>"
            f"<div><span>손절가</span><b style='color:#FF8A80'>{_fmt_lv(stop, mk)} ({(stop / px - 1) * 100:+.1f}%)</b></div>"
            f"<div><span>목표가</span><b style='color:#00E676'>{_fmt_lv(tgt, mk)} ({(tgt / px - 1) * 100:+.1f}%)</b></div></div>"
            f"<div class='td-note' style='margin-top:6px'>손익비 {rr:.1f} : 1 — 손절 1번에 잃는 돈의 {rr:.1f}배를 노리는 자리. "
            f"매수 구간 밖이면 들어올 때까지 기다리세요.</div>{flag}</div>",
            unsafe_allow_html=True)
        b1, b2 = st.columns([1, 2])
        if b1.button("📈 차트·분석 보기", key=f"td_go_{i}", width="stretch"):
            _go("종목 분석", r["ticker"])
            st.rerun(scope="app")
        with b2.expander("🧮 얼마나 살까?"):
            SZ.render(px, stop, tgt, r["ticker"], mk, key=f"td_sz_{i}", light_color=L.get("code"))
    with st.expander("🧮 다른 종목 계산기 (매수가 · 손절가를 직접 입력)"):
        SZ.render(None, None, None, "", "kr", key="td_sz_free", light_color=(lights.get("kr") or {}).get("code"))

    # ③ 내 관심종목 점검
    st.markdown("<div class='td-h'><span class='no'>3</span>내 관심종목 점검 <span class='sub'>고점 신호는 일부 팔기, 바닥 신호는 나눠 사기 검토</span></div>",
                unsafe_allow_html=True)
    wl = W.load()
    if not wl:
        st.caption("관심종목이 없습니다. 종목 분석에서 ☆ 를 눌러 등록하면 매일 여기서 점검해 드립니다.")
    else:
        try:
            from .. import watchscores as WS
            sc, _ = WS.get([d["ticker"] for d in wl], max_age_sec=6 * 3600)
        except Exception:
            sc = {}
        flagged, calm, wait = [], 0, 0
        for d in wl:
            s = sc.get(d["ticker"]) or {}
            if not s:
                wait += 1
                continue
            nm = html.escape(UI.short_name(s.get("name") or d.get("name") or d["ticker"], 22))
            top, bot = s.get("top"), s.get("bottom")
            if top is not None and top >= 70:
                flagged.append((0, f"<div class='td-chk'><span class='n'>{nm}</span><span style='color:#FF8A80'>🔴 고점 신호 {top:.0f}점 — 일부 익절 검토</span></div>"))
            elif bot is not None and bot >= 70:
                flagged.append((1, f"<div class='td-chk'><span class='n'>{nm}</span><span style='color:#00E676'>🟢 바닥권 {bot:.0f}점 — 나눠 사기 검토</span></div>"))
            elif s.get("dd52") is not None and s["dd52"] <= -30:
                flagged.append((2, f"<div class='td-chk'><span class='n'>{nm}</span><span style='color:#FFB74D'>⚠️ 고점 {s['dd52']:.0f}% · 손절가 확인</span></div>"))
            else:
                calm += 1
        body = "".join(h for _, h in sorted(flagged, key=lambda x: x[0])[:8])
        if calm:
            body += f"<div class='td-chk'><span class='n' style='color:#8B90A0'>그 밖의 {calm}종목</span><span style='color:#8B90A0'>➖ 특별한 신호 없음</span></div>"
        if wait:
            body += f"<div class='td-chk'><span class='n' style='color:#8B90A0'>{wait}종목</span><span style='color:#8B90A0'>⏳ 점수 계산 중</span></div>"
        st.markdown(f"<div class='hm-card td-tab'>{body}</div>", unsafe_allow_html=True)
    _ipo_today()
    c1, c2 = st.columns(2)
    if c1.button("📊 이 신호들이 실제로 맞았는지 보기", key="td_score", width="stretch"):
        _go("📊 성적표")
        st.rerun(scope="app")
    if c2.button("⚡ 오늘 단타 추천 보기", key="td_dt", width="stretch"):
        _go("⚡ 단타")
        st.rerun(scope="app")
    st.markdown("<div class='td-h' style='margin-top:22px'>📰 시장 정보</div>", unsafe_allow_html=True)


def render():
    st.markdown(CSS, unsafe_allow_html=True)
    UI.browser_translate()
    now = datetime.now(KST)
    # 지수 · 뉴스 · 일정을 동시에 받되, 오래 걸리는 것은 기다리지 않고 먼저 화면을 보여 준 뒤 다음 갱신 때 채운다
    # (서버가 막 깨어난 직후엔 뉴스 수집·번역이 1분 넘게 걸릴 수 있음)
    ex = ThreadPoolExecutor(max_workers=4)
    futs = {"strip": ex.submit(_strip), "news": ex.submit(_news, tuple((d["ticker"], d.get("name") or "") for d in W.load())), "events": ex.submit(_events),
            "lights": ex.submit(_lights)}
    got, pending = {}, []
    with st.spinner("오늘의 시장 정보를 불러오는 중…"):
        for k, f in futs.items():
            try:
                got[k] = f.result(timeout={"strip": 8, "news": 10, "events": 8, "lights": 10}[k])
            except Exception:
                got[k] = {} if k == "lights" else []
                pending.append(k)
    ex.shutdown(wait=False)
    strip, news, events = got["strip"], got["news"], got["events"]
    _hero()

    if pending:
        st.caption("⏳ " + " · ".join({"strip": "지수", "news": "뉴스", "events": "일정", "lights": "시장 신호등"}[k] for k in pending)
                   + " 를 불러오는 중입니다. 잠시 후 자동으로 채워집니다.")
    _today(got["lights"] or {})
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
    from .. import edge as EG
    picks, pedge = [], []
    for mk in ("kr", "us"):
        res = MO.load(mk) or {}
        rows_ = res.get("rows", [])
        pedge += [dict(r, _mk=mk, market=mk) for r in rows_ if r.get("edge")]
        picks += [dict(r, _mk=mk) for r in rows_ if r.get("label_key") == "buy" and not r.get("edge")][:4]
    ph = EG.rows_html(pedge, "pull", 4) + "".join(
        f"<div class='hm-row'><span class='n'>{html.escape(UI.short_name(r.get('name') or r['ticker'], 22))}</span>"
        f"<span class='r'>{r['ticker']} · {r.get('score', 0):.0f}점</span></div>" for r in picks[:max(0, 8 - min(4, len(pedge)))])         or "<div class='small'>지금 '매수 적기' 종목이 없습니다.</div>"
    res = DS.load() or {}
    bedge = [r for r in res.get("rows", []) if r.get("edge")]
    bots = sorted([r for r in res.get("rows", []) if r.get("total") is not None and not r.get("edge")], key=lambda r: -r["total"])
    bh = EG.rows_html(bedge, "bf", 4) + "".join(
        f"<div class='hm-row'><span class='n'>{html.escape(UI.short_name(r.get('name') or r['ticker'], 22))}</span>"
        f"<span class='r'>{r['ticker']} · {r['total']:.0f}점</span></div>" for r in bots[:max(0, 8 - min(4, len(bedge)))])         or "<div class='small'>바닥권 스캔 결과가 없습니다.</div>"
    if pedge or bedge:
        bh += "<div class='small' style='margin-top:4px'>✅ = 과거 10년 재현에서 승률·수익이 확인된 조건 통과 (📊 성적표에서 근거 확인)</div>"
    st.markdown(f"<div class='hm-grid'><div class='hm-card'><h5>🚀 성장주 매수 적기 (한국·미국)</h5>{ph}</div>"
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

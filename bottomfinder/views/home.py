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
.hm-hero h1{font-size:26px;margin:0;color:#F2F4F8;letter-spacing:-.02em}.hm-hero .s{color:#8B90A0;font-size:13px;margin-top:4px}
.hm-mks{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:14px}.hm-mk{background:rgba(14,17,23,.55);border:1px solid #2A2E39;border-radius:14px;padding:12px 14px;min-width:0}.hm-mk .t{font-size:13px;color:#C6CAD6;font-weight:800;display:flex;align-items:center;gap:6px}.hm-mk .f{font-size:16px}.hm-mk .st{font-size:18px;font-weight:800;color:#8B90A0;margin-top:6px;display:flex;align-items:center;gap:7px;white-space:nowrap}.hm-mk .st i{width:8px;height:8px;border-radius:50%;background:currentColor;box-shadow:0 0 0 4px rgba(0,230,118,.15);flex:0 0 8px}.hm-mk.open{border-color:rgba(0,200,83,.55)}.hm-mk.open .st{color:#00E676}.hm-mk.pre{border-color:rgba(255,183,77,.55)}.hm-mk.pre .st{color:#FFB74D}.hm-mk.pre .st i{box-shadow:0 0 0 4px rgba(255,183,77,.15)}.hm-mk .sub{font-size:13px;color:#C6CAD6;margin-top:3px;font-variant-numeric:tabular-nums}.hm-mk .sc{font-size:12px;color:#6B7085;margin-top:8px;padding-top:7px;border-top:1px dashed #262C3A;font-variant-numeric:tabular-nums}
.hm-sess{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.hm-sess span{font-size:12px;font-weight:700;padding:4px 10px;border-radius:999px;border:1px solid #2A2E39;color:#C6CAD6;background:#161B27}
.hm-sess span.on{border-color:#00C853;color:#00E676;background:rgba(0,200,83,.08)}.hm-sess small{font-size:12px;font-weight:600;opacity:.75}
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
.hm-news .t{color:#E6E8EE;font-size:14px;font-weight:700;line-height:1.45}.hm-news .m{color:#6B7085;font-size:12px;margin-top:2px}
.hm-badge{font-size:11px;font-weight:800;padding:1px 6px;border-radius:5px;margin-right:5px}
.td-h{display:flex;align-items:center;gap:8px;margin:14px 0 8px;font-size:18px;font-weight:800;color:#F2F4F8;flex-wrap:wrap}
.td-h .no{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:50%;background:#FFD54F;color:#131722;font-size:13px}
.td-ck{display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:8px;flex:none;
  background:linear-gradient(140deg,#34D399 0%,#10B981 55%,#059669 100%);box-shadow:0 0 0 1px rgba(255,255,255,.08) inset,0 4px 12px rgba(16,185,129,.35)}
.td-ck svg{width:16px;height:16px}
.td-h .sub{font-size:12px;color:#8B90A0;font-weight:500}
.td-lights{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.td-light{border-radius:14px;padding:12px 14px;border:1px solid #23283A;background:#131722;min-width:0}
.td-light .t{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:#C6CAD6;font-weight:700}
.td-light .big{font-size:20px;font-weight:900;margin:4px 0 2px}.td-light .a{font-size:13px;color:#C6CAD6;line-height:1.55}
.td-light .rk{font-size:12px;color:#8B90A0;margin-top:6px}
.td-pick{background:linear-gradient(160deg,#171B26 0%,#131722 100%);border:1px solid #23283A;border-radius:14px;padding:12px 14px;margin-bottom:6px}
.td-pick .n{font-size:16px;font-weight:800;color:#F2F4F8}.td-pick .tk{font-size:12px;color:#8B90A0;margin-left:6px}
.td-pick .why{font-size:13px;color:#9AA0B4;margin:4px 0 8px}
.td-lv{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.td-lv div{background:#0F131C;border-radius:8px;padding:6px 8px;min-width:0}.td-lv span{display:block;font-size:11px;color:#8B90A0}
.td-lv b{font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}
.td-note{font-size:12px;color:#8B90A0;margin:2px 0 8px;line-height:1.5}
.td-tab{display:grid;grid-template-columns:minmax(0,1fr) auto;column-gap:14px}
.td-risk{font-size:13.5px;line-height:1.65;color:#C6CAD6}.td-risk p{margin:0}.td-risk p+p{margin-top:8px;padding-top:8px;border-top:1px dashed #1E2433}
.st-key-td_btns{margin-top:18px}
.td-chk{display:contents}.td-chk>span{padding:7px 0;border-bottom:1px dashed #1E2433;font-size:14px;white-space:nowrap}
.td-chk:last-child>span{border-bottom:none}.td-chk .n{color:#E6E8EE;font-weight:700;min-width:0;overflow:hidden;text-overflow:ellipsis}
@media (max-width:640px){.td-lights{grid-template-columns:1fr}.td-lv{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:1100px){.hm-strip{grid-template-columns:repeat(4,minmax(0,1fr))}.hm-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:640px){.hm-mks{grid-template-columns:1fr;gap:8px}.hm-mk{display:grid;grid-template-columns:auto 1fr;column-gap:12px;row-gap:2px;align-items:center;padding:10px 12px}.hm-mk .t{grid-row:span 2}.hm-mk .st{margin-top:0;font-size:15px;justify-self:end}.hm-mk .sub{justify-self:end;margin-top:0}.hm-mk .sc{grid-column:1/-1;margin-top:6px;padding-top:6px}.hm-strip{grid-template-columns:repeat(2,minmax(0,1fr))}.hm-grid{grid-template-columns:1fr}.hm-hero h1{font-size:22px}}
</style>"""


def _when(nx, now) -> str:
    """한국 시각 표기: 오늘이면 '18:00', 내일이면 '내일 08:00', 그 뒤면 '12/09(화) 08:00'."""
    dd = (nx.date() - now.date()).days
    return f"{nx:%H:%M}" if dd == 0 else f"내일 {nx:%H:%M}" if dd == 1 else f"{nx:%m/%d}({'월화수목금토일'[nx.weekday()]}) {nx:%H:%M}"


def _market_cards(now) -> list[dict]:
    """한국 · 미국 · 코인 한 칸씩: 지금 상태(프리장/정규장/개장 전/휴장) · 남은 시간 · 하루 시간표(한국 시각).
    한국 프리장 = 넥스트레이드(NXT) 08:00~08:50 · 미국 프리장 = 뉴욕 04:00~09:30 (한국 18:00, 서머타임 17:00)."""
    from datetime import datetime as _dt
    from .. import market_hours as MH
    out = []
    for flag, name, reg, pre in (("🇰🇷", "한국", "kr", "kr_pre"), ("🇺🇸", "미국", "us", "us_pre")):
        tz, p_op, _, _ = MH._CFG[pre]
        _, r_op, r_cl, _ = MH._CFG[reg]
        s_reg, s_pre = MH.state_kst(reg), MH.state_kst(pre)
        if s_pre == "open":
            st_, sub, on = "프리장 진행 중", MH.countdown(pre).replace("정규장까지", "정규장 개장까지"), "pre"
            day = _dt.now(tz).date()
        elif s_reg == "open":
            st_, sub, on = "정규장 진행 중", MH.countdown(reg), "open"
            day = _dt.now(tz).date()
        else:
            nx = MH.next_open(pre)
            far = (nx.astimezone(MH.KST).date() - now.date()).days >= 2     # 주말·연휴를 건너뛰어야 열림
            st_ = "휴장" if s_reg == "holiday" or far else "장 마감" if s_reg == "post" else "개장 전"
            left = MH.countdown(pre).replace("개장까지 ", "")
            sub, on = f"프리장 {_when(nx.astimezone(MH.KST), now)} 시작" + ("" if far else f" · {left} 뒤"), ""
            day = nx.date()
            if s_reg == "pre" and s_pre == "post":                      # 한국 08:50~09:00 — 프리장은 끝났고 정규장이 곧 열림
                ro = MH.next_open(reg)
                sub, day = f"정규장 {_when(ro.astimezone(MH.KST), now)} 시작 · {MH.countdown(reg).replace('개장까지 ', '')} 뒤", ro.date()
        k = lambda t: _dt.combine(day, t, tz).astimezone(MH.KST)  # noqa: E731
        sched = f"프리 {k(p_op):%H:%M} · 정규 {k(r_op):%H:%M}~{k(r_cl):%H:%M}"
        out.append({"flag": flag, "name": name, "status": st_, "sub": sub, "on": on, "sched": sched})
    out.append({"flag": "₿", "name": "코인", "status": "24시간 거래 중", "sub": "쉬는 날 없이 계속 열려 있어요", "on": "open",
                "sched": "업비트 · 빗썸 · 해외 거래소"})
    return out


_IPO_POOL = ThreadPoolExecutor(max_workers=1)
_IPO_JOB: list = []


def _ipo_today():
    """④ 공모주 — 오늘 청약 중이거나 내일 시작하는 한국 공모주가 있을 때만 보인다 (불러오기가 늦으면 이번엔 건너뜀)."""
    try:
        from .. import ipo_data as I
        if "kr_sched" not in I._cache:              # noqa: SLF001 — 아직 못 받았으면 화면을 붙잡지 않고 뒤에서 받아 다음에 보여 줌
            if not (_IPO_JOB and not _IPO_JOB[0].done()):
                _IPO_JOB[:] = [_IPO_POOL.submit(I.kr_schedule)]
            return
        rows = I.kr_schedule()
    except Exception:  # noqa: BLE001
        return
    mine = US.setting("ipo_brokers", []) or []
    hot = [r for r in rows if r["status"][0] == 0 or r["status"][1] == "내일 청약"]
    if not hot:
        return
    st.markdown("<div class='td-h'><span class='no'>5</span>공모주 청약 <span class='sub'>계좌만 있으면 소액으로 넣을 수 있어요</span></div>",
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
    if st.button(":material/confirmation_number: 공모주 자세히 보기", key="td_ipo", width="stretch", on_click=_go, args=("📅 일정",)):
        st.rerun(scope="app")


@st.fragment(run_every=30)
def _hero():
    """맨 위 '오늘의 시장 한눈에' — 시각·장 상태·남은 시간을 30초마다 스스로 갱신 (실시간 자동 갱신을 꺼 둬도)."""
    from .. import market_hours as MH
    now = datetime.now(timezone(timedelta(hours=9)))
    cards = "".join(
        f"<div class='hm-mk {c['on']}'><div class='t'><span class='f'>{c['flag']}</span>{c['name']}</div>"
        f"<div class='st'>{'<i></i>' if c['on'] else ''}{c['status']}</div><div class='sub'>{c['sub']}</div>"
        f"<div class='sc'>{c['sched']}</div></div>" for c in _market_cards(now))
    st.markdown(f"<div class='hm-hero'><h1>오늘의 시장 한눈에</h1><div class='s'>{now:%Y년 %m월 %d일 %H:%M} KST · 시간은 모두 한국 시각</div>"
                f"<div class='hm-mks'>{cards}</div></div>", unsafe_allow_html=True)


@st.cache_data(ttl=60, show_spinner=False, max_entries=16)
def _strip():
    try:
        from .. import news_feed as NF
        return NF.market_strip()
    except Exception:
        return []


@st.cache_data(ttl=120, show_spinner=False, max_entries=16)
def _news(watch: tuple = ()):
    try:
        from .. import news_feed as NF
        feed = NF.get_feed([{"ticker": t, "name": n} for t, n in watch], translate_limit=30)
        return NF.top_stories(feed.get("items", []), n=6)
    except Exception:
        return []


@st.cache_data(ttl=1800, show_spinner=False, max_entries=16)
def _events():
    """경제 일정만 (파일에서 바로). 실적일은 사람마다 달라서 render 에서 따로 더한다."""
    try:
        from . import calendar as CAL
        return CAL.upcoming_events(7, earnings=[])[:8]
    except Exception:
        return []


def _go(page: str, ticker: str | None = None):
    st.session_state["page"] = page
    if ticker:
        st.session_state["ticker"] = ticker


def _go_score():
    _go("🔥 바닥권 종목")
    st.session_state["bt_tab"] = ":material/science: 과거 10년 성적"


@st.cache_data(ttl=1800, show_spinner=False, max_entries=16)
def _lights():
    out = {}
    for mk in ("kr", "us", "crypto"):
        try:
            out[mk] = SG.light(mk)
        except Exception:
            out[mk] = None
    if not any(out.values()):
        raise RuntimeError("시장 신호등을 하나도 못 받음")      # 실패를 30분 동안 기억하지 않게 (곧 다시 받음)
    return out


def _fmt_lv(v, mk: str) -> str:
    if v is None:
        return "-"
    return f"{v:,.0f}" if mk == "kr" else f"${v:,.2f}"



@st.cache_data(ttl=6 * 3600, show_spinner=False, max_entries=16)
def _crowding(items: tuple) -> dict:
    """관심종목끼리 얼마나 같이 움직이는지 (최근 약 3개월 일간 수익률 상관계수).
    상관이 0.7 넘는 쌍이 많으면 여러 종목을 사도 사실상 한 종목을 크게 산 것과 같다."""
    import pandas as pd
    from .. import data as D
    from concurrent.futures import ThreadPoolExecutor as _TP

    def one(t):
        try:
            h = D.history(t, period="6mo")
            return t, h["close"].pct_change().dropna().tail(63) if len(h) > 40 else None
        except Exception:  # noqa: BLE001
            return t, None
    with _TP(max_workers=8) as ex:
        got = dict(ex.map(one, [t for t, _ in items]))
    names = dict(items)
    ser = {t: r for t, r in got.items() if r is not None and len(r) > 30}
    if len(ser) < 3:
        return {}
    df = pd.DataFrame({t: r.set_axis(r.index.date) for t, r in ser.items()})
    c = df.corr(min_periods=25)
    ts = list(c.columns)
    pairs = sorted(((float(c.iloc[i, j]), ts[i], ts[j]) for i in range(len(ts)) for j in range(i + 1, len(ts))
                    if pd.notna(c.iloc[i, j])), reverse=True)
    if not pairs:
        return {}
    avg = sum(p[0] for p in pairs) / len(pairs)
    hi = [(round(v, 2), names.get(a) or a, names.get(b) or b) for v, a, b in pairs if v >= 0.7][:4]
    return {"n": len(ts), "avg": round(avg, 2), "hi": hi, "n_hi": sum(1 for p in pairs if p[0] >= 0.7)}


def _risk_box(lights: dict, wl: list):
    """④ 내 위험 점검 — 하루 손실 한도 · 시장 쏠림 · 같이 움직이는 종목."""
    st.markdown("<div class='td-h'><span class='no'>4</span>내 위험 점검 <span class='sub'>종목보다 계좌 전체를 지키는 규칙</span></div>",
                unsafe_allow_html=True)
    s = US.get("settings", {}) or {}
    try:
        cap = float(str(s.get("capital_krw") or 0).replace(",", "")) or None
    except ValueError:
        cap = None
    rk = min([(lights.get(m) or {}).get("risk") or 1.0 for m in ("kr", "us", "crypto")] or [1.0])
    lines = []
    if cap:
        one = round(cap * rk / 100, -4) or cap * rk / 100   # 만원 단위로 (12만원 × 3 = 36만원처럼 딱 맞게)
        lines.append(f"🛑 <b>오늘 손실 한도 {SZ._won(one * 3)}</b> — 1번 손절 {SZ._won(one)} (총액의 {rk:g}%) × 3번. "
                     "하루에 손절이 3번 나오면 그날은 매매를 멈추세요. 연속 손실 뒤 '만회 매매'가 가장 큰 손실을 만듭니다.")
    else:
        lines.append("🛑 <b>오늘 손실 한도</b> — 아래 '얼마나 살까?' 계산기에 총 투자금을 한 번 넣으면, 하루에 잃어도 되는 최대 금액을 계산해 드려요. "
                     "원칙: 손절 3번이면 그날은 그만.")
    if wl:
        mk = {"kr": 0, "us": 0, "crypto": 0}
        for d in wl:
            mk[SZ.market_of(d["ticker"])] += 1
        tot = sum(mk.values())
        top_m, top_n = max(mk.items(), key=lambda x: x[1])
        if tot >= 4 and top_n / tot >= 0.8:
            lines.append(f"🧺 관심종목 {tot}개 중 {top_n}개가 <b>{ {'kr': '한국', 'us': '미국', 'crypto': '코인'}[top_m]}</b>이에요. "
                         "그 시장이 한꺼번에 빠지면 전부 같이 빠질 수 있어요.")
    if len(wl) >= 3:   # 관심종목끼리 같이 움직이는지 (경고라서 접지 않고 카드 안에 바로 보여 줌)
        items = tuple((d["ticker"], UI.short_name(d.get("name") or d["ticker"], 14)) for d in wl[:20])
        try:   # 기다리지 않음 — 처음엔 뒤에서 계산하고, 다음 갱신(1분 안) 때 보여 줌
            from .. import swr as _SWR
            cr = _SWR.get(("crowd", items), lambda: _crowding(items), 6 * 3600, 86400, block=False)
        except Exception:  # noqa: BLE001
            cr = None
        if cr is None:
            lines.append("<span style='color:#8B90A0'>⏳ 관심종목끼리 같이 움직이는지 계산 중이에요. 1분 안에 보여 드려요.</span>")
        elif cr and cr["n_hi"]:
            pr = " · ".join(f"{html.escape(a)}↔{html.escape(b)} {v:.2f}" for v, a, b in cr["hi"][:3])
            lines.append(f"🔗 <b>거의 같이 움직이는 짝 {cr['n_hi']}쌍</b> (최근 3개월 상관 0.7 이상) — {pr}. "
                         "이런 짝은 둘 다 사면 위험이 두 배예요. 하나만 고르거나 절반씩 나눠서.")
        elif cr:
            lines.append(f"🔗 관심종목 {cr['n']}개는 서로 적당히 다르게 움직여요 (평균 상관 {cr['avg']:.2f}). 분산이 잘 돼 있어요.")
    st.markdown("<div class='hm-card td-risk'>" + "".join(f"<p>{x}</p>" for x in lines) + "</div>", unsafe_allow_html=True)


def _today(lights: dict):
    """✅ 오늘 할 일 — ① 시장 신호등 ② 오늘의 후보 3개 ③ 내 관심종목 점검 ④ 내 위험 점검 (+ 공모주)."""
    try:   # 화면에 뜬 추천을 성적표용으로 기록 (원본이 바뀐 경우에만 저장, 화면을 막지 않게)
        import threading
        threading.Thread(target=SG.log_signals, daemon=True).start()
        SG.resolve_async()
    except Exception:
        pass
    st.markdown("<div class='td-h'>오늘의 체크리스트 <span class='sub'>위에서부터 순서대로</span></div>", unsafe_allow_html=True)
    _sum = st.empty()   # 맨 위 한 줄 요약 (아래를 다 계산한 뒤 채움)
    n_flag = 0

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
    with st.expander(":material/traffic: 신호등은 어떻게 정하나요?"):
        for mk in ("kr", "us", "crypto"):
            L = lights.get(mk)
            if L:
                st.markdown(f"**{L['label']} — {L['emoji']} {L['score']}점** ({L['asof']} 종가 기준)  \n"
                            + "  \n".join(f"{'✅' if ok else '❌'} {html.escape(t)}" for ok, t in L["checks"]))
        st.caption("200일선 위 35 · 50일선>200일선 20 · 50일선 상승 15 · 50일선 위 15 · 변동성 15점 → 70점 이상 🟢, 40~69 🟡, 40 미만 🔴. "
                   "과거 10년 재현에서 🔴 일 때 추세 매수 신호의 성적이 크게 떨어졌습니다 (🔥 바닥권 → 🧪 과거 10년 성적 참고).")

    # ② 오늘의 후보 3개
    st.markdown("<div class='td-h'><span class='no'>2</span>오늘의 후보 3개 <span class='sub'>매수 구간 · 손절가 · 목표가를 정해 두고 그대로만</span></div>",
                unsafe_allow_html=True)
    # ✅ 검증 조건(깊은 추세 눌림) 통과 종목을 먼저 — 과거 9년 재현에서 '아무 날이나 샀을 때'보다 확실히 나았던 조건
    from .. import edge as EG
    verified, rows = [], []
    for mk in ("kr", "us"):
        res = MO.load(mk) or {}
        for r in res.get("rows", []):
            if not r.get("price"):
                continue
            if r.get("edge") and r.get("edge_stop") and r.get("edge_target"):
                verified.append(dict(r, _mk=mk, _ok=True))
            elif r.get("label_key") == "buy" and r.get("stop"):
                rows.append(dict(r, _mk=mk, _ok=False))
    rank = {"g": 0, "y": 1, "r": 2}
    verified.sort(key=lambda r: (0 if r["_mk"] == "kr" else 1, -(r.get("score") or 0)))   # 한국 쪽 우위가 더 확실
    rows.sort(key=lambda r: (rank.get((lights.get(r["_mk"]) or {}).get("code", "y"), 1), -(r.get("score") or 0)))
    picks = (verified + rows)[:3]
    if verified:
        for mk in dict.fromkeys(r["_mk"] for r in verified[:3]):
            st.markdown(f"<div class='td-note'>✅ <b>{'한국' if mk == 'kr' else '미국'} 검증 조건(깊은 추세 눌림)</b> — "
                        f"{html.escape(EG.summary('pull', mk))}.</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='td-note'>✅ <b>검증 조건(깊은 추세 눌림)</b>은 오늘 해당 종목이 없어요. "
                    f"한국 기준 {html.escape(EG.summary('pull', 'kr'))}. 1년에 30번 정도만 나오는 드문 신호라, "
                    "나오는 날엔 맨 위에 ✅ 로 보여 드려요.</div>", unsafe_allow_html=True)
    if any(not r["_ok"] for r in picks):
        note = SG.track_note("mom_buy")
        if note:
            st.markdown(f"<div class='td-note'>📊 ✅ 표시가 없는 후보(일반 매수 적기)의 과거 성적 — {html.escape(note)}. "
                        "아무 날이나 산 것과 비슷해 <b>참고용</b>이에요. 손절가를 꼭 지키세요.</div>", unsafe_allow_html=True)
    if not picks:
        st.info("오늘은 조건(성장·추세·타이밍)을 모두 만족하는 종목이 없습니다. **쉬는 것도 매매입니다.** "
                "🔥 바닥권 종목이나 ⭐ 관심종목을 지켜보세요.")
    for i, r in enumerate(picks):
        mk = r["_mk"]
        px = float(r["price"])
        L = lights.get(mk) or {}
        if r["_ok"]:
            stop, tgt = float(r["edge_stop"]), float(r["edge_target"])
            hold = int(r.get("edge_hold") or 20)
            mid = f"<div><span>사는 때</span><b style='color:#90CAF9'>다음 장 시작가 근처</b></div>"
            tail = (f"<div class='td-note' style='margin-top:6px'>✅ 검증 조건 통과 · 목표가나 손절가에 닿으면 팔고, "
                    f"둘 다 안 닿으면 {hold}거래일 뒤 정리 — 작게 자주 이기는 방식이라 <b>손절가를 꼭 지키는 것</b>이 핵심이에요."
                    + (" 미국은 우위가 작아 참고용이에요." if mk == "us" else "") + "</div>")
            flag = ""
        else:
            stop, tgt = float(r["stop"]), float(r.get("target") or 0)
            lo, hi = r.get("entry_lo"), r.get("entry_hi")
            mid = f"<div><span>매수 구간</span><b style='color:#90CAF9'>{_fmt_lv(lo, mk)}~{_fmt_lv(hi, mk)}</b></div>"
            rr = r.get("rr") or 0
            tail = (f"<div class='td-note' style='margin-top:6px'>참고 · 손익비 {rr:.1f} : 1 — 손절 1번에 잃는 돈의 {rr:.1f}배를 노리는 자리. "
                    f"매수 구간 밖이면 들어올 때까지 기다리세요.</div>")
            flag = (f"<div class='td-note' style='color:#FF8A80'>🔴 {html.escape(L.get('label', ''))} 시장이 '쉬기' 상태라 오늘은 지켜보기만 권합니다.</div>"
                    if L.get("code") == "r" else "")
        _tg = (f"<div><span>목표가</span><b style='color:#00E676'>{_fmt_lv(tgt, mk)} ({(tgt / px - 1) * 100:+.1f}%)</b></div></div>"
               if tgt and tgt > 0 and px else "<div><span>목표가</span><b>-</b></div></div>")
        st.markdown(
            f"<div class='td-pick'><div><span class='n'>{'✅ ' if r['_ok'] else ''}{'🇺🇸' if mk == 'us' else '🇰🇷'} "
            f"{html.escape(UI.short_name(r.get('name') or r['ticker'], 26))}</span>"
            f"<span class='tk'>{html.escape(r['ticker'])} · 점수 {r.get('score', 0):.0f}</span></div>"
            f"<div class='why'>{html.escape(str(r.get('reason') or ''))}</div>"
            f"<div class='td-lv'><div><span>현재가</span><b>{_fmt_lv(px, mk)}</b></div>{mid}"
            f"<div><span>손절가</span><b style='color:#FF8A80'>{_fmt_lv(stop, mk)} ({(stop / px - 1) * 100:+.1f}%)</b></div>"
            f"{_tg}"
            f"{tail}{flag}</div>",
            unsafe_allow_html=True)
        b1, b2 = st.columns([1, 2])
        if b1.button(":material/trending_up: 차트·분석 보기", key=f"td_go_{i}", width="stretch", on_click=_go, args=("종목 분석", r["ticker"])):
            st.rerun(scope="app")
        with b2.expander(":material/calculate: 얼마나 살까?"):
            SZ.render(px, stop, tgt, r["ticker"], mk, key=f"td_sz_{i}", light_color=L.get("code"))
    with st.expander(":material/calculate: 다른 종목 계산기 (매수가 · 손절가를 직접 입력)"):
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
            sc, _ = WS.get([d["ticker"] for d in wl], max_age_sec=600)   # 홈을 보는 동안 미리 새로 계산 → 관심종목 화면이 바로 최신
        except Exception:
            sc = {}
        flagged, calm, wait = [], 0, 0
        for d in wl:
            s = sc.get(d["ticker"]) or {}
            if not s:
                wait += 1
                continue
            nm = UI.short_name(s.get("name") or d.get("name") or d["ticker"], 22)
            top, bot = s.get("top"), s.get("bottom")
            if top is not None and top >= 70:
                flagged.append((0, d["ticker"], nm, "#FF8A80", f"🔴 고점 신호 {top:.0f}점 — 일부 익절 검토"))
            elif bot is not None and bot >= 70:
                flagged.append((1, d["ticker"], nm, "#00E676", f"🟢 바닥권 {bot:.0f}점 — 나눠 사기 검토"))
            elif s.get("dd52") is not None and s["dd52"] <= -30:
                flagged.append((2, d["ticker"], nm, "#FFB74D", f"⚠️ 1년 최고가보다 {s['dd52']:.0f}% · 손절가 확인"))
            else:
                calm += 1
        flagged = sorted(flagged, key=lambda x: x[0])[:8]
        n_flag = len(flagged)
        if flagged:
            # 모바일에서도 '분석 ›' 버튼이 종목·문구 오른쪽에 붙도록 (기본은 세로로 쌓임)
            st.markdown("<style>.st-key-td_wl_box [data-testid='stHorizontalBlock']{flex-wrap:nowrap !important;gap:.6rem !important}"
                        ".st-key-td_wl_box [data-testid='stColumn']{min-width:0 !important}"
                        ".st-key-td_wl_box [data-testid='stColumn']:first-child{flex:1 1 auto !important;width:auto !important}"
                        ".st-key-td_wl_box [data-testid='stColumn']:last-child{flex:0 0 76px !important;width:76px !important}"
                        ".st-key-td_wl_box [data-testid='stColumn']:last-child button{padding:4px 6px;white-space:nowrap}</style>",
                        unsafe_allow_html=True)
            with st.container(border=True, key="td_wl_box"):
                for n, (_, tk, nm, col, msg) in enumerate(flagged):
                    c1, c2 = st.columns([5, 1.3], vertical_alignment="center")
                    c1.markdown(f"<div style='font-size:14px;line-height:1.35'><b style='color:#E6E8EE'>{html.escape(nm)}</b><br>"
                                f"<span style='color:{col}'>{html.escape(msg)}</span></div>", unsafe_allow_html=True)
                    if c2.button("분석 ›", key=f"td_wl_{n}_{tk}", width="stretch", help="차트 · 손절가 · 목표가 보기",
                                  on_click=_go, args=("종목 분석", tk)):
                        st.rerun(scope="app")
        body = ""
        if calm:
            body += f"<div class='td-chk'><span class='n' style='color:#8B90A0'>그 밖의 {calm}종목</span><span style='color:#8B90A0'>➖ 특별한 신호 없음</span></div>"
        if wait:
            body += f"<div class='td-chk'><span class='n' style='color:#8B90A0'>{wait}종목</span><span style='color:#8B90A0'>⏳ 점수 계산 중</span></div>"
        if body:
            st.markdown(f"<div class='hm-card td-tab'>{body}</div>", unsafe_allow_html=True)
    _risk_box(lights, wl)
    try:
        cols = {"g": "🟢", "y": "🟡", "r": "🔴"}
        lt = " ".join(f"{(lights.get(m) or {}).get('name') and cols.get((lights.get(m) or {}).get('code'), '⚪') or '⚪'} {n}"
                      for m, n in (("kr", "한국"), ("us", "미국"), ("crypto", "코인")))
        reds = sum(1 for m in ("kr", "us", "crypto") if (lights.get(m) or {}).get("code") == "r")
        n_ok = sum(1 for r in picks if r["_ok"])
        if reds == 3:
            act = "세 시장 모두 '쉬기'예요. 오늘은 <b>새로 사기보다 갖고 있는 종목의 손절가 점검</b>이 할 일이에요."
        elif n_ok:
            act = f"✅ 검증 조건을 통과한 후보가 <b>{n_ok}개</b> 있어요. 2번에서 손절가를 정하고 계산기로 수량을 정하세요."
        elif picks:
            act = "후보는 있지만 검증 조건(✅)은 아니에요. 산다면 <b>평소보다 작게</b>, 손절가는 꼭."
        else:
            act = "오늘은 살 만한 후보가 없어요. <b>쉬는 것도 매매</b>예요."
        if n_flag:
            act += f" 관심종목 <b>{n_flag}개</b>에 신호가 떠 있어요 (3번)."
        _sum.markdown(f"<div class='hm-card' style='border-color:#FFD54F55;font-size:14px;line-height:1.6;margin-bottom:10px'>"
                      f"<div style='color:#8B90A0;font-size:12px;margin-bottom:2px'>오늘 한 줄 요약 · {lt}</div>{act}</div>",
                      unsafe_allow_html=True)
    except Exception:  # noqa: BLE001
        pass
    _ipo_today()
    c1, c2 = st.container(key="td_btns").columns(2)
    if c1.button(":material/bar_chart: 이 신호들이 실제로 맞았는지 보기", key="td_score", width="stretch", on_click=_go_score):
        st.rerun(scope="app")
    if c2.button(":material/bolt: 실시간 시그널 보기", key="td_dt", width="stretch", on_click=_go, args=("⚡ 단타",)):
        st.rerun(scope="app")
    st.markdown("<div class='td-h' style='margin-top:22px'>📰 시장 정보</div>", unsafe_allow_html=True)


def _home_jobs(watch: tuple) -> dict:
    """홈에 필요한 바깥 자료: 이름 → (저장 이름, 받는 함수, 새것으로 치는 시간, 지난 것이라도 보여 주는 시간)."""
    return {"strip": ("home|strip", _strip, 60, 600), "news": (f"home|news|{hash(watch)}", lambda: _news(watch), 120, 3600),
            "lights": ("home|lights", _lights, 1800, 3 * 3600)}


def render():
    st.markdown(CSS, unsafe_allow_html=True)
    UI.browser_translate()
    now = datetime.now(KST)
    _hero()          # 장 상태는 기다릴 것이 없으니 가장 먼저
    from .. import lazy as LZ      # 받아 둔 것은 바로, 없는 것은 도착하는 대로 (예전엔 다 올 때까지 최대 10초 동안 빈 화면이었다)
    got, pending = LZ.gather("home", _home_jobs(tuple((d["ticker"], d.get("name") or "") for d in W.load())))
    strip, news = got["strip"] or [], got["news"] or []
    try:
        from . import calendar as CAL
        earn, wait_e = CAL.earnings_lazy("home_earn")
        events = CAL.upcoming_events(7, earnings=earn)[:8]
    except Exception:  # noqa: BLE001
        events, wait_e = _events(), False
    try:
        from . import alerts_center as _AC
        _AC.health_banner()
    except Exception:  # noqa: BLE001
        pass

    if pending:
        st.caption("⏳ " + " · ".join({"strip": "지수", "news": "뉴스", "lights": "시장 신호등"}[k] for k in pending)
                   + " 불러오는 중이에요. 잠시 뒤 저절로 채워져요.")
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
        f"<div class='m'>{html.escape(str(n.get('source', '')))}</div></a>" for n in news[:6]) or f"<div class='small'>{'뉴스를 불러오는 중이에요…' if 'news' in pending else '뉴스를 불러오지 못했습니다.'}</div>"
    eh = "".join(
        f"<div class='hm-row'><span class='n'>{'📊' if e.get('kind') == 'earnings' else '🏛'} {html.escape(str(e.get('title', '')))}</span>"
        f"<span class='r'>{'오늘' if e.get('days') == 0 else 'D-' + str(e.get('days'))}</span></div>"
        for e in events) or f"<div class='small'>{'일정을 불러오는 중이에요…' if wait_e else '7일 안에 주요 일정이 없습니다.'}</div>"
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
        bh += "<div class='small' style='margin-top:4px'>✅ = 과거 10년 재현에서 승률·수익이 확인된 조건 통과 (🔥 바닥권 → 🧪 과거 10년 성적에서 근거 확인)</div>"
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
    links = [("트레이딩", "⚡ 단타"), ("종목 분석", "종목 분석"), ("뉴스", "📡 실시간 뉴스"), ("시장 지도", "🏆 시가총액"),
             ("🚀 매수 타이밍", "🚀 모멘텀"), ("🔥 바닥권", "🔥 바닥권 종목"), ("🧠 스마트머니", "스마트머니"), ("🌐 매크로", "매크로·심리")]
    cols = st.columns(4)
    for i, (lbl, pg) in enumerate(links):
        if cols[i % 4].button(lbl, key=f"hm_go_{i}", width="stretch", on_click=_go, args=(pg,)):
            st.rerun(scope="app")   # 홈은 실시간 갱신 영역 안에 있어서, 메뉴 이동은 앱 전체를 다시 그려야 함
    st.caption("공개 데이터를 규칙대로 계산한 참고 정보입니다. 미래 수익을 보장하지 않으며 투자 권유가 아닙니다.")

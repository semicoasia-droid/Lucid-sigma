"""📅 일정 — 경제 일정 + 관심·보유 종목 실적 발표일.

render()                       : "📅 일정" 메뉴 화면
upcoming_events(days=7)        : 오늘부터 days 일 안의 일정 [{date, title, kind('econ'|'earnings'), ticker?, importance, ...}]
                                 (알림 작업용 — 실적 2일 전 알림 등)

경제 일정은 data/econ_calendar.json (연준·BLS·BEA·한국은행·일본은행 공시 일정, 공시 전 항목은 est=true 추정)을 쓴다.
실적 일정은 financials.next_earnings (yfinance calendar) 를 쓴다.
"""
from __future__ import annotations

import calendar as pycal
import datetime as dt
import html
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from .. import userstore as U
from .. import watchlist as W
from ..common import csv_button, disclaimer
from . import financials as F

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data" / "econ_calendar.json"
KST = ZoneInfo("Asia/Seoul")
IMP_COLOR = {"상": "#EF5350", "중": "#FFB74D", "하": "#8B90A0"}
IMP_ORDER = {"상": 0, "중": 1, "하": 2}
FLAG = {"US": "🇺🇸", "KR": "🇰🇷", "JP": "🇯🇵"}
WEEK_KO = ["월", "화", "수", "목", "금", "토", "일"]


# ---------------------------------------------------------------------------
# 데이터
# ---------------------------------------------------------------------------

@st.cache_data(ttl=3600, show_spinner=False, max_entries=4)
def _load_econ(mtime: float) -> list[dict]:
    try:
        js = json.loads(DATA.read_text(encoding="utf-8"))
        return [e for e in js.get("events", []) if e.get("date") and e.get("title")]
    except Exception:
        return []


def econ_events(start: dt.date | None = None, end: dt.date | None = None) -> list[dict]:
    """경제 일정 (start~end 포함). 파일이 없거나 깨져도 빈 목록."""
    try:
        evs = _load_econ(DATA.stat().st_mtime)
    except Exception:
        evs = []
    out = []
    for e in evs:
        try:
            d = dt.date.fromisoformat(e["date"])
        except Exception:
            continue
        if (start and d < start) or (end and d > end):
            continue
        x = dict(e)
        x["sub"] = e.get("kind", "")
        x["kind"] = "econ"
        x["importance"] = e.get("importance", "중")
        x["time_kst"] = _kst_label(e)
        out.append(x)
    return out


def _kst_label(e: dict) -> str:
    """'22:30' 또는 '04:00(+1일)'. 시각 정보가 없으면 ''."""
    t, tz = e.get("time"), e.get("tz")
    if not t or not tz:
        return ""
    try:
        d = dt.date.fromisoformat(e["date"])
        hh, mm = (int(x) for x in t.split(":"))
        local = dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=ZoneInfo(tz)).astimezone(KST)
        lbl = local.strftime("%H:%M")
        diff = (local.date() - d).days
        return lbl + (f"(+{diff}일)" if diff > 0 else "")
    except Exception:
        return ""


def _user_tickers() -> list[tuple[str, str, str]]:
    """[(ticker, name, 'portfolio'|'watchlist')] — 보유 종목 우선, 중복 제거, 코인 제외."""
    out: dict[str, tuple[str, str, str]] = {}
    try:
        for p in U.get("portfolio", []) or []:
            t = (p or {}).get("ticker")
            if t:
                out.setdefault(t.upper(), (t, p.get("name") or t, "portfolio"))
    except Exception:
        pass
    try:
        names = {d["ticker"].upper(): d.get("name") or d["ticker"] for d in W.load()}
    except Exception:
        names = {}
    try:
        for t in W.tickers():
            out.setdefault(t.upper(), (t, names.get(t.upper(), t), "watchlist"))
    except Exception:
        pass
    from .. import data as D
    return [v for v in out.values() if D.market_of(v[0]) != "crypto"]


def earnings_events(items: list[tuple[str, str, str]] | None = None) -> list[dict]:
    """관심·보유 종목의 다음 실적 발표일."""
    items = _user_tickers() if items is None else items
    if not items:
        return []
    try:
        raw = F.next_earnings_bulk(tuple(sorted(t for t, _, _ in items)))
    except Exception:
        raw = {}
    out = []
    for t, name, src in items:
        ne = F._with_days(raw.get(t))  # noqa: SLF001
        if not ne:
            continue
        nm = name if name and name != t else t
        out.append({"date": ne["date"], "title": f"{nm} 실적 발표", "kind": "earnings", "sub": src, "ticker": t,
                    "name": nm, "importance": "상" if src == "portfolio" else "중", "days": ne["days"],
                    "eps_est": ne.get("eps_est"), "country": "", "guess": ne.get("guess", False),
                    "time_kst": {"after": "다음날 아침 (미국 장 마감 후)",
                                 "before": "그날 밤 (미국 장 시작 전)"}.get(ne.get("when"), "")})
    return out


def all_events(start: dt.date, end: dt.date, earnings: list[dict] | None = None) -> list[dict]:
    ev = econ_events(start, end)
    for e in (earnings if earnings is not None else earnings_events()):
        try:
            d = dt.date.fromisoformat(e["date"])
        except Exception:
            continue
        if start <= d <= end:
            ev.append(e)
    ev.sort(key=lambda e: (e["date"], IMP_ORDER.get(e.get("importance"), 3), e["title"]))
    return ev


def earnings_lazy(name: str) -> tuple[list[dict], bool]:
    """지금 사용자의 실적일 → (목록, 아직 받는 중?). 화면을 막지 않고, 사람마다 따로 기억한다."""
    from .. import lazy as LZ
    items = tuple(_user_tickers())          # 뒤에서 도는 일은 누가 보고 있는지 모르므로 여기서 정해 넘긴다
    if not items:
        return [], False
    got, pending = LZ.gather(name, {"e": (f"earn|{hash(items)}", lambda: {"v": earnings_events(list(items))}, 3600, 6 * 3600)}, wait=0.6)
    return [dict(x) for x in (got["e"] or {}).get("v") or []], bool(pending)


def upcoming_events(days: int = 7, tickers: list[str] | None = None, earnings: list[dict] | None = None) -> list[dict]:
    """오늘부터 days 일 안의 경제·실적 일정 (알림 작업용).

    tickers 를 주면 그 종목들의 실적일을, 없으면 현재 사용자(watchlist.set_user)의 관심·보유 종목을 쓴다.
    반환: [{date, title, kind: 'econ'|'earnings', ticker?, importance, est?, time_kst, days}]
    """
    try:
        today = dt.date.today()
        end = today + dt.timedelta(days=max(0, int(days)))
        items = [(t, t, "watchlist") for t in tickers] if tickers is not None else None
        out = []
        for e in all_events(today, end, earnings if earnings is not None else earnings_events(items)):
            d = dt.date.fromisoformat(e["date"])
            r = {"date": e["date"], "title": e["title"], "kind": e["kind"], "importance": e.get("importance", "중"),
                 "days": (d - today).days, "time_kst": e.get("time_kst", "")}
            if e.get("ticker"):
                r["ticker"] = e["ticker"]
            if e.get("est"):
                r["est"] = True
            out.append(r)
        return out
    except Exception:
        return []


# ---------------------------------------------------------------------------
# 화면
# ---------------------------------------------------------------------------

CSS = """
<style>
.bfcal{width:100%;border-collapse:separate;border-spacing:3px;table-layout:fixed;color:#D1D4DC}
.bfcal th{font-size:12px;color:#8B90A0;font-weight:600;padding:4px 0;text-align:center}
.bfcal th.sun{color:#EF5350}.bfcal th.sat{color:#5B9CFF}
.bfcal td{background:#131722;border:1px solid #23283A;border-radius:6px;vertical-align:top;height:92px;padding:3px 4px;overflow:hidden}
.bfcal td.out{background:#0E1117;opacity:.45}
.bfcal td.today{border:1px solid #2962FF;box-shadow:inset 0 0 0 1px #2962FF;background:rgba(41,98,255,.14)!important}
.bfcal .dn{font-size:12px;color:#8B90A0;margin-bottom:2px}
.bfcal td.today .dn{display:inline-block;color:#fff;font-weight:800;background:#2962FF;border-radius:999px;padding:0 7px}
.bfcal .ev{font-size:11px;line-height:1.25;margin:1px 0;padding:1px 4px;border-radius:4px;white-space:nowrap;overflow:hidden;
 text-overflow:ellipsis;background:rgba(255,255,255,.04);border-left:3px solid #8B90A0}
.bfcal .ev.earn{background:rgba(171,71,188,.14)}
.bfcal .more{font-size:10px;color:#8B90A0}
.bfcal td.has{cursor:pointer;outline:none;-webkit-tap-highlight-color:transparent}
.bfcal td.has:hover{border-color:#3A4466}
.bfcal td.has:focus{border-color:#2962FF;box-shadow:inset 0 0 0 1px #2962FF}
.bfcal .tipbox{display:none}
.bfcal td.has:focus .tipbox,.bfcal td.has:focus-within .tipbox{display:block;position:fixed;left:12px;right:12px;bottom:92px;
 max-width:560px;margin:0 auto;z-index:999995;max-height:55vh;overflow-y:auto;background:#161B27;border:1px solid #2962FF;
 border-radius:14px;padding:12px 14px;box-shadow:0 12px 40px rgba(0,0,0,.6);cursor:default;animation:bfTip .16s ease-out}
@keyframes bfTip{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
.bfcal .tipbox .th{font-size:14px;font-weight:800;color:#fff;margin-bottom:8px;display:flex;justify-content:space-between;gap:8px}
.bfcal .tipbox .th i{font-style:normal;font-weight:500;font-size:11px;color:#6B7085;align-self:center}
.bfcal .tipbox .ti{border-left:3px solid #8B90A0;padding:5px 0 5px 9px;margin:4px 0;white-space:normal}
.bfcal .tipbox .ti b{display:block;font-size:14px;color:#E6E8EE;line-height:1.4;font-weight:700}
.bfcal .tipbox .ti span{display:block;font-size:12px;color:#9AA0B4;margin-top:2px;line-height:1.45}
.bflegend{font-size:12px;color:#8B90A0;margin:4px 0 10px}
.bflegend span.dot{display:inline-block;width:9px;height:9px;border-radius:2px;margin:0 4px 0 10px;vertical-align:middle}
.bfwk{border:1px solid #23283A;background:#131722;border-radius:8px;padding:8px 10px;margin-bottom:6px}
.bfwk .d{font-size:12px;color:#8B90A0;margin-bottom:3px}
.bfwk .r{font-size:14px;margin:2px 0;color:#D1D4DC}
.bfwk .r b{display:inline-block;min-width:22px;text-align:center;border-radius:4px;font-size:11px;margin-right:6px;color:#0E1117}
@media (max-width:640px){
 .bfcal{border-spacing:1px}
 .bfcal td{height:64px;padding:2px}
 .bfcal .ev{font-size:10px;padding:0 2px;border-left-width:2px}
 .bfcal .dn{font-size:10px}
}
</style>
"""


def _label(e: dict) -> str:
    t = e["title"]
    if e.get("est"):
        t += " (추정)"
    return t


def _month_html(year: int, month: int, events: list[dict], max_per_day: int = 4) -> str:
    by_day: dict[str, list[dict]] = {}
    for e in events:
        by_day.setdefault(e["date"], []).append(e)
    today = dt.date.today()
    cal = pycal.Calendar(firstweekday=6)          # 일요일 시작
    heads = ["일", "월", "화", "수", "목", "금", "토"]
    h = ["<table class='bfcal'><tr>"]
    for i, w in enumerate(heads):
        cls = "sun" if i == 0 else "sat" if i == 6 else ""
        h.append(f"<th class='{cls}'>{w}</th>")
    h.append("</tr>")
    for week in cal.monthdatescalendar(year, month):
        h.append("<tr>")
        for d in week:
            cls = []
            if d.month != month:
                cls.append("out")
            if d == today:
                cls.append("today")
            evs = by_day.get(d.isoformat(), []) if d.month == month else []
            cell = [f"<div class='dn'>{d.day}</div>"]
            for e in evs[:max_per_day]:
                col = IMP_COLOR.get(e.get("importance"), "#8B90A0")
                ec = "ev earn" if e["kind"] == "earnings" else "ev"
                tip = html.escape(_label(e) + (f" · 한국시간 {e['time_kst']}" if e.get("time_kst") else "") +
                                  (f" · {e['note']}" if e.get("note") else ""), quote=True)
                icon = "📊 " if e["kind"] == "earnings" else FLAG.get(e.get("country"), "")
                cell.append(f"<div class='{ec}' style='border-left-color:{col}' title='{tip}'>{icon}{html.escape(_label(e))}</div>")
            if len(evs) > max_per_day:
                cell.append(f"<div class='more'>+{len(evs) - max_per_day}건</div>")
            focus = ""
            if evs:   # 날짜를 누르면(휴대폰은 탭 · 꾹 누르기) 그날 일정 전체를 아래 상자에 자세히
                cls.append("has")
                focus = " tabindex='0'"
                items = []
                for e in evs:
                    col = IMP_COLOR.get(e.get("importance"), "#8B90A0")
                    icon = "📊 " if e["kind"] == "earnings" else FLAG.get(e.get("country"), "") + " "
                    sub = []
                    if e.get("time_kst"):
                        sub.append(f"한국시간 {e['time_kst']}")
                    if e.get("importance"):
                        sub.append(f"중요도 {e['importance']}")
                    if e["kind"] == "earnings" and e.get("eps_est") is not None:
                        sub.append(f"예상 EPS {e['eps_est']:,.2f}")
                    if e.get("note"):
                        sub.append(str(e["note"]))
                    items.append(f"<div class='ti' style='border-left-color:{col}'><b>{icon}{html.escape(_label(e))}</b>"
                                 + (f"<span>{html.escape(' · '.join(sub))}</span>" if sub else "") + "</div>")
                cell.append(f"<div class='tipbox'><div class='th'>{d.month}월 {d.day}일 ({WEEK_KO[d.weekday()]}) · {len(evs)}건"
                            f"<i>바깥을 누르면 닫혀요</i></div>{''.join(items)}</div>")
            h.append(f"<td class='{' '.join(cls)}'{focus}>{''.join(cell)}</td>")
        h.append("</tr>")
    h.append("</table>")
    return "".join(h)


def _legend() -> str:
    parts = [f"<span class='dot' style='background:{c}'></span>중요도 {k}" for k, c in IMP_COLOR.items()]
    parts.append("<span class='dot' style='background:rgba(171,71,188,.6)'></span>📊 실적 발표")
    return (f"<div class='bflegend'>{''.join(parts)}"
            "<div style='margin:4px 0 0 10px;color:#6B7085'>👆 날짜를 누르면 그날 일정이 자세히 보여요</div></div>")


def _week_html(events: list[dict], start: dt.date) -> str:
    by_day: dict[str, list[dict]] = {}
    for e in events:
        by_day.setdefault(e["date"], []).append(e)
    out = []
    for i in range(7):
        d = start + dt.timedelta(days=i)
        evs = by_day.get(d.isoformat(), [])
        if not evs:
            continue
        rows = []
        for e in evs:
            col = IMP_COLOR.get(e.get("importance"), "#8B90A0")
            extra = []
            if e.get("time_kst"):
                extra.append(f"한국시간 {e['time_kst']}")
            if e["kind"] == "earnings":
                extra.append("보유" if e.get("sub") == "portfolio" else "관심")
                if e.get("eps_est") is not None:
                    extra.append(f"예상 EPS {e['eps_est']:,.2f}")
            ex = f" <span style='color:#8B90A0;font-size:12px'>· {html.escape(' · '.join(extra))}</span>" if extra else ""
            icon = "📊 " if e["kind"] == "earnings" else FLAG.get(e.get("country"), "") + " "
            rows.append(f"<div class='r'><b style='background:{col}'>{html.escape(e.get('importance', ''))}</b>"
                        f"{icon}{html.escape(_label(e))}{ex}</div>")
        dd = (d - dt.date.today()).days
        tag = "오늘" if dd == 0 else f"D-{dd}" if dd > 0 else f"{-dd}일 전"
        today_css = " style='background:rgba(41,98,255,.12);border-color:#2962FF'" if dd == 0 else ""
        out.append(f"<div class='bfwk'{today_css}><div class='d'>{d.month}/{d.day} ({WEEK_KO[d.weekday()]}) · {tag}</div>{''.join(rows)}</div>")
    return "".join(out)


def _shift_month(delta: int):
    y, m = st.session_state.get("cal_ym", (dt.date.today().year, dt.date.today().month))
    m += delta
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    st.session_state["cal_ym"] = (y, m)


def _reset_month():
    t = dt.date.today()
    st.session_state["cal_ym"] = (t.year, t.month)


def render():
    """📅 일정 화면: 경제·실적 일정 + 🎟️ 공모주·신규상장 탭."""
    from . import ipo as V_IPO
    st.markdown("## :material/calendar_month: 일정 · 공모주")
    t1, t2 = st.tabs([":material/calendar_month: 경제 · 실적 일정", ":material/confirmation_number: 공모주 · 신규상장"])
    with t1:                       # 앞에 보이는 탭부터 (예전엔 숨은 공모주 탭을 다 받을 때까지 화면이 비어 있었음)
        _render_econ()
    with t2:
        V_IPO.render_lazy()


def _render_econ():
    st.markdown(CSS, unsafe_allow_html=True)
    today = dt.date.today()
    if "cal_ym" not in st.session_state:
        st.session_state["cal_ym"] = (today.year, today.month)

    c1, c2 = st.columns(2)
    with c1:
        kinds = st.pills("표시", ["경제", "실적"], selection_mode="multi", default=["경제", "실적"], key="cal_kinds") or []
    with c2:
        imps = st.pills("중요도", ["상", "중", "하"], selection_mode="multi", default=["상", "중", "하"], key="cal_imps") or []

    try:
        items = _user_tickers()
        earn, _wait = earnings_lazy("cal_earn")
        if _wait:
            st.caption("⏳ 관심·보유 종목의 실적 발표일을 받는 중이에요. 다 되면 저절로 채워져요.")
    except Exception:
        items, earn = [], []

    def filt(evs):
        return [e for e in evs if (("경제" in kinds and e["kind"] == "econ") or ("실적" in kinds and e["kind"] == "earnings"))
                and e.get("importance") in imps]

    # ---- 이번 주 -----------------------------------------------------------
    st.markdown("#### :material/calendar_month: 이번 주")
    try:
        wk_start = today - dt.timedelta(days=today.weekday())
        wk = filt(all_events(wk_start, wk_start + dt.timedelta(days=6), earn))
        body = _week_html(wk, wk_start)
        if body:
            st.markdown(body, unsafe_allow_html=True)
        else:
            st.caption("이번 주 일정 없음")
    except Exception:
        st.caption("데이터 없음")

    # ---- 월간 달력 ----------------------------------------------------------
    st.markdown("#### :material/event: 월간 달력")
    y, m = st.session_state["cal_ym"]
    n1, n2, n3 = st.columns([1, 2, 1])
    n1.button("◀ 이전", key="cal_prev", on_click=_shift_month, args=(-1,), width="stretch")
    n2.markdown(f"<div style='text-align:center;font-size:20px;font-weight:700;padding-top:4px'>{y}년 {m}월</div>",
                unsafe_allow_html=True)
    n3.button("다음 ▶", key="cal_next", on_click=_shift_month, args=(1,), width="stretch")
    if (y, m) != (today.year, today.month):
        st.button("오늘로", key="cal_today", on_click=_reset_month)
    try:
        first = dt.date(y, m, 1)
        last = dt.date(y, m, pycal.monthrange(y, m)[1])
        mon = filt(all_events(first, last, earn))
        st.markdown(_legend() + _month_html(y, m, mon), unsafe_allow_html=True)
        if not econ_events(first, last):
            st.caption(f"{y}년 {m}월 경제 일정 데이터 없음 (data/econ_calendar.json 은 2026~2027년을 담고 있습니다)")
        if mon:
            with st.expander(f"{m}월 일정 목록"):
                df = pd.DataFrame([{"날짜": e["date"], "중요도": e.get("importance"), "구분": "실적" if e["kind"] == "earnings" else "경제",
                                    "일정": _label(e), "한국시간": e.get("time_kst", ""), "메모": e.get("note", "")} for e in mon])
                st.dataframe(df, width="stretch", hide_index=True)
                csv_button(df, f"일정_{y}_{m:02d}", key=f"cal_csv_{y}_{m}")
    except Exception:
        st.caption("데이터 없음")

    # ---- 관심·보유 종목 실적 일정 -----------------------------------------
    st.markdown("#### :material/bar_chart: 관심·보유 종목 실적 발표")
    if not items:
        st.caption("관심종목이나 보유 종목이 없습니다. ☆ 로 관심종목을 추가하면 실적일이 표시됩니다.")
    else:
        try:
            # 휴대폰에서도 '언제 발표하는지'가 바로 보이게 — 표 대신 한 줄씩 (왼쪽 종목 · 오른쪽 발표일 · D-day)
            got = {e["ticker"] for e in earn}
            body = ""
            for e in sorted(earn, key=lambda e: e["days"]):
                d = dt.date.fromisoformat(str(e["date"])[:10])
                dd = e["days"]
                badge = "D-DAY" if dd == 0 else f"D-{dd}"
                bcol = "#FF5252" if dd <= 2 else "#FFB74D" if dd <= 7 else "#2962FF"
                sub = ("보유" if e.get("sub") == "portfolio" else "관심") + (f" · 예상 EPS {e['eps_est']:,.2f}" if e.get("eps_est") is not None else "")
                if e.get("time_kst"):
                    sub += f" · 한국시간 {e['time_kst']}"
                guess = " <small style='color:#7C8296;font-weight:500'>(추정)</small>" if e.get("guess") else ""
                body += (f"<div class='er'><div class='l'><b>{html.escape(str(e['name']))}</b>"
                         f"<span>{html.escape(e['ticker'])} · {html.escape(sub)}</span></div>"
                         f"<div class='r'><b>{d.month}/{d.day} ({WEEK_KO[d.weekday()]}){guess}</b>"
                         f"<span><i style='background:{bcol}'>{badge}</i></span></div></div>")
            for t, n, s in items:
                if t not in got:
                    body += (f"<div class='er dim'><div class='l'><b>{html.escape(str(n))}</b>"
                             f"<span>{html.escape(t)} · {'보유' if s == 'portfolio' else '관심'}</span></div>"
                             f"<div class='r'><b>발표일 미정</b><span>날짜 정보 없음</span></div></div>")
            st.markdown(
                "<style>.ers{background:#131722;border:1px solid #23283A;border-radius:12px;padding:4px 12px}"
                ".er{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:center;padding:9px 0;border-bottom:1px dashed #1E2433}"
                ".er:last-child{border-bottom:none}.er .l b{display:block;color:#E6E8EE;font-size:14px;line-height:1.35;overflow-wrap:anywhere}"
                ".er .l span,.er .r span{display:block;color:#7C8296;font-size:12px;margin-top:2px}"
                ".er .r{text-align:right}.er .r b{color:#fff;font-size:15px;font-variant-numeric:tabular-nums;white-space:nowrap}"
                ".er .r i{font-style:normal;font-weight:800;font-size:11px;color:#fff;border-radius:6px;padding:1px 6px}"
                ".er.dim .r b{color:#6B7085;font-size:13px;font-weight:600}</style>"
                f"<div class='ers'>{body}</div>", unsafe_allow_html=True)
            soon = [e for e in earn if e["days"] <= 2]
            if soon:
                st.warning("실적 발표 임박: " + ", ".join(f"{e['name']}(D-{e['days']})" for e in soon))
        except Exception:
            st.caption("데이터 없음")

    st.caption("경제 일정 출처: 미 연준(FOMC)·노동통계국(CPI·고용)·경제분석국(GDP·PCE)·한국은행·일본은행 공시 일정. "
               "'(추정)' 표시는 아직 공시되지 않아 관행 규칙으로 계산한 날짜입니다. 2027년 FOMC 일정은 연준이 공시한 잠정 일정입니다. "
               "실적 발표일은 야후 파이낸스 기준이며 회사 사정으로 바뀔 수 있습니다. 한국시간은 서머타임을 반영합니다.")
    disclaimer()

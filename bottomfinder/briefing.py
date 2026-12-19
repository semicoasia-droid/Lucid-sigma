"""📰 휴대폰(ntfy)으로 보내는 소식 — 속보는 실시간 · 나머지 뉴스는 아침/저녁 브리핑에 모아서.

사이트 서버의 실시간 감시(realtime.py · 3분마다)가, 서버가 꺼져 있으면 GitHub 알림 작업(alerts_job.py)이 사용자마다 부른다. 뉴스는 '실시간 뉴스' 화면과 같은 자료(news_feed)를 쓴다.
보낸 뉴스는 사용자 저장소의 news_state 에 기억해 두어 같은 소식을 두 번 보내지 않는다.

설정(⚙️ › 알림 › 받을 소식) — 모두 기본 켜짐:
  news_breaking  속보 · 중요 뉴스만 실시간 (중요도 70 이상 또는 '속보' · 1시간 안 · 한 번에 최대 3건)
  brief_morning  아침 브리핑 (매일 · 주말 포함 07:30~10:00 KST 첫 실행 때 1번) — 미국장 마감 · 오늘 일정 · 주요 뉴스 · 내 관심종목 뉴스
  brief_evening  저녁 브리핑 (매일 · 주말 포함 18:00~21:00 KST) — 한국장 마감 · 오늘 주요 뉴스 · 내 관심종목 뉴스 · 오늘 밤 일정
  (2026-12-14 사용자 요청: 관심종목 뉴스를 실시간으로 보내지 않고 브리핑에 모음 · 장 마감 요약은 브리핑으로 합침)
"""
from __future__ import annotations

import html
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
ROOT = Path(__file__).resolve().parent.parent
OPTIONS = {"news_breaking": "🚨 속보 · 중요 뉴스 (실시간)", "brief_morning": "☀️ 아침 브리핑 (매일 07:30 · 관심종목 뉴스 포함)",
           "brief_evening": "🌙 저녁 브리핑 (매일 18:00 · 관심종목 뉴스 포함)",
           "md_k1": "📅 한국 K1 신호 (며칠 보유)", "md_btc": "₿ 비트코인 200일선 바뀔 때"}
_FEED: dict = {"t": 0.0, "v": None}


def on(settings: dict, key: str) -> bool:
    v = (settings or {}).get(key)
    return True if v is None else bool(v)


def feed() -> list[dict]:
    """뉴스 (작업 한 번에 1번만 받음 · 10분 재사용)."""
    import time
    if _FEED["v"] is not None and time.time() - _FEED["t"] < 600:
        return _FEED["v"]
    from . import news_feed as NF
    try:
        items = NF.get_feed(None, translate_limit=60).get("items") or []
    except Exception:  # noqa: BLE001
        items = []
    _FEED.update(t=time.time(), v=items)
    return items


def _title(it: dict) -> str:
    return (it.get("title_ko") or it.get("title") or "").strip()


def _line(it: dict) -> str:
    t = html.escape(_title(it))
    src = html.escape(it.get("source") or "")
    return (f"• <a href=\"{html.escape(it['url'])}\">{t}</a>" if it.get("url") else f"• {t}") + (f" <i>({src})</i>" if src else "")


def _age_min(it: dict, now: datetime) -> float:
    try:
        return (now - it["time"]).total_seconds() / 60
    except Exception:  # noqa: BLE001
        return 1e9


def news_messages(settings: dict, watch: list[dict] | None, sent: set, now: datetime | None = None) -> list[tuple[str, list[str]]]:
    """[(메시지, [보낸 뉴스 id])] — 속보 묶음 1개 + 관심종목 묶음 1개 (없으면 빈 목록)."""
    from . import news_feed as NF
    now = now or datetime.now(timezone.utc)
    items = feed()
    out = []
    if on(settings, "news_breaking"):
        br = [it for it in items if it["id"] not in sent and _age_min(it, now) <= 60
              and (it.get("breaking") or it.get("importance", 0) >= 70)]
        br = sorted(br, key=lambda i: -i.get("importance", 0))[:3]
        if br:
            out.append(("🚨 <b>속보 · 중요 뉴스</b>\n" + "\n".join(_line(i) for i in br), [i["id"] for i in br]))
    return out


def _strip() -> str:  # (예전 브리핑 첫 줄 — 지금은 _market 이 대신)
    from . import news_feed as NF
    rows = []
    for x in NF.market_strip(ttl=300, deadline=8.0) or []:
        c = x.get("chg_pct")
        arrow = "🔺" if (c or 0) > 0 else "🔻" if (c or 0) < 0 else "▫️"
        last = x["last"]
        v = f"{last:,.2f}" if last < 100 else f"{last:,.0f}"
        rows.append(f"{arrow} {x['label']} {v}{x.get('unit') or ''}" + (f" ({c:+.2f}%)" if c is not None else ""))
    return "\n".join(rows)


def _events(day: str) -> list[str]:
    try:
        d = json.loads((ROOT / "data" / "econ_calendar.json").read_text(encoding="utf-8"))
        return [f"• {e.get('time', '')} {e['title']}" + (" ⭐" if e.get("importance") == "상" else "")
                for e in d.get("events", []) if e.get("date") == day]
    except Exception:  # noqa: BLE001
        return []


def _watch_news(watch: list[dict] | None, hours: float, now: datetime, n: int = 5) -> list[str]:
    """내 관심종목이 제목에 나온 뉴스 (중요도 40 이상 · 최근 hours 시간)."""
    from . import news_feed as NF
    if not watch:
        return []
    pats = NF._watch_patterns(watch)  # noqa: SLF001
    names = {d.get("ticker"): (d.get("name") or d.get("ticker")) for d in watch}
    hit = []
    for it in feed():
        if _age_min(it, now) > hours * 60 or it.get("importance", 0) < 40:
            continue
        text = f"{it.get('title', '')} {it.get('title_ko', '')}"
        tks = [tk for tk, rx in pats if rx.search(text)]
        if tks:
            hit.append((it, tks))
    hit = sorted(hit, key=lambda x: -x[0].get("importance", 0))[:n]
    return [f"{_line(it)} ({html.escape(', '.join(names.get(t, t) for t in tks))})" for it, tks in hit]


# 브리핑에 넣는 시장 자료 (그룹, 이름, 티커, 단위)
BRIEF_MKT = [("🇰🇷 한국", "코스피", "^KS11", ""), ("🇰🇷 한국", "코스닥", "^KQ11", ""),
             ("🇺🇸 미국", "S&P500", "^GSPC", ""), ("🇺🇸 미국", "나스닥", "^IXIC", ""), ("🇺🇸 미국", "다우", "^DJI", ""),
             ("🇺🇸 미국", "반도체(SOX)", "^SOX", ""), ("🇺🇸 미국", "러셀2000", "^RUT", ""),
             ("🌏 아시아", "닛케이", "^N225", ""), ("🌏 아시아", "항셍", "^HSI", ""),
             ("💱 환율·금리", "원/달러", "KRW=X", "원"), ("💱 환율·금리", "달러인덱스", "DX-Y.NYB", ""), ("💱 환율·금리", "美10년물", "^TNX", "%"),
             ("🛢 원자재", "WTI 유가", "CL=F", "$"), ("🛢 원자재", "금", "GC=F", "$"),
             ("₿ 코인", "비트코인", "BTC-USD", "$"), ("₿ 코인", "이더리움", "ETH-USD", "$")]


def _hist(tk: str, period: str = "1y"):
    from . import data as D
    try:
        df = D.history(tk, period=period)
        return df["close"].dropna() if df is not None and len(df) else None
    except Exception:  # noqa: BLE001
        return None


def _num(v: float) -> str:
    return f"{v:,.2f}" if abs(v) < 100 else f"{v:,.0f}"


def _pct(x) -> str:
    return "" if x is None or x != x else f"{x:+.1f}%"


def _arrow(x) -> str:
    return "▲" if (x or 0) > 0.05 else "▼" if (x or 0) < -0.05 else "·"


def _market(now: datetime) -> tuple[list[str], dict, dict]:
    """그룹별 시세 줄 + 계산해 둔 종가들(시장 온도에 다시 씀)."""
    from concurrent.futures import ThreadPoolExecutor
    from . import news_feed as NF
    live = {x["ticker"]: x for x in (NF.market_strip(ttl=300, deadline=8.0) or [])}   # 코스피 등은 네이버 실시간 값
    with ThreadPoolExecutor(max_workers=8) as ex:
        hs = dict(zip([r[2] for r in BRIEF_MKT], ex.map(_hist, [r[2] for r in BRIEF_MKT])))
    lines, grp, chg = [], None, {}
    for g, name, tk, unit in BRIEF_MKT:
        c = hs.get(tk)
        if c is None or len(c) < 6:
            continue
        last, d1 = float(c.iloc[-1]), (float(c.iloc[-1]) / float(c.iloc[-2]) - 1) * 100
        if tk in live and live[tk].get("last"):
            last, d1 = float(live[tk]["last"]), live[tk].get("chg_pct", d1)
        w1 = (last / float(c.iloc[-6]) - 1) * 100
        chg[name] = d1
        if g != grp:
            lines.append(f"\n{g}")
            grp = g
        u = unit if unit in ("원", "%") else ""
        pre = "$" if unit == "$" else ""
        lines.append(f"{_arrow(d1)} {name} {pre}{_num(last)}{u}  {_pct(d1)}  (1주 {_pct(w1)})")
    return lines, hs, chg


def _one_line(chg: dict) -> str:
    """📌 한 줄 요약 — 미국 · 한국 · 코인 · 환율 방향."""
    def w(x, up="상승", dn="하락", flat="보합"):
        return flat if x is None or abs(x) < 0.3 else up if x > 0 else dn
    bits = []
    if "나스닥" in chg:
        bits.append(f"미국 {w(chg['나스닥'])}(나스닥 {_pct(chg['나스닥'])})")
    if "코스피" in chg:
        bits.append(f"코스피 {w(chg['코스피'])}({_pct(chg['코스피'])})")
    if "비트코인" in chg:
        bits.append(f"비트코인 {_pct(chg['비트코인'])}")
    if "원/달러" in chg:
        bits.append(f"환율 {w(chg['원/달러'], '오름(원화 약세)', '내림(원화 강세)', '보합')}")
    return "📌 " + " · ".join(bits) if bits else ""


def _mood(hs: dict) -> list[str]:
    """🧭 시장 온도 — 공포 지수 · 큰 추세(200일선) · 미국 추세 규칙(QLD)."""
    out = []
    v = _hist("^VIX", "1mo")
    if v is not None and len(v):
        x = float(v.iloc[-1])
        word = "안정" if x < 15 else "보통" if x < 20 else "불안" if x < 30 else "공포"
        out.append(f"• 공포 지수(VIX) {x:.1f} → {word}")
    for name, tk in (("S&P500", "^GSPC"), ("코스피", "^KS11"), ("비트코인", "BTC-USD")):
        c = hs.get(tk)
        if c is not None and len(c) >= 200:
            gap = (float(c.iloc[-1]) / float(c.iloc[-200:].mean()) - 1) * 100
            out.append(f"• {name} 200일선 {'위' if gap >= 0 else '아래'} {gap:+.1f}% → {'긴 추세 상승' if gap >= 0 else '긴 추세 하락'}")
    q = _hist("QQQ", "1y")
    if q is not None and len(q) >= 150:
        gap = (float(q.iloc[-1]) / float(q.iloc[-150:].mean()) - 1) * 100
        st_ = "QLD 보유 구간" if gap > 1 else "현금 구간" if gap < -1 else "경계(±1% 안 · 전 상태 유지)"
        out.append(f"• 미국 추세 규칙: 나스닥100 150일선 대비 {gap:+.1f}% → {st_}")
    return out


def _watch_px(watch: list[dict] | None) -> list[str]:
    """⭐ 내 관심종목 — 오늘 · 1개월 · 최고가대비 (많이 움직인 순, 최대 10개)."""
    if not watch:
        return []
    from concurrent.futures import ThreadPoolExecutor
    from . import data as D
    tks = [d["ticker"] for d in watch][:20]
    with ThreadPoolExecutor(max_workers=6) as ex:
        hs = list(ex.map(lambda t: _hist(t, "max" if D.market_of(t) == "crypto" else "10y"), tks))
    rows = []
    for d, c in zip(watch, hs):
        if c is None or len(c) < 22:
            continue
        last = float(c.iloc[-1])
        d1 = (last / float(c.iloc[-2]) - 1) * 100
        m1 = (last / float(c.iloc[-22]) - 1) * 100
        dd = (last / float(c.max()) - 1) * 100
        nm = (d.get("name") or d["ticker"])[:10]
        rows.append((abs(d1), f"{_arrow(d1)} {nm} {_num(last)}  오늘 {_pct(d1)} · 1개월 {_pct(m1)} · 최고가대비 {dd:.0f}%"))
    return [r for _, r in sorted(rows, key=lambda x: -x[0])[:10]]


def _clean_sum(it: dict) -> str:
    import re
    sm = (it.get("summary_ko") or it.get("summary") or "").strip()
    sm = re.sub(r"^(Key Points|핵심 포인트|요점)\s*", "", sm)
    sm = re.sub(r"^\([^)]*=[^)]*\)\s*", "", sm)                       # (서울=연합뉴스)
    sm = re.sub(r"^[가-힣]{2,4}\s*(특파원|기자)\s*=\s*", "", sm)       # 홍길동 기자 =
    sm = re.sub(r"^\[[^\]]*\]\s*", "", sm)
    sm = re.split(r"(?<=[.!?。])\s|(?<=다\.)", sm)[0].strip()
    t = _title(it)
    if not sm or sm[:15] == t[:15]:
        return ""
    return sm[:60] + ("…" if len(sm) > 60 else "")


def _watch_items(watch: list[dict] | None, hours: float, now: datetime) -> list[tuple[dict, str]]:
    """내 관심종목 이름이 제목·요약에 나온 뉴스 (중요한 순) → [(기사, '삼성전자, 엔비디아')]."""
    from . import news_feed as NF
    if not watch:
        return []
    pats = NF._watch_patterns(watch)  # noqa: SLF001
    names = {d.get("ticker"): (d.get("name") or d.get("ticker")) for d in watch}
    hit = []
    for it in feed():
        if _age_min(it, now) > hours * 60:
            continue
        text = f"{it.get('title', '')} {it.get('title_ko', '')} {it.get('summary_ko', '')}"
        tks = [tk for tk, rx in pats if rx.search(text)]
        if tks:
            hit.append((it, ", ".join(names.get(t, t) for t in tks[:3])))
    return sorted(hit, key=lambda x: (-x[0].get("importance", 0), -x[0]["time"].timestamp()))


def _news_block(items: list[dict], start: int, tags: list[str] | None = None) -> list[str]:
    out = []
    for n, it in enumerate(items, start):
        t = html.escape(_title(it).rstrip("."))
        if tags:
            t = f"[{html.escape(tags[n - start])}] " + t
        head = f"<a href=\"{html.escape(it['url'])}\">{t}</a>" if it.get("url") else t
        sm = _clean_sum(it)
        src = it.get("source") or ""
        out.append(f"{n}. {head}" + (f"\n   └ {html.escape(sm)}" if sm else "") + (f"\n   <i>{html.escape(src)}</i>" if src else ""))
    return out


def brief_parts(kind: str, now: datetime | None = None, watch: list[dict] | None = None) -> list[str]:
    """브리핑을 휴대폰 알림 3개로: ① 시장 숫자 · 시장 온도 ② 일정 · 주요 뉴스 · 관심종목 뉴스 ③ 분야별 뉴스 (한 알림이 너무 길면 ntfy 가 파일로 바꿔 버림)."""
    from . import news_feed as NF
    now = now or datetime.now(timezone.utc)
    k = now.astimezone(KST)
    wd = k.weekday()
    sub_m = "밤사이 미국장 마감" if wd in (1, 2, 3, 4, 5) else "주말 · 시장 휴장"        # 토요일 아침 = 금요일 미국장 마감
    sub_e = "한국장 마감" if wd < 5 else "주말 · 시장 휴장"
    day = f"{k:%m/%d} ({'월화수목금토일'[wd]})"
    icon, name = ("☀️", "아침 브리핑") if kind == "morning" else ("🌙", "저녁 브리핑")
    sub = sub_m if kind == "morning" else sub_e
    # ① 시장
    mk, hs, chg = _market(now)
    p1 = [f"{icon} <b>{name} (1/3) 시장</b> · {day} · {sub}"]
    ol = _one_line(chg)
    if ol:
        p1.append(ol)
    p1 += mk
    mood = _mood(hs)
    if mood:
        p1.append("\n🧭 <b>시장 온도</b>\n" + "\n".join(mood))
    # ② 뉴스
    p2 = [f"{icon} <b>{name} (2/3) 주요 · 관심종목 뉴스</b> · {day}"]
    ev = _events(f"{k:%Y-%m-%d}")
    if kind == "evening":
        ev = [e for e in ev if e[2:4] >= "18" or not e[2:3].isdigit()]
    if ev:
        p2.append(("📅 <b>오늘 일정</b>\n" if kind == "morning" else "📅 <b>오늘 밤 일정</b>\n") + "\n".join(ev[:5]))
    hours = 14 if kind == "morning" else 10
    import re as _re
    items, seen_w = [], []
    for it in sorted(feed(), key=lambda i: -i.get("importance", 0)):   # 같은 소식(제목 낱말이 절반 넘게 겹침)은 중요한 쪽 한 번만
        if _re.search(r"(CEO|CFO|COO|이사|임원|director|officer|insider).{0,40}(매입|매각|인수|매수|매도|구매|buys|sells|acquires)", _title(it), _re.I) \
                and _re.search(r"(\$|달러)\s?[\d,]+|[\d,]+\s?달러", _title(it)):
            continue                                    # 임원 소액 주식 거래 공시는 뉴스가 아니라 뺌
        w = {x for x in _re.findall(r"[0-9A-Za-z가-힣]{2,}", _title(it))}
        if w and any(len(w & v) / max(1, min(len(w), len(v))) >= 0.5 for v in seen_w):
            continue
        seen_w.append(w)
        items.append(it)
    used: set = set()
    n = 1
    top = NF.top_stories(items, n=5, hours=hours) if items else []          # 📰 주요 뉴스 (분야 상관없이 가장 중요한 것)
    if top:
        p2.append("📰 <b>주요 뉴스</b>\n" + "\n".join(_news_block(top, n)))
        n += len(top)
        used |= {i.get("id") for i in top}
    ids = {i.get("id") for i in items}
    wl, per = [], {}
    for it, tag in _watch_items(watch, 24, now):           # ⭐ 바로 아래 내 관심종목 뉴스 (종목마다 최대 2건 · 모두 5건)
        if it.get("id") in used or it.get("id") not in ids or per.get(tag, 0) >= 2:
            continue
        per[tag] = per.get(tag, 0) + 1
        wl.append((it, tag))
        if len(wl) >= 5:
            break
    if wl:
        p2.append("⭐ <b>관심종목 뉴스</b>\n" + "\n".join(_news_block([i for i, _ in wl], n, tags=[t for _, t in wl])))
        n += len(wl)
        used |= {i.get("id") for i, _ in wl}
    elif watch:
        p2.append("⭐ <b>관심종목 뉴스</b>\n• 지난 하루 동안 내 관심종목 소식은 없었어요")
    p2.append("<i>아래 버튼으로 1~3번 기사를 바로 열 수 있어요\n👉 국내 · 해외 · 코인 뉴스는 다음 알림 (3/3)으로 이어져요</i>")
    p3 = [f"{icon} <b>{name} (3/3) 분야별 뉴스</b> · {day}"]
    for title, cats, cnt in (("🇰🇷 국내 증시", {"kr"}, 3), ("🌎 해외 · 경제", {"us", "macro", "tech"}, 3), ("₿ 코인", {"crypto"}, 2)):
        pool = [i for i in items if i.get("category") in cats and i.get("id") not in used]
        more = NF.top_stories(pool, n=cnt, hours=hours) if pool else []
        if more:
            p3.append(f"{title}\n" + "\n".join(_news_block(more, n)))
            n += len(more)
            used |= {i.get("id") for i in more}
    p3.append("<i>아래 버튼으로 이 묶음의 첫 3개 기사를 열 수 있어요 · 받을 소식은 ⚙️ 설정 › 알림</i>")
    p1.append("\n👉 주요 뉴스 · 관심종목 뉴스는 다음 알림 (2/3)으로 이어져요")
    out = ["\n".join(p1), "\n\n".join(x for x in p2 if x)]
    if len(p3) > 2:
        out.append("\n\n".join(p3))
    else:                                                  # 분야별 뉴스가 없으면 2개로 끝 — 번호도 맞춤
        out = [o.replace("(1/3)", "(1/2)").replace("(2/3)", "(2/2)").replace("\n👉 국내 · 해외 · 코인 뉴스는 다음 알림 (3/3)으로 이어져요", "")
               .replace("다음 알림 (2/3)", "다음 알림 (2/2)") for o in out]
    return out


def brief(kind: str, now: datetime | None = None, watch: list[dict] | None = None) -> str:
    """kind = morning | evening (한 덩어리 글 — 화면 미리보기 · 점검용)."""
    return "\n\n".join(brief_parts(kind, now, watch))


def due_briefs(settings: dict, done: dict, now: datetime | None = None) -> list[str]:
    """지금 보낼 차례인 브리핑 종류 (이미 오늘 보낸 것은 빼고)."""
    now = now or datetime.now(timezone.utc)
    k = now.astimezone(KST)
    hm, day = k.hour * 100 + k.minute, f"{k:%Y-%m-%d}"
    due = []
    if on(settings, "brief_morning") and 730 <= hm < 1000:            # 주말 포함 매일 (2026-12-19 사용자 요청)
        due.append("morning")
    if on(settings, "brief_evening") and 1800 <= hm < 2100:
        due.append("evening")
    return [x for x in due if (done or {}).get(x) != day]


def run_for_user(settings: dict, watch: list[dict] | None, send, state: dict, now: datetime | None = None, log=print) -> int:
    """한 사용자: 보낼 소식을 보내고 state(news_state)를 고친다. send(text) → bool. 보낸 메시지 수."""
    now = now or datetime.now(timezone.utc)
    sent_ids = list(state.get("ids") or [])
    done = dict(state.get("brief") or {})
    n = 0
    day = f"{now.astimezone(KST):%Y-%m-%d}"
    for kind in due_briefs(settings, done, now):
        try:
            ok = False
            import time as _t
            for j, part in enumerate(brief_parts(kind, now, watch)):
                if j:
                    _t.sleep(1.5)                       # ntfy 는 초 단위로 기록 → 같은 초면 순서가 섞여 (1/3)(2/3)(3/3) 차례가 바뀜
                ok = send(part) or ok
            if ok:
                n += 1
                done[kind] = day
        except Exception as e:  # noqa: BLE001
            log(f"  브리핑 {kind} 실패: {e}")
    try:
        for msg, ids in news_messages(settings, watch, set(sent_ids), now):
            if send(msg):
                n += 1
                sent_ids += ids
    except Exception as e:  # noqa: BLE001
        log(f"  뉴스 실패: {e}")
    state["ids"] = sent_ids[-400:]
    state["brief"] = done
    return n

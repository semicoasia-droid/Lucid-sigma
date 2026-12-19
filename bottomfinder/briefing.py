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


def _strip() -> str:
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


def brief(kind: str, now: datetime | None = None, watch: list[dict] | None = None) -> str:
    """kind = morning | evening."""
    from . import news_feed as NF
    now = now or datetime.now(timezone.utc)
    k = now.astimezone(KST)
    wd = k.weekday()
    sub_m = "밤사이 미국장 마감" if wd in (1, 2, 3, 4, 5) else "주말 · 시장 휴장"        # 토요일 아침 = 금요일 미국장 마감
    sub_e = "한국장 마감" if wd < 5 else "주말 · 시장 휴장"
    day = f"{k:%m/%d} ({'월화수목금토일'[wd]})"
    head = {"morning": f"☀️ <b>아침 브리핑</b> · {day} · {sub_m}",
            "evening": f"🌙 <b>저녁 브리핑</b> · {day} · {sub_e}"}[kind]
    parts = [head, _strip()]
    ev = _events(f"{k:%Y-%m-%d}")
    if kind == "evening":
        ev = [e for e in ev if e[2:4] >= "18" or not e[2:3].isdigit()]
    if ev:
        parts.append(("📅 <b>오늘 일정</b>\n" if kind == "morning" else "📅 <b>오늘 밤 일정</b>\n") + "\n".join(ev[:5]))
    top = NF.top_stories(feed(), n=5, hours=12 if kind == "morning" else 10)
    if top:
        parts.append("📰 <b>주요 뉴스</b>\n" + "\n".join(_line(i) for i in top))
    wn = _watch_news(watch, 14 if kind == "morning" else 10, now)
    if wn:
        parts.append("⭐ <b>내 관심종목 뉴스</b>\n" + "\n".join(wn))
    parts.append("<i>Lucid-sigma · 받을 소식은 ⚙️ 설정 › 알림에서 바꿀 수 있어요</i>")
    return "\n\n".join(p for p in parts if p)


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
            if send(brief(kind, now, watch)):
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

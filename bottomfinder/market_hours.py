"""시장 개장 상태 — 한국(KRX) · 미국(NYSE/NASDAQ) 정규장.

state(market) -> "open" | "pre" | "post" | "holiday"
  open    : 지금 정규장 진행 중
  pre     : 오늘 열리는 날인데 아직 개장 전
  post    : 오늘 장이 끝남
  holiday : 주말 또는 공휴일 (오늘은 장이 열리지 않음)
미국 시간은 뉴욕 현지 시각(서머타임 자동 반영)으로 판단한다.
휴장일 목록은 거래소 공지 기준 (2026~2027). 해가 바뀌면 추가할 것.
"""
from __future__ import annotations

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
NY = ZoneInfo("America/New_York")

KR_HOLIDAYS = {
    # 2026
    "2026-01-01", "2026-02-16", "2026-02-17", "2026-02-18", "2026-03-02", "2026-05-01", "2026-05-05", "2026-05-25",
    "2026-06-03", "2026-08-17", "2026-09-24", "2026-09-25", "2026-10-05", "2026-10-09", "2026-12-25", "2026-12-31",
    # 2027
    "2027-01-01", "2027-02-08", "2027-02-09", "2027-03-01", "2027-05-05", "2027-05-13", "2027-08-16", "2027-09-14",
    "2027-09-15", "2027-09-16", "2027-10-04", "2027-10-11", "2027-12-27", "2027-12-31",
}
US_HOLIDAYS = {
    # 2026
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07",
    "2026-11-26", "2026-12-25",
    # 2027
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06",
    "2027-11-25", "2027-12-24",
}
_CFG = {"kr": (KST, time(9, 0), time(15, 30), KR_HOLIDAYS),
        "us": (NY, time(9, 30), time(16, 0), US_HOLIDAYS),
        # 프리장: 한국 넥스트레이드(NXT) 프리마켓 08:00~08:50 · 미국 프리마켓 뉴욕 04:00~09:30 (한국 18:00, 서머타임 17:00)
        "kr_pre": (KST, time(8, 0), time(8, 50), KR_HOLIDAYS),
        "us_pre": (NY, time(4, 0), time(9, 30), US_HOLIDAYS)}
LABEL = {"open": "진행 중", "pre": "개장 전", "post": "장 마감", "holiday": "휴장"}


def is_trading_day(market: str, d: date) -> bool:
    return d.weekday() < 5 and d.isoformat() not in _CFG[market][3]


def state(market: str, now: datetime | None = None) -> str:
    tz, op, cl, _ = _CFG[market]
    n = (now or datetime.now(tz)).astimezone(tz)
    if not is_trading_day(market, n.date()):
        return "holiday"
    t = n.time()
    if t < op:
        return "pre"
    if t < cl:
        return "open"
    return "post"


def state_kst(market: str, now: datetime | None = None) -> str:
    """한국에서 보는 사람 기준. 미국은 한국 날짜로 '오늘 밤 열리는 날'이면 뉴욕이 아직 전날(장 마감·주말)이어도 '개장 전'."""
    n = now or datetime.now(KST)
    s = state(market, n)
    if market.startswith("us") and s in ("post", "holiday"):
        ny_d, kr_d = n.astimezone(NY).date(), n.astimezone(KST).date()
        if kr_d > ny_d and is_trading_day(market, kr_d):
            return "pre"
    return s


def _fmt_left(sec: float) -> str:
    m = max(1, int(sec // 60) + (1 if sec % 60 else 0))
    if m < 60:
        return f"{m}분"
    h, m = divmod(m, 60)
    if h >= 24:
        d, h = divmod(h, 24)
        return f"{d}일 {h}시간" if h else f"{d}일"
    return f"{h}시간 {m}분" if m else f"{h}시간"


def countdown(market: str, now: datetime | None = None) -> str:
    """'마감까지 2시간 8분' / '개장까지 45분' — 장 상태 옆에 붙이는 짧은 남은 시간."""
    from datetime import timedelta
    tz, op, cl, _ = _CFG[market]
    n = (now or datetime.now(tz)).astimezone(tz)
    if state(market, n) == "open":
        return ("정규장까지 " if market.endswith("_pre") else "마감까지 ") + _fmt_left((datetime.combine(n.date(), cl, tz) - n).total_seconds())
    return "개장까지 " + _fmt_left((next_open(market, n) - n).total_seconds())


def next_open(market: str, now: datetime | None = None) -> datetime:
    """다음 개장 시각 (그 시장 시간대). 지금 열려 있으면 오늘 개장 시각."""
    from datetime import timedelta
    tz, op, cl, _ = _CFG[market]
    n = (now or datetime.now(tz)).astimezone(tz)
    d = n.date() if n.time() < cl else n.date() + timedelta(days=1)
    for _ in range(15):
        if is_trading_day(market, d):
            break
        d += timedelta(days=1)
    return datetime.combine(d, op, tz)

"""📰 단타 종목의 호재·악재 — 최근 뉴스 제목을 모아 단어로 호재/악재를 표시하고, 실적 발표가 가까우면 알린다.

제목 단어만 보는 간단한 표시라 틀릴 수 있다 (화면에도 그렇게 적는다). 직접 찾아보지 않아도 '무슨 일이 있나' 를 한눈에.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from . import daytrade_data as DT

KST = timezone(timedelta(hours=9))

UP_KO = ("상향", "서프라이즈", "호실적", "최대 실적", "사상 최대", "최대 매출", "턴어라운드", "흑자 전환", "흑자전환", "수주", "공급 계약",
         "공급계약", "승인", "인수", "자사주", "배당 확대", "급등", "신고가", "상한가", "목표가 상향", "투자 유치", "협력", "계약 체결", "상승", "최고", "급증", "호조", "강세", "1위")
DOWN_KO = ("하향", "쇼크", "부진", "둔화", "악화", "실망", "감익", "피크아웃", "적자", "유상증자", "전환사채", "소송", "횡령", "배임",
           "거래 정지", "거래정지", "상장폐지", "급락", "하한가", "신저가", "리콜", "제재", "압수수색", "목표가 하향", "블록딜", "매도 폭탄", "하락", "최저", "급감", "약세", "무산", "철회", "경고")
UP_EN = (r"\bbeats?\b", r"\braise[sd]? (guidance|outlook|forecast)", r"\bupgrade", r"\brecord (revenue|sales|profit|high)", r"\bsurge",
         r"\bsoar", r"\bjumps?\b", r"\brall(y|ies)", r"\bapproval\b", r"\bapproved\b", r"\bwins?\b .*\b(contract|deal|order)", r"\bbuyback",
         r"\bpartnership", r"\bacquir", r"\bprice target (raised|hike)", r"\boutperform", r"\bbullish",
         r"\b(is|are) up\b.*\btoday", r"\binflows?\b", r"\bgains?\b", r"\bclimbs?\b", r"\bspikes?\b", r"\bskyrocket", r"\brebound")
DOWN_EN = (r"\bmiss(es|ed)?\b", r"\bcuts? (guidance|outlook|forecast)", r"\blowers? (guidance|outlook|forecast)", r"\bdowngrade", r"\bplunge",
           r"\bslump", r"\btumble", r"\bsinks?\b", r"\bfalls?\b", r"\bdrops?\b", r"\blawsuit", r"\bprobe\b", r"\binvestigation", r"\bsec charges",
           r"\boffering\b", r"\bdilut", r"\brecall", r"\bhalt", r"\bbankrupt", r"\bdelist", r"\bprice target (cut|lowered)", r"\bbearish",
           r"\bshort seller", r"\bdowngraded", r"\bbear market", r"\bfail(s|ed)?\b", r"\bplummet", r"\bworth .* less",
           r"\bwoes?\b", r"\bheadwinds?\b", r"\bpush(es)? .*\bdown\b", r"\b(is|are) down\b", r"\bdown today",
           r"\boutflows?\b", r"\bpull .* (money|cash) out", r"\bsell-?off", r"\bcrash", r"\bdeclines?\b", r"\bslides?\b",
           r"\bsinking\b", r"\btank(s|ed)?\b", r"\bwarns?\b")
_UP_RX = re.compile("|".join(UP_EN), re.I)
_DN_RX = re.compile("|".join(DOWN_EN), re.I)


def tag(title: str) -> str:
    """'호재' · '악재' · '' (둘 다 걸리거나 없으면 빈칸)."""
    t = title or ""
    up = any(w in t for w in UP_KO) or bool(_UP_RX.search(t))
    dn = any(w in t for w in DOWN_KO) or bool(_DN_RX.search(t))
    if up and not dn:
        return "호재"
    if dn and not up:
        return "악재"
    return ""


def _kst(v) -> datetime | None:
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(float(v), timezone.utc).astimezone(KST)
        s = str(v)
        if re.fullmatch(r"\d{12}", s):
            return datetime.strptime(s, "%Y%m%d%H%M").replace(tzinfo=KST)
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(KST)
    except Exception:  # noqa: BLE001
        return None


def _names(ticker: str, name: str | None) -> list[str]:
    base = ticker.split(".")[0].split("-")[0].upper()
    out = [base] if len(base) >= 2 and not base.isdigit() else []
    if name:
        nm = re.sub(r"\b(Inc|Corp|Corporation|Ltd|Co|Holdings|Group|plc|N\.?V|S\.?A|Class [A-C])\b\.?,?", "", name, flags=re.I).strip(" ,.")
        if nm:
            out.append(nm.split()[0] if len(nm.split()[0]) >= 4 else nm)
    return out


@DT._keep(900)  # noqa: SLF001
def headlines(ticker: str, name: str | None = None, hours: int = 72, n: int = 6) -> list[dict]:
    """최근 hours 시간의 그 종목 뉴스 [{time(KST), title, source, url, tag}] — 최신순."""
    info = DT.resolve(ticker)
    rows: list[dict] = []
    if info["market"] == "kr":
        from . import korea as K
        df = K.news(info["code"], 20)
        for r in (df.to_dict("records") if len(df) else []):
            rows.append({"time": _kst(r.get("datetime")), "title": r.get("title") or "", "source": r.get("source") or "", "url": r.get("url")})
    else:
        from . import data as D
        pats = _names(info["ticker"], name)
        for r in D.yahoo_news(info["ticker"]):
            t = r.get("title") or ""
            if pats and not any(re.search(rf"\b{re.escape(p)}", t, re.I) for p in pats):
                continue                            # 시장 전체 기사는 뺀다
            rows.append({"time": _kst(r.get("time")), "title": t, "source": r.get("source") or "", "url": r.get("url")})
    now = datetime.now(KST)
    rows = [r for r in rows if r["title"] and (r["time"] is None or now - r["time"] <= timedelta(hours=hours))]
    rows.sort(key=lambda r: r["time"] or now, reverse=True)
    seen, out = set(), []
    for r in rows:
        k = re.sub(r"\W", "", r["title"])[:40]
        if k in seen:
            continue
        seen.add(k)
        r["tag"] = tag(r["title"])
        out.append(r)
    return out[:n]


def earnings_soon(ticker: str, within: int = 5) -> dict | None:
    """within 일 안에 실적 발표가 있으면 {"date", "days"}."""
    if DT.resolve(ticker)["market"] == "crypto":
        return None
    try:
        from .views import financials as F
        e = F.next_earnings(ticker)
    except Exception:  # noqa: BLE001
        return None
    if e and e.get("days") is not None and 0 <= int(e["days"]) <= within:
        return e
    return None

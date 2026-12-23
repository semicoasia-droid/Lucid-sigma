"""📡 실시간 뉴스 — 무료 RSS/Atom + 관심종목 야후 뉴스 수집 · 정규화 · 중복 제거 · 중요도 · 한국어 번역.

Streamlit 을 쓰지 않는 순수 데이터 모듈.

공개 API
  CATEGORIES                  : [(key, 라벨)] — all/us/macro/tech/kr/crypto/watch
  SOURCES                     : 사용하는 피드 목록
  get_feed(watch, translate_limit=60, max_age_hours=48) -> {"items", "status", "fetched_at", "timing"}
  translate_items(items, limit) : title_ko / summary_ko 채움 (캐시 우선, 새 번역은 limit 개까지)
  market_strip()              : 시장 지표 [{label, ticker, last, chg_pct, unit}]
  clear_cache()               : 피드 캐시 비우기 (새로고침 버튼)
  time_ago(dt), to_kst(dt)

항목 형식: {id, time(tz-aware UTC), source, source_key, category, cats(set), title, title_ko, summary, summary_ko,
          url, tickers(list), mention(bool: 제목에 관심종목 직접 언급), importance(0~100), breaking(bool), lang("en"/"ko"), also(list[str])}
"""
from __future__ import annotations

import hashlib
import os
import html as _html
import re
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests
from bs4 import BeautifulSoup

from . import translate as T

KST = timezone(timedelta(hours=9), "KST")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
      "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"}
TIMEOUT = 7
TTL = 60

CATEGORIES = [("all", "전체"), ("kr", "한국"), ("us", "미국 시장"), ("crypto", "코인"), ("macro", "🏛 연준·매크로"), ("tech", "💻 기술·반도체"),
              ("watch", "⭐ 내 관심종목")]   # 시장 순서 = 한국 · 미국 · 코인 (앱 전체 같게)
CAT_LABEL = dict(CATEGORIES)
CAT_SHORT = {"kr": "한국", "us": "미국", "crypto": "코인", "macro": "매크로", "tech": "테크", "watch": "관심"}

# (key, 표시 이름, URL, 기본 분류, 언어, 출처 가중치)
SOURCES: list[tuple[str, str, str, str, str, int]] = [
    ("cnbc_top", "CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "us", "en", 4),
    ("cnbc_fin", "CNBC 마켓", "https://www.cnbc.com/id/10000664/device/rss/rss.html", "us", "en", 4),
    ("cnbc_econ", "CNBC 경제", "https://www.cnbc.com/id/20910258/device/rss/rss.html", "macro", "en", 4),
    ("cnbc_tech", "CNBC 테크", "https://www.cnbc.com/id/19854910/device/rss/rss.html", "tech", "en", 3),
    ("cnbc_earn", "CNBC 실적", "https://www.cnbc.com/id/15839135/device/rss/rss.html", "us", "en", 3),
    ("mw_bull", "MarketWatch 속보", "https://feeds.content.dowjones.io/public/rss/mw_bulletins", "us", "en", 10),
    ("mw_top", "MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "us", "en", 3),
    ("wsj_mkt", "WSJ 마켓", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain", "us", "en", 5),
    ("inv_news", "Investing.com", "https://www.investing.com/rss/news.rss", "us", "en", 4),
    ("inv_econ", "Investing 경제지표", "https://www.investing.com/rss/news_14.rss", "macro", "en", 4),
    ("inv_fx", "Investing 외환", "https://www.investing.com/rss/news_1.rss", "macro", "en", 2),
    ("nasdaq", "Nasdaq", "https://www.nasdaq.com/feed/rssoutbound?category=Markets", "us", "en", 2),
    ("ft_mkt", "FT 마켓", "https://www.ft.com/markets?format=rss", "us", "en", 4),
    ("fed", "연준(Fed)", "https://www.federalreserve.gov/feeds/press_all.xml", "macro", "en", 12),
    ("sec", "SEC", "https://www.sec.gov/news/pressreleases.rss", "us", "en", 3),
    ("coindesk", "CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/", "crypto", "en", 3),
    ("cointel", "Cointelegraph", "https://cointelegraph.com/rss", "crypto", "en", 2),
    ("hk_fin", "한국경제 증권", "https://www.hankyung.com/feed/finance", "kr", "ko", 3),
    ("hk_eco", "한국경제 경제", "https://www.hankyung.com/feed/economy", "kr", "ko", 2),
    ("mk_stock", "매일경제 증권", "https://www.mk.co.kr/rss/50200011/", "kr", "ko", 3),
    ("mk_eco", "매일경제 경제", "https://www.mk.co.kr/rss/30100041/", "kr", "ko", 2),
    ("yna_mkt", "연합뉴스 마켓", "https://www.yna.co.kr/rss/market.xml", "kr", "ko", 4),
    ("yna_eco", "연합뉴스 경제", "https://www.yna.co.kr/rss/economy.xml", "kr", "ko", 3),
]
YAHOO_GENERAL = ("yahoo", "Yahoo Finance", "^GSPC")   # finance.yahoo.com/news/rssindex 는 404 → yfinance 뉴스로 대체
MAX_WATCH = 20

# ───────────────────────── 분류 · 중요도 키워드 ─────────────────────────
_CAT_RX = {
    "crypto": re.compile(r"\b(bitcoin|btc|crypto\w*|ether(eum)?|solana|stablecoin|blockchain|coinbase|binance|xrp|dogecoin|token)\b"
                         r"|비트코인|이더리움|가상자산|암호화폐|코인|스테이블코인|업비트|빗썸", re.I),
    "macro": re.compile(r"\b(fed|fomc|federal reserve|powell|inflation|cpi|pce|ppi|interest rates?|rate (cut|hike)s?|treasur(y|ies)|"
                        r"yields?|bond market|jobs report|payrolls?|nonfarm|jobless|unemployment|gdp|recession|ecb|boj|"
                        r"central bank|tariffs?|trade war|dollar|economy|economic|retail sales|consumer confidence)\b"
                        r"|연준|금리|기준금리|물가|인플레|고용|실업|국채|환율|관세|경기침체|한은|한국은행", re.I),
    "tech": re.compile(r"\b(nvidia|chips?|chipmakers?|semiconductors?|tsmc|amd|intel|micron|broadcom|qualcomm|asml|"
                       r"apple|microsoft|alphabet|google|meta|amazon|tesla|openai|anthropic|ai|artificial intelligence|"
                       r"data centers?|cloud|software|quantum|hbm)\b"
                       r"|반도체|엔비디아|삼성전자|하이닉스|인공지능|빅테크|애플|마이크로소프트|테슬라|파운드리", re.I),
    "kr": re.compile(r"\b(korea\w*|kospi|kosdaq|samsung|sk hynix|hyundai)\b", re.I),
}
# (정규식, 가중치)
_IMP = [
    (re.compile(r"\bbreaking\b|\bjust in\b|속보|\[긴급\]|긴급", re.I), 30),
    (re.compile(r"\b(fomc|powell|fed (chair|decision|minutes))\b|연준 의장|FOMC|파월", re.I), 18),
    (re.compile(r"\b(fed|federal reserve)\b|연준", re.I), 10),
    (re.compile(r"\brate (cut|hike)s?\b|\binterest rates?\b|금리 (인하|인상|동결)|기준금리", re.I), 12),
    (re.compile(r"\b(cpi|pce|ppi|inflation)\b|소비자물가|물가", re.I), 14),
    (re.compile(r"\b(jobs report|payrolls?|nonfarm|jobless claims|unemployment rate)\b|고용지표|실업률|비농업", re.I), 12),
    (re.compile(r"\btariffs?\b|\btrade war\b|관세|무역전쟁", re.I), 12),
    (re.compile(r"\bguidance\b|\boutlook (cut|raise)|가이던스|전망 (상향|하향)", re.I), 8),
    (re.compile(r"\b(downgrades?|upgrades?|downgraded|upgraded|price target)\b|목표가|투자의견", re.I), 8),
    (re.compile(r"\bSEC\b|금융감독원|금감원|금융위", 0), 6),
    (re.compile(r"\b(halt(s|ed)?|trading halt|suspend(s|ed)?)\b|거래 ?정지|서킷브레이커|사이드카", re.I), 16),
    (re.compile(r"\b(plunge[sd]?|plummet\w*|tumble[sd]?|crash(es|ed)?|sink[s]?|sank|slump[s]?|rout|sell-?off|"
                r"surge[sd]?|soar(s|ed)?|skyrocket\w*|rall(y|ies|ied)|spike[sd]?|jump(s|ed)?)\b"
                r"|급락|급등|폭락|폭등|곤두박질|치솟|쇼크", re.I), 12),
    (re.compile(r"\b(bankrupt\w*|chapter 11|insolven\w*|default(s|ed)?)\b|파산|부도|법정관리|디폴트", re.I), 18),
    (re.compile(r"\b(merger|acquisitions?|acquire[sd]?|buyout|takeover|to buy|deal to)\b|인수|합병|M&A", re.I), 12),
    (re.compile(r"\b(earnings|revenue|profit)\b.*\b(beat|miss|tops?|misses|falls short|exceeds?)\b|"
                r"\b(beats?|misses|tops) (estimates|expectations|forecasts)\b|어닝 ?(서프라이즈|쇼크)|깜짝 실적|실적 발표", re.I), 12),
    (re.compile(r"\b(record high|all-time high|record close|52-week (high|low))\b|사상 최고|역대 최고|신고가|최저치", re.I), 8),
    (re.compile(r"\b(recession|stagflation|crisis|emergency|contagion)\b|경기침체|위기|비상", re.I), 10),
    (re.compile(r"\b(war|attack|strike[sd]?|sanctions?|missile|invasion)\b|전쟁|공습|제재|미사일", re.I), 8),
    (re.compile(r"\b(layoffs?|job cuts|recall|probe|investigation|lawsuit|antitrust|fined)\b|감원|리콜|조사|소송|과징금", re.I), 6),
    (re.compile(r"\b(dow|s&p 500|nasdaq|stocks?|wall street)\b|코스피|코스닥|뉴욕증시|증시", re.I), 4),
]
_PCT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s?%")
_TICK_SUFFIX = re.compile(r"\.(KS|KQ|T|HK|L|TO|DE|PA)$|-USD$|=X$|=F$", re.I)
_NAME_SUFFIX = re.compile(r"[,.]?\s+(inc|corp|corporation|co|company|ltd|limited|plc|holdings?|group|class [a-c]|sa|nv|ag|se)\.?$", re.I)
_AMBIG = {"AI", "IT", "ON", "ALL", "NOW", "ARE", "BE", "GO", "SO", "CAN", "EV", "US", "UK", "EU", "CEO", "IPO", "ETF", "GDP",
          "CPI", "FED", "SEC", "OPEN", "REAL", "LOW", "KEY", "CAR", "FAST", "HAS", "ONE", "TWO", "NEW", "BIG", "WELL", "PLAY",
          "RUN", "SEE", "CASH", "LIFE", "LOVE", "HOOD", "FOR", "AN", "AM", "PM", "OR", "AT", "BY", "DO", "UP", "TV", "PC", "AGO"}
_TAGS = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")

# ───────────────────────── 캐시 ─────────────────────────
_lock = threading.Lock()
_src_cache: dict[str, tuple[float, list[dict], dict]] = {}   # key → (ts, raw items, status)
_tr: dict[str, str] = {}                                      # 자체 번역 캐시 (translate 모듈 캐시와 병행)


def clear_cache():
    with _lock:
        _src_cache.clear()


# ───────────────────────── 유틸 ─────────────────────────
def _clean(text) -> str:
    if not text:
        return ""
    s = str(text)
    if "<" in s and ">" in s:
        try:
            s = BeautifulSoup(s, "lxml").get_text(" ")
        except Exception:
            s = _TAGS.sub(" ", s)
    return _WS.sub(" ", _html.unescape(s)).strip()


def _trim(text: str, n: int = 200) -> str:
    if len(text) <= n:
        return text
    cut = text[:n]
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > n * 0.6 else cut).rstrip(" ,.;:") + "…"


def _parse_time(v) -> datetime | None:
    if v is None or v == "":
        return None
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(float(v), timezone.utc)
        s = str(v).strip()
        if s.isdigit():
            return datetime.fromtimestamp(int(s), timezone.utc)
        try:
            d = parsedate_to_datetime(s)
        except Exception:
            d = None
        if d is None:
            s2 = s.replace("Z", "+00:00")
            if re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}(:\d{2})?$", s2):
                s2 = s2.replace(" ", "T")
            d = datetime.fromisoformat(s2)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)   # Investing.com 등 시간대 표기 없는 피드는 UTC
        return d.astimezone(timezone.utc)
    except Exception:
        return None


def to_kst(d: datetime | None) -> datetime | None:
    return d.astimezone(KST) if d else None


def time_ago(d: datetime | None, now: datetime | None = None) -> str:
    if not d:
        return ""
    now = now or datetime.now(timezone.utc)
    sec = max(0, (now - d).total_seconds())
    if sec < 60:
        return "방금"
    if sec < 3600:
        return f"{int(sec // 60)}분 전"
    if sec < 86400:
        return f"{int(sec // 3600)}시간 전"
    return to_kst(d).strftime("%m/%d %H:%M")


def _uid(url: str, title: str) -> str:
    return hashlib.md5((url or title or "").encode("utf-8", "ignore")).hexdigest()[:12]


# ───────────────────────── 수집 ─────────────────────────
def _parse_feed(content: bytes) -> list[dict]:
    soup = BeautifulSoup(content, "xml")
    out = []
    for it in soup.find_all(["item", "entry"])[:60]:
        try:
            t = it.find("title")
            title = _clean(t.get_text() if t else "")
            if not title:
                continue
            link = ""
            ln = it.find("link")
            if ln is not None:
                link = (ln.get("href") or ln.get_text() or "").strip()
            if not link:
                g = it.find("guid")
                link = g.get_text().strip() if g is not None and g.get_text().startswith("http") else ""
            d = it.find(["pubDate", "published", "updated", "date", "dc:date"])
            desc = it.find(["description", "summary"])
            summary = _clean(desc.get_text() if desc else "")
            out.append({"title": title, "url": link, "time": _parse_time(d.get_text() if d else None), "summary": summary})
        except Exception:
            continue
    return out


def _fetch_rss(src) -> tuple[list[dict], dict]:
    key, name, url, cat, lang, w = src
    t0 = time.time()
    st = {"key": key, "name": name, "ok": False, "count": 0, "ms": 0, "error": ""}
    try:
        r = requests.get(url, headers=UA, timeout=TIMEOUT)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        raw = _parse_feed(r.content)
        if not raw:
            raise RuntimeError("항목 없음")
        for x in raw:
            x.update(source=name, source_key=key, category=cat, lang=lang, weight=w, tickers=[])
        st.update(ok=True, count=len(raw))
        return raw, st
    except Exception as e:  # noqa: BLE001
        st["error"] = str(e)[:80]
        return [], st
    finally:
        st["ms"] = int((time.time() - t0) * 1000)


def _yahoo_search_news(ticker: str, n: int = 10) -> list[dict]:
    """yfinance 가 막혔을 때의 대체 경로 — Yahoo 검색 API 의 뉴스 (yahoo_news 와 같은 모양으로)."""
    try:
        r = requests.get("https://query2.finance.yahoo.com/v1/finance/search",
                         params={"q": ticker, "newsCount": n, "quotesCount": 0}, headers={"User-Agent": "Mozilla/5.0"}, timeout=TIMEOUT)
        r.raise_for_status()
        return [{"time": x.get("providerPublishTime"), "title": x.get("title"), "source": x.get("publisher"), "url": x.get("link")}
                for x in (r.json().get("news") or [])]
    except Exception:
        return []


def _fetch_yahoo(key: str, name: str, ticker: str, cat: str, tickers: list[str]) -> tuple[list[dict], dict]:
    t0 = time.time()
    st = {"key": key, "name": name, "ok": False, "count": 0, "ms": 0, "error": ""}
    try:
        from . import data as D
        raw = []
        try:
            news = D.yahoo_news(ticker) or []
        except Exception:
            news = []
        if not news:
            news = _yahoo_search_news(ticker)
        for n in news:
            try:
                title = _clean(n.get("title"))
                if not title:
                    continue
                src = n.get("source") or "Yahoo"
                raw.append({"title": title, "url": n.get("url") or "", "time": _parse_time(n.get("time")), "summary": "",
                            "source": f"{src}" if key == "yahoo" else f"{src} · {ticker}", "source_key": key, "category": cat,
                            "lang": "en", "weight": 3, "tickers": list(tickers)})
            except Exception:
                continue
        if not raw:
            raise RuntimeError("항목 없음")
        st.update(ok=True, count=len(raw))
        return raw, st
    except Exception as e:  # noqa: BLE001
        st["error"] = str(e)[:80]
        return [], st
    finally:
        st["ms"] = int((time.time() - t0) * 1000)


def _cached(key: str, fn, *args) -> tuple[list[dict], dict]:
    now = time.time()
    with _lock:
        hit = _src_cache.get(key)
    if hit and now - hit[0] < TTL:
        return [dict(x) for x in hit[1]], dict(hit[2], cached=True)
    items, st = fn(*args)
    if not st["ok"] and hit and now - hit[0] < 600:      # 일시 실패면 10분 안의 이전 결과 사용
        return [dict(x) for x in hit[1]], dict(hit[2], cached=True, stale=True)
    with _lock:
        _src_cache[key] = (now, items, st)
    return [dict(x) for x in items], st


_POOL = ThreadPoolExecutor(max_workers=24, thread_name_prefix="newsfeed")
_inflight: dict[str, Future] = {}


def _submit(key: str, fn, args) -> Future:
    """같은 소스를 동시에 두 번 가져오지 않게 진행 중인 작업을 재사용."""
    with _lock:
        f = _inflight.get(key)
        if f is not None and not f.done():
            return f
        f = _POOL.submit(_cached, key, fn, *args)
        _inflight[key] = f
        return f


def fetch_all(watch: list[dict] | None = None, deadline: float = 8.0) -> tuple[list[dict], list[dict]]:
    """모든 소스를 병렬로 가져온다 → (raw items, status list).
    deadline 초 안에 못 끝난 소스는 '대기 중'으로 표시하고 뒤에서 계속 받아 캐시에 넣는다 (다음 새로고침에 반영)."""
    jobs = [(s[0], _fetch_rss, (s,)) for s in SOURCES]
    k, n, t = YAHOO_GENERAL
    jobs.append((k, _fetch_yahoo, (k, n, t, "us", [])))
    for d in (watch or [])[:MAX_WATCH]:
        tk = str(d.get("ticker") or "").strip()
        if tk:
            jobs.append((f"watch:{tk}", _fetch_yahoo, (f"watch:{tk}", f"관심 {tk}", tk, "watch", [tk])))
    names = {s[0]: s[1] for s in SOURCES}
    names[k] = n
    items, status = [], []
    futs = [(key, _submit(key, fn, args)) for key, fn, args in jobs]
    wait([f for _, f in futs], timeout=deadline)
    for key, f in futs:
        nm = names.get(key) or key.replace("watch:", "관심 ")
        if not f.done():
            status.append({"key": key, "name": nm, "ok": False, "count": 0, "ms": int(deadline * 1000), "error": "응답 대기 중",
                           "pending": True})
            continue
        try:
            its, st = f.result()
        except Exception as e:  # noqa: BLE001
            status.append({"key": key, "name": nm, "ok": False, "count": 0, "ms": 0, "error": str(e)[:80] or "오류"})
            continue
        items += its
        status.append(st)
    return items, status


# ───────────────────────── 정규화 · 분류 · 중요도 ─────────────────────────
def _watch_patterns(watch: list[dict] | None) -> list[tuple[str, re.Pattern]]:
    pats = []
    for d in watch or []:
        tk = str(d.get("ticker") or "").strip()
        if not tk:
            continue
        alts = []
        base = _TICK_SUFFIX.sub("", tk)
        if base and not base.isdigit():
            if len(base) >= 2 and base.upper() not in _AMBIG:
                alts.append(r"(?<![A-Za-z0-9$])\$?" + re.escape(base.upper()) + r"(?![A-Za-z0-9])")
            else:
                alts.append(r"(\$" + re.escape(base.upper()) + r"\b|\(" + re.escape(base.upper()) + r"\))")
        nm = _NAME_SUFFIX.sub("", str(d.get("name") or "").strip())
        nm = _NAME_SUFFIX.sub("", nm)
        if len(nm) >= 3 or (T.is_korean(nm) and len(nm) >= 2):
            alts.append(r"(?i:" + (r"\b" if nm[0].isascii() else "") + re.escape(nm) + (r"\b" if nm[-1].isascii() else "") + ")")
        if alts:
            try:
                pats.append((tk, re.compile("|".join(alts))))
            except re.error:
                pass
    return pats


def _cats(text: str, primary: str) -> set[str]:
    c = {primary}
    for k, rx in _CAT_RX.items():
        if rx.search(text):
            c.add(k)
    return c


def _primary(text: str, default: str, lang: str) -> str:
    if lang == "ko" or default in ("watch", "crypto", "macro"):
        return default
    for k in ("crypto", "macro", "tech"):
        if _CAT_RX[k].search(text):
            return k
    return default


def score(it: dict, now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    text = f"{it.get('title', '')} {it.get('title_ko', '') if it.get('title_ko') != it.get('title') else ''}"
    s = sum(w for rx, w in _IMP if rx.search(text))
    m = [float(x) for x in _PCT.findall(it.get("title", ""))]
    if m and max(m) >= 5:
        s += 8 if max(m) < 10 else 14
    s = min(s, 60) + it.get("weight", 0)
    age = (now - it["time"]).total_seconds() / 3600 if it.get("time") else 6
    s += 25 if age < 0.5 else 18 if age < 1 else 12 if age < 3 else 5 if age < 8 else 0 if age < 24 else -15
    if it.get("tickers"):
        s += 20 if it.get("mention") else 5
    return int(max(0, min(100, s)))


_STOP = {"the", "a", "an", "of", "to", "in", "on", "for", "and", "as", "at", "is", "are", "with", "by", "after", "from", "its", "it",
         "this", "that", "be", "will", "says", "say", "said", "new", "over", "into", "amid", "us", "u.s"}


def _tokens(title: str) -> frozenset:
    t = re.sub(r"[^\w가-힣%]+", " ", title.lower())
    return frozenset(w for w in t.split() if w not in _STOP and len(w) > 1)


def dedupe(items: list[dict]) -> list[dict]:
    """비슷한 제목(토큰 자카드 ≥ 0.6 또는 같은 URL)을 하나로 합친다. 먼저 남은 것(중요도 높은 것)이 대표."""
    kept: list[dict] = []
    seen_url: dict[str, dict] = {}
    toks: list[frozenset] = []
    for it in sorted(items, key=lambda x: (-x.get("importance", 0), -(x["time"].timestamp() if x.get("time") else 0))):
        u = (it.get("url") or "").split("?")[0].rstrip("/")
        if u and u in seen_url:
            k = seen_url[u]
            k["tickers"] = sorted(set(k["tickers"]) | set(it["tickers"]))
            k["cats"] |= it["cats"]
            continue
        tk = _tokens(it["title"])
        dup = None
        if len(tk) >= 3:
            for k, kt in zip(kept, toks):
                if len(kt) >= 3:
                    inter = len(tk & kt)
                    if inter >= 3 and inter / len(tk | kt) >= 0.6:
                        dup = k
                        break
        if dup is not None:
            if it["source"] not in dup["also"] and it["source"] != dup["source"]:
                dup["also"].append(it["source"])
            dup["tickers"] = sorted(set(dup["tickers"]) | set(it["tickers"]))
            dup["mention"] = dup.get("mention") or it.get("mention")
            dup["cats"] |= it["cats"]
            if not dup.get("summary") and it.get("summary"):
                dup["summary"] = it["summary"]
            continue
        kept.append(it)
        toks.append(tk)
        if u:
            seen_url[u] = it
    return kept


def normalize(raw: list[dict], watch: list[dict] | None = None, max_age_hours: float = 48) -> list[dict]:
    now = datetime.now(timezone.utc)
    pats = _watch_patterns(watch)
    out = []
    for x in raw:
        try:
            title = x.get("title") or ""
            if not title:
                continue
            tm = x.get("time") or now
            if tm > now:
                tm = now
            if (now - tm).total_seconds() > max_age_hours * 3600:
                continue
            summary = x.get("summary") or ""
            if summary and (summary == title or summary.startswith(title[:60])) and len(summary) < len(title) + 20:
                summary = ""
            summary = _trim(summary, 200)
            text = f"{title} {summary}"
            prim = _primary(title, x.get("category") or "us", x.get("lang", "en"))
            cats = _cats(text, prim)
            tick = list(x.get("tickers") or [])
            mention = False                 # 제목에 관심종목 티커/이름이 실제로 나오는지 (야후 종목 뉴스는 느슨하게 묶여 있음)
            for tk, rx in pats:
                if rx.search(title):
                    mention = True
                    if tk not in tick:
                        tick.append(tk)
            if tick:
                cats.add("watch")
            url = x.get("url") or ""
            if not url.startswith(("http://", "https://")):
                url = ""
            ko_src = x.get("lang") == "ko" or T.is_korean(title)
            it = {"id": _uid(url, title), "time": tm, "source": x.get("source") or "", "source_key": x.get("source_key") or "",
                  "category": prim, "cats": cats, "title": title, "title_ko": title if ko_src else "",
                  "summary": summary, "summary_ko": summary if ko_src else "", "url": url, "tickers": tick,
                  "lang": "ko" if ko_src else "en", "weight": x.get("weight", 0), "also": [],
                  "mention": mention}
            it["importance"] = score(it, now)
            out.append(it)
        except Exception:
            continue
    out = dedupe(out)
    for it in out:
        it["importance"] = score(it, now)
    out.sort(key=lambda i: i["time"], reverse=True)
    _mark_breaking(out, now)
    return out


def _mark_breaking(items: list[dict], now: datetime):
    for it in items:
        age_h = (now - it["time"]).total_seconds() / 3600
        it["breaking"] = bool((it["importance"] >= 60 and age_h < 3) or
                              (re.search(r"\bbreaking\b|속보", it["title"], re.I) and age_h < 3))


def rescan_watch(items: list[dict], watch: list[dict] | None):
    """번역 후 한국어 제목에서도 관심종목 이름을 찾는다 (예: '엔비디아')."""
    pats = _watch_patterns(watch)
    if not pats:
        return
    now = datetime.now(timezone.utc)
    for it in items:
        ko_t = it.get("title_ko") or ""
        if not ko_t or ko_t == it["title"]:
            continue
        hit = [tk for tk, rx in pats if tk not in it["tickers"] and rx.search(ko_t)]
        if hit:
            it["tickers"] = it["tickers"] + hit
            it["mention"] = True
            it["cats"].add("watch")
            it["importance"] = score(it, now)


# ───────────────────────── 번역 ─────────────────────────
_TR_URL = "https://translate.googleapis.com/translate_a/single"


def _cache_get(text: str) -> str | None:
    key = text.strip()[:1000]
    if key in _tr:
        return _tr[key]
    try:
        T._load()
        return T._mem.get(key)
    except Exception:
        return None


def _cache_put(src: str, out: str):
    key = src.strip()[:1000]
    _tr[key] = out
    try:
        with T._lock:
            T._mem[key] = out
            T._dirty[0] += 1
    except Exception:
        pass


def _translate_chunk(lines: list[str]) -> list[str] | None:
    q = "\n".join(lines)
    if not T.google_ok():
        return []
    for attempt in range(2):
        try:
            r = requests.post(_TR_URL, params={"client": "gtx", "sl": "auto", "tl": "ko", "dt": "t"}, data={"q": q},
                              headers={"User-Agent": "Mozilla/5.0"}, timeout=8)
            if r.status_code == 429:                # 막힘 → 10분 쉼 (계속 두드리면 더 오래 막힌다)
                T.google_blocked()
                return []
            r.raise_for_status()
            out = "".join(seg[0] for seg in r.json()[0] if seg and seg[0])
            parts = [p.strip() for p in out.split("\n")]
            if len(parts) == len(lines):
                return parts
            return None
        except Exception:
            time.sleep(0.3)
    return None


def _batch_ko(texts: list[str], max_chars: int = 1800, workers: int = 6) -> dict[str, str]:
    """줄바꿈으로 묶어 한 번에 번역 (요청 수 ↓). 줄 수가 어긋나면 그 묶음만 한 줄씩 번역."""
    todo = [t for t in dict.fromkeys(_WS.sub(" ", t).strip() for t in texts if t) if t and _cache_get(t) is None]
    chunks, cur, n = [], [], 0
    for t in todo:
        if cur and n + len(t) + 1 > max_chars:
            chunks.append(cur)
            cur, n = [], 0
        cur.append(t)
        n += len(t) + 1
    if cur:
        chunks.append(cur)

    if todo and T.deepl_key():                   # 1순위 DeepL (한 번에 50문장)
        for s_, o in T.deepl_many(todo).items():
            _tr[s_] = o
        rest = [t for t in todo if _cache_get(t) is None]
        chunks = [rest[i:i + 25] for i in range(0, len(rest), 25)] if rest else []

    def run(ch):
        res = _translate_chunk(ch)
        if res == []:                            # 구글 막힘 — 이번엔 건너뜀
            return
        if res is None:
            if len(ch) > 4:                     # 줄 수가 어긋나면 반으로 나눠 다시
                h = len(ch) // 2
                run(ch[:h])
                run(ch[h:])
                return
            res = [T.ko(t) for t in ch]
        for s, o in zip(ch, res):
            if o and o != s:
                _cache_put(s, o)

    if chunks and T.google_ok():
        with ThreadPoolExecutor(max_workers=min(2, workers, len(chunks))) as ex:
            list(ex.map(run, chunks))
        try:
            T._save(force=True)
        except Exception:
            pass
    return {t: _cache_get(t) for t in todo}


_TR_POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix="newstr")
_tr_job: list = [None]


def translate_items(items: list[dict], limit: int = 60, deadline: float = 4.0) -> int:
    """중요·최신 순으로 limit 개까지 새로 번역. 이미 번역된(캐시) 항목은 모두 채운다. 새로 번역한 개수 반환."""
    if os.environ.get("BF_NO_SERVER_TR") == "1":   # 테스트용: 서버 번역 끄기(브라우저 번역 확인)
        return 0
    order = sorted(range(len(items)), key=lambda i: (not items[i].get("breaking"), -items[i]["time"].timestamp()))
    titles: list[str] = []
    sums: list[str] = []
    budget = limit
    for i in order:
        it = items[i]
        if it["lang"] == "ko":
            continue
        t = _WS.sub(" ", it["title"]).strip()
        s = _WS.sub(" ", it.get("summary") or "").strip()
        if _cache_get(t) is None and budget > 0:
            titles.append(t)
            if s:
                sums.append(s)
            budget -= 1
        elif s and _cache_get(s) is None and budget > 0:
            sums.append(s)
    need = titles + sums[:20]                    # 제목 먼저 (번역 한도는 제목에 우선 사용) · 요약은 중요·최신 20개까지
    if need:
        # 번역은 뒤에서 하고 최대 deadline 초만 기다린다 — 번역 서버가 느리거나 막혀도 화면이 멈추지 않게.
        # 못 끝난 번역은 원문으로 보이고, 다음 갱신(1분)에 캐시에서 채워진다.
        with _lock:
            job = _tr_job[0]
            if job is None or job.done():
                job = _tr_job[0] = _TR_POOL.submit(_batch_ko, need)
        wait([job], timeout=deadline)
    for it in items:
        if it["lang"] == "ko":
            continue
        t = _WS.sub(" ", it["title"]).strip()
        it["title_ko"] = _cache_get(t) or ""
        s = _WS.sub(" ", it.get("summary") or "").strip()
        it["summary_ko"] = (_cache_get(s) or "") if s else ""
    return len(need)


# ───────────────────────── 진입점 ─────────────────────────
def get_feed(watch: list[dict] | None = None, translate_limit: int = 60, max_age_hours: float = 48) -> dict:
    t0 = time.time()
    raw, status = fetch_all(watch)
    t1 = time.time()
    items = normalize(raw, watch, max_age_hours)
    t2 = time.time()
    n_tr = 0
    try:
        n_tr = translate_items(items, translate_limit)
        rescan_watch(items, watch)
        _mark_breaking(items, datetime.now(timezone.utc))
    except Exception:
        pass
    t3 = time.time()
    return {"items": items, "status": status, "fetched_at": datetime.now(timezone.utc),
            "timing": {"fetch": round(t1 - t0, 2), "normalize": round(t2 - t1, 2), "translate": round(t3 - t2, 2),
                       "translated": n_tr, "raw": len(raw)}}


def filter_items(items: list[dict], cat: str = "all", query: str = "", important_only: bool = False) -> list[dict]:
    q = (query or "").strip().lower()
    out = []
    for it in items:
        if cat and cat != "all" and cat not in it["cats"]:
            continue
        if important_only and not (it.get("breaking") or it["importance"] >= 45):
            continue
        if q:
            hay = " ".join([it["title"], it.get("title_ko") or "", it.get("summary") or "", it.get("summary_ko") or "",
                            it["source"], " ".join(it["tickers"])]).lower()
            if not all(w in hay for w in q.split()):
                continue
        out.append(it)
    return out


def top_stories(items: list[dict], n: int = 5, hours: float = 12) -> list[dict]:
    now = datetime.now(timezone.utc)
    pool = [i for i in items if (now - i["time"]).total_seconds() < hours * 3600] or items
    return sorted(pool, key=lambda i: (-i["importance"], -i["time"].timestamp()))[:n]


# ───────────────────────── 시장 지표 ─────────────────────────
MARKET = [("코스피", "^KS11", ""), ("S&P500", "^GSPC", ""), ("나스닥", "^IXIC", ""), ("원/달러", "KRW=X", "원"),
          ("美10년물", "^TNX", "%"), ("비트코인", "BTC-USD", "$"), ("VIX", "^VIX", "")]
_mk_cache: list = [0.0, []]


_mk_job: list = [None]


def market_strip(ttl: int = 60, deadline: float = 1.5) -> list[dict]:
    """시장 지표. deadline 안에 못 받으면 직전 값(없으면 빈 목록)을 돌려주고 뒤에서 계속 받는다."""
    if time.time() - _mk_cache[0] < ttl and _mk_cache[1]:
        return _mk_cache[1]
    with _lock:
        job = _mk_job[0]
        if job is None or job.done():
            job = _mk_job[0] = _POOL.submit(_market_compute)
    wait([job], timeout=deadline)
    return _mk_cache[1]


def _market_compute() -> list[dict]:
    from . import data as D

    def closes(tk) -> list[float]:
        try:
            df = D.history(tk, period="5d")
            c = [float(x) for x in df["close"].dropna()] if len(df) else []
        except Exception:
            c = []
        if c:
            return c
        try:   # yfinance 가 막혔을 때 — Yahoo 차트 API 직접
            r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{requests.utils.quote(D.yh(tk))}",
                             params={"range": "5d", "interval": "1d"}, headers={"User-Agent": "Mozilla/5.0"}, timeout=TIMEOUT)
            res = r.json()["chart"]["result"][0]
            c = [float(x) for x in res["indicators"]["quote"][0]["close"] if x is not None]
            px = res.get("meta", {}).get("regularMarketPrice")
            if c and px:
                c[-1] = float(px)
            return c
        except Exception:
            return []

    def naver_kr(tk):
        """코스피: 야후는 당일 봉이 하루 늦게 들어오는 경우가 있어(2026-12-11 확인) 네이버 지수 값을 먼저 쓴다."""
        idx = {"^KS11": "KOSPI", "^KQ11": "KOSDAQ"}.get(tk)
        if not idx:
            return None
        try:
            from . import korea as K
            r = D._get(f"{K.NAVER}/index/{idx}/basic")  # noqa: SLF001
            j = r.json() if r is not None else {}
            last = float(str(j["closePrice"]).replace(",", ""))
            return {"last": last, "chg_pct": float(str(j.get("fluctuationsRatio") or "nan").replace(",", ""))}
        except Exception:  # noqa: BLE001
            return None

    def one(row):
        label, tk, unit = row
        nv = naver_kr(tk)
        if nv:
            return {"label": label, "ticker": tk, "last": nv["last"], "chg_pct": nv["chg_pct"], "unit": unit}
        try:
            c = closes(tk)
            if len(c) < 1:
                return None
            last = c[-1]
            prev = c[-2] if len(c) >= 2 else None
            chg = (last / prev - 1) * 100 if prev else None
            return {"label": label, "ticker": tk, "last": last, "chg_pct": chg, "unit": unit}
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=len(MARKET)) as ex:
        res = [r for r in ex.map(one, MARKET) if r]
    if res:
        _mk_cache[0], _mk_cache[1] = time.time(), res
    return res

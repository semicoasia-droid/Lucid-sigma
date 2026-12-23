"""공모주 · 신규상장 — 한국 공모주 청약(모든 주간 증권사) · 미국 IPO · 코인 신규 상장(업비트).

출처
  한국 : 38커뮤니케이션 (공모청약일정 · 수요예측결과 · 신규상장 · 종목별 상세)
  미국 : Nasdaq IPO 캘린더 (api.nasdaq.com)
  코인 : 업비트 공지 '신규 거래지원' (빗썸은 자동 조회를 막아 둠)
한국 청약 판정(👍 추천 / 🤔 보통 / ⚠️ 주의)은 과거 공모주의 '기관 경쟁률 · 의무보유확약 → 상장 첫날 시초가 수익'
실제 기록으로 구간별 승률을 계산해 붙인다 (hist_stats).
"""
from __future__ import annotations

import html as _html
import os
import pickle
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests
import requests.adapters

KST = ZoneInfo("Asia/Seoul")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
B38 = "https://www.38.co.kr/html/fund/"
_cache: dict = {}
_locks: dict = {}
_locks_guard = threading.Lock()
_HIST_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".ipo_hist_cache.pkl")

# 증권사 이름 정리 (표기 흔들림 → 하나로)
BROKERS = ["미래에셋증권", "한국투자증권", "NH투자증권", "KB증권", "삼성증권", "신한투자증권", "키움증권", "대신증권",
           "하나증권", "메리츠증권", "유안타증권", "한화투자증권", "DB금융투자", "교보증권", "IBK투자증권", "신영증권",
           "하이투자증권", "현대차증권", "유진투자증권", "SK증권", "BNK투자증권", "LS증권", "상상인증권", "부국증권",
           "다올투자증권", "한양증권", "케이프투자증권", "토스증권", "카카오페이증권", "우리투자증권", "iM증권", "흥국증권", "DS투자증권"]
_ALIAS = {"하나금융투자": "하나증권", "신한금융투자": "신한투자증권", "이베스트투자증권": "LS증권", "하이투자증권": "iM증권",
          "DB투자증권": "DB금융투자", "NH농협증권": "NH투자증권", "KB투자증권": "KB증권"}


_failed: dict = {}                 # key → (실패한 시각, 오류) — 사이트가 답이 없을 때 화면을 열 때마다 20초씩 다시 기다리지 않게
FAIL_KEEP = 180


def _quiet(key: str, sec: int, fn) -> None:
    try:
        _ttl(key, sec, fn, _bg=True)
    except Exception:  # noqa: BLE001
        pass


def _ttl(key: str, sec: int, fn, _bg: bool = False):
    """프로세스 공용 캐시. 같은 것을 여러 사람(스레드)이 동시에 찾으면 한 번만 받고 나머지는 기다렸다 같이 쓴다."""
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < sec:
        return hit[1]
    with _locks_guard:
        lk = _locks.setdefault(key, threading.Lock())
    if hit and not _bg and datetime.fromtimestamp(hit[0], KST).date() == datetime.now(KST).date():     # 같은 날 받은 것이 있으면 그걸 바로 보여 주고 뒤에서 새로 받음
        if not lk.locked():
            threading.Thread(target=lambda: _quiet(key, sec, fn), daemon=True).start()
        return hit[1]
    with lk:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < sec:
            return hit[1]
        bad = _failed.get(key)
        if bad and time.time() - bad[0] < FAIL_KEEP:
            if hit:
                return hit[1]
            raise bad[1]
        try:
            val = fn()
            _failed.pop(key, None)
        except Exception as e:  # noqa: BLE001
            _failed[key] = (time.time(), e)
            if hit:
                return hit[1]
            raise
        _cache[key] = (time.time(), val)
        return val


def prefetch_all():
    """공모주 화면의 세 가지(한국 · 미국 · 코인)를 동시에 받아 둔다 (화면이 열리기 전 · 뒤에서)."""
    with ThreadPoolExecutor(max_workers=4) as ex:
        fs = [ex.submit(f) for f in (hist_stats, kr_schedule, us_calendar, coin_listings)]
        for f in fs:
            try:
                f.result()
            except Exception:  # noqa: BLE001
                pass


class _LegacyTLS(requests.adapters.HTTPAdapter):
    """38커뮤니케이션 서버는 오래된 암호 방식만 써서 최신 파이썬이 접속을 거부한다 → 이 사이트에만 완화."""
    def init_poolmanager(self, *a, **k):
        import ssl
        ctx = ssl.create_default_context()
        ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
        ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
        k["ssl_context"] = ctx
        return super().init_poolmanager(*a, **k)


_S38 = requests.Session()
_S38.mount("https://www.38.co.kr", _LegacyTLS())


def _get38(q: str) -> str:
    try:
        r = _S38.get(B38 + q, headers=UA, timeout=12)
    except requests.exceptions.SSLError:
        r = _S38.get(B38.replace("https://", "http://") + q, headers=UA, timeout=12)
    r.raise_for_status()
    return r.content.decode("euc-kr", "replace")


def _txt(cell: str) -> str:
    t = re.sub(r"<[^>]+>", " ", cell)
    return re.sub(r"\s+", " ", _html.unescape(t)).replace("\xa0", " ").strip()


def _rows(page: str, summary_hint: str | None = None) -> list[tuple[list[str], str]]:
    """본문 표(<thead> 다음 <tbody>)의 행 → (셀 텍스트 목록, 행 원본 html)."""
    s = page
    if summary_hint:
        i = s.find(summary_hint)
        s = s[i:] if i >= 0 else s
    i = s.find("<tbody>")
    j = s.find("</tbody>", i)
    if i < 0:
        return []
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", s[i:j], flags=re.S | re.I):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S | re.I)
        if len(cells) >= 5:
            out.append(([_txt(c) for c in cells], tr))
    return out


def _num(s: str) -> float | None:
    m = re.search(r"-?[\d,]+(?:\.\d+)?", s or "")
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def _d(s: str, year: int | None = None) -> date | None:
    m = re.search(r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})", s or "")
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"(\d{1,2})[./](\d{1,2})", s or "")
    if m and year:
        return date(year, int(m.group(1)), int(m.group(2)))
    return None


def norm_broker(b: str) -> str:
    b = re.sub(r"\(.*?\)|㈜|주식회사", "", b or "").strip()
    return _ALIAS.get(b, b)


def _no(tr: str) -> int | None:
    m = re.search(r"no=(\d+)", tr)
    return int(m.group(1)) if m else None


# ───────────────────────── 한국: 청약 일정 ─────────────────────────
def _kr_list() -> list[dict]:
    out = []
    for pg in (1, 2):
        for c, tr in _rows(_get38(f"index.htm?o=k&page={pg}"), 'summary="공모주 청약일정"'):
            if len(c) < 6:
                continue
            m = re.search(r"(\d{4})\.(\d{2})\.(\d{2})\s*~\s*(\d{2})\.(\d{2})", c[1])
            if not m:
                continue
            y = int(m.group(1))
            st_ = date(y, int(m.group(2)), int(m.group(3)))
            en = date(y + (1 if int(m.group(4)) < st_.month else 0), int(m.group(4)), int(m.group(5)))
            band = re.findall(r"[\d,]+", c[3])
            out.append({"no": _no(tr), "name": c[0].strip(), "start": st_, "end": en, "price": _num(c[2]),
                        "band": [float(x.replace(",", "")) for x in band[:2]] if band else [],
                        "comp": c[4].strip() or None,
                        "brokers": [norm_broker(b) for b in re.split(r"[,/]", c[5]) if b.strip()],
                        "spac": "스팩" in c[0]})
    return out


def _detail(no: int) -> dict:
    """종목 상세: 주간사별 배정 주식수·청약한도, 환불일, 상장일, 기관경쟁률, 확약, 증거금률, 시장."""
    s = _get38(f"?o=v&no={no}&l=&page=1")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S | re.I)
    t = _html.unescape(re.sub(r"<[^>]+>", "\n", t)).replace("\xa0", " ")
    lines = [x.strip() for x in t.split("\n") if x.strip()]
    txt = "\n".join(lines)

    labels = {"시장구분", "종목코드", "업종", "대표자", "환불일", "상장일", "납입일", "기관경쟁률", "의무보유확약", "청약경쟁률",
              "확정공모가", "신규상장", "신규상장일", "현재가", "구분", "수요예측결과", "IR일정"}

    def after(label: str, n: int = 1) -> str:
        for i, x in enumerate(lines):
            if x == label and i + n < len(lines):
                v = lines[i + n]
                return "" if v in labels else v
        return ""

    d: dict = {"market": after("시장구분"), "code": after("종목코드"), "industry": after("업종"),
               "refund": _d(after("환불일")), "listing": _d(after("상장일")), "inst_comp": after("기관경쟁률"),
               "lockup": after("의무보유확약"), "comp_detail": after("청약경쟁률")}
    if not re.search(r"\d", d["inst_comp"] or ""):
        d["inst_comp"], d["lockup"] = "", ""
    # 주간사 블록: '주간사' 다음 줄부터 '주요일정' 전까지 — "증권사" 줄 + "주식수: N 주 / 청약한도: A~B 주"
    br = []
    try:
        i = lines.index("주간사")
        j = lines.index("주요일정", i)
        cur = None
        for x in lines[i + 1:j]:
            m = re.search(r"주식수\s*:\s*([\d,]+)\s*주.*?청약한도\s*:\s*([\d,~\s]+)주", x)
            if m and cur:
                lim = [int(v.replace(",", "")) for v in re.findall(r"[\d,]+", m.group(2))]
                br.append({"name": cur, "shares": int(m.group(1).replace(",", "")), "limit": max(lim) if lim else None})
                cur = None
            elif not re.search(r"\d", x) or "증권" in x or "투자" in x:
                cur = norm_broker(x)
    except ValueError:
        pass
    d["broker_detail"] = br
    m = re.search(r"일반청약자\s*\n\s*([\d,]+)\s*주.*?청약증거금율\s*:\s*(\d+)%", txt, flags=re.S)
    d["retail_shares"] = int(m.group(1).replace(",", "")) if m else None
    d["margin_rate"] = int(m.group(2)) / 100 if m else 0.5
    return d


def kr_schedule() -> list[dict]:
    """지금·앞으로의 한국 공모주 (청약 마감 7일 전 것까지 · 상장 전이면 남김). 30분 캐시."""
    def load():
        rows = _kr_list()
        today = datetime.now(KST).date()
        rows = [r for r in rows if r["end"] >= today - timedelta(days=12)]
        with ThreadPoolExecutor(max_workers=7) as ex:
            fh = ex.submit(hist_stats)   # 과거 성적(판정용)도 상세와 동시에
            dets = list(ex.map(lambda r: _safe_detail(r["no"]), rows))
            hist = fh.result()
        out = []
        for r, d in zip(rows, dets):
            r.update(d or {})
            if r.get("listing") and r["listing"] < today - timedelta(days=1) and r["end"] < today:
                continue
            r["verdict"] = verdict(r, hist)
            px = r.get("price") or (max(r["band"]) if r.get("band") else None)
            r["min_qty"] = 10
            r["min_cash"] = px * 10 * (r.get("margin_rate") or 0.5) if px else None
            r["status"] = _status(r, today)
            out.append(r)
        out.sort(key=lambda r: (r["status"][0], r["start"]))
        return out
    return _ttl("kr_sched", 1800, load)


def _safe_detail(no):
    try:
        return _detail(no) if no else {}
    except Exception:  # noqa: BLE001
        return {}


def _status(r: dict, today: date) -> tuple[int, str]:
    """(정렬 순서, 상태 글)."""
    if r["start"] <= today <= r["end"]:
        return (0, "오늘 마감" if today == r["end"] else "청약 중")
    if today < r["start"]:
        dd = (r["start"] - today).days
        return (1, "내일 청약" if dd == 1 else f"D-{dd}")
    if r.get("listing") and today <= r["listing"]:
        return (2, "오늘 상장" if today == r["listing"] else f"상장 D-{(r['listing'] - today).days}")
    return (3, "청약 끝")


# ───────────────────────── 한국: 과거 기록 → 판정 ─────────────────────────
def _ratio(s: str) -> float | None:
    v = _num((s or "").split(":")[0])
    return v


def hist_rows(pages: int = 12) -> list[dict]:
    """과거 공모주: 기관경쟁률 · 확약(수요예측결과) + 시초가/공모가 · 첫날 종가(신규상장). 하루 캐시."""
    def load():
        def r1(pg):
            try:
                return [(c[0], _ratio(c[5]), _num(c[6]) if "%" in c[6] else None, _num(c[3])) for c, _ in _rows(_get38(f"index.htm?o=r1&page={pg}"))
                        if len(c) >= 8]
            except Exception:  # noqa: BLE001
                return []

        def nw(pg):
            try:
                return [(c[0], _d(c[1]), _num(c[4]), _num(c[6]), _num(c[8])) for c, _ in _rows(_get38(f"index.htm?o=nw&page={pg}"))
                        if len(c) >= 9]
            except Exception:  # noqa: BLE001
                return []
        with ThreadPoolExecutor(max_workers=8) as ex:
            a = [x for p in ex.map(r1, range(1, pages + 1)) for x in p]
            b = [x for p in ex.map(nw, range(1, pages + 1)) for x in p]
        inst = {n: (ic, lk) for n, ic, lk, _ in a}
        out = []
        for n, ld, ipo, op, close1 in b:
            if not ipo or not op or n not in inst:
                continue
            ic, lk = inst[n]
            out.append({"name": n, "listing": ld, "ipo": ipo, "open": op, "close1": close1, "inst": ic, "lockup": lk,
                        "ret_open": op / ipo - 1, "ret_close": (close1 / ipo - 1) if close1 else None, "spac": "스팩" in n})
        return out

    def load_disk():
        """과거 기록은 하루에 한 번만 바뀜 — 파일에 보관해 서버가 다시 켜져도 바로 쓴다 (13초 → 0초)."""
        try:
            if time.time() - os.path.getmtime(_HIST_FILE) < 86400:
                with open(_HIST_FILE, "rb") as f:
                    v = pickle.load(f)
                if isinstance(v, list) and v:
                    return v
        except Exception:  # noqa: BLE001
            pass
        v = load()
        if v:
            try:
                with open(_HIST_FILE + ".tmp", "wb") as f:
                    pickle.dump(v, f)
                os.replace(_HIST_FILE + ".tmp", _HIST_FILE)
            except Exception:  # noqa: BLE001
                pass
        return v
    return _ttl("kr_hist", 86400, load_disk)


BUCKETS = [("스팩", lambda h: h["spac"]),
           ("기관 1000:1 이상", lambda h: not h["spac"] and (h["inst"] or 0) >= 1000),
           ("기관 500~1000:1", lambda h: not h["spac"] and 500 <= (h["inst"] or 0) < 1000),
           ("기관 100~500:1", lambda h: not h["spac"] and 100 <= (h["inst"] or 0) < 500),
           ("기관 100:1 미만", lambda h: not h["spac"] and (h["inst"] or 0) < 100)]


def hist_stats() -> dict:
    """구간별 과거 성적: n · 시초가 기준 수익 확률 · 평균 수익 · 공모가 깨진 비율."""
    rows = hist_rows()
    out = {}
    for name, f in BUCKETS:
        xs = [h for h in rows if f(h)]
        if not xs:
            continue
        r = sorted(h["ret_open"] for h in xs)
        out[name] = {"n": len(xs), "win": sum(1 for v in r if v > 0) / len(r), "avg": sum(r) / len(r),
                     "median": r[len(r) // 2], "loss": sum(1 for v in r if v < 0) / len(r)}
    if rows:
        ds = [h["listing"] for h in rows if h["listing"]]
        out["_range"] = (min(ds), max(ds)) if ds else None
        out["_n"] = len(rows)
    return out


def bucket_of(r: dict) -> str | None:
    if r.get("spac"):
        return "스팩"
    ic = _ratio(r.get("inst_comp") or "")
    if ic is None:
        return None
    h = {"spac": False, "inst": ic}
    for name, f in BUCKETS[1:]:
        if f(h):
            return name
    return None


def verdict(r: dict, hist: dict | None = None) -> dict:
    """청약 판정. 기관 경쟁률이 아직 없으면(수요예측 전) '대기'."""
    hist = hist or {}
    b = bucket_of(r)
    if not b:
        return {"key": "wait", "label": "⏳ 수요예측 결과 대기", "why": "기관 경쟁률이 나오면(보통 청약 2~3일 전) 판정해 드려요."}
    s = hist.get(b)
    lk = _num(r.get("lockup") or "") if "%" in (r.get("lockup") or "") else None
    stat = f"과거 {b} 공모주 {s['n']}건: 첫날 시초가 기준 {s['win'] * 100:.0f}%가 공모가보다 높았고 평균 {s['avg'] * 100:+.0f}%" if s else ""
    good = s and s["win"] >= 0.8 and s["avg"] >= 0.3
    bad = s and (s["win"] < 0.6 or s["avg"] < 0.05)
    if good and (lk is None or lk >= 1 or b in ("기관 1000:1 이상", "스팩")):
        key, label = "good", "👍 청약 추천"
    elif bad:
        key, label = "bad", "⚠️ 주의"
    else:
        key, label = "soso", "🤔 보통"
    if b == "스팩":
        stat += " · 스팩은 합병에 실패해도 원금+이자를 돌려받아 손실 위험이 작아요"
        lk = None
    if lk is not None:
        stat += f" · 이번 의무보유확약 {lk:.1f}%" + (" (높을수록 좋아요)" if lk < 5 else " (높은 편 👍)")
    return {"key": key, "label": label, "why": stat, "bucket": b}


# ───────────────────────── 미국 IPO ─────────────────────────
def us_calendar() -> list[dict]:
    """Nasdaq IPO 캘린더: 이번 달 + 다음 달의 상장 예정(upcoming) · 가격 확정(priced). 1시간 캐시."""
    def load():
        now = datetime.now(KST)
        months = [now.strftime("%Y-%m"), (now.replace(day=1) + timedelta(days=32)).strftime("%Y-%m")]
        out, seen = [], set()
        for m in months:
            r = requests.get(f"https://api.nasdaq.com/api/ipo/calendar?date={m}", headers={**UA, "Accept": "application/json"}, timeout=12)
            js = (r.json() or {}).get("data") or {}
            up = ((js.get("upcoming") or {}).get("upcomingTable") or {}).get("rows") or []
            pr = (js.get("priced") or {}).get("rows") or []
            for x, kind in [(x, "upcoming") for x in up] + [(x, "priced") for x in pr]:
                key = x.get("dealID") or x.get("proposedTickerSymbol")
                if key in seen:
                    continue
                seen.add(key)
                dt = x.get("expectedPriceDate") or x.get("pricedDate")
                try:
                    d = datetime.strptime(dt, "%m/%d/%Y").date()
                except Exception:  # noqa: BLE001
                    d = None
                out.append({"ticker": x.get("proposedTickerSymbol"), "name": x.get("companyName"), "exchange": x.get("proposedExchange"),
                            "price": x.get("proposedSharePrice"), "shares": x.get("sharesOffered"),
                            "amount": x.get("dollarValueOfSharesOffered"), "date": d, "kind": kind,
                            "spac": bool(re.search(r"Acquisition|Capital Corp|SPAC|Merger", x.get("companyName") or "", re.I))})
        today = datetime.now(KST).date()
        out = [o for o in out if o["date"] and o["date"] >= today - timedelta(days=10)]
        out.sort(key=lambda o: (o["date"] < today, o["date"] if o["date"] >= today else date.max - (o["date"] - date.min)))
        return out
    return _ttl("us_ipo", 3600, load)


# ───────────────────────── 코인 신규 상장 (업비트) ─────────────────────────
def _upbit_notices() -> list[dict]:
    out = []
    for pg in (1, 2):
        r = requests.get(f"https://api-manager.upbit.com/api/v1/announcements?os=web&page={pg}&per_page=20&category=trade",
                         headers=UA, timeout=10)
        out += ((r.json() or {}).get("data") or {}).get("notices") or []
    return out


def _since_listing(sym: str) -> dict | None:
    """원화 마켓 일봉: 상장 첫날 시가 · 첫날 고가 · 지금 가격."""
    try:
        r = requests.get(f"https://api.upbit.com/v1/candles/days?market=KRW-{sym}&count=200", headers=UA, timeout=8)
        c = r.json()
        if not isinstance(c, list) or not c:
            return None
        first, last = c[-1], c[0]
        return {"open": first["opening_price"], "high1": first["high_price"], "now": last["trade_price"],
                "first_day": first["candle_date_time_kst"][:10], "days": len(c),
                "vs_open": last["trade_price"] / first["opening_price"] - 1, "vs_high1": last["trade_price"] / first["high_price"] - 1}
    except Exception:  # noqa: BLE001
        return None


def _derived_listings(days: int = 70) -> list[dict]:
    """공지 서버(api-manager)가 해외 서버를 막을 때: 시세 API 만으로 '최근 원화 마켓 신규 상장'을 찾는다.
    52주 최고·최저일이 모두 최근이면 후보 → 일봉 첫날이 최근인 것만 신규 상장으로 본다."""
    t = requests.get("https://api.upbit.com/v1/ticker/all?quote_currencies=KRW", headers=UA, timeout=8).json()
    names = {x["market"]: x.get("korean_name") for x in requests.get("https://api.upbit.com/v1/market/all", headers=UA, timeout=8).json()}
    cut = (datetime.now(KST).date() - timedelta(days=days)).isoformat()
    cands = [x["market"] for x in t if (x.get("highest_52_week_date") or "") >= cut and (x.get("lowest_52_week_date") or "") >= cut]
    with ThreadPoolExecutor(max_workers=4) as ex:
        perf = list(ex.map(lambda m: _since_listing(m.split("-")[1]), cands))
    out = []
    for m, v in zip(cands, perf):
        if not v or v["first_day"] < cut or v["days"] >= 200:
            continue
        sym = m.split("-")[1]
        out.append({"id": m, "title": f"{names.get(m) or sym}({sym}) 원화 마켓 상장", "symbols": [sym], "krw": True,
                    "time": datetime.fromisoformat(v["first_day"]).replace(hour=9, tzinfo=KST), "perf": {sym: v},
                    "url": f"https://upbit.com/exchange?code=CRIX.UPBIT.{m}", "derived": True})
    return sorted(out, key=lambda r: r["time"], reverse=True)


def _warnings_now() -> list[dict]:
    """지금 '거래 유의 종목'으로 지정돼 있는 원화 마켓 코인 (시세 API 의 market_event.warning)."""
    m = requests.get("https://api.upbit.com/v1/market/all?is_details=true", headers=UA, timeout=8).json()
    return [{"id": x["market"], "symbols": [x["market"].split("-")[1]], "title": f"{x.get('korean_name')} 거래 유의 종목",
             "time": None, "name": x.get("korean_name"), "url": f"https://upbit.com/exchange?code=CRIX.UPBIT.{x['market']}"}
            for x in m if x["market"].startswith("KRW-") and (x.get("market_event") or {}).get("warning")]


def coin_listings(n: int = 20) -> dict:
    """업비트 신규 상장 + 거래 유의 종목. 공지('신규 거래지원')를 먼저 쓰고, 공지 서버가 막히면 시세 API 로 찾는다.
    원화 마켓 상장분은 상장 후 성적까지. 10분 캐시."""
    def load():
        lst, src = [], "notice"
        try:
            for x in _upbit_notices():
                t = x.get("title") or ""
                if "신규 거래지원" not in t and "디지털 자산 추가" not in t:
                    continue
                try:
                    ts = datetime.fromisoformat(x.get("first_listed_at") or x.get("listed_at"))
                except Exception:  # noqa: BLE001
                    ts = None
                lst.append({"id": x.get("id"), "title": t, "symbols": re.findall(r"\(([A-Z0-9]{2,12})\)", t), "time": ts,
                            "krw": "KRW" in t, "url": f"https://upbit.com/service_center/notice?id={x.get('id')}"})
            lst = lst[:n]
            krw = [(i, s_) for i, r_ in enumerate(lst) if r_["krw"] for s_ in r_["symbols"][:4]]
            with ThreadPoolExecutor(max_workers=6) as ex:
                res = list(ex.map(lambda p: _since_listing(p[1]), krw))
            for (i, s_), v in zip(krw, res):
                if v:
                    lst[i].setdefault("perf", {})[s_] = v
        except Exception:  # noqa: BLE001
            lst, src = _derived_listings()[:n], "price"
        try:
            warn = _warnings_now()
        except Exception:  # noqa: BLE001
            warn = []
        perf = [v for r_ in lst for v in (r_.get("perf") or {}).values() if v["days"] >= 3]
        summ = None
        if perf:
            summ = {"n": len(perf), "up_open": sum(1 for v in perf if v["vs_open"] > 0) / len(perf),
                    "avg_open": sum(v["vs_open"] for v in perf) / len(perf),
                    "avg_high1": sum(v["vs_high1"] for v in perf) / len(perf)}
        return {"listings": lst, "warnings": warn, "summary": summ, "source": src}
    return _ttl("coin_list", 600, load)

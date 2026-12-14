"""🩺 앱 상태 점검 — 앱이 쓰는 바깥 데이터(시세 · 수급 · 공모주 · 뉴스 …)가 지금 제대로 들어오는지 하나씩 확인한다.

쓰는 곳
  - ⚙️ 설정 › 🩺 앱 상태 점검 : 지금 점검 + 결과 표
  - 앱 맨 위 안내 띠 : 중요한 데이터가 끊겼을 때만 "○○ 연결이 잠시 끊겼어요" (뒤에서 10분마다 점검)
  - GitHub Actions(keepalive.yml) : 30분마다 사이트를 깨워 두고 이 점검을 돌려, 2번 연속 실패하면
    '고장 알림'을 켜 둔 사람에게 휴대폰(ntfy)으로 알림 (고쳐지면 '복구' 알림). 상태는 시스템 사용자 "sys:health" 에 보관.

실행:  python -m bottomfinder.health            (점검 결과 출력)
       python -m bottomfinder.health --notify   (+ 바뀐 것만 휴대폰 알림)
       python -m bottomfinder.health --notify --site site_status.json   (사이트 열림 확인 결과 포함)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
SYS_USER, FIELD = "sys:health", "health_state"
FAILS_TO_ALERT = 2          # 몇 번 연속 실패하면 알릴지 (잠깐 끊긴 것은 알리지 않음)


def _j(url: str, timeout: float = 10, **kw):
    r = requests.get(url, headers=kw.pop("headers", UA), timeout=timeout, **kw)
    r.raise_for_status()
    return r.json()


# ── 점검 항목: (key, 이름, 이게 끊기면 안 되는 것, 중요도, 함수) — 함수는 (성공?, 짧은 설명) 을 돌려준다 ──
def _yahoo():
    import yfinance as yf
    h = yf.Ticker("^GSPC").history(period="5d")
    return len(h) >= 2, f"S&P500 최근 {len(h)}일"


def _naver_price():
    js = _j("https://m.stock.naver.com/api/stock/005930/basic")
    px = js.get("closePrice")
    return bool(px), f"삼성전자 {px}원"


def _naver_flow():
    js = _j("https://m.stock.naver.com/api/stock/005930/trend?pageSize=5&page=1")
    return isinstance(js, list) and len(js) > 0, f"투자자별 매매 {len(js) if isinstance(js, list) else 0}일"


def _upbit():
    js = _j("https://api.upbit.com/v1/ticker?markets=KRW-BTC")
    px = js[0].get("trade_price") if js else None
    return bool(px), f"비트코인 {px:,.0f}원" if px else "가격 없음"


def _ipo38():
    from . import ipo_data as I
    rows = I._kr_list()  # noqa: SLF001
    return len(rows) > 0, f"청약 일정 {len(rows)}건"


def _nasdaq():
    from . import ipo_data as I
    rows = I.us_calendar()
    return isinstance(rows, list), f"미국 IPO {len(rows)}건"


def _fred():
    from . import data as D
    s = D.fred("DGS10")
    ok = s is not None and len(s) > 0
    return ok, f"미국 10년 금리 {float(s.iloc[-1]):.2f}%" if ok else "자료 없음"


def _cnn():
    from . import data as D
    js = D.cnn_fear_greed()
    v = (js or {}).get("fear_and_greed", {}).get("score")
    return v is not None, f"공포·탐욕 {float(v):.0f}" if v is not None else "자료 없음"


def _news():
    from . import news_feed as NF
    srcs = list(NF.SOURCES)[:8]
    with ThreadPoolExecutor(max_workers=8) as ex:
        st = [x[1] for x in ex.map(NF._fetch_rss, srcs)]  # noqa: SLF001
    ok = sum(1 for s in st if s.get("ok"))
    return ok >= max(1, len(srcs) // 2), f"뉴스 출처 {ok}/{len(srcs)}곳 정상"


def _file_age(name: str, key: str, max_h: float, label: str):
    def f():
        p = ROOT / "data" / name
        js = json.loads(p.read_text(encoding="utf-8"))
        t = js.get(key)
        if not t:
            return False, "갱신 시각 없음"
        age = (datetime.now(KST) - datetime.fromisoformat(str(t)).astimezone(KST)).total_seconds() / 3600
        return age <= max_h, f"{label} {age:.0f}시간 전 갱신"
    return f


CHECKS = [
    ("yahoo", "야후 파이낸스", "미국·해외 시세 · 차트 · 종목 분석", "high", _yahoo),
    ("naver_price", "네이버 증권 시세", "한국 주식 시세 · 단타 · 시가총액", "high", _naver_price),
    ("naver_flow", "네이버 수급", "스마트머니 (외국인·기관 매매)", "mid", _naver_flow),
    ("upbit", "업비트", "코인 시세 · 신규 상장", "high", _upbit),
    ("ipo38", "38커뮤니케이션", "한국 공모주 청약 일정 · 알림", "mid", _ipo38),
    ("nasdaq", "나스닥 IPO", "미국 공모주 일정", "low", _nasdaq),
    ("fred", "미국 연준(FRED)", "매크로 · 금리 · 시장 환경", "mid", _fred),
    ("cnn", "CNN 공포·탐욕", "시장 심리 점수", "low", _cnn),
    ("news", "뉴스 출처", "실시간 뉴스 · 홈 뉴스", "mid", _news),
    ("dt_daily", "단타 성적표 자동 갱신", "단타 승률 기록 (매일 아침)", "low",
     _file_age("dt_backtest_long.json", "generated", 54, "단타 성적표")),
    ("sig_weekly", "신호 과거 성적 자동 갱신", "신호 과거 성적 (매주 일요일)", "low",
     _file_age("sig_backtest.json", "time", 24 * 9, "신호 과거 성적")),
]
NAME = {k: n for k, n, *_ in CHECKS}
IMPACT = {k: i for k, _, i, *_ in CHECKS}
LEVEL = {k: lv for k, _, _, lv, _ in CHECKS}


_streak: dict = {}   # 항목별 '연속 실패' 횟수 (이 서버 안에서) — 안내 띠는 2번 연속 실패부터


def _run_one(item) -> dict:
    key, name, impact, level, fn = item
    t0 = time.time()
    for attempt in range(2):   # 잠깐 끊긴 것(한 번 실패)은 3초 뒤 한 번 더 확인
        try:
            ok, detail = fn()
            err = ""
        except Exception as e:  # noqa: BLE001
            ok, detail, err = False, "", f"{type(e).__name__}: {str(e)[:120]}"
        if ok or attempt:
            break
        time.sleep(3)
    return {"key": key, "name": name, "impact": impact, "level": level, "ok": bool(ok), "detail": detail, "error": err,
            "ms": int((time.time() - t0) * 1000)}


def run_all(site: dict | None = None) -> dict:
    """모든 항목을 동시에 점검 (보통 5~15초). site = keepalive 의 사이트 열림 결과 (있으면 맨 앞에 추가)."""
    with ThreadPoolExecutor(max_workers=len(CHECKS)) as ex:
        rows = list(ex.map(_run_one, CHECKS))
    if site is not None:
        ok = bool(site.get("ok"))
        rows.insert(0, {"key": "site", "name": "사이트 열림", "impact": "앱 전체", "level": "high", "ok": ok,
                        "detail": site.get("detail") or "", "error": "" if ok else (site.get("error") or "열리지 않음"),
                        "ms": int(site.get("ms") or 0)})
        NAME["site"], IMPACT["site"] = "사이트 열림", "앱 전체"
    for r in rows:
        _streak[r["key"]] = 0 if r["ok"] else _streak.get(r["key"], 0) + 1
        r["streak"] = _streak[r["key"]]
    return {"time": datetime.now(KST).isoformat(timespec="seconds"), "rows": rows,
            "bad": [r["key"] for r in rows if not r["ok"]]}


def banner_text(res: dict | None) -> str | None:
    """앱 맨 위 안내 띠 — 중요(high·mid) 항목이 2번 연속(약 10분 이상) 끊겼을 때만. 잠깐 끊긴 것은 띄우지 않는다."""
    if not res:
        return None
    bad = [r for r in res.get("rows", []) if not r["ok"] and r["level"] in ("high", "mid") and r["key"] != "site"
           and r.get("streak", 2) >= 2]
    if not bad:
        return None
    names = " · ".join(r["name"] for r in bad[:3])
    hit = " · ".join(dict.fromkeys(r["impact"].split(" · ")[0] for r in bad[:3]))
    return f"⚠️ 지금 {names} 연결이 잠시 끊겼어요 — {hit} 화면이 비어 있거나 늦을 수 있어요. 보통 잠시 뒤 저절로 돌아와요."


# ── 알림 (GitHub Actions) ──
def _load_state() -> dict:
    from . import userstore as US
    try:
        v = US._read(SYS_USER, FIELD, {})  # noqa: SLF001
        return v if isinstance(v, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _save_state(v: dict):
    from . import userstore as US
    try:
        US._write(SYS_USER, FIELD, v)  # noqa: SLF001
    except Exception:  # noqa: BLE001
        pass


def recipients() -> list[dict]:
    """'고장 알림 받기'를 켜고 휴대폰 알림(카카오톡 · 예전 ntfy)을 연결한 사람들 + (있으면) 환경변수 NTFY_TOPIC."""
    from . import userstore as US
    out, seen = [], set()
    for u in US.all_users():
        s = u.get("settings") or {}
        if s.get("health_alerts") and (s.get("telegram_chat") or s.get("kakao_refresh") or s.get("ntfy_topic")):
            r = {k2: s[k2] for k2 in ("telegram_chat", "kakao_refresh", "ntfy_topic") if s.get(k2)}
            k = str(r.get("telegram_chat") or r.get("kakao_refresh") or r.get("ntfy_topic"))
            if k not in seen:
                seen.add(k)
                out.append(r)
    env = os.getenv("NTFY_TOPIC")
    if env and env not in seen:
        out.append({"ntfy_topic": env})
    return out


def notify(res: dict, log=print) -> list[str]:
    """연속 실패가 FAILS_TO_ALERT 번이 된 항목 → '고장' 알림, 알렸던 항목이 돌아오면 '복구' 알림."""
    from . import alerts as A
    state = _load_state()
    down, up = [], []
    for r in res["rows"]:
        s = state.get(r["key"]) or {"fails": 0, "alerted": False}
        if r["ok"]:
            if s.get("alerted"):
                up.append(r)
            s = {"fails": 0, "alerted": False}
        else:
            s["fails"] = int(s.get("fails", 0)) + 1
            s["last_error"] = r["error"] or r["detail"]
            if s["fails"] >= FAILS_TO_ALERT and not s.get("alerted"):
                down.append(r)
                s["alerted"] = True
        state[r["key"]] = s
    state["_last"] = res["time"]
    _save_state(state)
    msgs = []
    if down:
        msgs.append("🩺 <b>Lucid-sigma 고장 알림</b>\n" + "\n".join(
            f"❌ {r['name']} — {r['impact']} 영향\n   {(r['error'] or r['detail'])[:100]}" for r in down)
            + "\n\n대부분 상대 사이트 문제라 잠시 뒤 저절로 돌아와요. 오래가면 ⚙️ 설정 › 🩺 앱 상태 점검에서 확인하세요.")
    if up:
        msgs.append("🩺 <b>Lucid-sigma 복구</b>\n" + "\n".join(f"✅ {r['name']} 다시 정상" for r in up))
    sent = []
    if msgs:
        chats = recipients()
        log(f"알림 받을 사람 {len(chats)}명")
        for m in msgs:
            for c in chats:
                if A.push(c, m):
                    sent.append(A.push_label(c) + " " + str(len(sent) + 1))
    return sent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notify", action="store_true")
    ap.add_argument("--site", default=None, help="keepalive.py 가 만든 사이트 열림 결과 JSON")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    site = None
    if args.site:
        try:
            site = json.loads(Path(args.site).read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            site = {"ok": False, "error": f"결과 파일 없음 ({e})"}
    if args.notify:
        from . import watchlist as W
        W.configure_supabase(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
    res = run_all(site)
    for r in res["rows"]:
        print(f"{'✅' if r['ok'] else '❌'} {r['name']:<14} {r['ms']:>6}ms  {r['detail']} {r['error']}")
    if args.notify:
        sent = notify(res)
        print(f"알림 보냄: {len(sent)}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

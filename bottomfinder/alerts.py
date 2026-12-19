"""🔔 알림 규칙 엔진 — 내 PC(monitor.py) 와 서버(GitHub Actions: alerts_job.py) 가 같이 쓴다.

규칙 (userstore "alert_rules")
  {"id", "name", "tickers": ["*"] | ["NVDA", …]  ("*" = 관심종목 전체, "@pf" = 포트폴리오 전체),
   "logic": "AND"|"OR", "conds": [{"f": 항목, "op": 비교, "v": 값}], "cooldown_h": 24, "enabled": true}
항목(f)은 FIELDS 참고. 비교(op): <=, >=, cross_up, cross_down, is (참/거짓 항목)

기본 알림(규칙 없이 항상): 관심종목 가격 알림(매수 희망가/목표가), 포트폴리오 관리선(손절·추적손절·추세 이탈·목표가),
실적 발표 2일 전.
상태(중복 방지)와 기록은 사용자별 userstore "alert_state" / "alert_log" 에 저장.
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime

import numpy as np
import pandas as pd
import requests

from . import data as D
from . import technical as T
from . import userstore as US
from . import watchlist as W

# 항목: 키 → (이름, 종류)  종류 num=숫자 비교, bool=참/거짓, line=가격선 돌파
FIELDS: dict[str, tuple[str, str]] = {
    "price": ("현재가", "num"),
    "chg": ("등락률 %", "num"),
    "rsi": ("RSI(14)", "num"),
    "bottom": ("바닥 점수(차트)", "num"),
    "top": ("고점 점수(차트)", "num"),
    "vol_ratio": ("거래량 ÷ 20일 평균 (배)", "num"),
    "dd52": ("52주 고점 대비 %", "num"),
    "dist200": ("200일선 대비 %", "num"),
    "ema20": ("종가 vs EMA20", "line"),
    "ema50": ("종가 vs EMA50", "line"),
    "ema200": ("종가 vs EMA200", "line"),
    "bottom_signal": ("바닥 신호 발생", "bool"),
    "top_signal": ("고점 신호 발생", "bool"),
    "new_high": ("52주 신고가", "bool"),
    "new_low": ("52주 신저가", "bool"),
    "macd_cross_up": ("MACD 골든크로스", "bool"),
    "macd_cross_down": ("MACD 데드크로스", "bool"),
}
OPS = {"num": ["<=", ">="], "line": ["cross_up", "cross_down", "above", "below"], "bool": ["is"]}
OP_KO = {"<=": "이하", ">=": "이상", "cross_up": "위로 돌파", "cross_down": "아래로 이탈", "above": "위에 있음", "below": "아래에 있음", "is": "발생"}

PRESETS = [
    {"name": "RSI 30 이하 (과매도)", "logic": "AND", "conds": [{"f": "rsi", "op": "<=", "v": 30}]},
    {"name": "200일선 상향 돌파", "logic": "AND", "conds": [{"f": "ema200", "op": "cross_up", "v": None}]},
    {"name": "바닥 점수 70 이상", "logic": "AND", "conds": [{"f": "bottom", "op": ">=", "v": 70}]},
    {"name": "바닥 신호", "logic": "AND", "conds": [{"f": "bottom_signal", "op": "is", "v": None}]},
    {"name": "급등락 ±5%", "logic": "OR", "conds": [{"f": "chg", "op": ">=", "v": 5}, {"f": "chg", "op": "<=", "v": -5}]},
    {"name": "거래량 3배 + 상승", "logic": "AND", "conds": [{"f": "vol_ratio", "op": ">=", "v": 3}, {"f": "chg", "op": ">=", "v": 0}]},
    {"name": "52주 신고가", "logic": "AND", "conds": [{"f": "new_high", "op": "is", "v": None}]},
]


def _kst_now():
    from datetime import timedelta, timezone
    return datetime.now(timezone(timedelta(hours=9)))


def new_rule(name: str, tickers: list[str], conds: list[dict], logic: str = "AND", cooldown_h: float = 24) -> dict:
    return {"id": uuid.uuid4().hex[:10], "name": name, "tickers": tickers, "logic": logic, "conds": conds,
            "cooldown_h": cooldown_h, "enabled": True, "created": _kst_now().strftime("%Y-%m-%d %H:%M")}


def describe(rule: dict) -> str:
    parts = []
    for c in rule.get("conds", []):
        nm, kind = FIELDS.get(c["f"], (c["f"], "num"))
        if kind == "num":
            parts.append(f"{nm} {OP_KO.get(c['op'], c['op'])} {c['v']:g}" if c.get("v") is not None else nm)
        elif kind == "line":
            parts.append(f"{nm.replace('종가 vs ', '')} {OP_KO.get(c['op'], c['op'])}")
        else:
            parts.append(nm)
    return f" {'그리고' if rule.get('logic', 'AND') == 'AND' else '또는'} ".join(parts)


# ---------------------------------------------------------------------------
# 종목 상태 스냅샷 (일봉 기준 — 오늘 진행 중인 봉 포함)
# ---------------------------------------------------------------------------

def snapshot(ticker: str) -> dict | None:
    px = D.history(ticker, period="2y")
    if px.empty or len(px) < 60:
        return None
    c = px["close"]
    bf, tf = T.bottom_finder(px, use_htf=False), T.top_finder(px, use_htf=False)
    e20 = T.ema(c, 20)
    macd = T.ema(c, 12) - T.ema(c, 26)
    sig = T.ema(macd, 9)
    hi52, lo52 = px["high"].iloc[-253:-1].max(), px["low"].iloc[-253:-1].min()
    v20 = px["volume"].iloc[-21:-1].mean()
    s = {
        "ticker": ticker, "price": float(c.iloc[-1]), "prev": float(c.iloc[-2]), "chg": float(c.iloc[-1] / c.iloc[-2] - 1) * 100,
        "rsi": float(bf["rsi"].iloc[-1]), "bottom": float(bf["score_sm"].iloc[-1]) if pd.notna(bf["score_sm"].iloc[-1]) else None,
        "top": float(tf["top_score"].ewm(span=3).mean().iloc[-1]) if "top_score" in tf else None,
        "vol_ratio": float(px["volume"].iloc[-1] / v20) if v20 else None,
        "dd52": float(c.iloc[-1] / px["high"].iloc[-252:].max() - 1) * 100,
        "dist200": float(c.iloc[-1] / bf["ema200"].iloc[-1] - 1) * 100,
        "bottom_signal": bool(bf["signal"].iloc[-2:].any()), "top_signal": bool(tf["top_signal"].iloc[-2:].any()),
        "new_high": bool(px["high"].iloc[-1] > hi52), "new_low": bool(px["low"].iloc[-1] < lo52),
        "macd_cross_up": bool(macd.iloc[-1] > sig.iloc[-1] and macd.iloc[-2] <= sig.iloc[-2]),
        "macd_cross_down": bool(macd.iloc[-1] < sig.iloc[-1] and macd.iloc[-2] >= sig.iloc[-2]),
        "lines": {"ema20": (float(e20.iloc[-1]), float(e20.iloc[-2])), "ema50": (float(bf["ema50"].iloc[-1]), float(bf["ema50"].iloc[-2])),
                  "ema200": (float(bf["ema200"].iloc[-1]), float(bf["ema200"].iloc[-2]))},
        "date": str(px.index[-1].date()),
    }
    return s


def _cond(c: dict, s: dict) -> tuple[bool, str]:
    f, op, v = c["f"], c["op"], c.get("v")
    nm, kind = FIELDS.get(f, (f, "num"))
    if kind == "bool":
        return bool(s.get(f)), nm
    if kind == "line":
        ln = s["lines"].get(f)
        if not ln:
            return False, nm
        (now, before), p, pp = ln, s["price"], s["prev"]
        ok = {"cross_up": pp <= before and p > now, "cross_down": pp >= before and p < now, "above": p > now, "below": p < now}.get(op, False)
        return ok, f"{f.upper()}({now:,.2f}) {OP_KO[op]}"
    x = s.get(f)
    if x is None or v is None:
        return False, nm
    ok = x <= float(v) if op == "<=" else x >= float(v)
    return ok, f"{nm} {x:,.2f} ({OP_KO[op]} {float(v):g})"


def evaluate(rule: dict, s: dict) -> tuple[bool, str]:
    res = [_cond(c, s) for c in rule.get("conds", [])]
    if not res:
        return False, ""
    ok = all(r[0] for r in res) if rule.get("logic", "AND") == "AND" else any(r[0] for r in res)
    return ok, " · ".join(r[1] for r in res if r[0])


# ---------------------------------------------------------------------------
# ntfy — 토큰 없이 휴대폰 푸시 (ntfy 앱에서 '주제(topic)'를 구독하면 끝. 가입 · 봇 · 비밀값 필요 없음)
#   주제 이름이 곧 받는 주소라 아무도 못 맞히게 무작위로 만든다. 알림 내용은 ntfy.sh 공개 서버를 거쳐 간다.
# ---------------------------------------------------------------------------
NTFY = "https://ntfy.sh"


def new_ntfy_topic() -> str:
    import secrets
    return "lucid-" + secrets.token_urlsafe(12).replace("_", "x").replace("-", "y").lower()


def _plain(text: str) -> str:
    import html as _h
    import re
    return _h.unescape(re.sub(r"<[^>]+>", "", text or ""))


def ntfy_send(topic: str | None, text: str) -> tuple[bool, str]:
    """HTML(<b>, <a>) 메시지를 ntfy 알림으로. 첫 줄 = 제목, 기사 링크는 '열기' 버튼(최대 3개)."""
    import html as _h
    import re
    topic = (topic or "").strip()
    if not topic:
        return False, "알림 주소가 없어요."
    links = [(_h.unescape(u), _plain(t).strip()) for u, t in re.findall(r'<a href="([^"]+)">(.*?)</a>', text or "")]
    body = _plain(text).strip()
    title, _, rest = body.partition("\n")
    acts = [{"action": "view", "label": (f"{n}. " + t)[:28] if len(links) > 1 else "기사 열기", "url": u, "clear": False}
            for n, (u, t) in enumerate(links[:3], 1) if u.startswith(("http://", "https://"))]
    msg = (rest.strip() or title.strip())
    b = msg.encode("utf-8")
    if len(b) > 3900:                       # ntfy 는 4KB 가 넘으면 글 대신 파일로 보냄 → 바이트 기준으로 자름
        msg = b[:3880].decode("utf-8", "ignore").rsplit("\n", 1)[0] + "\n…"
    payload = {"topic": topic, "title": title.strip()[:200], "message": msg,
               "tags": ["chart_with_upwards_trend"], "priority": 4}
    if acts:
        payload["actions"] = acts
    try:
        r = requests.post(NTFY, json=payload, timeout=10)
        return (True, "") if r.ok else (False, f"ntfy 가 거절했어요 ({r.status_code})")
    except Exception as e:  # noqa: BLE001
        return False, f"ntfy 에 연결하지 못했어요 ({type(e).__name__})"


SITE = "https://lucid-sigma.streamlit.app"


def push(settings: dict | None, text: str) -> bool:
    """내 휴대폰으로 보낸다 — ntfy 앱 (카카오톡 알림은 2026-12-19 에 없앰). 연결이 없으면 False."""
    s = settings or {}
    return bool(s.get("ntfy_topic")) and ntfy_send(s["ntfy_topic"], text)[0]


def has_push(settings: dict | None) -> bool:
    return bool((settings or {}).get("ntfy_topic"))


def push_label(settings: dict | None) -> str:
    return "ntfy" if (settings or {}).get("ntfy_topic") else ""


# ---------------------------------------------------------------------------
# 사용자 1명 처리 (현재 사용자 = W.set_user 로 정해 둔 사람)
# ---------------------------------------------------------------------------

def _p(x) -> str:
    x = float(x)
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:,.2f}" if abs(x) >= 1 else f"{x:,.6f}"


def _ipo_alerts(settings: dict, fire) -> None:
    """한국 공모주: 청약 첫날 · 마감날 · 상장날 (내 증권사 기준, 고르지 않았으면 전부). 미국 IPO · 업비트 신규 상장은 켠 사람만."""
    from datetime import timedelta
    from . import ipo_data as I
    today = datetime.now(I.KST).date()
    if settings.get("ipo_alerts", True):
        mine = settings.get("ipo_brokers") or []
        only_good = settings.get("ipo_only_good", False)
        for r in I.kr_schedule():
            if mine and not any(b in mine for b in r["brokers"]):
                continue
            v = r["verdict"]
            if only_good and v["key"] != "good":
                continue
            brs = ", ".join([b for b in r["brokers"] if b in mine] or r["brokers"])
            px = (f"{r['price']:,.0f}원" if r.get("price") else
                  f"{r['band'][0]:,.0f}~{r['band'][-1]:,.0f}원" if r.get("band") else "-")
            base = (f"{v['label']} · 공모가 {px} · 기관 {r.get('inst_comp') or '발표 전'}\n증권사: {brs}"
                    + (f"\n최소 증거금(10주) {r['min_cash']:,.0f}원" if r.get("min_cash") else ""))
            if today == r["start"]:
                fire(f"ipo|start|{r['no']}", r["name"], "🎟️ 공모주 청약 시작",
                     f"오늘~{r['end']:%m/%d} 청약 (보통 10:00~16:00)\n{base}", 24 * 7)
            if today == r["end"] and r["end"] != r["start"]:
                fire(f"ipo|end|{r['no']}", r["name"], "⏰ 오늘 청약 마감", f"오늘 16:00 마감\n{base}", 24 * 7)
            if r.get("listing") and today == r["listing"]:
                fire(f"ipo|list|{r['no']}", r["name"], "🔔 오늘 상장",
                     f"오늘 09:00 상장 · 공모가 {px}\n과거 기록상 시초가에 판 경우가 첫날 종가까지 들고 있던 경우보다 대부분 나았어요", 24 * 7)
    if settings.get("us_ipo_alerts", False):
        for r in I.us_calendar():
            if r["date"] in (today, today + timedelta(days=1)) and not r["spac"]:
                fire(f"usipo|{r['ticker']}|{r['date']}", f"{r['name']} ({r['ticker']})", "🇺🇸 미국 IPO",
                     f"{r['date']:%m/%d} 상장 예정 · ${r.get('price') or '-'} · {r.get('amount') or ''}\n상장 첫날부터 해외주식 계좌로 매매 가능", 24 * 7)
    if settings.get("coin_listing_alerts", False):
        for r in I.coin_listings()["listings"]:
            if r.get("time") and (datetime.now(I.KST) - r["time"]).total_seconds() < 6 * 3600:
                fire(f"coinlist|{r['id']}", ", ".join(r["symbols"][:4]) or "업비트", "₿ 업비트 신규 상장",
                     f"{r['title']}\n⚠️ 최근 신규 상장 코인은 대부분 첫날 고점 아래로 떨어졌어요 — 추격 매수 조심\n{r['url']}", 24 * 7)


def run_for_current_user(user: dict | None = None, send: bool = True, log=print, price_alerts: bool = True,
                         live: dict | None = None, snap_fn=None, extras: bool = True) -> list[dict]:
    """현재 사용자의 관심종목·포트폴리오·규칙을 계산해 새 알림만 보낸다. 반환 = 이번에 울린 알림 목록.
    live = {티커: (현재가, 등락%)} 실시간 시세로 가격을 덮어씀 (realtime.py · 1분마다). snap_fn = 지표 계산(캐시) 함수.
    extras=False 면 실적 발표 · 공모주 확인은 건너뜀 (자주 돌 때)."""
    from . import portfolio as P
    user = user or {}
    watch = user.get("watchlist") if "watchlist" in user else W.load()
    tx = user.get("portfolio") if "portfolio" in user else US.get("portfolio", [])
    rules = [r for r in (user.get("alert_rules") if "alert_rules" in user else US.get("alert_rules", [])) or [] if r.get("enabled", True)]
    settings = user.get("settings") if "settings" in user else US.get("settings", {})
    settings = settings or {}
    hold = P.holdings(tx or [])
    hold = hold[hold["qty"] > 1e-12] if len(hold) else hold
    wl = [d["ticker"] for d in watch or []]
    pf = list(hold["ticker"]) if len(hold) else []
    tickers = list(dict.fromkeys(wl + pf + [t for r in rules for t in r.get("tickers", []) if t not in ("*", "@pf")]))
    try:   # 상태를 못 읽으면 이 사람은 이번에 건너뜀 (빈 상태로 돌면 모든 알림이 다시 나가고 진짜 상태도 덮어씀)
        state = US._read(W.current_user(), "alert_state", {}) or {}  # noqa: SLF001
    except Exception as e:  # noqa: BLE001
        log(f"  알림 상태를 읽지 못해 이번엔 건너뜀 ({type(e).__name__})")
        return []
    state0 = dict(state)
    try:
        logbook = US._read(W.current_user(), "alert_log", []) or []  # noqa: SLF001
        log_ok = True
    except Exception:  # noqa: BLE001
        logbook, log_ok = [], False
    now = time.time()
    fired: list[dict] = []
    from datetime import timedelta, timezone
    kst = timezone(timedelta(hours=9))

    def fire(key: str, ticker: str, kind: str, msg: str, cooldown_h: float, price=None) -> bool:
        if now - state.get(key, 0) < cooldown_h * 3600:
            return True
        ok = push(settings, f"<b>[{kind}] {ticker}</b>\n{msg}") if send else False
        # 못 보냈으면 '보냄'으로 적지 않음 → 10분 뒤 다시 시도 (예전엔 한 번 실패하면 12시간~7일 동안 조용했음)
        state[key] = now if ok or not send else now - cooldown_h * 3600 + 600
        ev = {"time": datetime.now(kst).strftime("%Y-%m-%d %H:%M"), "ticker": ticker, "kind": kind, "msg": msg,
              "price": price, "sent": ok}
        fired.append(ev)
        logbook.insert(0, ev)
        log(f"  🔔 [{kind}] {ticker} {msg} (휴대폰 {'O' if ok else '-'})")
        return ok or not send

    snaps: dict[str, dict] = {}
    for t in tickers:
        try:
            s = (snap_fn or snapshot)(t)
            if s and live and live.get(t) and live[t][0]:
                s = dict(s)
                s["price"] = float(live[t][0])
                if live[t][1] is not None:
                    s["chg"] = float(live[t][1])
            if s:
                snaps[t] = s
        except Exception as e:  # noqa: BLE001
            log(f"  {t}: 계산 실패 {e}")
    names = {d["ticker"]: d.get("name") or d["ticker"] for d in watch or []}
    if len(hold):
        names.update(dict(zip(hold["ticker"], hold["name"])))
    nm = lambda t: f"{names.get(t, t)} ({t})" if names.get(t, t) != t else t  # noqa: E731

    # 0) 차트 가격 알림 — 선(구간)을 지날 때마다
    from . import level_alerts as LA
    lv = [r for r in rules if r.get("kind") == "level"]
    rules = [r for r in rules if r.get("kind") != "level"]
    try:
        for e in LA.check({t: s["price"] for t, s in snaps.items()}, state, lv):
            if not fire(f"lvlx|{e['rule']['id']}", nm(e["ticker"]) if names.get(e["ticker"]) else f"{e['name']} ({e['ticker']})", "📍 가격 알림",
                        f"{e['msg']}\n현재가 {_p(e['price'])}", 0, e["price"]):
                state[f"lvl|{e['rule']['id']}"] = e.get("old")   # 못 보냈으면 선을 지나기 전 상태로 되돌려 다음에 다시 알림
    except Exception as e:  # noqa: BLE001
        log(f"  가격 알림 확인 실패 {e}")
    try:
        _steps(rules, wl, pf, snaps, watch, hold, settings, price_alerts, extras, fire, nm, P, log)
    finally:   # 중간에 오류가 나도 지금까지 보낸 알림은 '보냄'으로 저장 (안 그러면 1분마다 같은 알림이 다시 감)
        state = {k: v for k, v in state.items() if not isinstance(v, (int, float)) or now - v < 30 * 86400}
        if state != state0:
            US.put("alert_state", state)
        if fired and log_ok:
            US.put("alert_log", logbook[:300])
    return fired


def _steps(rules, wl, pf, snaps, watch, hold, settings, price_alerts, extras, fire, nm, P, log):
    """규칙 · 가격 알림 · 보유 관리선 · 실적 · 공모주 — 단계마다 따로 (한 단계 오류가 다른 단계를 막지 않게)."""
    # 1) 사용자 규칙
    for r in rules:
        targets = []
        for t in r.get("tickers", ["*"]):
            targets += wl if t == "*" else pf if t == "@pf" else [t]
        for t in dict.fromkeys(targets):
            s = snaps.get(t)
            if not s:
                continue
            ok, why = evaluate(r, s)
            if ok:
                fire(f"rule|{r['id']}|{t}", nm(t), f"규칙: {r['name']}", f"{why}\n현재가 {_p(s['price'])} ({s['chg']:+.2f}%)",
                     float(r.get("cooldown_h", 24)), s["price"])
    # 2) 관심종목 가격 알림
    for d in (watch or []) if price_alerts else []:
        s = snaps.get(d["ticker"])
        if not s:
            continue
        if d.get("alert_below") and s["price"] <= float(d["alert_below"]):
            fire(f"below|{d['ticker']}|{d['alert_below']}", nm(d["ticker"]), "가격 알림 ↓",
                 f"현재가 {_p(s['price'])} ≤ 매수 희망가 {_p(d['alert_below'])}", 12, s["price"])
        if d.get("alert_above") and s["price"] >= float(d["alert_above"]):
            fire(f"above|{d['ticker']}|{d['alert_above']}", nm(d["ticker"]), "가격 알림 ↑",
                 f"현재가 {_p(s['price'])} ≥ 목표가 {_p(d['alert_above'])}", 12, s["price"])
    # 3) 포트폴리오 관리선
    if settings.get("pf_alerts", True):
        for _, h in hold.iterrows() if len(hold) else []:
            s = snaps.get(h["ticker"])
            if not s:
                continue
            if not h["avg"] or float(h["avg"]) <= 0:   # 평단 0(무상 입고 등)은 관리선 계산 불가
                continue
            try:
                ln = P.manage_lines(h["ticker"], float(h["avg"]), h["first"], s["price"])
            except Exception as e:  # noqa: BLE001
                log(f"  {h['ticker']} 관리선 실패 {e}")
                continue
            if ln.get("color") in ("#FF1744", "#FF9100", "#FFD600"):
                fire(f"pf|{h['ticker']}|{ln['action'][:8]}", nm(h["ticker"]), "보유 종목 관리",
                     f"{ln['action']}\n현재가 {_p(s['price'])} · 평단 {_p(h['avg'])} ({(s['price'] / h['avg'] - 1) * 100:+.1f}%)"
                     f"\n손절 {_p(ln['stop'])} · 추세선 {_p(ln['ema200'])} · 목표 {_p(ln['target'])}", 24 * 3, s["price"])
    # 4) 실적 발표 2일 전 (관심종목 + 보유)
    if extras and settings.get("earn_alerts", True):
        try:
            from .views import financials as F
            for t in dict.fromkeys(wl + pf):
                if D.is_crypto(t):
                    continue
                ne = F.next_earnings(t)
                if ne and 0 <= ne.get("days", 99) <= 2:
                    fire(f"earn|{t}|{ne['date']}", nm(t), "실적 발표 임박", f"{ne['date']} 실적 발표 (D-{ne['days']})"
                         + (f" · 예상 EPS {ne['eps_est']:.2f}" if ne.get("eps_est") is not None else ""), 24 * 5)
        except Exception:
            pass
    # 5) 공모주 · 신규 상장
    if extras:
        try:
            _ipo_alerts(settings, fire)
        except Exception as e:  # noqa: BLE001
            log(f"  공모주 알림 실패 {e}")


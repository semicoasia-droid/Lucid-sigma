"""⚡ 실시간 알림 감시 — 사이트 서버(Streamlit Cloud) 안에서 1분마다 돈다.

GitHub 예약 작업(alerts_job.py)은 최소 5분 · 실제로는 30분~1시간 넘게 늦게 돌아 '실시간'이 안 된다.
사이트 서버는 keepalive 가 30분마다 깨워 두므로 거의 항상 켜져 있다 → 여기서 감시하면 1~2분 안에 알림이 간다.

  매 1분   : 휴대폰 알림(ntfy)을 연결한 사람마다 실시간 시세로 가격 알림 · 차트 가격선 · 보유 종목 관리선 · 알림 규칙 확인
             (지표 점수는 10분마다 다시 계산, 가격은 매번 새로)
  매 3분   : 속보 · 관심종목 뉴스 · 아침 브리핑 · 장 마감 요약 (briefing.py)
  매 10분  : 실적 발표 · 공모주 · 신규 상장 · 📅 며칠 보유 (한국 K1 신호 · 비트코인 200일선 — multiday.py)
감시가 도는 동안 시스템 사용자 "sys:rt" 의 rt_beat 에 시각을 남긴다 → alerts_job.py 는 이게 5분 안이면 건너뛴다(중복 방지).
서버가 잠들거나 재시작 중이면 박동이 끊기고, 그때는 GitHub 작업이 대신 보낸다.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone

from . import data as D
from . import errlog as EL

SYS = "sys:rt"
TICK, NEWS_EVERY, EXTRA_EVERY, SNAP_TTL = 60, 180, 600, 600
STALE = 900                       # 이 초보다 오래 박동이 없으면 '꺼짐' (실적·공모주까지 도는 바퀴가 5분을 넘을 수 있어 넉넉히)
_snap: dict = {}                  # 티커 → (시각, 지표 스냅샷)
_status: dict = {"started": None, "beat": None, "loops": 0, "sent": 0, "last_err": ""}
_lock = threading.Lock()
_started = [False]


def snap(ticker: str):
    from . import alerts as A
    hit = _snap.get(ticker)
    if hit and time.time() - hit[0] < SNAP_TTL:
        return hit[1]
    s = A.snapshot(ticker)
    _snap[ticker] = (time.time(), s)
    return s


def quotes(tickers: list[str]) -> dict:
    """{티커: (현재가, 등락%)} — 한국 네이버 · 코인 거래소 · 그 밖은 야후 1분봉 (한 번에)."""
    from concurrent.futures import ThreadPoolExecutor
    from . import crypto as CR
    from . import korea as K
    out: dict = {}

    def one(tk):
        try:
            if D.is_crypto(tk):
                q = CR.live_price(tk.split("-")[0])
                px = q.get("krw") if tk.upper().endswith("-KRW") else q.get("usd")   # 원화 코인은 원화 가격 (달러를 넣으면 가짜 손절 알림)
                return tk, (px, q.get("chg24h")) if px else None
            b = K.basic(K.code_of(tk))
            return tk, (K._n(b.get("closePrice")), K._n(b.get("fluctuationsRatio")))  # noqa: SLF001
        except Exception:  # noqa: BLE001
            return tk, None
    others = [t for t in tickers if D.is_crypto(t) or _is_kr(t)]
    yh = [t for t in tickers if t not in others]
    if others:
        with ThreadPoolExecutor(max_workers=8) as ex:
            out.update({k: v for k, v in ex.map(one, others) if v})
    if yh:
        try:
            import pandas as pd
            import yfinance as yf
            m1 = yf.download(yh, period="1d", interval="1m", group_by="ticker", progress=False, threads=True, auto_adjust=False)
            for t in yh:
                try:
                    c = (m1[t] if isinstance(m1.columns, pd.MultiIndex) else m1)["Close"].dropna()
                    if len(c):
                        s = snap(t)
                        # 일봉 마지막 줄이 오늘이면 그 전날 종가, 아직 어제까지면 마지막 종가가 '전일 종가'
                        prev = (s.get("prev") if s.get("date") == str(c.index[-1].date()) else s.get("price")) if s else None
                        out[t] = (float(c.iloc[-1]), (float(c.iloc[-1]) / prev - 1) * 100 if prev else None)
                except Exception:  # noqa: BLE001
                    pass
        except Exception as e:  # noqa: BLE001
            EL.note("실시간 감시 · 야후 1분봉", e)
    return out


def _is_kr(t: str) -> bool:
    from . import korea as K
    try:
        return K.is_korean(t)
    except Exception:  # noqa: BLE001
        return t.endswith((".KS", ".KQ"))


def _beat():
    from . import userstore as US
    now = time.time()
    _status["beat"] = now
    try:
        US._write(SYS, "rt_beat", now)  # noqa: SLF001
    except Exception:  # noqa: BLE001
        pass


def alive(max_age: float = STALE) -> bool:
    """실시간 감시가 (어느 서버에서든) 지금 돌고 있나 — alerts_job.py · 설정 화면용."""
    from . import userstore as US
    try:
        t = float(US._read(SYS, "rt_beat", 0) or 0)  # noqa: SLF001
    except Exception:  # noqa: BLE001
        t = _status.get("beat") or 0
    return time.time() - t < max_age


_H = {"at": 0.0, "v": None}


def health(max_age: float = 120) -> dict:
    """🩺 알림 감시가 마지막으로 돈 시각 (사이트 서버 실시간 감시 · GitHub 예약 작업 중 늦은 쪽).
    {"last": 시각, "age_h": 몇 시간 전, "ok": 4시간 안에 돌았나} — 4시간 넘게 아무것도 안 돌면 알림이 멈춘 것."""
    from . import userstore as US
    now = time.time()
    if _H["v"] is not None and now - _H["at"] < max_age:
        v = dict(_H["v"])
    else:
        def rd(k):
            try:
                return float(US._read(SYS, k, 0) or 0)  # noqa: SLF001
            except Exception:  # noqa: BLE001
                return 0.0
        v = {"rt": max(rd("rt_beat"), _status.get("beat") or 0), "job": rd("job_beat")}
        _H.update(at=now, v=dict(v))
    last = max(v["rt"], v["job"])
    v.update(last=last, age_h=(now - last) / 3600 if last else None, ok=bool(last) and now - last < 4 * 3600)
    return v


def status() -> dict:
    return dict(_status)


def once(news: bool, extras: bool, log=lambda *_: None) -> int:
    """한 바퀴: 휴대폰 알림을 연결한 모든 사용자. 보낸 알림 수."""
    from . import alerts as A
    from . import briefing as BR
    from . import userstore as US
    from . import watchlist as W
    users = [u for u in US.all_users(strict=True) if A.has_push(u.get("settings"))]
    if not users:
        return 0
    tick = set()
    for u in users:
        tick.update(d["ticker"] for d in u.get("watchlist") or [])
        tick.update(t for r in u.get("alert_rules") or [] if r.get("enabled", True) for t in r.get("tickers", []) if t not in ("*", "@pf"))
        tick.update(x.get("ticker") for x in u.get("portfolio") or [] if x.get("ticker"))
    live = quotes(sorted(t for t in tick if t))
    n = 0
    for u in users:
        email = u.get("email") or W.LOCAL
        W.set_user(None if email == W.LOCAL else email)
        if n and time.time() - (_status.get("beat") or 0) > 120:   # 사람이 많아 바퀴가 길면 중간에도 박동
            _beat()
        try:
            n += len(A.run_for_current_user(u, send=True, log=log, live=live, snap_fn=snap, extras=extras))
        except Exception as e:  # noqa: BLE001
            EL.note("실시간 감시 · 알림", e)
            _status["last_err"] = f"{datetime.now():%H:%M} 알림: {e}"[:200]
        if news:
            try:
                stt = US._read(W.current_user(), "news_state", {}) or {}  # noqa: SLF001
                n += BR.run_for_user(u.get("settings") or {}, u.get("watchlist") or [],
                                     lambda text, u=u: A.push(u.get("settings"), text), stt, log=log)
                US.put("news_state", stt)
            except Exception as e:  # noqa: BLE001
                EL.note("실시간 감시 · 소식", e)
                _status["last_err"] = f"{datetime.now():%H:%M} 소식: {e}"[:200]
        if extras:   # 📅 며칠 보유 (한국 K1 · 비트코인 200일선) — 10분마다
            try:
                from . import multiday as MD
                stt = US._read(W.current_user(), "md_state", {}) or {}  # noqa: SLF001
                n += MD.run_for_user(u.get("settings") or {}, lambda text, u=u: A.push(u.get("settings"), text), stt, log=log)
                US.put("md_state", stt)
            except Exception as e:  # noqa: BLE001
                EL.note("실시간 감시 · 며칠 보유", e)
                _status["last_err"] = f"{datetime.now():%H:%M} 며칠 보유: {e}"[:200]
    W.set_user(None)
    return n


def _loop():
    time.sleep(20)
    last_news = last_extra = 0.0
    while True:
        t0 = time.time()
        try:
            news, extras = t0 - last_news >= NEWS_EVERY, t0 - last_extra >= EXTRA_EVERY
            _status["sent"] += once(news, extras)
            _beat()   # 한 바퀴를 '실제로' 마친 뒤에만 박동 (저장소를 못 읽는데도 '정상'으로 보이지 않게)
            _status["loops"] += 1
            if news:
                last_news = t0
            if extras:
                last_extra = t0
        except Exception as e:  # noqa: BLE001
            EL.note("실시간 감시", e)
            _status["last_err"] = f"{datetime.now():%H:%M} {e}"[:200]
        time.sleep(max(5.0, TICK - (time.time() - t0)))


def start() -> bool:
    """서버(프로세스)당 1번. Supabase(사용자 저장소)가 있을 때만 의미가 있다."""
    with _lock:
        if _started[0]:
            return False
        _started[0] = True
    _status["started"] = datetime.now(timezone.utc).isoformat()
    threading.Thread(target=_loop, daemon=True, name="bf-realtime").start()
    return True

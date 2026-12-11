"""🧾 문제 기록 — 앱 안에서 조용히 넘어가던 오류(데이터를 못 받음 · 화면 오류 등)를 한곳에 모아 둔다.

전에는 오류가 나면 빈칸이나 '—' 만 보이고 원인이 어디에도 남지 않았다 (예: 한글 폴더 경로 때문에 시세가 몇 주째 안 받아지던 문제).
→ note() 로 기록하면 ⚙️ 설정 › 앱 상태 점검 › '최근 문제 기록' 에서 볼 수 있다.

- 서버 메모리에만 최근 300건 (서버가 다시 켜지면 비워짐 · 개인 데이터는 남기지 않음)
- 주소에 섞인 열쇠(apikey= · token= · 텔레그램 봇 토큰 등)는 *** 로 가려서 저장
- 같은 곳의 같은 오류가 1분 안에 또 나면 한 줄로 묶고 횟수만 늘린다 (도배 방지)
"""
from __future__ import annotations

import re
import threading
import time
from collections import Counter, deque

_BUF: deque = deque(maxlen=300)
_COUNT: Counter = Counter()
_LOCK = threading.Lock()
_SECRET = [
    (re.compile(r"(?i)\b(api[_-]?key|apikey|access[_-]?token|token|key|secret|password|appkey|appsecret|serviceKey|auth)=([^&\s'\"]+)"), r"\1=***"),
    (re.compile(r"bot\d{5,}:[\w-]{20,}"), "bot***"),
    (re.compile(r"(?i)(bearer\s+)[\w.\-]{12,}"), r"\1***"),
    (re.compile(r"eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{5,}"), "***jwt***"),
]


def clean(s: str) -> str:
    """열쇠·토큰을 가린다."""
    s = str(s)
    for rx, rep in _SECRET:
        s = rx.sub(rep, s)
    return s


def note(where: str, exc: BaseException | str | None = None, level: str = "warn"):
    """문제 하나 기록. where = 어디서 (예: '시세 · AAPL', '화면 · 단타'), exc = 오류나 설명."""
    try:
        if isinstance(exc, BaseException):
            kind, msg = type(exc).__name__, str(exc)
        else:
            kind, msg = "", str(exc or "")
        msg = clean(msg).replace("\n", " ")[:240]
        now = time.time()
        with _LOCK:
            _COUNT[where] += 1
            for e in list(_BUF)[-20:]:      # 같은 곳 · 같은 오류가 1분 안에 반복 → 묶기
                if e["where"] == where and e["msg"] == msg and now - e["t"] < 60:
                    e["n"] += 1
                    e["t"] = now
                    return
            _BUF.append({"t": now, "where": clean(where)[:80], "kind": kind, "msg": msg, "level": level, "n": 1})
    except Exception:  # noqa: BLE001 — 기록하다 앱이 멈추면 안 됨
        pass


def recent(n: int = 100) -> list[dict]:
    with _LOCK:
        return [dict(e) for e in list(_BUF)[-n:]][::-1]


def top(n: int = 8) -> list[tuple[str, int]]:
    with _LOCK:
        return _COUNT.most_common(n)


def clear():
    with _LOCK:
        _BUF.clear()
        _COUNT.clear()

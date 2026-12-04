"""⭐ 관심종목 — 사용자별 저장.

저장 위치
  - 내 PC(로그인 없음) : 프로젝트 폴더의 watchlist.json  (monitor.bat 도 이 파일을 감시)
  - 사이트 + Supabase   : Supabase user_data 표의 email="site" 1행  ← 서버 재시작에도 유지 (로그인 없음)
    Supabase 설정이 없으면 users/<이메일 해시>.json 파일 (서버 재시작 시 사라질 수 있음)
항목: {"ticker", "name", "added", "alert_below", "alert_above"}

현재 사용자는 화면이 그려질 때마다 set_user() 로 정한다. Streamlit 은 접속자마다 별도 스레드에서
화면을 그리므로 스레드별 값(threading.local)으로 보관해 사용자끼리 섞이지 않는다.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
LOCAL = "local"
_ctx = threading.local()
_lock = threading.Lock()
_cfg: dict = {}                      # {"url", "key"} — Supabase
_cache: dict[str, tuple[float, list]] = {}


def configure_supabase(url: str | None, key: str | None):
    if url and key:
        _cfg.update(url=url.rstrip("/"), key=key)


def set_user(user: str | None):
    _ctx.user = (user or LOCAL).strip().lower()


def current_user() -> str:
    return getattr(_ctx, "user", LOCAL)


def backend() -> str:
    u = current_user()
    return "file" if u == LOCAL else ("supabase" if _cfg else "userfile")


# ---------------------------------------------------------------------------
# 저장소
# ---------------------------------------------------------------------------

def _path(user: str) -> Path:
    if user == LOCAL:
        return ROOT / "watchlist.json"
    d = ROOT / "users"
    d.mkdir(exist_ok=True)
    return d / f"{hashlib.sha256(user.encode()).hexdigest()[:24]}.json"


def _headers() -> dict:
    k = _cfg["key"]
    h = {"apikey": k, "Content-Type": "application/json"}
    if not k.startswith("sb_"):          # 예전 방식(JWT) 키는 Authorization 헤더도 필요
        h["Authorization"] = f"Bearer {k}"
    return h


def _read(user: str) -> list[dict]:
    if user != LOCAL and _cfg:
        r = requests.get(f"{_cfg['url']}/rest/v1/user_data", params={"email": f"eq.{user}", "select": "watchlist"},
                         headers=_headers(), timeout=10)
        r.raise_for_status()
        rows = r.json()
        return rows[0]["watchlist"] if rows else []
    try:
        return json.loads(_path(user).read_text(encoding="utf-8"))
    except Exception:
        return []


def _write(user: str, items: list[dict]):
    if user != LOCAL and _cfg:
        r = requests.post(f"{_cfg['url']}/rest/v1/user_data",
                          headers={**_headers(), "Prefer": "resolution=merge-duplicates,return=minimal"},
                          json=[{"email": user, "watchlist": items, "updated_at": datetime.utcnow().isoformat() + "Z"}],
                          timeout=10)
        r.raise_for_status()
        return
    p = _path(user)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


# ---------------------------------------------------------------------------
# 공개 함수 (현재 사용자 기준)
# ---------------------------------------------------------------------------

def load() -> list[dict]:
    u = current_user()
    hit = _cache.get(u)
    if hit and time.time() - hit[0] < 15:
        return [dict(d) for d in hit[1]]
    try:
        items = [d for d in _read(u) if d.get("ticker")]
    except Exception:
        items = hit[1] if hit else []
    _cache[u] = (time.time(), items)
    return [dict(d) for d in items]


def save(items: list[dict]):
    u = current_user()
    with _lock:
        _write(u, items)
        _cache[u] = (time.time(), [dict(d) for d in items])


def tickers() -> list[str]:
    return [d["ticker"] for d in load()]


def has(ticker: str) -> bool:
    return ticker.upper() in {t.upper() for t in tickers()}


def add(ticker: str, name: str = ""):
    items = load()
    if not any(d["ticker"].upper() == ticker.upper() for d in items):
        items.append({"ticker": ticker, "name": name, "added": datetime.now().strftime("%Y-%m-%d %H:%M"),
                      "alert_below": None, "alert_above": None})
        save(items)


def remove(ticker: str):
    save([d for d in load() if d["ticker"].upper() != ticker.upper()])


def toggle(ticker: str, name: str = "") -> bool:
    """별 토글. 등록되면 True."""
    if has(ticker):
        remove(ticker)
        return False
    add(ticker, name)
    return True


def set_alerts(ticker: str, below: float | None, above: float | None):
    items = load()
    for d in items:
        if d["ticker"].upper() == ticker.upper():
            d["alert_below"], d["alert_above"] = below, above
    save(items)

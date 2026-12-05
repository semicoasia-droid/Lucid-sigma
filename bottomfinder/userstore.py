"""사용자별 데이터 저장소 (포트폴리오 · 알림 규칙 · 설정 · 차트 그림 · 조건검색 세트 · 최근 본 종목 …).

watchlist.py 와 같은 규칙을 따른다.
  - 내 PC(로그인 없음)  : 프로젝트 폴더의 <field>.json  (예: portfolio.json, alert_rules.json)
  - 사이트 + Supabase    : user_data 표의 같은 이름 jsonb 열 (email 별 1행)
  - 사이트, Supabase 없음 : users/<이메일 해시>_<field>.json

현재 사용자는 watchlist.set_user() 로 정한 값을 그대로 쓴다 (스레드별).

Supabase 열 추가 SQL (서버알림_설정방법.md 참고):
  alter table public.user_data add column if not exists portfolio jsonb not null default '[]'::jsonb;
  alter table public.user_data add column if not exists alert_rules jsonb not null default '[]'::jsonb;
  alter table public.user_data add column if not exists settings jsonb not null default '{}'::jsonb;
  alter table public.user_data add column if not exists extras jsonb not null default '{}'::jsonb;
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import watchlist as W

ROOT = Path(__file__).resolve().parent.parent
# Supabase 에 별도 열이 있는 필드. 그 밖의 필드는 extras(jsonb) 안에 키로 저장한다.
COLUMNS = {"watchlist", "portfolio", "alert_rules", "settings", "extras"}
_lock = threading.Lock()
_cache: dict[tuple[str, str], tuple[float, object]] = {}


def _path(user: str, field: str) -> Path:
    if user == W.LOCAL:
        return ROOT / f"{field}.json"
    d = ROOT / "users"
    d.mkdir(exist_ok=True)
    return d / f"{hashlib.sha256(user.encode()).hexdigest()[:24]}_{field}.json"


def _sb() -> dict:
    return W._cfg  # noqa: SLF001 — 같은 Supabase 설정을 공유


def _col(field: str) -> str:
    return field if field in COLUMNS else "extras"


def _read(user: str, field: str, default):
    if user != W.LOCAL and _sb():
        col = _col(field)
        r = requests.get(f"{_sb()['url']}/rest/v1/user_data", params={"email": f"eq.{user}", "select": col},
                         headers=W._headers(), timeout=10)  # noqa: SLF001
        r.raise_for_status()
        rows = r.json()
        if not rows or rows[0].get(col) is None:
            return default
        v = rows[0][col]
        return v.get(field, default) if col == "extras" else v
    try:
        return json.loads(_path(user, field).read_text(encoding="utf-8"))
    except Exception:
        return default


def _write(user: str, field: str, value):
    if user != W.LOCAL and _sb():
        col = _col(field)
        if col == "extras":
            ex = _read(user, "extras", {}) if field != "extras" else {}
            ex = ex if isinstance(ex, dict) else {}
            ex[field] = value
            value = ex
        r = requests.post(f"{_sb()['url']}/rest/v1/user_data",
                          headers={**W._headers(), "Prefer": "resolution=merge-duplicates,return=minimal"},  # noqa: SLF001
                          json=[{"email": user, col: value, "updated_at": datetime.now(timezone.utc).isoformat()}], timeout=10)
        r.raise_for_status()
        return
    p = _path(user, field)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    tmp.replace(p)


def get(field: str, default=None, max_age: float = 15):
    """현재 사용자의 field 값. 실패하면 마지막 값 또는 default."""
    u = W.current_user()
    hit = _cache.get((u, field))
    if hit and time.time() - hit[0] < max_age:
        return json.loads(json.dumps(hit[1]))
    try:
        v = _read(u, field, default)
    except Exception:
        v = hit[1] if hit else default
    _cache[(u, field)] = (time.time(), v)
    return json.loads(json.dumps(v, default=str))


def put(field: str, value) -> bool:
    u = W.current_user()
    try:
        with _lock:
            _write(u, field, value)
            _cache[(u, field)] = (time.time(), json.loads(json.dumps(value, default=str)))
        return True
    except Exception:
        return False


def setting(key: str, default=None):
    return (get("settings", {}) or {}).get(key, default)


def set_setting(key: str, value) -> bool:
    s = get("settings", {}) or {}
    s[key] = value
    return put("settings", s)


# ---------------------------------------------------------------------------
# 서버 알림(GitHub Actions)용 — 모든 사용자 읽기
# ---------------------------------------------------------------------------

def all_users() -> list[dict]:
    """[{email, watchlist, portfolio, alert_rules, settings}] — Supabase 가 있으면 전체 행, 없으면 내 PC 사용자 1명."""
    if _sb():
        try:
            r = requests.get(f"{_sb()['url']}/rest/v1/user_data",
                             params={"select": "email,watchlist,portfolio,alert_rules,settings"}, headers=W._headers(), timeout=20)  # noqa: SLF001
            r.raise_for_status()
            return r.json()
        except Exception:
            return []
    W.set_user(None)
    return [{"email": W.LOCAL, "watchlist": W.load(), "portfolio": get("portfolio", []), "alert_rules": get("alert_rules", []),
             "settings": get("settings", {})}]


def push_recent(ticker: str, name: str = "", n: int = 10):
    """최근 본 종목 (사용자별 10개)."""
    rec = [r for r in (get("recent", []) or []) if r.get("t") != ticker]
    rec.insert(0, {"t": ticker, "n": name})
    put("recent", rec[:n])


# ---------------------------------------------------------------------------
# 기기 연결 코드 — 로그인 없이 휴대폰·PC 가 같은 데이터를 쓰게 한다
#   코드(6자리) → 기기 ID(dev:...) 대응표를 시스템 사용자 "sys:links" 에 보관
# ---------------------------------------------------------------------------

LINK_USER = "sys:links"
_ALPH = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # 헷갈리는 글자(0·O·1·I) 제외


def link_code() -> str | None:
    """현재 기기의 연결 코드 (없으면 만든다). 내 PC(로그인 없는 로컬)나 임시 접속이면 None."""
    import secrets
    u = W.current_user()
    if not u.startswith("dev:") or u.startswith("dev:tmp-"):
        return None
    try:
        with _lock:
            codes = _read(LINK_USER, "codes", {}) or {}
            for c, v in codes.items():
                if v == u:
                    return c
            c = "".join(secrets.choice(_ALPH) for _ in range(6))
            while c in codes:
                c = "".join(secrets.choice(_ALPH) for _ in range(6))
            codes[c] = u
            _write(LINK_USER, "codes", codes)
            return c
    except Exception:
        return None


def resolve_code(code: str) -> str | None:
    """연결 코드 → 그 기기의 ID (dev:... 에서 dev: 를 뗀 값). 없으면 None."""
    code = "".join(ch for ch in (code or "").upper() if ch.isalnum())
    if len(code) != 6:
        return None
    try:
        u = (_read(LINK_USER, "codes", {}) or {}).get(code)
    except Exception:
        return None
    return u[4:] if u and u.startswith("dev:") else None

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
        if col == "extras" and field != "extras":   # extras 칸 전체를 읽을 때는 그대로 (예전엔 {} 가 나와 다른 값들이 지워졌음)
            return v.get(field, default) if isinstance(v, dict) else default
        return v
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
        _cache.pop((user, field), None)   # 다른 곳(알림 · 실시간 감시)에서 직접 쓴 값이 15초 동안 옛 값으로 보이지 않게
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
        _failed.discard((u, field))
    except Exception:
        if not hit:   # 처음 읽기부터 실패 → 빈 값을 '진짜 값'으로 기억하지 않음 (그걸 고쳐 저장하면 원래 값이 지워짐)
            _failed.add((u, field))
            return json.loads(json.dumps(default, default=str))
        v = hit[1]
    _cache[(u, field)] = (time.time(), v)
    return json.loads(json.dumps(v, default=str))


_failed: set = set()


def put(field: str, value) -> bool:
    u = W.current_user()
    if (u, field) in _failed:   # 마지막 읽기가 실패한 칸: 빈 값을 바탕으로 고친 내용일 수 있어 저장하지 않음 (다시 읽어 둠)
        try:
            v = _read(u, field, None)
            _failed.discard((u, field))
            if v is not None:
                _cache[(u, field)] = (time.time(), v)
                return False
        except Exception:
            return False
    try:
        with _lock:
            _write(u, field, value)
            _cache[(u, field)] = (time.time(), json.loads(json.dumps(value, default=str)))
        return True
    except Exception:
        return False


SOFT_SEC = 180
_soft_busy: set = set()


def get_soft(field: str, default=None):
    """보여 주기용 읽기: 3분 안에 읽은 값이 있으면 기다리지 않고 바로 쓰고, 15초가 지났으면 뒤에서 새로 읽어 둔다.
    (화면을 옮길 때마다 저장소 응답을 0.2~1초씩 기다리던 것을 없앰. 고쳐서 저장할 값은 get 을 쓸 것)"""
    u = W.current_user()
    hit = _cache.get((u, field))
    if not hit or time.time() - hit[0] >= SOFT_SEC or u == W.LOCAL:
        return get(field, default)
    if time.time() - hit[0] >= 15 and (u, field) not in _soft_busy:
        _soft_busy.add((u, field))

        def go():
            try:
                v = _read(u, field, default)
                if _cache.get((u, field)) is hit:       # 읽는 사이에 저장된 새 값을 옛 값으로 덮지 않음
                    _cache[(u, field)] = (time.time(), v)
            except Exception:  # noqa: BLE001
                pass
            finally:
                _soft_busy.discard((u, field))
        threading.Thread(target=go, daemon=True).start()
    return json.loads(json.dumps(hit[1], default=str))


def setting(key: str, default=None):
    return (get_soft("settings", {}) or {}).get(key, default)


def set_setting(key: str, value) -> bool:
    s = get("settings", {}, max_age=0) or {}            # 다른 기기에서 방금 바꾼 설정을 덮지 않게 최신 값 위에 고침
    s[key] = value
    return put("settings", s)


# ---------------------------------------------------------------------------
# 서버 알림(GitHub Actions)용 — 모든 사용자 읽기
# ---------------------------------------------------------------------------

def all_users(strict: bool = False) -> list[dict]:
    """[{email, watchlist, portfolio, alert_rules, settings}] — Supabase 가 있으면 전체 행, 없으면 내 PC 사용자 1명.
    strict=True 면 못 읽었을 때 빈 목록 대신 오류 (알림 감시가 '아무도 없음'을 '정상'으로 착각하지 않게)."""
    if _sb():
        try:
            r = requests.get(f"{_sb()['url']}/rest/v1/user_data",
                             params={"select": "email,watchlist,portfolio,alert_rules,settings"}, headers=W._headers(), timeout=20)  # noqa: SLF001
            r.raise_for_status()
            return r.json()
        except Exception:
            if strict:
                raise
            return []
    ids = _ids()
    if ids:                                             # 사이트 · Supabase 없음: 알림을 켠 기기들 (register 로 적어 둔 것)
        return [{"email": u, "watchlist": W._read(u), **{f: _read(u, f, d) for f, d in (("portfolio", []), ("alert_rules", []), ("settings", {}))}}   # noqa: SLF001
                for u in ids]
    W.set_user(None)
    return [{"email": W.LOCAL, "watchlist": W.load(), "portfolio": get("portfolio", []), "alert_rules": get("alert_rules", []),
             "settings": get("settings", {})}]


def _ids() -> list[str]:
    try:
        v = json.loads((ROOT / "users" / "_ids.json").read_text(encoding="utf-8"))
        return [u for u in v if isinstance(u, str) and u.startswith("dev:")]
    except Exception:  # noqa: BLE001
        return []


def register(on: bool):
    """서버 파일로 저장하는 사이트에서, 휴대폰 알림을 켠 기기를 적어 둔다 → 앱을 닫아도 서버가 알림을 보냄 (파일 이름은 되돌릴 수 없는 값이라 따로 필요)."""
    u = W.current_user()
    if _sb() or not u.startswith("dev:") or u.startswith("dev:tmp-"):
        return
    with _lock:
        ids = _ids()
        if (u in ids) == bool(on):
            return
        ids = [x for x in ids if x != u] + ([u] if on else [])
        p = ROOT / "users" / "_ids.json"
        p.parent.mkdir(exist_ok=True)
        t = p.with_suffix(".tmp")
        t.write_text(json.dumps(ids), encoding="utf-8")
        t.replace(p)


# ---------------------------------------------------------------------------
# 이 기기(브라우저)에 두는 복사본 — 서버 파일은 사이트 서버가 새로 만들어지면 사라지므로, 비어 있으면 되살린다
#   settings["_bk"] = 이 서버가 복사본을 이미 확인했다는 표시 (이 표시가 있으면 절대 되살리지 않음 → 지운 종목이 살아나지 않음)
# ---------------------------------------------------------------------------

def backup_dump() -> tuple[bool, str]:
    """(확인 표시가 있나, 복사본 글자)."""
    s = get("settings", {}) or {}
    d = {"watchlist": W.load(), "portfolio": get("portfolio", []) or [], "alert_rules": get("alert_rules", []) or [],
         "settings": {k: v for k, v in s.items() if k not in ("ls_sync", "_bk")}}
    return bool(s.get("_bk")), json.dumps(d, ensure_ascii=False, default=str) if any(d.values()) else ""


def backup_restore(text: str) -> int:
    """복사본에서 서버에 없는 것만 되살린다. 되살린 관심종목 수."""
    try:
        d = json.loads(text) if text else {}
        d = d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        d = {}
    u, n = W.current_user(), 0
    old = [x for x in d.get("watchlist") or [] if isinstance(x, dict) and x.get("ticker")]
    if old:
        cur = W._read_sure(u)  # noqa: SLF001
        have = {x["ticker"].upper() for x in cur}
        add = [x for x in old if x["ticker"].upper() not in have]
        if add:
            W._write(u, add + cur)  # noqa: SLF001
            W._cache.pop(u, None)  # noqa: SLF001
            n = len(add)
    for f in ("portfolio", "alert_rules"):
        if isinstance(d.get(f), list) and d[f] and not get(f, [], max_age=0):
            put(f, d[f])
    bs = d.get("settings") if isinstance(d.get("settings"), dict) else {}
    put("settings", {**bs, **(get("settings", {}, max_age=0) or {}), "_bk": 1})
    return n


def wipe_current() -> bool:
    """지금 기기(사용자)의 서버 데이터를 모두 지운다 — 관심종목·알림·설정·차트 설정·그림 전부. 내 PC(local)는 지우지 않음."""
    u = W.current_user()
    if not u.startswith("dev:"):
        return False
    try:
        with _lock:
            if _sb():
                r = requests.delete(f"{_sb()['url']}/rest/v1/user_data", params={"email": f"eq.{u}"}, headers=W._headers(), timeout=10)  # noqa: SLF001
                r.raise_for_status()
            ids = _ids()
            if u in ids:
                (ROOT / "users" / "_ids.json").write_text(json.dumps([x for x in ids if x != u]), encoding="utf-8")
            h = hashlib.sha256(u.encode()).hexdigest()[:24]
            for f in (ROOT / "users").glob(f"{h}*.json"):
                f.unlink(missing_ok=True)
            for k in [k for k in _cache if k[0] == u]:
                _cache.pop(k, None)
            W._cache.pop(u, None)  # noqa: SLF001
        return True
    except Exception:
        return False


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


LINK_TTL = 30 * 60   # 연결 코드 유효 시간 (초) — 한 번 쓰면 바로 사라진다


def _live_codes(codes: dict) -> dict:
    now = time.time()
    return {c: v for c, v in (codes or {}).items() if isinstance(v, dict) and v.get("exp", 0) > now}


def can_link() -> bool:
    u = W.current_user()
    return u.startswith("dev:") and not u.startswith("dev:tmp-")


def new_link_code() -> tuple[str, float] | None:
    """이 기기의 새 연결 코드(6자리, 30분 동안 한 번만 사용)를 만든다 → (코드, 만료 시각). 이전 코드는 지운다."""
    import secrets
    u = W.current_user()
    if not can_link():
        return None
    try:
        with _lock:
            codes = {c: v for c, v in _live_codes(_read(LINK_USER, "codes", {})).items() if v.get("u") != u}
            c = "".join(secrets.choice(_ALPH) for _ in range(6))
            while c in codes:
                c = "".join(secrets.choice(_ALPH) for _ in range(6))
            exp = time.time() + LINK_TTL
            codes[c] = {"u": u, "exp": exp}
            _write(LINK_USER, "codes", codes)
            return c, exp
    except Exception:
        return None


# 연결 코드 맞히기 방지: 한 기기에서 15분 안에 5번 틀리면 15분 잠금, 서버 전체로 10분 안에 30번 틀리면 10분 잠금
_FAILS: dict = {}            # 기기 → [틀린 시각, ...]
_FAILS_ALL: list = []
LOCK_DEV, LOCK_DEV_WIN, LOCK_ALL, LOCK_ALL_WIN = 5, 15 * 60, 30, 10 * 60


def link_locked() -> int:
    """연결 코드 입력이 잠겨 있으면 남은 초, 아니면 0."""
    now = time.time()
    u = W.current_user()
    mine = [t for t in _FAILS.get(u, []) if now - t < LOCK_DEV_WIN]
    _FAILS[u] = mine
    _FAILS_ALL[:] = [t for t in _FAILS_ALL if now - t < LOCK_ALL_WIN]
    left = 0
    if len(mine) >= LOCK_DEV:
        left = max(left, int(mine[-LOCK_DEV] + LOCK_DEV_WIN - now))
    if len(_FAILS_ALL) >= LOCK_ALL:
        left = max(left, int(_FAILS_ALL[-LOCK_ALL] + LOCK_ALL_WIN - now))
    return max(0, left)


def _fail():
    now = time.time()
    _FAILS.setdefault(W.current_user(), []).append(now)
    _FAILS_ALL.append(now)


def resolve_code(code: str) -> str | None:
    """연결 코드 → 그 기기의 ID (dev:... 에서 dev: 를 뗀 값). 쓰고 나면 코드는 사라진다. 없거나 만료면 None."""
    if link_locked():
        return None
    code = "".join(ch for ch in (code or "").upper() if ch.isalnum())
    if len(code) != 6:
        _fail()
        return None
    try:
        with _lock:
            codes = _live_codes(_read(LINK_USER, "codes", {}))
            v = codes.pop(code, None)
            _write(LINK_USER, "codes", codes)
    except Exception:
        return None
    u = (v or {}).get("u")
    if not u or not u.startswith("dev:") or u == W.current_user():
        if not v:
            _fail()
        return None
    return u[4:]

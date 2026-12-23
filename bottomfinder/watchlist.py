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
_lock = threading.RLock()
_cfg: dict = {}                      # {"url", "key"} — Supabase
_cache: dict[str, tuple[float, list]] = {}


def _now_kst() -> datetime:
    """지금 한국 시간 (서버가 UTC 여도 관심종목 '추가한 날'이 한국 날짜로 찍히게)."""
    from datetime import timedelta, timezone
    return datetime.now(timezone(timedelta(hours=9))).replace(tzinfo=None)


def configure_supabase(url: str | None, key: str | None):
    if url and key:
        _cfg.update(url=url.rstrip("/"), key=key)


def _session():
    """지금 화면을 그리는 Streamlit 접속(세션)의 session_state. 화면 밖(작업 스레드·서버 알림)이면 None."""
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        ctx = get_script_run_ctx(suppress_warning=True)
        return ctx.session_state if ctx else None
    except Exception:
        return None


def set_user(user: str | None):
    u = (user or LOCAL).strip().lower()
    _ctx.user = u
    ss = _session()
    if ss is not None:
        ss["_bf_user"] = u


def current_user() -> str:
    # 화면 일부만 다시 그리는 fragment(검색창·시가총액 표·실시간 갱신)는 새 스레드에서 돌아
    # 스레드별 값이 비어 있다 → 접속(세션)에 저장해 둔 사용자를 먼저 쓴다. 그렇지 않으면 서버 공용 파일에 섞인다.
    ss = _session()
    if ss is not None:
        try:
            u = ss["_bf_user"] if "_bf_user" in ss else None
        except Exception:
            u = None
        if u:
            return u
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

class Unavailable(Exception):
    """저장소에서 지금 목록을 읽지 못함 — 이때는 절대 덮어쓰지 않는다."""


def _read_sure(u: str) -> list[dict]:
    """저장된 목록을 확실히 읽는다(최대 3번 시도). 끝내 실패하면 Unavailable."""
    last = None
    for wait in (0, 0.5, 1.5):
        if wait:
            time.sleep(wait)
        try:
            v = _read(u)
            if not isinstance(v, list):
                raise ValueError("watchlist is not a list")
            return [d for d in v if isinstance(d, dict) and d.get("ticker")]
        except Exception as e:  # noqa: BLE001
            last = e
    raise Unavailable(str(last))


_soft_busy: set = set()


def load() -> list[dict]:
    u = current_user()
    hit = _cache.get(u)
    if hit and time.time() - hit[0] < 15:
        return [dict(d) for d in hit[1]]
    if hit and time.time() - hit[0] < 180 and u != LOCAL and _cfg:    # 3분 안이면 바로 보여 주고 뒤에서 새로 읽음 (고칠 때는 _mutate 가 늘 최신을 읽음)
        if u not in _soft_busy:
            _soft_busy.add(u)

            def go():
                try:
                    v = _read_sure(u)
                    with _lock:
                        if _cache.get(u) is hit:        # 그 사이 저장된 새 목록을 덮지 않음
                            _cache[u] = (time.time(), v)
                except Exception:  # noqa: BLE001
                    pass
                finally:
                    _soft_busy.discard(u)
            threading.Thread(target=go, daemon=True).start()
        return [dict(d) for d in hit[1]]
    try:
        items = _read_sure(u)
    except Unavailable:
        # 읽기 실패를 '빈 목록'으로 기억하지 않는다 (그 빈 목록 위에 저장하면 관심종목이 날아간다)
        return [dict(d) for d in hit[1]] if hit else []
    _cache[u] = (time.time(), items)
    return [dict(d) for d in items]


def _trash_put(removed: list[dict]):
    """빠진 종목을 '최근에 빠진 종목'에 보관 (최대 40개) — 실수·오류로 빠져도 되살릴 수 있게."""
    if not removed:
        return
    try:
        from . import userstore as U
        now = _now_kst().strftime("%Y-%m-%d %H:%M")
        tr = [d for d in (U.get("watchlist_trash", [], max_age=0) or []) if isinstance(d, dict) and d.get("ticker")]
        gone = {d["ticker"].upper() for d in removed}
        tr = [d for d in tr if d["ticker"].upper() not in gone]
        tr = [{**d, "removed": now} for d in removed] + tr
        U.put("watchlist_trash", tr[:40])
    except Exception:
        pass


def trash() -> list[dict]:
    """최근에 빠진 종목 중 지금 목록에 없는 것 (최근 순)."""
    try:
        from . import userstore as U
        have = {t.upper() for t in tickers()}
        return [d for d in (U.get_soft("watchlist_trash", []) or []) if isinstance(d, dict) and d.get("ticker")
                and d["ticker"].upper() not in have]
    except Exception:
        return []


def _mutate(fn) -> bool:
    """저장된 최신 목록을 다시 읽어 fn(목록) 으로 바꾼 뒤 저장. 읽기에 실패하면 저장하지 않고 False."""
    u = current_user()
    with _lock:
        try:
            cur = _read_sure(u)
        except Unavailable:
            try:
                import streamlit as st
                st.toast("⚠️ 관심종목 저장소에 잠시 연결이 안 돼요. 기존 목록을 지키려고 이번 변경은 저장하지 않았어요 — 잠시 뒤 다시 눌러 주세요.")
            except Exception:
                pass
            return False
        new = fn([dict(d) for d in cur])
        if new != cur:
            keep = {d["ticker"].upper() for d in new}
            try:
                _write(u, new)
            except Exception:  # noqa: BLE001  (저장 실패 → 화면이 깨지지 않게 알리고 그대로 둠)
                try:
                    import streamlit as st
                    st.toast("관심종목을 저장하지 못했어요 (저장소 연결 문제) — 잠시 뒤 다시 눌러 주세요.")
                except Exception:
                    pass
                return False
            _trash_put([d for d in cur if d["ticker"].upper() not in keep])   # 저장에 성공한 뒤에만 '최근 뺀 종목'으로
        _cache[u] = (time.time(), [dict(d) for d in new])
        return True


def save(items: list[dict]):
    """목록 통째로 저장 (예전 방식 — 가능하면 add/remove/update 를 쓴다)."""
    _mutate(lambda cur: [dict(d) for d in items])


def tickers() -> list[str]:
    return [d["ticker"] for d in load()]


def has(ticker: str) -> bool:
    return ticker.upper() in {t.upper() for t in tickers()}


def add(ticker: str, name: str = "") -> bool:
    def f(cur):
        if not any(d["ticker"].upper() == ticker.upper() for d in cur):
            cur.append({"ticker": ticker, "name": name, "added": _now_kst().strftime("%Y-%m-%d %H:%M"),
                        "alert_below": None, "alert_above": None})
        return cur
    return _mutate(f)


def remove(ticker: str) -> bool:
    return _mutate(lambda cur: [d for d in cur if d["ticker"].upper() != ticker.upper()])


def update(changes: dict[str, dict], delete: set[str] | None = None) -> bool:
    """{티커: {필드: 값}} 고치기 + delete 티커 빼기 — 저장된 최신 목록 기준 (다른 기기에서 추가한 종목은 그대로 둔다)."""
    dl = {t.upper() for t in (delete or set())}
    ch = {t.upper(): v for t, v in changes.items()}

    def f(cur):
        out = []
        for d in cur:
            k = d["ticker"].upper()
            if k in dl:
                continue
            out.append({**d, **ch.get(k, {})})
        return out
    return _mutate(f)


def want(star_value: str | None) -> bool | None:
    """화면 별 버튼이 보낸 값 '티커|1|시각'(켬) · '티커|0|시각'(끔) → True/False. 예전 형식 '티커|시각' 이면 None."""
    parts = str(star_value or "").split("|")
    return (parts[1] == "1") if len(parts) >= 3 and parts[1] in ("0", "1") else None


def toggle(ticker: str, name: str = "", want: bool | None = None) -> bool:
    """별 토글. 등록되면 True. want 를 주면 토글 대신 그 상태로 맞춘다 (화면과 저장이 어긋나도 화면대로)."""
    if want is None:
        want = not has(ticker)
    ok = add(ticker, name) if want else remove(ticker)
    return want if ok else (not want)


def set_alerts(ticker: str, below: float | None, above: float | None):
    update({ticker: {"alert_below": below, "alert_above": above}})

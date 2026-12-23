"""화면이 기다리지 않게 — '지난 결과를 바로 보여 주고, 새 결과는 뒤에서 받는' 캐시 (stale-while-revalidate).

get(key, fn, fresh, stale):
  - 저장된 결과가 fresh 초 이내 → 그대로
  - fresh 지났지만 stale 초 이내 → 지난 결과를 바로 돌려주고, 뒤에서 한 번만 새로 계산 (다음 화면에 반영)
  - 없거나 너무 오래됨 → 지금 계산 (처음 1번)
서버(프로세스) 전체가 함께 쓰므로, 한 사람이 받아 둔 결과를 다른 사람도 바로 본다.

warm(jobs, every): 서버가 켜져 있고 최근 5분 안에 누가 앱을 쓰고 있으면 every 초마다 jobs 를 미리 계산해 둔다.
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

_store: dict = {}                 # key → (시각, 값)
_busy: set = set()
_lock = threading.Lock()
_pool8 = ThreadPoolExecutor(max_workers=8, thread_name_prefix="swr")
_last_use = [time.time()]


def _empty(v) -> bool:
    return v is None or (hasattr(v, "__len__") and len(v) == 0)


MAX_KEYS, MAX_AGE = 600, 6 * 3600   # 오래 켜진 서버에서 메모리가 끝없이 늘지 않게


def _trim():
    """(잠금 안에서) 6시간 넘게 안 바뀐 결과를 지우고, 그래도 많으면 오래된 것부터 지운다."""
    if len(_store) < MAX_KEYS // 2:
        return
    now = time.time()
    for k in [k for k, (t, _) in _store.items() if now - t > MAX_AGE]:
        _store.pop(k, None)
    if len(_store) > MAX_KEYS:
        for k, _ in sorted(_store.items(), key=lambda kv: kv[1][0])[:len(_store) - MAX_KEYS]:
            _store.pop(k, None)


def _refresh(key, fn):
    try:
        v = fn()
        if not _empty(v):
            with _lock:
                _store[key] = (time.time(), v)
                _trim()
    except Exception:  # noqa: BLE001
        pass
    finally:
        with _lock:
            _busy.discard(key)


def get(key, fn, fresh: float, stale: float, block: bool = True):
    """block=False: 결과가 아직 없으면 기다리지 않고 None 을 돌려주고 뒤에서 계산 (다음 갱신 때 보임)."""
    _last_use[0] = time.time()
    hit = _store.get(key)
    age = time.time() - hit[0] if hit else None
    if hit and age < fresh:
        return hit[1]
    if (hit and age < stale) or not block:
        with _lock:
            go = key not in _busy
            if go:
                _busy.add(key)
        if go:
            _pool8.submit(_refresh, key, fn)
        return hit[1] if hit and age < stale else None
    v = fn()
    if not _empty(v):
        with _lock:
            _store[key] = (time.time(), v)
    return v


def age(key) -> float | None:
    hit = _store.get(key)
    return time.time() - hit[0] if hit else None


def touch():
    _last_use[0] = time.time()


_warm_started = [False]


def warm(jobs: dict, every: float = 60, idle_stop: float = 300, delay: float = 25, always=None):
    """jobs: {key: (fn, fresh, stale)}. 프로세스당 1번만 시작. delay 초 뒤에 첫 계산 (서버가 막 켜졌을 때 첫 화면을 먼저).
    always(key) 가 True 인 일은 아무도 안 쓰고 있어도 계속 돈다 (예: 장중 단타 추천 기록 — 자동매매용 데이터가 끊기지 않게)."""
    with _lock:
        if _warm_started[0]:
            return
        _warm_started[0] = True

    def loop():
        time.sleep(delay)
        while True:
            busy_now = time.time() - _last_use[0] < idle_stop
            for key, (fn, fresh, stale) in jobs.items():
                if not busy_now:
                    try:
                        if not (always and always(key)):
                            continue
                    except Exception:  # noqa: BLE001
                        continue
                hit = _store.get(key)
                if hit is None or time.time() - hit[0] >= fresh:
                    with _lock:
                        if key in _busy:
                            continue
                        _busy.add(key)
                    _refresh(key, fn)
            time.sleep(every)

    threading.Thread(target=loop, daemon=True, name="swr-warm").start()

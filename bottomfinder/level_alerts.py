"""📍 차트 가격 알림 — 차트에서 찍은 가격선(또는 구간)을 지날 때마다 알림.

규칙은 userstore "alert_rules" 안에 kind="level" 로 함께 저장한다 (서버 alerts_job · 내 PC monitor 가 같이 읽음).
  {"id", "kind": "level", "name", "tickers": [티커], "lo": 아래 가격, "hi": 위 가격 (한 줄이면 lo == hi), "enabled": true, "created"}
지난 상태(선 위/아래/구간 안)는 userstore "alert_state" 의 "lvl|{id}" 에 둔다 → 앱과 서버가 같은 돌파를 두 번 알리지 않는다.
"""
from __future__ import annotations

import time
import uuid

from . import userstore as US


def _all() -> list[dict]:
    return US.get("alert_rules", [], max_age=0) or []


def load() -> list[dict]:
    return [r for r in _all() if r.get("kind") == "level" and r.get("enabled", True)]


def for_ticker(t: str) -> list[dict]:
    return [{"id": r["id"], "lo": r["lo"], "hi": r["hi"]} for r in load() if t in r.get("tickers", [])]


def add(ticker: str, name: str, lo: float, hi: float, rid: str | None = None) -> dict:
    lo, hi = sorted((float(lo), float(hi)))
    r = {"id": rid or uuid.uuid4().hex[:10], "kind": "level", "name": name or ticker, "tickers": [ticker], "lo": lo, "hi": hi,
         "enabled": True, "created": time.strftime("%Y-%m-%d %H:%M")}
    rules = [x for x in _all() if x.get("id") != r["id"]] + [r]
    US.put("alert_rules", rules)
    return r


def delete(rid: str) -> None:
    US.put("alert_rules", [x for x in _all() if x.get("id") != rid])


def side(r: dict, price: float) -> str:
    """a = 위 · b = 아래 · i = 구간 안 (한 줄 알림은 a/b 만)"""
    if price > r["hi"]:
        return "a"
    if price < r["lo"] or r["lo"] == r["hi"]:
        return "b"
    return "i"


def _fmt(v: float) -> str:
    a = abs(v)
    d = 0 if a >= 1000 else 2 if a >= 1 else 4 if a >= 0.01 else 6
    return f"{v:,.{d}f}"


def describe(r: dict) -> str:
    return f"{_fmt(r['lo'])}" if r["lo"] == r["hi"] else f"{_fmt(r['lo'])} ~ {_fmt(r['hi'])} 구간"


def what(r: dict, old: str, new: str) -> str:
    if r["lo"] == r["hi"]:
        return f"{_fmt(r['lo'])} {'위로 돌파 ▲' if new == 'a' else '아래로 이탈 ▼'}"
    z = describe(r)
    if new == "i":
        return f"{z} 안으로 들어옴 ({'위에서 내려옴' if old == 'a' else '아래에서 올라옴'})"
    return f"{z} {'위로 돌파 ▲' if new == 'a' else '아래로 이탈 ▼'}"


def check(prices: dict[str, float], state: dict, rules: list[dict] | None = None) -> list[dict]:
    """prices = {티커: 현재가}. state(alert_state) 를 고친다. 처음 보는 규칙은 상태만 기록하고 알리지 않는다."""
    out = []
    for r in rules if rules is not None else load():
        t = (r.get("tickers") or [None])[0]
        p = prices.get(t)
        if p is None:
            continue
        k = f"lvl|{r['id']}"
        new, old = side(r, float(p)), state.get(k)
        state[k] = new
        if old and old != new:
            out.append({"rule": r, "ticker": t, "name": r.get("name") or t, "price": float(p), "msg": what(r, old, new), "old": old})
    return out

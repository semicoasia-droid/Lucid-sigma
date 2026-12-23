"""⭐ 관심종목 등수 — 과거에 '산 뒤 성적'이 평균보다 나았던 조건에 맞는 순서 (참고용, 매수 추천이 아님).

과거 확인 (2026-12-24, 미국 125 · 한국 153 종목, 2017-12 ~ 2026-11 일봉, 신호 다음 날 시가 매수 → 20거래일 뒤 종가, 지수 대비 평균 %p, 수수료 빼기 전):
                              미국 ~2023 / 2024~     한국 ~2023 / 2024~
  0 깊은 눌림 (edge.pull_ok)      +2.1 / +2.0            +3.8 / +3.3
  1 깊은 눌림, 마감 조건 대기      +1.4 / +0.8             (한국은 마감 조건 없음)
  2 52주 고점 −25% 이하 + 바닥 신호 +1.1 / +2.6            +2.6 / +2.2
  3 바닥 신호만                   +0.3 / +0.1            −0.7 / (표본 98개뿐)
  나머지 (아무 날)                +0.5 / +0.8            +1.2 / +1.2      ← 비교 기준
  '오늘 상승 흐름으로 바뀜'은 +0.5 / +0.5 · +0.6 / +0.5 로 평균과 다르지 않아 위로 올리지 않는다.
그래서 0·2 만 '살 조건 맞음'. 나머지의 순서는 '조건에 얼마나 가까운가'일 뿐, 과거에 순서대로 성적이 좋지는 않았다.
지금 상장된 종목으로 재현해 실제보다 조금 좋게 나왔을 수 있다. 코인 · 그 밖의 나라는 확인한 적이 없어 '살 조건 맞음'을 붙이지 않는다.
"""
from __future__ import annotations

OK = (0, 2)
CHIP = {0: ("✔ 깊은 눌림", "#00E676"), 1: ("눌림 · 마감 확인", "#FFD54F"), 2: ("✔ 바닥 신호", "#00E676"),
        3: ("바닥 신호 (약함)", "#FFD54F"), 4: ("아직 · 눌림 대기", "#B0B4C0"), 5: ("아직 아님", "#78909C")}


def _n(x):
    try:
        x = float(x)
        return x if x == x and abs(x) != float("inf") else None
    except (TypeError, ValueError):
        return None


def conditions(px, bf, bench, market: str) -> dict:
    """등수에 쓰는 값 (일봉 · bottom_finder 결과 · 지수 종가). bench 가 없으면 눌림 조건은 확인할 수 없어 꺼진다."""
    from . import technical as T
    c, h, lo = px["close"], px["high"], px["low"]
    if len(c) < 260:                                    # 상장 1년 미만 — 과거에 확인한 조건을 잴 수 없음
        return {"mk": market, "short": True}
    p, a = float(c.iloc[-1]), float(T.atr(px, 14).iloc[-1])
    e20, e50, e200 = T.ema(c, 20), T.ema(c, 50), T.ema(c, 200)
    rs6 = None
    if bench is not None and len(bench) > 130:
        b = bench.copy()
        b.index = [str(x)[:10] for x in b.index]
        b = b[~b.index.duplicated(keep="last")]
        day = [str(c.index[-1])[:10], str(c.index[-127])[:10]]
        v = [b[b.index <= d] for d in day]
        if len(v[0]) and len(v[1]):
            rs6 = _n(p / float(c.iloc[-127]) - float(v[0].iloc[-1]) / float(v[1].iloc[-1]))
    rng = float(h.iloc[-1] - lo.iloc[-1])
    # 깊은 눌림(20일선 − 2 ATR)이 되는 오늘 종가 — 그 가격이 되면 20일선도 조금 내려오는 것까지 계산
    k = 2 / 21
    pull = _n(float(e20.iloc[-2]) - 2 * a / (1 - k)) if a > 0 else None
    return {"mk": market, "price": p, "ema200": _n(e200.iloc[-1]), "ema50": _n(e50.iloc[-1]), "e50_up20": bool(e50.iloc[-1] > e50.iloc[-21]),
            "d20": _n((p - float(e20.iloc[-1])) / a) if a > 0 else None, "rs6": rs6,
            "ibs": (p - float(lo.iloc[-1])) / rng if rng > 0 else 0.5,
            "near": _n((p / float(h.iloc[-252:].max()) - 1) * 100),
            "pull_px": pull, "bsig": bool(bf["signal"].iloc[-5:].any()), "bs": _n(bf["score"].iloc[-1]) or 0.0}


def group(s: dict | None) -> int | None:
    from . import edge as EG
    b = (s or {}).get("buy") or {}
    if not b or b.get("short") or _n(b.get("d20")) is None or _n(b.get("ema200")) is None:
        return None
    mk = b.get("mk")
    known = mk in ("us", "kr")
    lead = b["price"] > b["ema200"] and b["ema50"] > b["ema200"] and b["e50_up20"] and (b.get("rs6") or 0) > 0.10
    if known and EG.pull_ok(mk, b, None):
        return 0
    if known and lead and b["d20"] <= -2.0:
        return 1
    if b.get("bsig"):
        return 2 if known and (b.get("near") or 0) <= -25 else 3
    return 4 if lead else 5


def pull_price(s: dict | None) -> float | None:
    """강하게 오르는 종목이 여기까지 내려오면 '깊은 눌림' — 그 가격이 200일선 아래면 상승 추세가 깨지는 것이라 없음."""
    b = (s or {}).get("buy") or {}
    p = _n(b.get("pull_px"))
    return p if group(s) == 4 and b.get("mk") in ("us", "kr") and p and p > (_n(b.get("ema200")) or 0) else None


def sort_key(s: dict, ticker: str = "") -> tuple:
    g, b = group(s), (s or {}).get("buy") or {}
    if g is None:
        return (9, 0.0, ticker)
    return (g, round(b["d20"], 2) if g in (0, 1, 4) else -round(b.get("bs") or 0, 1), ticker)   # 눌림은 깊은 순 · 바닥은 점수 높은 순


def rank(scores: dict[str, dict | None], tickers) -> dict[str, int | None]:
    """{티커: 등수(1부터) 또는 None}. 돌려주는 순서도 등수 순 (등수 없는 종목은 원래 순서로 맨 아래)."""
    ts = list(dict.fromkeys(tickers))
    ok = sorted((t for t in ts if group(scores.get(t)) is not None), key=lambda t: sort_key(scores[t], t))
    return {**{t: i for i, t in enumerate(ok, 1)}, **{t: None for t in ts if t not in ok}}


def chip(s: dict | None) -> tuple[str, str]:
    if ((s or {}).get("buy") or {}).get("short"):
        return "자료 부족", "#78909C"
    g = group(s)
    return CHIP[g] if g is not None else ("", "")

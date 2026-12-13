"""⏳ 타임머신 — 들어가기 전에 '오늘 남은 시간'을 1만 번 다시 돌려 본다.

방법 (몬테카를로 · 부트스트랩)
- 그 종목의 최근 약 60거래일 5분봉을 모은다 (한국·미국 Yahoo, 코인 바이낸스). 오늘은 빼고 '하루를 다 채운 날'만.
- 각 5분봉을 '직전 봉 종가 대비 시가·고가·저가·종가 비율' 로 바꿔 둔다.
- 한 번의 재현 = 진입가에서 출발해, 남은 5분 칸마다 과거 아무 날의 '같은 시각(±2칸)' 봉 하나를 뽑아 이어 붙인다.
  봉마다 손절을 먼저, 그다음 목표가를 본다 (한 봉에서 둘 다 닿으면 손절로 친다 — 보수적으로).
- 1만 번 반복 → 목표 먼저 / 손절 먼저 / 둘 다 안 닿고 보유 시간 끝 의 비율, 끝났을 때 가격 분포, 비용 뺀 평균 손익.
- 같은 씨앗(seed)이면 언제 돌려도 같은 숫자.

이건 예측이 아니라 '최근 60일이 오늘도 되풀이된다면' 의 확률이다. 실적 발표·뉴스·거래 정지는 60일 안에 없던 일을 만든다.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from . import daytrade_data as DT

N_DEFAULT = 10_000
SEED = 19
JITTER = 2            # 같은 시각 ±2칸(±10분)
BAR_MIN = 5


# ---------------------------------------------------------------------------
# 데이터 — 최근 약 60일 5분봉
# ---------------------------------------------------------------------------

@DT._keep(1800)  # noqa: SLF001
def history(ticker: str) -> dict:
    """{"df": 5분봉(현지 시각, tz 없음), "market", "tz", "source"} — 실패하면 {}."""
    info = DT.resolve(ticker)
    mk = info["market"]
    if mk == "crypto":
        sym = DT._BN_SYM(info["coin"])  # noqa: SLF001
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        start = now_ms - 45 * 86400 * 1000
        starts = [start + i * 1000 * BAR_MIN * 60000 for i in range(13)]      # 13 × 1000봉 ≈ 45일
        res, _ = DT.gather({i: (DT._bn_klines, sym, "5m", s, 1000) for i, s in enumerate(starts)}, 8)  # noqa: SLF001
        parts = [res[i] for i in sorted(res) if isinstance(res.get(i), pd.DataFrame) and len(res[i])]
        if not parts:
            return {}
        df = pd.concat(parts)
        df = df[~df.index.duplicated(keep="last")].sort_index()
        return {"df": df[["open", "high", "low", "close"]], "market": mk, "tz": "UTC", "source": "바이낸스 5분봉 최근 45일"}
    c = DT._yahoo_chart(info["ticker"], "5m", "60d", timeout=8)  # noqa: SLF001
    df = c.get("df")
    if not isinstance(df, pd.DataFrame) or df.empty:
        return {}
    df = df[["open", "high", "low", "close"]].dropna()
    if mk == "us":
        hm = df.index.hour * 100 + df.index.minute
        df = df[(hm >= 930) & (hm < 1600)]
    elif mk == "kr":
        hm = df.index.hour * 100 + df.index.minute
        df = df[(hm >= 900) & (hm < 1530)]
    return {"df": df, "market": mk, "tz": (c.get("meta") or {}).get("exchangeTimezoneName") or info.get("tz") or "UTC",
            "source": "Yahoo 5분봉 최근 60거래일"}


def _pool(df: pd.DataFrame, market: str, today) -> tuple[np.ndarray, list[int]] | None:
    """(날짜 수 D, 칸 수 S, 4) 비율 배열과 칸별 시각(분)."""
    df = df[df.index.date < today]
    if df.empty:
        return None
    mins = (df.index.hour * 60 + df.index.minute).to_numpy()
    days = pd.Index(df.index.date)
    if market == "crypto":
        slots = list(range(0, 1440, BAR_MIN))
    else:
        cnt = pd.Series(mins).value_counts()
        top = cnt.max()
        slots = sorted(int(m) for m in cnt.index if cnt[m] >= top * 0.8)
    pos = {m: i for i, m in enumerate(slots)}
    D_all = sorted(set(days))
    arr = np.full((len(D_all), len(slots), 4), np.nan)
    dpos = {d: i for i, d in enumerate(D_all)}
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    for j in range(len(df)):
        s = pos.get(int(mins[j]))
        if s is not None:
            arr[dpos[days[j]], s] = (o[j], h[j], l[j], c[j])
    # 직전 칸 종가 대비 비율 (그날 첫 칸은 자기 시가 기준 — 밤사이 갭은 빼고 본다)
    prev = np.empty_like(arr[:, :, 3])
    prev[:, 0] = arr[:, 0, 0]
    prev[:, 1:] = arr[:, :-1, 3]
    if market == "crypto":                      # 24시간 시장 — 자정 칸은 전날 마지막 종가에 잇는다
        prev[1:, 0] = np.where(np.isnan(arr[:-1, -1, 3]), arr[1:, 0, 0], arr[:-1, -1, 3])
    ratio = arr / prev[:, :, None]
    full = np.isfinite(ratio).all(axis=(1, 2)) if market != "crypto" else (np.isfinite(ratio).all(axis=2).mean(axis=1) >= 0.97)
    ratio = ratio[full]
    if market == "crypto":                      # 드문 빈칸은 '변화 없음'으로
        ratio = np.where(np.isfinite(ratio), ratio, 1.0)
    # 이상치(분할 · 오류) 방지
    ratio = np.clip(ratio, 0.5, 1.5)
    return ratio, slots


# ---------------------------------------------------------------------------
# 재현
# ---------------------------------------------------------------------------

def _now_local(market: str, tz: str) -> datetime:
    if market == "crypto":
        return datetime.now(timezone.utc).replace(tzinfo=None)
    return DT._now_tz(tz).replace(tzinfo=None)  # noqa: SLF001


def simulate(ratio: np.ndarray, slots: list[int], start_slot: int, n_steps: int, entry: float, stop: float,
             target: float | None, n: int = N_DEFAULT, seed: int = SEED, wrap: bool = False) -> dict:
    rng = np.random.default_rng(seed)
    D, S, _ = ratio.shape
    price = np.full(n, float(entry))
    state = np.zeros(n, dtype=np.int8)          # 0 진행 · 1 목표 · -1 손절
    exit_px = np.full(n, np.nan)
    hit_step = np.full(n, -1)
    for k in range(n_steps):
        base = start_slot + k
        s = (base + rng.integers(-JITTER, JITTER + 1, n))
        if wrap:
            s = s % S
        else:
            s = np.clip(s, 0, S - 1)
        d = rng.integers(0, D, n)
        r = ratio[d, s]                          # (n, 4)
        o, h, l, c = (price * r[:, i] for i in range(4))
        live = state == 0
        hit_s = live & (l <= stop)
        exit_px[hit_s] = np.minimum(o[hit_s], stop)  # 갭으로 손절가 밑에서 시작하면 시가 체결
        state[hit_s] = -1
        hit_step[hit_s] = k
        if target is not None:
            hit_t = live & ~hit_s & (h >= target)
            exit_px[hit_t] = np.maximum(o[hit_t], target)
            state[hit_t] = 1
            hit_step[hit_t] = k
        price = np.where(state == 0, c, price)
    open_ = state == 0
    exit_px[open_] = price[open_]
    return {"state": state, "exit": exit_px, "end": price, "step": hit_step}


def run(p: dict, n: int = N_DEFAULT, seed: int = SEED) -> dict:
    """추천(plan) 하나를 1만 번 재현. p: ticker, market, entry, stop, t1(없으면 매도 신호형), hold(분)."""
    tk, mk = p["ticker"], p["market"]
    entry, stop = float(p["entry"]), float(p["stop"])
    target = float(p["t1"]) if p.get("t1") else None
    if not (stop < entry) or (target is not None and target <= entry):
        return {"err": "롱(매수) 계획만 재현할 수 있어요."}
    h = history(tk)
    if not h:
        return {"err": "과거 5분봉을 받지 못했어요. 잠시 뒤 다시 눌러 주세요."}
    now = _now_local(mk, h["tz"])
    pool = _pool(h["df"], mk, now.date())
    if pool is None or len(pool[0]) < 15:
        return {"err": "하루를 다 채운 과거 거래일이 15일보다 적어 재현하지 않았어요."}
    ratio, slots = pool
    cur_min = now.hour * 60 + now.minute
    nxt = [i for i, m in enumerate(slots) if m >= cur_min]
    if mk == "crypto":
        start_slot, note = (cur_min // BAR_MIN) % len(slots), ""
    elif nxt and cur_min >= slots[0] and DT.session_of(mk) == "reg":
        start_slot, note = nxt[0], ""
    else:
        start_slot, note = 0, "지금은 장이 열려 있지 않아 '다음 장 시작에 이 가격으로 산다면' 으로 재현했어요."
    hold = int(p.get("hold") or DT.exit_rule(mk)["hold"])
    steps = max(1, hold // BAR_MIN)
    if mk != "crypto":
        steps = min(steps, len(slots) - start_slot)
    if steps < 1:
        return {"err": "오늘 장이 거의 끝나 재현할 시간이 남지 않았어요."}
    sim = simulate(ratio, slots, start_slot, steps, entry, stop, target, n, seed, wrap=mk == "crypto")
    from . import costs as CO
    cost = CO.pct(mk)
    ret = (sim["exit"] / entry - 1) * 100 - cost
    risk = entry - stop
    st_ = sim["state"]
    p_t, p_s = float((st_ == 1).mean()), float((st_ == -1).mean())
    p_n = 1 - p_t - p_s
    green = float(((st_ == 1) | ((st_ == 0) & (sim["end"] > entry))).mean())
    end_m = sim["end"][st_ == 0] if (st_ == 0).any() else sim["exit"]
    R = (target - entry) / risk if target else None
    end_min = slots[start_slot + steps - 1] + BAR_MIN if mk != "crypto" else None
    out = {"n": n, "seed": seed, "days": int(len(ratio)), "steps": steps, "minutes": steps * BAR_MIN, "start_min": slots[start_slot],
           "end_min": end_min, "p_target": p_t, "p_stop": p_s, "p_open": p_n, "green": green, "R": R,
           "avg_ret": float(ret.mean()), "win": float((ret > 0).mean()), "cost": cost,
           "q05": float(np.percentile(sim["exit"], 5)), "q50": float(np.percentile(sim["exit"], 50)), "q95": float(np.percentile(sim["exit"], 95)),
           "source": h["source"], "note": note, "entry": entry, "stop": stop, "target": target,
           "hist": np.histogram(ret, bins=24)}
    out["verdict"], out["tone"] = verdict(out)
    out["drift"], out["regime"] = regime(h["df"], mk)
    return out


def regime(df, mk: str) -> tuple[float | None, str]:
    """재현에 쓴 기간이 한쪽으로 크게 움직였는지 — 1만 번 재현은 그 기간의 성격을 그대로 닮는다.
    (상승장 60일로 재현하면 목표가 쉽게 닿고, 하락장이면 손절이 쉽게 닿는다.)"""
    try:
        c = df["close"].dropna()
        chg = float((c.iloc[-1] / c.iloc[0] - 1) * 100)
    except Exception:  # noqa: BLE001
        return None, ""
    lim = 25.0 if mk == "crypto" else 15.0
    if chg >= lim:
        return chg, (f"⚠️ 재현에 쓴 기간에 이 종목이 {chg:+.0f}% 오른 상승장이었어요. 목표가 쉽게 닿는 날이 많았던 기간이라, "
                     "분위기가 바뀌면 실제 확률은 이보다 낮아요.")
    if chg <= -lim:
        return chg, (f"⚠️ 재현에 쓴 기간에 이 종목이 {chg:+.0f}% 내린 하락장이었어요. 손절이 쉽게 닿던 기간이라 "
                     "반등이 시작되면 실제 확률은 이보다 나을 수 있어요.")
    return chg, ""


def verdict(o: dict) -> tuple[str, str]:
    """한 줄 결론 — 비용 뺀 평균 손익과, 목표형이면 '본전 승률' 대비 얼마나 목표 쪽으로 기울었는지."""
    avg = o["avg_ret"]
    if o.get("R"):
        decided = o["p_target"] + o["p_stop"]
        if decided >= 0.05:
            share = o["p_target"] / decided
            c_r = o["cost"] / 100 * o["entry"] / (o["entry"] - o["stop"])   # 비용을 R 단위로
            be = min(0.99, (1 + c_r) / (1 + o["R"]))   # 목표가 R배면, 닿은 것 중 이 비율만 목표여도 본전 (비용 포함)
            gap = (share - be) * 100
            if avg > 0.05 and gap >= 15:
                return f"목표 쪽으로 뚜렷하게 기울어요 (목표·손절 중 목표가 먼저인 비율 {share:.0%}, 본전 {be:.0%}).", "good"
            if avg > 0 and gap >= 5:
                return f"목표 쪽으로 조금 기울어요 (목표가 먼저 {share:.0%}, 본전 {be:.0%}).", "good"
            if avg < -0.05 and gap <= -15:
                return f"손절 쪽으로 뚜렷하게 기울어요 (목표가 먼저 {share:.0%}, 본전 {be:.0%}). 들어가지 않는 편이 나아 보여요.", "bad"
            if avg < 0 and gap <= -5:
                return f"손절 쪽으로 조금 기울어요 (목표가 먼저 {share:.0%}, 본전 {be:.0%}).", "bad"
            return f"거의 동전 던지기예요 (목표가 먼저 {share:.0%}, 본전 {be:.0%}). 비용까지 생각하면 기대할 게 크지 않아요.", "flat"
    if avg > 0.1:
        return "비용을 빼고도 평균이 플러스예요.", "good"
    if avg < -0.1:
        return "비용을 빼면 평균이 마이너스예요.", "bad"
    return "비용을 빼면 거의 본전이에요.", "flat"

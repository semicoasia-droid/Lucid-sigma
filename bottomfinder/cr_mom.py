"""코인 새벽 상승 이어가기 — 모의투자 규칙 (2026-12-18)

근거: data_raw/scripts/gen11.py (crw) · cr_wide_fetch.py — 바이낸스 1분봉 2017~2026 · 거래대금 상위 38개 코인 · 롱만.
      약 54만 가지 규칙을 2017~2022 로 고르고 2023~2024 로 확인 → 2025~2026 에서 한 번 시험.
      비슷한 규칙(UTC 16~20시 · 오른 코인 · 8시간~1일 보유)의 75% 정도가 2025~26 에도 수익 · 같은 시각 아무 코인이나 산 것(기준선)보다 나았음.
      ⚠️ 이 규칙은 그 무리 중에서 골라서 2025~26 결과가 조금 좋게 보일 수 있음 · 지금 살아 있는 코인만 시험(생존 편향). 그래서 모의투자로 지켜봄.
규칙 (매일 한국 새벽 1시 = UTC 16:00 에 한 번):
  ① 오늘(UTC 00:00 부터) 오른 폭이 평소 하루 변동폭(ATR14)의 1배 이상
  ② 어제 종가가 50일 평균 위 · 최근 20일 하루 거래대금 $2천만 이상
  ③ 통과 코인 중 '지금까지 거래량 ÷ 평소 같은 시각 거래량' 이 큰 순 최대 3개를 UTC 16:00 에 매수
  ④ 목표 = 매수가 + 1 ATR · 못 닿으면 8시간 뒤(UTC 24:00 = 한국 오전 9시)에 매도 · 손절 없음 (8시간 시간 손절)
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import daytrade_data as DT

RULE = {"entry_utc": "16:00", "z_min": 1.0, "trend": 50, "dv_min": 2e7, "top": 3, "tgt_atr": 1.0, "hold_h": 8, "rank": "rv"}
COINS = ["AAVE", "ADA", "ALGO", "AVAX", "BARD", "BCH", "BNB", "BTC", "CFX", "DOGE", "EDEN", "EGLD", "ENA", "ETH", "FET", "FF", "FIL", "FLOKI",
         "HBAR", "INIT", "LINK", "LTC", "MOVR", "NEAR", "NOT", "PEPE", "PUMP", "SOL", "STRK", "SUI", "TAO", "TRUMP", "TRX", "UNI", "WLD", "XLM",
         "XRP", "ZEC"]
OUT = Path(__file__).resolve().parent.parent / "data" / "cr_mom.json"
NAME = "코인 새벽 상승 이어가기"
BNV = "https://data-api.binance.vision"            # 바이낸스 공개 시세 (미국 서버에서도 열림)
E = 192                                            # UTC 16:00 = 5분 칸 192번째
_CACHE: dict = {"mtime": None, "v": {}}


def load() -> dict:
    try:
        m = OUT.stat().st_mtime
        if _CACHE["mtime"] != m:
            _CACHE.update(mtime=m, v=json.loads(OUT.read_text(encoding="utf-8")))
    except Exception:  # noqa: BLE001
        return {}
    return _CACHE["v"]


def rt() -> float:
    from . import costs as CS
    return float(CS.pct("crypto"))


def stats(trades: list[dict], rt_: float) -> dict:
    from . import us_gap as UG
    return UG.stats(trades, rt_)


def account(trades: list[dict], rt_: float, slots: int = 3) -> dict:
    from . import us_gap as UG
    return UG.account(trades, rt_, slots)


def ok(trades: list[dict] | None = None, rt_: float | None = None) -> bool:
    """자동 정지 스위치: 내 비용 뺀 거래당 평균이 + 이고 최근 2년도 + 일 때만 신호."""
    trades = trades if trades is not None else load().get("trades", [])
    rt_ = rt() if rt_ is None else rt_
    s = stats(trades, rt_)
    rec = [t for t in trades if t["d"] >= str((pd.Timestamp.now() - pd.Timedelta(days=730)).date())]
    r = stats(rec, rt_)
    return bool(s.get("n") and s["avg"] > 0 and (not r.get("n") or r["avg"] > 0))


def sim_row(t: dict) -> dict:
    """💰 모의 투자 행 (R = 1 ATR · 시각은 UTC)."""
    c0 = DT.COST_PCT["crypto"] / 100
    R = max(t["atr"], 1e-12)
    return {"m": "crypto", "t": t["t"], "buy_ts": t["buy_ts"], "sell_ts": t["sell_ts"], "buy": t["buy"], "sell": t["sell"],
            "out": "T1" if t["out"] == "TARGET" else "TIME", "r": round(((t["sell"] - t["buy"]) - c0 * t["buy"]) / R, 3),
            "mom": True, **({"live": True} if t.get("live") else {})}


# ───────────────────────────── 시세 ─────────────────────────────
def _klines(sym: str, interval: str, start_ms: int | None, limit: int = 1000) -> list:
    url = f"{BNV}/api/v3/klines?symbol={sym}&interval={interval}&limit={limit}" + (f"&startTime={start_ms}" if start_ms else "")
    js = DT._json(url, timeout=8)  # noqa: SLF001
    return js if isinstance(js, list) else []


def fetch(coin: str, days: int) -> dict:
    """{"m5": 5분봉 (UTC), "daily": 일봉 (UTC)} — 최근 days+15 일 5분봉 · 일봉 260개."""
    s = int((pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=days + 15)).timestamp() * 1000)
    rows = []
    for _ in range(40):
        js = _klines(f"{coin}USDT", "5m", s)
        if not js:
            break
        rows += js
        s = int(js[-1][0]) + 300_000
        if len(js) < 1000:
            break
    dj = _klines(f"{coin}USDT", "1d", None, 260)

    def df(js):
        if not js:
            return pd.DataFrame()
        a = np.array([[float(x[0]), *map(float, x[1:6])] for x in js])
        return pd.DataFrame(a[:, 1:], columns=["open", "high", "low", "close", "volume"], index=pd.to_datetime(a[:, 0], unit="ms"))
    m5, d = df(rows), df(dj)
    return {"m5": m5[~m5.index.duplicated()] if len(m5) else m5, "daily": d}


# ───────────────────────────── 판정 ─────────────────────────────
def _feats(daily: pd.DataFrame, day: pd.Timestamp) -> dict | None:
    d = daily[daily.index < day]
    if len(d) < 51:
        return None
    pc = d["close"].shift(1)
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    return {"pc": float(d["close"].iloc[-1]), "atr": float(tr.iloc[-14:].mean()), "sma": float(d["close"].iloc[-RULE["trend"]:].mean()),
            "dv": float((d["close"] * d["volume"]).iloc[-20:].mean())}


def pick_day(day: pd.Timestamp, fr: dict) -> dict:
    """그날 UTC 16:00 판정. fr = {코인: {"m5", "daily"}}. {cands, picks, reason}"""
    day = pd.Timestamp(day).normalize()
    t_in = day + pd.Timedelta(minutes=5 * E)
    cands = []
    for c, x in fr.items():
        m5, dl = (x or {}).get("m5"), (x or {}).get("daily")
        if m5 is None or not len(m5) or dl is None or not len(dl):
            continue
        f = _feats(dl, day)
        if not f or f["atr"] <= 0:
            continue
        g = m5[(m5.index >= day) & (m5.index < t_in)]
        if len(g) < E - 6 or g.index[0] != day or g.index[-1] < t_in - pd.Timedelta(minutes=5):
            continue
        o0, cl = float(g["open"].iloc[0]), float(g["close"].iloc[-1])
        cv = float(g["volume"].sum())
        prev = []
        for k in range(1, 15):                                    # 지난 14일 같은 시각까지 거래량
            d0 = day - pd.Timedelta(days=k)
            h = m5[(m5.index >= d0) & (m5.index < d0 + pd.Timedelta(minutes=5 * E))]
            if len(h) >= E - 6:
                prev.append(float(h["volume"].sum()))
        if len(prev) < 10 or np.mean(prev) <= 0:
            continue
        atrp = f["atr"] / f["pc"]
        z = (cl / o0 - 1) / atrp
        rv = cv / float(np.mean(prev))
        okk = bool(z >= RULE["z_min"] and f["pc"] > f["sma"] and f["dv"] >= RULE["dv_min"] and abs(o0 / f["pc"] - 1) < 0.3)
        cands.append({"t": c, "z": round(z, 2), "rv": round(rv, 2), "chg": round((cl / o0 - 1) * 100, 2), "atr": f["atr"], "ok": okk})
    cands.sort(key=lambda x: (not x["ok"], -x["rv"]))
    ok_ = [x for x in cands if x["ok"]]
    if not ok_:
        return {"day": str(day.date()), "cands": cands, "picks": [], "reason": "오늘은 쉼 — 평소보다 크게 오른 코인 없음"}
    return {"day": str(day.date()), "cands": cands, "picks": ok_[:RULE["top"]],
            "reason": " · ".join(f"{x['t']} (오늘 {x['chg']:+.1f}%)" for x in ok_[:RULE["top"]]) + " 매수"}


def trade(c: str, m5: pd.DataFrame, day: pd.Timestamp, atr: float) -> dict | None:
    """UTC 16:00 시가 매수 → 목표(+1 ATR) 먼저 닿으면 매도 · 아니면 8시간 뒤 종가. 아직 안 끝났으면 OPEN."""
    day = pd.Timestamp(day).normalize()
    t_in = day + pd.Timedelta(minutes=5 * E)
    t_out = t_in + pd.Timedelta(hours=RULE["hold_h"])
    g = m5[(m5.index >= t_in) & (m5.index < t_out)]
    if g.empty or g.index[0] != t_in:
        return None
    e = float(g["open"].iloc[0])
    tg = e + RULE["tgt_atr"] * atr
    base = {"d": str(day.date()), "t": f"{c}-USD", "buy_ts": str(t_in)[:16], "buy": e, "tgt": tg, "atr": atr}
    H = g["high"].to_numpy()
    j = np.nonzero(H >= tg)[0]
    if len(j):
        k = int(j[0])
        px = max(tg, float(g["open"].iloc[k]))
        return {**base, "sell": px, "sell_ts": str(g.index[k] + pd.Timedelta(minutes=5))[:16], "out": "TARGET", "gross": round((px / e - 1) * 100, 3)}
    last = float(g["close"].iloc[-1])
    if g.index[-1] < t_out - pd.Timedelta(minutes=5):
        return {**base, "sell": last, "sell_ts": None, "out": "OPEN", "gross": round((last / e - 1) * 100, 3)}
    return {**base, "sell": last, "sell_ts": str(t_out)[:16], "out": "TIME", "gross": round((last / e - 1) * 100, 3)}


def replay(days: int = 5, log=print) -> list[dict]:
    with ThreadPoolExecutor(8) as ex:
        fr = dict(zip(COINS, ex.map(lambda c: fetch(c, days), COINS)))
    now = pd.Timestamp.now(tz="UTC").tz_localize(None)
    last = now.normalize() if now >= now.normalize() + pd.Timedelta(minutes=5 * E) else now.normalize() - pd.Timedelta(days=1)
    out = []
    for k in range(days - 1, -1, -1):
        d = last - pd.Timedelta(days=k)
        s = pick_day(d, fr)
        for p in s["picks"]:
            x = trade(p["t"], fr[p["t"]]["m5"], d, p["atr"])
            if x:
                out.append({**x, "z": p["z"], "rv": p["rv"], "live": True})
    log(f"코인 새벽 상승 최근 {days}일 재현: {len(out)}건 (보유 중 {sum(1 for x in out if x['out'] == 'OPEN')})")
    return out


def live(days: int = 2) -> dict:
    tr = replay(days, log=lambda *a: None)
    now = pd.Timestamp.now(tz="UTC").tz_localize(None)
    return {"open": [t for t in tr if t["out"] == "OPEN"], "today": [t for t in tr if t["d"] == str(now.date())],
            "done": [t for t in tr if t["out"] != "OPEN"][-3:], "now": str(now)[:16]}


def update(days: int = 6, log=print) -> int:
    """data/cr_mom.json 에 최근 거래 이어 붙이기 + 💰 모의 투자 코인 행을 이 규칙으로 교체."""
    new = replay(days, log)
    js = load() or {"rule": RULE, "trades": []}
    js = {**js, "trades": list(js.get("trades", []))}
    bt_end = js.get("bt_end") or max((t["d"] for t in js["trades"] if not t.get("live")), default="")
    new = [t for t in new if t["d"] > bt_end]
    cut = min((t["d"] for t in new), default=None)
    if cut:
        js["trades"] = sorted([t for t in js["trades"] if not (t.get("live") and t["d"] >= cut)] + new, key=lambda t: (t["d"], t["t"]))
        js["live_from"] = js.get("live_from") or cut
    js["asof"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    OUT.write_text(json.dumps(js, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _CACHE["mtime"] = None
    try:
        from . import dt_sim as SIM
        SIM.replace_rows("crypto", [sim_row(t) for t in js["trades"] if t["out"] != "OPEN"], log=log)
    except Exception as e:  # noqa: BLE001
        log(f"모의 투자 코인 갱신 실패: {e}")
    return len(new)


if __name__ == "__main__":
    update()

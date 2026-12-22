"""🇺🇸 미국 갭 상승 이어가기 — 모의투자 규칙 (2026-12-17)

근거: data_raw/scripts/us11_*.py — Alpaca·Polygon 5분봉 11년 (2016~2026) · 52종목 · 롱만.
      약 60만 가지 규칙을 2016~2022 로 고르고 2023~2024 로 확인 → 남겨 둔 2025~2026 에서 한 번만 시험해 통과한 규칙.
      거래당 (왕복 0.60% 뺀 값) 2016~22 +0.86% · 2023~24 +0.72% · 2025~26 +0.58% · 11년 중 10년 수익.
      ⚠️ 이웃 설정의 절반 정도만 2025~26 에 수익 → 방향(갭 상승 뒤 며칠 이어 오름)은 맞지만 운도 섞임.
      지금 인기 종목 목록이라 과거가 좋게 나왔을 수 있음 (생존 편향). 그래서 실제 돈 전에 모의투자로 지켜봄.
규칙 (뉴욕 10:30 에 한 번):
  ① 시장 순풍: SPY 가 10:30 에 오늘 시가보다 위
  ② 오늘 시가가 어제 종가보다 2% 이상 높게 시작 (갭 상승) · 가격 $5 이상 · 최근 20일 하루 거래대금 $2천만 이상
  ③ 09:30 → 10:30 상승폭이 하루 평균 변동폭(ATR14)의 0.6배 이상 (갭 뒤에도 계속 오름)
  ④ 통과 종목 중 평소 변동폭(ATR ÷ 가격)이 가장 큰 1종목을 10:30 에 매수 (2026-12-19 · 3종목 → 1종목: 2016~26 연 +12% → +14%)
  ⑤ 손절 = 매수가 − 1 ATR · 목표 = 매수가 + 2 ATR · 둘 다 안 걸리면 3거래일 뒤 종가에 매도
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from . import daytrade_data as DT

RULE = {"entry": "10:30", "gap_min": 2.0, "z_min": 0.6, "price_min": 5.0, "dv_min": 2e7, "top": 1, "stop_atr": 1.0, "tgt_atr": 2.0,
        "hold": 3, "spy_up": True, "rank": "atrp"}
OUT = Path(__file__).resolve().parent.parent / "data" / "us_gap.json"
NAME = "갭 상승 이어가기"
_CACHE: dict = {"mtime": None, "v": {}}


def read_results(p: Path) -> dict:
    """성적 파일 읽기 — 깨졌으면 예비 파일(.bak). 둘 다 깨졌으면 오류 (빈 기록으로 덮어쓰지 않게)."""
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return json.loads(p.with_name(p.name + ".bak").read_text(encoding="utf-8"))


def write_results(p: Path, js: dict) -> None:
    """임시 파일에 다 쓴 뒤 바꿔 끼움 + 예비 파일 → 도중에 꺼져도 기록이 사라지지 않게."""
    import os
    import time
    txt = json.dumps(js, ensure_ascii=False, separators=(",", ":"))
    for q in (p, p.with_name(p.name + ".bak")):
        tmp = q.with_name(f"{q.name}.{os.getpid()}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(txt)
            f.flush()
            os.fsync(f.fileno())
        for i in range(20):
            try:
                tmp.replace(q)
                break
            except PermissionError:               # OneDrive · 사이트가 잠깐 잡고 있음
                if i == 19:
                    tmp.unlink(missing_ok=True)
                    raise
                time.sleep(0.3)


def load() -> dict:
    try:
        m = OUT.stat().st_mtime
        if _CACHE["mtime"] != m:
            _CACHE.update(mtime=m, v=read_results(OUT))
    except Exception:  # noqa: BLE001
        return {}
    return _CACHE["v"]


def stats(trades: list[dict], rt: float) -> dict:
    """거래당 · 승률 · 연도별 (비용 rt% 뺀 값). 계좌 곡선은 💰 모의 투자에서."""
    tr = [t for t in trades if t.get("out") != "OPEN"]
    if not tr:
        return {"n": 0}
    net = np.array([t["gross"] - rt for t in tr])
    yrs: dict = {}
    for t, r in zip(tr, net):
        yrs.setdefault(t["d"][:4], []).append(r)
    return {"n": len(tr), "win": float(np.mean(net > 0)), "avg": float(net.mean()), "gross": float(np.mean([t["gross"] for t in tr])),
            "years": {y: float(np.mean(v)) for y, v in sorted(yrs.items())}, "ypos": sum(1 for v in yrs.values() if np.mean(v) > 0), "ny": len(yrs)}


def sim_row(t: dict) -> dict:
    """💰 모의 투자 행 (R = 1 ATR · r 은 앱 기본 비용 뺀 R 배수)."""
    c0 = DT.COST_PCT["us"] / 100
    R = max(t["buy"] - t["stop"], 1e-9)
    return {"m": "us", "t": t["t"], "buy_ts": t["buy_ts"], "sell_ts": t["sell_ts"], "buy": t["buy"], "sell": t["sell"],
            "out": {"STOP": "STOP", "TARGET": "T1"}.get(t["out"], "TIME"), "r": round(((t["sell"] - t["buy"]) - c0 * t["buy"]) / R, 3),
            "gap": True, **({"live": True} if t.get("live") else {})}


# ───────────────────────────── 판정 (1분봉 + 일봉) ─────────────────────────────
def _daily_feats(dl: pd.DataFrame, day: pd.Timestamp) -> dict | None:
    """그날 이전 일봉으로: 어제 종가 · ATR14 · 20일 평균 거래대금."""
    if dl is None or dl.empty:
        return None
    d = dl[dl.index.normalize() < day]
    if len(d) < 20:
        return None
    tr = pd.concat([d["high"] - d["low"], (d["high"] - d["close"].shift()).abs(), (d["low"] - d["close"].shift()).abs()], axis=1).max(axis=1)
    return {"pc": float(d["close"].iloc[-1]), "atr": float(tr.iloc[-14:].mean()), "dv": float((d["close"] * d["volume"]).iloc[-20:].mean())}


def _hm(day: pd.Timestamp, s: str) -> pd.Timestamp:
    h, m = s.split(":")
    return day + pd.Timedelta(hours=int(h), minutes=int(m))


def pick_day(day: pd.Timestamp, fr: dict) -> dict:
    """그날 10:30 판정. fr = {티커: {"m1": 정규장 1분봉, "daily": 일봉}} (+ "SPY"). {spy_up, cands, picks, reason}"""
    day = pd.Timestamp(day).normalize()
    t_in = _hm(day, RULE["entry"])
    spy = (fr.get("SPY") or {}).get("m1")
    sd = spy[(spy.index.normalize() == day) & (spy.index < t_in)] if spy is not None and len(spy) else pd.DataFrame()
    if sd.empty or sd.index[0].strftime("%H:%M") != "09:30" or sd.index[-1] < t_in - pd.Timedelta(minutes=5):
        return {"day": str(day.date()), "spy_up": None, "cands": [], "picks": [], "reason": "SPY 10:30 분봉 없음 (장 전 · 휴장 · 데이터 대기)"}
    spy_up = bool(sd["close"].iloc[-1] > sd["open"].iloc[0])
    cands = []
    for t, d in fr.items():
        if t == "SPY":
            continue
        m1, f = (d or {}).get("m1"), _daily_feats((d or {}).get("daily"), day)
        if m1 is None or not len(m1) or not f or f["atr"] <= 0:
            continue
        g = m1[(m1.index.normalize() == day) & (m1.index < t_in)]
        if g.empty or g.index[0].strftime("%H:%M") != "09:30" or g.index[-1] < t_in - pd.Timedelta(minutes=5):
            continue
        o, c = float(g["open"].iloc[0]), float(g["close"].iloc[-1])
        dl = (d or {}).get("daily")
        if dl is not None and len(dl):                  # 시가 = 공식 시초가(일봉) — Yahoo 09:30 1분봉 시가는 동시호가 가격과 다를 때가 있음
            od = dl[dl.index.normalize() == day]
            if len(od) and np.isfinite(od["open"].iloc[0]) and od["open"].iloc[0] > 0:
                o = float(od["open"].iloc[0])
        gap = (o / f["pc"] - 1) * 100
        atrp = f["atr"] / f["pc"]
        z = (c / o - 1) / atrp
        ok = bool(gap >= RULE["gap_min"] and abs(gap) < 30 and z >= RULE["z_min"] and o >= RULE["price_min"] and f["dv"] >= RULE["dv_min"])
        cands.append({"t": t, "gap": round(gap, 2), "z": round(z, 2), "atrp": round(atrp * 100, 2), "o": o, "c": c, "atr": f["atr"], "ok": ok})
    cands.sort(key=lambda x: (not x["ok"], -x["atrp"]))
    ok = [x for x in cands if x["ok"]]
    if RULE["spy_up"] and not spy_up:
        return {"day": str(day.date()), "spy_up": False, "cands": cands, "picks": [], "reason": "오늘은 쉼 — SPY 가 10:30 에 시가보다 아래 (시장 역풍)"}
    if not ok:
        return {"day": str(day.date()), "spy_up": spy_up, "cands": cands, "picks": [],
                "reason": "오늘은 쉼 — 2% 넘게 갭 상승한 뒤 10:30 까지 계속 오른 종목 없음"}
    return {"day": str(day.date()), "spy_up": spy_up, "cands": cands, "picks": ok[:RULE["top"]],
            "reason": " · ".join(f"{x['t']} (갭 {x['gap']:+.1f}%)" for x in ok[:RULE["top"]]) + " 매수"}


def trade(t: str, m1: pd.DataFrame, dl: pd.DataFrame, day: pd.Timestamp, atr: float) -> dict | None:
    """10:30 시가 매수 → 그날은 1분봉으로, 다음 3거래일은 일봉으로 손절(먼저)·목표 확인 → 3일째 종가 매도. 아직 안 끝났으면 out=OPEN."""
    day = pd.Timestamp(day).normalize()
    g = m1[(m1.index.normalize() == day) & (m1.index >= _hm(day, RULE["entry"]))]
    if g.empty:
        return None
    e = float(g["open"].iloc[0])
    stop, tgt = e - RULE["stop_atr"] * atr, e + RULE["tgt_atr"] * atr
    base = {"d": str(day.date()), "t": t, "buy_ts": str(g.index[0])[:16], "buy": round(e, 4), "stop": round(stop, 4), "tgt": round(tgt, 4), "atr": round(atr, 4)}

    def done(px, out, ts):
        return {**base, "sell": round(px, 4), "sell_ts": ts, "out": out, "gross": round((px / e - 1) * 100, 3)}

    O, H, L = g["open"].to_numpy(), g["high"].to_numpy(), g["low"].to_numpy()
    js = np.nonzero(L <= stop)[0]; jt = np.nonzero(H >= tgt)[0]
    j1 = int(js[0]) if len(js) else 10 ** 6; j2 = int(jt[0]) if len(jt) else 10 ** 6
    if j1 < 10 ** 6 and j1 <= j2:
        return done(min(stop, float(O[j1])), "STOP", str(g.index[j1] + pd.Timedelta(minutes=1))[:16])
    if j2 < 10 ** 6:
        return done(max(tgt, float(O[j2])), "TARGET", str(g.index[j2] + pd.Timedelta(minutes=1))[:16])
    nxt = dl[dl.index.normalize() > day].iloc[:RULE["hold"]] if dl is not None and len(dl) else pd.DataFrame()
    last = float(g["close"].iloc[-1])
    for k, (dd, r) in enumerate(nxt.iterrows(), 1):
        ds = str(dd.date())
        if r["open"] <= stop:
            return done(float(r["open"]), "STOP", f"{ds} 09:30")
        if r["low"] <= stop:
            return done(stop, "STOP", f"{ds} 16:00")
        if r["open"] >= tgt:
            return done(float(r["open"]), "TARGET", f"{ds} 09:30")
        if r["high"] >= tgt:
            return done(tgt, "TARGET", f"{ds} 16:00")
        last = float(r["close"])
        if k == RULE["hold"]:
            return done(last, "TIME", f"{ds} 16:00")
    return {**done(last, "OPEN", None), "held": len(nxt)}


def ny_now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="America/New_York").tz_localize(None)


def replay(days: int = 8, log=print) -> list[dict]:
    """최근 days 거래일을 1분봉(Yahoo)으로 다시 판정 → 거래 목록 (끝난 것 + 보유 중 OPEN · live=True)."""
    from . import us_orb as UO
    tick = UO.universe()
    jobs = {}
    for t in tick + ["SPY"]:
        jobs[f"m|{t}"] = (UO._m1_hist, t, min(29, int(days * 1.5) + 4))  # noqa: SLF001  (달력 날짜 · Yahoo 1분봉 최대 30일)
        jobs[f"d|{t}"] = (DT.daily, t)
    r, _ = DT.gather(jobs, 90)
    fr = {t: {"m1": r.get(f"m|{t}"), "daily": r.get(f"d|{t}")} for t in tick + ["SPY"]}
    spy = fr["SPY"]["m1"]
    if spy is None or not len(spy):
        log("🇺🇸 갭 상승: SPY 1분봉 없음")
        return []
    now = ny_now()
    alld = sorted(set(spy.index.normalize()))
    alld = [d for d in alld if d < now.normalize() or now.hour * 100 + now.minute >= 1031][-days:]
    out = []
    for d in alld:
        s = pick_day(d, fr)
        for p in s["picks"]:
            x = trade(p["t"], fr[p["t"]]["m1"], fr[p["t"]]["daily"], d, p["atr"])
            if x:
                out.append({**x, "gap": p["gap"], "z": p["z"], "live": True})
    log(f"🇺🇸 갭 상승 최근 {len(alld)}일 재현: {len(out)}건 (보유 중 {sum(1 for x in out if x['out'] == 'OPEN')})")
    return out


def live(days: int = 4) -> dict:
    """앱 화면용: 최근 며칠 재현 → 보유 중 · 오늘 매수 · 최근 끝난 거래. 5분 캐시(SWR)로 부름."""
    tr = replay(days, log=lambda *a: None)
    now = ny_now()
    today = str(now.date())
    return {"open": [t for t in tr if t["out"] == "OPEN"], "today": [t for t in tr if t["d"] == today],
            "done": [t for t in tr if t["out"] != "OPEN"][-3:], "now": str(now)[:16], "before": now.hour * 100 + now.minute < 1031}


def account(trades: list[dict], rt: float, slots: int = 5) -> dict:
    """계좌 성적: 동시에 최대 slots 종목 · 한 종목에 살 때 계좌의 1/slots · 칸이 차면 그 신호는 건너뜀 · 번 돈 다시 투자 (빚 없음).
    {ann, tot, mdd, xs, ys, n, skipped}"""
    tr = sorted([t for t in trades if t.get("out") != "OPEN" and t.get("sell_ts")], key=lambda t: t["buy_ts"])
    if not tr:
        return {}
    eq, peak, mdd = 1.0, 1.0, 0.0
    hold: list = []                                   # (sell_ts, 투자금, 수익률)
    xs, ys, n, skip = [], [], 0, 0

    def close_until(ts):
        nonlocal eq, peak, mdd
        hold.sort()
        while hold and hold[0][0] <= ts:
            st, amt, r = hold.pop(0)
            eq += amt * r
            peak = max(peak, eq); mdd = max(mdd, 1 - eq / peak)
            xs.append(st[:10]); ys.append((eq - 1) * 100)
    for t in tr:
        close_until(t["buy_ts"])
        if len(hold) >= slots:
            skip += 1
            continue
        hold.append((t["sell_ts"], eq / slots, (t["gross"] - rt) / 100))
        n += 1
    close_until("9999")
    yrs = max((pd.Timestamp(tr[-1]["d"]) - pd.Timestamp(tr[0]["d"])).days / 365.25, 0.5)
    return {"ann": eq ** (1 / yrs) - 1 if eq > 0 else -1.0, "tot": eq - 1, "mdd": mdd, "xs": xs, "ys": ys, "n": n, "skipped": skip}


def ok(trades: list[dict] | None = None, rt: float | None = None) -> bool:
    """자동 정지 스위치: 내 비용 뺀 거래당 평균이 + 이고, 최근 2년도 + 일 때만 신호를 냄."""
    from . import us_orb as UO
    trades = trades if trades is not None else load().get("trades", [])
    rt = UO.my_rt() if rt is None else rt
    s = stats(trades, rt)
    rec = [t for t in trades if t["d"] >= str((pd.Timestamp.now() - pd.Timedelta(days=730)).date())]
    r = stats(rec, rt)
    return bool(s.get("n") and s["avg"] > 0 and (not r.get("n") or r["avg"] > 0))


def update(days: int = 8, log=print) -> int:
    """data/us_gap.json 에 최근 거래 이어 붙이기 + 💰 모의 투자 미국 행을 이 규칙으로 교체 (보유 중은 모의 투자에서 뺌)."""
    new = replay(days, log)
    js = load() or {"rule": RULE, "trades": []}
    if not js.get("trades") and OUT.exists() and OUT.stat().st_size > 10:
        raise RuntimeError("과거 성적 파일을 읽을 수 없어 덮어쓰지 않음")
    js = {**js, "trades": list(js.get("trades", []))}
    bt_end = js.get("bt_end") or max((t["d"] for t in js["trades"] if not t.get("live")), default="")
    new = [t for t in new if t["d"] > bt_end]                  # 11년 재현이 끝난 다음 날부터만 실시간 기록
    cut = min((t["d"] for t in new), default=None)
    if cut:
        js["trades"] = sorted([t for t in js["trades"] if not (t.get("live") and t["d"] >= cut)] + new, key=lambda t: (t["d"], t["t"]))
        js["live_from"] = js.get("live_from") or cut
    js["asof"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    write_results(OUT, js)
    _CACHE["mtime"] = None
    try:
        from . import dt_sim as SIM
        SIM.replace_rows("us", [sim_row(t) for t in js["trades"] if t["out"] != "OPEN"], log=log)
    except Exception as e:  # noqa: BLE001
        log(f"모의 투자 미국 갱신 실패: {e}")
    return len(new)


if __name__ == "__main__":
    update()

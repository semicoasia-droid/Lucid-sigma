"""🇺🇸 미국 단타 자동매매 — 5분 시가 범위 돌파(ORB) · 관심주 (2026-12-13)

근거: Zarattini · Barbon · Aziz (2024) 'A Profitable Day Trading Strategy For The U.S. Equity Market'
      (첫 5분 범위 돌파 + 그날 거래가 몰린 '관심주'만 · 장 마감 정리) 를 한국 개인 투자 조건(롱만 · 빚 없음)으로 맞춤.
검증: data_raw/scripts/us_auto.py · us_orb2.py · us_orb_export.py — Polygon 1분봉 2년 · 52종목.
      2,320가지 조건 중 학습 1년 · 검증 1년 둘 다 + 이고 이웃 설정도 모두 + 인 '평평한 고원'의 가운데 값.
      거래당 비용 전 평균 +0.58% (학습 1년 +0.42% · 검증 1년 +0.74%) · 승률 55% (숫자는 data/us_orb.json 에서 계산).
      ⚠️ 수익은 비용에 달림 — 증권사 수수료가 낮을수록 좋음 (⚙️ 설정의 내 비용으로 자동 판정).
규칙 (09:35 뉴욕 시각에 한 번):
  ① 시장 순풍: SPY 첫 5분봉이 양봉 (아니면 그날은 쉼)
  ② 52종목 중 첫 5분봉 양봉 · 가격 $5 이상 · RVOL(09:31~09:34 거래량 ÷ 지난 14일 같은 시간 평균) ≥ 1.5
  ③ RVOL 가장 큰 1종목을 09:35 시가에 매수
  ④ 손절 = 매수가 − 1 × ATR14(일봉) · 손절 안 걸리면 장 마감(16:00) 직전 종가에 매도 · 목표가 없음
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from . import daytrade_data as DT

RULE = {"orm": 5, "rvol_min": 1.5, "stop_atr": 1.0, "top": 1, "price_min": 5.0, "spy_up": True, "look": 14, "rank": "gap"}
# rank "gap" (2026-12-13 us_orb3.py): 후보 중 어제 종가보다 가장 높게 시작한(갭) 종목 — 거래량 순보다 2년 8분기 모두 비용 전 +
OUT = Path(__file__).resolve().parent.parent / "data" / "us_orb.json"
NY = "America/New_York"
RT_LEVELS = (0.10, 0.25, 0.35, 0.60)          # 왕복 비용 % — 비교 표


# ───────────────────────────── 기록 · 성적 ─────────────────────────────
_CACHE: dict = {"mtime": None, "v": {}}


def load() -> dict:
    try:
        m = OUT.stat().st_mtime
        if _CACHE["mtime"] != m:
            _CACHE.update(mtime=m, v=json.loads(OUT.read_text(encoding="utf-8")))
    except Exception:  # noqa: BLE001
        return {}
    return _CACHE["v"]


def stats(trades: list[dict], rt: float, n_days: int | None = None, weight: float = 1.0) -> dict:
    """왕복 비용 rt% 에서 계좌 성적 (매번 계좌의 weight 만큼 · 번 돈 다시 투자).
    {n, win, avg (거래당 비용 뺀 %), tot, ann, mdd, calmar, months: {YYYY-MM: 수익률}}"""
    if not trades:
        return {"n": 0}
    net = np.array([t["gross"] - rt for t in trades])
    eq, peak, mdd = 1.0, 1.0, 0.0
    months: dict = {}
    for t, r in zip(trades, net):
        eq *= 1 + weight * r / 100
        peak = max(peak, eq)
        mdd = max(mdd, 1 - eq / peak)
        k = t["d"][:7]
        months[k] = months.get(k, 1.0) * (1 + weight * r / 100)
    nd = n_days or max(1, len({t["d"] for t in trades}))
    ann = eq ** (252 / nd) - 1 if eq > 0 else -1.0
    return {"n": len(trades), "win": float(np.mean(net > 0)), "avg": float(net.mean()), "gross": float(np.mean([t["gross"] for t in trades])),
            "tot": eq - 1, "ann": ann, "mdd": mdd, "calmar": ann / max(mdd, 1e-3), "months": {k: v - 1 for k, v in months.items()}}


def n_days(trades: list[dict]) -> int:
    """기간 전체 거래일 수 (쉰 날 포함 · 연 수익률 환산용) — 재현 시작일 ~ 마지막 거래일의 평일 수."""
    js = load()
    d0 = (js.get("period") or [None])[0] or (trades[0]["d"] if trades else None)
    if not d0 or not trades:
        return 1
    return max(1, int(np.busday_count(d0, trades[-1]["d"])) + 1)


def breakeven_rt(trades: list[dict]) -> float | None:
    """거래당 비용 전 평균 = 본전이 되는 왕복 비용 %."""
    return float(np.mean([t["gross"] for t in trades])) if trades else None


def sim_row(t: dict) -> dict:
    """💰 모의 투자 행 (R = 매수가 − 손절가 = 1 ATR · r 은 앱 기본 비용(DT.COST_PCT) 뺀 R 배수)."""
    c0 = DT.COST_PCT["us"] / 100
    R = max(t["buy"] - t["stop"], 1e-9)
    return {"m": "us", "t": t["t"], "buy_ts": t["buy_ts"], "sell_ts": t["sell_ts"], "buy": t["buy"], "sell": t["sell"],
            "out": "STOP" if t["out"] == "STOP" else "TIME", "r": round(((t["sell"] - t["buy"]) - c0 * t["buy"]) / R, 3),
            "orb": True, **({"live": True} if t.get("live") else {})}


# ───────────────────────────── 신호 계산 (1분봉 — 2년 재현과 같은 방식) ─────────────────────────────
def universe() -> list[str]:
    from . import daytrade_track as TR
    return list(TR.US_BT)


def _reg(df: pd.DataFrame | None) -> pd.DataFrame:
    if not isinstance(df, pd.DataFrame) or df.empty:
        return pd.DataFrame()
    return df.between_time("09:30", "15:59")


def _m1_hist(ticker: str, days: int = 22) -> pd.DataFrame:
    from . import daytrade_track as TR
    return _reg(TR._yahoo_1m_history(ticker, days, False))  # noqa: SLF001


def _m1_today(ticker: str) -> pd.DataFrame:
    return _reg(DT._yahoo_chart(ticker, "1m", "1d", prepost=False, timeout=8).get("df"))  # noqa: SLF001


def agg(m1: pd.DataFrame) -> pd.DataFrame:
    """날짜별 첫 5분: o = 09:30 시가 · c = 09:34 종가 · v = 09:31~09:34 거래량
    (09:30 분봉의 시가 동시호가 거래량은 데이터마다 들쭉날쭉해서 뺌 — 2년 재현도 같은 방식)."""
    if m1 is None or m1.empty:
        return pd.DataFrame(columns=["o", "c", "v"])
    f = m1.between_time("09:30", "09:34")
    f = f[f.groupby(f.index.normalize())["open"].transform("size") >= 4]
    d = f.index.normalize()
    first_ok = f.groupby(d).apply(lambda g: g.index[0].strftime("%H:%M") == "09:30")
    out = pd.DataFrame({"o": f.groupby(d)["open"].first(), "c": f.groupby(d)["close"].last(),
                        "v": f[f.index.strftime("%H:%M") != "09:30"].groupby(d[f.index.strftime("%H:%M") != "09:30"])["volume"].sum()})
    return out[first_ok.reindex(out.index).fillna(False).astype(bool)]


def _atr14(daily_df: pd.DataFrame, before: pd.Timestamp) -> float | None:
    if daily_df is None or daily_df.empty:
        return None
    d = daily_df[daily_df.index.normalize() < before.normalize()]
    if len(d) < 15:
        return None
    tr = pd.concat([d["high"] - d["low"], (d["high"] - d["close"].shift()).abs(), (d["low"] - d["close"].shift()).abs()], axis=1).max(axis=1)
    return float(tr.iloc[-14:].mean())


def _prev_close(daily_df: pd.DataFrame | None, before: pd.Timestamp) -> float | None:
    if daily_df is None or daily_df.empty:
        return None
    d = daily_df[daily_df.index.normalize() < before.normalize()]
    return float(d["close"].iloc[-1]) if len(d) else None


def frames(tickers: list[str] | None = None, days: int = 22) -> dict:
    """{ticker: {"m1": 1분봉(정규장) 최근 days 일, "agg": 날짜별 첫 5분, "daily": 일봉}} + SPY."""
    tickers = tickers or universe()
    jobs = {}
    for t in tickers + ["SPY"]:
        jobs[f"m|{t}"] = (_m1_hist, t, days)
        if t != "SPY":
            jobs[f"d|{t}"] = (DT.daily, t)
    r, _ = DT.gather(jobs, 60)
    out = {}
    for t in tickers + ["SPY"]:
        m1 = r.get(f"m|{t}")
        out[t] = {"m1": m1, "agg": agg(m1), "daily": r.get(f"d|{t}")}
    return out


def _trade(m1: pd.DataFrame, day: pd.Timestamp, atr: float) -> dict | None:
    """09:35 시가 매수 · 손절 1 ATR · 장 마감 정리 (분봉으로 판정)."""
    g = m1[(m1.index.normalize() == day) & (m1.index >= day + pd.Timedelta(hours=9, minutes=35))] if m1 is not None and len(m1) else pd.DataFrame()
    if g.empty:
        return None
    e = float(g["open"].iloc[0])
    stop = e - RULE["stop_atr"] * atr
    L = g["low"].to_numpy()
    hit = np.nonzero(L <= stop)[0]
    done = g.index[-1].strftime("%H:%M") >= "15:59"
    if len(hit):
        j = int(hit[0])
        px, out, sell_ts = (min(stop, float(g["open"].iloc[j])) if j > 0 else stop), "STOP", g.index[j] + pd.Timedelta(minutes=1)
    elif done:
        px, out, sell_ts = float(g["close"].iloc[-1]), "CLOSE", g.index[-1] + pd.Timedelta(minutes=1)
    else:
        px, out, sell_ts = float(g["close"].iloc[-1]), "OPEN", None
    return {"entry": round(e, 4), "stop": round(stop, 4), "last": round(px, 4), "out": out, "buy_ts": str(g.index[0])[:16],
            "sell_ts": str(sell_ts)[:16] if sell_ts is not None else None, "gross": round((px / e - 1) * 100, 3),
            "low": round(float(L.min()), 4), "high": round(float(g["high"].max()), 4)}


def signal(day: pd.Timestamp, fr: dict) -> dict:
    """그 날(뉴욕 날짜) ORB 신호. {spy_up, cands: [...], pick: {...} | None, reason}"""
    day = pd.Timestamp(day).normalize()
    spy = (fr.get("SPY") or {}).get("agg")
    if spy is None or day not in spy.index:
        return {"day": str(day.date()), "spy_up": None, "cands": [], "pick": None, "reason": "SPY 첫 5분봉 없음 (장 시작 전 · 휴장 · 데이터 대기)"}
    spy_up = bool(spy.loc[day, "c"] > spy.loc[day, "o"])
    cands = []
    for t, d in fr.items():
        a = (d or {}).get("agg")
        if t == "SPY" or a is None or day not in a.index:
            continue
        prev = a[a.index < day]["v"].iloc[-RULE["look"]:]
        if len(prev) < 10 or prev.mean() <= 0:
            continue
        b = a.loc[day]
        rv = float(b["v"] / prev.mean())
        atr = _atr14((d or {}).get("daily"), day)
        bull = bool(b["c"] > b["o"])
        pc = _prev_close((d or {}).get("daily"), day)
        gap = round((float(b["o"]) / pc - 1) * 100, 2) if pc else None
        ok = bool(bull and b["o"] >= RULE["price_min"] and atr and rv >= RULE["rvol_min"] and gap is not None)
        cands.append({"t": t, "rvol": round(rv, 2), "gap": gap, "o": float(b["o"]), "c": float(b["c"]), "atr": atr, "bull": bull, "ok": ok})
    # 조건 통과 종목이 위로 · 그 안에서 갭 큰 순 (같으면 거래량 배수 큰 순)
    cands.sort(key=lambda c: (not c["ok"], -(c["gap"] if c["gap"] is not None else -99), -c["rvol"]))
    pick, reason = None, ""
    if RULE["spy_up"] and not spy_up:
        reason = "오늘은 쉼 — SPY 첫 5분봉이 음봉 (시장 역풍)"
    else:
        ok = [c for c in cands if c["ok"]]
        if not ok:
            reason = "오늘은 쉼 — 조건(첫 5분 양봉 · 거래량 1.5배 이상)을 통과한 종목 없음"
        else:
            c = ok[0]
            tr = _trade(fr[c["t"]].get("m1"), day, c["atr"])
            pick = {**c, **(tr or {"entry": None})}
            reason = f"{c['t']} 매수 (어제보다 {c['gap']:+.1f}% 높게 시작 · 후보 중 가장 큼 · 거래량 평소의 {c['rvol']:.1f}배)" if tr else f"{c['t']} 선택 — 09:35 분봉 대기"
    return {"day": str(day.date()), "spy_up": spy_up, "cands": cands, "pick": pick, "reason": reason}


def ny_now() -> pd.Timestamp:
    return pd.Timestamp.now(tz=NY).tz_localize(None)


_HIST: dict = {"day": None, "fr": None}
_TODAY: dict = {"t": 0.0, "v": None, "sig": None}


def _hist_today(day: pd.Timestamp) -> dict:
    """오늘 이전 기록 (하루 한 번 받음)."""
    if _HIST["day"] != day or not _HIST["fr"]:
        fr = frames()
        for v in fr.values():                          # 오늘 것은 빼고 보관 (오늘은 따로 1분마다)
            if v["m1"] is not None and len(v["m1"]):
                v["m1"] = v["m1"][v["m1"].index.normalize() < day]
            v["agg"] = v["agg"][v["agg"].index < day]
        _HIST.update(day=day, fr=fr)
    return _HIST["fr"]


def today(max_age: float = 60) -> dict:
    """지금(뉴욕 시각) 상태 — {phase: before|holding|done|closed, sig, now}."""
    now = ny_now()
    day = now.normalize()
    if time.time() - _TODAY["t"] < max_age and _TODAY["v"] and _TODAY["v"]["now"][:10] == str(day.date()):
        return _TODAY["v"]
    hm = now.hour * 100 + now.minute
    if now.weekday() >= 5:
        out = {"phase": "closed", "sig": None, "now": str(now)[:16]}
    elif hm < 936:
        out = {"phase": "before", "sig": None, "now": str(now)[:16]}
    else:
        hist = _hist_today(day)
        sig = _TODAY.get("sig") if (_TODAY.get("sig") or {}).get("day") == str(day.date()) else None
        if sig is None:                                 # 오늘 첫 5분으로 종목 고르기 (하루 한 번)
            r, _ = DT.gather({t: (_m1_today, t) for t in hist}, 30)
            fr = {t: {**v, "m1": r.get(t), "agg": pd.concat([v["agg"], agg(r.get(t))])} for t, v in hist.items()}
            sig = signal(day, fr)
        elif sig.get("pick"):                           # 이후엔 고른 종목만 새로 받아 손익 갱신
            t = sig["pick"]["t"]
            tr = _trade(_m1_today(t), day, sig["pick"]["atr"])
            if tr:
                sig = {**sig, "pick": {**sig["pick"], **tr}}
        _TODAY["sig"] = sig
        if sig["spy_up"] is None:
            phase = "closed" if hm >= 1000 else "before"
        elif sig["pick"] and sig["pick"].get("out") == "OPEN":
            phase = "holding"
        else:
            phase = "done"
        out = {"phase": phase, "sig": sig, "now": str(now)[:16]}
    _TODAY.update(t=time.time(), v=out)
    return out


# ───────────────────────────── 매일 자동 갱신 (dt_long.update 가 호출) ─────────────────────────────
def replay(days: int = 5, log=print) -> list[dict]:
    """최근 days 거래일을 5분봉으로 다시 판정 → 끝난 거래 목록 (export 와 같은 형태 · live=True)."""
    fr = frames()
    spy = fr["SPY"]["agg"]
    out = []
    today_ny = ny_now().normalize()
    for d in [x for x in spy.index if x < today_ny or ny_now().hour >= 16][-days:]:
        s = signal(d, fr)
        p = s.get("pick")
        if p and p.get("out") in ("STOP", "CLOSE"):
            out.append({"d": s["day"], "t": p["t"], "buy_ts": p["buy_ts"], "sell_ts": p["sell_ts"], "buy": p["entry"], "sell": p["last"],
                        "stop": p["stop"], "atr": round(p["atr"], 4), "rvol": p["rvol"], "gap": p.get("gap"), "out": p["out"], "gross": p["gross"], "live": True})
    log(f"🇺🇸 ORB 최근 {days}일 재현: {len(out)}건")
    return out


def update(days: int = 5, log=print) -> int:
    """data/us_orb.json 에 최근 거래 이어 붙이기 + 💰 모의 투자 미국 행 갱신."""
    new = replay(days, log)
    js = load() or {"rule": RULE, "trades": []}
    have = {t["d"] for t in js.get("trades", []) if not t.get("live")}
    new = [t for t in new if t["d"] not in have]
    cut = min((t["d"] for t in new), default=None)
    if cut:
        js["trades"] = sorted([t for t in js.get("trades", []) if not (t.get("live") and t["d"] >= cut)] + new, key=lambda t: t["d"])
        js["live_from"] = js.get("live_from") or cut
        js["asof"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        OUT.write_text(json.dumps(js, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        _CACHE["mtime"] = None
    try:
        from . import dt_sim as SIM
        SIM.replace_rows("us", [sim_row(t) for t in js.get("trades", [])], log=log)
    except Exception as e:  # noqa: BLE001
        log(f"모의 투자 미국 갱신 실패: {e}")
    return len(new)


def my_rt() -> float:
    """⚙️ 설정의 내 미국 왕복 비용 %."""
    from . import costs as CS
    return float(CS.pct("us"))


def period_info(trades: list[dict] | None = None, rt: float | None = None) -> dict:
    """성과 카드용: '과거 N년 시작 ~ 끝 · 거래일 수' + 기간을 4등분했을 때 수익 난 구간 수 (한국·코인 카드와 같은 형식)."""
    js = load()
    trades = trades if trades is not None else js.get("trades", [])
    if not trades:
        return {"label": "", "quarters": None}
    rt = my_rt() if rt is None else rt
    d0 = ((js.get("period") or [None])[0] or trades[0]["d"])[:10]
    d1 = trades[-1]["d"][:10]
    yrs = (pd.Timestamp(d1) - pd.Timestamp(d0)).days / 365.25
    ny = max(1, round(yrs))
    nd = js.get("n_days") or n_days(trades)
    q = np.array_split(np.array([t["gross"] - rt for t in trades]), 4)
    good = sum(1 for x in q if len(x) and x.mean() > 0)
    return {"label": f"과거 {ny}년 {d0} ~ {d1} · {nd}거래일", "quarters": good, "years": yrs}


# 규칙을 고를 때 본 데이터의 시작일 (Polygon 2년). 그 전은 규칙이 '못 본' 기간 = 진짜 검증 구간.
SEL_FROM = "2024-12-16"


def check(trades: list[dict] | None = None, rt: float | None = None) -> dict | None:
    """장기 검증: 규칙을 고른 기간 vs 그 전(못 본 기간) 거래당 수익. 못 본 기간이 1년 미만이면 None."""
    trades = trades if trades is not None else load().get("trades", [])
    rt = my_rt() if rt is None else rt
    oos = [t for t in trades if t["d"] < SEL_FROM]
    ins = [t for t in trades if t["d"] >= SEL_FROM]
    if len(oos) < 100 or not ins:
        return None
    a, b = stats(oos, rt), stats(ins, rt)
    return {"oos": a, "ins": b, "oos_from": oos[0]["d"][:4], "oos_to": oos[-1]["d"][:4], "ok": a["avg"] > 0}


def verdict(trades: list[dict] | None = None) -> dict:
    """내 비용으로 이 전략이 버는지. {rt, be, ok, st, chk} — 못 본 기간에서 손해면 ok=False (참고용)."""
    trades = trades if trades is not None else load().get("trades", [])
    rt = my_rt()
    be = breakeven_rt(trades)
    st = stats(trades, rt, n_days=n_days(trades))
    chk = check(trades, rt)
    ok = bool(be is not None and rt < be * 0.8) and (chk is None or chk["ok"])
    return {"rt": rt, "be": be, "ok": ok, "st": st, "chk": chk}


def ref_note(v: dict) -> str:
    """장기 검증에서 실패했을 때 붙이는 한 줄 (HTML 없음). 통과면 빈 문자열."""
    c = v.get("chk")
    if not c or c["ok"]:
        return ""
    return (f"참고용 — 규칙을 고를 때 안 본 {c['oos_from']}~{c['oos_to']}년에는 내 비용 {v['rt']:.2f}%를 빼고 "
            f"거래당 {c['oos']['avg']:+.2f}%로 손해였어요 (최근 2년 {c['ins']['avg']:+.2f}%)")


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["update"]:
        update()
    else:
        print(json.dumps(today(), ensure_ascii=False, default=str)[:2000])

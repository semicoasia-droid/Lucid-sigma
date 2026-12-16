"""📊 단타 성적표 — ① 실시간 추천 기록 + 결과 추적, ② 과거 재현(백테스트).

① 라이브 기록: day_picks 가 실시간 세션에서 낸 🟢/🟡 계획을 (날짜, 종목, 셋업) 당 1번 전역 저장소에 기록한다.
   저장: userstore 의 저수준 _read/_write 를 시스템 사용자 "sys:dtlog" 로 호출 (현재 사용자를 바꾸지 않음), 필드 "dt_log",
   최근 3,000건. resolve_open() 이 1분봉으로 결과(T1/T2/STOP/TIME/NOFILL)를 판정한다 (60초 간격 제한).
② 과거 재현: 같은 evaluate() 규칙을 과거 1분봉에 '그 시각까지의 봉만' 넘겨 5분(코인 10분)마다 돌리고, 같은 simulate() 로 결과를 낸다.
   python -m bottomfinder.daytrade_track backtest  → data/dt_backtest.json  (GitHub Actions 에서도 그대로 실행 가능)
   python -m bottomfinder.daytrade_track resolve   → 열린 라이브 기록 결과 판정

결과 판정 규칙 (라이브·재현 공통, 보수적)
- 🟢/🟡 계획 기록 후 30분 안에 진입가를 터치해야 체결 (갭으로 넘으면 그 봉 시가에 체결). 그 전에 손절가가 먼저 나오면 NOFILL.
- 체결 봉에서 손절가도 터치했으면 STOP. 한 봉에서 손절·목표가 동시에 나오면 STOP 으로 본다.
- T1(1R) 도달 → 절반 익절 + 나머지 손절을 본전으로. 이후 T2 도달 → 나머지 익절(T2), 본전 이탈 → T1, 시간 초과 → T1(종가 청산).
- 체결 후 30분 안에 T1 못 가면 그 봉 종가로 정리(TIME). 장 마감(한국 15:20 · 미국 15:55) 전에 정리.
- R 은 왕복 비용 차감: 한국 0.25% (세금·수수료·슬리피지), 미국 0.05%, 코인 0.15%.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import daytrade_data as DT
from . import userstore as US

ROOT = Path(__file__).resolve().parent.parent
BT_PATH = ROOT / "data" / "dt_backtest.json"
SYS_USER, FIELD, CAP = "sys:dtlog", "dt_log", 3000
COST_PCT = DT.COST_PCT
TRIGGER_WIN, TIME_STOP, HOLD_MAX = 30, None, 120          # 분 (시간 손절 없음 · 최대 2시간 보유)
SESSION_END = {"kr": (15, 20), "us": (15, 55)}
OUTCOME_KO = {"open": "진행 중", "T1": "1차 목표", "T2": "2차 목표", "SIG": "매도 신호", "STOP": "손절", "TIME": "시간 정리", "NOFILL": "미체결"}

# ---------------------------------------------------------------------------
# 결과 판정 (공통)
# ---------------------------------------------------------------------------


def session_end(market: str, d: date) -> pd.Timestamp:
    if market == "crypto":
        return pd.Timestamp(d) + pd.Timedelta(days=1, minutes=max(HOLD_MAX, 480) + TRIGGER_WIN)   # ✅ 코인은 최대 8시간
    h, m = SESSION_END.get(market, (16, 0))
    return pd.Timestamp(d) + pd.Timedelta(hours=h, minutes=m)


def simulate(plan: dict, bars: pd.DataFrame, t0: pd.Timestamp, market: str, end_ts: pd.Timestamp, final: bool = True) -> dict:
    """plan(entry/stop/t1/t2/side/status) 을 t0 이후 1분봉으로 판정. final=False 면 미결은 'open'."""
    long = plan.get("side", "long") == "long"
    sig_exit = plan.get("exit") == "vwap" and plan.get("side", "long") == "long"   # ✅ 매도 신호 청산 (목표가 없음)
    e, s = float(plan["entry"]), float(plan["stop"])
    t1 = float(plan["t1"]) if plan.get("t1") is not None else e * 1e9
    t2 = float(plan["t2"]) if plan.get("t2") is not None else t1
    R = abs(e - s)
    hold = int(plan.get("hold") or DT.exit_rule(market)["hold"])     # 시장별 최대 보유(분)
    out = {"outcome": "open", "triggered": False, "trigger_time": None, "exit_price": None, "r_multiple": None,
           "mfe_r": None, "mae_r": None}
    if not R or bars is None or bars.empty:
        return out if not final else {**out, "outcome": "NOFILL"}
    cost_r = COST_PCT.get(market, 0.1) / 100 * e / R
    sgn = 1 if long else -1
    sell_at = DT.vwap_sell_times(bars[bars.index < end_ts]) if sig_exit and bars is not None and not bars.empty else set()
    b = bars[(bars.index > t0) & (bars.index < end_ts)]
    fill = fill_ts = None
    t1_hit = False
    mfe = mae = 0.0
    half = 0.0

    def done(outcome, exit_px, r, at=None):
        return {**out, "outcome": outcome, "triggered": fill is not None,
                "trigger_time": str(fill_ts) if fill_ts is not None else None,
                "fill_price": None if fill is None else round(float(sgn * fill), 8),
                "exit_time": None if at is None or fill is None else str(at),
                "exit_price": None if exit_px is None else float(exit_px),
                "r_multiple": None if r is None else round(float(r) - (cost_r if fill is not None else 0), 3),
                "mfe_r": round(float(mfe), 2) if fill is not None else None,
                "mae_r": round(float(mae), 2) if fill is not None else None}

    for ts, o, h, l, c in zip(b.index, b["open"].to_numpy(), b["high"].to_numpy(), b["low"].to_numpy(), b["close"].to_numpy()):
        hi, lo = (h, l) if long else (-l, -h)            # 숏은 부호를 뒤집어 롱처럼 처리
        E, S, T1, T2, O, C = sgn * e, sgn * s, sgn * t1, sgn * t2, sgn * o, sgn * c
        if fill is None:
            if ts > t0 + pd.Timedelta(minutes=TRIGGER_WIN):
                return done("NOFILL", None, None)
            if hi >= E:
                fill, fill_ts = max(E, O), ts
                if lo <= S:                               # 체결 봉에서 손절가도 터치 → 보수적으로 STOP
                    mae = (lo - fill) / R
                    return done("STOP", sgn * min(S, fill), (min(S, fill) - fill) / R, ts)
                mfe, mae = max(0.0, (hi - fill) / R), min(0.0, (lo - fill) / R)
                continue
            if lo <= S:
                return done("NOFILL", None, None)         # 진입 전에 손절선 이탈 → 계획 무효
            continue
        mfe, mae = max(mfe, (hi - fill) / R), min(mae, (lo - fill) / R)
        if sig_exit:
            if lo <= S:
                px_ = min(S, O)
                return done("STOP", sgn * px_, (px_ - fill) / R, ts)
            if ts in sell_at and C > fill * (1 + COST_PCT.get(market, 0.1) / 100):
                return done("SIG", sgn * C, (C - fill) / R, ts)
            if ts >= fill_ts + pd.Timedelta(minutes=hold):
                return done("TIME", sgn * C, (C - fill) / R, ts)
            continue
        if not t1_hit:
            if lo <= S:
                px_ = min(S, O)
                return done("STOP", sgn * px_, (px_ - fill) / R, ts)
            if hi >= T1 and abs(t2 - t1) < 1e-12:            # 목표 1개 = 전량 익절
                return done("T1", sgn * T1, (T1 - fill) / R, ts)
            if hi >= T1:
                t1_hit, half = True, 0.5 * (T1 - fill) / R
                if hi >= T2:
                    return done("T2", sgn * T2, half + 0.5 * (T2 - fill) / R, ts)
                continue
            if ts >= fill_ts + pd.Timedelta(minutes=TIME_STOP or hold):
                return done("TIME", sgn * C, (C - fill) / R, ts)
        else:
            if lo <= fill:
                return done("T1", sgn * fill, half, ts)
            if hi >= T2:
                return done("T2", sgn * T2, half + 0.5 * (T2 - fill) / R, ts)
            if ts >= fill_ts + pd.Timedelta(minutes=hold):
                return done("T1", sgn * C, half + 0.5 * (C - fill) / R, ts)
    if not final:
        o2 = {**out, "triggered": fill is not None, "trigger_time": str(fill_ts) if fill_ts is not None else None}
        if fill is not None:
            o2.update(mfe_r=round(float(mfe), 2), mae_r=round(float(mae), 2))
        return o2
    if fill is None:
        return done("NOFILL", None, None)
    last = sgn * float(b["close"].iloc[-1])
    if t1_hit:
        return done("T1", sgn * last, half + 0.5 * (last - fill) / R, b.index[-1])
    return done("TIME", sgn * last, (last - fill) / R, b.index[-1])


def _risk_pct(t: dict) -> float | None:
    try:
        if t.get("risk_pct"):
            return float(t["risk_pct"])
        if t.get("stop") is not None and t.get("entry"):
            return abs(float(t["entry"]) - float(t["stop"])) / float(t["entry"]) * 100
    except Exception:  # noqa: BLE001
        pass
    return None


def net_r(t: dict, cs: dict | None = None) -> float:
    """기록된 R(신호용 기준 비용 COST_PCT 를 뺀 값)을 '내 실제 비용'(costs.py · ⚙️ 설정) 기준으로 다시 계산."""
    from . import costs as CS
    r = float(t["r_multiple"])
    mk = t.get("market")
    rp = _risk_pct(t)
    if rp:
        r -= (CS.pct(mk, cs) - COST_PCT.get(mk, 0.1)) / rp
    return r


def stats(trades: list[dict]) -> dict:
    """n(체결), win(T1 이상 도달 비율), avg_r(=기대값), pf, t2, nofill, maxdd(R), total_r — 모두 '내 실제 비용'(⚙️ 설정)을 뺀 값."""
    from . import costs as CS
    cs = CS.settings()
    allc = len(trades)
    tr = [t for t in trades if t.get("triggered") and t.get("r_multiple") is not None]
    n = len(tr)
    if not n:
        return {"n": 0, "signals": allc, "nofill": (sum(t.get("outcome") == "NOFILL" for t in trades) / allc) if allc else None}
    r = np.array([net_r(t, cs) for t in tr], dtype=float)
    win = float((r > 0).sum()) / n                          # 비용 빼고 수익으로 끝난 비율
    pos, neg = r[r > 0].sum(), -r[r < 0].sum()
    eq = np.cumsum(r)
    dd = float((np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])).max())
    # 실제 매수가 → 실제 매도가(목표가·손절가·시간 정리 가격) 수익률(%) — 수수료 포함. 투자금 대비라 이해하기 쉽다.
    pc = []
    for t in tr:
        try:
            e, x = float(t.get("fill_price") or t["entry"]), float(t["exit_price"])   # 실제 체결가 기준 (갭으로 위에서 체결되면 계획가와 다름)
            sg = 1 if t.get("side", "long") == "long" else -1
            pc.append(sg * (x / e - 1) * 100 - CS.pct(t.get("market"), cs))
        except Exception:  # noqa: BLE001
            pass
    pct = {}
    if pc and len(pc) == n:
        p = np.array(pc)

        pct = {"avg_pct": round(float(p.mean()), 3),
               "win_pct": round(float(p[p > 0].mean()), 3) if (p > 0).any() else None,
               "loss_pct": round(float(p[p <= 0].mean()), 3) if (p <= 0).any() else None}
    # 하루 기준: 그날 나온 ✅ 를 같은 돈으로 나눠 모두 샀다면 그날 번 날인지 (거래 1건이 아니라 '하루'를 한 판으로 본다)
    #   실제 매수·매도가가 있으면 그 수익률, 없으면(1년 재현 기록) R × 손절폭(%) 로 근사
    byday: dict = {}
    for t in tr:
        x = None
        try:
            if t.get("entry") is not None and t.get("exit_price") is not None:
                x = (1 if t.get("side", "long") == "long" else -1) * (float(t["exit_price"]) / float(t.get("fill_price") or t["entry"]) - 1) * 100 - CS.pct(t.get("market"), cs)
            elif _risk_pct(t):
                x = net_r(t, cs) * _risk_pct(t)
        except Exception:  # noqa: BLE001
            x = None
        if x is not None:
            byday.setdefault(str(t.get("date") or str(t.get("ts", ""))[:10]), []).append(x)
    if byday:
        dm = np.array([np.mean(v) for v in byday.values()])
        pct.update(days=len(dm), day_win=round(float((dm > 0).mean()), 3), day_avg_pct=round(float(dm.mean()), 3),
                   day_best=round(float(dm.max()), 2), day_worst=round(float(dm.min()), 2))
    return {**pct, "n": n, "signals": allc, "win": round(win, 3), "avg_r": round(float(r.mean()), 3),
            "pf": round(float(pos / neg), 2) if neg > 0 else None, "t2": round(sum(t["outcome"] == "T2" for t in tr) / n, 3),
            "stop": round(sum(t["outcome"] == "STOP" for t in tr) / n, 3),
            "nofill": round(sum(t.get("outcome") == "NOFILL" for t in trades) / allc, 3) if allc else None,
            "maxdd": round(dd, 2), "total_r": round(float(r.sum()), 2)}


# ---------------------------------------------------------------------------
# ① 라이브 기록 (전역 저장소 — 시스템 사용자 sys:dtlog)
# ---------------------------------------------------------------------------

_lock = threading.Lock()
_cache: dict = {"t": 0.0, "v": None}
_last_resolve = [0.0]


def _raw_read() -> list:
    v = US._read(SYS_USER, FIELD, [])  # noqa: SLF001 — 현재 사용자를 바꾸지 않고 시스템 사용자로 직접
    return v if isinstance(v, list) else []


def _raw_write(v: list):
    US._write(SYS_USER, FIELD, v)  # noqa: SLF001


def load_log(max_age: float = 30) -> list[dict]:
    if _cache["v"] is not None and time.time() - _cache["t"] < max_age:
        return list(_cache["v"])
    try:
        v = _raw_read()
    except Exception:  # noqa: BLE001
        v = _cache["v"] or []
    _cache.update(t=time.time(), v=v)
    return list(v)


def _save(items: list[dict]) -> bool:
    if len(items) > CAP:   # ✅ 확실 추천 기록은 실제 성적 누적이라 절대 버리지 않고, 나머지(🟢/🟡)만 오래된 것부터 줄인다
        others = [i for i, x in enumerate(items) if not x.get("sure")]
        drop = set(others[:max(0, len(items) - CAP)])
        items = [x for i, x in enumerate(items) if i not in drop]
    try:
        _raw_write(items)
        _cache.update(t=time.time(), v=items)
        return True
    except Exception:  # noqa: BLE001
        return False


FEATURES = ("rvol", "ext", "trend", "chg", "gap", "vw_slope", "bias", "hm", "risk_pct", "rr", "atr5", "vwap", "price", "hod", "lod",
            "value", "crowd", "n_setups", "net_rr")


def _features(p: dict) -> dict:
    """신호 순간의 특징 — 나중에 조건을 다시 찾거나 자동매매 규칙을 검증할 때 쓴다 (숫자는 소수 4자리)."""
    out = {}
    for k in FEATURES:
        v = p.get(k)
        if isinstance(v, bool) or v is None or isinstance(v, str):
            out[k] = v
        else:
            try:
                out[k] = round(float(v), 4)
            except (TypeError, ValueError):
                pass
    return out


def _lag_s(bt: pd.Timestamp, market: str | None) -> float | None:
    """봉 시각(시장 현지 · 봉 시작) → 지금까지 초. 1분봉이면 60초는 봉이 닫히는 데 걸린 시간."""
    try:
        tz = {"kr": "Asia/Seoul", "us": "America/New_York"}.get(market or "", "Asia/Seoul")
        b = pd.Timestamp(bt)
        b = b.tz_localize(tz) if b.tzinfo is None else b
        return round((pd.Timestamp.now(tz="UTC") - b.tz_convert("UTC")).total_seconds(), 1)
    except Exception:  # noqa: BLE001
        return None


def log_picks(picks: list[dict]) -> int:
    """🟢/🟡 계획을 (날짜, 종목, 셋업) 당 1번 기록. 추가된 개수."""
    try:
        with _lock:
            items = load_log(0)
            have = {x.get("id") for x in items}
            seen_day = {(x.get("date"), x.get("ticker")) for x in items}           # 같은 날 같은 종목이 이미 기록됐는지
            seen_sure = {(x.get("date"), x.get("ticker")) for x in items if x.get("sure")}
            fx = None
            if any(p.get("market") == "us" for p in picks):
                from . import costs as CS
                fx = CS.usdkrw()
            add = 0
            for p in picks:
                if p.get("status") not in ("go", "wait") or "entry" not in p:
                    continue
                bt = pd.Timestamp(p.get("bar_time") or DT.now_kst().replace(tzinfo=None))
                key = DT.setup_key(p.get("setup"))
                pid = f"{bt.date()}|{p['ticker']}|{key}"
                if pid in have:
                    continue
                have.add(pid)
                add += 1
                dk = (str(bt.date()), p["ticker"])
                first, first_sure = dk not in seen_day, bool(p.get("sure")) and dk not in seen_sure
                seen_day.add(dk)
                if p.get("sure"):
                    seen_sure.add(dk)
                items.append({"id": pid, "date": str(bt.date()), "time": bt.strftime("%H:%M"), "ts": str(bt),
                              "market": p.get("market"), "ticker": p["ticker"], "name": p.get("name"), "setup": p.get("setup"),
                              "setup_key": key, "side": p.get("side", "long"), "entry": p["entry"], "stop": p["stop"],
                              "t1": p["t1"], "t2": p["t2"], "hold": p.get("hold"), "score": p.get("score"), "grade": p.get("grade"), "sure": bool(p.get("sure")), "crowd": p.get("crowd"),
                              "status_at_log": p.get("status"), "triggered": False, "trigger_time": None, "outcome": "open",
                              "exit_price": None, "r_multiple": None, "mfe_r": None, "mae_r": None, "resolved_at": None,
                              "logged_at": DT.now_kst().strftime("%Y-%m-%d %H:%M:%S"),
                              # ↓ 자동매매용 데이터 (2026-12-12~): 신호 순간의 특징 · 지연 · 중복 · 환율
                              "first": first, "first_sure": first_sure,     # 같은 날 같은 종목의 첫 기록인지 (실제로는 한 번만 삼)
                              "lag_s": _lag_s(bt, p.get("market")),         # 봉 시각 → 기록까지 걸린 초 (데이터 지연 + 계산 시간)
                              "fx": fx if p.get("market") == "us" else None,  # 기록 순간 원/달러
                              "f": _features(p)})
            if add:
                _save(items)
            return add
    except Exception:  # noqa: BLE001
        return 0


def _day_bars(ticker: str, market: str, d: date) -> pd.DataFrame:
    """그 날의 1분봉 (오늘이면 today_bars, 과거면 Yahoo 1m / 바이낸스)."""
    tb = DT.today_bars(ticker)
    if tb and tb.get("session_date") == d:
        return tb["df"]
    if market == "crypto":
        df = _bn_range(DT.resolve(ticker)["coin"], d, d + timedelta(days=2))
        return df
    if market == "kr":
        df = DT._naver_minutes("item", DT.resolve(ticker)["code"], d)  # noqa: SLF001
        if len(df):
            return DT._tag_kr(df)  # noqa: SLF001
    df = _yahoo_1m_days(ticker, d, d + timedelta(days=1), prepost=(market == "us"))
    if df.empty:
        return df
    df = df[df.index.date == d]
    return DT._tag_us(df) if market == "us" else DT._tag_kr(df)  # noqa: SLF001


def resolve_open(force: bool = False, min_gap: float = 60) -> int:
    """열린 기록의 결과 판정 (60초 간격 제한). 판정 완료 개수."""
    if not force and time.time() - _last_resolve[0] < min_gap:
        return 0
    _last_resolve[0] = time.time()
    try:
        with _lock:
            items = load_log(0)
            opens = [x for x in items if x.get("outcome") == "open"]
            if not opens:
                return 0
            groups: dict = {}
            for x in opens:
                groups.setdefault((x["ticker"], x["market"], x["date"]), []).append(x)
            done = 0
            for (tk, mk, ds), xs in groups.items():
                d = date.fromisoformat(ds)
                try:
                    bars = _day_bars(tk, mk, d)
                except Exception:  # noqa: BLE001
                    continue
                end = session_end(mk, d)
                tz = {"kr": "Asia/Seoul", "us": "America/New_York"}.get(mk, "UTC")
                now_local = pd.Timestamp.now(tz=tz).tz_localize(None)
                final = now_local > end + pd.Timedelta(minutes=5) or (now_local.date() - d).days >= 1 and mk != "crypto"
                if mk == "crypto":
                    final = now_local > end
                for x in xs:
                    res = simulate(x, bars, pd.Timestamp(x["ts"]), mk, end, final=final)
                    x.update(res)
                    try:   # 비용 빼기 전 수익률 (%) — 비용은 볼 때 적용 (costs.py)
                        if x.get("triggered") and x.get("exit_price") is not None:
                            sg = 1 if x.get("side", "long") == "long" else -1
                            x["gross_pct"] = round(sg * (float(x["exit_price"]) / float(x.get("fill_price") or x["entry"]) - 1) * 100, 4)
                    except Exception:  # noqa: BLE001
                        pass
                    if res["outcome"] != "open":
                        x["resolved_at"] = DT.now_kst().strftime("%Y-%m-%d %H:%M:%S")
                        done += 1
                    elif final and bars is not None and bars.empty and (now_local.date() - d).days > 3:
                        x.update(outcome="NOFILL", resolved_at=DT.now_kst().strftime("%Y-%m-%d %H:%M:%S"))
                        done += 1
            _save(items)
        if done:
            _health_notify()
        return done
    except Exception:  # noqa: BLE001
        return 0


# ✅ 실제 성적 감시: 실제 기록이 과거 1년 성적보다 크게 나쁘면 화면에 경고 + 휴대폰 알림(고장 알림 켠 사람 ·  시장마다 1주일에 1번)
HEALTH_MIN_N, HEALTH_MIN_DAYS, HEALTH_DROP, HEALTH_GAP_DAYS = 10, 5, 0.15, 7
# 시장별 지금 ✅ 규칙을 쓰기 시작한 날 — 그 전 기록(다른 규칙)으로는 판단하지 않는다. 규칙을 바꾸면 이 날짜도 바꿀 것.
SURE_SINCE = {"kr": "2026-12-05", "us": "2026-12-11", "crypto": "2026-12-11"}
MK_NAME = {"kr": "한국", "us": "미국", "crypto": "코인"}


def live_health(items: list[dict] | None = None) -> list[dict]:
    """시장별 ✅ 실제 성적이 과거 성적보다 크게 나쁜지. [{market, n, win, avg_r, bt_win, why}]"""
    items = load_log() if items is None else items
    items = [x for x in items if str(x.get("date") or "") >= SURE_SINCE.get(x.get("market"), "9999")]
    out = []
    for mk, a in (live_summary(items).get("sure_by_market") or {}).items():
        rule = dict(DT.SURE_RULE.get(mk) or {})
        try:   # 과거 성적도 같은 비용(내 실제 비용) 기준으로 맞춰 비교 — 비용 설정만 바꿨는데 경고가 뜨지 않게
            from . import dt_sim as _SIM
            rs = _SIM.rule_stats(mk)
            if rs and rule:
                rule["win"] = rs["win"]
        except Exception:  # noqa: BLE001
            pass
        n, w, ar = a.get("n") or 0, a.get("win"), a.get("avg_r")
        days = len({x.get("date") for x in items if x.get("market") == mk and x.get("sure") and x.get("triggered")})
        if n < HEALTH_MIN_N or days < HEALTH_MIN_DAYS or w is None or not rule:
            continue
        why = []
        if w < rule["win"] - HEALTH_DROP:
            why.append(f"승률 {w * 100:.0f}% ({DT.long_period(mk)} {rule['win'] * 100:.0f}%)")
        if n >= 15 and ar is not None and ar < 0:
            why.append(f"평균 손익이 손해 ({ar:+.2f}R)")
        if why:
            out.append({"market": mk, "n": n, "win": w, "avg_r": ar, "bt_win": rule["win"], "why": " · ".join(why)})
    return out


def _health_notify():
    try:
        bad = live_health()
        if not bad:
            return
        sent = US._read(SYS_USER, "dt_health_sent", {}) or {}  # noqa: SLF001
        sent = sent if isinstance(sent, dict) else {}
        now = time.time()
        from . import notify as NT
        changed = False
        for b in bad:
            if now - float(sent.get(b["market"]) or 0) < HEALTH_GAP_DAYS * 86400:
                continue
            msg = (f"⚠️ <b>단타 ✅ {MK_NAME.get(b['market'], b['market'])} 성적 경고</b>\n실제 {b['n']}번 거래 · {b['why']}\n"
                   "과거 재현 성적보다 크게 나빠요. 조건을 다시 점검하기 전까지는 투자금을 줄이세요.")
            if NT.phone(msg):
                sent[b["market"]] = now
                changed = True
        if changed:
            US._write(SYS_USER, "dt_health_sent", sent)  # noqa: SLF001
    except Exception:  # noqa: BLE001
        pass


def resolve_async():
    """화면을 막지 않게 백그라운드로."""
    if time.time() - _last_resolve[0] < 60:
        return
    threading.Thread(target=resolve_open, daemon=True).start()


def sure_once(xs: list[dict]) -> list[dict]:
    """✅ 기록 중 '같은 날 같은 종목은 처음 1번만' — 실제 계좌는 이미 산 종목을 셋업이 달라도 또 사지 않는다
    (2026-12-09 CHWY 가 셋업만 바꿔 5번 기록돼 성적이 부풀려진 문제)."""
    seen, out = set(), []
    for x in sorted(xs, key=lambda x: str(x.get("ts", ""))):
        k = (x.get("date"), x.get("ticker"))
        if k in seen:
            continue
        seen.add(k)
        out.append(x)
    return out


def live_summary(items: list[dict] | None = None) -> dict:
    items = load_log() if items is None else items
    res = [x for x in items if x.get("outcome") not in (None, "open")]
    _sr = [x for x in res if x.get("sure")]
    sure = [x for x in _sr if not x.get("triggered")] + sure_once([x for x in _sr if x.get("triggered")])   # 체결된 것 중 종목·날짜당 첫 번째만
    out = {"all": stats(res), "sure": stats(sure), "n_logged": len(items), "n_open": sum(x.get("outcome") == "open" for x in items),
           "n_sure_dup": sum(1 for x in res if x.get("sure")) - len(sure),
           "by_setup": {}, "by_market": {}, "by_grade": {},
           "sure_by_market": {mk: stats([x for x in sure if x.get("market") == mk])
                              for mk in sorted({x.get("market") for x in res if x.get("sure") and x.get("market")})}}
    for k, f in (("by_setup", "setup_key"), ("by_market", "market"), ("by_grade", "grade")):
        keys = sorted({x.get(f) for x in res if x.get(f)})
        out[k] = {kk: stats([x for x in res if x.get(f) == kk]) for kk in keys}
    tr = sorted([x for x in res if x.get("triggered") and x.get("r_multiple") is not None], key=lambda x: x.get("ts", ""))
    out["equity"] = list(np.round(np.cumsum([net_r(x) for x in tr]), 2)) if tr else []
    return out


# ---------------------------------------------------------------------------
# ② 과거 재현 (백테스트)
# ---------------------------------------------------------------------------

KR_FALLBACK = ["005930.KS", "000660.KS", "373220.KS", "207940.KS", "005380.KS", "000270.KS", "068270.KS", "035420.KS",
               "035720.KS", "105560.KS", "055550.KS", "012450.KS", "042660.KS", "329180.KS", "009540.KS", "034020.KS",
               "010140.KS", "064350.KS", "006400.KS", "051910.KS", "003670.KS", "247540.KQ", "086520.KQ", "196170.KQ",
               "028300.KQ", "141080.KQ", "058470.KQ", "277810.KQ", "263750.KQ", "214150.KQ"]
US_BT = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "AMD", "NFLX", "PLTR", "SMCI", "COIN", "MSTR", "ARM",
         "INTC", "MU", "ORCL", "CRM", "UBER", "SHOP", "SNOW", "HOOD", "SOFI", "RIVN", "BABA", "BA", "JPM", "XOM", "LLY", "UNH",
         "COST", "PYPL", "AFRM", "UPST", "RBLX", "DKNG", "CRWD", "PANW", "NET", "DDOG", "TSM", "QCOM", "AMAT", "MRVL", "DELL",
         "ANET", "VRT", "IONQ", "RKLB", "APP", "CVNA"]
CR_BT = ["BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "ADA", "AVAX", "LINK", "SUI", "TRX", "LTC"]
PROXY = {"kr": [("069500.KS", "코스피200(KODEX200)"), ("229200.KS", "코스닥150(KODEX)")], "us": [("SPY", "SPY"), ("QQQ", "QQQ")],
         "crypto": [("BTC-USD", "BTC")]}


def _parse_yahoo(js) -> pd.DataFrame:
    try:
        res = js["chart"]["result"][0]
    except Exception:  # noqa: BLE001
        return pd.DataFrame()
    ts = res.get("timestamp") or []
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    tzn = (res.get("meta") or {}).get("exchangeTimezoneName") or "UTC"
    if not ts:
        return pd.DataFrame()
    idx = pd.to_datetime(ts, unit="s", utc=True).tz_convert(tzn).tz_localize(None)
    df = pd.DataFrame({k: pd.to_numeric(pd.Series(q.get(k) or [None] * len(ts)), errors="coerce").values
                       for k in ("open", "high", "low", "close", "volume")}, index=idx).dropna(subset=["close"])
    df["volume"] = df["volume"].fillna(0.0)
    for c in ("open", "high", "low"):
        df[c] = df[c].fillna(df["close"])
    return df[~df.index.duplicated(keep="last")].sort_index()


def _yahoo_1m_days(ticker: str, d0: date, d1: date, prepost: bool) -> pd.DataFrame:
    p1 = int(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc).timestamp()) - 86400
    p2 = int(datetime(d1.year, d1.month, d1.day, tzinfo=timezone.utc).timestamp()) + 86400
    js = DT._json(f"{DT.YH}/v8/finance/chart/{ticker}?interval=1m&period1={p1}&period2={p2}"  # noqa: SLF001
                  f"&includePrePost={'true' if prepost else 'false'}", "https://finance.yahoo.com/", 10)
    return _parse_yahoo(js)


def _yahoo_1m_history(ticker: str, days: int, prepost: bool) -> pd.DataFrame:
    """Yahoo 1분봉은 약 30일 전까지, 한 번에 7일 → 7일씩 나눠 받는다."""
    now = int(time.time())
    parts = []
    for k in range(math.ceil(days / 7)):
        p2 = now - k * 7 * 86400
        p1 = max(now - min(days, 29) * 86400, p2 - 7 * 86400)
        if p1 >= p2:
            break
        js = DT._json(f"{DT.YH}/v8/finance/chart/{ticker}?interval=1m&period1={p1}&period2={p2}"  # noqa: SLF001
                      f"&includePrePost={'true' if prepost else 'false'}", "https://finance.yahoo.com/", 12)
        df = _parse_yahoo(js)
        if len(df):
            parts.append(df)
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts)
    return df[~df.index.duplicated(keep="last")].sort_index()


def _bn_range(coin: str, d0: date, d1: date, interval: str = "1m") -> pd.DataFrame:
    step = {"1m": 60_000, "15m": 900_000}[interval]
    s = int(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc).timestamp() * 1000)
    e = min(int(datetime(d1.year, d1.month, d1.day, tzinfo=timezone.utc).timestamp() * 1000), int(time.time() * 1000))
    parts = []
    while s < e:
        df = DT._bn_klines(f"{coin}USDT", interval, s, 1000)  # noqa: SLF001
        if df.empty:
            break
        parts.append(df)
        s = int(df.index[-1].value // 1_000_000) + step
        if len(df) < 1000:
            break
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df.assign(session="reg")


def _fetch(market: str, ticker: str, days: int) -> dict:
    """한 종목의 재현용 데이터: 1분봉(평가·판정), 거래량 이력(RVOL), 일봉(전일·ATR)."""
    try:
        if market == "crypto":
            coin = ticker.split("-")[0]
            today = datetime.now(timezone.utc).date()
            m1 = _bn_range(coin, today - timedelta(days=days), today + timedelta(days=1))
            h15 = _bn_range(coin, today - timedelta(days=days + 12), today + timedelta(days=1), "15m")
            hist = {"df": h15[["volume"]], "step_min": 15} if len(h15) else {}
            daily = DT.daily(ticker)
            return {"m1": m1, "hist": hist, "daily": daily}
        m1 = _yahoo_1m_history(ticker, days, prepost=(market == "us"))
        if len(m1):
            m1 = DT._tag_us(m1) if market == "us" else DT._tag_kr(m1)  # noqa: SLF001
        c = DT._yahoo_chart(ticker, "5m", "60d", prepost=False, timeout=12)  # noqa: SLF001
        h = c.get("df")
        hist = {"df": h[["volume"]], "step_min": 5} if isinstance(h, pd.DataFrame) and len(h) else {}
        c2 = DT._yahoo_chart(ticker, "1d", "6mo", timeout=12)  # noqa: SLF001
        daily = c2.get("df") if isinstance(c2.get("df"), pd.DataFrame) else pd.DataFrame()
        if len(daily):
            daily = daily.copy()
            daily.index = daily.index.normalize()
        return {"m1": m1, "hist": hist, "daily": daily}
    except Exception:  # noqa: BLE001
        return {}


def _proxy_frame(market: str, data: dict) -> dict:
    """지수 ETF 의 날짜별 (종가, VWAP) 1분 시계열 — 그 시각의 시장 방향(순풍/역풍) 재현용."""
    out = {}
    for t, nm in PROXY[market]:
        d = data.get(t) or {}
        m1 = d.get("m1")
        if m1 is None or m1.empty:
            continue
        reg = m1[m1["session"] == "reg"] if "session" in m1 else m1
        frames = []
        for _, g in reg.groupby(reg.index.date):
            vb = DT.vwap_bands(g)
            frames.append(pd.DataFrame({"c": g["close"], "vw": vb["vwap"]}))
        if frames:
            out[nm] = pd.concat(frames)
    return out


def _mf_at(px: dict, t: pd.Timestamp) -> dict:
    items = []
    for nm, f in px.items():
        g = f.loc[:t]
        if g.empty or g.index[-1].date() != t.date():
            continue
        c, vw = float(g["c"].iloc[-1]), float(g["vw"].iloc[-1])
        items.append({"name": nm, "above": c >= vw, "dist_pct": (c / vw - 1) * 100})
    if not items:
        return {}
    up = sum(i["above"] for i in items)
    return {"items": items, "bias": "tail" if up == len(items) else "head" if up == 0 else "mixed"}


def _replay_one(args) -> list[dict]:
    """한 종목 · 전체 기간 재현 (프로세스 풀에서 실행)."""
    market, ticker, name, d, px = args
    m1, hist, daily = d.get("m1"), d.get("hist") or {}, d.get("daily")
    if m1 is None or m1.empty:
        return []
    trades = []
    tz = {"kr": "Asia/Seoul", "us": "America/New_York"}.get(market, "UTC")
    for sd, day in m1.groupby(m1.index.date):
        if market != "crypto" and (day["session"] == "reg").sum() < 60:
            continue
        reg_idx = day.index[day["session"] == "reg"] if "session" in day else day.index
        used = set()
        step = 10 if market == "crypto" else 5
        for t in reg_idx:
            if (t.minute + 1) % step:
                continue
            asof = t + pd.Timedelta(minutes=1)
            hm = asof.hour * 100 + asof.minute
            if market == "kr" and not (902 <= hm < 1520):
                continue
            if market == "us" and not (932 <= hm < 1550):
                continue
            sub = day.loc[:t]
            ev = DT.evaluate(ticker, name, market, {"df": sub, "session_date": sd, "tz": tz}, daily, hist, _mf_at(px, t), asof=asof)
            if "skip" in ev or ev.get("status") not in ("go", "wait"):
                continue
            key = DT.setup_key(ev["setup"])
            if key in used:
                continue
            used.add(key)
            sim_bars = m1 if market == "crypto" else day
            res = simulate(ev, sim_bars, t, market, session_end(market, sd) if market != "crypto" else t + pd.Timedelta(minutes=TRIGGER_WIN + max(HOLD_MAX, int(ev.get("hold") or 0)) + 5))
            trades.append({"date": str(sd), "ts": str(t), "ticker": ticker, "market": market, "setup_key": key, "side": ev["side"],
                           "grade": ev["grade"], "score": ev["score"], "status_at_log": ev["status"], "rr": round(ev["rr"], 2),
                           "risk_pct": round(ev["risk_pct"], 2), "sure": bool(ev.get("sure")), "rvol": ev.get("rvol"),
                           "bias": ev.get("bias"), "vw_slope": ev.get("vw_slope"), "ext": ev.get("ext"), "trend": ev.get("trend"), "chg": ev.get("chg"),
                           "net_rr": ev.get("net_rr"), "hm": ev.get("hm"), "entry": ev.get("entry"), **res})
    return trades


def _universe(market: str) -> list[tuple[str, str]]:
    if market == "kr":
        try:
            parts = [DT.kr_rank("value", m, 40) for m in ("KOSPI", "KOSDAQ")]
            df = pd.concat([p for p in parts if isinstance(p, pd.DataFrame) and len(p)])
            df = df[~df["etf"]].sort_values("value", ascending=False)
            df = df[~df["name"].astype(str).str.contains(r"우$|우B$|스팩", regex=True)]
            out = [(x.ticker, x.name) for x in df.head(30).itertuples()]
            if len(out) >= 20:
                return out
        except Exception:  # noqa: BLE001
            pass
        return [(t, t) for t in KR_FALLBACK]
    if market == "us":
        return [(t, t) for t in US_BT]
    return [(f"{c}-USD", c) for c in CR_BT]


def _group(trades: list[dict], split: str | None) -> dict:
    is_ = [t for t in trades if split and t["date"] < split]
    oos = [t for t in trades if split and t["date"] >= split]
    return {"all": stats(trades), "is": stats(is_), "oos": stats(oos)}


def backtest(markets=("kr", "us", "crypto"), days: int = 28, workers: int = 6, out_path: Path = BT_PATH, log=print,
             trades_out: Path | None = None) -> dict:
    """과거 재현 → data/dt_backtest.json. 같은 evaluate()/simulate() 규칙, 미래 정보 없음 (그 시각까지의 봉만)."""
    result = {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "rules": {"cost_pct": COST_PCT, "trigger_window_min": TRIGGER_WIN, "time_stop_min": TIME_STOP, "hold_max_min": HOLD_MAX,
                        "eval_every_min": {"kr": 5, "us": 5, "crypto": 10}, "one_trade_per": "종목·셋업·하루",
                        "conservative": "한 봉에서 손절·목표 동시 → 손절", "split": "앞 2/3 거래일 = in-sample, 뒤 1/3 = hold-out"},
              "markets": {}}
    for mk in markets:
        t0 = time.time()
        uni = _universe(mk)
        need = uni + [p for p in PROXY[mk] if p[0] not in {u[0] for u in uni}]
        with ThreadPoolExecutor(8) as ex:
            got = dict(zip([u[0] for u in need], ex.map(lambda u: _fetch(mk, u[0], days), need)))
        px = _proxy_frame(mk, got)
        t1 = time.time()
        args = [(mk, t, n, got.get(t) or {}, px) for t, n in uni if (got.get(t) or {}).get("m1") is not None]
        trades: list[dict] = []
        with ProcessPoolExecutor(workers) as ex:
            for tr in ex.map(_replay_one, args):
                trades.extend(tr)
        trades.sort(key=lambda x: x["ts"])
        if trades_out:
            Path(f"{trades_out}.{mk}.json").write_text(json.dumps(trades, ensure_ascii=False, default=str), encoding="utf-8")
        dates = sorted({t["date"] for t in trades})
        alld = sorted({str(d_) for t in args for d_ in set((t[3]["m1"]).index.date)})
        split = alld[int(len(alld) * 2 / 3)] if len(alld) >= 6 else None
        by_setup = {}
        for k in sorted({t["setup_key"] for t in trades}):
            g = _group([t for t in trades if t["setup_key"] == k], split)
            i = g["is"]
            g["flag"] = bool(i.get("n", 0) >= 20 and (i.get("avg_r") or 0) < 0)
            if g["flag"]:
                g["flag_reason"] = f"in-sample {i['n']}회 평균 {i['avg_r']:+.2f}R (기대값 음수)"
            by_setup[k] = g
        by_grade = {k: _group([t for t in trades if t["grade"] == k], split) for k in ("A", "B", "C", "D")}
        tr_ok = [t for t in trades if t.get("triggered") and t.get("r_multiple") is not None]
        eq = np.cumsum([t["r_multiple"] for t in tr_ok]) if tr_ok else np.array([])
        result["markets"][mk] = {
            "universe": len(uni), "n_symbols": len(args), "days": [alld[0], alld[-1]] if alld else [], "n_days": len(alld),
            "split": split, "overall": _group(trades, split), "sure": _group([t for t in trades if t.get("sure")], split), "by_setup": by_setup, "by_grade": by_grade,
            "equity": [round(float(x), 2) for x in eq[:: max(1, len(eq) // 200)]] if len(eq) else [],
            "recent": trades[-40:], "fetch_s": round(t1 - t0, 1), "replay_s": round(time.time() - t1, 1),
            "data": {"kr": "Yahoo 1분봉 (KRX, 과거 약 4주) · 일봉 Yahoo · RVOL 기준 Yahoo 5분봉 60일",
                     "us": "Yahoo 1분봉 (프리·애프터 포함, 과거 약 4주, 지연 데이터) · RVOL 기준 Yahoo 5분봉 60일",
                     "crypto": "바이낸스 1분봉 (테이커 매수량) · RVOL 기준 15분봉"}[mk]}
        o = result["markets"][mk]["overall"]
        log(f"[{mk}] 종목 {len(args)}/{len(uni)} · {len(alld)}거래일 · 신호 {len(trades)} · 체결 {o['all'].get('n')} · "
            f"승률 {o['all'].get('win')} · 평균R {o['all'].get('avg_r')} | IS {o['is'].get('n')}회 {o['is'].get('avg_r')}R · "
            f"OOS {o['oos'].get('n')}회 {o['oos'].get('avg_r')}R · 수집 {t1 - t0:.0f}s · 재현 {time.time() - t1:.0f}s")
    if out_path:
        out_path.parent.mkdir(exist_ok=True)
        old = {}
        if out_path.exists():
            try:
                old = json.loads(out_path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                old = {}
        merged = {**old, **{k: v for k, v in result.items() if k != "markets"},
                  "markets": {**(old.get("markets") or {}), **result["markets"]}}
        out_path.write_text(json.dumps(merged, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        try:
            DT.backtest_stats.cache_clear()
        except Exception:  # noqa: BLE001
            pass
    return result


ARCHIVE_PATH = ROOT / "data" / "dt_live_log.jsonl.gz"


def archive(path: Path = ARCHIVE_PATH) -> dict:
    """끝난(결과가 나온) 실시간 기록을 파일에 영구 보관 — 저장소 기록은 3,000건이 넘으면 오래된 🟢/🟡 부터 지워지므로.
    id 로 합친다 (같은 id 는 새 값으로). 한 줄에 기록 1건(JSON). 반환 {before, added, updated, total}."""
    import gzip
    old: dict = {}
    if path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    x = json.loads(line)
                    old[x.get("id")] = x
    before = len(old)
    items = _raw_read()
    if not items:                                   # 저장소를 못 읽으면 파일을 건드리지 않는다
        return {"before": before, "added": 0, "updated": 0, "total": before, "note": "저장소 기록 없음/읽기 실패"}
    added = updated = 0
    for x in items:
        if x.get("outcome") in (None, "open") or not x.get("id"):
            continue
        if x["id"] not in old:
            added += 1
        elif old[x["id"]] != x:
            updated += 1
        old[x["id"]] = x
    if added or updated:
        rows = sorted(old.values(), key=lambda x: str(x.get("ts", "")))
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as f:
            for x in rows:
                f.write(json.dumps(x, ensure_ascii=False, default=str) + chr(10))
    return {"before": before, "added": added, "updated": updated, "total": len(old)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="단타 성적표 — 과거 재현 / 라이브 결과 판정")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backtest")
    b.add_argument("--markets", default="kr,us,crypto")
    b.add_argument("--days", type=int, default=28)
    b.add_argument("--workers", type=int, default=6)
    b.add_argument("--out", default=str(BT_PATH))
    b.add_argument("--trades", default=None, help="거래 단위 결과를 <경로>.<시장>.json 으로 저장 (분석용)")
    sub.add_parser("resolve")
    sub.add_parser("archive", help="끝난 실시간 기록을 data/dt_live_log.jsonl.gz 에 영구 보관 (자동매매용 데이터)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "backtest":
        backtest(tuple(m.strip() for m in a.markets.split(",") if m.strip()), a.days, a.workers, Path(a.out),
                 trades_out=Path(a.trades) if a.trades else None)
    elif a.cmd == "archive":
        import os
        from . import watchlist as W
        W.configure_supabase(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
        print("판정 완료:", resolve_open(force=True))
        print("보관:", archive())
    else:
        print("판정 완료:", resolve_open(force=True))


if __name__ == "__main__":
    main()

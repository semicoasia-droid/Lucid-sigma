"""단타 긴 기간 성적 — 최근 1년 재현 기록을 매일 이어 붙여 승률을 매일 갱신한다.

data/dt_trades_long.json.gz : 재현 거래 기록 (시장별 · 한국 1년 · 미국 2년 · 코인 2017~ — KEEP_DAYS)
data/dt_backtest_long.json  : 성적표가 읽는 요약 (롱만 · 현재 ✅ 확실 조건을 기록된 RVOL·시장 방향·VWAP 기울기로 다시 판정)

매일(GitHub Actions dt-daily): 최근 3일을 실제 1분봉으로 다시 재현해 그 날짜들을 교체 → 365일 넘는 기록은 버림 → 요약 갱신.
  코인: 바이낸스 1분봉 / 한국·미국: Yahoo 1분봉. 처음 시드는 코인 1년(1분봉) · 한국 1년(한국투자증권 1분봉) · 미국 1년(Polygon 1분봉) — 매일 새 1분봉이 더해진다.

python -m bottomfinder.dt_long update [--days 3]
python -m bottomfinder.dt_long seed <market> <trades.pkl> <src>    (src: 1m | 5m)
python -m bottomfinder.dt_long summary
"""
from __future__ import annotations

import gzip
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from . import daytrade_data as DT
from . import daytrade_track as TR

ROOT = Path(__file__).resolve().parent.parent / "data"
TRADES = ROOT / "dt_trades_long.json.gz"
SUMMARY = ROOT / "dt_backtest_long.json"
KEEP_DAYS = {"kr": 365, "us": 740, "crypto": 3500}   # 1분봉을 구할 수 있는 만큼 — 한국 1년(한투) · 미국 2년(Polygon 무료) · 코인 2017~(바이낸스)
KEEP_FIELDS = ("date", "ts", "ticker", "market", "setup_key", "side", "grade", "score", "status_at_log", "rr", "risk_pct", "rvol",
               "bias", "vw_slope", "ext", "trend", "chg", "net_rr", "hm", "outcome", "triggered", "r_multiple", "src")


def load() -> dict[str, list[dict]]:
    if not TRADES.exists():
        return {}
    return json.loads(gzip.decompress(TRADES.read_bytes()).decode("utf-8"))


def save(data: dict[str, list[dict]]):
    ROOT.mkdir(exist_ok=True)
    TRADES.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")))


def _clean(t: dict, src: str) -> dict:
    x = {k: t.get(k) for k in KEEP_FIELDS}
    x["src"] = t.get("src") or src
    for k in ("rvol", "vw_slope", "ext", "trend", "chg", "net_rr", "r_multiple", "score", "rr", "risk_pct"):
        if x.get(k) is not None:
            try:
                x[k] = round(float(x[k]), 4)
            except (TypeError, ValueError):
                x[k] = None
    return x


def merge(data: dict, market: str, new: list[dict], src: str) -> dict:
    """new 에 들어 있는 날짜는 통째로 교체 (다시 재현한 값이 우선) · 365일 넘은 기록 삭제."""
    days = {t["date"] for t in new}
    old = [t for t in data.get(market, []) if t["date"] not in days]
    allt = sorted(old + [_clean(t, src) for t in new], key=lambda t: (t["date"], str(t.get("ts"))))
    cut = str((datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS.get(market, 365))).date())
    data[market] = [t for t in allt if t["date"] >= cut]
    return data


def _hm(t: dict) -> int | None:
    if t.get("hm") is not None:
        return int(t["hm"])
    ts = str(t.get("ts") or "")
    try:
        return int(ts[11:13]) * 100 + int(ts[14:16])
    except ValueError:
        return None


def sure_now(t: dict) -> bool:
    """지금의 ✅ 확실 조건으로 다시 판정 (조건을 바꾸면 과거 기록에도 바로 반영)."""
    return t.get("side", "long") == "long" and DT.is_sure(t.get("market"), "long", t.get("rvol"), t.get("bias"), t.get("vw_slope"),
                                                          t.get("status_at_log") or "go", t.get("ext"), t.get("trend"), t.get("chg"),
                                                          t.get("net_rr"), t.get("setup_key"), _hm(t), t.get("crowd"))


def resim_sure(t: dict, m1) -> bool:
    """보통 청산으로 계산된 기록을 ✅ 청산 계획으로 다시 판정 (성과 = 실제 ✅ 추천대로 했을 때). 성공하면 True."""
    try:
        mk, e = t.get("market"), float(t.get("entry") or 0)
        if m1 is None or not e or t.get("risk_pct") is None:
            return False
        r0 = float(t["risk_pct"]) / 100 * e / DT.exit_rule(mk)["sw"]     # 보통 계획의 손절폭 = r0 × sw
        plan = DT.sure_plan(mk, e, r0, "crypto" if mk == "crypto" else None)
        t0 = pd.Timestamp(t["ts"])
        end = t0 + pd.Timedelta(minutes=TR.TRIGGER_WIN + int(plan["hold"]) + 5)
        res = TR.simulate(plan, m1[(m1.index >= t0.normalize()) & (m1.index < end)], t0, mk, end)
        t.update(res)
        t["risk_pct"] = (e - plan["stop"]) / e * 100
        t["rr"] = ((plan["t1"] - e) / (e - plan["stop"])) if plan.get("t1") is not None and e > plan["stop"] else 0
        t["resim"] = "sure"
        return True
    except Exception:  # noqa: BLE001
        return False


def annotate_crowd(trades: list[dict]) -> list[dict]:
    """코인 기록마다 '지난 30분 안 거래량 폭발 코인 수'(crowd)를 붙인다 (그 시각까지의 기록만)."""
    for t, c in zip(trades, DT.crowd_counts(trades)):
        t["crowd"] = c
    return trades


# 안전장치: 한국·코인은 그 종목의 '이전' ✅ 거래(체결된 것)가 2번 이상이고 평균이 손해면 ✅ 에서 뺀다 (그 날 이전 기록만 사용).
SKIP_LOSERS: tuple = ()                    # ✅ 를 승률 우선 규칙으로 바꾼 뒤엔 이 장치가 성적을 낮춰 모든 시장에서 끔
LOSER_MIN_N = 2


def loser_filter(trades: list[dict]) -> list[dict]:
    """✅ 거래 목록에서 '과거 ✅ 성적이 손해인 종목'의 거래를 뺀다. 날짜 순으로, 그 날 이전 기록만 본다."""
    hist: dict[str, list[tuple[str, float]]] = {}
    out = []
    for t in sorted(trades, key=lambda x: (x["date"], str(x.get("ts")))):
        mk, tk = t.get("market"), t.get("ticker")
        prev = [r for d, r in hist.get(tk, []) if d < t["date"]]
        if not (mk in SKIP_LOSERS and len(prev) >= LOSER_MIN_N and sum(prev) / len(prev) <= 0):
            out.append(t)
        if t.get("triggered") and t.get("r_multiple") is not None:
            hist.setdefault(tk, []).append((t["date"], float(t["r_multiple"])))
    return out


def ticker_record(market: str, ticker: str, data: dict | None = None) -> tuple[int, float | None]:
    """그 종목의 지금까지(최근 1년) ✅ 체결 거래 수 · 평균 R."""
    data = load() if data is None else data
    rs = [float(t["r_multiple"]) for t in data.get(market, []) if t.get("ticker") == ticker and sure_now(t)
          and t.get("triggered") and t.get("r_multiple") is not None]
    return len(rs), (sum(rs) / len(rs) if rs else None)


def is_loser(market: str, ticker: str, data: dict | None = None) -> bool:
    if market not in SKIP_LOSERS:
        return False
    n, avg = ticker_record(market, ticker, data)
    return n >= LOSER_MIN_N and avg is not None and avg <= 0


def _periods(trades: list[dict], n: int = 4) -> list[dict]:
    dates = sorted({t["date"] for t in trades})
    if len(dates) < n:
        return []
    out = []
    for k in range(n):
        ds = dates[k * len(dates) // n:(k + 1) * len(dates) // n]
        if not ds:
            continue
        s = TR.stats([t for t in trades if ds[0] <= t["date"] <= ds[-1]])
        out.append({"from": ds[0], "to": ds[-1], **s})
    return out


def period_text(span_days: int) -> str:
    if span_days >= 330:
        return f"과거 {max(1, round(span_days / 365))}년"
    return f"과거 {round(span_days / 30)}개월" if span_days >= 60 else f"과거 {span_days}일"


def summarize(data: dict | None = None) -> dict:
    data = load() if data is None else data
    res = {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "markets": {}}
    for mk, trades in data.items():
        if mk == "crypto":
            annotate_crowd(trades)
        lt = [t for t in trades if t.get("side", "long") == "long"]
        if not lt:
            continue
        dates = sorted({t["date"] for t in lt})
        split = dates[int(len(dates) * 2 / 3)] if len(dates) >= 3 else None
        sure = loser_filter([t for t in lt if sure_now(t)])
        n_days = len(dates)
        span = (datetime.fromisoformat(dates[-1]) - datetime.fromisoformat(dates[0])).days + 1
        src5 = sum(t.get("src") == "5m" for t in lt)
        period = period_text(span)
        per = _periods(sure)
        ok = sum((p.get("avg_r") or 0) > 0 for p in per if p.get("n"))
        note = (f"{dates[0]} ~ {dates[-1]} · {n_days}거래일" + (f" · 기간을 4등분하면 {ok}/{len(per)}구간 수익" if per else "")
                + ((" · 5분봉 근사 — 매일 실제 1분봉으로 교체 중" if src5 == len(lt) else f" · 일부({src5 / len(lt) * 100:.0f}%)는 5분봉 근사 — 매일 실제 1분봉으로 교체 중") if src5 else ""))
        res["markets"][mk] = {"period": period, "days": [dates[0], dates[-1]], "n_days": n_days, "split": split, "note": note,
                              "overall": TR._group(lt, split), "sure": TR._group(sure, split), "sure_periods": per}  # noqa: SLF001
    SUMMARY.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return res


def _fetch_recent(mk: str, days: int) -> tuple[list, dict]:
    uni = TR._universe(mk) if mk == "crypto" else [(t, t) for t in (TR.KR_FALLBACK if mk == "kr" else TR.US_BT)]  # noqa: SLF001
    need = uni + [p for p in TR.PROXY[mk] if p[0] not in {u[0] for u in uni}]
    with ThreadPoolExecutor(8) as ex:
        got = dict(zip([u[0] for u in need], ex.map(lambda u: TR._fetch(mk, u[0], days), need)))  # noqa: SLF001
    return uni, got


def update(days: int = 3, markets=("kr", "us", "crypto"), log=print) -> dict:
    data = load()
    for mk in markets:
        t0 = time.time()
        uni, got = _fetch_recent(mk, days + 1)
        px = TR._proxy_frame(mk, got)  # noqa: SLF001
        args = [(mk, t, n, got.get(t) or {}, px) for t, n in uni if (got.get(t) or {}).get("m1") is not None]
        new = []
        with ProcessPoolExecutor(4) as ex:
            for r in ex.map(TR._replay_one, args):  # noqa: SLF001
                new += r
        cut = str((datetime.now(timezone.utc) - timedelta(days=days)).date())
        new = [t for t in new if t["date"] >= cut]       # 앞쪽 날은 RVOL·일봉 준비가 덜 돼 버림
        if mk == "crypto":                               # 코인 ✅ = 여러 코인 동시 급등 — 기록 전체로 세어 다시 판정
            allc = sorted([t for t in data.get(mk, []) if t["date"] < cut] + new, key=lambda t: str(t.get("ts")))
            annotate_crowd(allc)
            for t in new:
                was, t["sure"] = bool(t.get("sure")), sure_now(t)
                if t["sure"] and not was:                # 재현 땐 ✅ 가 아니라 보통 청산으로 계산됨 → ✅ 청산(손절 넓게 · 24시간)으로 다시 계산
                    resim_sure(t, (got.get(t["ticker"]) or {}).get("m1"))
        try:                                             # 💰 모의 투자 데이터에도 최근 ✅ 거래를 이어 붙인다
            from . import dt_sim as SIM
            if mk == "us":                               # 🇺🇸 미국 = ORB 자동매매 (us_orb.py) — 옛 ✅ 대신 ORB 기록으로
                from . import us_orb as UO
                UO.update(days + 2, log=log)
                from . import us_gap as UG                   # 💰 모의 투자 미국 = 갭 상승 이어가기 (11년 검증 통과 · 2026-12-17)
                UG.update(days + 5, log=log)
            elif mk == "kr":                             # 💰 모의 투자 한국 = 깊은 하락 출발 반등 (전 종목 13년 검증 · 2026-12-19)
                from . import kr_gapdn as KG
                KG.update(days + 5, log=log)
            else:                                        # 💰 모의 투자 코인 = 새벽 상승 이어가기 (2017~ 검증 · 2026-12-18)
                from . import cr_mom as CM
                CM.update(days + 5, log=log)
        except Exception as e:  # noqa: BLE001
            log(f"모의 투자 갱신 실패 ({mk}): {e}")
        data = merge(data, mk, new, "1m")
        log(f"{mk}: 최근 {days}일 {len(new)}건 갱신 · 보관 {len(data[mk])}건 · {time.time() - t0:.0f}s")
    save(data)
    return summarize(data)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cmd = argv[0] if argv else "summary"
    if cmd == "update":
        days = int(argv[argv.index("--days") + 1]) if "--days" in argv else 3
        update(days)
    elif cmd == "seed":
        import pickle
        mk, path, src = argv[1], argv[2], argv[3]
        data = merge(load(), mk, pickle.loads(Path(path).read_bytes()), src)
        save(data)
        summarize(data)
        print(mk, len(data[mk]))
    else:
        s = summarize()
        for mk, m in s["markets"].items():
            a, b = m["sure"]["all"], m["overall"]["all"]
            print(mk, m["period"], "| 확실", a.get("n"), a.get("win"), a.get("avg_r"), "| 전체(롱)", b.get("n"), b.get("win"), b.get("avg_r"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

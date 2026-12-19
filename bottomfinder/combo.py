"""세 규칙 한 계좌 (2026-12-18) — 한국 깊은 하락 출발 반등 · 미국 갭 상승 이어가기 · 코인 새벽 상승 이어가기.

세 규칙은 매매 시간이 거의 안 겹친다 (한국 09:00~15:30 · 코인 한국 01:00~09:00 · 미국 한국 00:30 부터 3일).
그래서 한 계좌로 굴리면 돈이 쉬는 시간이 줄어 연 수익률이 커진다. 빚은 쓰지 않음 — 들고 있는 돈 합이 계좌를 넘지 않음.
거래마다 '그 규칙 비중 × 지금 계좌 ÷ 같은 시각에 산 종목 수' 만큼 산다. 비용은 시장별 내 비용을 뺀 값.
근거·시험: data_raw/scripts/combo_study.py
"""
from __future__ import annotations

import pandas as pd

PLANS = {   # 이름: (한국, 미국, 코인) 비중
    "안정": {"kr": 1 / 3, "us": 1 / 3, "crypto": 1 / 3},
    "기본": {"kr": 1.0, "us": 0.5, "crypto": 1 / 3},   # 2022년까지 자료로만 고름 (수익÷낙폭 최고) → 23~24 · 25~26 에서도 같은 순서
    "공격": {"kr": 1.0, "us": 1 / 3, "crypto": 1.0},
}
PLAN_NOTE = {"안정": "규칙마다 계좌의 1/3", "기본": "한국 계좌 전부 · 미국 1/2 · 코인 1/3 (2022년까지 자료로 고른 비중)", "공격": "한국·코인 계좌 전부 · 미국 1/3"}


def _utc(ts: str, tz: str) -> pd.Timestamp:
    t = pd.Timestamp(ts)
    return t if tz == "UTC" else t.tz_localize(tz).tz_convert("UTC").tz_localize(None)


def rows(rts: dict | None = None) -> list[tuple]:
    """[(매수 UTC, 매도 UTC, 비용 뺀 수익 %, 시장, 티커, 실시간?)] — 끝난 거래만."""
    from . import cr_mom as CM
    from . import kr_gapdn as KG
    from . import us_gap as UG
    from . import us_orb as UO
    rts = rts or {"kr": KG.rt(), "us": UO.my_rt(), "crypto": CM.rt()}
    out = []
    for mk, mod, tz in (("kr", KG, "Asia/Seoul"), ("us", UG, "America/New_York"), ("crypto", CM, "UTC")):
        for t in (mod.load().get("trades") or []):
            if t.get("out") == "OPEN" or not t.get("sell_ts"):
                continue
            out.append((_utc(t["buy_ts"], tz), _utc(t["sell_ts"], tz), t["gross"] - rts[mk], mk, t["t"], bool(t.get("live"))))
    return sorted(out, key=lambda r: r[0])


def account(rs: list[tuple], w: dict, d0: str = "2000", d1: str = "2100") -> dict:
    """{ann, tot, mdd, n, xs(날짜), ys(누적 %), years{연도: 수익 %}}"""
    rs = [r for r in rs if r[3] in w and w[r[3]] > 0 and d0 <= str(r[0])[:10] < d1]
    if not rs:
        return {}
    grp: dict = {}
    for r in rs:
        grp[(r[3], r[0])] = grp.get((r[3], r[0]), 0) + 1
    eq, peak, mdd, used = 1.0, 1.0, 0.0, 0.0
    hold: list = []
    xs, ys, n = [], [], 0
    ystart: dict = {}

    def close_until(ts):
        nonlocal eq, peak, mdd, used
        hold.sort(key=lambda h: h[0])
        while hold and hold[0][0] <= ts:
            b, amt, r = hold.pop(0)
            eq += amt * r; used -= amt
            peak = max(peak, eq); mdd = max(mdd, 1 - eq / peak)
            xs.append(str(b)[:10]); ys.append((eq - 1) * 100)
    for a, b, x, mk, *_ in rs:
        close_until(a)
        ystart.setdefault(a.year, eq)
        amt = min(eq * w[mk] / grp[(mk, a)], max(eq - used, 0.0))
        if amt <= 0:
            continue
        hold.append((b, amt, x / 100)); used += amt; n += 1
    close_until(pd.Timestamp("2200-01-01"))
    yrs = max((rs[-1][1] - rs[0][0]).days / 365.25, 0.25)
    ylist = sorted(ystart)
    years = {}
    for i, y in enumerate(ylist):
        e1 = ystart[ylist[i + 1]] if i + 1 < len(ylist) else eq
        years[str(y)] = (e1 / ystart[y] - 1) * 100
    return {"ann": eq ** (1 / yrs) - 1 if eq > 0 else -1.0, "tot": eq - 1, "mdd": mdd, "n": n, "xs": xs, "ys": ys, "years": years,
            "d0": str(rs[0][0])[:10], "d1": str(rs[-1][1])[:10]}

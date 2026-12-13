"""🧮 숫자 계산 점검 — 화면이 열리는지(smoke_test)가 아니라 '숫자가 맞는지'를 본다.
인터넷 없이 몇 초 만에 끝난다. 실패하면 어느 계산이 틀렸는지 이름이 찍힌다.
실행: python -X utf8 tests/test_calc.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bottomfinder import costs as CO        # noqa: E402
from bottomfinder import sizer as SZ        # noqa: E402
from bottomfinder import timemachine as TM  # noqa: E402
from bottomfinder import tvrating as TV     # noqa: E402
from bottomfinder import newsflag as NF     # noqa: E402

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = ""):
    print(("  ✅ " if ok else "  ❌ ") + name + ("" if ok else f" — {detail}"))
    if not ok:
        FAILS.append(name)


def near(a, b, tol=1e-9) -> bool:
    return a is not None and abs(a - b) <= tol


# ── 얼마나 살까 (고정 비율 위험) ────────────────────────────
print("얼마나 살까")
r = SZ.calc(10_000_000, 1.0, 25, 10_000, 9_500, "kr", 1.0)
check("손절 1번 = 총액의 1%", r and r["q"] == 200 and near(r["loss"], 100_000), str(r))
check("위험 기준이 비중 한도보다 작으면 위험 기준", r and not r["limited"], str(r))
r = SZ.calc(10_000_000, 1.0, 10, 10_000, 9_900, "kr", 1.0)
check("손절 폭이 좁으면 한 종목 최대 비중에서 멈춤", r and r["limited"] and r["q"] == 100, str(r))
check("손절가가 매수가 이상이면 계산 안 함", SZ.calc(10_000_000, 1, 25, 100, 100, "kr", 1) is None)
r = SZ.calc(14_000_000, 1.0, 100, 100.0, 90.0, "us", 1400.0)
check("미국은 환율로 달러 환산 (1400만원 = $10,000 → 1% = $100)", r and r["q"] == 10 and near(r["loss"], 100.0), str(r))
r = SZ.calc(10_000_000, 1.0, 100, 50_000.0, 49_000.0, "crypto", 1000.0)
check("코인은 소수점 4자리까지", r and near(r["q"], 0.1), str(r))
check("시장 구분", SZ.market_of("005930.KS") == "kr" and SZ.market_of("BTC-USD") == "crypto" and SZ.market_of("NVDA") == "us")

# ── 거래 비용 ────────────────────────────────────────────
print("거래 비용")
base = {"us_fee": 0.25, "us_slip": 0.05, "fx_mode": "hold", "fx_spread": 1.0}
check("미국 기본 왕복 = 수수료 0.5 + SEC + 미끄러짐 0.1", near(CO.pct("us", base), 0.5 + CO.SEC_FEE_PCT + 0.1))
check("매번 환전이면 환전 2번 추가", near(CO.pct("us", dict(base, fx_mode="each")), CO.pct("us", base) + 2.0))
check("한국 0.25 · 코인 0.15", near(CO.pct("kr"), 0.25) and near(CO.pct("crypto"), 0.15))
check("비용 뺀 수익", near(CO.net_pct(1.0, "kr"), 0.75))
check("본전 비용 = 평균 수익", near(CO.breakeven([1.0, -0.5, 0.8]), 1.3 / 3, 1e-12), str(CO.breakeven([1.0, -0.5, 0.8])))

# ── 타임머신 (1만 번 재현) ─────────────────────────────────
print("타임머신")
D_, S_ = 20, 78
up = np.ones((D_, S_, 4))
up[..., 1] = 1.004      # 고가 +0.4%
up[..., 3] = 1.002      # 종가 +0.2% → 계속 오름
o = TM.simulate(up, list(range(S_)), 0, 40, 100.0, 99.0, 101.0, n=500, seed=1)
check("계속 오르면 모두 목표 먼저", (o["state"] == 1).all())
check("목표 체결가 = 목표가 (갭 없으면)", np.allclose(o["exit"], 101.0))
dn = np.ones((D_, S_, 4))
dn[..., 2] = 0.996
dn[..., 3] = 0.998
o = TM.simulate(dn, list(range(S_)), 0, 40, 100.0, 99.0, 101.0, n=500, seed=1)
check("계속 내리면 모두 손절 먼저", (o["state"] == -1).all())
both = np.ones((D_, S_, 4))
both[..., 1], both[..., 2] = 1.05, 0.95
o = TM.simulate(both, list(range(S_)), 0, 5, 100.0, 99.0, 101.0, n=200, seed=1)
check("한 봉에 둘 다 닿으면 손절로 (보수적)", (o["state"] == -1).all())
gap = np.ones((D_, S_, 4))
gap[..., 0] = gap[..., 1] = gap[..., 2] = gap[..., 3] = 0.97
o = TM.simulate(gap, list(range(S_)), 0, 1, 100.0, 99.0, 101.0, n=50, seed=1)
check("갭 하락이면 시가(손절가보다 낮게)에 체결", np.allclose(o["exit"], 97.0))
a = TM.simulate(both, list(range(S_)), 0, 5, 100.0, 99.0, None, n=300, seed=19)["exit"]
b = TM.simulate(both, list(range(S_)), 0, 5, 100.0, 99.0, None, n=300, seed=19)["exit"]
check("같은 씨앗이면 같은 결과", np.allclose(a, b))
v = {"avg_ret": 0.5, "R": 2.0, "p_target": 0.6, "p_stop": 0.3, "cost": 0.25, "entry": 100.0, "stop": 99.0}
check("목표 쪽으로 기울면 good", TM.verdict(v)[1] == "good", TM.verdict(v)[0])
v = dict(v, avg_ret=-0.5, p_target=0.15, p_stop=0.8)
check("손절 쪽으로 기울면 bad", TM.verdict(v)[1] == "bad", TM.verdict(v)[0])
px = pd.DataFrame({"close": np.linspace(100, 130, 50)})
check("+30% 기간은 상승장 경고", TM.regime(px, "us")[1].startswith("⚠️"))
check("코인은 +30% 까지는 경고 안 함 (기준 25%)", TM.regime(pd.DataFrame({"close": np.linspace(100, 120, 50)}), "crypto")[1] == "")

# ── 기술 등급 (트레이딩뷰 방식) ─────────────────────────────
print("기술 등급")
check("등급 구간", TV.label(0.6)[0] == "강력 매수" and TV.label(0.2)[0] == "매수" and TV.label(0.0)[0] == "중립"
      and TV.label(-0.2)[0] == "매도" and TV.label(-0.6)[0] == "강력 매도", str([TV.label(x)[0] for x in (0.6, 0.2, 0, -0.2, -0.6)]))
idx = pd.bdate_range("2023-01-02", periods=400)
c = pd.Series(np.linspace(100, 300, 400), index=idx)
df = pd.DataFrame({"open": c * 0.995, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1e6}, index=idx)
rt = TV.rating(df)
check("꾸준한 상승이면 이동평균 쪽은 매수", rt and (rt.get("ma") or 0) > 0.5, str({k: rt.get(k) for k in ("ma", "osc", "all")} if rt else rt))

# ── 뉴스 호재 · 악재 ─────────────────────────────────────
print("뉴스 호재 · 악재")
cases = [("Nvidia beats estimates, raises guidance", "호재"), ("Why Nvidia Stock Is Up Today", "호재"), ("Bitcoin ETF inflows hit record", "호재"),
         ("Tesla shares fall after recall", "악재"), ("Why the Cryptocurrency XRP Is Down Today", "악재"),
         ("Macroeconomic Woes Could Push Down XRP Back to $0.65", "악재"), ("How Much XRP Would You Need to Become a Millionaire?", ""),
         ("삼성전자, 사상 최대 실적", "호재"), ("셀트리온 유상증자 결정", "악재")]
for t, want in cases:
    got = NF.tag(t)
    check(f"{want or '중립'} · {t[:30]}", got == want, f"결과 {got or '중립'}")

print()
if FAILS:
    print(f"❌ {len(FAILS)}개 실패: " + ", ".join(FAILS))
    sys.exit(1)
print("✅ 계산 점검 모두 통과")

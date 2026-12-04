"""매크로 레짐 필터: 연준 순유동성(Net Liquidity) · 신용 스프레드 · 장단기 금리차.

순유동성 = 연준 총자산(WALCL) − 재무부 일반계정(TGA, WTREGEN) − 역레포(RRPONTSYD)
  → 시장에 실제로 풀려 있는 달러. 이게 줄어드는 동안엔 과매도 반등이 약하다.

결과는 0.70 ~ 1.10 의 '레짐 배수'로 종합 바닥 점수에 곱해진다.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import data as D


@dataclass
class Regime:
    multiplier: float = 1.0
    label: str = "중립"
    color: str = "#FFD600"
    reasons: list[str] = field(default_factory=list)
    net_liq: pd.Series | None = None
    hy: pd.Series | None = None
    curve: pd.Series | None = None
    liq_chg_4w: float | None = None
    liq_chg_13w: float | None = None
    hy_chg_20d: float | None = None
    curve_now: float | None = None


def net_liquidity() -> pd.Series:
    """단위: 십억 달러, 주간."""
    walcl = D.fred("WALCL")        # 백만 달러, 주간(수)
    tga = D.fred("WTREGEN")        # 백만 달러, 주간
    rrp = D.fred("RRPONTSYD")      # 십억 달러, 일간
    if walcl.empty or tga.empty:
        return pd.Series(dtype=float)
    idx = walcl.index
    nl = walcl / 1000 - tga.reindex(idx, method="ffill") / 1000
    if not rrp.empty:
        nl = nl - rrp.reindex(idx, method="ffill").fillna(0)
    return nl.dropna()


def regime() -> Regime:
    r = Regime()
    mult = 1.0

    nl = net_liquidity()
    if len(nl) > 14:
        r.net_liq = nl
        r.liq_chg_4w = float(nl.iloc[-1] / nl.iloc[-5] - 1)
        r.liq_chg_13w = float(nl.iloc[-1] / nl.iloc[-14] - 1)
        if r.liq_chg_13w < -0.03:
            mult -= 0.10
            r.reasons.append(f"🔻 연준 순유동성 13주 {r.liq_chg_13w * 100:+.1f}% — 유동성 고갈, 반등 탄력 약함")
        elif r.liq_chg_13w < 0:
            mult -= 0.04
            r.reasons.append(f"↘ 순유동성 완만한 감소 (13주 {r.liq_chg_13w * 100:+.1f}%)")
        elif r.liq_chg_13w > 0.03:
            mult += 0.05
            r.reasons.append(f"🔺 순유동성 13주 {r.liq_chg_13w * 100:+.1f}% — 유동성 공급, 바닥 반등에 우호적")

    hy = D.fred("BAMLH0A0HYM2")
    if len(hy) > 60:
        r.hy = hy
        r.hy_chg_20d = float(hy.iloc[-1] - hy.iloc[-21])
        from_low = float(hy.iloc[-1] - hy.iloc[-252:].min())
        if r.hy_chg_20d > 1.0 or from_low > 2.0:
            mult -= 0.18
            r.reasons.append(f"🚨 하이일드 스프레드 급등 (20일 {r.hy_chg_20d:+.2f}%p, 1년 저점 대비 {from_low:+.2f}%p) — 크레딧 이벤트 진행 중")
        elif r.hy_chg_20d > 0.4 or from_low > 1.0:
            mult -= 0.08
            r.reasons.append(f"⚠ 하이일드 스프레드 상승 중 (20일 {r.hy_chg_20d:+.2f}%p, 1년 저점 대비 {from_low:+.2f}%p)")
        elif r.hy_chg_20d < -0.3 and hy.iloc[-60:].max() - hy.iloc[-1] > 0.6:
            mult += 0.05
            r.reasons.append("✅ 스프레드가 고점에서 빠르게 축소 — 신용 공포 진정 (전형적 바닥 확인 신호)")

    curve = D.fred("T10Y2Y")
    if len(curve) > 130:
        r.curve = curve
        r.curve_now = float(curve.iloc[-1])
        chg_3m = float(curve.iloc[-1] - curve.iloc[-64])
        was_inverted = (curve.iloc[-260:] < 0).any()
        if was_inverted and r.curve_now > 0 and chg_3m > 0.5:
            mult -= 0.07
            r.reasons.append(f"⚠ 장단기 금리차 역전 해소 후 급격한 스티프닝 (3개월 {chg_3m:+.2f}%p) — 역사적으로 경기침체 직전 패턴")
        elif r.curve_now < -0.5:
            mult -= 0.03
            r.reasons.append(f"장단기 금리차 깊은 역전 ({r.curve_now:+.2f}%p)")

    r.multiplier = max(0.70, min(1.10, mult))
    if r.multiplier >= 1.03:
        r.label, r.color = "Risk-On (유동성 우호)", "#00C853"
    elif r.multiplier >= 0.95:
        r.label, r.color = "중립", "#FFD600"
    elif r.multiplier >= 0.85:
        r.label, r.color = "주의 (유동성/신용 악화)", "#FF9100"
    else:
        r.label, r.color = "Risk-Off (크레딧 리스크)", "#FF1744"
    if not r.reasons:
        r.reasons.append("특이 신호 없음")
    return r


def liquidity_regime_series() -> pd.Series:
    """일자별 순유동성 13주 변화율 — 백테스트에서 신호를 레짐별로 나누는 데 사용."""
    nl = net_liquidity()
    if nl.empty:
        return pd.Series(dtype=float)
    return nl.pct_change(13)

"""💸 실제 거래 비용 모델 — 수수료 · 미국 규제 수수료 · 미끄러짐(슬리피지) · 환전.

원칙 (자동매매용 데이터): 기록에는 '비용 빼기 전(그로스)' 가격만 남기고, 비용은 볼 때 적용한다.
  → 증권사 · 우대율이 바뀌어도 쌓인 기록을 다시 계산할 수 있다.
  → 신호를 거르는 기준(daytrade_data.COST_PCT)은 바꾸지 않는다 (바꾸면 신호가 달라져 기록이 끊긴다).

미국 주식 왕복 비용(%) = 매수 수수료 + 매도 수수료 + SEC 수수료(매도) + 미끄러짐 × 2 + (매번 환전이면) 환전 비용 × 2
  - 수수료: 증권사 · 우대율에 따라 다름 → ⚙️ 설정에서 고름. 모르면 기본 요율 0.25%(보수적).
  - SEC 수수료: 매도 금액의 0.00206% ($20.60 / 100만 달러, 2026-04-04부터 — SEC Fee Rate Advisory 2026-2).
  - FINRA TAF: 주당 $0.000195 (최대 $9.79) — 100만원 거래면 0.001달러 수준이라 무시.
  - 미끄러짐: 돌파 매수(가격에 닿으면 사는 주문)는 보통 조금 비싸게 체결 → 한쪽 0.05% 가정 (1년 재현 진입봉 1분 거래대금 중앙값 약 3,500만 달러 · 유동성 충분).
  - 환전: 통합증거금(원화로 주문 → 결제일 자동 환전)은 살 때 원→달러 환전이 일어남. 판 돈이 달러로 남아 다음 매수에 쓰이면
          거래마다 붙지 않는다. 판 돈을 매번 원화로 되돌리면 거래마다 두 번 붙는다 → 설정에서 고름.
"""
from __future__ import annotations

SEC_FEE_PCT = 0.00206          # 매도 금액 대비 % (2026-04-04 ~ )
DEFAULTS = {"us_fee": 0.25,    # 한 번 사거나 팔 때 수수료 % (모르면 기본 요율)
            "us_slip": 0.05,   # 한쪽 미끄러짐 %
            "fx_mode": "hold",  # hold = 판 돈을 달러로 두고 다시 씀 · each = 거래마다 원화로 되돌림
            "fx_spread": 1.0}  # 한 번 환전할 때 비용 % (우대 없음 가정 — 우대율 받으면 낮춤)
FEE_CHOICES = [0.25, 0.20, 0.15, 0.10, 0.09, 0.07, 0.05, 0.0]
SLIP_CHOICES = [0.0, 0.03, 0.05, 0.10, 0.20]
FX_SPREAD_CHOICES = [1.0, 0.5, 0.25, 0.1, 0.05]
OTHER = {"kr": 0.25, "crypto": 0.15}   # 한국(세금·수수료·미끄러짐) · 코인 — 기존 값 유지


def settings() -> dict:
    """현재 사용자의 비용 설정 (화면 밖 · 백그라운드에서는 기본값)."""
    s = dict(DEFAULTS)
    try:
        from . import userstore as US
        u = (US.get("settings", {}) or {}).get("cost") or {}
        for k in DEFAULTS:
            if u.get(k) is not None:
                s[k] = u[k] if k == "fx_mode" else float(u[k])
    except Exception:  # noqa: BLE001
        pass
    return s


def us_parts(s: dict | None = None) -> dict:
    """미국 왕복 비용 내역 (%)."""
    s = s or settings()
    fx = 2 * s["fx_spread"] if s["fx_mode"] == "each" else 0.0
    parts = {"수수료(살 때+팔 때)": 2 * s["us_fee"], "SEC 수수료(팔 때)": SEC_FEE_PCT, "미끄러짐(살 때+팔 때)": 2 * s["us_slip"], "환전": fx}
    parts["합계"] = sum(parts.values())
    return parts


def pct(market: str | None, s: dict | None = None) -> float:
    """왕복 비용 (%) — 한 번 사고팔 때 투자금 대비."""
    if market == "us":
        return us_parts(s)["합계"]
    return OTHER.get(market or "", 0.1)


def net_pct(gross_pct: float, market: str | None, s: dict | None = None) -> float:
    return gross_pct - pct(market, s)


def label(market: str | None, s: dict | None = None) -> str:
    """'수수료 0.61% 포함' 처럼 화면에 붙이는 짧은 말."""
    return f"비용 {pct(market, s):.2f}% 포함"


def scenarios(gross: list[float]) -> list[dict]:
    """1년 ✅ 거래(비용 전 %)에 여러 비용을 적용한 결과 — 설정 화면의 비교표."""
    out = []
    rows = [("우대 0.07% · 달러 유지", {"us_fee": 0.07, "us_slip": 0.05, "fx_mode": "hold", "fx_spread": 1.0}),
            ("우대 0.09% · 달러 유지", {"us_fee": 0.09, "us_slip": 0.05, "fx_mode": "hold", "fx_spread": 1.0}),
            ("기본 0.25% · 달러 유지", {"us_fee": 0.25, "us_slip": 0.05, "fx_mode": "hold", "fx_spread": 1.0}),
            ("우대 0.09% · 매번 환전(우대 90%)", {"us_fee": 0.09, "us_slip": 0.05, "fx_mode": "each", "fx_spread": 0.1}),
            ("기본 0.25% · 매번 환전(우대 없음)", {"us_fee": 0.25, "us_slip": 0.05, "fx_mode": "each", "fx_spread": 1.0})]
    for name, s in rows:
        c = us_parts(s)["합계"]
        n = [g - c for g in gross]
        out.append({"name": name, "cost": c, "n": len(n), "win": sum(x > 0 for x in n) / len(n) if n else None,
                    "avg": sum(n) / len(n) if n else None, "total": sum(n)})
    return out


def breakeven(gross: list[float]) -> float | None:
    """평균 수익이 0 이 되는 왕복 비용 (%)."""
    return sum(gross) / len(gross) if gross else None


_FX: dict = {"t": 0.0, "v": None}


def usdkrw() -> float | None:
    """지금 원/달러 (10분 캐시 · 실패하면 마지막 값)."""
    import time
    if _FX["v"] is not None and time.time() - _FX["t"] < 600:
        return _FX["v"]
    try:
        import yfinance as yf
        h = yf.Ticker("KRW=X").history(period="1d", interval="5m")
        if len(h):
            _FX.update(t=time.time(), v=round(float(h["Close"].iloc[-1]), 2))
    except Exception:  # noqa: BLE001
        pass
    return _FX["v"]

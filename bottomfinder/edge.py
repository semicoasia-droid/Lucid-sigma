"""✅ 검증된 조건 — 과거 재현으로 '승률이 가장 높으면서 수수료 뺀 손익비 ≥ 1 · 수익'이 확인된 스윙 신호 조건.

탐색 방법 (2026-12, 미국 125 · 한국 153 종목 10년 일봉):
  신호가 나온 날 종가로 판단 → 다음 날 시가 매수. 손절 = 신호일 종가 − k×ATR(14), 목표 = 진입 + m×R, 최대 H 거래일 보유.
  같은 날 손절·목표 둘 다 닿으면 손절로 계산, 왕복 비용(미국 0.10% · 한국 0.25%) 차감, 수수료 뺀 손익비 < 1 인 조합은 제외.
  앞 2/3 기간(~2023-12)에서 고르고 뒤 1/3(2023-12~)에서 확인, 연도별로도 75% 이상의 해에 수익인 조합만.
  승률 = 수수료 빼고 수익으로 끝난 비율 (보유 기간이 끝나 정리한 거래 포함).
  ※ 지금 상장된 종목으로 과거를 재현했기 때문에(생존 편향) 실제보다 조금 좋게 나왔을 수 있습니다.
"""
from __future__ import annotations

SWING = {
    ("bf", "kr"): {"text": "바닥 점수 60 이상 + 반전 신호(망치형·장악형·다이버전스·눌림) 동반",
                   "k": 3.0, "m": 1.5, "hold": 40, "win": 0.671, "avg_r": 0.512, "n": 228, "years": "8년 중 7년 수익"},
    ("bf", "us"): {"text": "시장 신호등 🔴(하락장) + 52주 고점보다 25% 이상 하락 + 반전 신호 동반",
                   "k": 3.0, "m": 3.0, "hold": 20, "win": 0.640, "avg_r": 0.340, "n": 397, "years": "6년 모두 수익"},
    ("pull", "kr"): {"text": "시장 신호등 🟢/🟡 + RSI 45 이하 + 6개월간 코스피보다 10%p 이상 강함 + 52주 고점 대비 −3~−25%",
                     "k": 3.0, "m": 2.0, "hold": 20, "win": 0.584, "avg_r": 0.309, "n": 279, "years": "8년 중 7년 수익"},
    ("pull", "us"): {"text": "RSI 45 이하 + 거래량 평소 1.5배 이상 + 6개월간 S&P500보다 10%p 이상 강함",
                     "k": 2.5, "m": 2.0, "hold": 20, "win": 0.573, "avg_r": 0.250, "n": 103, "years": "9년 중 7년 수익"},
}
BEFORE = {("bf", "kr"): (0.375, 0.248), ("bf", "us"): (0.430, 0.326), ("pull", "kr"): (0.440, 0.223), ("pull", "us"): (0.417, 0.189)}
KIND_KO = {"bf": "🔥 바닥 신호", "pull": "🚀 추세 눌림 매수"}
NOTE = ("미국 125 · 한국 153 종목 10년 일봉 재현 · 다음 날 시가 매수 · 수수료 포함 · 앞 기간에서 고르고 뒤 기간·연도별로 확인. "
        "지금 상장된 종목으로 재현해 실제보다 조금 좋게 나왔을 수 있습니다.")


def rule(kind: str, market: str) -> dict | None:
    return SWING.get((kind, market))


def plan(kind: str, market: str, close: float, atr: float) -> dict | None:
    r = rule(kind, market)
    if not r or not (close > 0 and atr > 0):
        return None
    stop = close - r["k"] * atr
    if stop <= 0:
        return None
    risk = close - stop
    return {"stop": stop, "target": close + r["m"] * risk, "hold": r["hold"], "risk_pct": risk / close * 100}


def bf_ok(market: str, score: float | None, trig: bool, near: float | None, light: float | None) -> bool:
    """바닥 신호 (오늘 종가 기준): 바닥 점수 ≥ 50 + 반전 트리거가 기본, 시장별 추가 조건."""
    if score is None or score < 50 or not trig:
        return False
    if market == "kr":
        return score >= 60
    if market == "us":
        return light is not None and light < 40 and near is not None and near <= -25
    return False


def pull_ok(market: str, r: dict, light: float | None) -> bool:
    """추세 눌림 (오늘 종가 기준). r: price, ema20/50/200, e50_up20, d20, rsi, near_high, vr20, rs6."""
    try:
        base = (r["price"] > r["ema200"] and r["ema50"] > r["ema200"] and r["e50_up20"] and -2.5 <= r["d20"] <= 2.0
                and r["rsi"] <= 65)
        if not base or r["rsi"] > 45 or r.get("rs6") is None or r["rs6"] <= 0.10:
            return False
        if market == "kr":
            return light is not None and light >= 40 and -25 <= r["near_high"] <= -3
        if market == "us":
            return (r.get("vr20") or 0) >= 1.5
    except (KeyError, TypeError):
        return False
    return False


def badge(kind: str, market: str) -> str:
    r = rule(kind, market)
    return "" if not r else f"✅ 검증 조건 · 과거 승률 {r['win'] * 100:.0f}% · 평균 {r['avg_r']:+.2f}R"


def _fmt(x) -> str:
    if x is None:
        return "-"
    return f"{x:,.0f}" if x >= 1000 else f"{x:,.2f}"


def rule_html(kind: str, market: str) -> str:
    """조건 · 과거 성적 한 줄 (모든 화면 공통)."""
    r = rule(kind, market)
    if not r:
        return ""
    b = BEFORE.get((kind, market))
    mk = "🇰🇷 한국" if market == "kr" else "🇺🇸 미국"
    before = f" (조건 없이: 승률 {b[0] * 100:.0f}% · {b[1]:+.2f}R)" if b else ""
    return (f"<div style='font-size:13px;line-height:1.6;margin:2px 0 8px'><b>{mk} · {KIND_KO[kind]}</b> · "
            f"과거 10년 승률 <b>{r['win'] * 100:.0f}%</b> <span style='opacity:.75'>({r['n']}회 · {r['years']})</span>"
            f"<details style='font-size:12px;opacity:.8;margin-top:2px'><summary style='cursor:pointer'>조건 · 사고파는 법</summary>"
            f"조건: {r['text']}<br>사는 법: 신호 다음 날 장 시작에 사고, 손절가나 목표가(손절폭의 {r['m']:g}배)에 닿으면 팔기 · "
            f"최대 {r['hold']}거래일 보유<br>1회 평균 {r['avg_r']:+.2f}R{before}</details></div>")


def _short(name) -> str:
    try:
        from .ui import short_name
        return short_name(name, 20)
    except Exception:  # noqa: BLE001
        return str(name or "")[:18]


def rows_html(rows: list[dict], kind: str, limit: int = 8) -> str:
    """검증 조건 통과 종목 목록 (row: ticker, name, market, price, edge_stop, edge_target, edge_hold)."""
    out = ("<style>.eg-row{display:flex;justify-content:space-between;gap:10px;align-items:center;padding:6px 0;"
           "border-bottom:1px dashed #1E2433;font-size:13px}.eg-row:last-child{border-bottom:none}"
           ".eg-row .n{color:#E6E8EE;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}"
           ".eg-row .r{color:#9AA0B4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-variant-numeric:tabular-nums}"
           "@media(max-width:640px){.eg-row{flex-direction:column;align-items:stretch;gap:2px}"
           ".eg-row .n,.eg-row .r{max-width:100%}.eg-row .r{white-space:normal;overflow-wrap:anywhere;font-size:12px;line-height:1.45}}"
           "</style>") if rows else ""
    for r in rows[:limit]:
        px, st_, tg = r.get("price"), r.get("edge_stop"), r.get("edge_target")
        dn = f"{(st_ / px - 1) * 100:+.1f}%" if px and st_ else ""
        up = f"{(tg / px - 1) * 100:+.1f}%" if px and tg else ""
        out += (f"<div class='eg-row'><span class='n'>✅ {_short(r.get('name') or r['ticker'])}</span>"
                f"<span class='r'>{r['ticker']} · {_fmt(px)} → 손절 {_fmt(st_)} ({dn}) · 목표 {_fmt(tg)} ({up}) · "
                f"{int(r['edge_hold']) if r.get('edge_hold') else ''}일 보유</span></div>")
    return out


def box(inner: str) -> str:
    return ("<div style='background:linear-gradient(160deg,#171B26 0%,#131722 100%);border:1px solid #23283A;border-radius:14px;"
            f"padding:10px 14px;margin:4px 0 12px'>{inner}</div>")

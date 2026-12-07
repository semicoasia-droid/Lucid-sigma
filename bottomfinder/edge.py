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
    # 추세 눌림 — 2026-12 재탐색 (5,231개 조합, 2023년까지 자료로 고르고 2024년~ 자료로 따로 확인, 같은 출구로 '아무 날이나 샀을 때'와 비교)
    #   핵심 = 상승 추세 + 6개월 주도주 + '깊은' 눌림(20일선보다 ATR 2배 이상 아래). 출구 = 목표 +1 ATR · 손절 −3/−4 ATR · 최대 20거래일.
    #   예전 조건(20일선 근처 · RSI 40~65)은 20일 뒤 상승 확률이 아무 날이나 산 것과 같아(약 50%) 우위가 없었다.
    ("pull", "kr"): {"text": "상승 추세(200일선 위 · 50일선이 200일선 위에서 오르는 중) + 6개월간 코스피보다 10%p 이상 강함 "
                             "+ 오늘 종가가 20일선보다 하루 평균 움직임(ATR)의 2배 이상 아래로 깊게 눌림",
                     "k": 3.0, "tgt_atr": 1.0, "hold": 20, "win": 0.828, "avg_pct": 2.92, "n": 268, "years": "9년 중 8년 수익",
                     "test": (106, 0.858), "up20": (0.616, 0.495)},
    ("pull", "us"): {"text": "상승 추세(200일선 위 · 50일선이 200일선 위에서 오르는 중) + 6개월간 S&P500보다 10%p 이상 강함 "
                             "+ 20일선보다 ATR 2배 이상 아래로 깊게 눌림 + 오늘 그날 범위의 아래쪽 25% 안에서 마감",
                     "k": 4.0, "tgt_atr": 1.0, "hold": 20, "win": 0.833, "avg_pct": 1.55, "n": 377, "years": "9년 모두 수익",
                     "test": (145, 0.821), "up20": (0.618, 0.559), "weak": True},
}
BEFORE = {("bf", "kr"): (0.375, 0.248), ("bf", "us"): (0.430, 0.326)}
# 추세 눌림: 같은 출구(목표 +1 ATR · 손절 −3/−4 ATR · 20일)로 '아무 날이나 샀을 때'의 승률 · 1회 평균 %
BEFORE_PCT = {("pull", "kr"): (0.715, 0.11), ("pull", "us"): (0.777, 0.49)}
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
    target = close + r["tgt_atr"] * atr if r.get("tgt_atr") else close + r["m"] * risk
    return {"stop": stop, "target": target, "hold": r["hold"], "risk_pct": risk / close * 100}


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
    """추세 눌림 (오늘 종가 기준). r: price, ema20/50/200, e50_up20, d20, rs6, ibs.
    시장 신호등은 과거 확인에서 성적을 올리지 못해 조건에서 뺐다 (light 인자는 호환용으로만 남김)."""
    try:
        if not (r["price"] > r["ema200"] and r["ema50"] > r["ema200"] and r["e50_up20"]
                and r.get("rs6") is not None and r["rs6"] > 0.10 and r["d20"] <= -2.0):
            return False
        if market == "kr":
            return True
        if market == "us":
            return r.get("ibs") is not None and r["ibs"] < 0.25
    except (KeyError, TypeError):
        return False
    return False


def badge(kind: str, market: str) -> str:
    r = rule(kind, market)
    if not r:
        return ""
    avg = f"평균 {r['avg_pct']:+.1f}%" if "avg_pct" in r else f"평균 {r['avg_r']:+.2f}R"
    return f"✅ 검증 조건 · 과거 승률 {r['win'] * 100:.0f}% · {avg}"


def summary(kind: str, market: str) -> str:
    """한 줄 성적 (홈 '오늘의 후보'): 과거 승률 · 같은 방식으로 아무 날이나 샀을 때 · 규칙을 정한 뒤 확인한 성적."""
    r = rule(kind, market)
    if not r or "avg_pct" not in r:
        return ""
    b = BEFORE_PCT.get((kind, market))
    txt = f"과거 9년 {r['n']}번 중 {r['win'] * 100:.0f}%가 수익으로 끝남 · 1회 평균 {r['avg_pct']:+.1f}%"
    if b:
        txt += f" (같은 방식으로 아무 날이나 샀을 때 {b[0] * 100:.0f}% · {b[1]:+.1f}%)"
    if r.get("test"):
        txt += f" · 규칙을 정한 뒤 확인한 2024년~ {r['test'][0]}번 중 {r['test'][1] * 100:.0f}%"
    return txt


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
    if "tgt_atr" in r:
        bp = BEFORE_PCT.get((kind, market))
        before = f" (같은 방식으로 아무 날이나 샀을 때: 승률 {bp[0] * 100:.0f}% · {bp[1]:+.1f}%)" if bp else ""
        how = (f"사는 법: 장 마감 때 조건이 맞으면 다음 날 장 시작에 사고, 목표가(산 값 + 하루 평균 움직임 {r['tgt_atr']:g}배)나 "
               f"손절가(산 값 − {r['k']:g}배)에 닿으면 팔기 · 최대 {r['hold']}거래일 보유")
        avg = f"1회 평균 {r['avg_pct']:+.1f}%{before}"
        test = (f"<br>규칙은 2023년까지 자료로 정하고, 2024년 이후 자료로 따로 확인: {r['test'][0]}번 중 {r['test'][1] * 100:.0f}% 수익"
                if r.get("test") else "")
        weak = "<br>⚠️ 미국은 아무 날이나 샀을 때보다 낫긴 하지만 차이가 크지 않아요 — 참고용으로 보세요." if r.get("weak") else ""
    else:
        before = f" (조건 없이: 승률 {b[0] * 100:.0f}% · {b[1]:+.2f}R)" if b else ""
        how = (f"사는 법: 신호 다음 날 장 시작에 사고, 손절가나 목표가(손절폭의 {r['m']:g}배)에 닿으면 팔기 · "
               f"최대 {r['hold']}거래일 보유")
        avg, test, weak = f"1회 평균 {r['avg_r']:+.2f}R{before}", "", ""
    return (f"<div style='font-size:13px;line-height:1.6;margin:2px 0 8px'><b>{mk} · {KIND_KO[kind]}</b> · "
            f"과거 승률 <b>{r['win'] * 100:.0f}%</b> <span style='opacity:.75'>({r['n']}회 · {r['years']})</span>"
            f"<details style='font-size:12px;opacity:.8;margin-top:2px'><summary style='cursor:pointer'>조건 · 사고파는 법</summary>"
            f"조건: {r['text']}<br>{how}<br>{avg}{test}{weak}</details></div>")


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

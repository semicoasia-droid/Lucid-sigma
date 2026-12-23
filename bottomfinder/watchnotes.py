"""⭐ 관심종목 '챙겨 볼 것' — 사고팔기 전에 놓치면 곤란한 사실만 모은다 (방향 예측이 아님, 참고용).

실적 발표 임박 · 상승 흐름 꺾임 · 고점 신호 · 평소보다 큰 움직임 · 거래량 급증, 그리고 서로 같이 움직이는 묶음.
"""
from __future__ import annotations

from .watchrank import _n

EARN_DAYS = 7      # 실적 발표 며칠 전부터 알릴지
BIG_MOVE = 2.0     # 오늘 움직임이 하루 평균의 몇 배 이상이면
VOL_X = 2.0        # 거래량이 20일 평균의 몇 배 이상이면
CORR = 0.7         # 최근 3개월 하루 움직임이 이만큼 닮으면 '같이 움직임'
RED, ORANGE, GREY = "#FF5252", "#FF9100", "#FFD54F"


def notes(s: dict | None, chg=None, earn: dict | None = None) -> list[tuple[int, str, str, str]]:
    """[(중요도 작을수록 먼저, 짧은 말, 색, 풀어 쓴 설명)]"""
    s, out = s or {}, []
    d = _n((earn or {}).get("days"))
    if d is not None and 0 <= d <= EARN_DAYS:
        when = "오늘" if d == 0 else "내일" if d == 1 else f"{d:.0f}일 뒤"
        out.append((0 if d <= 2 else 2, "실적 오늘" if d == 0 else f"실적 D-{d:.0f}", RED if d <= 2 else ORANGE,
                    f"{when} 실적 발표{' (예상 날짜)' if (earn or {}).get('guess') else ''} — 하루에 크게 오르내릴 수 있어요"))
    if (s.get("trend") or "").startswith("🔴"):
        out.append((1, "상승 흐름 꺾임", RED, "오늘 긴 상승 흐름이 꺾였어요 — 갖고 있다면 확인하세요"))
    chg, atr = _n(chg), _n(s.get("atrp"))
    if chg is not None and atr and abs(chg) >= BIG_MOVE * atr:
        out.append((1, "급등" if chg > 0 else "급락", RED if chg < 0 else ORANGE,
                    f"오늘 {chg:+.1f}% — 평소 하루 움직임({atr:.1f}%)의 {abs(chg) / atr:.1f}배예요. 뉴스를 먼저 확인하세요"))
    top = _n(s.get("top"))
    if "고점" in (s.get("sig") or "") or (top is not None and top >= 60):
        out.append((3, "고점 신호", ORANGE, "많이 올라 과열된 상태예요 — 급하게 따라 사지 않도록 주의"))
    v = _n(s.get("volx"))
    if v is not None and v >= VOL_X:
        out.append((4, f"거래량 {v:.1f}배", GREY, f"거래량이 평소의 {v:.1f}배 — 관심이 갑자기 몰렸어요"))
    return sorted(out, key=lambda x: x[0])


def groups(scores: dict, tickers) -> list[list[str]]:
    """최근 3개월 하루 움직임이 서로 닮은 종목 묶음 (3종목 이상, 큰 묶음부터). 묶음 안의 모든 짝이 기준을 넘어야 한다."""
    import numpy as np
    R: dict[str, dict] = {}
    for t in dict.fromkeys(tickers):
        r = (scores.get(t) or {}).get("ret3m")
        if isinstance(r, dict) and len(r) >= 40:
            R[t] = r
    ts = list(R)
    ok: dict[tuple[str, str], float] = {}
    for i, a in enumerate(ts):
        for b in ts[i + 1:]:
            if (a.endswith((".KS", ".KQ"))) != (b.endswith((".KS", ".KQ"))):   # 장 열리는 시간이 달라 날짜끼리 비교할 수 없음
                continue
            days = [k for k in R[a] if k in R[b]]
            if len(days) < 40:
                continue
            x, y = np.array([R[a][k] for k in days]), np.array([R[b][k] for k in days])
            if x.std() > 0 and y.std() > 0:
                c = float(np.corrcoef(x, y)[0, 1])
                if c >= CORR:
                    ok[(a, b)] = ok[(b, a)] = c
    left, out = set(ts), []
    while True:
        best: list[str] = []
        for t in sorted(left):
            g = [t]
            for u in sorted((u for u in left if (t, u) in ok), key=lambda u: (-ok[(t, u)], u)):
                if all((u, w) in ok for w in g):
                    g.append(u)
            if len(g) > len(best):
                best = g
        if len(best) < 3:
            return out
        out.append(best)
        left -= set(best)

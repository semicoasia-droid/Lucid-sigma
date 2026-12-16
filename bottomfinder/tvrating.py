"""📊 기술 등급 — 트레이딩뷰 '기술적 분석' 게이지와 같은 방식 (이동평균 15개 + 오실레이터 11개의 매수·매도·중립 투표).

트레이딩뷰가 공개한 판정 규칙을 그대로 계산한다 (일부 복잡한 조건은 같은 뜻의 간단한 형태로).
  이동평균: 가격이 평균보다 위면 매수, 아래면 매도
  오실레이터: 과매도에서 돌아서면 매수, 과매수에서 꺾이면 매도, 그 밖은 중립
  등급 = (매수 − 매도) / 개수 → 이동평균 쪽 · 오실레이터 쪽 평균
     > +0.5 강력 매수 · > +0.1 매수 · ±0.1 중립 · < −0.1 매도 · < −0.5 강력 매도
추세의 '지금 상태'를 한 단어로 요약할 뿐, 앞으로의 수익을 보장하는 신호가 아니다.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LABELS = [(0.5, "강력 매수", "#00E676"), (0.1, "매수", "#69F0AE"), (-0.1, "중립", "#B0B4C0"), (-0.5, "매도", "#FF8A80"), (-9, "강력 매도", "#FF5252")]


def label(v: float | None) -> tuple[str, str]:
    if v is None or not np.isfinite(v):
        return "-", "#8B90A0"
    for th, lab, col in LABELS:
        if v > th or th == -9:
            return lab, col
    return "중립", "#B0B4C0"


def _rma(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1 / n, adjust=False).mean()


def _wma(s: pd.Series, n: int) -> pd.Series:
    w = np.arange(1, n + 1, dtype=float)
    return s.rolling(n).apply(lambda x: float(np.dot(x, w) / w.sum()), raw=True)


def rating(df: pd.DataFrame) -> dict | None:
    """df: open/high/low/close(/volume) 봉. 최근 봉 기준 등급."""
    if df is None or len(df) < 60:
        return None
    d = df.dropna(subset=["close"]).copy()
    c, h, l = d["close"].astype(float), d["high"].astype(float), d["low"].astype(float)
    v = d["volume"].astype(float) if "volume" in d else pd.Series(1.0, index=d.index)
    px = float(c.iloc[-1])
    ma_votes: list[tuple[str, int]] = []
    for n in (10, 20, 30, 50, 100, 200):
        for kind, s in (("SMA", c.rolling(n).mean()), ("EMA", c.ewm(span=n, adjust=False).mean())):
            if len(c) >= n and np.isfinite(s.iloc[-1]):
                ma_votes.append((f"{kind}{n}", 1 if s.iloc[-1] < px else -1 if s.iloc[-1] > px else 0))
    conv = (h.rolling(9).max() + l.rolling(9).min()) / 2
    base = (h.rolling(26).max() + l.rolling(26).min()) / 2
    if np.isfinite(base.iloc[-1]):
        ma_votes.append(("일목 기준선", 1 if (px > base.iloc[-1] and conv.iloc[-1] > base.iloc[-1]) else
                         -1 if (px < base.iloc[-1] and conv.iloc[-1] < base.iloc[-1]) else 0))
    vw = (c * v).rolling(20).sum() / v.rolling(20).sum()
    if np.isfinite(vw.iloc[-1]):
        ma_votes.append(("VWMA20", 1 if vw.iloc[-1] < px else -1))
    hull = _wma(2 * _wma(c, 4) - _wma(c, 9), 3)
    if np.isfinite(hull.iloc[-1]):
        ma_votes.append(("HMA9", 1 if hull.iloc[-1] < px else -1))

    osc: list[tuple[str, int]] = []
    up = c.diff()
    rs = _rma(up.clip(lower=0), 14) / _rma((-up).clip(lower=0), 14)
    rsi = 100 - 100 / (1 + rs)
    osc.append(("RSI14", 1 if rsi.iloc[-1] < 30 and rsi.iloc[-1] > rsi.iloc[-2] else -1 if rsi.iloc[-1] > 70 and rsi.iloc[-1] < rsi.iloc[-2] else 0))
    k = 100 * (c - l.rolling(14).min()) / (h.rolling(14).max() - l.rolling(14).min())
    k = k.rolling(3).mean()
    dd = k.rolling(3).mean()
    osc.append(("스토캐스틱", 1 if k.iloc[-1] < 20 and k.iloc[-1] > dd.iloc[-1] else -1 if k.iloc[-1] > 80 and k.iloc[-1] < dd.iloc[-1] else 0))
    tp = (h + l + c) / 3
    md = tp.rolling(20).apply(lambda x: float(np.mean(np.abs(x - x.mean()))), raw=True)
    cci = (tp - tp.rolling(20).mean()) / (0.015 * md)
    osc.append(("CCI20", 1 if cci.iloc[-1] < -100 and cci.iloc[-1] > cci.iloc[-2] else -1 if cci.iloc[-1] > 100 and cci.iloc[-1] < cci.iloc[-2] else 0))
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    pdm = (h.diff()).where((h.diff() > -l.diff()) & (h.diff() > 0), 0.0)
    mdm = (-l.diff()).where((-l.diff() > h.diff()) & (-l.diff() > 0), 0.0)
    atr = _rma(tr, 14)
    pdi, mdi = 100 * _rma(pdm, 14) / atr, 100 * _rma(mdm, 14) / atr
    adx = _rma(100 * (pdi - mdi).abs() / (pdi + mdi), 14)
    rising = adx.iloc[-1] > adx.iloc[-2]
    osc.append(("ADX14", 1 if adx.iloc[-1] > 20 and pdi.iloc[-1] > mdi.iloc[-1] and rising else
                -1 if adx.iloc[-1] > 20 and mdi.iloc[-1] > pdi.iloc[-1] and rising else 0))
    mid = (h + l) / 2
    ao = mid.rolling(5).mean() - mid.rolling(34).mean()
    osc.append(("AO", 1 if ao.iloc[-1] > 0 and ao.iloc[-1] > ao.iloc[-2] else -1 if ao.iloc[-1] < 0 and ao.iloc[-1] < ao.iloc[-2] else 0))
    mom = c - c.shift(10)
    osc.append(("모멘텀10", 1 if mom.iloc[-1] > mom.iloc[-2] else -1 if mom.iloc[-1] < mom.iloc[-2] else 0))
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    sig = macd.ewm(span=9, adjust=False).mean()
    osc.append(("MACD", 1 if macd.iloc[-1] > sig.iloc[-1] else -1 if macd.iloc[-1] < sig.iloc[-1] else 0))
    srsi = (rsi - rsi.rolling(14).min()) / (rsi.rolling(14).max() - rsi.rolling(14).min()) * 100
    sk = srsi.rolling(3).mean()
    sd = sk.rolling(3).mean()
    osc.append(("스토캐스틱 RSI", 1 if sk.iloc[-1] < 20 and sk.iloc[-1] > sd.iloc[-1] else -1 if sk.iloc[-1] > 80 and sk.iloc[-1] < sd.iloc[-1] else 0))
    wr = -100 * (h.rolling(14).max() - c) / (h.rolling(14).max() - l.rolling(14).min())
    osc.append(("윌리엄스 %R", 1 if wr.iloc[-1] < -80 and wr.iloc[-1] > wr.iloc[-2] else -1 if wr.iloc[-1] > -20 and wr.iloc[-1] < wr.iloc[-2] else 0))
    e13 = c.ewm(span=13, adjust=False).mean()
    bbp = (h - e13) + (l - e13)
    osc.append(("불베어 파워", 1 if bbp.iloc[-1] > 0 and bbp.iloc[-1] > bbp.iloc[-2] else -1 if bbp.iloc[-1] < 0 and bbp.iloc[-1] < bbp.iloc[-2] else 0))
    bp = c - pd.concat([l, c.shift()], axis=1).min(axis=1)
    uo = 100 * (4 * bp.rolling(7).sum() / tr.rolling(7).sum() + 2 * bp.rolling(14).sum() / tr.rolling(14).sum()
                + bp.rolling(28).sum() / tr.rolling(28).sum()) / 7
    osc.append(("얼티밋 오실레이터", 1 if uo.iloc[-1] > 70 else -1 if uo.iloc[-1] < 30 else 0))

    def agg(votes):
        votes = [(n, x) for n, x in votes if x is not None]
        if not votes:
            return None, 0, 0, 0
        b = sum(1 for _, x in votes if x > 0)
        s = sum(1 for _, x in votes if x < 0)
        return (b - s) / len(votes), b, s, len(votes) - b - s

    ma_v, ma_b, ma_s, ma_n = agg(ma_votes)
    os_v, os_b, os_s, os_n = agg(osc)
    parts = [x for x in (ma_v, os_v) if x is not None]
    allv = sum(parts) / len(parts) if parts else None
    return {"all": allv, "ma": ma_v, "osc": os_v, "buy": ma_b + os_b, "sell": ma_s + os_s, "neutral": ma_n + os_n,
            "ma_votes": ma_votes, "osc_votes": osc, "asof": d.index[-1]}


def weekly(df: pd.DataFrame) -> pd.DataFrame:
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in df:
        agg["volume"] = "sum"
    return df.resample("W-FRI").agg(agg).dropna(subset=["close"])


def multi(df: pd.DataFrame) -> dict:
    """{"일봉": rating, "주봉": rating}."""
    out = {}
    try:
        out["일봉"] = rating(df.tail(400))
    except Exception:  # noqa: BLE001
        out["일봉"] = None
    try:
        out["주봉"] = rating(weekly(df))
    except Exception:  # noqa: BLE001
        out["주봉"] = None
    return out


def chips_html(m: dict) -> str:
    """차트 머리글에 붙일 한 줄 — '기술 등급 일봉 매수 · 주봉 중립'."""
    parts = []
    for k in ("일봉", "주봉"):
        r = m.get(k)
        if not r:
            continue
        lab, col = label(r["all"])
        parts.append(f"<span style='color:#8B90A0'>{k}</span> <b style='color:{col}'>{lab}</b>")
    if not parts:
        return ""
    return ("<span style='font-size:13px;border:1px solid #2A2E39;border-radius:8px;padding:2px 8px;white-space:nowrap' "
            "title='트레이딩뷰 방식: 이동평균 15개 + 오실레이터 11개의 매수·매도 투표'>📊 기술 등급 " + " · ".join(parts) + "</span>")


def detail_md(m: dict) -> str:
    """펼쳐 보기 — 시간대별 매수/매도/중립 개수와 지표별 판정."""
    L = []
    nm = {1: "매수", -1: "매도", 0: "중립"}
    for k in ("일봉", "주봉"):
        r = m.get(k)
        if not r:
            continue
        lab, _ = label(r["all"])
        L.append(f"**{k} — {lab}** (매수 {r['buy']} · 중립 {r['neutral']} · 매도 {r['sell']})  ")
        L.append(f"이동평균 {label(r['ma'])[0]}: " + ", ".join(f"{n} {nm[x]}" for n, x in r["ma_votes"]) + "  ")
        L.append(f"오실레이터 {label(r['osc'])[0]}: " + ", ".join(f"{n} {nm[x]}" for n, x in r["osc_votes"]))
        L.append("")
    L.append("트레이딩뷰 '기술적 분석' 게이지와 같은 방식으로 계산했어요. 지금 추세를 한 단어로 요약한 것이지, "
             "앞으로의 수익을 보장하는 신호는 아니에요.")
    return "\n".join(L)


def verdict(tech: float | None, bottom: float | None, top: float | None) -> tuple[str, str, str]:
    """🧭 한 줄 종합 — 추세(기술 등급)와 바닥/고점 점수가 서로 달라 헷갈리지 않게 하나로 묶는다.
    (짧은 말, 색, 풀어 쓴 설명) · 참고용 요약이지 수익 보장 신호가 아님."""
    t = tech if tech is not None else 0.0
    b, h = bottom or 0, top or 0
    if t <= -0.1 and b >= 60:
        return "떨어지는 중 · 바닥 신호", "#FFD54F", "아직 내려가는 추세지만 바닥 신호도 강해요 → 한 번에 사지 말고 나눠서 조금씩, 손절선은 꼭 지키기"
    if t <= -0.1:
        return "하락 중 → 지켜보기", "#FF5252", "내려가는 추세이고 바닥 신호도 약해요 → 새로 사기보다 지켜보기 · 갖고 있다면 손절선 확인"
    if t >= 0.1 and h >= 60:
        return "오르는 중 · 과열", "#FF9100", "오르는 추세지만 고점 신호가 강해요 → 새로 따라 사지 말고, 갖고 있다면 일부 수익 챙기기"
    if t >= 0.1:
        return "오르는 중", "#00E676", "오르는 추세예요 → 갖고 있다면 계속 들고 가되 손절선(또는 추세선)을 지키기"
    if b >= 60:
        return "옆걸음 · 바닥 신호", "#FFD54F", "방향은 뚜렷하지 않지만 바닥 신호가 있어요 → 조금씩 모으기 검토"
    return "방향 없음 → 기다리기", "#B0B4C0", "뚜렷한 방향도 신호도 없어요 → 기다리기"


def chart_badge(m: dict) -> dict | None:
    """차트 위쪽 버튼용 {"short", "color", "html"}."""
    import html as _h
    d_, w_ = m.get("일봉"), m.get("주봉")
    if not d_:
        return None
    lab, col = label(d_["all"])
    short = f"일 {lab}" + (f" · 주 {label(w_['all'])[0]}" if w_ else "")
    nm = {1: "매수", -1: "매도", 0: "중립"}
    parts = []
    for k, r in (("일봉", d_), ("주봉", w_)):
        if not r:
            continue
        l_, c_ = label(r["all"])
        parts.append(f"<div style='margin-bottom:8px'><b>{k} — <span style='color:{c_}'>{l_}</span></b> "
                     f"(매수 {r['buy']} · 중립 {r['neutral']} · 매도 {r['sell']})<br>"
                     f"이동평균 {label(r['ma'])[0]}: " + _h.escape(", ".join(f"{n} {nm[x]}" for n, x in r["ma_votes"])) + "<br>"
                     f"오실레이터 {label(r['osc'])[0]}: " + _h.escape(", ".join(f"{n} {nm[x]}" for n, x in r["osc_votes"])) + "</div>")
    parts.append("<div style='color:#9AA0B4'>트레이딩뷰 '기술적 분석' 게이지와 같은 방식이에요. 지금 추세를 요약한 것이지 수익을 보장하는 신호는 아니에요. (눌러서 닫기)</div>")
    return {"short": short, "color": col, "html": "".join(parts)}

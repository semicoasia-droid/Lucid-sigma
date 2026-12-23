"""종합 점수 엔진: 바닥 점수 · 고점 점수 · 매크로 레짐 · 매매 플랜.

모든 하위 항목은 0~1 (1 = 신호 강함) 로 정규화한 뒤 가중 평균 → 0~100.
데이터가 없는 항목은 빠지고 남은 가중치로 다시 환산하며, 커버리지가 낮으면 중립(50) 쪽으로 수축한다.

시장별 구성
  미국 주식 : 차트 30 · 밸류(+어닝 리비전) 25 · 심리/파생 20 · 스마트머니(13F+Form4) 25
  한국 주식 : 차트 30 · 밸류(네이버 컨센서스) 25 · 심리 15 · 수급(외국인·기관) 30
  코인     : 차트 30 · 사이클/온체인 25 · 선물 항복 25 · 심리 20
  최종 바닥 점수 = 가중 평균 × 매크로 레짐 배수(0.70~1.10)
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import config as C
from . import crypto as CR
from . import data as D
from . import korea as K
from . import macro as M
from . import system as SYS
from . import technical as T
from .technical import lin1


@dataclass
class Item:
    name: str
    value: str
    score: float | None  # 0~1
    weight: float
    note: str = ""


@dataclass
class Block:
    title: str
    items: list[Item] = field(default_factory=list)
    extra: dict = field(default_factory=dict)
    cap: float | None = None  # 가치 함정 등으로 점수 상한

    def _valid(self):
        return [(i.score, i.weight) for i in self.items if i.score is not None and not np.isnan(i.score) and i.weight > 0]

    @property
    def coverage(self) -> float:
        tot = sum(i.weight for i in self.items) or 1
        return sum(w for _, w in self._valid()) / tot

    @property
    def score(self) -> float | None:
        valid = self._valid()
        if not valid:
            return None
        w = sum(x[1] for x in valid)
        raw = sum(s * wt for s, wt in valid) / w * 100
        k = min(1.0, self.coverage / 0.6)
        s = 50 + (raw - 50) * k
        return min(s, self.cap) if self.cap is not None else s


def _pct(x, digits=1):
    return "-" if x is None else f"{x * 100:+.{digits}f}%"


f = D.safe_float


# ===========================================================================
# 1. 밸류에이션
# ===========================================================================

def pe_band_from_eps(eps_avail: pd.Series, px: pd.DataFrame) -> dict | None:
    eps_avail = eps_avail.sort_index()
    eps_daily = eps_avail.reindex(px.index.union(eps_avail.index)).ffill().reindex(px.index)
    pe = px["close"] / eps_daily
    pe = pe[(eps_daily > 0) & pe.notna()].iloc[-252 * 5:]  # 최근 5년
    if len(pe) < 250 or not (float(eps_daily.iloc[-1]) > 0):   # 지금 적자 → PER 적정가 의미 없음 (음수 적정가 · '아주 쌈' 오판 방지)
        return None
    cur_pe = float(pe.iloc[-1])
    vals = eps_avail[eps_avail.index >= px.index[0]]
    # 경기순환 이익: 연간 EPS 가 3배 이상 출렁이거나 적자 이력 → PER 밴드가 왜곡됨 (저점 이익 때 PER 폭등)
    cyclical = bool(len(vals) >= 2 and ((vals <= 0).any() or vals.max() / max(vals[vals > 0].min(), 1e-9) > 3))
    return {"pe": pe, "eps_daily": eps_daily, "q": pe.quantile([0.1, 0.25, 0.5, 0.75, 0.9]).clip(4, 60), "cur_pe": cur_pe,
            "cur_eps": float(eps_daily.iloc[-1]), "pct_rank": float((pe < cur_pe).mean()), "years": len(pe) / 252,
            "cyclical": cyclical}


def pe_band(ticker: str, px: pd.DataFrame) -> dict | None:
    """연간 EPS(공시 75일 후 적용) + 최근 TTM 으로 일별 PER 밴드."""
    if K.is_korean(ticker):
        eps = K.annual_eps_series(K.code_of(ticker))
        if eps.empty or (eps <= 0).all():
            return None
        eps.index = eps.index + pd.Timedelta(days=75)
        st = K.key_stats(K.code_of(ticker))
        if st.get("eps"):
            eps.loc[px.index[-1] - pd.Timedelta(days=1)] = st["eps"]
        return pe_band_from_eps(eps, px)
    eps = D.annual_eps(ticker)
    if eps.empty or (eps <= 0).all():
        return None
    e = eps.copy()
    e.index = e.index + pd.Timedelta(days=75)
    q = D.quarterly_eps(ticker)
    if len(q) >= 4:
        e.loc[q.index[-1] + pd.Timedelta(days=40)] = q.iloc[-4:].sum()
    return pe_band_from_eps(e, px)


def _band_items(b: Block, band, price, fwd_eps, w_band=25, w_gap=15):
    if band:
        b.extra["band"] = band
        med = float(band["q"].loc[0.5])
        cyc = band.get("cyclical")
        # 경기순환주는 피크 예상 EPS × 과거 PER 이 터무니없이 커지므로 확정 EPS 를 쓰고 가중치를 절반으로
        base_eps = band["cur_eps"] if cyc or not (fwd_eps and fwd_eps > 0) else fwd_eps
        fair = base_eps * med
        b.extra.update(fair=fair, fair_bear=base_eps * float(band["q"].loc[0.1]), fair_bull=base_eps * float(band["q"].loc[0.9]))
        note = " ⚠ 경기순환 이익(EPS 변동 큼) — 신뢰도 낮아 가중치 ½" if cyc else ""
        k = 0.5 if cyc else 1.0
        b.items.append(Item("과거 PER 밴드 위치 (5년)", f"현재 {band['cur_pe']:.1f}배 / 중앙 {med:.1f}배 (하위 {band['pct_rank'] * 100:.0f}%)",
                            1 - band["pct_rank"], w_band * k, f"{band['years']:.1f}년 이력. 밴드 하단일수록 저평가{note}"))
        b.items.append(Item("적정가 대비 괴리", f"적정가 {fair:,.2f} (EPS {base_eps:,.2f} × 중앙 PER) → {_pct(price / fair - 1)}",
                            lin1(price / fair - 1, 0.15, -0.30), w_gap * k, "적정가보다 30% 싸면 만점" + note))
    else:
        b.items.append(Item("과거 PER 밴드 위치", "이력 부족/적자", None, w_band))
        b.items.append(Item("적정가 대비 괴리", "-", None, w_gap))


def earnings_revision(ticker: str) -> dict | None:
    """애널리스트 EPS 추정치 30일/90일 변화 + 상향/하향 건수."""
    tr = D.eps_trend(ticker)
    if tr.empty or "current" not in tr.columns:
        return None
    out = {}
    for per in ("0y", "+1y"):
        if per in tr.index:
            row = tr.loc[per]
            cur, d30, d90 = f(row.get("current")), f(row.get("30daysAgo")), f(row.get("90daysAgo"))
            if cur is not None and d30:   # 예상치가 음수(적자)여도 방향이 맞게: (지금 − 전) ÷ |전|
                out[f"{per}_30"] = (cur - d30) / abs(d30)
            if cur is not None and d90:
                out[f"{per}_90"] = (cur - d90) / abs(d90)
    rv = D.eps_revisions(ticker)
    if not rv.empty:
        up = sum(f(rv.loc[p].get("upLast30days")) or 0 for p in rv.index if p in ("0y", "+1y"))
        dn = sum(f(rv.loc[p].get("downLast30days")) or 0 for p in rv.index if p in ("0y", "+1y"))
        out["up30"], out["down30"] = up, dn
    out["table"] = tr
    return out or None


def valuation_block_us(ticker: str, px: pd.DataFrame) -> Block:
    inf = D.info(ticker)
    b = Block("밸류에이션 (실적×멀티플 + 어닝 리비전)")
    price = float(px["close"].iloc[-1])
    fwd_eps = f(inf.get("forwardEps"))
    _band_items(b, pe_band(ticker, px), price, fwd_eps, 22, 13)

    tgt, tlow = f(inf.get("targetMeanPrice")), f(inf.get("targetLowPrice"))
    if tgt:
        up = tgt / price - 1
        s = lin1(up, -0.05, 0.40)
        if tlow and price < tlow:
            s = min(1.0, s + 0.2)
        b.items.append(Item("애널리스트 목표가 여력", f"평균 {tgt:,.2f} ({_pct(up)}), 최저 {tlow or '-'} · {inf.get('numberOfAnalystOpinions', '-')}명",
                            s, 8, "최저 목표가보다 싸면 가산"))
    peg = f(inf.get("trailingPegRatio")) or f(inf.get("pegRatio"))
    b.items.append(Item("PEG", f"{peg:.2f}" if peg else "-", lin1(peg, 2.5, 0.8) if peg and peg > 0 else None, 5, "1 이하 = 성장 대비 저평가"))
    fcf, mcap = f(inf.get("freeCashflow")), f(inf.get("marketCap"))
    fcf_y = fcf / mcap if fcf and mcap else None
    b.items.append(Item("FCF 수익률", f"{fcf_y * 100:.2f}%" if fcf_y is not None else "-",
                        lin1(fcf_y, 0.01, 0.08) if fcf_y is not None else None, 14, "현금을 실제로 버는가 — 8% 이상 만점, 음수면 0"))

    rev = earnings_revision(ticker)
    b.extra["revision"] = rev
    if rev:
        r30 = rev.get("+1y_30", rev.get("0y_30"))
        r90 = rev.get("+1y_90", rev.get("0y_90"))
        b.items.append(Item("EPS 추정치 30일 변화", _pct(r30, 2), lin1(r30, -0.03, 0.03) if r30 is not None else None, 16,
                            "월가가 최근 한 달 이익 전망을 올리는 중인가"))
        b.items.append(Item("EPS 추정치 90일 변화", _pct(r90, 2), lin1(r90, -0.06, 0.06) if r90 is not None else None, 12))
        if "up30" in rev:
            tot = rev["up30"] + rev["down30"]
            b.items.append(Item("30일 상향/하향 건수", f"↑{rev['up30']:.0f} / ↓{rev['down30']:.0f}",
                                (rev["up30"] / tot) if tot else 0.5, 10))
    else:
        b.items.append(Item("EPS 추정치 변화", "데이터 없음", None, 38))

    teps = f(inf.get("trailingEps"))
    b.extra.update(info=inf, fcf_yield=fcf_y)
    _value_trap_check(b, rev, fcf_y)
    if teps is not None and teps <= 0:
        b.extra["loss"] = True
    return b


def _value_trap_check(b: Block, rev: dict | None, fcf_y: float | None):
    """PER 은 싸 보이는데 이익 전망이 깎이고 현금흐름도 약하면 → 가치 함정. 밸류 점수 상한 40."""
    band_item = next((i for i in b.items if i.name.startswith("과거 PER") and i.score is not None), None)
    cheap = band_item is not None and band_item.score >= 0.6
    r30 = (rev or {}).get("+1y_30", (rev or {}).get("0y_30"))
    r90 = (rev or {}).get("+1y_90", (rev or {}).get("0y_90"))
    cutting = (r30 is not None and r30 < -0.01) or (r90 is not None and r90 < -0.03)
    weak_cash = fcf_y is not None and fcf_y < 0.02
    if cheap and cutting:
        b.cap = 40.0
        b.extra["value_trap"] = "PER 은 싸지만 애널리스트들이 EPS 전망을 하향 중" + (" + FCF 수익률도 낮음" if weak_cash else "")


def valuation_block_kr(ticker: str, px: pd.DataFrame) -> Block:
    code = K.code_of(ticker)
    st = K.key_stats(code)
    b = Block("밸류에이션 (네이버 컨센서스)")
    price = float(px["close"].iloc[-1])
    _band_items(b, pe_band(ticker, px), price, st.get("cnsEps"), 20, 12)

    eps, ceps = st.get("eps"), st.get("cnsEps")
    if eps and ceps and eps > 0:
        g = ceps / eps - 1
        b.items.append(Item("컨센서스 EPS 성장 (추정/실적)", f"{eps:,.0f} → {ceps:,.0f}원 ({_pct(g)})", lin1(g, -0.1, 0.3), 15,
                            "이익이 늘어날 전망인가 (가치함정 방어)"))
    tgt = st.get("target_mean")
    if tgt:
        up = tgt / price - 1
        b.items.append(Item("증권사 목표가 여력", f"{tgt:,.0f}원 ({_pct(up)}) · 투자의견 {st.get('recomm_mean') or '-'}/5",
                            lin1(up, 0.0, 0.5), 10))
    tone = K.research_tone(st.get("researches", []))
    b.extra["tone"] = tone
    if tone["n"]:
        b.items.append(Item("최근 90일 리포트 톤 (어닝 리비전 대용)", f"{tone['n']}건 · 상향 {tone['up']} / 하향 {tone['down']}",
                            0.5 + 0.5 * (tone["up"] - tone["down"]) / max(tone["n"], 1), 15, "제목의 '상향/서프라이즈' vs '하향/쇼크' 키워드"))
    pbr = st.get("pbr")
    fin = K.finance(code, "annual")
    roe = None
    if not fin.empty and "ROE" in fin.index:
        r_ = fin.loc["ROE"].dropna()
        roe = float(r_.iloc[-1]) if len(r_) else None
    if pbr and roe:
        b.items.append(Item("PBR vs ROE", f"PBR {pbr:.2f} · ROE {roe:.1f}% (적정 PBR≈{roe / 10:.2f})", lin1(pbr / max(roe / 10, 0.1), 1.5, 0.6), 13,
                            "ROE 대비 PBR 이 낮을수록 저평가"))
    dy = st.get("dividendYieldRatio")
    if dy is not None:
        b.items.append(Item("배당수익률", f"{dy:.2f}%", lin1(dy, 1.0, 5.0), 10, "하방 경직성"))
    b.extra.update(stats=st, finance=fin)
    if eps and ceps and ceps < eps * 0.9 and tone["down"] > tone["up"]:
        band_item = next((i for i in b.items if i.name.startswith("과거 PER") and i.score is not None), None)
        if band_item and band_item.score >= 0.6:
            b.cap = 40.0
            b.extra["value_trap"] = "PER 은 싸지만 컨센서스 EPS 가 줄고 리포트 톤이 하향"
    return b


# ===========================================================================
# 2. 시장 심리 · 파생 항복
# ===========================================================================

def _prefetch(*jobs) -> None:
    """(함수, 인자...) 들을 동시에 받아 캐시에 넣어 둔다 — 아래에서 하나씩 꺼내 쓸 때 기다리지 않게."""
    from concurrent.futures import ThreadPoolExecutor

    def one(j):
        try:
            j[0](*j[1:-1], **j[-1])
        except Exception:  # noqa: BLE001
            pass
    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(one, jobs))


def market_sentiment_block() -> Block:
    y2 = {"period": "2y"}
    _prefetch((D.history, "^VIX", y2), (D.history, "^VIX3M", y2), (D.history, "^VIX9D", y2), (D.history, "SPY", y2),
              (D.cnn_fear_greed, {}), (D.fred, "BAMLH0A0HYM2", {}))
    b = Block("미국 시장 심리·파생 항복")
    caps = []
    vix, vix3m, vix9d = D.history("^VIX", period="2y"), D.history("^VIX3M", period="2y"), D.history("^VIX9D", period="2y")
    if not vix.empty:
        v = float(vix["close"].iloc[-1])
        b.extra["vix"] = vix["close"]
        b.items.append(Item("VIX 공포지수", f"{v:.2f}", lin1(v, 15, 35), 12, "30 이상 = 패닉"))
        if not vix9d.empty:
            r9 = (vix9d["close"] / vix["close"]).dropna()
            b.extra["vix9d_ratio"] = r9
            x = float(r9.iloc[-1])
            if x > 1.0:
                caps.append(f"당장의 공포가 한 달 뒤 걱정보다 큼 (VIX9D/VIX {x:.2f})")
            b.items.append(Item("VIX9D/VIX 기간구조", f"{x:.3f} {'🚨 역전(백워데이션)' if x > 1 else '정상'}", lin1(x, 0.85, 1.10), 18,
                                "단기 공포가 장기 공포를 압도 = 투매 클라이맥스, 진짜 단기 바닥"))
        if not vix3m.empty:
            x = float(vix["close"].iloc[-1] / vix3m["close"].iloc[-1])
            b.extra["vix_ratio"] = (vix["close"] / vix3m["close"]).dropna()
            b.items.append(Item("VIX/VIX3M", f"{x:.3f}", lin1(x, 0.85, 1.05), 8))
    js = D.cnn_fear_greed()
    if js and "fear_and_greed" in js:
        fg = float(js["fear_and_greed"]["score"])
        b.extra["cnn"] = js
        b.items.append(Item("CNN Fear & Greed", f"{fg:.0f} ({js['fear_and_greed'].get('rating', '')})", lin1(fg, 55, 10), 18, "25 이하 극단적 공포"))
        pc = D.cnn_sub_series(js, "put_call_options")
        if not pc.empty:
            pcv = float(pc.iloc[-1])
            b.extra["pcr"] = pc
            if pcv >= 1.1:
                caps.append(f"하락에 거는 옵션이 크게 늘어남 (풋/콜 {pcv:.2f})")
            b.items.append(Item("CBOE 풋/콜 비율 (5일 평균)", f"{pcv:.2f} {'🚨 1.1 돌파' if pcv >= 1.1 else ''}", lin1(pcv, 0.80, 1.15), 16,
                                "1.1 이상 = 풋 매수 쏠림, 항복 국면"))
    hy = D.fred("BAMLH0A0HYM2")
    if not hy.empty:
        hv = float(hy.iloc[-1])
        rank = float((hy.iloc[-756:] < hv).mean())
        b.extra["hy"] = hy
        b.items.append(Item("하이일드 스프레드 수준", f"{hv:.2f}%p (3년 상위 {(1 - rank) * 100:.0f}%)", lin1(rank, 0.5, 1.0), 10))
    spy = D.history("SPY", period="2y")
    if not spy.empty:
        dist = float(spy["close"].iloc[-1] / spy["close"].rolling(200).mean().iloc[-1] - 1)
        dd = float(spy["close"].iloc[-1] / spy["close"].rolling(252).max().iloc[-1] - 1)
        b.items.append(Item("S&P500 200일선 이격 / 고점대비", f"{_pct(dist)} / {_pct(dd)}",
                            max(lin1(dist, 0.0, -0.12), lin1(dd, -0.05, -0.25)), 10))
    b.extra["capitulation"] = caps
    return b


ASIA_INDEX = {
    "jp": ("^N225", "닛케이225", "JPY=X", "엔/달러", -1),       # 엔화 급강세(USDJPY 하락) = 위험회피
    "cn": ("000001.SS", "상해종합", "CNY=X", "위안/달러", 1),    # 위안화 급약세 = 자금 이탈
    "hk": ("^HSI", "항셍", "CNY=X", "위안/달러", 1),
}


def asia_sentiment_block(market: str) -> Block:
    idx, idx_name, fx_tk, fx_name, fx_sign = ASIA_INDEX[market]
    b = Block(f"{D.ASIA[market]} 시장 심리")
    h = D.history(idx, period="2y")
    if not h.empty:
        c = h["close"]
        dist = float(c.iloc[-1] / c.rolling(200).mean().iloc[-1] - 1)
        dd = float(c.iloc[-1] / c.rolling(252).max().iloc[-1] - 1)
        b.items.append(Item(f"{idx_name} 200일선 이격 / 고점대비", f"{_pct(dist)} / {_pct(dd)}",
                            max(lin1(dist, 0, -0.12), lin1(dd, -0.05, -0.25)), 30))
        rv = c.pct_change().rolling(20).std() * np.sqrt(252)
        rank = float((rv.dropna() < rv.iloc[-1]).mean())
        b.items.append(Item(f"{idx_name} 실현변동성", f"{rv.iloc[-1] * 100:.1f}% (2년 상위 {(1 - rank) * 100:.0f}%)", lin1(rank, 0.5, 1.0), 15))
    fx = D.history(fx_tk, period="1y")
    if len(fx) > 60:
        ch = float(fx["close"].iloc[-1] / fx["close"].iloc[-60] - 1) * fx_sign
        b.items.append(Item(f"{fx_name} 60일 변화", f"{fx['close'].iloc[-1]:,.3f} ({_pct(ch * fx_sign)})", lin1(ch, 0.0, 0.05), 15,
                            "급격한 환율 변동 = 외국인 이탈·위험회피 (역발상)"))
    us = market_sentiment_block()
    b.extra["us"] = us
    if us.score is not None:
        b.items.append(Item("글로벌 위험심리 (미국 심리 점수)", f"{us.score:.0f}", us.score / 100, 40, "VIX·F&G·풋콜 등 종합"))
    return b


def kr_sentiment_block() -> Block:
    b = Block("한국 시장 심리")
    _prefetch((D.history, "^KS11", {"period": "2y"}), (D.history, "KRW=X", {"period": "1y"}), (K.kospi_flow, {}), (market_sentiment_block, {}))
    ks = D.history("^KS11", period="2y")
    if not ks.empty:
        c = ks["close"]
        dist = float(c.iloc[-1] / c.rolling(200).mean().iloc[-1] - 1)
        dd = float(c.iloc[-1] / c.rolling(252).max().iloc[-1] - 1)
        b.items.append(Item("KOSPI 200일선 이격 / 고점대비", f"{_pct(dist)} / {_pct(dd)}", max(lin1(dist, 0, -0.12), lin1(dd, -0.05, -0.25)), 25))
        rv = c.pct_change().rolling(20).std() * np.sqrt(252)
        rank = float((rv.dropna() < rv.iloc[-1]).mean())
        b.items.append(Item("KOSPI 실현변동성 (V-KOSPI 대용)", f"{rv.iloc[-1] * 100:.1f}% (2년 상위 {(1 - rank) * 100:.0f}%)", lin1(rank, 0.5, 1.0), 15))
    fx = D.history("KRW=X", period="1y")
    if len(fx) > 60:
        ch = float(fx["close"].iloc[-1] / fx["close"].iloc[-60] - 1)
        b.items.append(Item("원/달러 60일 변화", f"{fx['close'].iloc[-1]:,.1f}원 ({_pct(ch)})", lin1(ch, 0.0, 0.06), 15,
                            "원화 급락 = 외국인 이탈·공포 (역발상)"))
    flow = K.kospi_flow()
    if "KOSPI" in flow and flow["KOSPI"].get("외국인") is not None:
        fv = flow["KOSPI"]["외국인"]
        b.extra["flow"] = flow
        b.items.append(Item("오늘 KOSPI 외국인 순매수", f"{fv:+,.0f}억", lin1(fv, -5000, 5000), 10))
    us = market_sentiment_block()
    b.extra["us"] = us
    if us.score is not None:
        b.items.append(Item("글로벌 위험심리 (미국 심리 점수)", f"{us.score:.0f}", us.score / 100, 35, "VIX·F&G·풋콜 등 종합"))
    return b


# ===========================================================================
# 3. 스마트머니 / 수급
# ===========================================================================

_BUY_WORDS, _SELL_WORDS = ("Buy", "Add"), ("Sell", "Reduce")
_EXEC = ("CEO", "CFO", "Pres", "COB", "Chairman", "COO", "Dir")


def smart_money_block_us(ticker: str) -> Block:
    b = Block("스마트머니 (13F 대가 + Form 4 내부자)")
    from concurrent.futures import ThreadPoolExecutor
    _ex = ThreadPoolExecutor(3)   # 대가 보유 · 내부자 매매 · 클러스터 목록을 동시에 받는다
    _f_oi, _f_cl = _ex.submit(D.openinsider, ticker, 365), _ex.submit(D.openinsider_cluster_buys)
    _ex.shutdown(wait=False)
    dr = D.dataroma_stock(ticker)
    h = dr["holders"]
    b.extra["holders"] = h
    n = dr["n_holders"]
    b.items.append(Item("보유 슈퍼인베스터 수 (13F)", f"{n}명", lin1(n, 0, 15), 15, "분기 공시·최대 45일 지연"))
    if n:
        acts = h["activity"].fillna("")
        buys, sells = acts.str.startswith(_BUY_WORDS).sum(), acts.str.startswith(_SELL_WORDS).sum()
        net = (buys - sells) / max(buys + sells, 1)
        b.items.append(Item("최근 분기 대가 매매", f"매수/추가 {buys} · 매도/축소 {sells}", lin1(net, -0.5, 0.8), 20))

    oi = _f_oi.result()
    b.extra["openinsider"] = oi
    if not oi.empty and "Trade Type" in oi.columns:
        recent = oi[oi["Trade Date"] >= pd.Timestamp.today() - pd.Timedelta(days=90)]
        p = recent[recent["Trade Type"].str.startswith("P")]
        s = recent[recent["Trade Type"].str.startswith("S")]
        pv, sv = p["Value"].abs().sum(), s["Value"].abs().sum()
        n_ins = p["Insider Name"].nunique() if "Insider Name" in p else len(p)
        exec_buy = p["Title"].fillna("").str.contains("|".join(_EXEC)).any() if "Title" in p else False
        s_buy = min(1.0, n_ins / 3) * (1.0 if exec_buy else 0.7) if len(p) else 0.0
        b.items.append(Item("내부자 장내 매수 (90일, Form 4)", f"{len(p)}건 · {n_ins}명 · ${pv:,.0f}{' · 임원 직접매수' if exec_buy else ''}",
                            s_buy, 40, "CEO/CFO 가 자기 돈으로 사는 건 가장 강한 저점 힌트. 2명 이상 = 클러스터"))
        b.items.append(Item("내부자 순매수 금액 비율 (90일)", f"매수 ${pv:,.0f} / 매도 ${sv:,.0f}",
                            lin1((pv - sv) / max(pv + sv, 1), -1.0, 0.5) if pv + sv else 0.5, 15))
        b.extra["insider_cluster"] = n_ins >= 2
    else:
        b.items.append(Item("내부자 장내 매수 (Form 4)", "조회 실패/없음", None, 40))
    cl = _f_cl.result()
    if not cl.empty and "Ticker" in cl and ticker in set(cl["Ticker"]):
        b.items.append(Item("🔥 OpenInsider 최신 클러스터 매수 목록", "포함됨", 1.0, 10))
    inst = f(D.info(ticker).get("heldPercentInstitutions"))
    if inst is not None:
        b.extra["inst"] = inst
    return b


def flow_block_kr(ticker: str, px: pd.DataFrame) -> Block:
    b = Block("수급 (외국인·기관)")
    tr = K.investor_trend(K.code_of(ticker), 60)
    b.extra["trend"] = tr
    s = K.flow_summary(tr)
    if not s:
        b.items.append(Item("수급", "조회 실패", None, 100))
        return b
    b.items.append(Item("20일 외국인+기관 순매수 / 거래량", f"외인 {s['f20']:+,.0f}주 · 기관 {s['i20']:+,.0f}주 ({s['smart20_ratio'] * 100:+.1f}%)",
                        lin1(s["smart20_ratio"], -0.05, 0.08), 35, "큰손들이 모으는 중인가"))
    b.items.append(Item("5일 외국인+기관 순매수", f"외인 {s['f5']:+,.0f} · 기관 {s['i5']:+,.0f}",
                        1.0 if s["f5"] > 0 and s["i5"] > 0 else 0.6 if s["f5"] + s["i5"] > 0 else 0.15, 20))
    div = s["px_chg20"] < -0.03 and s["smart20_ratio"] > 0.01
    b.items.append(Item("가격↓ 수급↑ 다이버전스 (매집)", f"20일 가격 {_pct(s['px_chg20'])} {'✅ 매집 신호' if div else ''}",
                        1.0 if div else 0.3 if s["smart20_ratio"] > 0 else 0.0, 30, "주가는 빠지는데 외국인·기관이 사면 바닥 신호"))
    b.items.append(Item("외국인 보유율 변화 (60일)", f"{s['foreign_ratio']:.2f}% ({s['foreign_ratio_chg']:+.2f}%p)",
                        lin1(s["foreign_ratio_chg"], -1.0, 1.0), 15))
    b.extra["summary"] = s
    return b


# ===========================================================================
# 4. 코인: 사이클/온체인 · 선물 항복 · 심리
# ===========================================================================

GENESIS = pd.Timestamp("2009-01-03")


def btc_log_regression(px: pd.Series) -> dict | None:
    s = px.dropna()
    if len(s) < 1000:
        return None
    days = (s.index - GENESIS).days.values.astype(float)
    x, y = np.log10(days), np.log10(s.values)
    k, b0 = np.polyfit(x, y, 1)
    resid = y - (k * x + b0)
    sd = float(resid.std())
    return {"fair": pd.Series(10 ** (k * x + b0), index=s.index), "sd": sd, "z": float(resid[-1] / sd)}


def crypto_cycle_block(ticker: str, px: pd.DataFrame) -> Block:
    b = Block("사이클·온체인")
    c = px["close"]
    price = float(c.iloc[-1])
    btc = ticker.upper().startswith("BTC")
    if len(c) >= 200:
        mm = price / float(c.rolling(200).mean().iloc[-1])
        b.extra["mayer"] = mm
        b.items.append(Item("Mayer Multiple (가격/200일선)", f"{mm:.2f}", lin1(mm, 1.3, 0.75), 18, "0.8 이하 바닥권 · 2.4 이상 과열"))
    wk = c.resample("W").last()
    if len(wk) >= 200:
        wma = float(wk.rolling(200).mean().iloc[-1])
        b.extra["wma200"] = wma
        b.items.append(Item("200주 이동평균 대비", f"{price / wma:.2f}배 (200WMA {wma:,.0f})", lin1(price / wma, 2.0, 1.0), 17,
                            "BTC 는 사이클 바닥마다 200주선 터치"))
    if len(c) >= 700:
        pi_ratio = float(c.rolling(111).mean().iloc[-1] / (2 * c.rolling(350).mean().iloc[-1]))
        b.extra["pi_ratio"] = pi_ratio
    if btc:
        reg = btc_log_regression(c)
        if reg:
            b.extra["logreg"] = reg
            b.items.append(Item("로그 회귀 밴드 z", f"{reg['z']:+.2f}σ (공정가 {reg['fair'].iloc[-1]:,.0f})", lin1(reg["z"], 0.8, -1.0), 12))
        mv = CR.mvrv("btc")
        if not mv.empty:
            v = float(mv.iloc[-1])
            b.extra["mvrv"] = mv
            b.items.append(Item("MVRV (시총/실현시총)", f"{v:.2f}", lin1(v, 2.0, 0.9), 23,
                                "1 미만 = 평균 보유자 손실 구간(역사적 바닥) · 3.5 이상 = 과열 천장"))
        hr = CR.hashrate()
        rib = CR.hash_ribbons(hr)
        if rib:
            b.extra["ribbons"] = rib
            if rib["capitulation"]:
                txt, s = f"채굴자 항복 진행 중 ({rib['capit_days']}일째)", 0.7
            elif rib["days_since_recovery"] is not None and rib["days_since_recovery"] <= 45:
                txt, s = f"✅ 항복 종료 매수 신호 ({rib['recovery_date'].date()}, {rib['days_since_recovery']}일 전)", 1.0
            else:
                txt, s = "정상", 0.2
            b.items.append(Item("Hash Ribbons (채굴자 항복)", txt, s, 15, "해시레이트 30일선이 60일선 재돌파 = 역사적 고승률 매수"))
    halv = [pd.Timestamp(x) for x in C.BTC_HALVINGS]
    today = pd.Timestamp.today().normalize()
    last_h = max(h for h in halv if h <= today)
    d = (today - last_h).days
    b.items.append(Item("반감기 사이클 위치", f"{last_h.date()} 반감기 후 {d}일", float(np.exp(-((d - 870) / 140) ** 2)), 10,
                        "역대 약세장 바닥은 반감기 후 770~920일"))
    return b


def crypto_derivatives_block(ticker: str) -> Block:
    coin = ticker.upper().split("-")[0]
    b = Block("선물시장 항복 (OI·펀딩비)")
    dc = CR.derivatives_capitulation(coin)
    b.extra.update(dc)
    if "oi_chg_7d" in dc:
        b.items.append(Item("미결제약정 7일 변화 / 30일 고점대비", f"{_pct(dc['oi_chg_7d'])} / {_pct(dc['oi_from_peak'])}",
                            max(lin1(dc["oi_chg_7d"], 0.0, -0.20), lin1(dc["oi_from_peak"], -0.05, -0.30)), 30,
                            "OI 급감 = 레버리지 롱 강제청산 (악성 매물 소화)"))
    if "funding_now" in dc:
        b.items.append(Item("펀딩비 (최근 24h / 7일 최저)", f"{dc['funding_now'] * 100:.4f}% / {dc['funding_min_7d'] * 100:.4f}%",
                            lin1(dc["funding_now"], 0.0001, -0.0002), 20, "음수 = 숏 과밀 → 숏스퀴즈 재료"))
    b.items.append(Item("🚨 항복 콤보 (OI 급감 + 펀딩 음전환)", "발생!" if dc.get("capitulation") else
                        ("OI 급감만" if dc.get("flush") else "펀딩 음수만" if dc.get("negative_funding") else "없음"),
                        1.0 if dc.get("capitulation") else 0.4 if (dc.get("flush") or dc.get("negative_funding")) else 0.0, 30,
                        "둘이 동시에 터질 때가 가장 확률 높은 진바닥"))
    ls = CR.long_short_ratio(f"{coin}USDT")
    if not ls.empty:
        v = float(ls.iloc[-1])
        b.extra["ls"] = ls
        b.items.append(Item("롱/숏 계정 비율 (바이낸스)", f"{v:.2f}", lin1(v, 2.5, 0.9), 10, "개인 롱 쏠림이 낮을수록 바닥 가능성"))
    cp = CR.coinbase_premium(coin)
    if cp is not None:
        b.items.append(Item("코인베이스 프리미엄 (미국 기관 수요)", _pct(cp, 3), lin1(cp, -0.001, 0.0015), 10, "하락장에서 + 프리미엄 = 미국 기관 저가 매수"))
    return b


def crypto_sentiment_block(ticker: str) -> Block:
    b = Block("크립토 심리·자금")
    fg = D.crypto_fear_greed()
    if not fg.empty:
        v = float(fg.iloc[-1])
        b.extra["fng"] = fg
        b.items.append(Item("Crypto Fear & Greed", f"{v:.0f}", lin1(v, 55, 10), 35, "20 이하 극단적 공포"))
    kp = D.kimchi_premium(ticker.upper().split("-")[0])
    if kp is not None:
        b.items.append(Item("김치 프리미엄 (업비트)", _pct(kp, 2), lin1(kp, 0.04, -0.01), 15, "역프리미엄 = 국내 개인 투매"))
    sc = CR.stablecoin_supply()
    if len(sc) > 40:
        g = float(sc.iloc[-1] / sc.iloc[-31] - 1)
        b.extra["stable"] = sc
        b.items.append(Item("스테이블코인 공급 30일 증가율", f"${sc.iloc[-1] / 1e9:,.0f}B ({_pct(g)})", lin1(g, -0.01, 0.04), 20,
                            "대기 매수 자금(드라이파우더)이 늘고 있는가"))
    vix = D.history("^VIX", period="3mo")
    if not vix.empty:
        b.items.append(Item("VIX (위험자산 동반 공포)", f"{vix['close'].iloc[-1]:.2f}", lin1(float(vix["close"].iloc[-1]), 15, 35), 15))
    js = D.cnn_fear_greed()
    if js and "fear_and_greed" in js:
        v = float(js["fear_and_greed"]["score"])
        b.items.append(Item("CNN Fear & Greed", f"{v:.0f}", lin1(v, 55, 10), 15))
    return b


# ===========================================================================
# 5. 고점(매도) 컨텍스트
# ===========================================================================

def top_context_block(kind: str, blocks: dict, px: pd.DataFrame, regime: M.Regime | None) -> Block:
    """밸류 과열 · 탐욕 · 사이클 천장 · 스마트머니 이탈 — 고점 쪽 증거."""
    b = Block("고점 신호 (과열·탐욕·이탈)")
    js = D.cnn_fear_greed()
    if kind == "crypto":
        cyc = blocks.get("cycle")
        if cyc:
            if "mayer" in cyc.extra:
                b.items.append(Item("Mayer Multiple 과열", f"{cyc.extra['mayer']:.2f}", lin1(cyc.extra["mayer"], 1.4, 2.4), 20))
            if "mvrv" in cyc.extra:
                v = float(cyc.extra["mvrv"].iloc[-1])
                b.items.append(Item("MVRV 과열", f"{v:.2f}", lin1(v, 2.2, 3.5), 25))
            if "logreg" in cyc.extra:
                b.items.append(Item("로그 회귀 상단", f"{cyc.extra['logreg']['z']:+.2f}σ", lin1(cyc.extra["logreg"]["z"], 0.3, 1.5), 10))
            if "pi_ratio" in cyc.extra:
                b.items.append(Item("Pi Cycle Top (111DMA / 2×350DMA)", f"{cyc.extra['pi_ratio']:.2f}", lin1(cyc.extra["pi_ratio"], 0.8, 1.0), 15,
                                    "1 도달 = 역대 사이클 천장 (3일 이내 오차)"))
        fg = D.crypto_fear_greed()
        if not fg.empty:
            b.items.append(Item("Crypto F&G 탐욕", f"{fg.iloc[-1]:.0f}", lin1(float(fg.iloc[-1]), 55, 85), 15))
        der = blocks.get("derivatives")
        if der and "funding_now" in der.extra:
            b.items.append(Item("펀딩비 과열", f"{der.extra['funding_now'] * 100:.4f}%", lin1(der.extra["funding_now"], 0.0002, 0.0008), 15,
                                "롱 레버리지 과열 = 천장 부근"))
    else:
        val = blocks.get("valuation")
        if val and "band" in val.extra:
            b.items.append(Item("PER 밴드 상단", f"하위 {val.extra['band']['pct_rank'] * 100:.0f}%", lin1(val.extra["band"]["pct_rank"], 0.6, 1.0), 25))
            if val.extra.get("fair_bull"):
                g = float(px["close"].iloc[-1] / val.extra["fair_bull"] - 1)
                b.items.append(Item("낙관 적정가 초과", _pct(g), lin1(g, -0.1, 0.2), 15))
        rev = (val.extra.get("revision") if val else None) or {}
        r30 = rev.get("+1y_30", rev.get("0y_30"))
        if r30 is not None:
            b.items.append(Item("EPS 전망 하향 전환", _pct(r30, 2), lin1(r30, 0.0, -0.03), 10))
        if js and "fear_and_greed" in js:
            v = float(js["fear_and_greed"]["score"])
            b.items.append(Item("CNN F&G 탐욕", f"{v:.0f}", lin1(v, 55, 85), 20))
        vix = D.history("^VIX", period="3mo")
        if not vix.empty:
            v = float(vix["close"].iloc[-1])
            b.items.append(Item("VIX 안일함", f"{v:.1f}", lin1(v, 16, 12), 10))
        sm = blocks.get("smart_money")
        if sm:
            it = next((i for i in sm.items if i.name.startswith("내부자 순매수") and i.score is not None), None)
            if it:
                b.items.append(Item("내부자 매도 우위", it.value, 1 - it.score, 10))
        fl = blocks.get("flow")
        if fl and "summary" in fl.extra:
            s = fl.extra["summary"]
            b.items.append(Item("외국인·기관 이탈", f"{s['smart20_ratio'] * 100:+.1f}%", lin1(s["smart20_ratio"], 0.0, -0.08), 15))
    if regime is not None:
        b.items.append(Item("시장 환경 악화", regime.label, lin1(regime.multiplier, 1.0, 0.75), 10))
    return b


# ===========================================================================
# 6. 종합
# ===========================================================================

def grade(score: float | None):
    if score is None:
        return "데이터 부족", "#78909C"
    for th, label, color in C.GRADES:
        if score >= th:
            return label, color
    return C.GRADES[-1][1], C.GRADES[-1][2]


def technical_block(bf: pd.DataFrame) -> Block:
    s = T.summarize(bf)
    b = Block("차트 (바닥 탐지)")
    names = {"A": ("A 과매도 깊이", 25), "B": ("B 가격 위치", 15), "C": ("C 투매·소진", 20),
             "D": ("D 다이버전스·감속", 15), "E": ("E 반전 트리거", 15), "F": ("F 주봉 과매도", 10)}
    for k, (nm, mx) in names.items():
        b.items.append(Item(nm, f"{s['parts'][k]:.1f} / {mx}", s["parts"][k] / mx, mx))
    b.extra = s
    return b


WEIGHTS = {
    "us": {"technical": 0.30, "valuation": 0.25, "sentiment": 0.20, "smart_money": 0.25},
    "kr": {"technical": 0.30, "valuation": 0.25, "sentiment": 0.15, "flow": 0.30},
    "crypto": {"technical": 0.30, "cycle": 0.25, "derivatives": 0.25, "sentiment": 0.20},
    # 일본·중국·홍콩: 13F/내부자·투자자별 수급 무료 데이터가 없어 차트·밸류·심리로 구성
    "jp": {"technical": 0.35, "valuation": 0.35, "sentiment": 0.30},
    "cn": {"technical": 0.35, "valuation": 0.35, "sentiment": 0.30},
    "hk": {"technical": 0.35, "valuation": 0.35, "sentiment": 0.30},
}
TITLES = {"technical": "차트", "valuation": "밸류", "sentiment": "심리", "smart_money": "대가·내부자", "flow": "수급",
          "cycle": "사이클·온체인", "derivatives": "선물 항복"}


@dataclass
class Analysis:
    ticker: str
    market: str  # us | kr | crypto
    name: str
    price: float
    px: pd.DataFrame
    bf: pd.DataFrame
    tf: pd.DataFrame
    blocks: dict
    weights: dict
    raw_total: float | None
    total: float | None
    top_total: float | None
    label: str
    color: str
    regime: M.Regime | None
    warnings: list[str]
    alerts: list[str]
    hits: dict
    plan: dict | None = None
    bt: dict | None = None
    bt_regime: dict | None = None
    bt_trend: dict | None = None
    trend: dict | None = None

    @property
    def kind(self):
        return "crypto" if self.market == "crypto" else "stock"


_regime_cache: dict = {}


def get_regime() -> M.Regime:
    import time
    hit = _regime_cache.get("r")
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    r = M.regime()
    _regime_cache["r"] = (time.time(), r)
    return r


def analyze(ticker: str, sentiment_cache: Block | None = None, light: bool = False, regime: M.Regime | None = None) -> Analysis | None:
    """한 종목 전체 분석. light=True 면 스캐너용 (느린 스마트머니/백테스트 생략)."""
    ticker = K.resolve(ticker)
    market = D.market_of(ticker)
    px = D.history(ticker, period="max" if market == "crypto" else "10y")
    if px.empty or len(px) < 60:
        return None
    if market == "kr":  # 장중 실시간가 반영
        lp = K.live_price(K.code_of(ticker))
        if lp and px.index[-1].date() == pd.Timestamp.today().date():
            px = px.copy()   # 공용 캐시 원본을 고치지 않게
            px.iloc[-1, px.columns.get_loc("close")] = lp
            px.iloc[-1, px.columns.get_loc("high")] = max(float(px["high"].iloc[-1]), lp)
            px.iloc[-1, px.columns.get_loc("low")] = min(float(px["low"].iloc[-1]), lp)
    bf, tf = T.bottom_finder(px), T.top_finder(px)
    blocks: dict[str, Block] = {"technical": technical_block(bf)}
    weights = dict(WEIGHTS[market])
    regime = regime or get_regime()

    # 블록별 데이터 수집은 서로 독립 → 동시에 받아 대기 시간을 줄인다
    jobs: dict = {}
    if market == "crypto":
        jobs = {"cycle": lambda: crypto_cycle_block(ticker, px), "derivatives": lambda: crypto_derivatives_block(ticker),
                "sentiment": lambda: crypto_sentiment_block(ticker)}
    elif market == "kr":
        jobs = {"valuation": lambda: valuation_block_kr(ticker, px), "flow": lambda: flow_block_kr(ticker, px),
                "sentiment": (lambda: sentiment_cache) if (sentiment_cache and sentiment_cache.title.startswith("한국")) else kr_sentiment_block}
    elif market in D.ASIA:
        title = f"{D.ASIA[market]} 시장 심리"
        jobs = {"valuation": lambda: valuation_block_us(ticker, px),
                "sentiment": (lambda: sentiment_cache) if (sentiment_cache and sentiment_cache.title == title) else (lambda: asia_sentiment_block(market))}
    else:
        jobs = {"valuation": lambda: valuation_block_us(ticker, px),
                "sentiment": (lambda: sentiment_cache) if (sentiment_cache and sentiment_cache.title.startswith("미국")) else market_sentiment_block}
        if light:
            weights.pop("smart_money")
        else:
            jobs["smart_money"] = lambda: smart_money_block_us(ticker)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as ex:
        futs = {k: ex.submit(fn) for k, fn in jobs.items()}
        for k, fu in futs.items():
            blocks[k] = fu.result()
    if market == "crypto":
        name = ticker
    elif market == "kr":
        name = blocks["valuation"].extra["stats"].get("name") or ticker
    else:
        if market in D.ASIA:
            blocks["valuation"].title = "밸류에이션 (실적×멀티플 + 애널리스트)"
        inf = blocks["valuation"].extra.get("info", {})
        name = inf.get("longName") or inf.get("shortName") or ticker

    num = den = 0.0
    for k, w in weights.items():
        sc = blocks[k].score if k in blocks else None
        if sc is not None:
            num += sc * w
            den += w
    raw = num / den if den else None
    total = None if raw is None else max(0.0, min(100.0, raw * regime.multiplier))
    label, color = grade(total)

    tctx = top_context_block(market if market == "crypto" else "stock", blocks, px, regime)
    tech_top = float(np.nan_to_num(tf["top_score"].iloc[-1]))
    top_total = 0.45 * tech_top + 0.55 * (tctx.score if tctx.score is not None else 50)
    blocks["top"] = tctx
    tctx.extra["tech_top"] = tech_top
    tctx.extra["top_signal_recent"] = bool(tf["top_signal"].iloc[-5:].any())

    # 경고 / 알림 플래그
    warns, alerts = [], []
    tech = blocks["technical"].extra
    if tech["knife"]:
        warns.append("장기 하락 흐름 중 — 바닥 점수가 높아도 한 번에 사지 말고 나눠 사기")
    if regime.multiplier < 0.95:
        warns.append(f"시장 환경이 나빠요({regime.label}) — 바닥 점수를 ×{regime.multiplier:.2f}로 낮춰 반영")
    v = blocks.get("valuation")
    if v is not None:
        if v.extra.get("value_trap"):
            warns.append("🪤 가치 함정 경고: " + v.extra["value_trap"] + " → 싸 보여도 이유가 있을 수 있어 가치 점수를 40점까지만 인정")
        if v.coverage < 0.5:
            warns.append("재무 자료가 부족해 가치(밸류) 점수는 참고만 하세요.")
        if market == "us":
            et = f(v.extra.get("info", {}).get("earningsTimestamp"))
            if et:
                dd = (pd.to_datetime(et, unit="s") - pd.Timestamp.now()).days
                if 0 <= dd <= 10:
                    warns.append(f"📅 실적 발표 D-{dd} — 발표 전후 변동성 확대 주의")
            sp = f(v.extra.get("info", {}).get("shortPercentOfFloat"))
            if sp and sp > 0.15:
                alerts.append(f"공매도 비율 {sp * 100:.0f}% — 반등하면 공매도 청산으로 급등할 수 있음")
    if tech["signal_recent"]:
        alerts.append("🟢 바닥 신호 (최근 5일)")
    if tctx.extra["top_signal_recent"]:
        alerts.append("🔴 고점 신호 (최근 5일)")
    sent = blocks.get("sentiment")
    for cflag in (sent.extra.get("capitulation", []) if sent else []):
        alerts.append("🚨 투매 신호: " + cflag)
    if sent is not None and "us" in sent.extra:
        for cflag in sent.extra["us"].extra.get("capitulation", []):
            alerts.append("🚨 미국 투매 신호: " + cflag)
    der = blocks.get("derivatives")
    if der and der.extra.get("capitulation"):
        alerts.append("🚨 선물 투매 신호: 빚내서 산 포지션이 대거 정리됨 (미결제약정 급감 + 펀딩비 음수)")
    cyc = blocks.get("cycle")
    if cyc and "ribbons" in cyc.extra and (cyc.extra["ribbons"].get("days_since_recovery") or 999) <= 45:
        alerts.append("⛏ Hash Ribbons 매수 신호")
    sm = blocks.get("smart_money")
    if sm and sm.extra.get("insider_cluster"):
        alerts.append("👔 내부자 클러스터 매수 (90일 내 2명 이상)")
    fl = blocks.get("flow")
    if fl and any("매집 신호" in i.value for i in fl.items):
        alerts.append("🏦 가격↓ 외국인·기관↑ 매집 다이버전스")

    a = Analysis(ticker, market, name, float(px["close"].iloc[-1]), px, bf, tf, blocks, weights, raw, total, top_total,
                 label, color, regime, warns, alerts, T.hit_rate(bf))
    a.trend = SYS.trend_status(px, bf)
    if a.trend["new_uptrend"]:
        alerts.append("📈 상승추세 전환 (추세 보유형 진입)")
    if a.trend["exit_now"]:
        alerts.append("📉 추세 이탈 (추세 보유형 청산)")

    if not light:
        fair = {k: v.extra.get(k) for k in ("fair", "fair_bear", "fair_bull")} if v is not None else None
        a.plan = SYS.trade_plan(px, a.price, total, top_total, fair, (cyc.extra.get("wma200") if cyc else None), market=market)
        a.bt = SYS.backtest(px, bf, tf)
        a.bt_trend = SYS.backtest_trend(px, bf, tf)
        liq = M.liquidity_regime_series()
        if not liq.empty:
            ok = (liq >= -0.03).reindex(px.index, method="ffill")
            a.bt_regime = SYS.backtest(px, bf, tf, ok)
    return a

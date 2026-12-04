"""🌊 시장 체력 (브레드스) · 섹터 순환.

- 시장별(미국 S&P500 · 코스피200 · 코스닥150 · 일본/중국/홍콩 대형 100 · 코인) 200일선·50일선 위 종목 비율 1년 추이,
  오늘 상승/하락 종목 수, 52주 신고가/신저가 종목 수 — deepscan 가격 캐시만 사용(내려받기 없음)
- 지수는 오르는데 200일선 위 비율이 떨어지면 '약한 상승(브레드스 다이버전스)' 경고
- 미국 11개 섹터 ETF 의 RRG(상대강도 순환 그래프, SPY 대비, 최근 8주 꼬리)
- 섹터·스타일 성과표 1주/1개월/3개월/연초 이후 (성장 IWF vs 가치 IWD, 대형 SPY vs 소형 IWM)
- 시장 체력 점수(0~100)

공개 함수
  render()
  breadth_score(market="us") -> float | None   (가벼움 · 30분 캐시, 바닥 점수 심리 블록에 선택 반영용)
  group_stats(group, with_index=True) -> dict | None
  rrg(closes, bench="SPY", tail=8) -> DataFrame
  perf_table(closes) -> DataFrame
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import streamlit as st

from .. import common as C
from . import _prices as P

# (그룹 키, 시장, 화면 이름, 비교 지수)
GROUPS = [
    ("S&P500", "us", "미국 S&P500", "SPY"),
    ("KOSPI200", "kr", "코스피200", "^KS11"),
    ("KOSDAQ150", "kr", "코스닥150", "^KQ11"),
    ("Japan100", "jp", "일본 대형 100", "^N225"),
    ("China100", "cn", "중국 대형 100", "000300.SS"),
    ("HK100", "hk", "홍콩 대형 100", "^HSI"),
    ("Crypto", "crypto", "코인 20", "BTC-USD"),
]
GROUP_INFO = {g: (m, nm, ix) for g, m, nm, ix in GROUPS}
MARKET_GROUP = {"us": "S&P500", "kr": "KOSPI200", "jp": "Japan100", "cn": "China100", "hk": "HK100", "crypto": "Crypto"}

SECTOR_ETF = {"XLK": "기술", "XLF": "금융", "XLV": "헬스케어", "XLY": "경기소비재", "XLP": "필수소비재", "XLE": "에너지",
              "XLI": "산업재", "XLB": "소재", "XLU": "유틸리티", "XLRE": "부동산", "XLC": "커뮤니케이션"}
STYLE_ETF = {"SPY": "S&P500 (대형)", "QQQ": "나스닥100", "DIA": "다우", "IWM": "러셀2000 (소형)",
             "IWF": "러셀1000 성장", "IWD": "러셀1000 가치"}
SCORE_W = {"p200": 30, "p50": 20, "ad": 15, "hl": 15, "trend": 20}

BG, BORDER, TEXT, MUTED = "#131722", "#23283A", "#D1D4DC", "#8B90A0"


# ---------------------------------------------------------------------------
# 1. 브레드스 계산 (가격 캐시)
# ---------------------------------------------------------------------------

def _group_tickers(group: str) -> list[str]:
    return [t for t, v in P.universe().items() if v.get("group") == group]


def _index_series(ticker: str) -> pd.Series:
    """비교 지수 종가 — 가격 캐시에 있으면 그것, 없으면 data.history (실패 시 빈 값)."""
    df = P.prices().get(ticker)
    if df is not None and len(df):
        return df["close"].dropna()
    try:
        from .. import data as D
        h = D.history(ticker, "2y")
        return h["close"].dropna() if len(h) else pd.Series(dtype=float)
    except Exception:
        return pd.Series(dtype=float)


def _compute(group: str, with_index: bool = True) -> dict | None:
    tick = _group_tickers(group)
    cl = P.closes(tick, min_len=60)
    if cl.empty or cl.shape[1] < 5:
        return None
    cl = cl.ffill(limit=5)
    cl = cl[cl.notna().sum(axis=1) >= max(5, cl.shape[1] * 0.5)]      # 휴장·데이터 빈 날 제외
    s200 = cl.rolling(200, min_periods=200).mean()
    s50 = cl.rolling(50, min_periods=50).mean()
    v200, v50 = s200.notna() & cl.notna(), s50.notna() & cl.notna()
    p200 = (cl > s200)[v200].sum(axis=1) / v200.sum(axis=1).replace(0, np.nan) * 100
    p50 = (cl > s50)[v50].sum(axis=1) / v50.sum(axis=1).replace(0, np.nan) * 100
    ret = cl.pct_change(fill_method=None)
    adv, dec = (ret > 0).sum(axis=1), (ret < 0).sum(axis=1)
    hi = cl.rolling(252, min_periods=200).max()
    lo = cl.rolling(252, min_periods=200).min()
    nh = ((cl >= hi) & hi.notna()).sum(axis=1)
    nl = ((cl <= lo) & lo.notna()).sum(axis=1)
    ew = (1 + ret.mean(axis=1).fillna(0)).cumprod() * 100                # 동일가중 지수(대체용)
    df = pd.DataFrame({"p200": p200, "p50": p50, "adv": adv, "dec": dec, "nh": nh, "nl": nl, "ew": ew})
    idx_name = GROUP_INFO.get(group, ("", "", ""))[2]
    if with_index and idx_name:
        ix = _index_series(idx_name)
        if len(ix):
            ix.index = pd.to_datetime(ix.index).tz_localize(None).normalize()
            ix = ix[~ix.index.duplicated(keep="last")]
            df["idx"] = ix.reindex(df.index, method="ffill")
    if "idx" not in df or df["idx"].notna().sum() < 30:
        df["idx"], idx_name = df["ew"], "동일가중 평균"
    df = df.iloc[-252:]
    d = df.dropna(subset=["p200"])
    if d.empty:
        return None
    last = d.iloc[-1]
    ad10 = d[["adv", "dec"]].iloc[-10:].sum()
    hl10 = d[["nh", "nl"]].iloc[-10:].sum()
    d21 = float(last["p200"] - d["p200"].iloc[-22]) if len(d) > 22 else 0.0
    comp = {
        "p200": float(last["p200"]),
        "p50": float(last["p50"]) if pd.notna(last["p50"]) else 50.0,
        "ad": float(ad10["adv"] / (ad10["adv"] + ad10["dec"]) * 100) if ad10.sum() else 50.0,
        "hl": float(hl10["nh"] / (hl10["nh"] + hl10["nl"]) * 100) if hl10.sum() else 50.0,
        "trend": float(np.clip(50 + d21 * 2.5, 0, 100)),
    }
    score = sum(comp[k] * w for k, w in SCORE_W.items()) / sum(SCORE_W.values())
    ixs = d["idx"].dropna()
    idx_r1m = float(ixs.iloc[-1] / ixs.iloc[-22] - 1) * 100 if len(ixs) > 22 else None
    div = None
    if idx_r1m is not None:
        if idx_r1m > 1 and d21 < -5:
            div = ("bear", f"약한 상승(브레드스 다이버전스): 지수는 1개월 {idx_r1m:+.1f}% 올랐지만 200일선 위 종목 비율은 "
                           f"{d21:+.0f}%p 줄었습니다. 소수 대형주만 끌어올리는 장일 수 있습니다.")
        elif idx_r1m < -1 and d21 > 5:
            div = ("bull", f"긍정적 다이버전스: 지수는 1개월 {idx_r1m:+.1f}% 내렸지만 200일선 위 종목 비율은 "
                           f"{d21:+.0f}%p 늘었습니다. 내부 체력은 회복 중일 수 있습니다.")
    return {"group": group, "n": int(cl.shape[1]), "asof": str(d.index[-1].date()), "series": d,
            "p200": comp["p200"], "p50": comp["p50"], "d21": d21,
            "adv": int(last["adv"]), "dec": int(last["dec"]), "nh": int(last["nh"]), "nl": int(last["nl"]),
            "score": round(float(score), 1), "comp": comp, "idx_name": idx_name, "idx_r1m": idx_r1m, "divergence": div}


@st.cache_data(ttl=1800, show_spinner=False)
def _group_stats_cached(group: str, mtime: float, with_index: bool) -> dict | None:
    return _compute(group, with_index)


def group_stats(group: str, with_index: bool = True) -> dict | None:
    try:
        return _group_stats_cached(group, P.cache_mtime(), with_index)
    except Exception:
        try:
            return _compute(group, with_index)
        except Exception:
            return None


_score_cache: dict = {}
_score_lock = threading.Lock()


def breadth_score(market: str = "us") -> float | None:
    """시장 체력 점수 0~100 (50 = 보통). 가격 캐시만 사용, 30분 메모리 캐시. 실패하면 None.
    Streamlit 밖(백그라운드 점수 계산·스캐너)에서도 호출 가능."""
    g = MARKET_GROUP.get(market)
    if not g:
        return None
    key = (g, P.cache_mtime())
    hit = _score_cache.get(key)
    if hit and time.time() - hit[0] < 1800:
        return hit[1]
    with _score_lock:
        hit = _score_cache.get(key)
        if hit and time.time() - hit[0] < 1800:
            return hit[1]
        try:
            r = _compute(g, with_index=False)
            v = r["score"] if r else None
        except Exception:
            v = None
        _score_cache[key] = (time.time(), v)
        return v


# ---------------------------------------------------------------------------
# 2. 섹터 ETF — RRG · 성과표
# ---------------------------------------------------------------------------

def _one_close(t: str) -> pd.Series:
    try:
        from .. import data as D
        h = D.history(t, "2y")
        if len(h):
            return h["close"].dropna()
    except Exception:
        pass
    df = P.prices().get(t)
    return df["close"].dropna() if df is not None and len(df) else pd.Series(dtype=float)


@st.cache_data(ttl=1800, show_spinner=False)
def etf_closes(tickers: tuple[str, ...]) -> pd.DataFrame:
    """ETF 종가 표 — data.history(최신) 우선, 실패하면 가격 캐시."""
    with ThreadPoolExecutor(max_workers=8) as ex:
        ser = dict(zip(tickers, ex.map(_one_close, tickers)))
    ser = {t: s[~s.index.duplicated(keep="last")] for t, s in ser.items() if len(s) > 30}
    if not ser:
        return pd.DataFrame()
    df = pd.DataFrame(ser).sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    return df[~df.index.duplicated(keep="last")]


def rrg(closes: pd.DataFrame, bench: str = "SPY", tail: int = 8) -> pd.DataFrame:
    """JdK RS-Ratio / RS-Momentum 근사 (주봉).
    RS = 종목 ÷ 벤치마크, RS-Ratio = 100 × RS(4주 지수평균) ÷ RS(26주 평균),
    RS-Momentum = 100 × RS-Ratio ÷ 4주 전 RS-Ratio.  100 기준 4분면: 선도(↗)·약화(↘)·부진(↙)·개선(↖)."""
    if closes.empty or bench not in closes:
        return pd.DataFrame()
    w = closes.resample("W-FRI").last().dropna(how="all")
    if len(w) and w.index[-1] > closes.index[-1]:          # 이번 주(진행 중)는 실제 마지막 거래일로 표시
        w.index = w.index[:-1].append(pd.DatetimeIndex([closes.index[-1]]))
    b = w[bench]
    out = []
    for t in w.columns:
        if t == bench:
            continue
        rs = (w[t] / b).dropna()
        if len(rs) < 40:
            continue
        ratio = 100 * rs.ewm(span=4, adjust=False).mean() / rs.rolling(26).mean()
        mom = 100 * ratio / ratio.shift(4)
        d = pd.DataFrame({"ratio": ratio, "mom": mom}).dropna().iloc[-tail:]
        for i, (dt, r) in enumerate(d.iterrows()):
            out.append({"ticker": t, "date": dt, "ratio": float(r["ratio"]), "mom": float(r["mom"]), "last": i == len(d) - 1})
    df = pd.DataFrame(out)
    if len(df):
        df["quad"] = np.select([(df.ratio >= 100) & (df.mom >= 100), (df.ratio >= 100) & (df.mom < 100),
                                (df.ratio < 100) & (df.mom < 100)], ["선도", "약화", "부진"], "개선")
    return df


def perf_table(closes: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for t in closes.columns:
        c = closes[t].dropna()
        if len(c) < 30:
            continue

        def r(n):
            return float(c.iloc[-1] / c.iloc[-1 - n] - 1) * 100 if len(c) > n else None

        prev = c[c.index.year < c.index[-1].year]
        ytd = float(c.iloc[-1] / prev.iloc[-1] - 1) * 100 if len(prev) else None
        rows.append({"ticker": t, "name": SECTOR_ETF.get(t) or STYLE_ETF.get(t) or t, "price": float(c.iloc[-1]),
                     "w1": r(5), "m1": r(21), "m3": r(63), "ytd": ytd, "asof": str(c.index[-1].date()),
                     "kind": "섹터" if t in SECTOR_ETF else "스타일"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 3. 화면
# ---------------------------------------------------------------------------

def _score_label(s: float) -> str:
    return "튼튼" if s >= 65 else "보통" if s >= 45 else "약함" if s >= 30 else "매우 약함"


def _breadth_fig(r: dict):
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    d = r["series"]
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=d.index, y=d["p200"], name="200일선 위 %", line=dict(color="#FFB74D", width=2)), secondary_y=False)
    fig.add_trace(go.Scatter(x=d.index, y=d["p50"], name="50일선 위 %", line=dict(color="#5B9CFF", width=1.4)), secondary_y=False)
    fig.add_trace(go.Scatter(x=d.index, y=d["idx"], name=r["idx_name"], line=dict(color=MUTED, width=1.2, dash="dot")),
                  secondary_y=True)
    fig.add_hline(y=50, line=dict(color="#555B6E", dash="dash", width=1))
    fig.update_yaxes(range=[0, 100], ticksuffix="%", secondary_y=False)
    fig.update_yaxes(showgrid=False, secondary_y=True)
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=35, b=10), title="이동평균선 위 종목 비율 (1년)",
                      legend=dict(orientation="h", y=1.12), hovermode="x unified")
    return fig


def _hl_fig(r: dict):
    import plotly.graph_objects as go
    d = r["series"].iloc[-126:]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=d.index, y=d["nh"], name="52주 신고가", marker_color=C.UP))
    fig.add_trace(go.Bar(x=d.index, y=-d["nl"], name="52주 신저가", marker_color=C.DOWN))
    fig.update_layout(height=240, margin=dict(l=10, r=10, t=35, b=10), title="52주 신고가 / 신저가 종목 수 (6개월)",
                      barmode="relative", legend=dict(orientation="h", y=1.15), bargap=0.1)
    return fig


def _rrg_fig(df: pd.DataFrame):
    import plotly.graph_objects as go
    fig = go.Figure()
    if df.empty:
        return fig
    pad = 0.5
    xr = [min(df.ratio.min(), 100) - pad, max(df.ratio.max(), 100) + pad]
    yr = [min(df.mom.min(), 100) - pad, max(df.mom.max(), 100) + pad]
    quads = [(100, xr[1], 100, yr[1], "rgba(0,200,83,0.07)", "선도"), (100, xr[1], yr[0], 100, "rgba(255,214,0,0.06)", "약화"),
             (xr[0], 100, yr[0], 100, "rgba(239,83,80,0.07)", "부진"), (xr[0], 100, 100, yr[1], "rgba(91,156,255,0.08)", "개선")]
    for x0, x1, y0, y1, col, lab in quads:
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=y0, y1=y1, fillcolor=col, line_width=0, layer="below")
        fig.add_annotation(x=x1 if x1 != 100 else x0, y=y1 if y1 != 100 else y0, text=lab, showarrow=False,
                           xanchor="right" if x1 != 100 else "left", yanchor="top" if y1 != 100 else "bottom",
                           font=dict(color=MUTED, size=13))
    palette = ["#EF5350", "#FFB74D", "#FFD600", "#66BB6A", "#26C6DA", "#5B9CFF", "#AB47BC", "#EC407A", "#8D6E63", "#BDBDBD", "#00E676"]
    for i, (t, g) in enumerate(df.groupby("ticker", sort=False)):
        col = palette[i % len(palette)]
        nm = SECTOR_ETF.get(t, t)
        fig.add_trace(go.Scatter(x=g.ratio, y=g.mom, mode="lines+markers", name=f"{nm} {t}", line=dict(color=col, width=1.5),
                                 marker=dict(size=[4] * (len(g) - 1) + [11], color=col),
                                 customdata=np.stack([g.date.dt.strftime("%m-%d"), g.quad], axis=-1),
                                 hovertemplate=f"<b>{nm} ({t})</b><br>%{{customdata[0]}} · %{{customdata[1]}}"
                                               "<br>RS-Ratio %{x:.2f} · RS-Mom %{y:.2f}<extra></extra>"))
        lst = g.iloc[-1]
        fig.add_annotation(x=lst.ratio, y=lst.mom, text=nm, showarrow=False, yshift=12, font=dict(color=col, size=11))
    fig.add_hline(y=100, line=dict(color="#555B6E", width=1))
    fig.add_vline(x=100, line=dict(color="#555B6E", width=1))
    fig.update_xaxes(title="RS-Ratio (상대강도)", range=xr)
    fig.update_yaxes(title="RS-Momentum (상대강도 모멘텀)", range=yr)
    fig.update_layout(height=520, margin=dict(l=10, r=10, t=35, b=10), title="섹터 순환(RRG) — SPY 대비, 최근 8주",
                      showlegend=False)
    return fig


def render():
    st.markdown("## 🌊 시장 체력")
    st.caption("가격 캐시(바닥권 스캔이 받아 둔 2년 일봉)로 시장 내부의 '몇 개 종목이 오르고 있는지'를 봅니다. "
               "지수가 올라도 오르는 종목이 줄면 약한 상승일 수 있습니다.")
    if not P.prices():
        st.warning("가격 캐시가 없습니다. '🔥 바닥권 종목'에서 스캔을 한 번 실행하면 만들어집니다.")
        C.disclaimer()
        return

    names = {nm: g for g, _, nm, _ in GROUPS}
    pick = st.radio("시장", list(names), horizontal=True, key="br_group", label_visibility="collapsed")
    g = names[pick]
    with st.spinner("시장 체력 계산 중…"):
        r = group_stats(g)
    if not r:
        st.info(f"{pick} 데이터가 부족합니다.")
    else:
        sc = r["score"]
        C.cards([
            ("시장 체력 점수", f"{sc:.0f}", f"{_score_label(sc)} · 50 = 보통", C.score_color(sc)),
            ("200일선 위 종목", f"{r['p200']:.0f}%", f"1개월 {r['d21']:+.0f}%p", C.chg_color(r["d21"])),
            ("50일선 위 종목", f"{r['p50']:.0f}%", f"{r['n']}종목 기준", TEXT),
            ("오늘 상승 / 하락", f"<span style='color:{C.UP}'>{r['adv']}</span> / <span style='color:{C.DOWN}'>{r['dec']}</span>",
             f"{r['asof']} 기준", TEXT),
        ])
        C.cards([
            ("52주 신고가", f"{r['nh']}", "종목 수", C.UP),
            ("52주 신저가", f"{r['nl']}", "종목 수", C.DOWN),
            (f"{r['idx_name']} 1개월", "-" if r["idx_r1m"] is None else f"{r['idx_r1m']:+.1f}%", "지수 수익률",
             C.chg_color(r["idx_r1m"])),
            ("점수 구성", f"{r['comp']['p200']:.0f}·{r['comp']['p50']:.0f}·{r['comp']['ad']:.0f}",
             f"200선·50선·상승비율 / 신고가비율 {r['comp']['hl']:.0f}·추세 {r['comp']['trend']:.0f}", MUTED),
        ])
        if r["divergence"]:
            kind, msg = r["divergence"]
            (st.warning if kind == "bear" else st.info)(("⚠️ " if kind == "bear" else "💡 ") + msg)
        st.plotly_chart(_breadth_fig(r), width="stretch", key=f"br_fig_{g}")
        st.plotly_chart(_hl_fig(r), width="stretch", key=f"br_hl_{g}")

    if st.toggle("시장별 비교 표 보기 (7개 시장 계산, 처음 한 번 10초 남짓)", key="br_cmp"):
        rows = []
        for gg, _, nm, _ in GROUPS:
            x = group_stats(gg)
            if x:
                rows.append({"시장": nm, "종목 수": x["n"], "체력 점수": x["score"], "200일선 위 %": round(x["p200"], 1),
                             "50일선 위 %": round(x["p50"], 1), "1개월 변화 %p": round(x["d21"], 1), "상승": x["adv"],
                             "하락": x["dec"], "신고가": x["nh"], "신저가": x["nl"], "기준일": x["asof"]})
        if rows:
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    # --- 섹터 순환 ---
    st.markdown("### 🔄 미국 섹터 순환 (RRG)")
    st.caption("오른쪽 = 시장(SPY)보다 강함, 위쪽 = 상대강도가 좋아지는 중. 보통 개선 → 선도 → 약화 → 부진 순서로 시계 방향으로 돕니다. "
               "큰 점이 이번 주, 꼬리는 최근 8주.")
    tick = tuple([*SECTOR_ETF, *STYLE_ETF])
    with st.spinner("섹터 ETF 가격 불러오는 중…"):
        cl = etf_closes(tick)
    if cl.empty or "SPY" not in cl:
        st.info("섹터 ETF 가격을 가져오지 못했습니다.")
    else:
        rd = rrg(cl[[c for c in cl.columns if c in SECTOR_ETF or c == "SPY"]])
        if rd.empty:
            st.info("RRG 를 그릴 데이터가 부족합니다.")
        else:
            st.plotly_chart(_rrg_fig(rd), width="stretch", key="br_rrg")
            last = rd[rd["last"]]
            qtxt = " · ".join(f"**{q}** " + ", ".join(SECTOR_ETF.get(t, t) for t in last[last.quad == q].ticker)
                              for q in ("선도", "개선", "약화", "부진") if (last.quad == q).any())
            st.markdown(qtxt)

        st.markdown("### 📊 섹터·스타일 성과")
        pt = perf_table(cl)
        if len(pt):
            def spread(a, b, k):
                x = pt.set_index("ticker")
                if a in x.index and b in x.index and pd.notna(x.at[a, k]) and pd.notna(x.at[b, k]):
                    return float(x.at[a, k] - x.at[b, k])
                return None
            items = []
            for lab, a, b in (("성장 − 가치", "IWF", "IWD"), ("대형 − 소형", "SPY", "IWM")):
                m1, m3 = spread(a, b, "m1"), spread(a, b, "m3")
                win = (a, b) if m3 is not None else None
                sub = "" if win is None else f"3개월 {m3:+.1f}%p → {'앞섬' if m3 >= 0 else '뒤짐'} ({a} vs {b})"
                items.append((f"{lab} (1개월)", "-" if m1 is None else f"{m1:+.1f}%p", sub, C.chg_color(m1)))
            C.cards(items)
            try:
                from .. import watchlist as W
                starred = {t.upper() for t in W.tickers()}
            except Exception:
                W, starred = None, set()
            cols = [{"k": "s", "l": "", "t": "star"}, {"k": "name", "l": "이름", "t": "name"}, {"k": "ticker", "l": "ETF", "t": "tk"},
                    {"k": "kind", "l": "구분", "t": "text"}, {"k": "price", "l": "현재가", "t": "price"},
                    {"k": "w1", "l": "1주", "t": "pct"}, {"k": "m1", "l": "1개월", "t": "pct"},
                    {"k": "m3", "l": "3개월", "t": "pct"}, {"k": "ytd", "l": "연초 이후", "t": "pct"}]
            rows = [{**x, "_t": x["ticker"], "_star": x["ticker"].upper() in starred}
                    for x in pt.sort_values(["kind", "m1"], ascending=[True, False]).to_dict("records")]
            tres = None
            try:
                from .. import ui as UI
                tres = UI.stock_table("br_perf_tbl", cols, rows, height=min(640, 60 + 40 * len(rows)),
                                      hint="더블클릭 = 상세 분석 · ☆ = 관심종목 · 머리글 클릭 = 정렬")
            except Exception:
                st.dataframe(pt, width="stretch", hide_index=True)
            if tres is not None and getattr(tres, "star", None) and W is not None:
                t = tres.star.split("|")[0]
                on = W.toggle(t, SECTOR_ETF.get(t) or STYLE_ETF.get(t) or t)
                st.toast(f"{t} 관심종목 {'등록' if on else '해제'}")
                st.rerun(scope="app")
            if tres is not None and getattr(tres, "open", None):
                C.goto(tres.open.split("|")[0])
            C.csv_button(pt, f"섹터성과_{time.strftime('%Y%m%d')}", key="br_perf_csv")

    st.caption("시장 체력 점수 = 200일선 위 비율 30% + 50일선 위 비율 20% + 최근 10일 상승 종목 비율 15% "
               "+ 최근 10일 신고가 비율(신고가 ÷ 신고가+신저가) 15% + 200일선 위 비율의 1개월 변화 20%. "
               "RRG 는 JdK 방식을 공개 자료로 근사한 것입니다.")
    C.disclaimer()

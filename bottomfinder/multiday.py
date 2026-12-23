"""📅 며칠 보유 — 2026-12-12 '20년 일봉 · 실제 계좌처럼' 모의 투자로 고른 규칙 (Streamlit 없음).

근거: data_raw/scripts/wide_search.py · wide_rank.py · wide_port.py (로컬 전용)
  · 동시 보유 최대 5종목 · 한 종목에 계좌의 1/5 · 신호 다음 날 시가 매수 · 수수료·세금 포함 · 복리.

한국 K1 (2006~2026, 224종목):
  조건 (장 마감 종가 기준) — ① 종가가 20일 평균보다 '하루 평균 변동폭(ATR14)'의 3배 이상 아래
                          ② 그 하루 평균 변동폭이 주가의 4% 이상 (잘 움직이는 종목)
                          ③ 최근 6개월 상승률이 코스피보다 높음 (원래 강한 종목)
                          ④ 그날 코스피가 −1% 이상 하락 (시장이 같이 빠진 날)
                          ⑤ 20일 평균 거래대금 50억원 이상
  매매 — 다음 날 시가에 매수 → 매수가 + 3×ATR 에 닿으면 익절, 아니면 5거래일째 종가에 정리 (손절 없음).
  성적 (네이버 공식 일봉 · 앱과 같은 데이터 · 앱 신호와 1:1 일치 확인) — 연 11.6% (코스피 보유 6.4%) · 최대 낙폭 −26% (코스피 −55%)
        · 21년 중 18년 수익 · 2008년 +21% (코스피 −41%) · 연 18회 · 승률 63% · 회당 +3.4% · 2019~ 연 17.6% (코스피 12.3%).
  ※ 지금 상장된 종목으로만 시험 → 상장폐지된 종목이 빠져 실제보다 좋게 나왔을 수 있음.

코인 — 비트코인 200일선: 하루 종가(한국 09:00)가 200일 평균보다 위면 보유, 아래면 현금.
  2022~: 연 25% · 최대 낙폭 −32% (그냥 보유: 연 0% · −67%) · 2015~: 연 58% · −70% (그냥 보유 59% · −83%).
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from . import daytrade_data as DT

UNIVERSE = Path(__file__).resolve().parent.parent / "data" / "k1_universe.json"
K1 = {"d20": -3.0, "atrp": 4.0, "rs6": 0.0, "mkt": -1.0, "dv": 5000e6, "tgt": 3.0, "hold": 5, "slots": 5, "cost": 0.25}
K1_STATS = {"cagr": 11.6, "bench": 6.4, "mdd": -25.7, "bench_mdd": -55, "years": "2006~2026", "years_pos": "21년 중 18년",
            "per_year": 18, "win": 0.63, "avg": 3.4, "y2008": 21.4, "k2008": -40.7, "cagr19": 17.6, "bench19": 12.3}
BTC_STATS = {"cagr22": 25.1, "mdd22": -32, "hold22": -0.1, "hold_mdd22": -67, "cagr15": 58.2, "mdd15": -70, "hold15": 59.2, "hold_mdd15": -83}


def universe() -> list[dict]:
    try:
        return json.loads(UNIVERSE.read_text(encoding="utf-8"))["items"]
    except Exception:  # noqa: BLE001
        return []


def _naver_day(kind: str, code: str, days: int = 420) -> pd.DataFrame:
    end = DT.now_kst()
    start = end - timedelta(days=days)
    js = DT._json(f"{DT.NAVER_CHART}/domestic/{kind}/{code}/day?startDateTime={start:%Y%m%d}0000&endDateTime={end:%Y%m%d}2359",  # noqa: SLF001
                  "https://m.stock.naver.com/", 8)
    if not js or not isinstance(js, list):
        return pd.DataFrame()
    df = pd.DataFrame(js)
    out = pd.DataFrame({"open": pd.to_numeric(df["openPrice"], errors="coerce").values,
                        "high": pd.to_numeric(df["highPrice"], errors="coerce").values,
                        "low": pd.to_numeric(df["lowPrice"], errors="coerce").values,
                        "close": pd.to_numeric(df["closePrice"], errors="coerce").values,
                        "volume": pd.to_numeric(df["accumulatedTradingVolume"], errors="coerce").values},
                       index=pd.to_datetime(df["localDate"].astype(str), format="%Y%m%d", errors="coerce"))
    out = out[out.index.notna()].dropna(subset=["close"])
    out = out[out["volume"] > 0] if kind == "item" else out
    return out[~out.index.duplicated(keep="last")].sort_index()


def _regular_close(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """2026-09-14 부터 네이버 일봉에는 저녁 8시까지의 거래가 섞임 → 규칙은 정규장(15:30) 종가 기준이므로 야후의 정규장 값으로 고침.
    야후가 안 되면 네이버 값 그대로 (장중인 오늘도 그대로)."""
    from . import kr_gapdn as KG
    if df.empty or df.index[-1] < KG.REG_FROM:
        return df
    now = DT.now_kst()
    hit = _REG.get(ticker)
    if not hit or hit[0] != str(df.index[-2].date() if len(df) > 1 else ""):      # 지난 날 값은 안 바뀌므로 새 거래일이 생길 때만 다시 받음
        y = KG._yahoo_days(ticker)  # noqa: SLF001
        if not y:
            return df
        hit = _REG[ticker] = (str(df.index[-2].date() if len(df) > 1 else ""),
                              pd.DataFrame.from_dict(y, orient="index", columns=["open", "high", "low", "close"]))
    y = hit[1]
    live = df.index == pd.Timestamp(now.date()) if (now.hour, now.minute) <= (15, 35) else np.zeros(len(df), bool)
    y = y.reindex(df.index)
    ok = (df.index >= KG.REG_FROM) & ~live & y["close"].notna().to_numpy() & ((y["open"] / df["open"] - 1).abs() <= 0.03).to_numpy()
    df = df.astype(float).copy()
    for c in ("high", "low", "close"):
        df[c] = np.where(ok, y[c], df[c])
    return df


_REG: dict = {}      # 티커 → (마지막으로 끝난 거래일, 야후 정규장 일봉)


def k1_features(df: pd.DataFrame, kospi: pd.Series) -> pd.DataFrame:
    """백테스트(wide_search.feats)와 같은 계산."""
    o, h, l, c, v = (df[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.c_[h - l, np.abs(h - pc), np.abs(l - pc)], axis=1)
    atr = pd.Series(tr).rolling(14).mean().to_numpy()
    sma20 = pd.Series(c).rolling(20).mean().to_numpy()
    vavg = pd.Series(v).rolling(20).mean().shift(1).to_numpy()
    kc = kospi.reindex(df.index).ffill().to_numpy(float)
    lag = lambda x: np.r_[np.full(126, np.nan), x[:-126]] if len(x) > 126 else np.full(len(x), np.nan)  # noqa: E731
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "atr": atr,
                         "d20": (c - sma20) / atr, "atrp": atr / c * 100, "ret1": (c / pc - 1) * 100,
                         "rs6": ((c / lag(c)) - (kc / lag(kc))) * 100, "dv": c * vavg,
                         "mkt1": (kc / np.r_[np.nan, kc[:-1]] - 1) * 100}, index=df.index)


def _k1_hit(f: pd.DataFrame) -> np.ndarray:
    return ((f["d20"] <= K1["d20"]) & (f["atrp"] >= K1["atrp"]) & (f["rs6"] > K1["rs6"]) & (f["mkt1"] <= K1["mkt"])
            & (f["dv"] >= K1["dv"])).to_numpy()


def _trade(f: pd.DataFrame, i: int) -> dict:
    """신호 i (종가) → 다음 날 시가 매수 · 목표 +3 ATR · 5거래일째 종가 정리. 아직 진행 중이면 status 로 표시."""
    n = len(f)
    atr = float(f["atr"].iloc[i])
    if i + 1 >= n:
        return {"status": "buy", "entry": None, "target": None}
    e = float(f["open"].iloc[i + 1])
    tp = e + K1["tgt"] * atr
    for d in range(K1["hold"]):
        j = i + 1 + d
        if j >= n:
            last = float(f["close"].iloc[n - 1])
            return {"status": "hold", "entry": e, "target": tp, "day": d, "now": last, "pnl": (last / e - 1) * 100,
                    "exit_by": None}
        if d > 0 and f["open"].iloc[j] >= tp:
            px = float(f["open"].iloc[j])
            return {"status": "win", "entry": e, "target": tp, "exit": px, "exit_date": f.index[j], "pnl": (px / e - 1) * 100 - K1["cost"]}
        if f["high"].iloc[j] >= tp:
            return {"status": "win", "entry": e, "target": tp, "exit": tp, "exit_date": f.index[j], "pnl": (tp / e - 1) * 100 - K1["cost"]}
    j = i + K1["hold"]
    px = float(f["close"].iloc[j])
    return {"status": "time", "entry": e, "target": tp, "exit": px, "exit_date": f.index[j], "pnl": (px / e - 1) * 100 - K1["cost"]}


@DT._keep(1200)  # noqa: SLF001
def k1_scan() -> dict:
    """{asof, provisional, kospi_ret1, today: [오늘 신호], open: [보유 중/내일 매수], recent: [최근 1년 끝난 거래], summary}"""
    kos = _naver_day("index", "KOSPI")
    if kos.empty:
        return {"error": "코스피 지수를 불러오지 못했어요"}
    kospi = kos["close"]
    uni = universe()

    def one(x):
        try:
            df = _naver_day("item", x["code"])
            if len(df) < 140:
                return []
            f = k1_features(df, kospi)
            near = (f["d20"] <= -2.2) & (f["mkt1"] <= K1["mkt"]) & (f["atrp"] >= 3.5) & (f.index >= pd.Timestamp("2026-09-05"))
            if near.any():      # 저녁 거래가 섞인 기간에 신호 근처(기준 −3)까지 간 종목만 정규장 값으로 다시 (나머지는 어차피 신호 아님)
                f = k1_features(_regular_close(df, x["ticker"]), kospi)
            hits = np.nonzero(_k1_hit(f))[0]
            out = []
            for i in hits:
                if f.index[i] < f.index[-1] - pd.Timedelta(days=400):
                    continue
                out.append({"ticker": x["ticker"], "code": x["code"], "name": x["name"], "date": f.index[i],
                            "close": float(f["close"].iloc[i]), "ret1": float(f["ret1"].iloc[i]), "d20": float(f["d20"].iloc[i]),
                            "rs6": float(f["rs6"].iloc[i]), "atr": float(f["atr"].iloc[i]), **_trade(f, i)})
            return out
        except Exception:  # noqa: BLE001
            return []

    with ThreadPoolExecutor(8) as ex:
        sigs = [s for r in ex.map(one, uni) for s in r]
    asof = kos.index[-1]
    now = DT.now_kst()
    provisional = asof.date() == now.date() and DT.kr_session(now) in ("pre", "auction", "reg")
    # 계좌 자리(5개) 배정: 날짜순 · 같은 날은 많이 빠진 종목 먼저 · 이미 들고 있는 동안 자리가 차면 건너뜀
    sigs.sort(key=lambda s: (s["date"], s["ret1"]))
    held: list = []
    for s in sigs:
        held = [h for h in held if h.get("exit_date") is None or h["exit_date"] >= s["date"] + pd.Timedelta(days=1)]
        if len(held) < K1["slots"] and s["ticker"] not in {h["ticker"] for h in held}:
            s["taken"] = True
            held.append(s)
        else:
            s["taken"] = False
    done = [s for s in sigs if s["status"] in ("win", "time") and s["taken"]]
    pn = [s["pnl"] for s in done]
    summary = {"n": len(pn), "win": float(np.mean([p > 0 for p in pn])) if pn else None,
               "avg": float(np.mean(pn)) if pn else None, "sum": float(np.sum(pn)) if pn else None,
               "from": min((s["date"] for s in done), default=None)}
    return {"asof": asof, "provisional": provisional, "kospi_ret1": float(kospi.pct_change().iloc[-1] * 100), "kospi": float(kospi.iloc[-1]),
            "today": [s for s in sigs if s["date"] == asof],
            "open": [s for s in sigs if s["status"] in ("buy", "hold") and s["date"] < asof and s["taken"]],
            "recent": sorted(done, key=lambda s: s["date"], reverse=True), "summary": summary, "n_universe": len(uni), "all": sigs}


def k1_scan_ok() -> dict:
    """k1_scan 과 같음 · 실패했으면 빈 값 (실패한 결과를 오래 기억하지 않게)."""
    r = k1_scan()
    return {} if r.get("error") else r


@DT._keep(900)  # noqa: SLF001
def btc_state() -> dict:
    """비트코인 200일선 — 마지막으로 '마감된' 하루 종가 기준 (바이낸스 하루 = 한국 09:00 마감)."""
    df = DT._bn_klines("BTCUSDT", "1d", None, 500)  # noqa: SLF001
    if df.empty or len(df) < 210:
        return {"error": "비트코인 일봉을 불러오지 못했어요"}
    c = df["close"].astype(float)
    c.index = pd.to_datetime(c.index).normalize()
    live = float(c.iloc[-1])
    c = c.iloc[:-1]                                   # 진행 중인 오늘 봉 제외
    sma = c.rolling(200).mean()
    on = c > sma
    last = bool(on.iloc[-1])
    chg = on.ne(on.shift()).to_numpy().nonzero()[0]
    since_i = int(chg[-1]) if len(chg) else 0
    since = c.index[since_i]
    flips = [{"date": c.index[i], "on": bool(on.iloc[i]), "price": float(c.iloc[i])} for i in chg[-8:] if i >= 200]
    return {"on": last, "close": float(c.iloc[-1]), "sma": float(sma.iloc[-1]), "dist": (float(c.iloc[-1]) / float(sma.iloc[-1]) - 1) * 100,
            "since": since, "since_px": float(c.iloc[since_i]), "live": live, "live_dist": (live / float(sma.iloc[-1]) - 1) * 100,
            "asof": c.index[-1], "flips": flips[::-1]}


# ---------------------------------------------------------------------------
# 📱 휴대폰 알림 (ntfy) — 실시간 감시(realtime.py · 10분마다)와 GitHub 알림 작업(alerts_job.py)이 사용자마다 부른다.
#   md_k1  : 장 마감 뒤(15:35~) 확정된 K1 신호 · 5거래일째 아침 '오늘 종가에 정리' 안내
#   md_btc : 비트코인 200일선 상태가 바뀐 날 (처음 실행 때는 지금 상태만 기억하고 보내지 않음)
# 보낸 것은 사용자 저장소 md_state 에 기억 → 같은 알림을 두 번 보내지 않음.
# ---------------------------------------------------------------------------
def _fmt_won(x: float) -> str:
    return f"{x:,.0f}원"


def alert_messages(settings: dict, state: dict, now=None) -> list[tuple[str, str]]:
    """[(키, 메시지)] — 아직 안 보낸 것만. state 는 읽기만 (보낸 뒤 run_for_user 가 고침)."""
    from . import briefing as BR
    now = now or DT.now_kst()
    sent = set(state.get("sent") or [])
    out: list[tuple[str, str]] = []
    if BR.on(settings, "md_btc"):
        try:
            b = btc_state()
            if not b.get("error"):
                key = f"btc:{b['asof']:%Y-%m-%d}:{int(b['on'])}"
                prev = state.get("btc_on")
                if prev is not None and bool(prev) != b["on"] and key not in sent:
                    if b["on"]:
                        msg = (f"₿ <b>비트코인 → 🟢 보유 구간</b>\n{b['asof']:%m/%d} 종가 ${b['close']:,.0f} 가 200일 평균 ${b['sma']:,.0f} 위로 올라왔어요.\n"
                               f"이 규칙대로면 지금 사서, 종가가 다시 평균 아래로 내려갈 때까지 들고 있어요.")
                    else:
                        msg = (f"₿ <b>비트코인 → ⚪ 현금 구간</b>\n{b['asof']:%m/%d} 종가 ${b['close']:,.0f} 가 200일 평균 ${b['sma']:,.0f} 아래로 내려갔어요.\n"
                               f"이 규칙대로면 지금 팔고, 다시 평균 위로 올라올 때까지 기다려요.")
                    out.append((key, msg + "\n<i>⚡ 단타 › 📅 며칠 보유</i>"))
                out.append(("btc_on", int(b["on"])))       # 상태 기억용 (보내지 않음)
        except Exception:  # noqa: BLE001
            pass
    if BR.on(settings, "md_k1") and now.weekday() < 5:
        hm = now.hour * 100 + now.minute
        try:
            if hm >= 1535 or 800 <= hm < 1520:
                r = k1_scan()
                if not r.get("error"):
                    today = now.date()
                    if hm >= 1535 and not r["provisional"] and r["asof"].date() == today and r["today"]:
                        key = f"k1:{r['asof']:%Y-%m-%d}"
                        if key not in sent:
                            lines = [f"• <b>{esc(s['name'])}</b> 종가 {_fmt_won(s['close'])} ({s['ret1']:+.1f}%) · 목표 = 내일 시가 + {_fmt_won(3 * s['atr'])}"
                                     for s in r["today"][:K1["slots"]]]
                            more = f"\n(그 밖에 {len(r['today']) - K1['slots']}개 — 자리 5칸이 차면 건너뛰어요)" if len(r["today"]) > K1["slots"] else ""
                            out.append((key, f"📅 <b>한국 K1 신호</b> · {r['asof']:%m/%d} 코스피 {r['kospi_ret1']:+.1f}%\n" + "\n".join(lines) + more
                                        + "\n\n내일 아침 시가에 계좌의 1/5씩 사고, 목표가에 매도 주문 · 안 닿으면 5거래일째 종가에 정리.\n<i>⚡ 단타 › 📅 며칠 보유</i>"))
                    if 800 <= hm < 1520:
                        for s in r["open"]:
                            if s["status"] == "hold" and s.get("day") == K1["hold"] - 1 and r["asof"].date() < today:
                                key = f"k1x:{s['ticker']}:{s['date']:%Y-%m-%d}"
                                if key not in sent:
                                    out.append((key, f"📅 <b>K1 정리하는 날</b> · {esc(s['name'])}\n오늘이 5거래일째예요. 목표가 {_fmt_won(s['target'])} 에 안 닿으면 "
                                                     f"<b>오늘 종가</b>에 팔아요. (매수 {_fmt_won(s['entry'])} · 어제 종가 기준 {s['pnl']:+.1f}%)"))
        except Exception:  # noqa: BLE001
            pass
    return out


def esc(x) -> str:
    import html
    return html.escape(str(x))


def run_for_user(settings: dict, send, state: dict, now=None, log=print) -> int:
    """한 사용자: 보낼 알림을 보내고 state(md_state)를 고친다. send(text) → bool. 보낸 수."""
    sent = list(state.get("sent") or [])
    n = 0
    btc_fail = False
    for key, msg in alert_messages(settings, state, now):
        if key == "btc_on":
            if not btc_fail:   # 바뀐 걸 알리지 못했으면 상태를 그대로 둬서 다음에 다시 알림
                state["btc_on"] = msg
            continue
        try:
            if send(msg):
                n += 1
                sent.append(key)
            elif key.startswith("btc:"):
                btc_fail = True
        except Exception as e:  # noqa: BLE001
            btc_fail = btc_fail or key.startswith("btc:")
            log(f"  며칠 보유 알림 실패: {e}")
    state["sent"] = sent[-200:]
    return n

"""💼 포트폴리오(보유 종목) — 거래 기록으로 보유 현황 · 손익 · 위험 · 관리선(손절/추적손절/추세 이탈/목표가)을 계산.

저장: userstore "portfolio" = 거래 목록
  {"id", "ticker", "name", "side": "buy"|"sell", "date": "YYYY-MM-DD", "qty", "price", "fee", "memo"}
평균단가는 이동평균법(매수 시 평단 갱신, 매도 시 평단 유지)으로 계산한다. 통화는 종목의 거래 통화.
"""
from __future__ import annotations

import io
import uuid
from datetime import date, datetime

import numpy as np
import pandas as pd

from . import config as C
from . import data as D
from . import technical as T
from . import userstore as US
from .common import MARKET_CUR

FIELD = "portfolio"


# ---------------------------------------------------------------------------
# 거래 기록
# ---------------------------------------------------------------------------

def load_tx() -> list[dict]:
    tx = US.get(FIELD, []) or []
    return [t for t in tx if t.get("ticker") and t.get("qty")]


def save_tx(tx: list[dict]) -> bool:
    tx = sorted(tx, key=lambda t: (t.get("date") or "", t.get("side") != "buy"))
    return US.put(FIELD, tx)


def add_tx(ticker: str, side: str, qty: float, price: float, when: str | date | None = None, fee: float = 0.0,
           name: str = "", memo: str = "") -> bool:
    tx = load_tx()
    tx.append({"id": uuid.uuid4().hex[:10], "ticker": ticker, "name": name, "side": side,
               "date": str(when or date.today())[:10], "qty": float(qty), "price": float(price), "fee": float(fee or 0), "memo": memo})
    return save_tx(tx)


def delete_tx(tx_id: str) -> bool:
    return save_tx([t for t in load_tx() if t.get("id") != tx_id])


def currency_of(ticker: str) -> str:
    return MARKET_CUR.get(D.market_of(ticker), "USD")


def holdings(tx: list[dict]) -> pd.DataFrame:
    """종목별: 수량 · 평단 · 투자원금 · 실현손익 · 첫 매수일 · 통화. 전량 매도한 종목은 qty=0 으로 남김(실현손익 합계용)."""
    rows: dict[str, dict] = {}
    for t in sorted(tx, key=lambda x: (x.get("date") or "", x.get("side") != "buy")):
        tk = t["ticker"]
        r = rows.setdefault(tk, {"ticker": tk, "name": t.get("name") or tk, "qty": 0.0, "avg": 0.0, "realized": 0.0,
                                 "first": t.get("date"), "fees": 0.0, "currency": currency_of(tk), "n_tx": 0})
        q, p, fee = float(t["qty"]), float(t["price"]), float(t.get("fee") or 0)
        r["fees"] += fee
        r["n_tx"] += 1
        if t.get("name"):
            r["name"] = t["name"]
        if t["side"] == "buy":
            if r["qty"] <= 1e-12:
                r["first"] = t.get("date")
            r["avg"] = (r["avg"] * r["qty"] + p * q + fee) / (r["qty"] + q)
            r["qty"] += q
        else:
            q = min(q, r["qty"])
            r["realized"] += (p - r["avg"]) * q - fee
            r["qty"] -= q
    df = pd.DataFrame(rows.values())
    if df.empty:
        return pd.DataFrame(columns=["ticker", "name", "qty", "avg", "realized", "first", "fees", "currency", "n_tx"])
    df["cost"] = df["qty"] * df["avg"]
    return df


# ---------------------------------------------------------------------------
# 환율 · 관리선
# ---------------------------------------------------------------------------

def krw_rate(cur: str) -> float:
    if cur == "KRW":
        return 1.0
    return D.fx_rate(cur, "KRW") or {"USD": 1350.0, "JPY": 9.0, "CNY": 190.0, "HKD": 175.0}.get(cur, 1.0)


def manage_lines(ticker: str, avg: float, first: str | None, price: float | None = None) -> dict:
    """보유 종목 관리선 (추세 보유형 규칙 기반).
    - 손절가: 평단 − ATR×SYS_STOP_ATR (EMA200 위로 올라서기 전 '바닥 매수' 단계에서만 의미)
    - 추적손절: 매수 후 최고 종가 − ATR×SYS_TRAIL_ATR
    - 추세 이탈선: EMA200 (종가가 2일 연속 아래 + EMA50 하락 → 청산)
    - 목표가: 위쪽 첫 매물대 저항, 없으면 52주 고가
    """
    out = {"stop": None, "trail": None, "ema200": None, "target": None, "action": "데이터 없음", "color": "#78909C",
           "bottom": None, "top": None, "trend": "", "rsi": None, "chg": None, "close": None, "prev": None}
    try:
        px = D.history(ticker, period="2y")
        if px.empty or len(px) < 30:
            return out
        c = px["close"]
        price = float(price or c.iloc[-1])
        a = float(T.atr(px, 14).iloc[-1])
        bf, tf = T.bottom_finder(px, use_htf=False), T.top_finder(px, use_htf=False)
        e50, e200 = bf["ema50"], bf["ema200"]
        since = c[c.index >= pd.Timestamp(first)] if first else c.iloc[-60:]
        peak = float(since.max()) if len(since) else price
        stop = avg - C.SYS_STOP_ATR * a
        trail = peak - C.SYS_TRAIL_ATR * a
        res = T.resistance_levels(px, price)
        target = float(res[0]) if res else float(px["high"].iloc[-252:].max())
        if target <= price * 1.005:
            target = max(float(px["high"].iloc[-252:].max()), price * 1.1)
        below2 = bool(c.iloc[-1] < e200.iloc[-1] and c.iloc[-2] < e200.iloc[-2])
        e50_down = bool(e50.iloc[-1] < e50.iloc[-6]) if len(e50) > 6 else False
        uptrend = bool(c.iloc[-1] > e200.iloc[-1] and e50.iloc[-1] > e200.iloc[-1])
        top = float(tf["top_score"].ewm(span=3).mean().iloc[-1]) if "top_score" in tf else None
        bot = float(bf["score_sm"].iloc[-1]) if pd.notna(bf["score_sm"].iloc[-1]) else None
        armed = bool((since > e200.reindex(since.index)).any()) if len(since) else uptrend
        gain = price / avg - 1 if avg else 0
        if not armed and price < stop:
            act, col = "🔴 손절선 이탈 — 손절 검토", "#FF1744"
        elif armed and below2 and e50_down:
            act, col = "🔴 추세 이탈 — 청산 검토", "#FF1744"
        elif gain >= 0.2 and price < trail:
            act, col = "🟠 추적손절선 도달 — 익절 검토", "#FF9100"
        elif top is not None and top >= 70:
            act, col = "🟠 과열(고점 점수 70↑) — 일부 익절 검토", "#FF9100"
        elif price >= target:
            act, col = "🟡 목표가 도달 — 일부 익절 고려", "#FFD600"
        elif uptrend:
            act, col = "🟢 상승추세 — 보유", "#00C853"
        elif bot is not None and bot >= 60:
            act, col = "🟢 바닥권 — 보유 · 추가 매수 검토", "#64DD17"
        else:
            act, col = "⚪ 추세 아님 — 손절선 지키며 보유", "#90A4AE"
        out.update(stop=float(stop), trail=float(trail) if gain >= 0.2 else None, ema200=float(e200.iloc[-1]), target=target,
                   action=act, color=col, bottom=bot, top=top, trend="상승추세" if uptrend else ("하락추세" if below2 else "중립"),
                   rsi=float(bf["rsi"].iloc[-1]), chg=float(c.iloc[-1] / c.iloc[-2] - 1) * 100, close=float(c.iloc[-1]), prev=float(c.iloc[-2]),
                   armed=armed, atr=a, peak=peak)
    except Exception:
        pass
    return out


# ---------------------------------------------------------------------------
# 위험 · 수익률 추이
# ---------------------------------------------------------------------------

def _close_krw(ticker: str, period: str = "2y") -> pd.Series:
    h = D.history(ticker, period=period)
    if h.empty:
        return pd.Series(dtype=float)
    s = h["close"].copy()
    cur = currency_of(ticker)
    if cur != "KRW":
        fx = D.history({"USD": "KRW=X", "JPY": "JPYKRW=X", "CNY": "CNYKRW=X", "HKD": "HKDKRW=X"}.get(cur, "KRW=X"), period=period)
        if not fx.empty:
            s = s * fx["close"].reindex(s.index, method="ffill").bfill()
        else:
            s = s * krw_rate(cur)
    s.index = pd.DatetimeIndex(s.index).normalize()
    return s[~s.index.duplicated(keep="last")]


def risk(hold: pd.DataFrame, bench: str = "SPY") -> dict:
    """현재 비중 기준 1년 위험: 연 변동성 · 최대낙폭 · 베타 · 상관관계."""
    live = hold[hold["qty"] > 0]
    if live.empty:
        return {}
    closes = {t: _close_krw(t, "2y") for t in live["ticker"]}
    px = pd.DataFrame({t: s for t, s in closes.items() if len(s)}).sort_index().ffill().iloc[-253:]
    if px.shape[1] == 0 or len(px) < 30:
        return {}
    w = live.set_index("ticker")["value_krw"].reindex(px.columns).fillna(0)
    w = w / w.sum() if w.sum() else w
    rets = px.pct_change().dropna(how="all").fillna(0)
    port = (rets * w).sum(axis=1)
    eq = (1 + port).cumprod()
    out = {"vol": float(port.std() * np.sqrt(252) * 100), "mdd": float((eq / eq.cummax() - 1).min() * 100),
           "ret1y": float((eq.iloc[-1] - 1) * 100), "corr": rets.corr() if rets.shape[1] > 1 else None, "equity": eq}
    b = D.history(bench, period="2y")
    if not b.empty:
        br = b["close"].copy()
        br.index = pd.DatetimeIndex(br.index).normalize()
        br = br[~br.index.duplicated(keep="last")].pct_change().reindex(port.index).fillna(0)
        if br.var() > 0:
            out["beta"] = float(np.cov(port, br)[0, 1] / br.var())
        out["bench_ret1y"] = float(((1 + br).prod() - 1) * 100)
    return out


def equity_curve(tx: list[dict], bench: str = "SPY") -> pd.DataFrame | None:
    """거래 기록으로 일별 평가금액(원화)과 시간가중 수익률(현금 입출금 효과 제거) vs 벤치마크."""
    if not tx:
        return None
    tx = sorted(tx, key=lambda t: t["date"])
    start = pd.Timestamp(tx[0]["date"])
    tks = sorted({t["ticker"] for t in tx})
    closes = {t: _close_krw(t, "5y" if (pd.Timestamp.today() - start).days > 700 else "2y") for t in tks}
    px = pd.DataFrame({t: s for t, s in closes.items() if len(s)}).sort_index().ffill()
    px = px[px.index >= start]
    if px.empty:
        return None
    qty = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    flow = pd.Series(0.0, index=px.index)
    for t in tx:
        if t["ticker"] not in qty.columns:
            continue
        d = pd.Timestamp(t["date"])
        idx = qty.index[qty.index >= d]
        if not len(idx):
            continue
        sgn = 1 if t["side"] == "buy" else -1
        qty.loc[idx, t["ticker"]] += sgn * float(t["qty"])
        fx = krw_rate(currency_of(t["ticker"]))
        flow.loc[idx[0]] += sgn * float(t["qty"]) * float(t["price"]) * fx
    val = (qty.clip(lower=0) * px.fillna(0)).sum(axis=1)
    prev = val.shift(1)
    r = ((val - flow) / prev - 1).where(prev > 0).fillna(0).clip(-0.5, 0.5)
    twr = (1 + r).cumprod() - 1
    out = pd.DataFrame({"평가금액": val, "수익률%": twr * 100})
    b = D.history(bench, period="5y")
    if not b.empty:
        bc = b["close"].copy()
        bc.index = pd.DatetimeIndex(bc.index).normalize()
        bc = bc[~bc.index.duplicated(keep="last")].reindex(out.index, method="ffill")
        out[f"{bench}%"] = (bc / bc.dropna().iloc[0] - 1) * 100 if bc.notna().any() else np.nan
    return out


# ---------------------------------------------------------------------------
# CSV 가져오기 / 내보내기
# ---------------------------------------------------------------------------

CSV_COLS = ["날짜", "티커", "종목명", "구분", "수량", "가격", "수수료", "메모"]


def to_csv(tx: list[dict]) -> bytes:
    df = pd.DataFrame([{"날짜": t["date"], "티커": t["ticker"], "종목명": t.get("name", ""), "구분": "매수" if t["side"] == "buy" else "매도",
                        "수량": t["qty"], "가격": t["price"], "수수료": t.get("fee", 0), "메모": t.get("memo", "")} for t in tx],
                      columns=CSV_COLS)
    return df.to_csv(index=False).encode("utf-8-sig")


def from_csv(raw: bytes | str) -> list[dict]:
    """증권사 내역을 붙여넣기 좋게: 열 이름이 날짜/티커/구분/수량/가격(+수수료·메모·종목명) 이면 된다. 구분 = 매수/매도/buy/sell."""
    text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
    sep = "\t" if text.count("\t") > text.count(",") else ","
    df = pd.read_csv(io.StringIO(text), sep=sep)
    alias = {"date": "날짜", "일자": "날짜", "ticker": "티커", "종목코드": "티커", "symbol": "티커", "side": "구분", "매매구분": "구분",
             "qty": "수량", "quantity": "수량", "price": "가격", "단가": "가격", "fee": "수수료", "memo": "메모", "name": "종목명"}
    df = df.rename(columns={c: alias.get(str(c).strip().lower(), alias.get(str(c).strip(), str(c).strip())) for c in df.columns})
    out = []
    for _, r in df.iterrows():
        try:
            side = str(r.get("구분", "매수")).strip().lower()
            out.append({"id": uuid.uuid4().hex[:10], "ticker": str(r["티커"]).strip().upper().replace(".KS", ".KS"),
                        "name": "" if pd.isna(r.get("종목명")) else str(r.get("종목명")),
                        "side": "sell" if side in ("매도", "sell", "s") else "buy",
                        "date": str(pd.Timestamp(r["날짜"]).date()), "qty": float(str(r["수량"]).replace(",", "")),
                        "price": float(str(r["가격"]).replace(",", "")),
                        "fee": 0.0 if pd.isna(r.get("수수료")) else float(str(r.get("수수료")).replace(",", "")),
                        "memo": "" if pd.isna(r.get("메모")) else str(r.get("메모"))})
        except Exception:
            continue
    return out


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")

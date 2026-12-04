"""실시간 신호 모니터 (백그라운드 상주).

N분마다 관심종목을 다시 계산해 '새로 생긴' 신호만 알린다 (같은 신호 중복 알림 없음).
알림 경로: 윈도우 팝업 + 텔레그램(설정 시) + signals_log.csv (대시보드 '실시간 모니터'에서 확인)

감시 이벤트
  - 일봉 BOTTOM / TOP 신호 (오늘 진행 중인 봉 포함 → 장중 선행 포착)
  - 장중(60분봉) BOTTOM / TOP 신호
  - 종합 바닥 점수 70↑ 진입, 고점 점수 70↑ 진입
  - 항복 신호: VIX9D/VIX 역전, 풋콜 ≥1.1, BTC OI 급감+펀딩 음수, Hash Ribbons
  - 내부자 클러스터 매수, 외국인·기관 매집 다이버전스

실행:  monitor.bat   (Ctrl+C 로 종료)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from bottomfinder import config as C
from bottomfinder import data as D
from bottomfinder import notify as N
from bottomfinder import scoring as S
from bottomfinder import technical as T
from bottomfinder import watchlist as W
from bottomfinder import alerts as A

ROOT = Path(__file__).parent
STATE = ROOT / "monitor_state.json"
STATUS = ROOT / "monitor_status.json"
HEARTBEAT = ROOT / "monitor_heartbeat.json"


def load_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(s: dict):
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")


def fire(state: dict, key: str, ticker: str, kind: str, msg: str, price=None, score=None, cooldown_h: float = 20):
    """같은 key 는 cooldown 시간 안에 다시 알리지 않는다."""
    last = state.get(key)
    now = time.time()
    if last and now - last < cooldown_h * 3600:
        return False
    state[key] = now
    r = N.send(ticker, kind, msg, price, score, use_toast=C.MONITOR_WINDOWS_TOAST)
    print(f"  🔔 [{kind}] {ticker} {msg}  (텔레그램 {'O' if r['telegram'] else '-'}, 팝업 {'O' if r['toast'] else '-'})")
    return True


def intraday_signals(ticker: str) -> tuple[bool, bool, float | None]:
    df = D.intraday(ticker, C.MONITOR_INTRADAY, "60d")
    if df.empty or len(df) < 250:
        return False, False, None
    bf, tf = T.bottom_finder(df, use_htf=False), T.top_finder(df, use_htf=False)
    # 마지막 봉은 미완성 → 직전 2개 확정봉에서 신호 확인
    return bool(bf["signal"].iloc[-3:-1].any()), bool(tf["top_signal"].iloc[-3:-1].any()), float(bf["score"].iloc[-2])


def _p(x) -> str:
    x = float(x)
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:,.2f}" if abs(x) >= 1 else f"{x:,.6f}"


def run_once(tickers: list[str], state: dict) -> list[dict]:
    regime = S.get_regime()
    sents = {"us": S.market_sentiment_block()}
    alerts_cfg = W.load()
    rows = []
    today = datetime.now().strftime("%Y-%m-%d")
    for t in tickers:
        try:
            tk = S.K.resolve(t)
            m = D.market_of(tk)
            if m not in sents and m != "crypto":
                sents[m] = S.kr_sentiment_block() if m == "kr" else S.asia_sentiment_block(m) if m in D.ASIA else sents["us"]
            a = S.analyze(tk, sentiment_cache=sents.get(m), light=True, regime=regime)
            if a is None:
                continue
            tech = a.blocks["technical"].extra
            bsig, tsig, iscore = intraday_signals(tk)
            row = {"ticker": a.ticker, "name": a.name, "price": a.price, "bottom": round(a.total or 0, 1), "top": round(a.top_total or 0, 1),
                   "label": a.label, "trend": tech["trend"], "rsi": round(tech["rsi"], 1), "intraday_score": None if iscore is None else round(iscore, 1),
                   "daily_bottom": bool(a.bf["signal"].iloc[-2:].any()), "daily_top": bool(a.tf["top_signal"].iloc[-2:].any()),
                   "intraday_bottom": bsig, "intraday_top": tsig, "alerts": a.alerts}
            rows.append(row)
            px = a.price
            if row["daily_bottom"]:
                fire(state, f"{a.ticker}|dB|{today}", a.ticker, "일봉 BOTTOM", f"바닥 신호 · 종합 {a.total:.0f}점 · {tech['trend']}", px, a.total)
            if row["daily_top"]:
                fire(state, f"{a.ticker}|dT|{today}", a.ticker, "일봉 TOP", f"고점 신호 · 고점점수 {a.top_total:.0f}", px, a.top_total)
            if bsig:
                fire(state, f"{a.ticker}|iB", a.ticker, f"{C.MONITOR_INTRADAY} BOTTOM", f"장중 바닥 신호 (장중점수 {iscore:.0f}, 일봉 종합 {a.total:.0f})", px, iscore, 6)
            if tsig:
                fire(state, f"{a.ticker}|iT", a.ticker, f"{C.MONITOR_INTRADAY} TOP", f"장중 고점 신호 (고점점수 {a.top_total:.0f})", px, a.top_total, 6)
            if (a.total or 0) >= 70:
                fire(state, f"{a.ticker}|B70", a.ticker, "바닥 점수 70↑", f"{a.label} {a.total:.0f}점 · 레짐 {regime.label}", px, a.total, 72)
            if (a.top_total or 0) >= 70:
                fire(state, f"{a.ticker}|T70", a.ticker, "고점 점수 70↑", f"과열 {a.top_total:.0f}점 — 분할 매도 고려", px, a.top_total, 72)
            if a.trend and a.trend["new_uptrend"]:
                fire(state, f"{a.ticker}|trendUp", a.ticker, "추세 전환 매수", f"상승추세 전환 (종가>EMA200 {a.trend['ema200']:,.2f}, EMA50>EMA200)", px, a.total, 24 * 10)
            if a.trend and a.trend["exit_now"]:
                fire(state, f"{a.ticker}|trendExit", a.ticker, "추세 이탈 매도", f"EMA200({a.trend['ema200']:,.2f}) 아래 2일 + EMA50 하락 — 보유 시 청산", px, a.top_total, 24 * 10)
            row["trend_hold"] = a.trend["text"] if a.trend else ""
            # 가격 알림 (관심종목에 설정한 매수 희망가 / 목표가)
            w = next((d for d in alerts_cfg if d["ticker"].upper() == a.ticker.upper()), None)
            if w and w.get("alert_below") and px <= float(w["alert_below"]):
                fire(state, f"{a.ticker}|below|{w['alert_below']}", a.ticker, "가격 알림 ↓",
                     f"현재가 {_p(px)} ≤ 매수 희망가 {_p(w['alert_below'])} · 바닥 점수 {a.total:.0f}", px, a.total, 12)
            if w and w.get("alert_above") and px >= float(w["alert_above"]):
                fire(state, f"{a.ticker}|above|{w['alert_above']}", a.ticker, "가격 알림 ↑",
                     f"현재가 {_p(px)} ≥ 목표가 {_p(w['alert_above'])} · 고점 점수 {a.top_total:.0f}", px, a.top_total, 12)
            for al in a.alerts:
                if al.startswith(("📈", "📉")):
                    continue
                if al.startswith(("🚨 항복", "🚨 미국 항복")):  # 시장 전체 신호 → 종목별 중복 없이 1회
                    fire(state, f"MARKET|{al.split(':')[-1][:25]}|{today}", "미국시장", "시장 항복", al.split(": ", 1)[-1], None, None, 20)
                elif al.startswith(("🚨", "⛏", "👔", "🏦")):
                    fire(state, f"{a.ticker}|{al[:30]}", a.ticker, "특수 신호", al, px, a.total, 48)
        except Exception as e:  # noqa: BLE001
            print(f"  {t}: 오류 {e}")
            traceback.print_exc(limit=1)
    STATUS.write_text(json.dumps({"time": datetime.now().isoformat(timespec="seconds"), "regime": regime.label,
                                  "multiplier": regime.multiplier, "rows": rows}, ensure_ascii=False, default=str), encoding="utf-8")
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--interval", type=float, default=C.MONITOR_INTERVAL_MIN, help="반복 주기(분)")
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args(argv)
    print(f"[모니터 시작] ⭐ 관심종목 감시 · {args.interval}분 주기 · 장중봉 {C.MONITOR_INTRADAY}")
    state = load_state()
    while True:
        t0 = time.time()
        if not args.once:  # 대시보드가 '백그라운드 모니터 실행 중'을 알 수 있도록
            HEARTBEAT.write_text(json.dumps({"time": t0, "interval_min": args.interval}), encoding="utf-8")
        tickers = args.tickers or W.tickers()  # 매 주기마다 다시 읽음 → 대시보드에서 별을 누르면 바로 반영
        if not tickers:
            print(f"{datetime.now():%H:%M:%S} 관심종목이 없습니다. 대시보드 종목 분석 화면에서 ☆ 를 눌러 등록하세요.")
            if args.once:
                return 0
            time.sleep(60)
            continue
        print(f"\n{datetime.now():%Y-%m-%d %H:%M:%S} {len(tickers)}종목 스캔…")
        for fn in (D.history, D.cnn_fear_greed, D.crypto_fear_greed, D.funding_rate):
            fn.cache_clear()
        rows = run_once(tickers, state)
        save_state(state)
        try:  # 알림 센터 규칙 · 포트폴리오 관리선 · 실적 임박 (가격 알림은 위에서 이미 처리)
            A.run_for_current_user(send=True, price_alerts=False)
        except Exception as e:  # noqa: BLE001
            print(f"  알림 규칙 오류: {e}")
        for r in sorted(rows, key=lambda x: -x["bottom"])[:10]:
            print(f"  {r['ticker']:<11} 바닥 {r['bottom']:5.1f} 고점 {r['top']:5.1f} {r['label']:<8} {r['trend']}")
        print(f"  ({time.time() - t0:.0f}초 소요)")
        if args.once:
            return 0
        time.sleep(max(30, args.interval * 60 - (time.time() - t0)))


if __name__ == "__main__":
    sys.exit(main())

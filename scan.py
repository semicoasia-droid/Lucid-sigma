"""자동 저점 알림 스캐너 (콘솔 / 텔레그램).

사용법
  .venv\\Scripts\\python scan.py                  # 기본 관심종목 스캔
  .venv\\Scripts\\python scan.py AAPL NVDA BTC-USD # 원하는 종목만
  .venv\\Scripts\\python scan.py --min 60          # 알림 기준 점수 변경

텔레그램 알림을 받으려면 환경변수 두 개를 설정:
  TELEGRAM_BOT_TOKEN  (@BotFather 에서 만든 내 봇 토큰)
  TELEGRAM_CHAT_ID    (내 채팅 ID)
결과는 매번 scan_history.csv 에 누적 저장된다.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

from bottomfinder import config as C
from bottomfinder import scoring as S

ROOT = Path(__file__).parent


def send_telegram(text: str) -> bool:
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": text, "parse_mode": "HTML"}, timeout=15)
        return r.ok
    except Exception:
        return False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--min", type=float, default=C.ALERT_SCORE, help="알림 기준 종합 점수")
    args = ap.parse_args(argv)
    tickers = args.tickers or (C.WATCHLIST_STOCKS + C.WATCHLIST_CRYPTO + C.INDEX_TICKERS)

    sent = S.market_sentiment_block()
    print(f"[시장 심리 점수] {sent.score:.0f}" if sent.score is not None else "[시장 심리] 조회 실패")
    rows = []
    for t in tickers:
        try:
            a = S.analyze(t, sentiment_cache=sent, light=True)
        except Exception as e:  # noqa: BLE001
            print(f"  {t:<12} 오류: {e}")
            continue
        if a is None:
            print(f"  {t:<12} 데이터 없음")
            continue
        tech = a.blocks["technical"].extra
        r = {"time": datetime.now().strftime("%Y-%m-%d %H:%M"), "ticker": t, "total": round(a.total or 0, 1),
             "grade": a.label, "technical": round(a.blocks["technical"].score or 0, 1), "price": round(a.price, 4),
             "rsi": round(tech["rsi"], 1), "trend": tech["trend"], "signal_5d": tech["signal_recent"]}
        for k in ("valuation", "cycle", "sentiment"):
            if k in a.blocks and a.blocks[k].score is not None:
                r[k] = round(a.blocks[k].score, 1)
        rows.append(r)
        flag = " 🟢BOTTOM" if tech["signal_recent"] else ""
        print(f"  {t:<12} 종합 {r['total']:5.1f}  차트 {r['technical']:5.1f}  {a.label:<10} {tech['trend']}{flag}")

    if not rows:
        return 1
    df = pd.DataFrame(rows).sort_values("total", ascending=False)
    hist = ROOT / "scan_history.csv"
    df.to_csv(hist, mode="a", header=not hist.exists(), index=False, encoding="utf-8-sig")

    hits = df[(df["total"] >= args.min) | (C.ALERT_TECH_SIGNAL & df["signal_5d"])]
    if not hits.empty:
        lines = [f"📉 <b>저점 알림</b> ({datetime.now():%m/%d %H:%M})",
                 f"시장 심리 점수: {sent.score:.0f}" if sent.score is not None else ""]
        for _, r in hits.iterrows():
            lines.append(f"• <b>{r['ticker']}</b> {r['total']:.0f}점 {r['grade']} | 차트 {r['technical']:.0f} | "
                         f"RSI {r['rsi']} | {r['trend']}{' | 🟢BOTTOM 신호' if r['signal_5d'] else ''}")
        msg = "\n".join(x for x in lines if x)
        ok = send_telegram(msg)
        print("\n" + msg.replace("<b>", "").replace("</b>", ""))
        print("→ 텔레그램 전송 " + ("완료" if ok else "안 함 (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID 미설정)"))
    else:
        print(f"\n알림 기준({args.min:.0f}점) 이상 종목 없음.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

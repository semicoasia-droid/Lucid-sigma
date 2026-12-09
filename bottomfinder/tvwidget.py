"""⛶ 전체보기 — TradingView 공식 무료 차트 위젯 (드로잉 도구 · 지표 · 전략 · 지표 검색).

- 미국 주식 · 코인 · 일부 해외 지수: 위젯에서 바로 열림.
- 한국 주식(KRX): TradingView 가 무료 위젯에 한국 거래소 시세를 제공하지 않아 위젯에서 열리지 않는다 → TradingView 사이트로 연결.
- '항상 켤 지표'는 앱 설정에 저장해 열 때마다 위젯에 넣어 준다 (위젯 안에서 직접 추가한 지표·그림은 위젯을 닫으면 사라짐 — TradingView 위젯의 규칙).
"""
from __future__ import annotations

import json

# (표시 이름, TradingView 지표 ID)
STUDIES = [
    ("이동평균선 (단순)", "MASimple@tv-basicstudies"),
    ("지수 이동평균선", "MAExp@tv-basicstudies"),
    ("볼린저 밴드", "BB@tv-basicstudies"),
    ("일목균형표", "IchimokuCloud@tv-basicstudies"),
    ("VWAP", "VWAP@tv-basicstudies"),
    ("파라볼릭 SAR", "PSAR@tv-basicstudies"),
    ("거래량", "Volume@tv-basicstudies"),
    ("RSI", "RSI@tv-basicstudies"),
    ("MACD", "MACD@tv-basicstudies"),
    ("스토캐스틱", "Stochastic@tv-basicstudies"),
    ("스토캐스틱 RSI", "StochasticRSI@tv-basicstudies"),
    ("ATR (변동폭)", "ATR@tv-basicstudies"),
    ("CCI", "CCI@tv-basicstudies"),
    ("OBV", "OBV@tv-basicstudies"),
    ("MFI (자금 흐름)", "MF@tv-basicstudies"),
]
INTERVAL = {"1분": "1", "3분": "3", "5분": "5", "15분": "15", "30분": "30", "1시간": "60", "2시간": "120", "3시간": "180",
            "4시간": "240", "일": "D", "주": "W", "월": "M"}
INDEX = {"^GSPC": "SP:SPX", "^IXIC": "NASDAQ:IXIC", "^DJI": "DJ:DJI", "^NDX": "NASDAQ:NDX", "^RUT": "TVC:RUT", "^VIX": "TVC:VIX",
         "^N225": "TVC:NI225", "^HSI": "TVC:HSI", "^KS11": "KRX:KOSPI", "^KQ11": "KRX:KOSDAQ"}


def tv_symbol(ticker: str) -> str:
    t = ticker.upper()
    if t in INDEX:
        return INDEX[t]
    if t.endswith("-USD"):
        return f"BINANCE:{t[:-4]}USDT"
    if t.endswith((".KS", ".KQ")):
        return f"KRX:{t.split('.')[0]}"
    if t.endswith(".T"):
        return f"TSE:{t[:-2]}"
    if t.endswith(".HK"):
        return f"HKEX:{int(t[:-3]) if t[:-3].isdigit() else t[:-3]}"
    if t.endswith(".SS"):
        return f"SSE:{t[:-3]}"
    if t.endswith(".SZ"):
        return f"SZSE:{t[:-3]}"
    return t.replace("-", ".").lstrip("^")


def widget_ok(ticker: str) -> bool:
    """무료 위젯에서 시세가 열리는지 — 한국 거래소(KRX)는 열리지 않는다."""
    return not tv_symbol(ticker).startswith("KRX:")


def site_url(ticker: str) -> str:
    return f"https://www.tradingview.com/chart/?symbol={tv_symbol(ticker)}"


def html(ticker: str, tf: str = "일", studies: list[str] | None = None, height: int = 820) -> str:
    cfg = {"container_id": "tv", "autosize": True, "symbol": tv_symbol(ticker), "interval": INTERVAL.get(tf, "D"),
           "timezone": "Asia/Seoul", "theme": "dark", "style": "1", "locale": "kr", "toolbar_bg": "#0e1117",
           "enable_publishing": False, "hide_side_toolbar": False, "allow_symbol_change": True, "withdateranges": True,
           "details": True, "hotlist": True, "calendar": False, "save_image": True, "studies": studies or []}
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>html,body{{margin:0;height:100%;background:#0e1117}}#wrap{{position:relative;height:{height}px}}#tv{{height:100%}}
#fs{{position:absolute;right:8px;bottom:8px;z-index:5;background:#1E2A4A;color:#fff;border:1px solid #2962FF;border-radius:8px;
padding:6px 10px;font:700 12px sans-serif;cursor:pointer;opacity:.9}}
#wrap:fullscreen{{height:100vh}}</style></head><body>
<div id="wrap"><div id="tv"></div><button id="fs" title="화면을 꽉 채워서 보기">⛶ 화면 꽉 채우기</button></div>
<script src="https://s3.tradingview.com/tv.js"></script>
<script>
new TradingView.widget({json.dumps(cfg)});
const w = document.getElementById('wrap'), b = document.getElementById('fs');
if (!document.fullscreenEnabled) b.style.display = 'none';
b.onclick = () => document.fullscreenElement ? document.exitFullscreen() : w.requestFullscreen().catch(() => b.style.display = 'none');
document.addEventListener('fullscreenchange', () => b.textContent = document.fullscreenElement ? '✕ 원래 크기' : '⛶ 화면 꽉 채우기');
</script></body></html>"""

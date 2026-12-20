"""종목 검색 (자동완성): 네이버(한글명·한국·미국) + 야후(전 세계 주식/ETF/지수/선물) + 주요 코인."""
from __future__ import annotations

import re
from urllib.parse import quote

from . import data as D

COINS = {
    "BTC": "Bitcoin 비트코인", "ETH": "Ethereum 이더리움", "SOL": "Solana 솔라나", "XRP": "XRP 리플", "BNB": "BNB 바이낸스코인",
    "DOGE": "Dogecoin 도지코인", "ADA": "Cardano 에이다", "AVAX": "Avalanche 아발란체", "LINK": "Chainlink 체인링크",
    "DOT": "Polkadot 폴카닷", "TRX": "TRON 트론", "LTC": "Litecoin 라이트코인",
    "BCH": "Bitcoin Cash 비트코인캐시", "NEAR": "NEAR Protocol 니어", "SHIB": "Shiba Inu 시바이누",
    "HBAR": "Hedera 헤데라", "XLM": "Stellar 스텔라루멘", "ATOM": "Cosmos 코스모스", "ETC": "Ethereum Classic 이더리움클래식",
    "UNI": "Uniswap 유니스왑", "AAVE": "Aave 에이브",
}

TYPE_KO = {"EQUITY": "주식", "ETF": "ETF", "INDEX": "지수", "FUTURE": "선물", "CURRENCY": "환율", "CRYPTOCURRENCY": "코인",
           "MUTUALFUND": "펀드"}
_NAVER_EX = {"NASDAQ": "NASDAQ", "NYSE": "NYSE", "AMEX": "AMEX", "KOSPI": "KOSPI", "KOSDAQ": "KOSDAQ", "KONEX": "KONEX"}


def _naver(q: str) -> list[dict]:
    r = D._get(f"https://ac.stock.naver.com/ac?q={quote(q)}&target=stock,index", timeout=6)
    out = []
    try:
        items = r.json().get("items", []) if r is not None else []
    except Exception:
        items = []
    for it in items:
        nat, code, tc = it.get("nationCode"), it.get("code", ""), it.get("typeCode", "")
        if nat == "KOR" and it.get("category") == "stock":
            sym = f"{code}.{'KQ' if tc == 'KOSDAQ' else 'KS'}"
            out.append({"symbol": sym, "name": it.get("name"), "type": "주식/ETF", "exchange": _NAVER_EX.get(tc, tc), "flag": "🇰🇷"})
        elif nat == "USA" and it.get("category") == "stock":
            out.append({"symbol": code.replace(".", "-"), "name": it.get("name"), "type": "주식/ETF", "exchange": _NAVER_EX.get(tc, tc), "flag": "🇺🇸"})
        elif nat in _ASIA_NAT and it.get("category") == "stock":
            sym = (it.get("reutersCode") or "").upper()
            if sym.endswith((".T", ".SS", ".SZ", ".HK")) and not sym.split(".")[0].startswith("8") or sym.endswith((".T", ".SS", ".SZ")):
                out.append({"symbol": sym, "name": it.get("name"), "type": "주식/ETF", "exchange": _ASIA_NAT[nat][1], "flag": _ASIA_NAT[nat][0]})
    return out


_ASIA_NAT = {"JPN": ("JP", "도쿄"), "CHN": ("CN", "상해·심천"), "HKG": ("HK", "홍콩")}


def _yahoo(q: str) -> list[dict]:
    r = D._get(f"https://query2.finance.yahoo.com/v1/finance/search?q={quote(q)}&quotesCount=12&newsCount=0&listsCount=0", timeout=6)
    out = []
    try:
        quotes = r.json().get("quotes", []) if r is not None else []
    except Exception:
        quotes = []
    for x in quotes:
        sym = x.get("symbol")
        if not sym or x.get("quoteType") == "OPTION":
            continue
        ex = x.get("exchDisp") or x.get("exchange", "")
        m = D.market_of(sym)
        flag = {"kr": "🇰🇷", "jp": "JP", "cn": "CN", "hk": "HK", "crypto": "₿"}.get(m) or ("🇺🇸" if "." not in sym else "🌐")
        if x.get("quoteType") == "CRYPTOCURRENCY":
            flag = "₿"
        out.append({"symbol": sym, "name": x.get("longname") or x.get("shortname") or sym,
                    "type": TYPE_KO.get(x.get("quoteType", ""), x.get("typeDisp", "")), "exchange": ex, "flag": flag})
    return out


def _coins(q: str) -> list[dict]:
    ql = q.lower().replace("-usd", "")
    return [{"symbol": f"{c}-USD", "name": n, "type": "코인", "exchange": "CRYPTO", "flag": "₿"}
            for c, n in COINS.items() if ql and (c.lower().startswith(ql) or ql in n.lower())]


_QUOTES = ("USDT", "USDC", "BUSD", "FDUSD", "USD", "KRW", "PERP")


def coin_base(q: str) -> str | None:
    """BTCUSDT · BTC/USDT · BTC-USDT · KRW-BTC · BTCUSDT.P · BTC-PERP → 'BTC' (코인이면)."""
    s = re.sub(r"[\s/_\-:]", "", q.upper()).replace(".P", "")
    for pre in ("BINANCE", "UPBIT", "BYBIT", "COINBASE", "BITHUMB"):
        if s.startswith(pre):
            s = s[len(pre):]
    if s.startswith("KRW") and len(s) > 3:
        s = s[3:]
    for suf in _QUOTES:
        if s.endswith(suf) and len(s) > len(suf):
            s = s[: -len(suf)]
            break
    return s if s in COINS else None


# 트레이딩뷰식 표기 → 야후 티커 (BTCUSD · NASDAQ:AAPL · KRX:005930 · EURUSD · XAUUSD · SPX · ES1! …)
TV_ALIAS = {"SPX": "^GSPC", "SPX500": "^GSPC", "SP500": "^GSPC", "US500": "^GSPC", "NDX": "^NDX", "NAS100": "^NDX", "US100": "^NDX", "IXIC": "^IXIC",
            "DJI": "^DJI", "US30": "^DJI", "RUT": "^RUT", "US2000": "^RUT", "VIX": "^VIX", "DXY": "DX-Y.NYB", "US10Y": "^TNX", "US30Y": "^TYX",
            "US05Y": "^FVX", "US02Y": "2YY=F", "US03M": "^IRX", "USOIL": "CL=F", "WTI": "CL=F", "UKOIL": "BZ=F", "BRENT": "BZ=F", "XAUUSD": "GC=F",
            "GOLD": "GC=F", "XAGUSD": "SI=F", "SILVER": "SI=F", "COPPER": "HG=F", "NATGAS": "NG=F", "NI225": "^N225", "NIKKEI": "^N225",
            "JP225": "^N225", "KOSPI": "^KS11", "KOSDAQ": "^KQ11", "KOSPI200": "^KS200", "HSI": "^HSI", "HK50": "^HSI", "SHCOMP": "000001.SS",
            "000001": "000001.SS", "DAX": "^GDAXI", "DE40": "^GDAXI", "UK100": "^FTSE", "FTSE": "^FTSE", "CAC40": "^FCHI", "FR40": "^FCHI",
            "USDKRW": "KRW=X", "TOTAL": "BTC-USD"}
_TV_FUT = {"ES": "ES=F", "NQ": "NQ=F", "YM": "YM=F", "RTY": "RTY=F", "GC": "GC=F", "SI": "SI=F", "CL": "CL=F", "NG": "NG=F", "HG": "HG=F",
           "ZB": "ZB=F", "ZN": "ZN=F", "BTC": "BTC=F", "ETH": "ETH=F", "6E": "6E=F", "6J": "6J=F"}
_TV_EX = {"KRX": ".KS", "KOSDAQ": ".KQ", "TSE": ".T", "HKEX": ".HK", "SSE": ".SS", "SZSE": ".SZ", "TSX": ".TO", "LSE": ".L", "XETR": ".DE",
          "ASX": ".AX", "NSE": ".NS", "TWSE": ".TW", "EURONEXT": ".PA", "SIX": ".SW"}
_FX = {"USD", "EUR", "JPY", "GBP", "AUD", "CAD", "CHF", "NZD", "CNY", "CNH", "HKD", "KRW", "SGD", "SEK", "NOK", "MXN", "TRY", "INR", "ZAR"}
_COIN_Q = ("USDT", "USDC", "BUSD", "FDUSD", "USD", "KRW", "PERP", "BTC")


def tv_symbol(q: str) -> str | None:
    """트레이딩뷰에서 쓰는 표기를 이 앱(야후) 티커로. 바꿀 게 없으면 None."""
    raw = q.strip().upper().replace(" ", "")
    if not raw or re.search(r"[가-힣]", raw):
        return None
    ex, sym = (raw.split(":", 1) if ":" in raw else ("", raw))
    sym = sym.replace(".P", "") if sym.endswith(".P") else sym
    if sym in TV_ALIAS:
        return TV_ALIAS[sym]
    m = re.fullmatch(r"([A-Z0-9]{1,4})[12]!", sym)          # ES1! · GC1! (연속 선물)
    if m and m.group(1) in _TV_FUT:
        return _TV_FUT[m.group(1)]
    if ex in _TV_EX:
        code = sym
        if ex == "KRX" and re.fullmatch(r"\d{6}", code):
            from . import korea as K
            return K.resolve(code)
        if ex == "HKEX" and code.isdigit():
            code = code.zfill(4)
        return code + _TV_EX[ex]
    if len(sym) == 6 and sym[:3] in _FX and sym[3:] in _FX:   # EURUSD → EURUSD=X · USDKRW → KRW=X
        return f"{sym[3:]}=X" if sym[:3] == "USD" else f"{sym}=X"
    b = coin_base(raw)
    if b:
        return f"{b}-USD"
    if ex in ("BINANCE", "UPBIT", "BYBIT", "COINBASE", "BITHUMB", "OKX", "KRAKEN", "BITGET", "CRYPTO") or re.search(r"[-/]?(USDT|USDC|PERP)$", sym):
        s2 = re.sub(r"[-/_]", "", sym)
        if s2.startswith("KRW") and len(s2) > 3:
            s2 = s2[3:]
        for suf in _COIN_Q:
            if s2.endswith(suf) and len(s2) > len(suf):
                return f"{s2[:-len(suf)]}-USD"
    if ex in ("NASDAQ", "NYSE", "AMEX", "NYSEARCA", "BATS", "CBOE", "OTC", "ARCA"):
        return sym.replace(".", "-")
    if ex and sym:
        return sym
    return None


@D.ttl_cache(600)
def search(q: str, limit: int = 15) -> list[dict]:
    q = q.strip()
    if not q:
        return []
    tv = tv_symbol(q)
    if tv and tv.upper() != q.upper():   # 트레이딩뷰 표기 → 바꾼 티커로 검색, 그 티커를 맨 위에
        res = search(tv, limit)
        if not any(x["symbol"].upper() == tv.upper() for x in res):
            m = D.market_of(tv)
            res = [{"symbol": tv, "name": f"{q.upper()} (트레이딩뷰 표기)", "type": "코인" if m == "crypto" else "티커", "exchange": "-",
                    "flag": {"kr": "🇰🇷", "crypto": "₿"}.get(m, "🌐")}] + res
        else:
            res = sorted(res, key=lambda x: x["symbol"].upper() != tv.upper())
        return res[:limit]
    base = coin_base(q)
    if base:  # 거래소식 코인 표기는 코인 결과를 맨 위에
        res = _coins(base) + [x for x in _yahoo(base) if x["type"] == "코인"]
        seen, out = set(), []
        for x in res:
            if x["symbol"].upper() not in seen:
                seen.add(x["symbol"].upper())
                out.append(x)
        return out[:limit]
    res = _coins(q)
    if re.search(r"[가-힣]", q) or re.fullmatch(r"\d{3,6}", q):
        res += _naver(q) + _yahoo(q)
    else:
        res += _yahoo(q) + _naver(q)
    seen, out = set(), []
    for x in res:
        key = x["symbol"].upper()
        if key in seen:
            continue
        seen.add(key)
        out.append(x)
    exact = [x for x in out if x["symbol"].split(".")[0].split("-")[0].upper() == q.upper()]
    rest = [x for x in out if x not in exact]
    out = (exact + rest)[:limit]
    if not out and re.fullmatch(r"[A-Za-z0-9.\-^=]{1,15}", q):  # 검색 결과가 없어도 입력값 그대로 시도할 수 있게
        out = [{"symbol": q.upper(), "name": "입력한 티커 그대로 분석", "type": "직접 입력", "exchange": "-", "flag": "🌐"}]
    return out


_REGION = {"🇰🇷": "한국", "🇺🇸": "미국", "₿": "코인", "🌐": "해외", "JP": "일본", "CN": "중국", "HK": "홍콩"}


def label(x: dict) -> str:
    return f"{x['symbol']}    {x['name']}    ─  {x['type']} · {x['exchange']} · {_REGION.get(x['flag'], '')}"


# ---------------------------------------------------------------------------
# 즉시 검색용 색인 (static/search_index.json)
#   검색창은 이 파일을 브라우저에서 바로 찾아 결과를 즉시 보여 주고, 서버 검색(네이버+야후) 결과가 오면 바꿔 끼운다.
#   → 분석 화면이 계산 중이어도 검색 목록이 바로 뜬다. 다시 만들기: python -m bottomfinder.search
# ---------------------------------------------------------------------------

INDEX_FILE = __import__("pathlib").Path(__file__).resolve().parent.parent / "static" / "search_index.json"

_ETFS = {
    "SPY": "SPDR S&P 500 ETF", "VOO": "Vanguard S&P 500 ETF", "IVV": "iShares Core S&P 500 ETF", "QQQ": "Invesco QQQ (나스닥100)",
    "QQQM": "Invesco NASDAQ 100 ETF", "DIA": "SPDR Dow Jones ETF", "IWM": "iShares Russell 2000 ETF", "VTI": "Vanguard Total Stock Market ETF",
    "SMH": "VanEck Semiconductor ETF (반도체)", "SOXX": "iShares Semiconductor ETF (반도체)", "SOXL": "Direxion Semiconductor Bull 3X",
    "SOXS": "Direxion Semiconductor Bear 3X", "TQQQ": "ProShares UltraPro QQQ (3배)", "SQQQ": "ProShares UltraPro Short QQQ (-3배)",
    "UPRO": "ProShares UltraPro S&P500 (3배)", "SPXL": "Direxion S&P 500 Bull 3X", "SCHD": "Schwab US Dividend Equity ETF (배당)",
    "JEPI": "JPMorgan Equity Premium Income ETF", "JEPQ": "JPMorgan Nasdaq Equity Premium Income ETF", "ARKK": "ARK Innovation ETF",
    "XLK": "Technology Select Sector SPDR", "XLF": "Financial Select Sector SPDR", "XLE": "Energy Select Sector SPDR",
    "XLV": "Health Care Select Sector SPDR", "XLY": "Consumer Discretionary SPDR", "XLP": "Consumer Staples SPDR", "XLI": "Industrial SPDR",
    "XLU": "Utilities SPDR", "XLB": "Materials SPDR", "XLRE": "Real Estate SPDR", "XLC": "Communication Services SPDR",
    "GLD": "SPDR Gold Shares (금)", "IAU": "iShares Gold Trust (금)", "SLV": "iShares Silver Trust (은)", "USO": "United States Oil Fund (원유)",
    "TLT": "iShares 20+ Year Treasury Bond (미국 장기채)", "IEF": "iShares 7-10 Year Treasury Bond", "SHY": "iShares 1-3 Year Treasury Bond",
    "TMF": "Direxion 20+ Yr Treasury Bull 3X", "HYG": "iShares High Yield Corporate Bond", "LQD": "iShares Investment Grade Corporate Bond",
    "EEM": "iShares MSCI Emerging Markets", "EWY": "iShares MSCI South Korea (한국)", "EWJ": "iShares MSCI Japan (일본)",
    "FXI": "iShares China Large-Cap (중국)", "KWEB": "KraneShares China Internet", "VNQ": "Vanguard Real Estate ETF (리츠)",
    "IBIT": "iShares Bitcoin Trust (비트코인 ETF)", "FBTC": "Fidelity Wise Origin Bitcoin", "ETHA": "iShares Ethereum Trust",
    "BITO": "ProShares Bitcoin Strategy", "TSLL": "Direxion Daily TSLA Bull 2X", "NVDL": "GraniteShares 2x Long NVDA", "CONL": "GraniteShares 2x Long COIN",
    "MSTU": "T-Rex 2X Long MSTR", "VIXY": "ProShares VIX Short-Term Futures", "UVXY": "ProShares Ultra VIX Short-Term",
    "XBI": "SPDR S&P Biotech", "IBB": "iShares Biotechnology", "ITA": "iShares US Aerospace & Defense", "URA": "Global X Uranium ETF (우라늄)",
    "TAN": "Invesco Solar ETF", "LIT": "Global X Lithium & Battery Tech", "BOTZ": "Global X Robotics & AI", "AIQ": "Global X AI & Technology",
    "IGV": "iShares Expanded Tech-Software", "SKYY": "First Trust Cloud Computing", "HACK": "ETFMG Prime Cyber Security", "VGT": "Vanguard Information Technology",
    "VUG": "Vanguard Growth ETF", "VTV": "Vanguard Value ETF", "VYM": "Vanguard High Dividend Yield", "DGRO": "iShares Core Dividend Growth",
}
_INDICES = [("^KS11", "코스피 KOSPI"), ("^KQ11", "코스닥 KOSDAQ"), ("^GSPC", "S&P 500 지수"), ("^IXIC", "나스닥 종합 NASDAQ"),
            ("^NDX", "나스닥100 NASDAQ 100"), ("^DJI", "다우존스 Dow Jones"), ("^RUT", "러셀2000 Russell 2000"), ("^VIX", "VIX 변동성 지수"),
            ("^N225", "닛케이225 Nikkei"), ("^HSI", "항셍 Hang Seng"), ("000001.SS", "상해종합 Shanghai Composite"),
            ("ES=F", "S&P500 선물"), ("NQ=F", "나스닥100 선물"), ("GC=F", "금 선물 Gold"), ("CL=F", "WTI 원유 선물"), ("KRW=X", "원/달러 환율 USD/KRW"),
            ("^TNX", "미국 10년물 금리"), ("DX-Y.NYB", "달러인덱스 DXY")]


def build_index(us_ko: int = 300) -> int:
    """색인 파일을 만든다. 행 = [티커, 이름, 다른 이름(한글 등), 종류, 거래소, 지역]. 중요(시총) 순."""
    import json
    from concurrent.futures import ThreadPoolExecutor

    from . import marketcap as MC
    rows: list[list] = []
    seen: set[str] = set()

    def add(sym, name, alt, typ, ex, region):
        if sym and sym.upper() not in seen:
            seen.add(sym.upper())
            rows.append([sym, name or sym, alt or "", typ, ex, region])

    # 한국: 시가총액 순 KOSPI 600 · KOSDAQ 400 (ETF 포함, 한글명)
    kr = []
    for mk, pages in (("KOSPI", 6), ("KOSDAQ", 4)):
        for p in range(1, pages + 1):
            r = D._get(f"https://m.stock.naver.com/api/stocks/marketValue/{mk}?page={p}&pageSize=100", timeout=15)
            try:
                for s in r.json().get("stocks", []):
                    mv = float(str(s.get("marketValue") or 0).replace(",", "") or 0)
                    kr.append((mv, s["itemCode"], s.get("stockName"), mk, s.get("stockEndType") != "stock"))
            except Exception:
                pass
    # 미국: 시총 상위 500 (+ 상위 us_ko 개는 네이버 한글명)
    try:
        us = MC.us_top500_by_sector().to_dict("records")
    except Exception:
        us = []

    def ko_name(t):
        try:
            for it in _naver(t):
                if it["symbol"].upper() == t.upper() and it["flag"] == "🇺🇸":
                    return it["name"]
        except Exception:
            pass
        return ""
    with ThreadPoolExecutor(max_workers=8) as ex:
        kos = list(ex.map(ko_name, [u["ticker"] for u in us[:us_ko]]))
    kos += [""] * (len(us) - len(kos))

    for c, n in list(COINS.items())[:6]:
        add(f"{c}-USD", n.split(" ")[0], n.split(" ", 1)[-1], "코인", "CRYPTO", "코인")
    for (u, ko), (mv, code, nm, mk, etf) in zip(zip(us[:40], kos[:40]), sorted(kr, reverse=True)[:40]):
        add(u["ticker"], u["name"], ko, "주식", "US", "미국")
        add(f"{code}.{'KQ' if mk == 'KOSDAQ' else 'KS'}", nm, code, "ETF" if etf else "주식", mk, "한국")
    for t, n in list(_ETFS.items())[:20]:
        add(t, n, "", "ETF", "US", "미국")
    for u, ko in zip(us, kos):
        add(u["ticker"], u["name"], ko, "주식", "US", "미국")
    for mv, code, nm, mk, etf in sorted(kr, reverse=True):
        add(f"{code}.{'KQ' if mk == 'KOSDAQ' else 'KS'}", nm, code, "ETF" if etf else "주식", mk, "한국")
    for t, n in _ETFS.items():
        add(t, n, "", "ETF", "US", "미국")
    for c, n in COINS.items():
        add(f"{c}-USD", n.split(" ")[0], n.split(" ", 1)[-1], "코인", "CRYPTO", "코인")
    for t, n in _INDICES:
        add(t, n, "", "지수", "-", "지수")
    root = INDEX_FILE.parent.parent
    for mk, reg in (("jp", "일본"), ("cn", "중국"), ("hk", "홍콩")):
        try:
            snap = json.loads((root / "data" / f"mcap_snapshot_{mk}.json").read_text(encoding="utf-8"))
            for x in snap.get("rows", []):
                add(x["ticker"], x.get("name"), "", "주식", x.get("exchange", ""), reg)
        except Exception:
            pass
    INDEX_FILE.write_text(json.dumps({"v": 1, "rows": rows}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(rows)


if __name__ == "__main__":
    print("색인", build_index(), "개 →", INDEX_FILE)


# ---------------------------------------------------------------------------
# 트레이딩뷰 표기 → 이 앱 티커 (브라우저용) — 검색창(종목 분석 · 차트 검색)이 같은 표를 쓴다
#   GOLD → GC=F · BTCUSDT → BTC-USD · SPX → ^GSPC · USDKRW → KRW=X · BINANCE:ETHUSDT → ETH-USD ...
#   고른 표기는 브라우저에 기억(bf_tvname)해 차트 왼쪽 위에 그대로(GOLD · BTCUSDT) 보여 준다. 무료 야후 시세만 쓴다.
# ---------------------------------------------------------------------------
_TV_NAME = {"GC=F": "금 선물 (Gold)", "SI=F": "은 선물 (Silver)", "CL=F": "WTI 원유 선물", "BZ=F": "브렌트유 선물", "HG=F": "구리 선물",
            "NG=F": "천연가스 선물", "^GSPC": "S&P 500 지수", "^NDX": "나스닥100 지수", "^IXIC": "나스닥 종합 지수", "^DJI": "다우존스 지수",
            "^RUT": "러셀2000 지수", "^VIX": "VIX 변동성 지수", "DX-Y.NYB": "달러인덱스", "^TNX": "미국 10년물 금리", "^TYX": "미국 30년물 금리",
            "^FVX": "미국 5년물 금리", "^IRX": "미국 3개월 금리", "2YY=F": "미국 2년물 금리", "^N225": "닛케이225 지수", "^KS11": "코스피 지수",
            "^KQ11": "코스닥 지수", "^KS200": "코스피200 지수", "^HSI": "항셍 지수", "000001.SS": "상해종합 지수", "^GDAXI": "독일 DAX 지수",
            "^FTSE": "영국 FTSE100 지수", "^FCHI": "프랑스 CAC40 지수", "ES=F": "S&P500 선물", "NQ=F": "나스닥100 선물", "YM=F": "다우 선물",
            "RTY=F": "러셀2000 선물", "ZB=F": "미국 30년 국채 선물", "ZN=F": "미국 10년 국채 선물", "BTC=F": "비트코인 선물 (CME)", "ETH=F": "이더리움 선물 (CME)",
            "6E=F": "유로 선물", "6J=F": "엔 선물", "KRW=X": "USD/KRW 원달러 환율"}
# 차트 왼쪽 위 기본 표기 (직접 친 표기가 없을 때) — 야후 티커 → 트레이딩뷰식
_TV_SHOW = {"GC=F": "GOLD", "SI=F": "SILVER", "CL=F": "USOIL", "BZ=F": "UKOIL", "HG=F": "COPPER", "NG=F": "NATGAS", "^GSPC": "SPX", "^NDX": "NDX",
            "^IXIC": "IXIC", "^DJI": "DJI", "^RUT": "RUT", "^VIX": "VIX", "DX-Y.NYB": "DXY", "^TNX": "US10Y", "^TYX": "US30Y", "^FVX": "US05Y",
            "^IRX": "US03M", "2YY=F": "US02Y", "^N225": "NI225", "^KS11": "KOSPI", "^KQ11": "KOSDAQ", "^KS200": "KOSPI200", "^HSI": "HSI",
            "000001.SS": "SHCOMP", "^GDAXI": "DAX", "^FTSE": "UK100", "^FCHI": "CAC40", "KRW=X": "USDKRW", "JPY=X": "USDJPY", "CNY=X": "USDCNY",
            "ES=F": "ES1!", "NQ=F": "NQ1!", "YM=F": "YM1!", "RTY=F": "RTY1!"}


def tv_js() -> str:
    """브라우저 검색창용 tvMap(q) → {s: 야후 티커, tv: 보여 줄 표기, n: 이름} | null · tvShow(sym) → 차트 왼쪽 위 표기."""
    import json
    al = {k: v for k, v in TV_ALIAS.items() if k != "TOTAL"}
    tbl = {"al": al, "fut": _TV_FUT, "ex": _TV_EX, "fx": sorted(_FX), "coins": {c: n for c, n in COINS.items()}, "nm": _TV_NAME, "show": _TV_SHOW}
    return ("const TVT = " + json.dumps(tbl, ensure_ascii=False, separators=(",", ":")) + ";\n" + r"""
function tvMap(q0) {
  let raw = String(q0 || '').trim().toUpperCase().replace(/\s+/g, '');
  if (!raw || /[가-힣ㄱ-ㅎ]/.test(raw) || raw.length < 2) return null;
  let ex = '', s = raw; if (raw.includes(':')) { [ex, s] = [raw.slice(0, raw.indexOf(':')), raw.slice(raw.indexOf(':') + 1)]; }
  if (!s) return null;
  s = s.replace(/\.P$/, ''); const tv = s;
  const R = (sym, n) => ({s: sym, tv, n: n || TVT.nm[sym] || ''});
  if (TVT.al[s]) return R(TVT.al[s]);
  let m = s.match(/^([A-Z0-9]{1,4})[12]!$/); if (m && TVT.fut[m[1]]) return R(TVT.fut[m[1]]);
  if (ex && TVT.ex[ex]) { let c = s; if (ex === 'KRX' || ex === 'KOSDAQ') return /^\d{6}$/.test(c) ? {s: c, tv: c, n: '', code: true} : null;   // 코드 → 색인에서 .KS/.KQ 찾기
    if (ex === 'HKEX' && /^\d+$/.test(c)) c = c.padStart(4, '0'); return R(c + TVT.ex[ex]); }
  const FX = new Set(TVT.fx);
  if (s.length === 6 && FX.has(s.slice(0, 3)) && FX.has(s.slice(3))) { const a = s.slice(0, 3), b = s.slice(3);
    return R(a === 'USD' ? b + '=X' : s + '=X', a + '/' + b + ' 환율'); }
  let t = s.replace(/[-\/_]/g, ''); if (t.startsWith('KRW') && t.length > 3) t = t.slice(3);
  const cx = ['BINANCE', 'UPBIT', 'BYBIT', 'COINBASE', 'BITHUMB', 'OKX', 'KRAKEN', 'BITGET', 'CRYPTO', 'MEXC', 'GATEIO', 'KUCOIN'].includes(ex);
  for (const q of ['USDT', 'USDC', 'BUSD', 'FDUSD', 'PERP', 'USD', 'KRW']) {
    if (t.endsWith(q) && t.length > q.length) { const b = t.slice(0, -q.length);
      if (TVT.coins[b] || cx || ['USDT', 'USDC', 'BUSD', 'FDUSD', 'PERP'].includes(q)) return R(b + '-USD', (TVT.coins[b] || b) + ' · 코인'); } }
  if (cx && TVT.coins[t]) return R(t + '-USD', TVT.coins[t] + ' · 코인');
  if (ex && ['NASDAQ', 'NYSE', 'AMEX', 'NYSEARCA', 'BATS', 'CBOE', 'OTC', 'ARCA'].includes(ex)) return {s: s.replace('.', '-'), tv: s, n: ''};
  return null;
}
function tvRemember(sym, tv) { try { if (!sym) return; const k = 'bf_tvname', o = JSON.parse(localStorage.getItem(k) || '{}');   // tv 없음 = 기본 표기로
  if (!tv || tv.toUpperCase() === String(sym).toUpperCase()) delete o[sym]; else o[sym] = tv.toUpperCase(); localStorage.setItem(k, JSON.stringify(o)); } catch (e) {} }
function tvShow(sym) { try { const o = JSON.parse(localStorage.getItem('bf_tvname') || '{}'); if (o[sym]) return o[sym]; } catch (e) {}
  if (TVT.show[sym]) return TVT.show[sym];
  let m = String(sym).match(/^([A-Z]{6})=X$/); if (m) return m[1];
  return String(sym).replace(/\.(KS|KQ)$/, '').replace(/^\^/, '').replace(/-(USD|USDT|KRW)$/, ''); }
""")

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


@D.ttl_cache(600)
def search(q: str, limit: int = 15) -> list[dict]:
    q = q.strip()
    if not q:
        return []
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

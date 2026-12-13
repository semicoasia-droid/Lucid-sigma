"""Claude 로 종목 AI 분석 리포트 생성.

- 모델: Claude Opus 5.5 (스트리밍, 적응형 사고)
- 서버측 거절 대체(fallbacks="default") 사용: 안전 분류기가 요청을 거절하면 API 가 대체 모델로 자동 재시도
- 프로그램이 계산한 수치(점수·밸류·심리·수급·온체인·매매 플랜·백테스트·뉴스)만 근거로 쓰도록 지시
- API 키: 환경변수 ANTHROPIC_API_KEY → ~/.bottomfinder/anthropic_key 파일(대시보드에서 저장) 순으로 찾음
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

MODEL = "claude-opus-5-5"
EFFORT = "high"
KEY_FILE = Path.home() / ".bottomfinder" / "anthropic_key"     # OneDrive 밖 (동기화되지 않음)
REPORT_DIR = Path(__file__).resolve().parent.parent / "ai_reports"

SYSTEM = """당신은 한국어로 쓰는 주식·암호화폐 리서치 애널리스트입니다.
사용자가 쓰는 'Lucid-sigma' 프로그램이 계산한 데이터(JSON)를 받아, 그 종목의 현재 위치를 해석하는 리포트를 씁니다.

원칙
- 제공된 데이터만 근거로 씁니다. 데이터에 없는 수치·사건·전망을 지어내지 않습니다. 모르는 것은 "데이터에 없음"이라고 씁니다.
- 점수는 이 프로그램의 규칙 기반 지표일 뿐 확률이 아닙니다. 과장하지 말고, 신호끼리 충돌하면 충돌한다고 분명히 씁니다.
- 백테스트·신호 통계가 기준선(아무 날이나 샀을 때)보다 나은지 아닌지를 정직하게 평가합니다.
- 뉴스 제목은 참고만 하고, 제목만으로 단정하지 않습니다.
- 특정인에게 맞춘 투자 권유가 아니라 데이터 해석입니다. 마지막에 한 줄로 그 점을 밝힙니다.

형식 (마크다운, 한국어, 전체 1200~1800자 정도로 간결하게) — 월가 리서치 팀처럼 역할을 나눠 씁니다
## 한 줄 결론
## 분석팀 — 기술 · 실적/밸류(코인은 사이클·온체인) · 심리/뉴스 · 수급 (각 1~2줄, 👍/👎/➖ 의견)
## 강세 연구원 vs 약세 연구원 — 서로의 근거를 반박하는 짧은 토론 (각 2~3개 근거, 데이터 수치 인용)
## 트레이더 — 분할 매수가 · 손절 · 목표가 (제공된 매매 플랜 수치를 사용, 조건부로)
## 리스크 관리 — 칼날·레짐·과열·데이터 공백을 보고 비중(평소대로/2/3/절반 이하/쉬기)을 정함
## 포트폴리오 매니저 최종 결정 — 매수/분할 매수/관망/일부 매도 중 하나와 그 이유 한 줄
## 체크리스트 — 다음에 확인할 것 3개
"""


def get_key() -> str | None:
    k = os.getenv("ANTHROPIC_API_KEY")
    if k:
        return k
    try:
        k = KEY_FILE.read_text(encoding="utf-8").strip()
        return k or None
    except Exception:
        return None


def save_key(key: str):
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    KEY_FILE.write_text(key.strip(), encoding="utf-8")


def delete_key():
    try:
        KEY_FILE.unlink()
    except Exception:
        pass


def client(api_key: str | None = None):
    import anthropic   # 무거운 라이브러리라 AI 리포트를 실제로 만들 때만 불러온다 (앱 시작이 8초 빨라짐)
    key = api_key or get_key()
    return anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()


# ---------------------------------------------------------------------------
# 분석 데이터 → 프롬프트용 JSON
# ---------------------------------------------------------------------------

def _num(x, d=4):
    try:
        f = float(x)
        return None if np.isnan(f) or np.isinf(f) else round(f, d)
    except (TypeError, ValueError):
        return None


def build_context(a, news: list[dict] | None = None) -> dict:
    c = a.px["close"]
    ctx = {
        "기준시각": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "종목": {"이름": a.name, "티커": a.ticker, "시장": a.market},
        "가격": {"현재가": _num(a.price), "1일%": _num((c.iloc[-1] / c.iloc[-2] - 1) * 100, 2),
                 "1개월%": _num((c.iloc[-1] / c.iloc[-22] - 1) * 100, 2) if len(c) > 22 else None,
                 "1년%": _num((c.iloc[-1] / c.iloc[-252] - 1) * 100, 2) if len(c) > 252 else None,
                 "52주고점대비%": _num((c.iloc[-1] / c.iloc[-252:].max() - 1) * 100, 2),
                 "52주저점대비%": _num((c.iloc[-1] / c.iloc[-252:].min() - 1) * 100, 2)},
        "종합": {"바닥점수": _num(a.total, 1), "레짐적용전": _num(a.raw_total, 1), "등급": a.label, "고점점수": _num(a.top_total, 1),
                 "가중치": a.weights},
        "매크로레짐": {"상태": a.regime.label, "배수": a.regime.multiplier, "근거": a.regime.reasons} if a.regime else None,
        "추세": a.trend["text"] if a.trend else None,
        "블록": {},
        "알림": a.alerts, "경고": a.warnings,
    }
    for k, b in a.blocks.items():
        ctx["블록"][k] = {"제목": b.title, "점수": _num(b.score, 1), "커버리지": _num(b.coverage, 2), "상한": b.cap,
                         "항목": [{"지표": i.name, "값": i.value, "신호0to1": _num(i.score, 2), "가중치": i.weight}
                                for i in b.items]}
    tech = a.blocks["technical"].extra
    ctx["차트"] = {"RSI": _num(tech.get("rsi"), 1), "주봉RSI": _num(tech.get("htf_rsi"), 1), "Z": _num(tech.get("z"), 2),
                   "최근BOTTOM신호": str(tech.get("last_signal_date").date()) if tech.get("last_signal_date") is not None else None}
    ctx["BOTTOM신호_과거성과"] = a.hits
    if a.plan:
        p = a.plan
        ctx["매매플랜"] = {"판정": p["action"], "분할매수": [{k: (_num(v) if isinstance(v, (int, float, np.floating)) else v)
                                                          for k, v in e.items()} for e in p["entries"]],
                         "손절가": _num(p["stop"]), "손절%": _num(p["stop_pct"], 1),
                         "목표가": [{k: (_num(v) if isinstance(v, (int, float, np.floating)) else v) for k, v in t.items()} for t in p["targets"]]}
    for nm, bt in (("추세보유형", a.bt_trend), ("스윙형", a.bt)):
        if bt:
            ctx.setdefault("백테스트", {})[nm] = {"연수익%": _num(bt["cagr"], 1), "최대낙폭%": _num(bt["mdd"], 1), "거래수": bt["n"],
                                               "승률%": _num(bt["win"], 0), "단순보유_연수익%": _num(bt["bh_cagr"], 1),
                                               "단순보유_최대낙폭%": _num(bt["bh_mdd"], 1)}
    v = a.blocks.get("valuation")
    if v is not None:
        inf = v.extra.get("info") or {}
        ctx["기업정보"] = {k: inf.get(k) for k in ("sector", "industry", "marketCap", "trailingPE", "forwardPE", "priceToBook",
                                                "profitMargins", "revenueGrowth", "earningsGrowth", "returnOnEquity",
                                                "debtToEquity", "dividendYield", "shortPercentOfFloat", "beta") if inf.get(k) is not None}
        if v.extra.get("fair"):
            ctx["적정가"] = {"비관": _num(v.extra.get("fair_bear")), "중앙": _num(v.extra.get("fair")), "낙관": _num(v.extra.get("fair_bull"))}
    if news:
        ctx["최근뉴스제목"] = [{"시각": str(n.get("time") or n.get("datetime") or "")[:16], "제목": n.get("title")} for n in news[:10]
                           if n.get("title")]
    return ctx


def report_path(ticker: str) -> Path:
    return REPORT_DIR / f"{ticker.replace('^', '_')}.json"


def load_report(ticker: str) -> dict | None:
    try:
        return json.loads(report_path(ticker).read_text(encoding="utf-8"))
    except Exception:
        return None


def save_report(ticker: str, text: str, meta: dict):
    REPORT_DIR.mkdir(exist_ok=True)
    report_path(ticker).write_text(json.dumps({"time": datetime.now().isoformat(timespec="seconds"), "text": text, **meta},
                                              ensure_ascii=False), encoding="utf-8")


class AIError(Exception):
    pass


def stream_report(ctx: dict, api_key: str | None = None, meta: dict | None = None):
    """리포트 텍스트를 조각 단위로 yield. 끝나면 meta(dict)에 model/usage/stop_reason 을 채운다."""
    import anthropic
    meta = meta if meta is not None else {}
    cl = client(api_key)
    user = ("다음은 프로그램이 방금 계산한 데이터입니다. 이 데이터로 리포트를 작성하세요.\n\n```json\n"
            + json.dumps(ctx, ensure_ascii=False, default=str) + "\n```")
    try:
        with cl.beta.messages.stream(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM,
            output_config={"effort": EFFORT},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": user}],
        ) as stream:
            for text in stream.text_stream:
                yield text
            final = stream.get_final_message()
        meta.update(model=final.model, stop_reason=final.stop_reason,
                    input_tokens=final.usage.input_tokens, output_tokens=final.usage.output_tokens)
        if final.stop_reason == "refusal":
            raise AIError("AI가 이 요청에 대한 답변을 거절했습니다. 잠시 후 다시 시도해 주세요.")
        if final.stop_reason == "max_tokens":
            yield "\n\n_(리포트가 길이 제한으로 잘렸습니다)_"
    except anthropic.AuthenticationError as e:
        raise AIError("API 키가 올바르지 않습니다. 키를 다시 확인해 주세요.") from e
    except anthropic.PermissionDeniedError as e:
        raise AIError("이 API 키로는 해당 모델을 쓸 권한이 없습니다.") from e
    except anthropic.RateLimitError as e:
        raise AIError("요청 한도를 넘었습니다. 잠시 후 다시 시도해 주세요.") from e
    except anthropic.APIConnectionError as e:
        raise AIError("Anthropic 서버에 연결하지 못했습니다. 인터넷 연결을 확인해 주세요.") from e
    except anthropic.APIStatusError as e:
        raise AIError(f"AI 서버 오류 ({e.status_code}): {getattr(e, 'message', '')}") from e
    except TypeError as e:  # 인증 정보가 전혀 없으면 SDK 가 요청 직전에 TypeError 를 낸다
        if "authentication" in str(e).lower():
            raise AIError("API 키가 설정되지 않았습니다.") from e
        raise
    except anthropic.AnthropicError as e:
        msg = str(e)
        if "auth" in msg.lower() or "api_key" in msg or "credential" in msg.lower():
            raise AIError("API 키가 설정되지 않았습니다.") from e
        raise AIError(f"AI 요청 실패: {msg[:200]}") from e

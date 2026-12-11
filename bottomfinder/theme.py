"""🎨 디자인 기준 — 앱 전체가 같은 색·글자 크기를 쓰게 하는 한곳.

색 규칙 (2026-12-12 통일)
  · 가격이 오름 / 돈을 벌었음  = 빨강 UP      (한국 증권 앱과 같음)
  · 가격이 내림 / 돈을 잃었음  = 파랑 DOWN
  · 정상 · 진행 중 · 켜짐       = 초록 OK     (돈과는 무관한 '상태' 에만)
  · 주의                        = 주황 WARN
  · 위험 · 손절선 · 오류        = 진한 빨강 DANGER
새 화면을 만들 때는 색을 직접 쓰지 말고 여기 이름을 쓸 것.
"""
from __future__ import annotations

# ── 돈·가격 방향 ───────────────────────────────────────────────
UP = "#EF5350"          # 오름 · 수익
DOWN = "#5B9CFF"        # 내림 · 손실
FLAT = "#8C92A6"        # 보합 · 없음
UP_BG = "#2A1416"       # 수익 상자 배경
DOWN_BG = "#0F1A2E"     # 손실 상자 배경
UP_SOFT = "#FF8A80"     # 작은 수익 (목표 1차 등)

# ── 상태 ───────────────────────────────────────────────────────
OK = "#00E676"          # 정상 · 진행 중 · 실시간
OK_BG = "#0F2119"
WARN = "#FFB74D"
DANGER = "#FF1744"
INFO = "#64B5F6"

# ── 바탕 · 글자 ─────────────────────────────────────────────────
BG = "#0E1117"
CARD = "#131722"
CARD2 = "#151A26"
LINE = "#23283A"
TEXT = "#E6E8EE"
TEXT2 = "#AEB4C6"
MUTED = "#7C8296"

# ── 글자 크기 단계 (px) ─────────────────────────────────────────
FS = {"xs": 11, "sm": 12.5, "md": 14, "lg": 16, "xl": 20, "xxl": 26}


def pnl(v) -> str:
    """손익·등락 값 → 색 (양수 빨강 · 음수 파랑 · 0/없음 회색)."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return FLAT
    return UP if v > 0 else DOWN if v < 0 else FLAT


def pnl_bg(v) -> tuple[str, str]:
    """손익 상자의 (글자색, 배경색)."""
    try:
        good = float(v) > 0
    except (TypeError, ValueError):
        return FLAT, CARD
    return (UP, UP_BG) if good else (DOWN, DOWN_BG)


def icon(name: str, color: str | None = None, size: str = "1em") -> str:
    """HTML 안에서 Streamlit 과 같은 아이콘(Material Symbols Rounded)을 쓴다. 예: icon('bolt') → ⚡ 대신 같은 모양의 아이콘."""
    c = f"color:{color};" if color else ""
    return (f"<span aria-hidden='true' style=\"font-family:'Material Symbols Rounded';font-weight:normal;font-style:normal;"
            f"font-size:{size};line-height:1;vertical-align:-0.14em;display:inline-block;-webkit-font-feature-settings:'liga';"
            f"font-feature-settings:'liga';{c}\">{name}</span>")

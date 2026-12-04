"""⚙️ 설정 — 시작 화면 · 실시간 주기 · 텔레그램 · 휴대폰 앱 설치 안내."""
from __future__ import annotations

import streamlit as st

from .. import userstore as US


def render(pages: list[str], labels: dict):
    st.markdown("## ⚙️ 설정")
    st.caption("설정은 내 PC 에서는 이 PC 파일에, 사이트에서는 Supabase(설정한 경우)에 저장됩니다.")
    s = US.get("settings", {}) or {}
    c1, c2 = st.columns(2)
    start = c1.selectbox("시작 화면", pages, index=pages.index(s.get("start_page", pages[0])) if s.get("start_page") in pages else 0,
                         format_func=lambda k: labels.get(k, k).strip())
    px = c2.selectbox("실시간 시세 주기", [5, 10, 30, 60], index=[5, 10, 30, 60].index(s.get("live_px_sec", 10)),
                      format_func=lambda x: f"{x}초마다")
    c3, c4 = st.columns(2)
    calc = c3.selectbox("점수 재계산 주기", [1, 3, 5, 10], index=[1, 3, 5, 10].index(s.get("live_calc_min", 3)), format_func=lambda x: f"{x}분마다")
    color = c4.segmented_control("등락 색", ["한국식", "미국식"], default=s.get("color_rule", "한국식"),
                                 help="한국식 = 상승 빨강 · 하락 파랑 / 미국식 = 상승 초록 · 하락 빨강") or "한국식"
    chat = st.text_input("텔레그램 chat_id", value=s.get("telegram_chat_id", ""), help="알림 센터 → 텔레그램 탭에서 테스트할 수 있습니다")
    if st.button("💾 설정 저장", type="primary"):
        s.update(start_page=start, live_px_sec=px, live_calc_min=calc, color_rule=color, telegram_chat_id=chat.strip())
        US.put("settings", s)
        st.session_state["live_px_sec"], st.session_state["live_calc_min"] = px, calc
        st.toast("저장했습니다 — 등락 색은 새로고침하면 적용됩니다")
    st.divider()
    st.markdown("### 📱 휴대폰 · PC 앱으로 설치")
    st.markdown("""
아래 **앱 설치 페이지**를 열고 오른쪽 아래 **⬇ 앱 설치**를 누르세요. 앱스토어 없이 무료로 설치되고, 홈 화면에 웃는 얼굴 아이콘이 생깁니다.

👉 **https://semicoasia-droid.github.io/Lucid-sigma/**

| 기기 | 방법 |
|---|---|
| **안드로이드 (크롬)** | 위 주소 → **⬇ 앱 설치 → 지금 설치** (또는 ⋮ → 앱 설치) |
| **아이폰 (사파리)** | 위 주소 → 아래 **공유(□↑) → 홈 화면에 추가** |
| **PC (크롬·엣지)** | 위 주소 → 주소창 오른쪽 **설치 아이콘(⊕)** |

안드로이드 APK 파일·플레이스토어 등록 방법은 `모바일앱_만들기.md` 를 보세요.""")
    st.markdown("### ⌨️ 단축키 (PC)")
    st.markdown("`/` 검색창으로 이동 · `W` 지금 종목 관심종목 등록/해제 · `1`~`9` 메뉴 이동 · `?` 단축키 도움말")

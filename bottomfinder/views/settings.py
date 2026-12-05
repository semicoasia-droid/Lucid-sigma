"""⚙️ 설정 — 시작 화면 · 실시간 주기 · 텔레그램 · 휴대폰 앱 설치 안내."""
from __future__ import annotations

import streamlit as st

from .. import userstore as US
from .. import watchlist as W


def render(pages: list[str], labels: dict):
    st.markdown("## ⚙️ 설정")
    st.caption("설정은 내 PC 에서는 이 PC 파일에, 사이트에서는 Supabase(설정한 경우)에 저장됩니다.")
    s = US.get("settings", {}) or {}
    c1, c2 = st.columns(2)
    start = c1.selectbox("시작 화면", pages, index=pages.index(s.get("start_page", pages[0])) if s.get("start_page") in pages else 0,
                         format_func=lambda k: labels.get(k, k).strip())
    px = c2.selectbox("실시간 시세 주기", [5, 10, 30, 60], index=[5, 10, 30, 60].index(s.get("live_px_sec", 10)),
                      format_func=lambda x: f"{x}초마다")
    calc = st.selectbox("점수 재계산 주기", [1, 3, 5, 10], index=[1, 3, 5, 10].index(s.get("live_calc_min", 3)),
                        format_func=lambda x: f"{x}분마다")
    chat = st.text_input("텔레그램 chat_id", value=s.get("telegram_chat_id", ""), help="알림 센터 → 텔레그램 탭에서 테스트할 수 있습니다")
    if st.session_state.pop("_settings_saved", False):
        st.success("✅ 설정을 저장했습니다.")
    if st.button("💾 설정 저장", type="primary"):
        s.pop("color_rule", None)
        s.update(start_page=start, live_px_sec=px, live_calc_min=calc, telegram_chat_id=chat.strip())
        ok = US.put("settings", s)
        # 사이드바의 시세·점수 주기 상자는 이미 화면에 그려져 있어 여기서 바로 바꿀 수 없다 → 다음 화면을 그리기 전에 적용
        st.session_state["_apply_live"] = (px, calc)
        st.session_state["_settings_saved"] = ok
        if not ok:
            st.error("저장에 실패했습니다. 잠시 후 다시 시도해 주세요.")
        else:
            st.rerun()
    st.divider()
    _link_section()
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


def _link_section():
    """기기 연결 코드: 로그인 없이 휴대폰·PC 가 같은 관심종목·알림·단타 감시를 쓰게 한다."""
    import streamlit.components.v1 as components
    st.markdown("### 🔗 기기 연결 (휴대폰 ↔ PC 같은 데이터 쓰기)")
    if W.current_user() == W.LOCAL:
        st.caption("내 PC 프로그램(run.bat)은 이 PC 파일에 저장합니다. 기기 연결은 사이트·앱에서 사용할 수 있어요.")
        return
    code = US.link_code()
    if not code:
        st.info("처음 접속한 기기는 한 번 새로고침된 뒤에 연결 코드가 생깁니다. 잠시 후 다시 열어 주세요.")
    else:
        st.markdown(f"이 기기의 연결 코드: <span style='font-size:26px;font-weight:800;letter-spacing:.18em;color:#FFD54F'>{code}</span>",
                    unsafe_allow_html=True)
        st.caption("다른 휴대폰·PC 의 설정 화면에서 이 코드를 넣으면, 그 기기도 지금 이 기기의 관심종목·알림 규칙·단타 감시를 그대로 씁니다. "
                   "코드는 남에게 알려 주지 마세요 (코드를 아는 사람은 내 목록을 보고 바꿀 수 있어요).")
    with st.form("link_form", clear_on_submit=True, border=False):
        c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
        entered = c1.text_input("다른 기기의 연결 코드 6자리", max_chars=8, placeholder="예: K7P2QM")
        go = c2.form_submit_button("🔗 연결", width="stretch")
    if go:
        uid = US.resolve_code(entered)
        if not uid:
            st.error("코드를 찾지 못했습니다. 다른 기기의 설정 화면에 보이는 6자리를 정확히 넣어 주세요.")
        else:
            st.success("연결했습니다. 화면을 새로 불러옵니다…")
            components.html(f"""<script>
              const id = {uid!r}; const doc = window.parent.document;
              const attrs = '; max-age=63072000; path=/; SameSite=None; Secure';
              doc.cookie = 'ls_uid=' + id + attrs + '; Partitioned';
              if (!doc.cookie.includes('ls_uid=' + id)) doc.cookie = 'ls_uid=' + id + attrs;
              setTimeout(() => window.parent.location.reload(), 600);
            </script>""", height=0)

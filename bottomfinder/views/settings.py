"""⚙️ 설정 — 시작 화면 · 실시간 주기 · 휴대폰 알림 · 휴대폰 앱 설치 안내."""
from __future__ import annotations

import streamlit as st

from .. import alerts as A
from .. import userstore as US
from .. import watchlist as W


def render(pages: list[str], labels: dict):
    st.markdown("## :material/settings: 설정")
    t_al, t_ui, t_dev, t_adv = st.tabs([":material/notifications: 알림", ":material/tune: 화면", ":material/devices: 기기 · 앱",
                                        ":material/build: 고급"])
    with t_al:
        _alerts_section()
    with t_ui:
        _display_section(pages, labels)
    with t_dev:
        _link_section()
        st.divider()
        _install_section()
    with t_adv:
        s = US.get("settings", {}) or {}
        _cost_section(s)
        st.divider()
        _health_section(s)


def _display_section(pages: list[str], labels: dict):
    easy0 = bool(US.setting("easy_mode", False))
    easy = st.toggle("🙂 쉬운 화면 (가족용)", value=easy0,
                     help="꼭 필요한 것만 보여요 — 차트의 지표 추가 · 그리기 도구, 전문가용 시장 화면(매크로 · 스마트머니 · 모멘텀 · 바닥권 종목)을 숨겨요. "
                          "차트 위쪽 '종합' 한 줄이 무엇을 하면 좋을지 알려 줘요. 언제든 다시 끌 수 있어요.")
    if easy != easy0:
        US.set_setting("easy_mode", easy)
        st.rerun()
    s = US.get("settings", {}) or {}
    start = st.selectbox("시작 화면", pages, index=pages.index(s.get("start_page", pages[0])) if s.get("start_page") in pages else 0,
                         format_func=lambda k: labels.get(k, k).strip())
    _ev = [5, 20, 30, 60]
    dt_every = st.selectbox("단타 추천 화면 새로 고침 간격", _ev, index=_ev.index(s.get("dt_every", 5)) if s.get("dt_every", 5) in _ev else 0,
                            format_func=lambda x: f"{x}초마다" + (" (가장 빠름 · 기본)" if x == 5 else " (데이터 아낌)" if x == 60 else ""),
                            help="휴대폰 데이터나 배터리를 아끼고 싶으면 길게 하세요. 단타 화면의 '일시정지'로 잠깐 멈출 수도 있어요.")
    st.caption("시세는 2초마다, 점수는 10초마다 저절로 새로 고쳐집니다.")
    if st.session_state.pop("_settings_saved", False):
        st.success("✅ 설정을 저장했습니다.")
    if st.button(":material/save: 설정 저장", type="primary"):
        s.pop("color_rule", None)
        s.update(start_page=start, dt_every=int(dt_every))
        s.pop("live_px_sec", None); s.pop("live_calc_min", None)
        ok = US.put("settings", s)
        st.session_state["_settings_saved"] = ok
        if not ok:
            st.error("저장에 실패했습니다. 잠시 후 다시 시도해 주세요.")
        else:
            st.rerun()
    st.caption("설정은 이 기기(또는 연결한 기기들)에 저장됩니다.")


def _install_section():
    st.markdown("#### :material/smartphone: 휴대폰 · PC 앱으로 설치")
    st.markdown("""
아래 **앱 설치 페이지**를 열고 오른쪽 아래 **⬇ 앱 설치**를 누르세요. 앱스토어 없이 무료로 설치되고, 홈 화면에 σ 칩 아이콘이 생깁니다.

👉 **https://semicoasia-droid.github.io/Lucid-sigma/**

| 기기 | 방법 |
|---|---|
| **안드로이드 (크롬)** | 위 주소 → **⬇ 앱 설치 → 지금 설치** (또는 ⋮ → 앱 설치) |
| **안드로이드 (삼성 인터넷)** | 위 주소 → 아래 **≡ 메뉴 → 현재 페이지 추가 → 홈 화면** |
| **아이폰·아이패드 (사파리)** | 위 주소 → **공유(□↑) → 홈 화면에 추가** (안내 화면이 자동으로 떠요) |
| **카카오톡에서 받은 링크** | 열리는 안내의 **크롬으로 열기 / 사파리로 열기** 버튼을 누른 뒤 위와 같이 |
| **PC (크롬·엣지)** | 위 주소 → 주소창 오른쪽 **설치 아이콘(⊕)** |

가족에게는 위 주소를 보내 주면 같은 방법으로 설치할 수 있어요.""")
    st.markdown("#### :material/keyboard: 단축키 (PC)")
    st.markdown("`/` 검색창으로 이동 · `W` 지금 종목 관심종목 등록/해제 · `1`~`9` 메뉴 이동 · `?` 단축키 도움말")


def _switch_device(uid: str):
    """이 기기가 쓸 ID 를 바꾼다 (브라우저 localStorage 에 저장되고 바로 그 데이터로 다시 그린다)."""
    st.session_state["_uid_force"] = uid
    st.session_state["_prefs_loaded"] = False
    st.session_state.pop("_link_code", None)
    st.rerun()


def _link_section():
    """기기 연결: 기본은 기기(휴대폰·PC 브라우저·앱)마다 따로 저장. 연결 코드로 연결한 기기끼리만 같은 데이터를 쓴다."""
    import time
    import uuid
    st.markdown("#### :material/link: 기기 연결 (휴대폰 ↔ PC 같은 데이터 쓰기)")
    st.caption("관심종목 · 알림 규칙 · 설정 · 단타 감시 · **차트 설정(켠 지표·패널·매수/매도 선 · 전체보기에서 추가한 지표와 그린 그림)** 은 **기기마다 따로** 저장됩니다. 새로 설치한 앱은 빈 상태로 시작해요. "
               "다른 기기와 같은 목록을 쓰고 싶을 때만 아래에서 연결하세요.")
    if W.current_user() == W.LOCAL:
        st.info("내 PC 프로그램(run.bat)은 이 PC 파일(watchlist.json 등)에 저장합니다. 기기 연결은 사이트·앱에서 사용할 수 있어요.")
        return
    msg = st.session_state.get("_link_msg")   # 기기 ID 를 바꾸면 화면이 두어 번 다시 그려지므로 10초 동안 보여 준다
    if msg and time.time() - msg[1] < 10:
        st.success(msg[0])
    if not US.can_link():
        st.info("이 기기를 알아보는 중입니다… (1~2초 뒤 자동으로 바뀝니다)")
        if st.button(":material/refresh: 다시 확인", key="link_retry"):
            st.rerun()
        return

    st.markdown("**① 이 기기의 데이터를 다른 기기에서 쓰기** — 연결 코드를 만들어 다른 기기에 입력하세요.")
    if st.button(":material/key: 연결 코드 만들기", key="link_new", type="primary"):
        res = US.new_link_code()
        if res:
            st.session_state["_link_code"] = res
        else:
            st.error("연결 코드를 만들지 못했습니다. 잠시 후 다시 시도해 주세요.")
    lc = st.session_state.get("_link_code")
    if lc and lc[1] > time.time():
        left = int((lc[1] - time.time()) // 60)
        st.markdown(f"이 기기의 연결 코드: <span style='font-size:26px;font-weight:800;letter-spacing:.18em;color:#FFD54F'>{lc[0]}</span>",
                    unsafe_allow_html=True)
        st.caption(f"약 {left}분 동안 한 번만 쓸 수 있습니다. 다른 휴대폰·PC 의 ⚙️ 설정 → ② 에 입력하면 그 기기도 이 기기와 같은 데이터를 씁니다. "
                   "코드는 남에게 알려 주지 마세요.")

    st.markdown("**② 다른 기기의 데이터를 이 기기에서 쓰기** — 다른 기기에서 만든 코드를 입력하세요.")
    st.caption("⚠️ 연결하면 이 기기의 지금 관심종목·설정 대신 그 기기의 데이터를 씁니다.")
    with st.form("link_form", clear_on_submit=True, border=False):
        c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
        entered = c1.text_input("다른 기기의 연결 코드 6자리", max_chars=8, placeholder="예: K7P2QM")
        go = c2.form_submit_button("🔗 연결", width="stretch")
    if go and US.link_locked():
        st.error(f"코드를 여러 번 틀려서 잠시 잠갔어요. {US.link_locked() // 60 + 1}분 뒤에 다시 해 주세요. (남의 코드를 맞히는 걸 막기 위한 장치예요)")
    elif go:
        uid = US.resolve_code(entered)
        if not uid:
            st.error("코드를 찾지 못했습니다. 코드가 맞는지, 30분이 지나지 않았는지 확인하고 다른 기기에서 새로 만들어 주세요.")
        else:
            st.session_state["_link_msg"] = ("✅ 연결했습니다. 이제 이 기기도 연결한 기기와 같은 관심종목·설정을 씁니다.", time.time())
            _switch_device(uid)

    with st.expander(":material/lock_open: 연결 끊기 · 이 기기 새로 시작"):
        st.caption("이 기기를 다른 기기와 분리하고 빈 상태(관심종목·설정 없음)로 새로 시작합니다. 다른 기기의 데이터는 그대로 남습니다.")
        sure = st.checkbox("이 기기를 새로 시작합니다", key="link_reset_ok")
        if st.button("새로 시작", key="link_reset", disabled=not sure):
            st.session_state["_link_msg"] = ("✅ 이 기기를 새로 시작했습니다 (빈 관심종목).", time.time())
            st.session_state["_wipe_local"] = True
            _switch_device(uuid.uuid4().hex)

    with st.expander(":material/delete_forever: 내 데이터 완전히 지우기"):
        st.caption("이 기기에 저장된 관심종목 · 알림 · 설정 · 차트 설정(지표·그림)을 서버에서 **모두 지우고** 빈 상태로 새로 시작합니다. 되돌릴 수 없어요. "
                   "이 기기와 연결 코드로 연결된 기기가 있다면 그 기기의 데이터도 함께 지워집니다.")
        st.caption("📱 앱을 지웠다가 다시 깔아도 데이터가 남아 있는 건, 앱이 휴대폰의 크롬 저장 공간을 같이 쓰기 때문이에요 "
                   "(다른 사람에게 보이는 게 아니라 이 휴대폰에만 남은 것). 앱을 지울 때 데이터도 없애려면 먼저 여기서 지우세요.")
        sure2 = st.checkbox("모두 지우는 것에 동의합니다", key="wipe_ok")
        if st.button("모두 지우기", key="wipe_go", disabled=not sure2):
            if US.wipe_current():
                st.session_state["_link_msg"] = ("✅ 데이터를 모두 지우고 새로 시작했습니다.", time.time())
                st.session_state["_wipe_local"] = True
                _switch_device(uuid.uuid4().hex)
            else:
                st.error("지우지 못했습니다. 잠시 후 다시 시도해 주세요.")

    with st.expander(":material/build: 저장 상태 확인"):
        u = W.current_user()
        kind = {"supabase": "Supabase(클라우드 DB)", "userfile": "서버 파일", "file": "이 PC 파일"}.get(W.backend(), W.backend())
        try:
            n_saved = len([d for d in W._read(u) if d.get("ticker")])  # noqa: SLF001 — 캐시를 거치지 않고 저장소에서 바로 읽기
            err = ""
        except Exception as e:  # noqa: BLE001
            n_saved, err = -1, f"{type(e).__name__}: {str(e)[:160]}"
        st.caption(f"기기 ID: {u.split(':', 1)[-1][:8]}… · 저장 방식: {kind} · 화면의 관심종목 {len(W.load())}개 · 저장소에서 읽은 관심종목 "
                   f"{n_saved if n_saved >= 0 else '읽기 실패'}개" + (f" · {err}" if err else ""))
        if W.backend() == "userfile":
            st.caption("사이트 서버가 새로 만들어지면 서버 파일은 지워질 수 있어요. 그래서 관심종목 · 설정 · 알림 규칙 · 보유 종목의 복사본을 "
                       "이 브라우저에도 두고, 서버가 비어 있으면 자동으로 되살려요 (브라우저 기록까지 지우면 되살릴 수 없어요).")


def _friendly_err(e: str) -> str:
    """점검 오류를 쉬운 말로 (예: ReadTimeout → 응답이 너무 늦음). 모르는 오류는 앞부분만."""
    t = str(e or "")
    for k, v in (("Timeout", "응답이 너무 늦음 (잠시 뒤 다시)"), ("ConnectionError", "연결이 안 됨"), ("NameResolution", "주소를 못 찾음"),
                 ("SSLError", "보안 연결 실패"), ("JSONDecode", "받은 자료 형식이 이상함")):
        if k in t:
            return v
    import re
    m = re.search(r"\b(429|403|404|5\d\d)\b", t)
    if m:
        return {"429": "요청이 너무 많아 잠시 막힘", "403": "접근이 막힘", "404": "주소가 바뀜"}.get(m.group(1), "상대 서버 오류")
    return t.split(":")[0][:40] or "열리지 않음"


def _health_section(s: dict):
    """🩺 앱 상태 점검 — 바깥 데이터가 지금 들어오는지 + 고장 나면 휴대폰 알림 받기."""
    from .. import health as H
    from .. import swr as SWR
    st.markdown("#### :material/monitor_heart: 앱 상태 점검")
    st.caption("앱은 네이버 증권 · 야후 · 업비트 같은 바깥 사이트에서 자료를 받아 와요. 그쪽이 막히면 일부 화면이 비어요. "
               "서버가 30분마다 사이트를 열어 보고 아래 항목을 점검해요.")
    c1, c2 = st.columns([1, 1])
    run_now = c1.button(":material/search: 지금 점검하기", key="hl_run", width="stretch")
    on = c2.toggle("고장 나면 휴대폰으로 알려 주기", value=bool(s.get("health_alerts")), key="hl_alert",
                   disabled=not A.has_push(s),
                   help="2번 연속(약 1시간) 실패한 것만 알려요. 고쳐지면 '복구' 알림도 와요. 아래 휴대폰 알림을 연결해야 켤 수 있어요.")
    if on != bool(s.get("health_alerts")):
        s["health_alerts"] = on
        if US.put("settings", s):
            st.toast("🩺 고장 알림을 켰어요" if on else "고장 알림을 껐어요")
    if not A.has_push(s):
        st.caption("🔔 알림 › 휴대폰 알림에서 ntfy 를 먼저 연결하면 고장 알림을 켤 수 있어요.")
    if run_now:
        with st.spinner("11개 항목을 동시에 점검하는 중… (10초 안팎)"):
            res = H.run_all()
        SWR._store["health"] = (__import__("time").time(), res)  # noqa: SLF001 — 맨 위 안내 띠도 바로 반영
    else:
        res = SWR.get("health", H.run_all, 600, 3600, block=False)
    if not res:
        st.caption("⏳ 점검 결과를 준비하는 중이에요. '지금 점검하기'를 누르면 바로 볼 수 있어요.")
        return
    bad = [r for r in res["rows"] if not r["ok"]]
    t = str(res.get("time", ""))[5:16].replace("T", " ")
    if bad:
        st.warning(f"⚠️ {len(bad)}곳이 지금 연결되지 않아요 ({t} 점검). 대부분 상대 사이트 문제라 잠시 뒤 저절로 돌아와요.")
    else:
        st.success(f"✅ 모두 정상이에요 ({t} 점검 · {len(res['rows'])}개 항목)")
    rows = "".join(
        f"<div class='hl-r'><span class='a'>{'✅' if r['ok'] else '❌'} <b>{r['name']}</b></span>"
        f"<span class='b'>{r['impact']}</span>"
        f"<span class='c'>{(r['detail'] if r['ok'] else _friendly_err(r['error'] or r['detail']))[:60]}</span></div>" for r in res["rows"])
    st.markdown("<style>.hl-r{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1.4fr) minmax(0,1.3fr);gap:10px;"
                "padding:7px 2px;border-bottom:1px dashed #1E2433;font-size:13px;align-items:center}"
                ".hl-r .b{color:#9AA0B4}.hl-r .c{color:#7C8296;font-size:12px;text-align:right;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}"
                "@media(max-width:640px){.hl-r{grid-template-columns:1fr;gap:1px}.hl-r .c{text-align:left}}</style>"
                f"<div class='hm-card' style='background:#121722;border:1px solid #1E2433;border-radius:12px;padding:6px 12px'>{rows}</div>",
                unsafe_allow_html=True)
    _errlog_section()


def _errlog_section():
    """🧾 앱 안에서 난 문제 기록 (서버 공용 · 최근 300건 · 개인 정보·열쇠는 남기지 않음)."""
    from .. import errlog as EL
    import html as _h
    import time as _t
    items = EL.recent(60)
    with st.expander(f":material/receipt_long: 최근 문제 기록 — 앱 안에서 난 오류 {len(items)}건", expanded=False):
        if not items:
            st.caption("서버가 켜진 뒤 기록된 문제가 없어요. 👍")
            return
        st.caption("자료를 못 받았거나 화면에서 오류가 난 기록이에요 (서버가 다시 켜지면 비워져요). 같은 문제가 계속 쌓이면 고칠 곳이 있다는 뜻이에요.")
        tops = EL.top(5)
        if tops:
            st.markdown("**자주 난 곳** · " + " · ".join(f"{_h.escape(w)} {n}회" for w, n in tops))
        now = _t.time()
        rows = "".join(
            f"<div class='el-r'><span class='a'>{'🔴' if e['level'] == 'error' else '🟡' if e['level'] == 'warn' else '⚪'} "
            f"{_h.escape(e['where'])}{' ×' + str(e['n']) if e['n'] > 1 else ''}</span>"
            f"<span class='t'>{int((now - e['t']) // 60)}분 전</span>"
            f"<span class='m'>{_h.escape((e['kind'] + ': ' if e['kind'] else '') + e['msg'])}</span></div>" for e in items)
        st.markdown("<style>.el-r{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 10px;padding:7px 2px;border-bottom:1px dashed #1E2433;font-size:13px}"
                    ".el-r .t{color:#7C8296;font-size:12px}.el-r .m{grid-column:1/-1;color:#8C92A6;font-size:12px;word-break:break-all}</style>"
                    f"<div style='background:#121722;border:1px solid #1E2433;border-radius:12px;padding:6px 12px'>{rows}</div>",
                    unsafe_allow_html=True)
        if st.button(":material/delete_sweep: 기록 비우기", key="el_clear"):
            EL.clear()
            st.rerun()


def _alerts_section():
    """📍 차트 가격 알림 목록 + 📱 휴대폰 알림 연결 (예전 '알림 센터' 메뉴 대신)."""
    from .. import level_alerts as LA
    from .alerts_center import _setup
    _setup(False)
    st.divider()
    rules = LA.load()
    st.markdown("#### :material/location_on: 차트 가격 알림")
    if not rules:
        st.caption("차트 위쪽 🔔 알림 버튼으로 가격선이나 구간을 찍어 두면, 가격이 그곳을 지날 때마다 알려 드려요.")
    for r in rules:
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        c1.markdown(f"**{r.get('name') or r['tickers'][0]}** <span class='small'>{r['tickers'][0]}</span> · {LA.describe(r)} 지날 때마다"
                    f" <span class='small'>({r.get('created', '')})</span>", unsafe_allow_html=True)
        if c2.button(":material/delete: ", key=f"lvl_del_{r['id']}", help="이 알림 지우기"):
            LA.delete(r["id"])
            for k in [k for k in st.session_state if str(k).startswith("_lvl_snap_")]:
                del st.session_state[k]
            st.rerun()
    st.caption("앱이 열려 있으면 1분마다 확인해 화면 · 소리 · 휴대폰 알림으로, 앱을 닫아도 휴대폰 알림을 연결해 두면 서버가 확인해 보내 드려요.")


def _cost_section(s: dict):
    """💸 미국주식 거래 비용 — 단타 성적 · 모의 투자 · 추천 카드의 손익에 그대로 쓰인다."""
    from .. import costs as CS
    from .. import dt_sim as SIM
    st.markdown("#### :material/payments: 미국주식 거래 비용")
    st.caption("단타 성적표 · 모의 투자 · 추천 카드의 수익은 여기 비용을 빼고 계산해요. 증권사 앱의 '해외주식 수수료'와 '환율 우대'를 보고 맞춰 주세요.")
    cur = {**CS.DEFAULTS, **((s.get("cost") or {}))}
    c1, c2 = st.columns(2)
    fee = c1.selectbox("매매 수수료 (한 번 사거나 팔 때)", CS.FEE_CHOICES,
                       index=CS.FEE_CHOICES.index(cur["us_fee"]) if cur["us_fee"] in CS.FEE_CHOICES else 0,
                       format_func=lambda x: f"{x:.2f}%" + (" · 기본 요율 (모르면 이것)" if x == 0.25 else " · 이벤트 우대" if x in (0.07, 0.09) else ""),
                       key="cs_fee")
    slip = c2.selectbox("미끄러짐 (원하는 값보다 불리하게 체결 · 한쪽)", CS.SLIP_CHOICES,
                        index=CS.SLIP_CHOICES.index(cur["us_slip"]) if cur["us_slip"] in CS.SLIP_CHOICES else 2,
                        format_func=lambda x: f"{x:.2f}%" + (" · 권장" if x == 0.05 else ""), key="cs_slip",
                        help="가격에 닿으면 사는 돌파 주문은 보통 조금 비싸게 체결돼요. 거래가 많은 종목 기준 0.05%를 권해요.")
    modes = {"hold": "판 돈을 달러로 두고 다시 씀 (환전 비용은 처음 한 번만)", "each": "거래마다 원화로 되돌림 (환전 비용이 매번 두 번)"}
    fxm = st.radio("환전", list(modes), index=list(modes).index(cur["fx_mode"]) if cur["fx_mode"] in modes else 0,
                   format_func=modes.get, key="cs_fxm",
                   help="통합증거금(원화로 주문)은 살 때 원→달러로 자동 환전돼요. 판 돈이 달러로 남으면 다음 매수에 그대로 쓰여 거래마다 환전 비용이 붙지 않아요. "
                        "판 돈이 원화로 자동으로 돌아오게 설정했다면 아래쪽을 고르세요.")
    spread = st.selectbox("환전 비용 (한 번 환전할 때)", CS.FX_SPREAD_CHOICES,
                          index=CS.FX_SPREAD_CHOICES.index(cur["fx_spread"]) if cur["fx_spread"] in CS.FX_SPREAD_CHOICES else 0,
                          format_func=lambda x: f"{x:.2f}%" + (" · 우대 없음 가정" if x == 1.0 else " · 우대 90%" if x == 0.1 else " · 우대 95%" if x == 0.05 else ""),
                          key="cs_spread", disabled=(fxm != "each"))
    new = {"us_fee": float(fee), "us_slip": float(slip), "fx_mode": fxm, "fx_spread": float(spread)}
    parts = CS.us_parts(new)
    rs = SIM.rule_stats("us", new)
    line = " + ".join(f"{k} {v:.3f}%" for k, v in parts.items() if k != "합계" and v)
    st.markdown(f"**한 번 사고팔 때 비용: {parts['합계']:.2f}%**<br><span style='color:#8C92A6;font-size:13px'>{line}</span>", unsafe_allow_html=True)
    if rs:
        col = "#EF5350" if rs["avg_pct"] > 0 else "#5B9CFF"
        st.markdown(f"<div style='font-size:14px;margin:4px 0 8px'>이 비용이면 미국 자동매매 규칙(갭 상승 · 2016년~ · {rs['n']}회): 승률 <b>{rs['win'] * 100:.0f}%</b> · "
                    f"거래당 <b style='color:{col}'>{rs['avg_pct']:+.2f}%</b> · 비용 전 평균 {rs['gross_avg']:+.2f}% → "
                    f"<b>왕복 비용이 {rs['breakeven']:.2f}%를 넘으면 손해</b></div>", unsafe_allow_html=True)
        with st.expander("비용별로 비교하면 (미국 자동매매 규칙 · 2016년~)"):
            rows = CS.scenarios(rs["gross"])
            st.dataframe([{"경우": r["name"], "왕복 비용": f"{r['cost']:.2f}%", "승률": f"{r['win'] * 100:.0f}%",
                           "거래당": f"{r['avg']:+.2f}%", "전체 합계": f"{r['total']:+.0f}%"} for r in rows],
                         hide_index=True, width="stretch")
            st.caption("같은 종목을 들고 있는 동안 또 산 거래는 뺐어요. SEC 수수료는 2026-04-04부터 매도 금액의 0.00206%. "
                       "FINRA 수수료는 100만원 거래에 0.001달러 수준이라 뺐어요. 양도소득세(연 250만원 넘는 이익의 22%)는 1년 합계로 따로 매겨져 여기엔 없어요.")
    if st.button(":material/save: 비용 저장", key="cs_save"):
        s2 = US.get("settings", {}) or {}
        s2["cost"] = new
        if US.put("settings", s2):
            st.success("✅ 저장했어요. 단타 성적 · 모의 투자에 바로 반영돼요.")
        else:
            st.error("저장에 실패했습니다. 잠시 후 다시 시도해 주세요.")

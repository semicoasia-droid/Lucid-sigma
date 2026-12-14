"""🔔 알림 센터 — 알림 규칙 만들기 · 알림 기록 · 휴대폰(카카오톡)/서버 알림 설정."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from .. import alerts as A
from .. import portfolio as P
from .. import userstore as US
from .. import watchlist as W

KST = ZoneInfo("Asia/Seoul")


def _targets() -> dict[str, str]:
    t = {"*": "⭐ 관심종목 전체"}
    for d in W.load():
        t[d["ticker"]] = f"{d.get('name') or d['ticker']} ({d['ticker']})"
    return t


def _builder(rules: list[dict]):
    st.markdown("#### ➕ 새 규칙")
    tg = _targets()
    c1, c2 = st.columns([1, 2])
    preset = c1.selectbox("빠른 시작", ["직접 만들기"] + [p["name"] for p in A.PRESETS], key="ar_preset")
    tick = c2.multiselect("대상 종목", list(tg), default=["*"], format_func=lambda k: tg.get(k, k), key="ar_tick",
                          accept_new_options=True, help="목록에 없는 티커도 입력할 수 있습니다 (예: AAPL, 005930.KS)")
    base = next((p for p in A.PRESETS if p["name"] == preset), None)
    key = f"ar_conds_{preset}"
    if key not in st.session_state:
        st.session_state[key] = pd.DataFrame([{"항목": A.FIELDS[c["f"]][0], "비교": A.OP_KO[c["op"]], "값": c["v"]} for c in base["conds"]]
                                             if base else [{"항목": A.FIELDS["rsi"][0], "비교": "이하", "값": 30.0}])
    name2f = {v[0]: k for k, v in A.FIELDS.items()}
    ko2op = {v: k for k, v in A.OP_KO.items()}
    ed = st.data_editor(st.session_state[key], num_rows="dynamic", hide_index=True, width="stretch", key=f"ar_ed_{preset}",
                        column_config={"항목": st.column_config.SelectboxColumn(options=list(name2f), required=True, width="medium"),
                                       "비교": st.column_config.SelectboxColumn(options=list(dict.fromkeys(A.OP_KO.values())), required=True),
                                       "값": st.column_config.NumberColumn(help="숫자 항목만 (돌파·신호 항목은 비워 두세요)")})
    st.caption("숫자 항목 → 이하/이상 · EMA 항목 → 위로 돌파/아래로 이탈/위에 있음/아래에 있음 · 신호·신고가 항목 → 발생")
    c3, c4, c5 = st.columns([1, 1, 2])
    logic = c3.segmented_control("조건 묶음", ["AND", "OR"], default=(base or {}).get("logic", "AND"), key="ar_logic",
                                 format_func=lambda x: "모두 만족" if x == "AND" else "하나라도") or "AND"
    cool = c4.selectbox("재알림 간격", [1, 4, 12, 24, 72, 168], index=3, format_func=lambda h: f"{h}시간" if h < 24 else f"{h // 24}일",
                        key="ar_cool")
    nm = c5.text_input("규칙 이름", value=preset if base else "", placeholder="예: 엔비디아 과매도", key="ar_name")
    if st.button(":material/save: 규칙 추가", type="primary"):
        conds, bad = [], []
        for _, r in ed.iterrows():
            f, op = name2f.get(r["항목"]), ko2op.get(r["비교"])
            if not f or not op:
                continue
            kind = A.FIELDS[f][1]
            if op not in A.OPS[kind]:
                bad.append(f"{r['항목']}: '{r['비교']}' 은(는) 쓸 수 없음 (가능: {', '.join(A.OP_KO[o] for o in A.OPS[kind])})")
                continue
            if kind == "num" and pd.isna(r["값"]):
                bad.append(f"{r['항목']}: 값을 입력하세요")
                continue
            conds.append({"f": f, "op": op, "v": None if kind != "num" else float(r["값"])})
        if bad:
            st.error("\n".join(bad))
        elif not conds or not tick:
            st.error("조건과 대상 종목을 하나 이상 넣으세요.")
        else:
            rule = A.new_rule(nm or A.describe({"conds": conds, "logic": logic})[:30], tick, conds, logic, cool)
            US.put("alert_rules", rules + [rule])
            st.toast(f"규칙 '{rule['name']}' 추가")
            st.rerun()


def _rules_list(rules: list[dict]):
    if not rules:
        st.info("아직 규칙이 없습니다. 아래에서 만들어 보세요 — 예: '관심종목 전체 · RSI 30 이하'.")
        return
    tg = _targets()
    ed = pd.DataFrame([{"켜기": r.get("enabled", True), "이름": r["name"], "대상": ", ".join(tg.get(t, t) for t in r.get("tickers", [])),
                        "조건": A.describe(r), "재알림": f"{r.get('cooldown_h', 24):g}시간", "삭제": False} for r in rules])
    new = st.data_editor(ed, hide_index=True, width="stretch", key="ar_list", disabled=["대상", "조건", "재알림"],
                         column_config={"켜기": st.column_config.CheckboxColumn(width="small"), "삭제": st.column_config.CheckboxColumn(width="small")})
    c1, c2 = st.columns([1, 3])
    if c1.button(":material/save: 변경 저장", key="ar_save"):
        keep = []
        for (_, r), rule in zip(new.iterrows(), rules):
            if r["삭제"]:
                continue
            rule["enabled"], rule["name"] = bool(r["켜기"]), r["이름"]
            keep.append(rule)
        US.put("alert_rules", keep)
        st.toast("저장했습니다")
        st.rerun()
    if c2.button(":material/search: 지금 조건 확인 (알림은 보내지 않음)", key="ar_check"):
        with st.spinner("계산 중…"):
            rows = []
            wl = W.tickers()
            h = P.holdings(P.load_tx())
            pf = list(h[h["qty"] > 0]["ticker"]) if len(h) else []
            cache: dict = {}
            for r in rules:
                tks = []
                for t in r.get("tickers", []):
                    tks += wl if t == "*" else pf if t == "@pf" else [t]
                for t in dict.fromkeys(tks):
                    if t not in cache:
                        try:
                            cache[t] = A.snapshot(t)
                        except Exception:
                            cache[t] = None
                    s = cache[t]
                    if not s:
                        continue
                    ok, why = A.evaluate(r, s)
                    rows.append({"규칙": r["name"], "종목": t, "충족": "🔔 충족" if ok else "-", "근거": why, "현재가": s["price"],
                                 "RSI": round(s["rsi"], 1), "바닥": None if s["bottom"] is None else round(s["bottom"])})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def _log():
    log = US.get("alert_log", []) or []
    if not log:
        st.write("아직 울린 알림이 없습니다. 규칙에 맞는 일이 생기면 여기에 쌓입니다.")
        return
    df = pd.DataFrame(log)
    df = df[[c for c in ("time", "ticker", "kind", "msg", "price", "sent") if c in df.columns]]
    st.dataframe(df.rename(columns={"time": "시각", "ticker": "종목", "kind": "종류", "msg": "내용", "price": "가격", "sent": "휴대폰"}),
                 hide_index=True, width="stretch", height=480)


@st.cache_data(ttl=60, show_spinner=False)
def _ntfy_recent(topic: str) -> list[dict] | None:
    """ntfy 서버에 최근 24시간 동안 이 주소로 간 알림 (서버가 보냈는지 / 휴대폰이 못 받았는지 가려 보기)."""
    import json as _j
    import requests
    try:
        r = requests.get(f"{A.NTFY}/{topic}/json", params={"poll": "1", "since": "24h"}, timeout=10)
        rows = [_j.loads(x) for x in r.text.splitlines() if x.strip()]
        return [m for m in rows if m.get("event") == "message"]
    except Exception:  # noqa: BLE001
        return None


def _ntfy_setup():
    """📲 토큰 없이 휴대폰 푸시 — ntfy 앱에서 이 앱이 만든 '주제'를 구독하면 끝."""
    st.markdown("#### :material/notifications_active: 휴대폰 알림 (ntfy · 가입·토큰 필요 없음)")
    topic = US.setting("ntfy_topic", "") or ""
    if not topic:
        st.markdown("무료 알림 앱 **ntfy** 로 받아요. 가입도, 봇도, 토큰도 필요 없어요.")
        if st.button(":material/add_alert: 내 알림 주소 만들기", key="nt_new", type="primary"):
            US.set_setting("ntfy_topic", A.new_ntfy_topic())
            st.rerun()
        return
    st.markdown("1. 휴대폰에 **ntfy** 앱 설치 — [안드로이드](https://play.google.com/store/apps/details?id=io.heckel.ntfy) · "
                "[아이폰](https://apps.apple.com/app/ntfy/id1625396347)\n"
                "2. 앱에서 **＋ (구독)** → 아래 **주제 이름**을 그대로 붙여넣고 구독 (서버 주소는 바꾸지 말고 기본 ntfy.sh 그대로)\n"
                "3. 여기서 **테스트** → 휴대폰에 알림이 오면 끝")
    st.code(topic, language=None)
    st.caption(f"휴대폰에서 [ntfy.sh/{topic}](https://ntfy.sh/{topic}) 를 열어도 돼요. 주제 이름이 곧 받는 주소라 다른 사람에게 알려 주지 마세요 "
               "(알림 내용은 ntfy.sh 공개 서버를 거쳐 가요 — 종목 · 가격 · 뉴스 제목 정도만 담겨요).")
    c1, c2, c3 = st.columns(3)
    if c1.button("📨 테스트", key="nt_test", width="stretch"):
        ok, why = A.ntfy_send(topic, "✅ Lucid-sigma 알림 테스트" + chr(10) + "휴대폰 알림이 연결되었습니다.")
        _ntfy_recent.clear()
        (st.success if ok else st.error)("보냈어요. 휴대폰을 확인하세요 (안 오면 아래 '안 올 때' 참고)." if ok else f"보내지 못했어요 — {why}")
    if c2.button(":material/refresh: 주소 새로 만들기", key="nt_re", width="stretch", help="주소가 남에게 알려졌을 때. 휴대폰에서 새 주제로 다시 구독해야 해요."):
        US.set_setting("ntfy_topic", A.new_ntfy_topic())
        st.rerun()
    if c3.button(":material/notifications_off: 끄기", key="nt_off", width="stretch"):
        US.set_setting("ntfy_topic", "")
        st.rerun()
    recent = _ntfy_recent(topic)
    with st.expander(f"최근 24시간 보낸 알림 {len(recent) if recent is not None else '?'}건 · 안 올 때"):
        if recent:
            st.dataframe(pd.DataFrame([{"시각": pd.Timestamp(m["time"], unit="s", tz="UTC").tz_convert("Asia/Seoul").strftime("%m-%d %H:%M"),
                                        "제목": m.get("title") or "", "내용": (m.get("message") or "")[:80]} for m in reversed(recent)]),
                         hide_index=True, width="stretch")
        elif recent is not None:
            st.caption("최근 24시간 동안 보낸 알림이 없어요. 알림 규칙 · 가격 알림에 걸린 일이 없었거나, 서버 작업이 아직 돌지 않았을 수 있어요.")
        st.markdown("**여기엔 있는데 휴대폰에 안 왔다면** — 휴대폰 쪽 문제예요.\n"
                    "- ntfy 앱에서 위 **주제 이름이 정확히** 구독돼 있는지 (한 글자라도 다르면 안 와요)\n"
                    "- 휴대폰 설정 › 알림에서 ntfy 알림이 켜져 있는지\n"
                    "- 안드로이드: ntfy 앱 설정 › **배터리 최적화 해제**(또는 '즉시 전달' 켜기)\n"
                    "- 아이폰: 처음 열 때 나온 **알림 허용**을 눌렀는지\n\n"
                    "**여기에도 없다면** — 보낼 일이 아직 없었던 거예요. 서버는 평일 장 시간 30분마다 · 주말 2시간마다 확인해요.")


def _kakao_setup():
    """💬 카카오톡 '나와의 채팅'으로 알림 받기 — 카카오 계정으로 1번 로그인하면 끝."""
    import secrets
    st.markdown("#### :material/chat: 카카오톡 알림")
    cfg = US.get("settings", {}) or {}
    if not A.kakao_ready():
        st.info("카카오톡 알림 준비 중이에요 — 관리자가 카카오 앱 키를 넣으면 여기서 바로 연결할 수 있어요. (설정 방법: 카카오톡알림_설정방법.md)")
    elif cfg.get("kakao_refresh") and not (A.kakao_sender().get("kakao_refresh") and not cfg.get("kakao_friends")):
        where = "📣 알림 전용 계정과의 채팅방" if A.kakao_sender().get("kakao_refresh") else "내 카톡 '나와의 채팅'"
        st.markdown(f"<span style='color:#00E676;font-weight:700'>● 카카오톡 연결됨</span> "
                    f"<span class='small'>({cfg.get('kakao_at', '')} 연결 · {where}으로 와요)</span>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        if c1.button("📨 테스트 메시지", key="kk_test", width="stretch"):
            ok, why = A.kakao_send(cfg, "✅ Lucid-sigma 알림 테스트\n카카오톡 알림이 잘 연결돼 있어요.")
            (st.success if ok else st.error)("보냈어요. 카카오톡을 확인하세요." if ok else f"보내지 못했어요 — {why}")
        if c2.button(":material/link_off: 연결 끊기", key="kk_off", width="stretch"):
            cfg["kakao_refresh"] = ""
            US.put("settings", cfg)
            st.rerun()
    else:
        if not cfg.get("kakao_state"):
            cfg["kakao_state"] = secrets.token_urlsafe(24)
            US.put("settings", cfg)
        A.kakao_pending(cfg["kakao_state"], W.current_user())
        if cfg.get("kakao_refresh"):
            st.info("📣 알림 전용 계정이 생겼어요 — 그 계정에서 알림을 받으려면 아래 **카카오톡 연결**을 한 번 더 눌러 "
                    "**'친구 목록'에도 동의**해 주세요. (그 전까지는 '나와의 채팅'으로 와요)")
        st.markdown("1. 아래 **카카오톡 연결**을 누르고 카카오 계정으로 로그인\n"
                    "2. **'카카오톡 메시지 전송'에 동의** → 이 앱으로 돌아오면 끝\n"
                    "3. 카카오톡 '나와의 채팅'에 **연결 완료** 메시지가 와요")
        fr = bool(A.kakao_sender().get("kakao_refresh"))
        st.link_button("💬 카카오톡 연결", A.kakao_login_url(cfg["kakao_state"], friends=fr), type="primary", width="stretch")
        st.caption("가족은 각자 자기 휴대폰에서 연결하면 각자 카톡으로 받아요. 대화 내용은 보지 않아요."
                   + (" '친구 목록' 동의는 알림 전용 계정이 나를 찾아 보내는 데만 써요." if fr else "") + f" (요청 {cfg['kakao_state'][:3]})")
    _sender_setup()
    if cfg.get("ntfy_topic"):
        with st.expander("예전 방식(ntfy) 쓰는 중", expanded=False):
            st.caption("카카오톡을 연결하면 ntfy 는 자동으로 꺼져요. 그 전까지는 ntfy 로 계속 와요.")
            if st.button("ntfy 끄기", key="nt_off2"):
                cfg["ntfy_topic"] = ""
                US.put("settings", cfg)
                st.rerun()


def _telegram_setup():
    """🤖 텔레그램 봇으로 알림 받기 — '연결' 누르고 봇 대화방에서 [시작] 한 번."""
    import secrets
    st.markdown("#### :material/smart_toy: 텔레그램 알림 (봇이 보내요)")
    if not A.tg_ready():
        st.caption("관리자가 텔레그램 봇 토큰을 넣으면 여기서 연결할 수 있어요. (설정 방법: 텔레그램알림_설정방법.md)")
        return
    cfg = US.get("settings", {}) or {}
    if cfg.get("telegram_chat"):
        st.markdown(f"<span style='color:#00E676;font-weight:700'>● 텔레그램 연결됨</span> "
                    f"<span class='small'>({cfg.get('telegram_at', '')} 연결 · 알림은 텔레그램으로 먼저 와요)</span>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        if c1.button("📨 테스트 메시지", key="tg_test", width="stretch"):
            ok, why = A.tg_send(cfg["telegram_chat"], "✅ <b>Lucid-sigma 알림 테스트</b>\n텔레그램 알림이 잘 연결돼 있어요.")
            (st.success if ok else st.error)("보냈어요. 텔레그램을 확인하세요." if ok else f"보내지 못했어요 — {why}")
        if c2.button(":material/link_off: 연결 끊기", key="tg_off", width="stretch"):
            cfg["telegram_chat"] = ""
            US.put("settings", cfg)
            st.rerun()
        return
    if not cfg.get("telegram_state"):
        cfg["telegram_state"] = secrets.token_urlsafe(18)
        US.put("settings", cfg)
    A.tg_pending(cfg["telegram_state"], W.current_user())
    try:
        if A.tg_poll():                       # 봇에서 [시작]을 누르고 돌아왔으면 바로 연결
            US.get("settings", {}, max_age=0)
            st.rerun()
        link = A.tg_link(cfg["telegram_state"])
    except Exception as e:  # noqa: BLE001
        st.warning(f"텔레그램 봇에 연결하지 못했어요 — 봇 토큰을 확인해 주세요. ({str(e)[:60]})")
        return
    st.markdown("1. 휴대폰에 **텔레그램** 앱 설치 · 가입 (처음 한 번)\n"
                "2. 아래 **텔레그램 연결** → 봇 대화방에서 **[시작]** 누르기\n"
                "3. 이 앱으로 돌아와 **연결 확인** → 봇이 '연결 완료'를 보내요")
    c1, c2 = st.columns(2)
    c1.link_button("🤖 텔레그램 연결", link, type="primary", width="stretch")
    if c2.button(":material/refresh: 연결 확인", key="tg_chk", width="stretch"):
        try:
            n = A.tg_poll()
        except Exception as e:  # noqa: BLE001
            n = 0
            st.error(f"확인하지 못했어요 ({str(e)[:60]})")
        if n:
            US.get("settings", {}, max_age=0)
            st.rerun()
        st.info("아직 [시작]이 안 왔어요 — 봇 대화방에서 [시작](또는 START)을 누른 뒤 다시 확인해 주세요.")


def _sender_setup():
    """📣 관리자: 알림 전용 카카오 계정 등록 — 이 계정이 가족에게 1:1 로 보낸다."""
    import secrets
    if not A.kakao_ready():
        return
    snd = A.kakao_sender(max_age=0)
    me = W.current_user()
    with st.expander("📣 관리자 · 알림 보내는 계정", expanded=False):
        if snd.get("kakao_refresh"):
            st.markdown(f"<span style='color:#00E676;font-weight:700'>● 알림 전용 계정 등록됨</span> "
                        f"<span class='small'>({snd.get('kakao_at', '')})</span>", unsafe_allow_html=True)
            st.caption("가족에게 알림이 이 계정과의 1:1 채팅방으로 가요. 받으려면 이 계정과 카톡 친구 + 카카오 개발자 앱 멤버여야 해요.")
            if snd.get("by") == me and st.button("등록 해제", key="ks_off"):
                A.kakao_sender_clear()
                st.rerun()
            return
        st.caption("알림 전용으로 만든 카카오 계정(예: Lucid-sigma 알림)으로 로그인하세요. "
                   "**지금 내 카카오 계정이 아니라 알림용 계정**이어야 해요 — 카카오 로그인 화면에서 '다른 계정으로 로그인'을 누르세요.")
        key = "_ks_state"
        if key not in st.session_state:
            st.session_state[key] = secrets.token_urlsafe(24)
        A.kakao_pending(st.session_state[key], "sender|" + me)
        st.link_button("📣 알림 전용 계정으로 로그인", A.kakao_login_url(st.session_state[key], friends=True), width="stretch")


def _setup(is_local: bool):
    from .. import briefing as BR
    _telegram_setup()
    _kakao_setup()
    st.markdown("##### 받을 소식")
    cfg = US.get("settings", {}) or {}
    changed = False
    cols = st.columns(2)
    for n, (k, lbl) in enumerate(BR.OPTIONS.items()):
        val = cols[n % 2].toggle(lbl, value=BR.on(cfg, k), key=f"br_{k}")
        if val != BR.on(cfg, k):
            cfg[k] = val
            changed = True
    if changed:
        US.put("settings", cfg)
    st.caption("🚨 속보는 실시간으로 — 1시간 안 · 중요도 높은 것만, 한 번에 최대 3건 · 같은 뉴스는 두 번 보내지 않아요. "
               "그 밖의 뉴스(내 관심종목 뉴스 포함)는 ☀️ 아침 브리핑(평일 07:30 무렵 · 밤사이 미국장)과 🌙 저녁 브리핑(평일 18:00 무렵 · 한국장 마감)에 모아서 와요. "
               "카카오톡 한 메시지는 200자까지라 긴 브리핑은 몇 개로 나눠 와요. "
               "📅 한국 K1 신호는 장 마감 뒤(15:35~) 신호가 있는 날만 · 5거래일째 아침엔 '오늘 종가에 정리' 안내, "
               "₿ 비트코인은 200일선 위·아래가 바뀐 날에만 와요.")
    ea = st.toggle("관심종목 실적 발표 2일 전 알림", value=US.setting("earn_alerts", True))
    if ea != US.setting("earn_alerts", True):
        US.set_setting("earn_alerts", ea)
    st.markdown("#### ⚡ 앱을 닫아도 오는 실시간 알림")
    from .. import realtime as RT
    on = RT.alive()
    beat = RT.status().get("beat")
    st.markdown(("<span style='color:#00E676;font-weight:700'>● 실시간 감시 켜짐</span>" if on else
                 "<span style='color:#FF9100;font-weight:700'>● 실시간 감시 쉬는 중</span>") +
                (f" <span class='small'>(이 서버 마지막 확인 {datetime.fromtimestamp(beat, KST):%H:%M:%S})</span>" if beat else ""),
                unsafe_allow_html=True)
    st.markdown("휴대폰 알림을 연결해 두면 사이트 서버가 **1분마다** 실시간 시세로 가격 알림 · 차트 가격선 · 보유 종목 관리선 · 알림 규칙을 확인하고, "
                "**3분마다** 속보를 확인해 바로, 브리핑은 아침 · 저녁에 보내 드려요. 앱을 닫아도 돼요.\n\n"
                "서버가 잠깐 재시작 중일 때는 GitHub 예약 작업(30분~1시간 간격)이 대신 보내요." +
                ("\n\n(내 PC: `monitor.bat` 을 켜 두면 5분마다 같은 규칙으로 알림)" if is_local else ""))


def render(is_local: bool = True):
    st.markdown("## :material/notifications: 알림 센터")
    rules = US.get("alert_rules", []) or []
    cfg0 = US.get("settings", {}) or {}
    on = A.push_label(cfg0)
    st.markdown(f"<div class='small'>규칙 {len(rules)}개 · 휴대폰 알림 "
                f"{f'<b style=\"color:#00E676\">{on} 연결됨</b>' if on else '<b style=\"color:#FF9100\">미연결</b> — 📱 휴대폰 알림 탭에서 카카오톡을 연결하세요'}"
                f"</div>", unsafe_allow_html=True)
    t1, t2, t3 = st.tabs([":material/settings: 알림 규칙", ":material/history: 알림 기록", ":material/smartphone: 휴대폰 알림 · 소식"])
    with t1:
        _rules_list(rules)
        st.divider()
        _builder(rules)
    with t2:
        _log()
    with t3:
        _setup(is_local)

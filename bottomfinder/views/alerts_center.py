"""🔔 알림 센터 — 알림 규칙 만들기 · 알림 기록 · 텔레그램/서버 알림 설정."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import alerts as A
from .. import portfolio as P
from .. import userstore as US
from .. import watchlist as W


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
    st.dataframe(pd.DataFrame(log).rename(columns={"time": "시각", "ticker": "종목", "kind": "종류", "msg": "내용", "price": "가격",
                                                   "telegram": "텔레그램"}), hide_index=True, width="stretch", height=480)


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
                "2. 앱에서 **＋ (구독)** → 아래 **주제 이름**을 그대로 붙여넣고 구독\n"
                "3. 여기서 **테스트** → 휴대폰에 알림이 오면 끝")
    st.code(topic, language=None)
    st.caption(f"휴대폰에서 [ntfy.sh/{topic}](https://ntfy.sh/{topic}) 를 열어도 돼요. 주제 이름이 곧 받는 주소라 다른 사람에게 알려 주지 마세요 "
               "(알림 내용은 ntfy.sh 공개 서버를 거쳐 가요 — 종목 · 가격 정도만 담겨요).")
    c1, c2, c3 = st.columns(3)
    if c1.button("📨 테스트", key="nt_test", width="stretch"):
        ok, why = A.ntfy_send(topic, "✅ Lucid-sigma 알림 테스트" + chr(10) + "휴대폰 알림이 연결되었습니다.")
        (st.success if ok else st.error)("보냈어요. 휴대폰을 확인하세요 (안 오면 ntfy 앱에서 주제를 구독했는지 확인)." if ok else f"보내지 못했어요 — {why}")
    if c2.button(":material/refresh: 주소 새로 만들기", key="nt_re", width="stretch", help="주소가 남에게 알려졌을 때. 휴대폰에서 새 주제로 다시 구독해야 해요."):
        US.set_setting("ntfy_topic", A.new_ntfy_topic())
        st.rerun()
    if c3.button(":material/notifications_off: 끄기", key="nt_off", width="stretch"):
        US.set_setting("ntfy_topic", "")
        st.rerun()


def _tg_connected(chat: str, bot: str | None):
    st.success("✅ 텔레그램 연결됨 — 알림과 소식이 텔레그램으로도 와요.", icon=":material/check_circle:")
    c1, c2 = st.columns(2)
    if c1.button("📨 테스트 메시지", key="tg_test", width="stretch"):
        ok, why = A.test_telegram(chat, "✅ <b>Lucid-sigma 알림 테스트</b>\n연결되었습니다. 알림과 주요 소식이 여기로 와요.")
        (st.success if ok else st.error)("보냈어요. 텔레그램을 확인하세요." if ok else f"보내지 못했어요 — {why}")
    if c2.button(":material/link_off: 연결 끊기", key="tg_off", width="stretch"):
        US.set_setting("telegram_chat_id", "")
        st.rerun()


@st.fragment(run_every=4)
def _tg_wait(code: str):
    """'시작'을 누를 때까지 4초마다 확인 → 찾으면 저장하고 환영 메시지."""
    hit = A.find_link(code)
    if not hit:
        st.caption("⏳ 텔레그램에서 **시작**을 누르면 여기서 자동으로 연결돼요…")
        return
    US.set_setting("telegram_chat_id", hit["chat_id"])
    st.session_state.pop("tg_code", None)
    A.send_telegram(hit["chat_id"], "✅ <b>Lucid-sigma 와 연결되었어요</b>\n가격 알림 · 단타 알림 · 주요 뉴스 · 아침 브리핑이 여기로 와요. "
                    "받을 소식은 앱의 ⚙️ 설정 › 알림에서 바꿀 수 있어요.")
    st.rerun(scope="app")


def _setup(is_local: bool):
    from .. import briefing as BR
    _ntfy_setup()
    st.markdown("#### :material/send: 텔레그램 알림 (선택 · 봇 토큰 필요)")
    chat = US.setting("telegram_chat_id", "") or ""
    bot = A.bot_username()
    if not bot:
        st.caption("텔레그램은 관리자가 알림 봇을 한 번 만들어 넣어야 써요. 위의 휴대폰 알림(ntfy)만으로도 모든 알림 · 소식을 받을 수 있어요.")
        with st.expander("관리자: 알림 봇 만들기 (한 번만 · 약 2분)"):
            st.markdown("1. 텔레그램에서 **@BotFather** 열기 → `/newbot` → 봇 이름 · 아이디(…bot 으로 끝남) 입력 → **토큰**을 받음\n"
                        "2. Streamlit Cloud → 앱 → **Settings › Secrets** 에 아래처럼 넣고 저장\n"
                        "```\n[telegram]\nbot_token = \"받은 토큰\"\n```\n"
                        "3. 앱을 닫아도 알림 · 브리핑이 오게 하려면 GitHub 저장소 → Settings › Secrets › Actions 에도 "
                        "`TELEGRAM_BOT_TOKEN` 으로 같은 토큰을 넣기\n\n"
                        "토큰은 비밀번호와 같아요 — 채팅이나 다른 곳에 붙여넣지 마세요.")
    if chat and bot:
        _tg_connected(chat, bot)
    elif bot:
        code = st.session_state.get("tg_code")
        if not code:
            st.markdown("버튼 한 번이면 연결돼요. ID 를 찾아 붙여넣을 필요 없어요.")
            if st.button(":material/send: 텔레그램 연결하기", key="tg_link", type="primary"):
                st.session_state["tg_code"] = A.new_link_code()
                st.rerun()
        else:
            url = A.link_url(code)
            st.link_button(f":material/open_in_new: 텔레그램 열기 (@{bot})", url, type="primary")
            st.markdown("열린 텔레그램 대화방에서 아래 **시작(START)** 을 누르세요. 휴대폰에서 이 화면을 보고 있다면 바로 텔레그램 앱이 열려요.")
            _tg_wait(code)
            if st.button("취소", key="tg_cancel"):
                st.session_state.pop("tg_code", None)
                st.rerun()
    with st.expander("ID 를 직접 넣기 (예전 방식)"):
        c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
        v = c1.text_input("내 텔레그램 ID (숫자)", value=chat, placeholder="예: 123456789")
        if c2.button(":material/save: 저장", width="stretch", key="tg_save"):
            US.set_setting("telegram_chat_id", v.strip())
            st.rerun()
    st.markdown("##### 받을 소식 (휴대폰 · 텔레그램 공통)")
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
    st.caption("속보는 1시간 안 · 중요도 높은 것만, 한 번에 최대 3건 · 같은 뉴스는 두 번 보내지 않아요. "
               "아침 브리핑은 평일 08:30 무렵, 장 마감 요약은 한국장 16:00 · 미국장 06:30 무렵에 와요.")
    ea = st.toggle("관심종목 실적 발표 2일 전 알림", value=US.setting("earn_alerts", True))
    if ea != US.setting("earn_alerts", True):
        US.set_setting("earn_alerts", ea)
    st.markdown("#### ☁️ 앱을 닫아도 오는 알림")
    st.markdown("텔레그램을 연결해 두면 서버가 **평일 장 시간 30분마다 · 주말 2시간마다** 내 알림 규칙을 확인해 보내 드립니다." +
                ("\n\n(내 PC: `monitor.bat` 을 켜 두면 5분마다 같은 규칙으로 알림)" if is_local else ""))


def render(is_local: bool = True):
    st.markdown("## :material/notifications: 알림 센터")
    rules = US.get("alert_rules", []) or []
    chat = US.setting("telegram_chat_id")
    st.markdown(f"<div class='small'>규칙 {len(rules)}개 · 텔레그램 "
                f"{'<b style=\"color:#00E676\">연결됨</b>' if chat or US.setting("ntfy_topic") or (is_local and A.bot_token()) else '<b style=\"color:#FF9100\">미연결</b> — 📱 텔레그램 탭에서 연결하세요'}"
                f"</div>", unsafe_allow_html=True)
    t1, t2, t3 = st.tabs([":material/settings: 알림 규칙", ":material/history: 알림 기록", ":material/smartphone: 텔레그램 · 서버 알림"])
    with t1:
        _rules_list(rules)
        st.divider()
        _builder(rules)
    with t2:
        _log()
    with t3:
        _setup(is_local)

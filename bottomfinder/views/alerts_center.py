"""🔔 알림 센터 — 알림 규칙 만들기 · 알림 기록 · 휴대폰(ntfy)/서버 알림 설정."""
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


@st.cache_data(ttl=60, show_spinner=False, max_entries=16)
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
    """📲 휴대폰 알림 (ntfy) — 연결 전엔 3단계 안내, 연결 뒤엔 '연결됨' 한 줄 + 버튼만 (안내는 접어 둠)."""
    st.markdown("#### :material/notifications_active: 휴대폰 알림 (ntfy)")
    topic = US.setting("ntfy_topic", "") or ""
    steps = ("1. 휴대폰에 **ntfy** 앱 설치 — [안드로이드](https://play.google.com/store/apps/details?id=io.heckel.ntfy) · "
             "[아이폰](https://apps.apple.com/app/ntfy/id1625396347)\n"
             "2. 앱에서 **＋ (구독)** → 아래 **주제 이름**을 그대로 붙여넣고 구독 (서버 주소는 기본 ntfy.sh 그대로)\n"
             "3. **📨 테스트**를 눌러 휴대폰에 알림이 오면 끝")
    if not topic:
        st.markdown("<span style='color:#FF9100;font-weight:700'>○ 꺼짐</span> — 무료 앱 **ntfy** 로 받아요. 가입 · 토큰 필요 없어요.",
                    unsafe_allow_html=True)
        if st.button(":material/add_alert: 내 알림 주소 만들기", key="nt_new", type="primary"):
            US.set_setting("ntfy_topic", A.new_ntfy_topic())
            st.rerun()
        return
    st.markdown("<span style='color:#00E676;font-weight:700'>● 켜짐</span> — 이 휴대폰의 ntfy 앱으로 알림이 와요", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    if c1.button("📨 테스트", key="nt_test", width="stretch"):
        ok, why = A.ntfy_send(topic, "✅ Lucid-sigma 알림 테스트" + chr(10) + "휴대폰 알림이 연결되었습니다.")
        _ntfy_recent.clear()
        (st.success if ok else st.error)("보냈어요. 휴대폰을 확인하세요 (안 오면 아래 '안 올 때' 참고)." if ok else f"보내지 못했어요 — {why}")
    for col, kind, lbl in ((c2, "morning", "☀️ 아침 브리핑 받아 보기"), (c3, "evening", "🌙 저녁 브리핑 받아 보기")):
        if col.button(lbl, key=f"nt_brief_{kind}", width="stretch", help="매일 오는 브리핑을 지금 한 번 미리 받아 봐요 (내 휴대폰으로만)"):
            from .. import briefing as BR
            with st.spinner("뉴스 모으는 중… (10초 안팎)"):
                try:
                    ok, why = True, ""
                    import time as _t
                    for j, part in enumerate(BR.brief_parts(kind, watch=W.load())):
                        if j:
                            _t.sleep(1.5)               # 같은 초에 보내면 휴대폰에서 순서가 섞임
                        o1, w1 = A.ntfy_send(topic, part)
                        ok, why = ok and o1, why or w1
                except Exception as e:  # noqa: BLE001
                    ok, why = False, str(e)[:120]
            _ntfy_recent.clear()
            (st.success if ok else st.error)("보냈어요. 휴대폰 ntfy 를 확인하세요." if ok else f"보내지 못했어요 — {why}")
    with st.expander("주제 이름 · 다른 휴대폰 연결 · 끄기"):
        st.markdown(steps)
        st.code(topic, language=None)
        st.caption("주제 이름이 곧 받는 주소라 다른 사람에게 알려 주지 마세요 (알림은 ntfy.sh 공개 서버를 거쳐 가요 — 종목 · 가격 · 뉴스 제목 정도만).")
        d1, d2 = st.columns(2)
        if d1.button(":material/refresh: 주소 새로 만들기", key="nt_re", width="stretch",
                     help="주소가 남에게 알려졌을 때. 휴대폰에서 새 주제로 다시 구독해야 해요."):
            US.set_setting("ntfy_topic", A.new_ntfy_topic())
            st.rerun()
        if d2.button(":material/notifications_off: 휴대폰 알림 끄기", key="nt_off", width="stretch"):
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


def health_banner():
    """🩺 첫 화면 맨 위 — 휴대폰 알림을 켠 사람에게만, 문제가 있을 때만 (알림 감시 멈춤)."""
    try:
        cfg = US.get("settings", {}) or {}
        if not A.has_push(cfg):
            return
        msgs = []
        from .. import realtime as RT
        hl = RT.health()
        if hl.get("last") and not hl["ok"]:
            msgs.append(f"🩺 <b>알림 감시가 {hl['age_h']:.0f}시간째 멈춰 있어요</b> — 그동안 알림이 안 왔을 수 있어요. 보통 저절로 다시 돌아요.")
        for m in msgs:
            st.markdown(f"<div style='background:#3A1D1D;border:1px solid #FF5252;border-radius:10px;padding:10px 14px;margin:4px 0 10px;"
                        f"color:#FFD7D7;font-size:14px;line-height:1.6'>{m}</div>", unsafe_allow_html=True)
    except Exception:  # noqa: BLE001
        pass


def _setup(is_local: bool):
    from .. import briefing as BR
    _ntfy_setup()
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
    ea = st.toggle("관심종목 실적 발표 2일 전 알림", value=US.setting("earn_alerts", True))
    if ea != US.setting("earn_alerts", True):
        US.set_setting("earn_alerts", ea)
    with st.expander("언제 무엇이 오나요? · 알림 감시 상태"):
        st.caption("🚨 속보는 실시간으로 — 1시간 안 · 중요도 높은 것만, 한 번에 최대 3건 · 같은 뉴스는 두 번 보내지 않아요. "
                   "그 밖의 뉴스(내 관심종목 뉴스 포함)는 ☀️ 아침 브리핑(매일 07:30 무렵 · 밤사이 미국장)과 🌙 저녁 브리핑(매일 18:00 무렵 · 한국장 마감) · 주말 포함에 모아서 와요. "
                   "📅 한국 K1 신호는 장 마감 뒤(15:35~) 신호가 있는 날만 · 5거래일째 아침엔 '오늘 종가에 정리' 안내, "
                   "₿ 비트코인은 200일선 위·아래가 바뀐 날에만 와요.")
        from .. import realtime as RT
        on = RT.alive()
        beat = RT.status().get("beat")
        hl = RT.health()
        if hl.get("last"):
            ago = hl["age_h"] * 60
            txt = f"{ago:.0f}분 전" if ago < 90 else f"{hl['age_h']:.1f}시간 전"
            (st.caption if hl["ok"] else st.warning)(
                f"🩺 알림 감시가 마지막으로 돈 시각: {datetime.fromtimestamp(hl['last'], KST):%m/%d %H:%M} ({txt})" +
                ("" if hl["ok"] else " — 4시간 넘게 멈춰 있어요. 그동안 알림이 오지 않았을 수 있어요."))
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
                f"{f'<b style=\"color:#00E676\">{on} 연결됨</b>' if on else '<b style=\"color:#FF9100\">미연결</b> — 📱 휴대폰 알림 탭에서 ntfy 를 연결하세요'}"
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

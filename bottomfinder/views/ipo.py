"""🎟️ 공모주 · 신규상장 — 한국 공모주 청약(모든 주간 증권사) · 미국 IPO · 코인 신규 상장(업비트)."""
from __future__ import annotations

import html
from datetime import datetime

import streamlit as st

from .. import ipo_data as I
from .. import userstore as US

esc = lambda x: html.escape(str(x if x is not None else ""))  # noqa: E731
WD = "월화수목금토일"

CSS = """<style>
.ipo-card{background:#121722;border:1px solid #232A3A;border-radius:14px;padding:14px 16px;margin-bottom:10px}
.ipo-card.good{border-color:#00C853}.ipo-card.bad{opacity:.82}
.ipo-top{display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap}
.ipo-top h4{margin:0;font-size:18px;color:#F2F4F8;font-weight:800}
.ipo-top .mk{font-size:12px;color:#8B90A0;font-weight:600;margin-left:6px}
.ipo-chip{display:inline-block;font-size:12px;font-weight:800;padding:3px 9px;border-radius:999px;white-space:nowrap;margin-left:4px}
.ipo-chip.now{background:rgba(0,200,83,.12);color:#00E676;border:1px solid #00C853}
.ipo-chip.soon{background:#1B2233;color:#C6CAD6;border:1px solid #2A3142}
.ipo-chip.good{background:rgba(0,200,83,.12);color:#00E676}.ipo-chip.soso{background:rgba(255,183,77,.12);color:#FFB74D}
.ipo-chip.bad{background:rgba(255,82,82,.12);color:#FF8A80}.ipo-chip.wait{background:#1B2233;color:#8B90A0}
.ipo-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:10px}
.ipo-grid div{background:#0F131C;border-radius:9px;padding:7px 9px;min-width:0}
.ipo-grid span{display:block;font-size:11px;color:#8B90A0;font-weight:600}
.ipo-grid b{font-size:14px;color:#E6E8EE;font-variant-numeric:tabular-nums;white-space:nowrap}
.ipo-br{margin-top:10px;display:flex;flex-wrap:wrap;gap:6px}
.ipo-br span{font-size:13px;padding:4px 10px;border-radius:8px;background:#1B2233;color:#C6CAD6;border:1px solid #2A3142}
.ipo-br span.mine{background:rgba(41,98,255,.16);border-color:#2962FF;color:#fff;font-weight:800}
.ipo-why{font-size:13px;color:#9AA0B4;margin-top:8px;line-height:1.55}
.ipo-row{display:grid;grid-template-columns:86px minmax(0,1fr) auto;column-gap:10px;align-items:center;padding:8px 0;border-bottom:1px dashed #1E2433;font-size:14px}
.ipo-row:last-child{border-bottom:none}.ipo-row .d{color:#8B90A0;font-variant-numeric:tabular-nums}
.ipo-row .n{color:#E6E8EE;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ipo-row .r{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.ipo-hs{display:grid;grid-template-columns:minmax(0,1fr) 52px 70px 70px;column-gap:8px;padding:7px 0;border-bottom:1px dashed #1E2433;font-size:14px;color:#C6CAD6;font-variant-numeric:tabular-nums}
.ipo-hs>*:not(:first-child){text-align:right}.ipo-hs .n{color:#E6E8EE;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ipo-hs.h{font-size:12px;color:#8B90A0;font-weight:700}.ipo-hs:last-child{border-bottom:none}
.ipo-warn{background:rgba(255,82,82,.08);border:1px solid rgba(255,82,82,.4);border-radius:12px;padding:10px 14px;color:#FFCDD2;font-size:14px;line-height:1.6;margin-bottom:10px}
@media (max-width:640px){.ipo-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.ipo-row{grid-template-columns:70px minmax(0,1fr) auto}}
</style>"""


def _dd(d) -> str:
    return f"{d:%m/%d}({WD[d.weekday()]})" if d else "-"


def _won(v) -> str:
    return f"{v:,.0f}원" if v else "-"


def _my_brokers() -> list[str]:
    return list(US.setting("ipo_brokers", []) or [])


def _settings():
    with st.expander(":material/settings: 내 증권사 · 알림 설정", expanded=not _my_brokers()):
        mine = st.multiselect("내가(가족이) 계좌를 가진 증권사", I.BROKERS, default=[b for b in _my_brokers() if b in I.BROKERS],
                              placeholder="증권사를 고르면 그 증권사로 청약할 수 있는 공모주를 파랗게 표시해요", key="ipo_br")
        c1, c2, c3 = st.columns(3)
        a = c1.toggle("한국 공모주 청약 알림", value=US.setting("ipo_alerts", True), key="ipo_al",
                      help="청약 첫날 · 마감날 · 상장날 아침에 휴대폰으로 알려 드려요")
        g = c1.toggle(":material/thumb_up: 추천만 알림", value=US.setting("ipo_only_good", False), key="ipo_og")
        u = c2.toggle("미국 IPO 알림", value=US.setting("us_ipo_alerts", False), key="ipo_us")
        c = c3.toggle(":material/currency_bitcoin: 업비트 신규 상장 알림", value=US.setting("coin_listing_alerts", False), key="ipo_coin")
        if st.button(":material/save: 저장", key="ipo_save"):
            for k, v in (("ipo_brokers", mine), ("ipo_alerts", a), ("ipo_only_good", g), ("us_ipo_alerts", u), ("coin_listing_alerts", c)):
                US.set_setting(k, v)
            st.toast("저장했어요")
            st.rerun()
        st.caption("알림은 ⚙️ 설정에서 휴대폰 알림을 연결해 두면 앱을 닫아도 와요. 내 증권사를 고르면 그 증권사 공모주만 알려 드려요 (안 고르면 전부).")


def _kr_card(r: dict, mine: list[str]) -> str:
    v = r["verdict"]
    order, stt = r["status"]
    br_det = {b["name"]: b for b in r.get("broker_detail") or []}
    brs = []
    for b in r["brokers"]:
        d = br_det.get(b) or {}
        extra = f" · {d['shares']:,}주" if d.get("shares") else ""
        brs.append(f"<span class='{'mine' if b in mine else ''}'>{'✅ ' if b in mine else ''}{esc(b)}{extra}</span>")
    price = (f"{r['price']:,.0f}원 (확정)" if r.get("price") else
             f"{r['band'][0]:,.0f}~{r['band'][-1]:,.0f}원" if r.get("band") else "-")
    inst = r.get("inst_comp") or "발표 전"
    lock = r.get("lockup") if r.get("inst_comp") and not r.get("spac") else "-"
    cells = [("청약일", f"{_dd(r['start'])}~{_dd(r['end'])[:5]}"), ("공모가", price),
             ("기관 경쟁률", inst), ("의무보유확약", lock or "-"),
             ("환불일 (돈 돌아옴)", _dd(r.get("refund"))), ("상장일", _dd(r.get("listing")) if r.get("listing") else "미정"),
             ("최소 증거금 (10주)", _won(r.get("min_cash"))), ("청약 경쟁률", (r.get("comp") or "-").split("(")[0])]
    grid = "".join(f"<div><span>{k}</span><b>{esc(x)}</b></div>" for k, x in cells
                   if x not in ("-", "발표 전", "미정", "", None))   # 아직 없는 칸은 숨김 (휴대폰에서 카드가 길어지지 않게)
    can = (not mine) or any(b in mine for b in r["brokers"])
    note = "" if can else "<div class='ipo-why' style='color:#FFB74D'>내 증권사에 없는 주간사예요 — 그 증권사 계좌를 새로 만들어야 청약할 수 있어요.</div>"
    return (f"<div class='ipo-card {v['key']}'><div class='ipo-top'><div><h4>{esc(r['name'])}<span class='mk'>{esc(r.get('market') or '')}"
            f"{' · ' + esc(r.get('industry')) if r.get('industry') else ''}</span></h4></div>"
            f"<div><span class='ipo-chip {'now' if order == 0 else 'soon'}'>{esc(stt)}</span>"
            f"<span class='ipo-chip {v['key']}'>{esc(v['label'])}</span></div></div>"
            f"<div class='ipo-grid'>{grid}</div><div class='ipo-br'>{''.join(brs)}</div>"
            f"<div class='ipo-why'>{esc(v.get('why'))}</div>{note}</div>")


def _kr():
    try:
        with st.spinner("공모주 일정을 불러오는 중…"):
            rows = I.kr_schedule()
            hist = I.hist_stats()
    except Exception:
        st.warning("공모주 일정을 불러오지 못했어요. 잠시 후 다시 열어 주세요.")
        return
    mine = _my_brokers()
    only = st.toggle("내 증권사로 청약할 수 있는 것만", value=False, key="ipo_only_mine", disabled=not mine,
                     help="⚙️ 설정에서 증권사를 고르면 켤 수 있어요")
    if only:
        rows = [r for r in rows if any(b in mine for b in r["brokers"])]
    now_ = [r for r in rows if r["status"][0] == 0]
    soon = [r for r in rows if r["status"][0] == 1]
    after = [r for r in rows if r["status"][0] >= 2]
    st.markdown(f"#### 🟢 지금 청약 중 {len(now_)}개")
    st.markdown("".join(_kr_card(r, mine) for r in now_) or "<div class='small'>오늘 청약하는 공모주가 없어요.</div>", unsafe_allow_html=True)
    st.markdown(f"#### :material/calendar_month: 청약 예정 {len(soon)}개")
    st.markdown("".join(_kr_card(r, mine) for r in soon) or "<div class='small'>예정된 공모주가 없어요.</div>", unsafe_allow_html=True)
    if after:
        with st.expander(f":material/inventory_2: 청약 끝 · 상장 기다리는 중 {len(after)}개"):
            st.markdown("".join(_kr_card(r, mine) for r in after), unsafe_allow_html=True)

    with st.expander(":material/menu_book: 처음이라면 — 공모주 청약하는 법"):
        st.markdown(
            "1. **주간사 증권사 계좌**가 있어야 해요 (카드에 적힌 증권사). 계좌는 증권사 앱에서 비대면으로 10분이면 만들어요.\n"
            "2. 청약 기간에 증권사 앱 → **공모주 청약** 메뉴 → 종목 고르고 수량 입력. 보통 **오전 10시 ~ 오후 4시**예요.\n"
            "3. **균등 배정**: 최소 수량(보통 10주)만 넣어도 신청한 사람끼리 똑같이 나눠 받아요 → 소액이면 10주만 넣는 게 효율적이에요.\n"
            "4. 넣을 돈은 **청약 금액의 절반(증거금 50%)** 만 있으면 돼요. 못 받은 돈은 **환불일**에 계좌로 돌아와요.\n"
            "5. **한 종목은 한 사람이 한 증권사에서만** 청약할 수 있어요 (중복 청약 금지). 대신 **가족마다 각자 계좌**로 넣으면 각각 받아요.\n"
            "6. 상장일 아침 9시에 시초가가 정해져요. 최근 공모주 기록상 기관 경쟁률 100:1 이상이면 **시초가에 판 경우가 첫날 종가까지 들고 있던 경우보다 나았던 비율이 71~97%** 였어요.\n"
            "7. 청약 수수료는 증권사마다 0~2,000원 정도 (배정 못 받으면 대부분 면제).")
    with st.expander(":material/bar_chart: 판정 근거 — 과거 공모주 성적"):
        rng = hist.get("_range")
        st.caption(f"최근 공모주 {hist.get('_n', 0)}건" + (f" ({rng[0]:%Y.%m}~{rng[1]:%Y.%m} 상장)" if rng else "")
                   + " · 공모가에 받아 상장 첫날 시초가에 팔았다면")
        rows_ = ("<div class='ipo-hs h'><span>구간</span><span>건수</span><span>수익 확률</span><span>평균 수익</span></div>" + "".join(
                 f"<div class='ipo-hs'><span class='n'>{esc(k)}</span><span>{s['n']}건</span>"
                 f"<b style='color:{'#00E676' if s['win'] >= .8 else '#FFB74D' if s['win'] >= .6 else '#FF8A80'}'>{s['win'] * 100:.0f}%</b>"
                 f"<span>{s['avg'] * 100:+.0f}%</span></div>"
                 for k, s in hist.items() if not k.startswith("_")))
        st.markdown(f"<div class='ipo-card'>{rows_}</div>", unsafe_allow_html=True)
        st.caption("👍 추천 = 같은 구간의 과거 수익 확률 80% 이상 · 평균 +30% 이상 · ⚠️ 주의 = 수익 확률 60% 미만. "
                   "기관 경쟁률은 보통 청약 2~3일 전에 나와요. 과거 성적이 앞으로를 보장하지는 않아요.")


def _us():
    try:
        rows = I.us_calendar()
    except Exception:
        st.info("🇺🇸 미국 IPO 일정 사이트(나스닥)가 지금 응답하지 않아요. 잠시 뒤 다시 열면 보여요.")
        return
    st.info("🇺🇸 미국 공모주는 **한국 증권사로 청약할 수 없어요.** 대신 **상장 첫날부터** 해외주식 계좌(키움·미래에셋·토스 등 대부분)로 바로 사고팔 수 있어요.")
    today = datetime.now(I.KST).date()
    up = [r for r in rows if r["date"] >= today]
    done = [r for r in rows if r["date"] < today]

    def line(r):
        tag = "스팩" if r["spac"] else esc(r.get("exchange") or "")
        return (f"<div class='ipo-row'><span class='d'>{_dd(r['date'])}</span><span class='n'>{esc(r['ticker'])} · {esc(r['name'])}"
                f" <span class='small'>({tag})</span></span><span class='r'>${esc(r.get('price') or '-')} · {esc(r.get('amount') or '')}</span></div>")
    st.markdown(f"#### :material/calendar_month: 상장 예정 {len(up)}개")
    st.markdown(f"<div class='ipo-card'>{''.join(line(r) for r in up)}</div>" if up else
                "<div class='small'>앞으로 2달 안에 확정된 미국 IPO가 아직 없어요 (연말·연초에는 드물어요).</div>", unsafe_allow_html=True)
    if done:
        st.markdown(f"#### :material/check_circle: 최근 상장 {len(done)}개")
        st.markdown(f"<div class='ipo-card'>{''.join(line(r) for r in done)}</div>", unsafe_allow_html=True)
    st.caption("출처: Nasdaq IPO 캘린더 · 날짜는 공모가 확정(=상장 전날~당일) 기준 미국 날짜예요. 미국 신규 상장주는 첫날 변동이 매우 커요.")


def _coin():
    try:
        d = I.coin_listings()
    except Exception:
        st.warning("업비트 공지를 불러오지 못했어요.")
        return
    s = d.get("summary")
    if s:
        st.markdown(f"<div class='ipo-warn'>⚠️ <b>신규 상장 코인 추격 매수는 조심하세요.</b><br>최근 업비트 원화 마켓에 새로 들어온 {s['n']}개 중 "
                    f"<b>{s['up_open'] * 100:.0f}%만</b> 지금 가격이 상장 첫날 시가보다 높아요. "
                    f"평균 <b>{s['avg_open'] * 100:+.0f}%</b> (첫날 고점 대비 {s['avg_high1'] * 100:+.0f}%).</div>", unsafe_allow_html=True)

    def line(r):
        perf = r.get("perf") or {}
        p = " ".join(f"<span style='color:{'#00E676' if v['vs_open'] > 0 else '#FF8A80'}'>{k} {v['vs_open'] * 100:+.0f}%</span>"
                     for k, v in perf.items())
        mk = "원화" if r.get("krw") else "BTC·USDT"
        return (f"<div class='ipo-row'><span class='d'>{r['time']:%m/%d %H:%M}</span>"
                f"<span class='n'><a href='{esc(r['url'])}' target='_blank' style='color:#E6E8EE;text-decoration:none'>"
                f"{esc(', '.join(r['symbols'][:4]) or r['title'][:30])}</a> <span class='small'>({mk})</span></span>"
                f"<span class='r'>{p or '<span class=small>-</span>'}</span></div>") if r.get("time") else ""
    st.markdown("#### 🆕 업비트 신규 상장")
    rows = "".join(line(r) for r in d["listings"])
    st.markdown(f"<div class='ipo-card'>{rows}</div>" if rows else "<div class='small'>최근 신규 상장이 없어요.</div>", unsafe_allow_html=True)
    st.caption("오른쪽 % = 원화 마켓 상장 첫날 시가 대비 지금 가격. 이름을 누르면 업비트로 가요."
               + (" (지금은 업비트 공지를 받을 수 없어 시세 기록으로 찾은 원화 마켓 상장만 보여 드려요)" if d.get("source") == "price" else ""))
    if d.get("warnings"):
        st.markdown(f"#### :material/warning: 지금 거래 유의 종목 {len(d['warnings'])}개 (상장 폐지 위험)")
        chips = "".join(f"<a href='{esc(w['url'])}' target='_blank' style='text-decoration:none'><span>{esc(w.get('name') or '')} "
                        f"<b>{esc(w['symbols'][0])}</b></span></a>" for w in d["warnings"])
        st.markdown(f"<div class='ipo-br'>{chips}</div>", unsafe_allow_html=True)
        st.caption("가지고 있는 코인이 여기 있으면 업비트 공지를 꼭 확인하세요. 빗썸은 자동 조회를 막아 두어 업비트만 보여 드려요.")


def render_lazy():
    """공모주 자료(38커뮤니케이션 등은 느릴 때 20초 넘음)가 아직 없으면 기다리지 않고 뒤에서 받아, 다 되면 저절로 보여 줌."""
    from .. import lazy as LZ
    got, pending = LZ.gather("ipo", {"d": ("ipo", lambda: I.prefetch_all() or 1, 600, 86400)}, wait=0.5)
    if pending:
        st.info("공모주 · 신규 상장 정보를 받는 중이에요. 다 되면 저절로 보여요. (처음 한 번만 · 최대 1분쯤)")
    elif not got["d"]:
        st.warning("공모주 사이트가 늦게 답하고 있어요. 잠시 뒤 다시 열어 주세요.")
    else:
        render()


def render():
    st.markdown(CSS, unsafe_allow_html=True)
    st.caption("공모주는 모든 주간 증권사를 표시해요 · 내 증권사를 고르면 청약할 수 있는 곳이 파랗게 보여요")
    _settings()
    if __import__("bottomfinder.swr", fromlist=["x"]).age("ipo") is None:      # 미리 받아 둔 적이 없을 때만 (render_lazy 를 안 거친 경우)
        with st.spinner("공모주 · 신규 상장 정보를 불러오는 중…"):
            I.prefetch_all()   # 세 탭을 동시에 받아 두면 차례로 받을 때보다 훨씬 빠름
    t1, t2, t3 = st.tabs(["한국 공모주 청약", "미국 IPO", ":material/currency_bitcoin: 코인 신규 상장"])
    with t1:
        _kr()
    with t2:
        _us()
    with t3:
        _coin()
    st.caption("출처: 38커뮤니케이션(한국 공모주) · Nasdaq(미국) · 업비트 공지(코인) — 일정은 회사 사정으로 바뀔 수 있으니 청약 전 증권사 앱에서 꼭 확인하세요.")

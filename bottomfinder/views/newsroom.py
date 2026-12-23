"""📡 실시간 뉴스 — 한국·미국·코인·연준 속보를 한곳에서, 한국어 번역과 함께 1분마다 자동 갱신."""
from __future__ import annotations

import html
from datetime import datetime, timezone

import streamlit as st

from .. import news_feed as NF
from .. import ui as UI
from .. import watchlist as W

PAGE = 60          # 처음 보여줄 뉴스 수 (더 보기로 늘림)
TOP_N = 5

_CSS = """<style>
.nr-wrap{--bg:#131722;--bg2:#0E1117;--bd:#23283A;--tx:#D1D4DC;--mu:#8B90A0;--ac:#2962FF;--up:#EF5350;--dn:#5B9CFF;}
.nr-head{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin:2px 0 6px}
.nr-live{display:inline-flex;align-items:center;gap:7px;font-size:.82rem;color:#D1D4DC;background:#131722;border:1px solid #23283A;
 border-radius:999px;padding:3px 11px;font-variant-numeric:tabular-nums}
.nr-dot{width:8px;height:8px;border-radius:50%;background:#EF5350;box-shadow:0 0 0 0 rgba(239,83,80,.7);animation:nrpulse 1.6s infinite}
@keyframes nrpulse{0%{box-shadow:0 0 0 0 rgba(239,83,80,.6)}70%{box-shadow:0 0 0 8px rgba(239,83,80,0)}100%{box-shadow:0 0 0 0 rgba(239,83,80,0)}}
.nr-status{font-size:.72rem;color:#8B90A0;line-height:1.5;margin:2px 0 8px;word-break:keep-all}
.nr-status b{color:#D1D4DC;font-weight:600}.nr-status .bad{color:#EF5350}
.nr-mkt{display:flex;gap:6px;overflow-x:auto;padding:2px 0 8px;scrollbar-width:thin}
.nr-mk{flex:0 0 auto;background:#131722;border:1px solid #23283A;border-radius:10px;padding:6px 10px;min-width:96px}
.nr-mk .l{font-size:.7rem;color:#8B90A0}.nr-mk .v{font-size:.92rem;color:#D1D4DC;font-weight:600;font-variant-numeric:tabular-nums}
.nr-mk .c{font-size:.74rem;font-variant-numeric:tabular-nums;margin-left:4px}
.nr-up{color:#EF5350}.nr-dn{color:#5B9CFF}.nr-flat{color:#8B90A0}
.nr-sec{font-size:.8rem;color:#8B90A0;font-weight:600;letter-spacing:.02em;margin:10px 0 6px}
.nr-top{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:8px;margin-bottom:6px}
.nr-tc{background:linear-gradient(180deg,#161B29,#131722);border:1px solid #23283A;border-radius:12px;padding:10px 12px;
 display:flex;flex-direction:column;gap:5px;min-width:0}
.nr-tc.brk{border-color:rgba(239,83,80,.55);box-shadow:inset 3px 0 0 #EF5350}
.nr-tc a.t{color:#E6E8EE;font-weight:650;font-size:.95rem;line-height:1.38;text-decoration:none}
.nr-tc a.t:hover{color:#fff;text-decoration:underline}
.nr-list{display:flex;flex-direction:column;gap:6px}
.nr-it{background:#131722;border:1px solid #23283A;border-left:3px solid #23283A;border-radius:10px;padding:9px 12px;min-width:0}
.nr-it.imp{border-left-color:#F0A030}.nr-it.brk{border-left-color:#EF5350;background:#171A26}.nr-it.w{box-shadow:inset 0 0 0 1px rgba(41,98,255,.35)}
.nr-meta{display:flex;flex-wrap:wrap;align-items:center;gap:5px;font-size:.72rem;color:#8B90A0;margin-bottom:4px}
.nr-chip{display:inline-block;border:1px solid #23283A;background:#0E1117;color:#AEB3C2;border-radius:6px;padding:0 6px;line-height:1.55;white-space:nowrap}
.nr-cat{color:#8B90A0}.nr-tk{background:rgba(41,98,255,.16);border-color:rgba(41,98,255,.5);color:#8FB0FF;font-weight:600}
.nr-badge{display:inline-block;background:rgba(239,83,80,.15);border:1px solid rgba(239,83,80,.55);color:#FF7B78;border-radius:6px;
 padding:0 6px;line-height:1.55;font-weight:700;white-space:nowrap}
.nr-hot{color:#F0A030;font-weight:600}
.nr-it a.t{color:#E6E8EE;font-weight:600;font-size:.93rem;line-height:1.42;text-decoration:none;word-break:keep-all;overflow-wrap:anywhere}
.nr-it a.t:hover{color:#fff;text-decoration:underline}
.nr-en{color:#8B90A0;font-size:.76rem;line-height:1.4;margin-top:2px;overflow-wrap:anywhere}
.nr-it details{margin-top:4px}.nr-it summary{cursor:pointer;color:#6F86C8;font-size:.74rem;list-style:none;user-select:none}
.nr-it summary::-webkit-details-marker{display:none}.nr-it summary::before{content:"▸ ";}.nr-it details[open] summary::before{content:"▾ ";}
.nr-sum{color:#C3C7D2;font-size:.84rem;line-height:1.5;margin-top:4px;padding-left:8px;border-left:2px solid #23283A}
.nr-empty{color:#8B90A0;font-size:.85rem;padding:18px;text-align:center;border:1px dashed #23283A;border-radius:10px}
@media (max-width:640px){.nr-top{grid-template-columns:1fr}.nr-it{padding:8px 10px}.nr-it a.t{font-size:.9rem}}
</style>"""


def _e(s) -> str:
    """HTML 이스케이프 + '$' 수식 해석 방지."""
    return html.escape(str(s or ""), quote=True).replace("$", "&#36;")


def _fmt_num(x: dict) -> str:
    v, u, tk = x["last"], x["unit"], x["ticker"]
    if tk == "BTC-USD":
        return f"${v:,.0f}"
    if u == "원":
        return f"{v:,.1f}원"
    if u == "%":
        return f"{v:.2f}%"
    return f"{v:,.2f}"


def _chg(p) -> str:
    if p is None:
        return '<span class="c nr-flat">–</span>'
    cls = "nr-up" if p > 0.005 else "nr-dn" if p < -0.005 else "nr-flat"
    arrow = "▲" if p > 0.005 else "▼" if p < -0.005 else ""
    return f'<span class="c {cls}">{arrow}{abs(p):.2f}%</span>'


@st.fragment(run_every=60)
def _market_strip():
    try:
        rows = NF.market_strip()
    except Exception:
        rows = []
    if not rows:
        return
    chips = "".join(f'<div class="nr-mk"><div class="l">{_e(r["label"])}</div><div><span class="v">{_e(_fmt_num(r))}</span>'
                    f'{_chg(r["chg_pct"])}</div></div>' for r in rows)
    st.markdown(f'<div class="nr-wrap"><div class="nr-sec">📈 시장 지표</div><div class="nr-mkt">{chips}</div></div>',
                unsafe_allow_html=True)


def _time_html(it: dict, now: datetime) -> str:
    kst = NF.to_kst(it["time"])
    return f'<span title="{kst:%Y-%m-%d %H:%M} KST">{_e(NF.time_ago(it["time"], now))} · {kst:%H:%M}</span>'


def _chips(it: dict, watch_names: dict) -> str:
    out = []
    if it.get("breaking"):
        out.append('<span class="nr-badge">🔴 속보</span>')
    elif it["importance"] >= 45:
        out.append('<span class="nr-hot">● 주요</span>')
    out.append(_time_html(it, _NOW[0]))
    src = it["source"] + (f" 외 {len(it['also'])}" if it.get("also") else "")
    out.append(f'<span class="nr-chip" title="{_e(", ".join(it.get("also") or []))}">{_e(src)}</span>')
    out.append(f'<span class="nr-chip nr-cat">{_e(NF.CAT_SHORT.get(it["category"], it["category"]))}</span>')
    for tk in it["tickers"][:4]:
        nm = watch_names.get(tk) or tk
        out.append(f'<span class="nr-chip nr-tk" title="{_e(nm)}">⭐ {_e(tk)}</span>')
    return "".join(out)


_NOW = [datetime.now(timezone.utc)]


def _headline(it: dict) -> tuple[str, str]:
    """(크게 보일 제목, 아래 작은 원문). 번역 없으면 원문만."""
    ko = it.get("title_ko") or ""
    if it["lang"] == "ko" or not ko or ko == it["title"]:
        return it["title"], ""
    return ko, it["title"]


def _tx(text: str, en: bool) -> str:
    """영어 원문이면 브라우저 번역 대상(.bf-tr)으로 표시."""
    return f'<span class="bf-tr">{_e(text)}</span>' if en and text else _e(text)


def _link(it: dict, text: str, en: bool = False) -> str:
    if it.get("url"):
        return f'<a class="t" href="{_e(it["url"])}" target="_blank" rel="noopener noreferrer">{_tx(text, en)}</a>'
    return f'<a class="t">{_tx(text, en)}</a>'


def _top_cards(items: list[dict], watch_names: dict) -> str:
    cards = []
    for it in items:
        main, sub = _headline(it)
        cls = "nr-tc brk" if it.get("breaking") else "nr-tc"
        cards.append(f'<div class="{cls}"><div class="nr-meta">{_chips(it, watch_names)}</div>{_link(it, main, not sub and it["lang"] != "ko")}'
                     + (f'<div class="nr-en">{_e(sub)}</div>' if sub else "") + "</div>")
    return f'<div class="nr-top">{"".join(cards)}</div>'


def _item(it: dict, watch_names: dict) -> str:
    main, sub = _headline(it)
    cls = "nr-it" + (" brk" if it.get("breaking") else " imp" if it["importance"] >= 45 else "") + (" w" if it["tickers"] else "")
    body = f'<div class="nr-meta">{_chips(it, watch_names)}</div>{_link(it, main, not sub and it["lang"] != "ko")}'
    if sub:
        body += f'<div class="nr-en">{_e(sub)}</div>'
    s_ko, s_en = it.get("summary_ko") or "", it.get("summary") or ""
    if s_en or s_ko:
        inner = _e(s_ko) if s_ko else _tx(s_en, it["lang"] != "ko")
        if s_ko and s_en and s_ko != s_en:
            inner += f'<div class="nr-en">{_e(s_en)}</div>'
        body += f'<details><summary>요약 보기</summary><div class="nr-sum">{inner}</div></details>'
    return f'<div class="{cls}">{body}</div>'


def _status_html(status: list[dict], fetched: datetime, timing: dict) -> str:
    main = [s for s in status if not str(s.get("key", "")).startswith("watch:")]
    watch = [s for s in status if str(s.get("key", "")).startswith("watch:")]
    ok = sum(s["ok"] for s in main)
    bad = [s["name"] + (" (대기 중)" if s.get("pending") else "") for s in main if not s["ok"]]
    parts = [f"소스 <b>{ok}/{len(main)}</b> 연결"]
    if watch:
        parts.append(f"관심종목 뉴스 <b>{sum(s['ok'] for s in watch)}/{len(watch)}</b>")
    if bad:
        parts.append(f'<span class="bad">연결 안 됨</span>: {_e(", ".join(bad))}')
    parts.append(f"수집 {timing.get('fetch', 0):.1f}s · 번역 {timing.get('translate', 0):.1f}s")
    return f'<div class="nr-status">{" · ".join(parts)}</div>'


def _watch() -> list[dict]:
    try:
        return W.load()
    except Exception:
        return []


@st.fragment(run_every=60)
def _feed():
    c1, c2 = st.columns([5, 1], vertical_alignment="center")
    live_ph = c1.empty()
    if c2.button(":material/refresh: 새로고침", key="nr_refresh", width="stretch"):
        NF.clear_cache()
        __import__("bottomfinder.swr", fromlist=["x"])._store.pop("news|" + str(hash(tuple(d.get("ticker") for d in _watch()))), None)      # noqa: SLF001

    cat = st.pills("분류", [k for k, _ in NF.CATEGORIES], default="all", format_func=lambda k: NF.CAT_LABEL.get(k, k),
                   key="nr_cat", label_visibility="collapsed") or "all"
    s1, s2 = st.columns([4, 1], vertical_alignment="center")
    q = s1.text_input("검색", placeholder="🔍 키워드 검색 (한글·영어 모두, 예: 엔비디아, Fed, 관세)", key="nr_q",
                      label_visibility="collapsed")
    imp = s2.toggle("중요만", key="nr_imp")

    watch = _watch()
    watch_names = {d.get("ticker"): d.get("name") or d.get("ticker") for d in watch}
    try:
        from .. import lazy as LZ
        got, pending = LZ.gather("news", {"d": ("news|" + str(hash(tuple(d.get("ticker") for d in watch))),
                                                lambda: NF.get_feed(watch, translate_limit=60), 50, 1800)}, wait=1.5)
        if pending:       # 지난 뉴스가 있으면 바로 보여 주고, 없을 때만 기다림 (수집 · 번역에 10초쯤)
            st.info("뉴스를 모으고 번역하는 중이에요. 다 되면 저절로 보여요. (보통 10초 안)")
            return
        feed = got["d"] or NF.get_feed(watch, translate_limit=60)
    except Exception as e:  # noqa: BLE001
        st.error(f"뉴스를 불러오지 못했습니다: {e}")
        return
    items = feed["items"]
    _NOW[0] = datetime.now(timezone.utc)
    now_kst = NF.to_kst(_NOW[0])
    n_brk = sum(1 for i in items if i.get("breaking"))
    live_ph.markdown(
        f'<div class="nr-wrap nr-head"><span class="nr-live"><span class="nr-dot"></span><b>LIVE</b> {now_kst:%H:%M:%S} KST'
        f' · {len(items)}건' + (f' · 🔴 속보 {n_brk}' if n_brk else "") + '</span></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="nr-wrap">{_status_html(feed["status"], feed["fetched_at"], feed["timing"])}</div>',
                unsafe_allow_html=True)

    if not items:
        st.markdown('<div class="nr-wrap"><div class="nr-empty">지금은 가져온 뉴스가 없습니다. 잠시 후 자동으로 다시 시도합니다.</div></div>',
                    unsafe_allow_html=True)
        return

    shown = NF.filter_items(items, cat, q, imp)
    if cat == "all" and not q and not imp:
        top = NF.top_stories(items, TOP_N)
        st.markdown(f'<div class="nr-wrap"><div class="nr-sec">🔥 지금 중요한 뉴스</div>{_top_cards(top, watch_names)}</div>',
                    unsafe_allow_html=True)

    label = NF.CAT_LABEL.get(cat, "전체")
    st.markdown(f'<div class="nr-wrap"><div class="nr-sec">🕒 실시간 피드 · {_e(label)} · {len(shown)}건</div></div>',
                unsafe_allow_html=True)
    if not shown:
        msg = "관심종목 관련 뉴스가 아직 없습니다." if cat == "watch" else "조건에 맞는 뉴스가 없습니다."
        st.markdown(f'<div class="nr-wrap"><div class="nr-empty">{msg}</div></div>', unsafe_allow_html=True)
        return

    n = int(st.session_state.get("nr_n", PAGE))
    html_items = "".join(_item(it, watch_names) for it in shown[:n])
    st.markdown(f'<div class="nr-wrap"><div class="nr-list">{html_items}</div></div>', unsafe_allow_html=True)
    if len(shown) > n:
        if st.button(f"더 보기 ({len(shown) - n}건 남음)", key="nr_more", width="stretch"):
            st.session_state["nr_n"] = n + PAGE
            st.rerun(scope="fragment")
    untrans = sum(1 for i in shown[:n] if i["lang"] == "en" and not i.get("title_ko"))
    if untrans:
        from .. import translate as T
        if not T.deepl_key() and not T.google_ok():
            st.caption(f"번역 서버가 잠시 응답하지 않아 {untrans}건을 원문으로 표시합니다 — 10분 뒤 다시 번역을 시도합니다.")
        else:
            st.caption(f"번역 대기 {untrans}건은 원문으로 표시됩니다 — 1분마다 갱신되며 차례로 번역됩니다.")


def render():
    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown("## :material/sensors: 실시간 뉴스")
    st.caption("CNBC · WSJ · MarketWatch · 연준 · SEC · 코인 · 한국경제/매일경제/연합뉴스 + 관심종목 뉴스를 모아 "
               "한국어로 번역합니다. 1분마다 자동 갱신.")
    UI.browser_translate()
    _market_strip()
    _feed()

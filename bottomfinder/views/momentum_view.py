"""🚀 성장주 모멘텀 — '성장·추세·타이밍 세 점수가 모두 좋고, 지금이 사기 좋은 자리'인 종목 순위.

계산은 bottomfinder/momentum.py (결과 momentum_<시장>.json). 이 화면은 render(is_admin) 하나만 공개한다.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import common as CM
from .. import marketcap as MC
from .. import momentum as MO
from .. import ui as UI
from .. import watchlist as W

BG, BORDER, TEXT, MUTED = "#131722", "#23283A", "#D1D4DC", "#8B90A0"
MKTS = {"한국": "kr", "미국": "us", "일본": "jp", "중국": "cn", "홍콩": "hk"}
PILLARS = [("p_growth", "성장·품질"), ("p_trend", "추세 강도"), ("p_timing", "매수 타이밍")]
STALE_H = 6

# ---------------------------------------------------------------------------
# 카드 (ui.card_grid 와 같은 모양 + 세 기둥 막대 · 라벨 · 진입/손절/목표)
# ---------------------------------------------------------------------------

_FONT = "'Pretendard Variable',Pretendard,-apple-system,'Segoe UI',sans-serif"
_CSS = f"""
:host {{ display:block; font-family:{_FONT}; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr)); gap:14px; align-items:stretch; }}
.card {{ background:{BG}; border:1px solid {BORDER}; border-radius:14px; padding:14px 16px 12px; display:flex; flex-direction:column;
         cursor:pointer; transition:border-color .15s, transform .15s; min-width:0; color:{TEXT}; }}
.card:hover {{ border-color:#2962FF; transform:translateY(-1px); }}
.top {{ display:flex; justify-content:space-between; align-items:flex-start; gap:8px; }}
.t {{ font-size:16px; font-weight:800; color:#fff; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.n {{ font-size:12px; color:{MUTED}; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-top:2px; }}
.s {{ font-size:30px; font-weight:800; line-height:1; flex:none; text-align:right; }}
.s small {{ display:block; font-size:10px; color:{MUTED}; font-weight:600; margin-top:3px; }}
.lab {{ display:inline-block; font-size:11px; font-weight:800; padding:3px 8px; border-radius:6px; background:#1E2230; margin:8px 0 6px; }}
.pb {{ display:grid; grid-template-columns:62px 1fr 26px; align-items:center; gap:6px; font-size:11px; color:{MUTED}; margin:2px 0; }}
.pb .bar {{ height:6px; border-radius:3px; background:#1E2230; overflow:hidden; }} .pb .bar > i {{ display:block; height:100%; }}
.pb b {{ text-align:right; font-weight:800; }}
.sp {{ margin:8px 0 2px; height:38px; }}
.lv {{ display:grid; grid-template-columns:repeat(3, 1fr); gap:4px; margin:6px 0 4px; }}
.lv div {{ background:#0E1117; border:1px solid #1E2230; border-radius:8px; padding:4px 6px; min-width:0; }}
.lv span {{ display:block; font-size:10px; color:{MUTED}; }} .lv b {{ font-size:12px; white-space:nowrap; }}
.m {{ font-size:12px; color:{MUTED}; line-height:1.5; margin-top:auto; padding-top:4px; }}
.foot {{ display:flex; justify-content:space-between; align-items:center; margin-top:10px; padding-top:9px; border-top:1px solid #1E2230; }}
.open {{ font-size:12px; font-weight:700; color:#5B9CFF; }}
.star {{ width:40px; height:40px; border-radius:10px; border:1px solid #2A2E39; background:#0E1117; color:#6B7085; font-size:15px; cursor:pointer; }}
.star:hover {{ border-color:#FFD600; color:#FFD600; }} .star.on {{ color:#FFD600; border-color:#5c5320; background:#1d1b10; }}
"""

_JS = r"""
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let root = parentElement.querySelector('.grid');
  if (!root) {
    root = document.createElement('div'); root.className = 'grid'; parentElement.appendChild(root);
    root.addEventListener('click', e => {
      const s = e.target.closest('.star');
      if (s) { e.stopPropagation(); e.preventDefault(); s.classList.toggle('on'); const on = s.classList.contains('on'); s.textContent = on ? '★' : '☆';
               if (typeof window.__bfStar === 'function') window.__bfStar(s.dataset.t, on, s.dataset.n || '');
               else root.__set('star', s.dataset.t + '|' + (on ? 1 : 0) + '|' + Date.now()); return; }
      const c = e.target.closest('.card'); if (c) root.__set('open', c.dataset.t + '|' + Date.now());
    });
  }
  root.__set = setTriggerValue;
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const col = v => v >= 80 ? '#00E676' : v >= 60 ? '#64DD17' : v >= 40 ? '#FFD600' : '#78909C';
  const spark = (arr, c) => { if (!arr || arr.length < 2) return ''; const lo = Math.min(...arr), hi = Math.max(...arr), r = (hi - lo) || 1;
    const pts = arr.map((v, i) => `${(i * 200 / (arr.length - 1)).toFixed(1)},${(36 - (v - lo) / r * 32).toFixed(1)}`).join(' ');
    return `<svg width="100%" height="38" viewBox="0 0 200 38" preserveAspectRatio="none"><polyline fill="none" stroke="${c}" stroke-width="1.6" points="${pts}"/></svg>`; };
  root.innerHTML = (data.cards || []).map(c => `<div class="card" data-t="${esc(c.t)}">
     <div class="top"><div style="min-width:0"><div class="t">${esc(c.title)}</div><div class="n">${esc(c.name)}</div></div>
       <div class="s" style="color:${col(c.score)}">${esc(Math.round(c.score))}<small>최종 점수</small></div></div>
     <div><span class="lab" style="color:${c.lcolor}">${esc(c.label)}</span></div>
     ${(c.bars || []).map(b => `<div class="pb"><span>${esc(b[0])}</span><span class="bar"><i style="width:${Math.max(0, Math.min(100, b[1]))}%;background:${col(b[1])}"></i></span><b style="color:${col(b[1])}">${esc(Math.round(b[1]))}</b></div>`).join('')}
     <div class="sp">${spark(c.spark, c.scol)}</div>
     <div class="lv"><div><span>진입 구간</span><b>${esc(c.entry)}</b></div><div><span>손절</span><b style="color:#5B9CFF">${esc(c.stop)}</b></div><div><span>1차 목표</span><b style="color:#EF5350">${esc(c.target)}</b></div></div>
     <div class="m">${esc(c.reason)}</div>
     <div class="foot"><span class="open">상세 분석 →</span>
       <button class="star ${c.starred ? 'on' : ''}" data-t="${esc(c.t)}" data-n="${esc(c.name || '')}" title="관심종목">${c.starred ? '★' : '☆'}</button></div>
   </div>`).join('');
}
"""

_cards = st.components.v2.component("bf_mo_cards", css=_CSS, js=_JS)


def _card_grid(key: str, cards: list[dict]):
    return _cards(key=key, data={"cards": cards}, on_star_change=lambda: None, on_open_change=lambda: None)


# ---------------------------------------------------------------------------
# 데이터 준비
# ---------------------------------------------------------------------------

def _ko_names() -> dict[str, str]:
    """가격 캐시 목록의 한글 이름(한국 종목) — 파일만 읽는다."""
    try:
        from . import _prices as P
        return {t: v.get("name") for t, v in P.universe().items() if v.get("name")}
    except Exception:
        return {}


def _px(x) -> str:
    return CM.fmt_px(x) if x is not None else "-"


def _ensure(m: str, label: str, is_admin: bool) -> dict | None:
    """결과를 불러오고, 필요하면 다시 계산한다.
    - 결과가 없거나 옛 형식: 화면에서 바로 계산 (스피너)
    - 6시간 지남: 기존 결과를 보여 주면서 백그라운드에서 계산"""
    res = MO.load(m)
    c1, c2 = st.columns([1.2, 4])
    force = c1.button(":material/refresh: 다시 계산", width="stretch", key=f"mo2_re_{m}", disabled=not is_admin,
                      help=None if is_admin else f"관리자만 실행할 수 있습니다 ({STALE_H}시간마다 자동 갱신)")
    if force or not MO.is_new_format(res):
        ph = st.empty()
        with st.spinner(f"{label} 성장주 목록 · 2년치 가격 · 재무 지표로 세 가지 점수를 계산하는 중… (처음엔 30~60초)"):
            try:
                res = MO.compute_locked(m, progress=lambda s: ph.caption(s)) or res
            except Exception as e:  # 네트워크 등
                __import__("bottomfinder.errlog", fromlist=["note"]).note("계산 중 오류", e)
                st.warning(f"계산 중 오류: {e}")
        ph.empty()
    elif MO.age_hours(res) > STALE_H:
        MO.compute_async(m)
    if MO.is_running(m) and not force:
        _poll(m)
    if res and res.get("rows"):
        t = res["time"].replace("T", " ")
        c2.markdown(f"<div class='small' style='padding-top:10px'>{t} 계산 · 성장주 {res.get('n_universe', 0)}개 중 "
                    f"{len(res['rows'])}개 평가 · 벤치마크 {res.get('bench')} 12개월 {res.get('bench_r12', 0):+.1f}% · "
                    f"{STALE_H}시간마다 자동 갱신</div>", unsafe_allow_html=True)
    return res


def _poll(m: str):
    @st.fragment(run_every=5)
    def _f():
        if not MO.is_running(m):
            st.rerun(scope="app")
        st.caption("🔄 최신 데이터로 백그라운드에서 다시 계산하는 중입니다 — 끝나면 자동으로 바뀝니다 (아래는 이전 결과).")
    _f()


# ---------------------------------------------------------------------------
# 화면
# ---------------------------------------------------------------------------

def render(is_admin: bool = True):
    st.markdown("## :material/rocket_launch: 성장주 모멘텀 — 지금 살 만한 성장주")
    st.caption("매출이 늘고 있는 성장주 중에서 **성장·품질 / 추세 강도 / 매수 타이밍** 세 점수가 모두 좋은 종목을 찾습니다. "
               "이미 많이 오른 종목보다, 오르는 중에 **잠깐 쉬어 가는(눌림) 자리**를 더 높게 칩니다.")
    label = st.segmented_control("시장", list(MKTS), default="한국", key="mo2_mk") or "한국"
    m = MKTS[label]
    res = _ensure(m, label, is_admin)
    if not res or not res.get("rows"):
        st.error("데이터를 가져오지 못했습니다. 잠시 후 다시 계산해 주세요.")
        return
    rows = res["rows"]
    if not MO.is_new_format(res):
        st.warning("이전 형식의 결과입니다. '다시 계산'을 눌러 주세요.")
        return
    ko = _ko_names() if m == "kr" else {}
    wl = {t.upper() for t in W.tickers()}
    for r in rows:
        r["name"] = ko.get(r["ticker"]) or r.get("name") or r["ticker"]

    cnt = res.get("counts") or {k: sum(1 for r in rows if r.get("label_key") == k) for k in MO.LABELS}
    CM.cards([
        ("✅ 매수 적기", f"{cnt.get('buy', 0)}개", f"세 점수 모두 {MO.PASS}점 이상", MO.LABEL_COLOR["buy"]),
        ("⏳ 눌림 대기", f"{cnt.get('wait', 0)}개", "추세 좋음 · 자리 기다림", MO.LABEL_COLOR["wait"]),
        ("🔥 과열", f"{cnt.get('hot', 0)}개", "EMA50 에서 멀거나 RSI 70↑", MO.LABEL_COLOR["hot"]),
        ("🕒 계산 시각", res["time"][5:16].replace("T", " "), f"{MO.age_hours(res):.1f}시간 전 · {res.get('elapsed', 0)}초 소요", TEXT),
    ])

    with st.expander(":material/build: 필터", expanded=False):
        f1, f2, f3 = st.columns(3)
        mins = {k: f.slider(f"{nm} 최소", 0, 100, 0, 5, key=f"mo2_min_{k}_{m}") for (k, nm), f in zip(PILLARS, (f1, f2, f3))}
        labs = st.pills("라벨", list(MO.LABELS.values()), selection_mode="multi", default=list(MO.LABELS.values()),
                        key=f"mo2_lab_{m}") or list(MO.LABELS.values())
    ok = lambda r: all((r.get(k) or 0) >= v for k, v in mins.items())

    # --- ✅ 검증 조건 (과거 10년 재현으로 확인된 조건) ------------------------
    from .. import edge as EG
    if EG.rule("pull", m):
        er = [dict(r, market=m) for r in rows if r.get("edge")]
        st.markdown("#### :material/check_circle: 검증 조건 통과 — 추세 눌림 매수", unsafe_allow_html=True)
        st.markdown(EG.rule_html("pull", m) + (EG.box(EG.rows_html(er, 'pull', 12)) if er else
                    "<div class='small'>오늘은 검증 조건을 통과한 종목이 없습니다. 조건이 맞을 때만 사는 것도 규칙입니다.</div>"),
                    unsafe_allow_html=True)

    # --- 상위 카드 --------------------------------------------------------
    picks = [r for r in rows if r.get("label_key") == "buy" and ok(r)][:12]
    if picks:
        st.markdown("#### :material/check_circle: 지금 매수 적기 — 상위")
    else:
        picks = [r for r in rows if r.get("label_key") == "wait" and ok(r)][:6]
        st.markdown("#### :material/hourglass_empty: 지금은 '매수 적기' 조건을 모두 만족하는 종목이 없습니다 — 눌림 대기 상위")
    cards = [{"t": r["ticker"], "title": r["ticker"], "name": r["name"], "score": r["score"],
              "label": r["label"], "lcolor": MO.LABEL_COLOR.get(r["label_key"], MUTED),
              "bars": [[nm, r.get(k) or 0] for k, nm in PILLARS], "spark": r.get("spark"),
              "scol": CM.UP if (r.get("spark") or [0, 0])[-1] >= (r.get("spark") or [0, 0])[0] else CM.DOWN,
              "entry": f"{_px(r.get('entry_lo'))}~{_px(r.get('entry_hi'))}", "stop": _px(r.get("stop")),
              "target": _px(r.get("target")), "reason": r.get("reason") or "", "starred": r["ticker"].upper() in wl}
             for r in picks]
    cres = _card_grid(f"mo2_cards_{m}", cards) if cards else None

    # --- 전체 순위 ---------------------------------------------------------
    st.markdown("#### 전체 순위")
    shown = [r for r in rows if r.get("label") in labs and ok(r)]
    cur = res.get("currency")
    fcur = {"KRW": None, "USD": None}.get(cur, cur)
    trows = [{**r, "_t": r["ticker"], "_star": r["ticker"].upper() in wl,
              "entry_s": f"{_px(r.get('entry_lo'))} ~ {_px(r.get('entry_hi'))}",
              "mcap_s": MC.fmt_mcap(r.get("mcap"), cur == "KRW", fcur)} for r in shown]
    cols = [{"k": "s", "l": "", "t": "star"}, {"k": "rank", "l": "#", "t": "num", "d": 0},
            {"k": "name", "l": "종목", "t": "name"}, {"k": "ticker", "l": "티커", "t": "tk"},
            {"k": "label", "l": "판정", "t": "text"}, {"k": "score", "l": "최종 점수", "t": "score"},
            {"k": "p_growth", "l": "성장·품질", "t": "score"}, {"k": "p_trend", "l": "추세 강도", "t": "score"},
            {"k": "p_timing", "l": "매수 타이밍", "t": "score"},
            {"k": "d20", "l": "EMA20 거리(ATR)", "t": "num", "d": 1}, {"k": "d50", "l": "EMA50 거리(ATR)", "t": "num", "d": 1},
            {"k": "rsi", "l": "RSI", "t": "num", "d": 0}, {"k": "near_high", "l": "52주 고점대비", "t": "pct", "d": 1},
            {"k": "price", "l": "현재가", "t": "price"}, {"k": "entry_s", "l": "진입 구간", "t": "text", "a": "r"},
            {"k": "stop", "l": "손절", "t": "price"}, {"k": "target", "l": "1차 목표", "t": "price"},
            {"k": "rr", "l": "손익비", "t": "num", "d": 1},
            {"k": "rev_g", "l": "매출 성장", "t": "pct", "d": 0}, {"k": "eps_g", "l": "EPS 성장 기대", "t": "pct", "d": 0},
            {"k": "fpe", "l": "선행PER", "t": "num", "d": 1}, {"k": "sector", "l": "섹터", "t": "text"}, {"k": "mcap_s", "l": "시가총액", "t": "text", "a": "r", "sk": "mcap"},
            {"k": "spark", "l": "6개월 추이", "t": "spark"}, {"k": "reason", "l": "한 줄 이유", "t": "text"}]
    tres = _table(m, cols, trows)
    st.caption(f"{len(shown)}개 표시 / 전체 {len(rows)}개")
    if shown:
        keep = ["rank", "ticker", "name", "label", "score", "p_growth", "p_trend", "p_timing", "d20", "d50", "rsi", "near_high",
                "price", "entry_lo", "entry_hi", "stop", "target", "rr", "rev_g", "eps_g", "fpe", "mcap", "reason"]
        CM.csv_button(pd.DataFrame(shown)[[k for k in keep if k in shown[0]]], f"momentum_{m}", key=f"mo2_csv_{m}")

    # --- 클릭 처리 ---------------------------------------------------------
    for rr in (cres, tres):
        if rr is None:
            continue
        if getattr(rr, "star", None):
            t = rr.star.split("|")[0]
            on = W.toggle(t, next((x.get("name") or t for x in rows if x["ticker"] == t), t), want=W.want(rr.star))
            st.toast(f"⭐ {t} 관심종목 등록" if on else f"{t} 관심종목 해제")
        if getattr(rr, "open", None):
            CM.goto(rr.open.split("|")[0])

    _explain()
    st.caption("⚠️ 이 순위와 진입·손절·목표 가격은 공개 데이터를 규칙대로 계산한 **참고 지표**입니다. "
               "매수·매도 추천이 아니며 미래 수익을 보장하지 않습니다. 실적 발표·뉴스 같은 일정은 반영하지 않으니 직접 확인하세요.")


def _table(m: str, cols: list[dict], trows: list[dict]):
    return UI.stock_table(f"mo2_tbl_{m}", cols, trows, height=620,
                          hint="☆ = 관심종목 · 더블클릭 = 상세 분석 · 머리글 클릭 = 정렬 · ATR 거리: (현재가 − 이평선) ÷ 14일 ATR")


def _explain():
    with st.expander("점수는 어떻게 계산하나요?"):
        st.markdown(f"""
**대상**: 최근 분기 매출 증가율 10% 이상인 성장주 (시가총액 하한 적용, 미국은 장외 해외주 제외)

**① 성장·품질 (0~100)** — 매출 성장률 30% · EPS 성장률 25% · 성장 대비 PER(선행PER ÷ 성장률, PEG 근사) 20% · 수익성(영업이익률·ROE) 25%
  (매출 +10%→0, +50%→만점 처럼 절대 기준. 데이터가 없으면 중간 이하 점수)

**② 추세 강도 (0~100)** — 12-1개월 수익률 25% · Clenow 추세(6개월 회귀 기울기 × R²) 25% · 지수 대비 상대강도 15% (여기까지 대상 안 백분위)
  + 1년 중 EMA200 위에 있던 비율 10% · EMA50 > EMA200 이고 둘 다 상승 15% · 1년 최대낙폭이 작을수록 10%. 200일선 아래면 최대 45점

**③ 매수 타이밍 (0~100)** — *상승 추세 안의 건강한 눌림*을 높게 칩니다
  - EMA20 또는 EMA50 근처 (현재가 − 이평선이 약 −0.75 ~ +1~1.5 ATR) 30%
  - RSI(14) 가 40~58 로 식음 (최근 40일 안에 65 이상으로 강했으면 가산) 20%
  - 52주 고점 대비 −5 ~ −20% (신고가 바로 위는 거의 0, −30% 넘게 빠지면 0) 20%
  - 변동성 수축 (최근 10일 평균 진폭 ÷ 50일) 12% · 눌림 중 거래량 감소 (최근 하락일 거래량 ÷ 50일 평균) 10%
  - 반등 신호 (EMA20 을 다시 회복 · 양봉) 8%
  - 감점: 200일선 아래 ×0.35, 200일선 하락 ×0.65, EMA50 을 1.5 ATR 넘게 깨면 ×0.7, **과열**(RSI>70 또는 EMA50+3.5ATR / EMA20+2.5ATR 초과) ×0.5

**최종 점수** = 성장 30% + 추세 35% + 타이밍 35% − (60점에 못 미치는 기둥의 부족분 합 × 0.4)

**판정**
- ✅ 매수 적기: 세 기둥 모두 {MO.PASS}점 이상 · 과열 아님 · EMA20 −2 ~ +1.75 ATR · RSI 65 이하
- ⏳ 눌림 대기: 추세는 좋지만 아직 자리가 아님 (눌림을 기다림)
- 🔥 과열 — 기다림: 추세는 살아 있지만 이평선에서 너무 멀거나 RSI 70 초과
- ⚠️ 추세 약화: 200일선 아래, EMA50 < EMA200, 또는 추세 점수 40 미만
- ➖ 관망: 그 밖 (성장 또는 추세 점수 부족)

**가격 수준**
- 진입 구간: EMA20 ~ EMA50 사이 (+0.3 ATR, 너무 넓으면 3 ATR 폭으로 제한)
- 손절: EMA50 과 최근 20일 최저가 중 낮은 값 − 0.5 ATR (15% 넘게 멀면 현재가 − 2.5 ATR)
- 1차 목표: 52주 고점 (손실폭보다 가까우면 손실폭의 2배) · 손익비 = (목표 − 현재가) ÷ (현재가 − 손절)""")

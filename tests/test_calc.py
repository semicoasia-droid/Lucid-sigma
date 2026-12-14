"""🧮 숫자 계산 점검 — 화면이 열리는지(smoke_test)가 아니라 '숫자가 맞는지'를 본다.
인터넷 없이 몇 초 만에 끝난다. 실패하면 어느 계산이 틀렸는지 이름이 찍힌다.
실행: python -X utf8 tests/test_calc.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bottomfinder import costs as CO        # noqa: E402
from bottomfinder import sizer as SZ        # noqa: E402
from bottomfinder import timemachine as TM  # noqa: E402
from bottomfinder import tvrating as TV     # noqa: E402
from bottomfinder import newsflag as NF     # noqa: E402

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = ""):
    print(("  ✅ " if ok else "  ❌ ") + name + ("" if ok else f" — {detail}"))
    if not ok:
        FAILS.append(name)


def near(a, b, tol=1e-9) -> bool:
    return a is not None and abs(a - b) <= tol


# ── 얼마나 살까 (고정 비율 위험) ────────────────────────────
print("얼마나 살까")
r = SZ.calc(10_000_000, 1.0, 25, 10_000, 9_500, "kr", 1.0)
check("손절 1번 = 총액의 1%", r and r["q"] == 200 and near(r["loss"], 100_000), str(r))
check("위험 기준이 비중 한도보다 작으면 위험 기준", r and not r["limited"], str(r))
r = SZ.calc(10_000_000, 1.0, 10, 10_000, 9_900, "kr", 1.0)
check("손절 폭이 좁으면 한 종목 최대 비중에서 멈춤", r and r["limited"] and r["q"] == 100, str(r))
check("손절가가 매수가 이상이면 계산 안 함", SZ.calc(10_000_000, 1, 25, 100, 100, "kr", 1) is None)
r = SZ.calc(14_000_000, 1.0, 100, 100.0, 90.0, "us", 1400.0)
check("미국은 환율로 달러 환산 (1400만원 = $10,000 → 1% = $100)", r and r["q"] == 10 and near(r["loss"], 100.0), str(r))
r = SZ.calc(10_000_000, 1.0, 100, 50_000.0, 49_000.0, "crypto", 1000.0)
check("코인은 소수점 4자리까지", r and near(r["q"], 0.1), str(r))
check("시장 구분", SZ.market_of("005930.KS") == "kr" and SZ.market_of("BTC-USD") == "crypto" and SZ.market_of("NVDA") == "us")

# ── 거래 비용 ────────────────────────────────────────────
print("거래 비용")
base = {"us_fee": 0.25, "us_slip": 0.05, "fx_mode": "hold", "fx_spread": 1.0}
check("미국 기본 왕복 = 수수료 0.5 + SEC + 미끄러짐 0.1", near(CO.pct("us", base), 0.5 + CO.SEC_FEE_PCT + 0.1))
check("매번 환전이면 환전 2번 추가", near(CO.pct("us", dict(base, fx_mode="each")), CO.pct("us", base) + 2.0))
check("한국 0.25 · 코인 0.15", near(CO.pct("kr"), 0.25) and near(CO.pct("crypto"), 0.15))
check("비용 뺀 수익", near(CO.net_pct(1.0, "kr"), 0.75))
check("본전 비용 = 평균 수익", near(CO.breakeven([1.0, -0.5, 0.8]), 1.3 / 3, 1e-12), str(CO.breakeven([1.0, -0.5, 0.8])))

# ── 타임머신 (1만 번 재현) ─────────────────────────────────
print("타임머신")
D_, S_ = 20, 78
up = np.ones((D_, S_, 4))
up[..., 1] = 1.004      # 고가 +0.4%
up[..., 3] = 1.002      # 종가 +0.2% → 계속 오름
o = TM.simulate(up, list(range(S_)), 0, 40, 100.0, 99.0, 101.0, n=500, seed=1)
check("계속 오르면 모두 목표 먼저", (o["state"] == 1).all())
check("목표 체결가 = 목표가 (갭 없으면)", np.allclose(o["exit"], 101.0))
dn = np.ones((D_, S_, 4))
dn[..., 2] = 0.996
dn[..., 3] = 0.998
o = TM.simulate(dn, list(range(S_)), 0, 40, 100.0, 99.0, 101.0, n=500, seed=1)
check("계속 내리면 모두 손절 먼저", (o["state"] == -1).all())
both = np.ones((D_, S_, 4))
both[..., 1], both[..., 2] = 1.05, 0.95
o = TM.simulate(both, list(range(S_)), 0, 5, 100.0, 99.0, 101.0, n=200, seed=1)
check("한 봉에 둘 다 닿으면 손절로 (보수적)", (o["state"] == -1).all())
gap = np.ones((D_, S_, 4))
gap[..., 0] = gap[..., 1] = gap[..., 2] = gap[..., 3] = 0.97
o = TM.simulate(gap, list(range(S_)), 0, 1, 100.0, 99.0, 101.0, n=50, seed=1)
check("갭 하락이면 시가(손절가보다 낮게)에 체결", np.allclose(o["exit"], 97.0))
a = TM.simulate(both, list(range(S_)), 0, 5, 100.0, 99.0, None, n=300, seed=19)["exit"]
b = TM.simulate(both, list(range(S_)), 0, 5, 100.0, 99.0, None, n=300, seed=19)["exit"]
check("같은 씨앗이면 같은 결과", np.allclose(a, b))
v = {"avg_ret": 0.5, "R": 2.0, "p_target": 0.6, "p_stop": 0.3, "cost": 0.25, "entry": 100.0, "stop": 99.0}
check("목표 쪽으로 기울면 good", TM.verdict(v)[1] == "good", TM.verdict(v)[0])
v = dict(v, avg_ret=-0.5, p_target=0.15, p_stop=0.8)
check("손절 쪽으로 기울면 bad", TM.verdict(v)[1] == "bad", TM.verdict(v)[0])
px = pd.DataFrame({"close": np.linspace(100, 130, 50)})
check("+30% 기간은 상승장 경고", TM.regime(px, "us")[1].startswith("⚠️"))
check("코인은 +30% 까지는 경고 안 함 (기준 25%)", TM.regime(pd.DataFrame({"close": np.linspace(100, 120, 50)}), "crypto")[1] == "")

# ── 기술 등급 (트레이딩뷰 방식) ─────────────────────────────
print("기술 등급")
check("등급 구간", TV.label(0.6)[0] == "강력 매수" and TV.label(0.2)[0] == "매수" and TV.label(0.0)[0] == "중립"
      and TV.label(-0.2)[0] == "매도" and TV.label(-0.6)[0] == "강력 매도", str([TV.label(x)[0] for x in (0.6, 0.2, 0, -0.2, -0.6)]))
idx = pd.bdate_range("2023-01-02", periods=400)
c = pd.Series(np.linspace(100, 300, 400), index=idx)
df = pd.DataFrame({"open": c * 0.995, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1e6}, index=idx)
rt = TV.rating(df)
check("꾸준한 상승이면 이동평균 쪽은 매수", rt and (rt.get("ma") or 0) > 0.5, str({k: rt.get(k) for k in ("ma", "osc", "all")} if rt else rt))

# ── 뉴스 호재 · 악재 ─────────────────────────────────────
print("뉴스 호재 · 악재")
cases = [("Nvidia beats estimates, raises guidance", "호재"), ("Why Nvidia Stock Is Up Today", "호재"), ("Bitcoin ETF inflows hit record", "호재"),
         ("Tesla shares fall after recall", "악재"), ("Why the Cryptocurrency XRP Is Down Today", "악재"),
         ("Macroeconomic Woes Could Push Down XRP Back to $0.65", "악재"), ("How Much XRP Would You Need to Become a Millionaire?", ""),
         ("삼성전자, 사상 최대 실적", "호재"), ("셀트리온 유상증자 결정", "악재")]
for t, want in cases:
    got = NF.tag(t)
    check(f"{want or '중립'} · {t[:30]}", got == want, f"결과 {got or '중립'}")

# ── 💰 모의 투자 운용 방식 (같은 돈 · 복리 · 🤖 위험 기준 · 하루 손실 한도 · 정지 스위치) ──
print("모의 투자 운용 방식")
from bottomfinder import dt_sim as SIM  # noqa: E402
from bottomfinder import costs as CSX  # noqa: E402
ckr = CSX.pct("kr") / 100


def _row(i, buy, sell, r, day="2026-01-05"):
    h = 9 + i // 6
    m = (i % 6) * 10
    return {"m": "kr", "t": f"00{i:04d}.KS", "buy_ts": f"{day} {h:02d}:{m:02d}", "sell_ts": f"{day} {h:02d}:{m + 5:02d}",
            "buy": buy, "sell": sell, "out": "T1" if sell > buy else "STOP", "r": r}


def _sim(rows, **kw):
    SIM.load, SIM.live_rows = (lambda: {"trades": rows, "fx": {}, "names": {}}), (lambda data=None: [])
    return SIM.run("kr", 1_000_000, **kw)


c0 = SIM.DT.COST_PCT["kr"] / 100
check("손절폭 거꾸로 계산 (R 2원 · 100원 → 2%)", abs(SIM.stop_pct(_row(0, 100, 98, (-2 - c0 * 100) / 2)) - 0.02) < 1e-6)
check("R 이 0 근처면 시장 대표값", SIM.stop_pct(_row(0, 100, 100, 0.0)) == SIM.DT.SURE_RISK_PCT["kr"] / 100)
win = _row(0, 10_000, 11_000, 1.0)
r = _sim([win])
check("같은 돈: 1주 단위로 최대한", r["trades"][0]["qty"] == int(1_000_000 // (10_000 * (1 + ckr))), str(r["trades"][0]["qty"]))
two = [_row(0, 10_000, 11_000, 1.0), _row(1, 10_000, 11_000, 1.0)]
e, c = _sim(two)["trades"], _sim(two, mode="compound")["trades"]
check("복리: 두 번째 거래는 번 돈까지 더 삼", c[1]["qty"] > c[0]["qty"] and e[1]["qty"] == e[0]["qty"], f"{c[0]['qty']}→{c[1]['qty']}")
rk = _sim([_row(0, 100, 98, (-2 - c0 * 100) / 2)], mode="risk", risk_pct=1.0)["trades"][0]
check("위험 기준: 손절폭 2% · 위험 1% → 한 종목 최대 25% 로 제한", rk["invested"] <= 250_000 + 1 and rk["invested"] > 240_000, f"{rk['invested']:,.0f}")
rk2 = _sim([_row(0, 100, 90, (-10 - c0 * 100) / 10)], mode="risk", risk_pct=1.0)["trades"][0]
check("위험 기준: 손절폭 10% → 약 1/10 만 삼 (손절 = 계좌 1%)", 80_000 < rk2["invested"] < 100_000, f"{rk2['invested']:,.0f}")
loss = [_row(i, 100, 90, (-10 - c0 * 100) / 10) for i in range(5)]
rl = _sim(loss, mode="risk", risk_pct=1.0)
check("하루 손실 한도: 손절 3번 뒤 그날은 쉼", len(rl["trades"]) == 3 and rl["summary"]["skip_why"].get("하루 손실 한도") == 2,
      f"{len(rl['trades'])}회 · {rl['summary']['skip_why']}")
days = [f"2026-01-{d:02d}" for d in range(5, 31)]
lose20 = [_row(0, 100, 99, -0.6, d) for d in days[:21]] + [_row(0, 100, 101, 0.6, days[21])]
g1, g0 = _sim(lose20, mode="risk", guard=True), _sim(lose20, mode="risk")
check("정지 스위치: 20번 평균 손해면 쉼 · 끄면 그대로", g1["summary"]["skip_why"].get("정지 스위치", 0) >= 1 and g0["summary"]["n"] == 22,
      f"{g1['summary']['skip_why']} / {g0['summary']['n']}")
s_ = _sim(loss[:1] + [_row(9, 100, 110, 1.0)])["summary"]
check("수익÷낙폭 = 수익률 ÷ 최대 낙폭%", abs(s_["calmar"] - s_["ret_pct"] / max(-s_["mdd_pct"], 0.1)) < 1e-9 and s_["mdd_pct"] < 0,
      f"{s_['calmar']:.2f}")

# ── 🇺🇸 ORB 자동매매 (us_orb) — 가짜 1분봉으로 규칙 하나하나 ──
print("미국 ORB 자동매매")
from bottomfinder import us_orb as UO  # noqa: E402


def _day_bars(day, o, c5, v_first, v_rest, path, low_after=None):
    """09:30~15:59 1분봉: 첫 5분 o→c5, 09:30 거래량 v_first, 09:31~ v_rest, 09:35 시가 path[0] 이후 path 따라."""
    idx = pd.date_range(f"{day} 09:30", f"{day} 15:59", freq="1min")
    n = len(idx)
    op = np.empty(n)
    op[:5] = np.linspace(o, c5, 5)
    op[5:] = np.interp(np.arange(n - 5), np.linspace(0, n - 6, len(path)), path)
    cl = np.r_[op[1:5], c5, op[6:], op[-1]]
    lo = np.minimum(op, cl) - 0.01
    if low_after is not None:
        lo[60] = low_after
    vol = np.r_[v_first, [v_rest] * 4, [1000] * (n - 5)]
    return pd.DataFrame({"open": op, "high": np.maximum(op, cl) + 0.01, "low": lo, "close": cl, "volume": vol}, index=idx)


days = pd.bdate_range("2026-11-02", periods=16)
D = str(days[-1].date())
dl = pd.DataFrame({"open": 100.0, "high": 102.0, "low": 98.0, "close": 100.0, "volume": 1e6}, index=pd.bdate_range("2026-09-01", D))  # ATR = 4


def _hist(v_rest_today, bull=True, v_first_today=10, low_after=None, path=(101, 103)):
    parts = [_day_bars(str(d.date()), 100, 100.5, 10, 100, (100.5, 100.5)) for d in days[:-1]]
    parts.append(_day_bars(D, 100, 101 if bull else 99, v_first_today, v_rest_today, path, low_after))
    return pd.concat(parts)


def _fr(**k):
    m = {"AAA": _hist(300, **k), "BBB": _hist(200), "SPY": _hist(100)}
    return {t: {"m1": x, "agg": UO.agg(x), "daily": dl} for t, x in m.items()}


a = UO.agg(_hist(300, v_first_today=99999))
check("첫 5분 거래량에서 09:30(동시호가) 분봉은 뺌", a.loc[pd.Timestamp(D), "v"] == 1200, str(a.loc[pd.Timestamp(D), "v"]))
sg = UO.signal(pd.Timestamp(D), _fr())
check("갭 같으면 거래량 배수 큰 종목 (AAA 3배 > BBB 2배)", (sg["pick"] or {}).get("t") == "AAA" and sg["cands"][0]["rvol"] == 3.0,
      str([(c["t"], c["rvol"], c["gap"]) for c in sg["cands"]]))
check("갭 = 오늘 시가 ÷ 어제 종가 − 1", sg["cands"][0]["gap"] == 0.0, str(sg["cands"][0]["gap"]))
frg = _fr()
dlg = dl.copy()
dlg.loc[dlg.index[-2], "close"] = 95.0          # BBB 만 어제 종가 95 → 갭 +5.3%
frg["BBB"] = {**frg["BBB"], "daily": dlg}
sgg = UO.signal(pd.Timestamp(D), frg)
check("갭 큰 종목이 거래량 배수보다 우선 (BBB 갭 +5.3% · 2배 > AAA 갭 0% · 3배)", (sgg["pick"] or {}).get("t") == "BBB",
      str([(c["t"], c["rvol"], c["gap"]) for c in sgg["cands"]]))
p = sg["pick"]
check("09:35 시가 매수 · 손절 = 매수가 − 1 ATR(4)", abs(p["entry"] - 101) < 0.02 and abs(p["entry"] - p["stop"] - 4) < 1e-6, f"{p['entry']} / {p['stop']}")
check("손절 안 걸리면 장 마감 종가에 매도", p["out"] == "CLOSE" and abs(p["last"] - 103) < 0.05 and p["gross"] > 0, f"{p['out']} {p['last']}")
ps = UO.signal(pd.Timestamp(D), _fr(low_after=90))["pick"]
check("손절가 깨면 손절가에 매도", ps["out"] == "STOP" and abs(ps["last"] - ps["stop"]) < 1e-6 and ps["gross"] < 0, f"{ps['out']} {ps['last']}")
fr2 = _fr()
fr2["SPY"] = {"m1": _hist(100, bull=False), "agg": UO.agg(_hist(100, bull=False)), "daily": dl}
s2 = UO.signal(pd.Timestamp(D), fr2)
check("SPY 첫 5분 음봉이면 그날은 쉼", s2["pick"] is None and "SPY" in s2["reason"], s2["reason"])
fr3 = {"AAA": {**_fr()["AAA"]}, "SPY": _fr()["SPY"]}
fr3["AAA"] = {"m1": _hist(300, bull=False), "agg": UO.agg(_hist(300, bull=False)), "daily": dl}
check("첫 5분 음봉 종목은 안 삼", UO.signal(pd.Timestamp(D), fr3)["pick"] is None)
fr4 = _fr()
fr4["AAA"] = {"m1": _hist(140), "agg": UO.agg(_hist(140)), "daily": dl}
fr4["BBB"] = {"m1": _hist(120), "agg": UO.agg(_hist(120)), "daily": dl}
check("거래량 1.5배 미만이면 안 삼 (1.4배 · 1.2배)", UO.signal(pd.Timestamp(D), fr4)["pick"] is None)
tr = [{"d": "2026-01-02", "gross": 1.0}, {"d": "2026-01-05", "gross": -1.0}, {"d": "2026-02-02", "gross": 2.0}]
st0 = UO.stats(tr, 0.25, n_days=252)
check("성적: 비용 뺀 거래당 평균 · 복리 · 최대 낙폭", near(st0["avg"], (1 - 1 + 2) / 3 - 0.25) and near(st0["tot"], 1.0075 * 0.9875 * 1.0175 - 1)
      and near(st0["mdd"], 1 - 0.9875), f"{st0['avg']:.3f} {st0['tot']:.4f} {st0['mdd']:.4f}")
check("본전 비용 = 거래당 비용 전 평균", near(UO.breakeven_rt(tr), 2 / 3))
row = UO.sim_row({"t": "AAA", "buy_ts": "x", "sell_ts": "y", "buy": 100.0, "sell": 96.0, "stop": 96.0, "out": "STOP", "d": "2026-01-02"})
check("모의 투자 행: 손절 = R −1 (비용 조금 더)", -1.2 < row["r"] < -1.0 and abs(SIM.stop_pct(row) - 0.04) < 1e-3, f"{row['r']} {SIM.stop_pct(row)}")

from bottomfinder.views import auto_view as AV  # noqa: E402
kt = [{"d": "2026-01-02", "ts": "2026-01-02 09:10", "te": "2026-01-02 10:00", "gross": 2.0},
      {"d": "2026-01-02", "ts": "2026-01-02 09:30", "te": "2026-01-02 09:40", "gross": -1.0},     # 들고 있을 때 → 건너뜀
      {"d": "2026-01-05", "ts": "2026-01-05 09:10", "te": "2026-01-05 09:50", "gross": 1.0}]
ks = AV.kc_stats("kr", kt, 0.25)
check("한국·코인 성적: 한 번에 1종목 · 계좌 전부 · 복리 · 들고 있을 때 온 신호는 건너뜀",
      ks["n"] == 2 and ks["skipped"] == 1 and near(ks["tot"], 1.0175 * 1.0075 - 1) and ks["win"] == 1.0, f"{ks['tot']:.5f} {ks['n']} {ks['skipped']}")
# ── 💬 카카오톡 알림 · 브리핑 ──
print("카카오톡 알림 · 브리핑")
from bottomfinder import alerts as AL  # noqa: E402
from bottomfinder import briefing as BRF  # noqa: E402
from datetime import datetime as _dt, timezone as _tz  # noqa: E402
long = "☀️ <b>아침 브리핑</b>\n\n" + "\n".join(f"• 뉴스 {i} " + "가" * 40 for i in range(40))
ck = AL.kakao_chunks(long)
check("카톡: 200자 넘는 메시지는 줄 단위로 나눠 보냄 (모두 200자 이하 · 최대 6개 · 번호)",
      1 < len(ck) <= AL.KPARTS and all(len(c) <= 200 for c in ck) and ck[0].startswith("(1/") and "앱에서 더 보기" in ck[-1], str([len(c) for c in ck]))
check("카톡: 짧은 알림은 1개 · HTML 태그는 빼고", AL.kakao_chunks("🔴 <b>손절</b> NVDA") == ["🔴 손절 NVDA"])
_sent = []
_k, _n = AL.kakao_send, AL.ntfy_send
AL.kakao_send = lambda s, t: (_sent.append(("kakao", t)), (True, ""))[1]
AL.ntfy_send = lambda tp, t: (_sent.append(("ntfy", t)), (True, ""))[1]
AL.push({"kakao_refresh": "x", "ntfy_topic": "y"}, "a")
AL.push({"ntfy_topic": "y"}, "b")
r0 = AL.push({}, "c")
AL.kakao_send = lambda s, t: (_sent.append(("kakao-fail", t)), (False, "x"))[1]
AL.push({"kakao_refresh": "x", "ntfy_topic": "y"}, "d")
AL.kakao_send, AL.ntfy_send = _k, _n
check("알림 보내는 곳: 카카오톡 우선 · 연결 안 했으면 예전 ntfy · 카톡 실패면 ntfy 로 대신 · 둘 다 없으면 안 보냄",
      _sent == [("kakao", "a"), ("ntfy", "b"), ("kakao-fail", "d"), ("ntfy", "d")] and r0 is False and AL.has_push({"kakao_refresh": "x"}) and not AL.has_push({}), str(_sent))
import bottomfinder.userstore as _US  # noqa: E402
_store = {"dev:abc": {"kakao_state": "S" * 24, "ntfy_topic": "old"}}
_r, _w, _ex, _ks, _au, _g = _US._read, _US._write, AL.kakao_exchange, AL.kakao_send, _US.all_users, _US.get
_US._read = lambda u, f, d=None: dict(_store.get(u, {}))
_US._write = lambda u, f, v: _store.__setitem__(u, v)
_US.all_users = lambda: []
_US.get = lambda *a, **k: {}
AL.kakao_exchange = lambda code: "RT-" + code
AL.kakao_send = lambda s, t: (True, "")
AL.kakao_pending("S" * 24, "dev:abc")
okc = AL.kakao_callback("c1", "S" * 24)
bad = AL.kakao_callback("c2", "Z" * 24)
again = AL.kakao_callback("c1", "S" * 24)    # 사이트가 같은 주소를 두 번 열어도 첫 결과 그대로
_US._read, _US._write, AL.kakao_exchange, AL.kakao_send, _US.all_users, _US.get = _r, _w, _ex, _ks, _au, _g
check("카톡 연결: 카카오에서 돌아올 때 기기를 몰라도 서버가 기억한 요청으로 그 사람에게 저장 · ntfy 끔 · 모르는 요청은 거절",
      okc[0] and _store["dev:abc"].get("kakao_refresh") == "RT-c1" and _store["dev:abc"].get("ntfy_topic") == "" and "kakao_state" not in _store["dev:abc"]
      and not bad[0] and again == okc, f"{okc} {bad} {again} {_store}")
_sv = (AL.kakao_sender, AL._sender_tok, AL._friend_uuid, AL._send_parts, AL.kakao_ready, AL._kaccess)
_calls = []
AL.kakao_ready = lambda: True
AL.kakao_sender = lambda max_age=300: {"kakao_refresh": "SR", "kakao_id": "999"}
AL._sender_tok = lambda snd: "STOK"
AL._kaccess = lambda st_: "MYTOK"
AL._send_parts = lambda url, tok, text, extra=None: (_calls.append((url.split("/api/")[1], tok, (extra or {}).get("receiver_uuids"))) or (True, ""))
AL._friend_uuid = lambda snd, tok, kid: {"111": "U-111"}.get(kid, "")
AL.kakao_send({"kakao_refresh": "R", "kakao_id": "111"}, "a")     # 친구 → 알림 계정이 보냄
AL.kakao_send({"kakao_refresh": "R", "kakao_id": "222"}, "b")     # 친구 아님 → 나와의 채팅
AL.kakao_send({"kakao_refresh": "R"}, "c")                        # 예전 연결(회원번호 없음) → 나와의 채팅
AL.kakao_send({"kakao_refresh": "R", "kakao_id": "999"}, "d")     # 본인이 알림 계정 → 나와의 채팅
(AL.kakao_sender, AL._sender_tok, AL._friend_uuid, AL._send_parts, AL.kakao_ready, AL._kaccess) = _sv
check("카톡: 알림 전용 계정이 있으면 그 계정이 친구에게 1:1 · 친구 아님/예전 연결/본인이면 '나와의 채팅'으로",
      _calls == [("talk/friends/message/default/send", "STOK", '["U-111"]'), ("talk/memo/default/send", "MYTOK", None),
                 ("talk/memo/default/send", "MYTOK", None), ("talk/memo/default/send", "MYTOK", None)], str(_calls))
_tv = (AL.tg_send, AL.kakao_send, AL.ntfy_send)
_sent = []
AL.tg_send = lambda c, t: (_sent.append("tg") or (c != "bad", ""))
AL.kakao_send = lambda s_, t: (_sent.append("kk") or (True, ""))
AL.ntfy_send = lambda tp, t: (_sent.append("nt") or (True, ""))
r1 = AL.push({"telegram_chat": 1, "kakao_refresh": "R"}, "x")
r2 = AL.push({"telegram_chat": "bad", "kakao_refresh": "R"}, "x")
(AL.tg_send, AL.kakao_send, AL.ntfy_send) = _tv
check("텔레그램: 연결했으면 텔레그램 먼저 · 실패하면 카카오톡으로 대신 · 라벨",
      r1 and r2 and _sent == ["tg", "tg", "kk"] and AL.push_label({"telegram_chat": 5, "kakao_refresh": "R"}) == "텔레그램"
      and AL.has_push({"telegram_chat": 5}), str(_sent))
_ch = AL.tg_chunks("\n".join(["가" * 100] * 100))
check("텔레그램: 긴 메시지는 3,900자 이하로 줄 단위 나눔", all(len(c) <= 3900 for c in _ch) and len(_ch) == 3, str([len(c) for c in _ch]))
utc = lambda y, m, d, h, mi: _dt(y, m, d, h, mi, tzinfo=_tz.utc)  # noqa: E731
check("브리핑: 평일 아침 07:30~ · 저녁 18:00~ (한국 시간) · 주말 없음 · 하루 1번",
      BRF.due_briefs({}, {}, utc(2026, 12, 13, 22, 40)) == ["morning"] and BRF.due_briefs({}, {}, utc(2026, 12, 14, 9, 30)) == ["evening"]
      and BRF.due_briefs({}, {}, utc(2026, 12, 12, 9, 30)) == [] and BRF.due_briefs({}, {"evening": "2026-12-14"}, utc(2026, 12, 14, 9, 30)) == [])
check("실시간으로는 속보만 (관심종목 뉴스는 브리핑에)", "news_watch" not in BRF.OPTIONS and "brief_evening" in BRF.OPTIONS)

print()
if FAILS:
    print(f"❌ {len(FAILS)}개 실패: " + ", ".join(FAILS))
    sys.exit(1)
print("✅ 계산 점검 모두 통과")

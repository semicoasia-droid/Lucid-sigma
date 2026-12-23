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
# ── 📲 휴대폰 알림 (ntfy 만) · 브리핑 ──
print("휴대폰 알림 · 브리핑")
from bottomfinder import alerts as AL  # noqa: E402
from bottomfinder import briefing as BRF  # noqa: E402
from datetime import datetime as _dt, timezone as _tz  # noqa: E402
_sent = []
_n = AL.ntfy_send
AL.ntfy_send = lambda tp, t: (_sent.append((tp, t)), (True, ""))[1]
AL.push({"ntfy_topic": "y"}, "b")
r0 = AL.push({}, "c")
r1 = AL.push({"kakao_refresh": "옛 값"}, "d")       # 예전 카카오 연결만 남은 사람 → 보내지 않음 (ntfy 연결 필요)
AL.ntfy_send = _n
check("알림 보내는 곳: ntfy 만 · 연결 안 했으면 안 보냄 · 카카오톡 기능 없음",
      _sent == [("y", "b")] and r0 is False and r1 is False and AL.has_push({"ntfy_topic": "y"}) and not AL.has_push({"kakao_refresh": "x"})
      and not hasattr(AL, "kakao_send"), str(_sent))

import time as _tm  # noqa: E402
import bottomfinder.realtime as _RT  # noqa: E402
_RT._H.update(at=_tm.time(), v={"rt": _tm.time() - 5 * 3600, "job": _tm.time() - 600}); _h1 = _RT.health()
_RT._H.update(at=_tm.time(), v={"rt": _tm.time() - 5 * 3600, "job": _tm.time() - 6 * 3600}); _h2 = _RT.health()
_RT._H.update(at=0, v=None)
# 🌐 브라우저 쪽 코드 점검 (node 가 있을 때만) — 서버 점검(smoke)만으로는 못 잡는 차트 문법 오류 · 설정 맞추기 버그
import os, re as _re, shutil as _sh, subprocess as _sp, tempfile as _tf  # noqa: E401,E402
if _sh.which("node"):
    import numpy as _np  # noqa: E402
    from bottomfinder import tvchart as _TV, ui as _UI  # noqa: E402
    _idx = pd.date_range("2025-01-01", periods=300, freq="D")
    _c = 100 + _np.cumsum(_np.random.default_rng(1).normal(0, 1, 300))
    _px = pd.DataFrame({"open": _c, "high": _c + 1, "low": _c - 1, "close": _c, "volume": 1000.0}, index=_idx)
    _e = pd.DataFrame(index=_idx)
    _bad = []
    for _ex in ({"tfs": ["일"], "watch": [], "menus": []}, {"tfs": ["일"], "watch": [], "menus": [], "coin": "BTC", "dx": {"wait": 1}, "easy": 1}):
        for _pg in (True, False):
            _h = _TV.build(_px, _e, _e, None, key="TEST", tf_name="일", page=_pg, name="t", extra=_ex)
            for _s in _re.findall(r"<script>(.*?)</script>", _h, _re.S):
                with _tf.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as _f:
                    _f.write(_s)
                _r = _sp.run(["node", "--check", _f.name], capture_output=True, text=True, encoding="utf-8")
                os.unlink(_f.name)
                if _r.returncode:
                    _bad.append(_r.stderr[-400:])
    check("🌐 차트 코드 문법 (전체보기 · 작은 차트 · 코인 · 쉬운 화면)", not _bad, "\n".join(_bad))
    _js = _UI._SYNC_JS.replace("export default function", "const SYNC = function") + r"""
const mem = {}; globalThis.localStorage = {getItem: k => k in mem ? mem[k] : null, setItem: (k, v) => { mem[k] = String(v); }};
globalThis.window = {addEventListener() {}};
let pushed = null; const comp = srv => ({data: {keys: ['ls_chart_prefs'], server: srv ? {ls_chart_prefs: srv} : {}}, setTriggerValue: (k, v) => { pushed = JSON.parse(v).v; }});
const K = 'ls_chart_prefs', out = [];
SYNC(comp('A'));                      out.push(mem[K]);          // 처음: 서버 값(A) 받기
mem[K] = 'B'; window.__bfSyncCheck(); out.push(pushed);          // 이 기기에서 B 로 바꿈 → 보냄
SYNC(comp('A'));                      out.push(mem[K]);          // 서버가 아직 예전 값 A → B 유지해야
mem[K] = 'C'; window.__bfSyncCheck();                           // 또 바꿈 C
SYNC(comp('B'));                      out.push(mem[K]);          // 내가 보냈던 B 가 늦게 돌아옴 → C 유지해야
SYNC(comp('C'));                      out.push(mem[K]);
SYNC(comp('Z'));                      out.push(mem[K]);          // 다른 기기에서 Z 로 바꿈 → 받기
console.log(JSON.stringify(out));
"""
    with _tf.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as _f:
        _f.write(_js)
    _r = _sp.run(["node", _f.name], capture_output=True, text=True, encoding="utf-8")
    os.unlink(_f.name)
    check("🌐 기기 사이 차트 설정 맞추기: 방금 바꾼 설정이 예전 서버 값 · 늦게 돌아온 값에 덮이지 않음 · 다른 기기 변경은 받음",
          _r.stdout.strip() == '["A","B","B","C","C","Z"]', _r.stdout + _r.stderr[-300:])
import bottomfinder.tvrating as _TVR  # noqa: E402
_vs = [_TVR.verdict(-0.6, 70, 10)[0], _TVR.verdict(-0.6, 30, 10)[0], _TVR.verdict(0.6, 20, 75)[0], _TVR.verdict(0.3, 20, 20)[0],
       _TVR.verdict(0.0, 65, 0)[0], _TVR.verdict(None, None, None)[0]]
check("🧭 종합 한 줄: 추세와 바닥/고점 점수가 엇갈려도 하나로 (떨어지는 중 바닥 신호 → 나눠서 · 오르는 중 과열 → 일부 챙기기)",
      _vs == ["떨어지는 중 · 바닥 신호", "하락 중 → 지켜보기", "오르는 중 · 과열", "오르는 중", "옆걸음 · 바닥 신호", "방향 없음 → 기다리기"], str(_vs))
check("🩺 알림 감시: 4시간 넘게 안 돌면 '멈춤'",
      _h1["ok"] and not _h2["ok"] and round(_h2["age_h"]) == 5, f"{_h1} {_h2}")
import bottomfinder.derivs as DXM  # noqa: E402
_px = pd.DataFrame({"close": [100.0, 101, 102, 103, 104]}, index=pd.date_range("2026-01-01", periods=5, freq="h"))
_al = DXM.align({"oi": pd.Series([10.0, 12, 15], index=pd.date_range("2026-01-01 02:00", periods=3, freq="h")),
                 "fr": pd.Series([0.01], index=[pd.Timestamp("2026-01-01 00:30")])}, _px)
check("코인 파생: 차트 봉 시각에 맞춤 · 받기 전 구간은 빼고 [시작 위치, 값] · 펀딩비는 직전 값 유지",
      _al["oi"] == [2, [10.0, 12.0, 15.0]] and _al["fr"] == [1, [0.01, 0.01, 0.01, 0.01]] and DXM.align({"none": True}, _px) == {"none": 1}
      and DXM.coin_of("BTC-USD") == "BTC" and DXM.coin_of("AAPL") is None, str(_al))
utc = lambda y, m, d, h, mi: _dt(y, m, d, h, mi, tzinfo=_tz.utc)  # noqa: E731
check("브리핑: 매일 아침 07:30~ · 저녁 18:00~ (한국 시간) · 주말 포함 · 낮엔 없음 · 하루 1번",
      BRF.due_briefs({}, {}, utc(2026, 12, 13, 22, 40)) == ["morning"] and BRF.due_briefs({}, {}, utc(2026, 12, 14, 9, 30)) == ["evening"]
      and BRF.due_briefs({}, {}, utc(2026, 12, 12, 9, 30)) == ["evening"] and BRF.due_briefs({}, {}, utc(2026, 12, 12, 4, 0)) == []
      and "주말" in BRF.brief_parts.__code__.co_consts.__repr__() and BRF.due_briefs({}, {"evening": "2026-12-14"}, utc(2026, 12, 14, 9, 30)) == [])
check("실시간으로는 속보만 (관심종목 뉴스는 브리핑에)", "news_watch" not in BRF.OPTIONS and "brief_evening" in BRF.OPTIONS)

# --- 이번 버그 수정 점검 ---
from bottomfinder import technical as TQ  # noqa: E402
_d = pd.date_range("2026-11-02", "2026-11-20", freq="B")          # 11/6 · 11/13 · 11/20 = 금요일
_w = pd.Series([10.0, 20.0, 30.0], index=pd.to_datetime(["2026-11-06", "2026-11-13", "2026-11-20"]))
_h = TQ._last_done_week(_w, _d)
check("주봉 RSI: 월~목은 지난주 값 · 금요일도 지난주 값 (이번 주 값은 다음 주부터 · 미래 정보 없음)",
      _h[pd.Timestamp("2026-11-16")] == 20.0 and _h[pd.Timestamp("2026-11-13")] == 10.0 and _h[pd.Timestamp("2026-11-19")] == 20.0
      and pd.isna(_h[pd.Timestamp("2026-11-05")]), str(_h.to_dict()))
from bottomfinder import scoring as SQ  # noqa: E402
_px = pd.DataFrame({"close": 100.0}, index=pd.date_range("2024-01-01", periods=400, freq="B"))
_eps = pd.Series([5.0, -2.0], index=[pd.Timestamp("2023-06-01"), pd.Timestamp("2025-06-01")])
check("적자 전환 회사: PER 적정가 계산 안 함 (음수 적정가 · '아주 쌈' 오판 방지)", SQ.pe_band_from_eps(_eps, _px) is None)
import json, subprocess, time  # noqa: E401,E402
from bottomfinder import swr as SWQ  # noqa: E402
_old = dict(SWQ._store); SWQ._store.clear()  # noqa: SLF001
for _i in range(SWQ.MAX_KEYS + 50):
    SWQ._store[("t", _i)] = (time.time() - _i, _i)  # noqa: SLF001
SWQ._trim()  # noqa: SLF001
check("공용 캐시: 개수가 넘치면 오래된 것부터 지움 (메모리 무한 증가 방지)", len(SWQ._store) == SWQ.MAX_KEYS and ("t", 0) in SWQ._store)  # noqa: SLF001
SWQ._store.clear(); SWQ._store.update(_old)  # noqa: SLF001
_nem = subprocess.run(["node", "-e", __import__("bottomfinder.noemo", fromlist=["CORE"]).CORE
                       + "\nconst f=t=>t.replace(RX,m=>{const e=m.trimEnd();return KEEP.has(e)?m:''});"
                       + "console.log(JSON.stringify([f('⚡ 단타'),f('🇺🇸 미국'),f('🟢 매수'),f('바닥 61 🔥'),f('★ 관심'),f('합계 ✕'),f('₿ 코인')]))"],
                      capture_output=True, text=True, encoding="utf-8")
check("화면 이모지 정리: 장식 이모지·국기는 빼고 상태 점(🟢)·★·✕ 는 남김",
      _nem.stdout.strip() == json.dumps(["단타", "미국", "🟢 매수", "바닥 61 ", "★ 관심", "합계 ✕", "코인"], ensure_ascii=False, separators=(",", ":")), _nem.stdout + _nem.stderr)

# ── 🇺🇸 갭 상승 이어가기 (us_gap) — 가짜 1분봉 · 일봉 ──
print("미국 갭 상승 이어가기")
from bottomfinder import us_gap as UG  # noqa: E402
_gd = pd.Timestamp("2026-11-16")
_gdl = pd.DataFrame({"open": 100.0, "high": 102.0, "low": 98.0, "close": 100.0, "volume": 1e6}, index=pd.bdate_range("2026-10-01", "2026-11-13"))  # ATR 4 · 어제 종가 100


def _g1m(o, c1030, after):
    """09:30~15:59: 09:30 시가 o → 10:29 종가 c1030 → 이후 after 로 직선."""
    idx = pd.date_range("2026-11-16 09:30", "2026-11-16 15:59", freq="1min")
    px = np.r_[np.linspace(o, c1030, 60), np.linspace(after[0], after[1], len(idx) - 60)]
    return pd.DataFrame({"open": px, "high": px + 0.01, "low": px - 0.01, "close": px, "volume": 1e5}, index=idx)


def _gdaily(o, nxt):
    d = _gdl.copy()
    d.loc[_gd] = [o, o + 5, o - 1, o + 2, 2e6]
    for i, (hi, lo, cl) in enumerate(nxt):
        d.loc[_gd + pd.offsets.BDay(i + 1)] = [cl, hi, lo, cl, 1e6]
    return d.sort_index()


_gfr = {"SPY": {"m1": _g1m(100, 101, (101, 101)), "daily": _gdaily(100, [])},
        "AAA": {"m1": _g1m(103, 106, (106, 107)), "daily": _gdaily(103, [(108, 105, 107)] * 3)},   # 갭 +3% · 10:30 까지 +3 (ATR 4 의 0.75배)
        "BBB": {"m1": _g1m(101, 104, (104, 104)), "daily": _gdaily(101, [])},                     # 갭 +1% → 탈락
        "CCC": {"m1": _g1m(103, 104, (104, 104)), "daily": _gdaily(103, [])}}                     # 갭 +3% 지만 +1 (0.25배) → 탈락
_gs = UG.pick_day(_gd, _gfr)
check("갭 2% 이상 + 10:30 까지 ATR 0.6배 넘게 오른 종목만 (AAA)", [p["t"] for p in _gs["picks"]] == ["AAA"], str(_gs["cands"]))
_gt = UG.trade("AAA", _gfr["AAA"]["m1"], _gfr["AAA"]["daily"], _gd, 4.0)
check("손절·목표 안 걸리면 3거래일 뒤 종가 매도", _gt["out"] == "TIME" and _gt["sell"] == 107 and _gt["sell_ts"].startswith("2026-11-19"), str(_gt))
_gt2 = UG.trade("AAA", _gfr["AAA"]["m1"], _gdaily(103, [(108, 100, 105)]), _gd, 4.0)
check("다음 날 저가가 손절(매수가 − 1 ATR) 아래면 손절가 매도", _gt2["out"] == "STOP" and abs(_gt2["sell"] - (_gt2["buy"] - 4)) < 1e-6, str(_gt2))
_gt3 = UG.trade("AAA", _gfr["AAA"]["m1"], _gdaily(103, [(107, 105, 106)]), _gd, 4.0)
check("3일이 안 지났으면 보유 중", _gt3["out"] == "OPEN", str(_gt3))
_gfr2 = {**_gfr, "SPY": {"m1": _g1m(100, 99, (99, 99)), "daily": _gdaily(100, [])}}
check("SPY 가 10:30 에 시가 아래면 쉼", UG.pick_day(_gd, _gfr2)["picks"] == [])

# ── 🇰🇷 하락 출발 반등 (kr_gapdn) — 가짜 일봉 ──
print("한국 깊은 하락 출발 반등")
from bottomfinder import kr_gapdn as KG  # noqa: E402
_kd = pd.Timestamp("2026-11-16")


def _kdaily(o, h, c, y_close=97.0, trend=100.0):
    """250일 동안 종가 90→trend 직선 (200일선 아래로 어제 종가 유지) · 하루 범위 ±2 (ATR≈4) · 어제 종가 y_close · 오늘 (o, h, c)."""
    idx = pd.bdate_range(end=_kd - pd.offsets.BDay(1), periods=250)
    cl = np.linspace(80, trend, 250)
    cl[-1] = y_close
    d = pd.DataFrame({"open": cl, "high": cl + 2, "low": cl - 2, "close": cl, "volume": 1e6}, index=idx)
    d.loc[_kd] = [o, h, min(o, c) - 1, c, 1e6]
    return d * [100, 100, 100, 100, 1]          # 가격 ×100 (1,000원 이상 조건)


# 어제 종가 97 (그제 ~100 → 어제 -3% ≈ -0.75 ATR) · 오늘 시가 91 (-6.2% ≈ -1.46 ATR) → 깊은 하락 출발
_kfr = {"AAA.KS": _kdaily(91, 99, 96), "BBB.KS": _kdaily(96.5, 97, 96),            # BBB: 시가 -0.5% → 탈락
        "DDD.KS": _kdaily(95, 97, 96)}                                               # DDD: 시가 -2% (≈ -0.5 ATR) → 1 ATR 안 넘어 탈락
_ks = KG.pick_day(_kd, _kfr)
check("시가가 1.25 ATR 넘게 하락 출발 · 어제도 하락한 종목만 (AAA)", [p["t"] for p in _ks["picks"]] == ["AAA.KS"], str(_ks["cands"]))
_kbz = _kdaily(90, 99, 96)
_kbz.iloc[-2, _kbz.columns.get_loc("volume")] = 4e6                                   # 어제 거래가 평소의 몇 배 → 더 깊어도 안 삼
check("어제 거래가 평소의 1.2배를 넘으면 안 삼", [p["t"] for p in KG.pick_day(_kd, {**_kfr, "ZZZ.KS": _kbz})["picks"]] == ["AAA.KS"])
_kfr2 = {**_kfr, "CCC.KS": _kdaily(88, 95, 93, trend=120.0)}                         # CCC: 200일선 아래지만 더 깊게(-1.3 ATR) 빠짐
_ks2 = KG.pick_day(_kd, _kfr2)
check("200일선 상관없이 가장 깊게 빠진 1종목 (CCC)", [p["t"] for p in _ks2["picks"]] == ["CCC.KS"], str(_ks2["cands"]))
_kt = KG.trade("AAA.KS", _kfr["AAA.KS"], _kd, 400.0)
check("고가가 시가 + 1.5 ATR 넘으면 목표가 매도", _kt["out"] == "TARGET" and abs(_kt["sell"] - 9700) < 1e-6, str(_kt))
_kts = KG.trade("AAA.KS", _kdaily(92, 99, 85), _kd, 400.0)
check("저가가 시가 − 1.5 ATR 아래면 손절 (목표도 닿았어도 손절 먼저)", _kts["out"] == "STOP" and abs(_kts["sell"] - 8600) < 1e-6, str(_kts))
_kt2 = KG.trade("AAA.KS", _kdaily(92, 95, 94), _kd, 400.0)
check("목표 · 손절 둘 다 아니면 종가 매도", _kt2["out"] == "TIME" and _kt2["sell"] == 9400, str(_kt2))
_kt3 = KG.trade("AAA.KS", _kdaily(92, 95, 94), _kd, 400.0, done=False)
check("장중이면 보유 중", _kt3["out"] == "OPEN", str(_kt3))
_kl = _kdaily(75, 76, 67.95)                                                         # 종가 = 저가 = 어제보다 −30% → 하한가에 묶임
_kl.loc[_kd, "low"] = 6795.0
_klx = {**KG.trade("AAA.KS", _kl, _kd, 1000.0), "out": "TIME", "sell": 6795.0}
check("하한가에 묶이고 아직 안 풀렸으면 보유 중", KG.unlock(_klx, _kl)["out"] == "OPEN")
_kl.loc[_kd + pd.Timedelta(days=1)] = [4757.0, 4757.0, 4757.0, 4757.0, 1e4]          # 다음 날도 종일 하한가
_kl.loc[_kd + pd.Timedelta(days=2)] = [4000.0, 4500.0, 3900.0, 4400.0, 1e6]          # 풀림 → 시가 4000
_ku = KG.unlock(_klx, _kl)
check("하한가가 풀린 첫날 시가에 매도", _ku["sell"] == 4000.0 and _ku["sell_ts"][:10] == "2026-11-18" and _ku["late"], str(_ku))
check("보통 날 종가 매도는 그대로", KG.unlock(_kt2, _kfr["AAA.KS"]) == _kt2)
check("하한가 근처에서 시작하면 안 사고 다음 종목", [p["t"] for p in KG.pick_day(_kd, {**_kfr, "LLL.KS": _kdaily(68.5, 70, 69)})["picks"]] == ["AAA.KS"])
check("모의 투자 행: 손절은 STOP", KG.sim_row(_kts)["out"] == "STOP" and KG.sim_row(_kt)["out"] == "T1")

# ── 코인 새벽 상승 (cr_mom) — 가짜 5분봉 ──
print("코인 새벽 상승 이어가기")
from bottomfinder import cr_mom as CM  # noqa: E402
_cd = pd.Timestamp("2026-11-16")


def _cm5(rise, after, vol_today=2.0):
    """지난 20일 평평 100 · 오늘 00:00→16:00 100→100+rise · 16:00 이후 after 로 직선 · 오늘 거래량 배수."""
    idx = pd.date_range(_cd - pd.Timedelta(days=20), _cd + pd.Timedelta(hours=23, minutes=55), freq="5min")
    px = np.full(len(idx), 100.0)
    vol = np.full(len(idx), 1000.0)
    t = (idx >= _cd) & (idx < _cd + pd.Timedelta(hours=16))
    px[t] = np.linspace(100, 100 + rise, t.sum())
    vol[idx >= _cd] *= vol_today
    a = idx >= _cd + pd.Timedelta(hours=16)
    px[a] = np.linspace(after[0], after[1], a.sum())
    return pd.DataFrame({"open": px, "high": px + 0.05, "low": px - 0.05, "close": px, "volume": vol}, index=idx)


_cdl = pd.DataFrame({"open": np.linspace(80, 100, 80), "high": np.linspace(80, 100, 80) + 2, "low": np.linspace(80, 100, 80) - 2,
                     "close": np.linspace(80, 100, 80), "volume": 1e6}, index=pd.date_range(end=_cd - pd.Timedelta(days=1), periods=80))  # ATR≈4 · 50일선 위
_cfr = {"AAA": {"m5": _cm5(5, (105, 110)), "daily": _cdl},          # +5 (≈1.25 ATR) → 통과 · 이후 110 → 목표 109 닿음
        "BBB": {"m5": _cm5(2, (102, 102)), "daily": _cdl}}          # +2 (0.5 ATR) → 탈락
_cs = CM.pick_day(_cd, _cfr)
check("UTC 16:00 까지 1 ATR 넘게 오른 코인만 (AAA)", [p["t"] for p in _cs["picks"]] == ["AAA"], str(_cs["cands"]))
_ct = CM.trade("AAA", _cfr["AAA"]["m5"], _cd, _cs["picks"][0]["atr"])
check("8시간 안에 +1 ATR 닿으면 목표가 매도", _ct["out"] == "TARGET" and _ct["sell"] >= _ct["tgt"], str(_ct))
_ct2 = CM.trade("AAA", _cm5(5, (105, 105.5)), _cd, 4.0)
check("못 닿으면 8시간 뒤(UTC 24:00) 매도", _ct2["out"] == "TIME" and _ct2["sell_ts"] == "2026-11-17 00:00", str(_ct2))

# ── 세 규칙 한 계좌 (combo) ──
print("세 규칙 한 계좌")
from bottomfinder import combo as CB  # noqa: E402
_T = pd.Timestamp
_rs = [(_T("2026-01-01 00:00"), _T("2026-01-01 06:00"), 10.0, "kr", "A", False),
       (_T("2026-01-01 16:00"), _T("2026-01-02 00:00"), -10.0, "crypto", "B", False)]
_a = CB.account(_rs, {"kr": 0.5, "crypto": 0.5})
check("비중 1/2: +10% 뒤 −10% → 1.05 × 0.9475", abs(_a["tot"] - (1.05 * (1 - 0.05 * 1.05 / 1.05) - 1)) < 1e-9 and abs(_a["tot"] - (1.05 - 0.0525 - 1)) < 1e-9, str(_a))
_rs2 = [(_T("2026-01-01 00:00"), _T("2026-01-03 00:00"), 10.0, "us", "A", False),
        (_T("2026-01-01 12:00"), _T("2026-01-01 18:00"), 10.0, "kr", "B", False)]
_a2 = CB.account(_rs2, {"us": 1.0, "kr": 1.0})
check("빚 없음: 돈이 다 묶여 있으면 그 신호는 못 삼", _a2["n"] == 1 and abs(_a2["tot"] - 0.10) < 1e-9, str(_a2))

# ── 야후 일봉의 빠진 날 메우기 (2026-12-22 미국 전 종목 종가가 비어 와 '오늘 등락률'이 이틀치로 나온 일) ──
print("빠진 날 메우기 · 관심종목 등수")
from bottomfinder import daygap as DG, watchrank as WR, watchnotes as WN  # noqa: E402
_gi = pd.to_datetime(["2026-12-17", "2026-12-18", "2026-12-21", "2026-12-23"])
_gd = pd.DataFrame({k: [100.0, 101.0, 110.0, 104.0] for k in ("open", "high", "low", "close")} | {"volume": [1.0] * 4}, index=_gi)
_dd0, _ff0 = DG.done_days, DG._fetch
DG.done_days = lambda m: list(pd.to_datetime(["2026-12-18", "2026-12-21", "2026-12-22"]))
DG._fetch = lambda t, m, days: {d: {"open": 105.0, "high": 106.0, "low": 102.0, "close": 103.0, "volume": 5.0} for d in days}
_gr = DG.repair("TESTX", _gd)
check("빠진 12-22 이 들어가고 순서가 맞음", [str(x.date())[8:] for x in _gr.index] == ["17", "18", "21", "22", "23"] and _gr["close"].iloc[-2] == 103.0, str(_gr))
check("원래 있던 날은 그대로", _gr.loc["2026-12-23", "close"] == 104.0 and len(DG.repair("TESTX", _gr)) == 5)
DG._fetch = lambda *a: (_ for _ in ()).throw(RuntimeError("x"))
check("메우다 실패하면 받은 그대로", DG.repair("TESTY", _gd).equals(_gd))
check("코인 · 환율은 건드리지 않음", DG.repair("BTC-USD", _gd).equals(_gd) and DG.repair("KRW=X", _gd).equals(_gd))
DG.done_days, DG._fetch = _dd0, _ff0


def _b(**k):
    return {"buy": {**dict(mk="us", price=100, ema200=80, ema50=90, e50_up20=True, d20=0.5, rs6=.2, ibs=.5, near=-5, bsig=False, bs=10), **k}}


_ws = {"P": _b(d20=-2.5, ibs=.1), "B": _b(ema200=120, near=-30, bsig=True), "W": _b(ema200=120, near=-10, bsig=True), "L": _b(), "C": _b(mk="crypto", d20=-3, ibs=0), "N": None}
_wr = WR.rank(_ws, list(_ws))
check("깊은 눌림 → 바닥 신호 → 약한 신호 → 나머지, 자료 없으면 등수 없음", [_wr[k] for k in "PBWN"] == [1, 2, 3, None] and WR.group(_ws["C"]) not in WR.OK, str(_wr))
from bottomfinder import data as _D  # noqa: E402
check("코인 야후 이름: TON · SUI 는 번호 붙은 진짜로, BTC 는 그대로, 되돌리면 같음",
      _D.yh("SUI-USD") == "SUI20947-USD" and _D.yh_back("GRAM-USD") == "GRAM-USD" and _D.yh_back("GRAM-USD", ["TON-USD"]) == "TON-USD" and _D.yh("BTC-USD") == "BTC-USD" and all(_D.yh_back(v, [k]) == k for k, v in _D.COIN_YH.items()))
check("-USD 는 모두 코인", _D.market_of("HYPE-USD") == "crypto" and _D.market_of("USD") == "us" and _D.market_of("BRK-B") == "us")
check("평소의 2배 넘게 떨어지면 알림", [x[1] for x in WN.notes({"atrp": 3}, -6.1)] == ["급락"] and WN.notes({"atrp": 3}, 5.9) == [])

print()
if FAILS:
    print(f"❌ {len(FAILS)}개 실패: " + ", ".join(FAILS))
    sys.exit(1)
print("✅ 계산 점검 모두 통과")

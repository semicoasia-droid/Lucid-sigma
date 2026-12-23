"""올리기 전 자동 점검 — 모든 메뉴·탭을 실제로 한 번씩 그려 보고 오류가 나는 화면을 찾는다.

    .venv\\Scripts\\python.exe -X utf8 -W ignore smoke_test.py          # 전체
    .venv\\Scripts\\python.exe -X utf8 -W ignore smoke_test.py 단타 차트  # 이름에 해당 글자가 든 항목만

1) 모든 .py 파일 문법 검사  2) 화면마다 Streamlit AppTest 로 실행 → 예외 · st.error · '오류/실패' 경고를 모아 보고.
--ci 를 붙이면 깃허브 서버용 (바깥 자료가 막혀 비는 건 무시하고 코드 오류만 실패).
끝 줄이 "점검 통과" 면 OK, 아니면 종료 코드 1.
"""
from __future__ import annotations

import py_compile
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BAD_ERR = re.compile(r"오류|실패|못했|찾을 수 없|받지 못한|Error|Exception|not defined|has no attribute")
BAD_WARN = re.compile(r"오류|Error|Exception|Traceback|not defined|has no attribute")
# --ci (깃허브 서버): 바깥 자료가 막혀 '데이터 없음' 이 나는 건 코드 문제가 아니므로 빼고, 코드가 깨진 것만 실패로 본다
CODE_ERR = re.compile(r"불러오지 못했습니다|not defined|has no attribute|Traceback|SyntaxError|TypeError|KeyError|IndexError|AttributeError|NameError|ValueError|ImportError|ModuleNotFoundError|UnboundLocalError|ZeroDivisionError")
CI = "--ci" in sys.argv

# (이름, 세션 값) — page = 메뉴, ticker = 종목, dt_tab = 단타 안의 탭
CASES = [
    ("홈", {"page": "🏠 홈"}),
    ("분석 · 미국", {"page": "종목 분석", "ticker": "AAPL"}),
    ("분석 · 한국", {"page": "종목 분석", "ticker": "005930.KS"}),
    ("분석 · 코인", {"page": "종목 분석", "ticker": "BTC-USD"}),
    ("차트 · 미국", {"page": "📉 차트", "ticker": "NVDA"}),
    ("차트 · 한국", {"page": "📉 차트", "ticker": "000660.KS"}),
    ("차트 · 코인 (선물 지표)", {"page": "📉 차트", "ticker": "BTC-USD"}),
    ("단타 · 자동매매", {"page": "⚡ 단타", "dt_tab": ":material/smart_toy: 자동매매"}),
    ("단타 · 실시간 시그널", {"page": "⚡ 단타", "dt_tab": ":material/bolt: 실시간 시그널"}),
    ("단타 · 스윙 시그널", {"page": "⚡ 단타", "dt_tab": ":material/date_range: 스윙 시그널"}),
    ("단타 · 성과 분석", {"page": "⚡ 단타", "dt_tab": ":material/monitoring: 성과 분석"}),
    ("단타 · 모의투자", {"page": "⚡ 단타", "dt_tab": ":material/account_balance_wallet: 모의투자"}),
    ("뉴스", {"page": "📡 실시간 뉴스"}),
    ("관심종목", {"page": "⭐ 관심종목"}),
    ("시가총액", {"page": "🏆 시가총액"}),
    ("모멘텀", {"page": "🚀 모멘텀"}),
    ("바닥권 종목", {"page": "🔥 바닥권 종목"}),
    ("종목 비교", {"page": "⚖️ 종목 비교"}),
    ("종목 비교 · 목록에 없는 종목", {"page": "⚖️ 종목 비교", "cmp_sel": ["TSLA", "035420.KS", "ETH-USD"]}),
    ("일정", {"page": "📅 일정"}),
    ("매크로·심리", {"page": "매크로·심리"}),
    ("스마트머니", {"page": "스마트머니"}),
    ("설정", {"page": "⚙️ 설정"}),
]


def compile_all() -> list[str]:
    bad = []
    for p in [ROOT / "app.py", *sorted((ROOT / "bottomfinder").rglob("*.py"))]:
        try:
            py_compile.compile(str(p), doraise=True)
        except py_compile.PyCompileError as e:
            bad.append(f"{p.relative_to(ROOT)}: {e.msg.strip().splitlines()[-1]}")
    return bad


def run_case(name: str, state: dict) -> list[str]:
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=240)
    for k, v in state.items():
        at.session_state[k] = v
    try:
        at.run()
    except Exception as e:  # noqa: BLE001 — 시간 초과 등
        return [f"실행 실패: {type(e).__name__}: {e}"[:300]]
    probs = [f"예외: {x.value}"[:300] for x in at.exception]
    err_rx, warn_rx = (CODE_ERR, CODE_ERR) if CI else (BAD_ERR, BAD_WARN)
    probs += [f"오류 표시: {x.value}"[:300] for x in at.error if err_rx.search(str(x.value))]   # 빨간 '신호' 상자는 제외
    probs += [f"경고: {x.value}"[:300] for x in at.warning if warn_rx.search(str(x.value))]
    return probs


def main(argv: list[str]) -> int:
    t0 = time.time()
    bad = compile_all()
    print("문법 검사:", "통과" if not bad else f"{len(bad)}개 실패")
    for b in bad:
        print("  ✗", b)
    argv = [a for a in argv if not a.startswith("--")]
    cases = [c for c in CASES if not argv or any(a in c[0] for a in argv)]
    fails = 0
    for name, state in cases:
        t = time.time()
        probs = run_case(name, state)
        fails += bool(probs)
        print(f"{'✗' if probs else '✓'} {name}  ({time.time() - t:.0f}초)")
        for p in probs:
            print("    ", p.replace("\n", " "))
    ok = not bad and not fails
    print(f"\n{'점검 통과' if ok else f'점검 실패: 화면 {fails}개 · 문법 {len(bad)}개'}  ({time.time() - t0:.0f}초)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

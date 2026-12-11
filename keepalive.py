"""사이트 깨워 두기 + 열림 확인 — GitHub Actions(keepalive.yml)가 30분마다 실행.

무료 서버(Streamlit Community Cloud)는 한동안 아무도 안 들어오면 잠들어, 다음 사람이 처음 열 때 1분 가까이 기다려야 한다.
진짜 브라우저(크롬, 화면 없이)로 사이트를 열어
  1) 잠들어 있으면 'Yes, get this app back up!' 을 눌러 깨우고
  2) 홈 화면이 실제로 뜨는지 · 빨간 오류 상자가 없는지 확인한 뒤
  3) 몇몇 무거운 화면을 미리 한 번씩 열어 서버 캐시를 데워 둔다 (가족이 열 때 바로 보이게).
결과는 JSON 파일로 저장 → python -m bottomfinder.health --notify --site <파일> 이 이어서 고장 알림에 쓴다.

실행:  pip install playwright && python -m playwright install --with-deps chromium
       python keepalive.py --out site_status.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time

URL = "https://lucid-sigma.streamlit.app/"
APP = URL + "~/+/"
READY = "오늘의 시장 한눈에"
WARM_PAGES = ["스마트머니", "📅  일정 · 공모주", "🏆  시가총액 · 히트맵", "⚡  단타", "매크로 · 시장 체력", "뉴스 · 속보"]   # 메뉴 이름의 마지막 낱말로 찾음 (이름 바꾸면 여기도)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site_status.json")
    ap.add_argument("--no-warm", action="store_true")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    from playwright.sync_api import sync_playwright

    res = {"ok": False, "woke": False, "detail": "", "error": "", "ms": 0, "warm": {}}
    t0 = time.time()
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 1280, "height": 900}, locale="ko-KR")
        try:
            # 1) 바깥 주소 — 잠든 경우 깨우기 버튼이 여기에 뜬다
            pg.goto(URL, wait_until="domcontentloaded", timeout=90_000)
            try:
                btn = pg.get_by_role("button", name=re.compile(r"get this app back up", re.I))
                btn.wait_for(state="visible", timeout=15_000)
                btn.click()
                res["woke"] = True
                print("잠들어 있어서 깨움")
                pg.wait_for_timeout(5_000)
            except Exception:  # noqa: BLE001
                pass
            # 2) 앱 본문 주소에서 홈이 뜨는지
            pg.goto(APP, wait_until="domcontentloaded", timeout=120_000)
            pg.get_by_text(READY).first.wait_for(timeout=240_000)
            pg.wait_for_timeout(3_000)
            n_err = pg.locator('[data-testid="stException"]').count()
            res["ms"] = int((time.time() - t0) * 1000)
            if n_err:
                res["error"] = f"홈 화면에 오류 상자 {n_err}개: " + pg.locator('[data-testid="stException"]').first.inner_text()[:150]
            else:
                res["ok"] = True
                res["detail"] = f"홈 {res['ms'] / 1000:.0f}초 만에 열림" + (" (잠든 상태에서 깨움)" if res["woke"] else "")
            # 3) 무거운 화면 미리 데우기 (실패해도 '사이트 열림'은 그대로)
            if res["ok"] and not args.no_warm:
                for label in WARM_PAGES:
                    t1 = time.time()
                    try:
                        pg.locator('[data-testid="stSidebar"] [role="radiogroup"] label').filter(has_text=label.split()[-1]).first.click(timeout=15_000)
                        pg.wait_for_timeout(1_500)
                        pg.wait_for_function("() => !document.querySelector('[data-testid=\"stStatusWidgetRunningIcon\"]')",
                                             timeout=90_000)
                        errs = pg.locator('[data-testid="stException"]').count()
                        res["warm"][label] = {"s": round(time.time() - t1, 1), "errors": errs}
                        if errs:
                            res["ok"] = False
                            res["error"] = f"'{label.strip()}' 화면에 오류 상자: " + \
                                pg.locator('[data-testid="stException"]').first.inner_text()[:150]
                    except Exception as e:  # noqa: BLE001
                        res["warm"][label] = {"s": round(time.time() - t1, 1), "error": str(e)[:80]}
        except Exception as e:  # noqa: BLE001
            res["ms"] = int((time.time() - t0) * 1000)
            res["error"] = f"{type(e).__name__}: {str(e)[:150]}"
        finally:
            br.close()
    print(json.dumps(res, ensure_ascii=False, indent=1))
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

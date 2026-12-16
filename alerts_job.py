"""서버 알림 작업 — GitHub Actions 가 30분마다 실행 (PC 가 꺼져 있어도 알림).

모든 사용자의 관심종목·포트폴리오·알림 규칙을 Supabase 에서 읽어 계산하고, 새로 생긴 신호와 소식(속보 · 브리핑)을 각자의 휴대폰(ntfy)으로 보낸다.
필요한 환경변수 (GitHub 저장소 → Settings → Secrets and variables → Actions):
  SUPABASE_URL         https://xxxx.supabase.co
  SUPABASE_KEY         secret(service_role) 키
  NTFY_TOPIC           (선택) Supabase 없이 쓸 때 받을 ntfy 주제
Supabase 설정이 없으면 이 PC 의 파일(watchlist.json·portfolio.json·alert_rules.json)을 읽는다.

실행:  python alerts_job.py            (전체)
       python alerts_job.py --test     (각 사용자에게 테스트 메시지만 보냄)
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import traceback

from bottomfinder import alerts as A
from bottomfinder import userstore as US
from bottomfinder import watchlist as W


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="휴대폰 테스트 메시지만 보내기")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    W.configure_supabase(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
    if not args.test and os.getenv("SUPABASE_URL"):
        from bottomfinder import realtime as RT
        if RT.alive():
            print("[알림 작업] 사이트 서버의 실시간 감시(1분마다)가 돌고 있어 이번 차례는 건너뜀 (중복 방지)")
            return 0
    users = US.all_users()
    print(f"[알림 작업] 사용자 {len(users)}명 · 휴대폰 알림 연결 {sum(1 for u in users if A.has_push(u.get('settings')))}명 (카카오톡 {sum(1 for u in users if (u.get('settings') or {}).get('kakao_refresh'))}명)")
    t0, total = time.time(), 0
    for u in users:
        email = u.get("email") or W.LOCAL
        W.set_user(None if email == W.LOCAL else email)
        cfg = u.setdefault("settings", {})
        if not cfg.get("ntfy_topic") and os.getenv("NTFY_TOPIC") and email == W.LOCAL:
            cfg["ntfy_topic"] = os.getenv("NTFY_TOPIC")
        if not A.has_push(cfg):
            print(f"- {email[:3]}***: 휴대폰 알림 미연결 → 건너뜀")
            continue
        if args.test:
            ok = A.push(cfg, "✅ <b>Lucid-sigma 서버 알림 테스트</b>\nGitHub Actions 에서 보낸 메시지입니다. PC 를 꺼도 알림이 옵니다.")
            print(f"- {email[:3]}***: 테스트 {'성공' if ok else '실패'}")
            continue
        try:
            fired = A.run_for_current_user(u, send=True)
            total += len(fired)
            print(f"- {email[:3]}***: 새 알림 {len(fired)}건")
        except Exception as e:  # noqa: BLE001
            print(f"- {email[:3]}***: 오류 {e}")
            traceback.print_exc(limit=2)
        try:   # 📰 속보 · 관심종목 뉴스 · 아침 브리핑 · 장 마감 요약 (briefing.py)
            from bottomfinder import briefing as BR
            stt = US._read(W.current_user(), "news_state", {}) or {}  # noqa: SLF001  (못 읽으면 오류 → 이번엔 건너뜀: 빈 상태로 보내면 중복 발송)
            n = BR.run_for_user(u.get("settings") or {}, u.get("watchlist") if "watchlist" in u else W.load(),
                                lambda text: A.push(cfg, text), stt)
            US.put("news_state", stt)
            total += n
            print(f"  소식 {n}건")
        except Exception as e:  # noqa: BLE001
            print(f"  소식 오류 {e}")
        try:   # 📅 며칠 보유 — 한국 K1 신호 · 비트코인 200일선 (multiday.py)
            from bottomfinder import multiday as MD
            stt = US._read(W.current_user(), "md_state", {}) or {}  # noqa: SLF001  (못 읽으면 오류 → 이번엔 건너뜀: 빈 상태로 보내면 중복 발송)
            n = MD.run_for_user(u.get("settings") or {}, lambda text: A.push(cfg, text), stt)
            US.put("md_state", stt)
            total += n
            print(f"  며칠 보유 {n}건")
        except Exception as e:  # noqa: BLE001
            print(f"  며칠 보유 오류 {e}")
    print(f"[완료] 알림 {total}건 · {time.time() - t0:.0f}초")
    try:   # 🩺 '알림 감시가 마지막으로 돈 시각' — 앱이 오래 멈췄는지 알아보는 데 씀 (realtime.health)
        US._write("sys:rt", "job_beat", time.time())  # noqa: SLF001
    except Exception:  # noqa: BLE001
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

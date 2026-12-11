"""서버 알림 작업 — GitHub Actions 가 30분마다 실행 (PC 가 꺼져 있어도 알림).

모든 사용자의 관심종목·포트폴리오·알림 규칙을 Supabase 에서 읽어 계산하고, 새로 생긴 신호만 텔레그램으로 보낸다.
필요한 환경변수 (GitHub 저장소 → Settings → Secrets and variables → Actions):
  TELEGRAM_BOT_TOKEN   텔레그램 봇 토큰
  SUPABASE_URL         https://xxxx.supabase.co
  SUPABASE_KEY         secret(service_role) 키
  TELEGRAM_CHAT_ID     (선택) Supabase 없이 쓸 때 받을 채팅 ID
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
    ap.add_argument("--test", action="store_true", help="텔레그램 테스트 메시지만 보내기")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    W.configure_supabase(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
    users = US.all_users()
    print(f"[알림 작업] 사용자 {len(users)}명 · 텔레그램 봇 {'있음' if A.bot_token() else '없음(보내지 않음)'}")
    t0, total = time.time(), 0
    for u in users:
        email = u.get("email") or W.LOCAL
        W.set_user(None if email == W.LOCAL else email)
        cfg = u.setdefault("settings", {})
        chat = cfg.get("telegram_chat_id") or (os.getenv("TELEGRAM_CHAT_ID") if not cfg.get("ntfy_topic") else None)
        if chat:
            cfg["telegram_chat_id"] = chat
        if not (chat or cfg.get("ntfy_topic")):
            print(f"- {email[:3]}***: 받을 곳(ntfy · 텔레그램) 없음 → 건너뜀")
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
            stt = US.get("news_state", {}, max_age=0) or {}
            n = BR.run_for_user(u.get("settings") or {}, u.get("watchlist") if "watchlist" in u else W.load(),
                                lambda text: A.push(cfg, text), stt)
            US.put("news_state", stt)
            total += n
            print(f"  소식 {n}건")
        except Exception as e:  # noqa: BLE001
            print(f"  소식 오류 {e}")
    print(f"[완료] 알림 {total}건 · {time.time() - t0:.0f}초")
    return 0


if __name__ == "__main__":
    sys.exit(main())

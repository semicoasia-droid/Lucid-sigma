"""알림: 휴대폰(ntfy) · 윈도우 토스트 팝업 · 신호 로그(CSV)."""
from __future__ import annotations

import csv
import os
import subprocess
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "signals_log.csv"


def phone(text: str) -> bool:
    """시스템 알림(단타 성적 경고 · 내 PC monitor.py)을 휴대폰으로.
    받는 곳: 환경변수 NTFY_TOPIC, 없으면 '고장 알림'을 켜 둔 사람들(설정 › 앱 상태 점검)."""
    from . import alerts as A
    env = os.getenv("NTFY_TOPIC")
    if env:
        return A.ntfy_send(env, text)[0]
    try:
        from . import health as H
        return any([A.push(r, text) for r in H.recipients()])
    except Exception:  # noqa: BLE001
        return False


def toast(title: str, body: str) -> bool:
    """윈도우 10/11 알림 센터 팝업 (추가 설치 불필요)."""
    if os.name != "nt":
        return False
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "''")  # noqa: E731
    ps = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$x = New-Object Windows.Data.Xml.Dom.XmlDocument
$x.LoadXml('<toast><visual><binding template="ToastGeneric"><text>{esc(title)}</text><text>{esc(body)}</text></binding></visual><audio src="ms-winsoundevent:Notification.Looping.Alarm2" /></toast>')
$app = '{{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}}\\WindowsPowerShell\\v1.0\\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($x))
"""
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], timeout=20,
                       capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception:
        return False


def log(ticker: str, kind: str, message: str, price: float | None = None, score: float | None = None):
    new = not LOG.exists()
    with LOG.open("a", newline="", encoding="utf-8-sig") as fp:
        w = csv.writer(fp)
        if new:
            w.writerow(["time", "ticker", "kind", "price", "score", "message"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ticker, kind,
                    "" if price is None else round(price, 6), "" if score is None else round(score, 1), message])


def send(ticker: str, kind: str, message: str, price: float | None = None, score: float | None = None, use_toast: bool = True):
    log(ticker, kind, message, price, score)
    tg = phone(f"<b>[{kind}] {ticker}</b>\n{message}")
    ts = toast(f"[{kind}] {ticker}", message) if use_toast else False
    return {"phone": tg, "toast": ts}

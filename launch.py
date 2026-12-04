"""대시보드 실행기: 서버를 켜고, 준비되는 즉시 브라우저를 연다. 이미 켜져 있으면 브라우저만 연다."""
from __future__ import annotations

import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).parent
PORT = 8501
URL = f"http://localhost:{PORT}"


def port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def healthy(port: int) -> bool:
    """그 번호의 서버가 실제로 응답하는지 (멈춘 프로그램이 자리만 차지한 경우 구분)."""
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def main() -> int:
    sys.stdout.reconfigure(line_buffering=True)  # 콘솔에 안내 문구가 바로 보이도록
    port = PORT
    if port_open(PORT):
        if healthy(PORT):
            print("=" * 60)
            print(f"  Lucid-sigma 가 이미 다른 창에서 실행 중입니다 ({URL}).")
            print("  그 화면을 브라우저로 엽니다.")
            print("  이 폴더의 버전으로 새로 켜려면: 기존 검은 창(Lucid-sigma)을 닫고 run.bat 을 다시 실행하세요.")
            print("=" * 60)
            webbrowser.open(URL)
            time.sleep(8)
            return 0
        port = next((p for p in range(8502, 8520) if not port_open(p)), 8502)   # 응답 없는 서버가 자리를 차지하고 있으면 다른 번호로
        print(f"8501 번이 응답하지 않아 {port} 번으로 켭니다.")
    url = f"http://localhost:{port}"

    print("=" * 60)
    print(f"  Lucid-sigma 시작 중… {url}")
    print("  준비되면 브라우저가 자동으로 열립니다.")
    print("  이 창을 닫으면 프로그램이 종료됩니다.")
    print("=" * 60)
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
                             "--server.port", str(port), "--server.headless", "true"], cwd=str(ROOT))
    for _ in range(240):  # 최대 2분 대기
        if proc.poll() is not None:
            print("서버가 시작되지 못했습니다. 위의 오류 메시지를 확인하세요.")
            return proc.returncode or 1
        if port_open(port):
            print(f"✅ 준비 완료 — 브라우저를 엽니다: {url}")
            webbrowser.open(url)
            break
        time.sleep(0.5)
    try:
        return proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        return 0


if __name__ == "__main__":
    sys.exit(main())

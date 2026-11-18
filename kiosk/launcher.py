"""AVL-01~02, D-08: 서버와 키오스크 화면(브라우저 창 2개)을 띄우고, 서버가 죽으면 다시 띄운다.

    python -m kiosk.launcher                       # 고객 화면 + 직원 화면, 전체화면(키오스크 모드)
    python -m kiosk.launcher --windowed            # 개발용: 일반 창
    python -m kiosk.launcher --no-browser          # 서버 감시만

Windows 시작 프로그램에는 scripts/windows/start_kiosk.bat을 등록한다(README 10장).
"""
import argparse
import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "http://127.0.0.1:5000"
CUSTOMER_URL = BASE_URL + "/"
STAFF_URL = BASE_URL + "/staff"
CHECK_SECONDS = 2        # AVL-02: 30초 안에 재시작하도록 2초마다 확인
READY_TIMEOUT = 120      # AVL-01: 부팅 후 3분 안에 화면이 떠야 하므로 서버 준비는 2분까지 기다림
ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger("kiosk.launcher")

BROWSER_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome", "chromium", "chromium-browser", "microsoft-edge",
]


def find_browser():
    """KIOSK_BROWSER 환경 변수 → Chrome → Edge 순서로 찾는다."""
    for candidate in [os.environ.get("KIOSK_BROWSER")] + BROWSER_CANDIDATES:
        if not candidate:
            continue
        if Path(candidate).is_file():
            return candidate
        found = shutil.which(candidate)
        if found:
            return found
    return None


def browser_command(browser, url, profile_dir, position, kiosk=True):
    """창마다 프로필 폴더를 따로 써야 각 창이 지정한 모니터 위치에 따로 뜬다."""
    x, y = position
    command = [browser, f"--user-data-dir={profile_dir}", f"--window-position={x},{y}",
               "--no-first-run", "--no-default-browser-check", "--disable-session-crashed-bubble",
               "--autoplay-policy=no-user-gesture-required"]  # 직원 화면 알림음
    command += ["--kiosk", url] if kiosk else [f"--app={url}"]
    return command


def wait_until_ready(url=CUSTOMER_URL, timeout=READY_TIMEOUT, sleep=time.sleep):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, OSError):
            pass
        sleep(1)
    return False


class Supervisor:
    """서버 프로세스를 감시한다. 비정상 종료되면 다시 실행하고, 브라우저 창도 새로 열어 대기 화면(SCR-01)으로 돌린다."""

    def __init__(self, server_command, browser_commands, popen=subprocess.Popen,
                 wait_ready=wait_until_ready, sleep=time.sleep, check_seconds=CHECK_SECONDS, server_options=None):
        self.server_command = server_command
        self.server_options = server_options or {}
        self.browser_commands = browser_commands
        self.popen = popen
        self.wait_ready = wait_ready
        self.sleep = sleep
        self.check_seconds = check_seconds
        self.server = None
        self.browsers = []
        self.restarts = 0

    def start_server(self):
        self.server = self.popen(self.server_command, cwd=ROOT, **self.server_options)
        if not self.wait_ready():
            log.error("서버가 준비되지 않음(%s초 초과)", READY_TIMEOUT)

    def open_browsers(self):
        self.close_browsers()
        self.browsers = [self.popen(command) for command in self.browser_commands]

    def close_browsers(self):
        for browser in self.browsers:
            if browser.poll() is None:
                browser.terminate()
        self.browsers = []

    def check(self):
        """한 번 확인한다. 서버가 죽어 있으면 재시작하고 True를 돌려준다."""
        code = self.server.poll()
        if code is None:
            return False
        self.restarts += 1
        log.error("서버 비정상 종료(종료 코드 %s) → 재시작 %d회째", code, self.restarts)
        self.start_server()
        self.open_browsers()
        return True

    def run(self, stop=lambda: False):
        self.start_server()
        self.open_browsers()
        try:
            while not stop():
                self.sleep(self.check_seconds)
                self.check()
        finally:
            self.close_browsers()
            if self.server and self.server.poll() is None:
                self.server.terminate()


def parse_position(text):
    x, y = (int(part) for part in text.split(","))
    return x, y


def main(argv=None):
    parser = argparse.ArgumentParser(description="키오스크 서버·화면 실행기 (AVL-01~02)")
    parser.add_argument("--customer-position", default="0,0", type=parse_position,
                        help="고객 화면 창 위치 x,y (터치 모니터)")
    parser.add_argument("--staff-position", default="1080,0", type=parse_position,
                        help="직원 화면 창 위치 x,y (보조 모니터). 세로 1080 모니터 오른쪽이 기본")
    parser.add_argument("--windowed", action="store_true", help="전체화면 대신 일반 창(개발용)")
    parser.add_argument("--no-browser", action="store_true", help="브라우저 없이 서버만 감시")
    parser.add_argument("--no-staff", action="store_true", help="직원 화면 창을 열지 않음(모니터 1대)")
    parser.add_argument("--seed-demo", action="store_true", help="메뉴가 비어 있으면 예시 메뉴 입력")
    args = parser.parse_args(argv)

    data_dir = ROOT / "instance"
    (data_dir / "logs").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=data_dir / "logs" / "launcher.log", level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s | %(name)s | %(levelname)s | %(message)s")

    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe" and python.with_name("python.exe").exists():
        python = python.with_name("python.exe")  # 서버 출력은 콘솔 대신 server.log로 보낸다
    server = [str(python), "-m", "kiosk"] + (["--seed-demo"] if args.seed_demo else [])
    server_log = open(data_dir / "logs" / "server.log", "a", encoding="utf-8")
    server_options = {"stdout": server_log, "stderr": subprocess.STDOUT,
                      "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    browsers = []
    if not args.no_browser:
        browser = find_browser()
        if browser is None:
            log.error("Chrome이나 Edge를 찾지 못함. KIOSK_BROWSER에 실행 파일 경로를 지정할 것")
        else:
            profiles = data_dir / "browser"
            browsers.append(browser_command(browser, CUSTOMER_URL, profiles / "customer",
                                            args.customer_position, not args.windowed))
            if not args.no_staff:
                browsers.append(browser_command(browser, STAFF_URL, profiles / "staff",
                                                args.staff_position, not args.windowed))
    log.info("실행 시작: 서버=%s, 화면 %d개", " ".join(server), len(browsers))
    Supervisor(server, browsers, server_options=server_options).run()


if __name__ == "__main__":
    main()

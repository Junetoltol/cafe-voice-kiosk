"""SS-6 운영 지원: 영업 종료 백업(DB-07), 오류 로그 30일 보관(MNT-02), 고객용 오류 안내(REL-03),
서버 내부 스케줄러(D-08)."""
import logging
import shutil
import threading
from datetime import datetime, time, timedelta
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from kiosk.domain.settings import BACKUP_RETENTION_DAYS, LOG_RETENTION_DAYS

LOGGER_NAME = "kiosk"
LOG_FILE = "error.log"
CUSTOMER_ERROR_MESSAGE = "잠시 후 다시 시도해 주세요. 계속되면 직원을 불러 주세요."  # REL-03
log = logging.getLogger(LOGGER_NAME)


class ErrorLog:
    """MNT-02: 일시·기능·오류 내용을 logs/error.log에 쓰고, 날짜별로 나눈 파일을 30일 지나면 지운다."""

    FORMAT = "%(asctime)s | %(name)s | %(levelname)s | %(message)s"

    def __init__(self, log_dir, clock=datetime.now, retention_days=LOG_RETENTION_DAYS):
        self.log_dir = Path(log_dir)
        self.clock = clock
        self.retention_days = retention_days

    def install(self):
        self.log_dir.mkdir(parents=True, exist_ok=True)
        path = self.log_dir / LOG_FILE
        for handler in list(log.handlers):  # 테스트·재생성 시 같은 파일에 중복 기록하지 않도록 교체
            if getattr(handler, "kiosk_error_log", False):
                log.removeHandler(handler)
                handler.close()
        # 자정마다 error.log.YYYY-MM-DD로 나눈다. 지난날 파일이면 다음 실행 후 첫 기록 때 나뉜다.
        handler = TimedRotatingFileHandler(path, when="midnight", backupCount=0, encoding="utf-8")
        handler.setFormatter(logging.Formatter(self.FORMAT, "%Y-%m-%d %H:%M:%S"))
        handler.kiosk_error_log = True
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        self.prune()
        return handler

    def prune(self):
        """파일 이름의 날짜 기준으로 보관 기간이 지난 로그를 지운다(PC를 끈 날도 날짜로 셈)."""
        cutoff = (self.clock() - timedelta(days=self.retention_days)).date()
        removed = []
        for path in self.log_dir.glob(LOG_FILE + ".*"):
            try:
                day = datetime.strptime(path.name.rsplit(".", 1)[1], "%Y-%m-%d").date()
            except ValueError:
                continue
            if day < cutoff:
                path.unlink()
                removed.append(path.name)
        return removed


class BackupService:
    """DB-07: 매일 영업 종료 시각에 1회 백업. 그 시각에 PC가 꺼져 있었으면 다음 실행 직후 백업.
    설계서 6.3·6.5: kiosk.db와 메뉴 사진 폴더를 함께 백업한다."""

    def __init__(self, repository, backup_dir, clock=datetime.now, retention_days=BACKUP_RETENTION_DAYS,
                 photo_dir=None):
        self.repository = repository
        self.backup_dir = Path(backup_dir)
        self.photo_dir = Path(photo_dir) if photo_dir else None
        self.clock = clock
        self.retention_days = retention_days

    def close_time(self):
        value = self.repository.get_setting("business_close_time") or "21:00"
        try:
            hour, minute = (int(part) for part in value.split(":"))
            return time(hour, minute)
        except ValueError:
            log.warning("운영 | 영업 종료 시각 설정이 잘못됨(%s), 21:00으로 처리", value)
            return time(21, 0)

    def due_day(self):
        """백업해야 할 영업일. 가장 최근에 지난 영업 종료 시각의 날짜가 마지막 백업보다 뒤면 그날을 돌려준다."""
        now = self.clock()
        target = now.date() if now.time() >= self.close_time() else now.date() - timedelta(days=1)
        last = self.repository.get_setting("last_backup_date") or ""
        return None if last >= target.isoformat() else target

    def run_if_due(self):
        day = self.due_day()
        if day is None:
            return None
        return self.backup(day)

    def backup(self, day):
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        destination = self.backup_dir / f"kiosk-{day:%Y%m%d}.db"
        partial = destination.with_suffix(".partial")
        self.repository.backup_to(partial)
        partial.replace(destination)  # 백업 도중 꺼져도 반쪽 파일이 정식 백업으로 남지 않게
        if self.photo_dir and self.photo_dir.is_dir():
            photos = self.backup_dir / f"kiosk-{day:%Y%m%d}-photos"
            if photos.exists():
                shutil.rmtree(photos)
            shutil.copytree(self.photo_dir, photos)
        self.repository.set_setting("last_backup_date", day.isoformat())
        log.info("운영 | 백업 완료 %s", destination.name)
        self.prune()
        return destination

    def prune(self):
        cutoff = (self.clock() - timedelta(days=self.retention_days)).date()
        for path in self.backup_dir.glob("kiosk-*"):
            try:
                day = datetime.strptime(path.name.split("-")[1].split(".")[0], "%Y%m%d").date()
            except (ValueError, IndexError):
                continue
            if day < cutoff:
                shutil.rmtree(path) if path.is_dir() else path.unlink()


class OperationsScheduler:
    """D-08: 서버 안에서 1분마다 백업 시각과 로그 정리를 확인한다."""

    def __init__(self, jobs, interval=60):
        self.jobs = jobs
        self.interval = interval
        self._stop = threading.Event()
        self._thread = None

    def run_once(self):
        for job in self.jobs:
            try:
                job()
            except Exception:  # 운영 작업 실패가 주문 처리를 멈추지 않게 기록만 한다
                log.exception("운영 | 예약 작업 실패: %s", getattr(job, "__qualname__", job))

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="kiosk-operations", daemon=True)
            self._thread.start()
        return self

    def _loop(self):
        self.run_once()  # 시작 직후: 꺼져 있던 동안 놓친 백업을 바로 한다
        while not self._stop.wait(self.interval):
            self.run_once()

    def stop(self):
        self._stop.set()

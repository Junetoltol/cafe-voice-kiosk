"""A 파트: 운영 지원(SS-6) 검증. 백업(DB-07), 오류 로그(MNT-02), 오류 안내(REL-03), 자동 재시작(AVL-02)."""
import logging
import sqlite3
from tests.test_support import AppTemporaryDirectory
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path

from kiosk import create_app, launcher
from kiosk.services import operations
from kiosk.services.operations import CUSTOMER_ERROR_MESSAGE, BackupService, ErrorLog

TEST_SEED = Path(__file__).with_name("fixtures") / "test_seed.sql"  # 시연 메뉴(demo_seed.sql)와 분리한 고정 데이터


class Clock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


class OperationsBase(unittest.TestCase):
    def setUp(self):
        folder = AppTemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.database = self.folder / "kiosk.db"
        self.app = create_app(self.database, seed_demo=True, seed_file=TEST_SEED)
        self.client = self.app.test_client()
        self.repository = self.app.extensions["repository"]
        self.addCleanup(self._close_log_handlers)

    def _close_log_handlers(self):
        for handler in list(operations.log.handlers):
            if getattr(handler, "kiosk_error_log", False):
                operations.log.removeHandler(handler)
                handler.close()

    def backups(self, now):
        self.repository.set_setting("business_close_time", "21:00")
        return BackupService(self.repository, self.folder / "backup", clock=Clock(now))


class BackupTests(OperationsBase):
    def place_order(self):
        r = self.client.post("/api/orders", json={"cart": [{"menu_id": 6, "quantity": 1}], "order_type": "매장",
                                                  "payment_method": "카드", "request_id": "b1"})
        self.assertEqual(r.status_code, 201)

    def test_TC_DB_07_backup_once_after_close_time(self):
        self.place_order()
        service = self.backups(datetime(2026, 11, 24, 21, 1))
        path = service.run_if_due()
        self.assertEqual(path.name, "kiosk-20261124.db")
        with closing(sqlite3.connect(path)) as copy:
            self.assertEqual(copy.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 1)
        self.assertIsNone(service.run_if_due())  # 같은 날 두 번 하지 않음
        self.assertEqual(self.repository.get_setting("last_backup_date"), "2026-11-24")

    def test_TC_DB_07_menu_photos_backed_up_together(self):
        photos = self.folder / "menu_photos"
        photos.mkdir()
        (photos / "1.png").write_bytes(b"png")
        self.repository.set_setting("business_close_time", "21:00")
        service = BackupService(self.repository, self.folder / "backup",
                                clock=Clock(datetime(2026, 11, 24, 21, 0)), photo_dir=photos)
        service.run_if_due()
        self.assertEqual((self.folder / "backup" / "kiosk-20261124-photos" / "1.png").read_bytes(), b"png")

    def test_TC_DB_07_not_before_close_time(self):
        self.repository.set_setting("last_backup_date", "2026-11-23")
        self.assertIsNone(self.backups(datetime(2026, 11, 24, 20, 59)).run_if_due())

    def test_TC_DB_07_catch_up_after_pc_was_off(self):
        """11/24 21시에 PC가 꺼져 있었으면 11/25 아침 실행 직후 11/24분을 백업한다."""
        self.repository.set_setting("last_backup_date", "2026-11-23")
        path = self.backups(datetime(2026, 11, 25, 9, 0)).run_if_due()
        self.assertEqual(path.name, "kiosk-20261124.db")

    def test_TC_DB_06_old_backups_pruned_after_one_year(self):
        backup_dir = self.folder / "backup"
        backup_dir.mkdir()
        (backup_dir / "kiosk-20251101.db").write_bytes(b"")
        (backup_dir / "kiosk-20251101-photos").mkdir()
        (backup_dir / "kiosk-20251201.db").write_bytes(b"")
        self.backups(datetime(2026, 11, 24, 21, 0)).run_if_due()
        names = sorted(p.name for p in backup_dir.iterdir())
        self.assertEqual(names, ["kiosk-20251201.db", "kiosk-20261124.db"])

    def test_TC_TBD_05_bad_close_time_falls_back(self):
        self.repository.set_setting("business_close_time", "9시")
        service = BackupService(self.repository, self.folder / "backup", clock=Clock(datetime(2026, 11, 24, 21, 0)))
        self.assertEqual(service.close_time().hour, 21)


class ErrorLogTests(OperationsBase):
    def test_TC_MNT_02_logs_older_than_30_days_removed(self):
        logs = self.folder / "logs"
        for day in ("2026-10-18", "2026-10-19", "2026-11-17"):
            (logs / f"error.log.{day}").write_text("x", encoding="utf-8")
        removed = ErrorLog(logs, clock=Clock(datetime(2026, 11, 18, 9, 0))).prune()
        self.assertEqual(removed, ["error.log.2026-10-18"])
        self.assertTrue((logs / "error.log.2026-10-19").exists())

    def test_TC_REL_03_internal_error_hidden_and_logged(self):
        def broken(cart):
            raise RuntimeError(r"C:\kiosk\secret.py line 9")
        self.app.extensions["order_service"].quote = broken
        r = self.client.post("/api/cart/quote", json={"cart": [{"menu_id": 1, "quantity": 1}]})
        self.assertEqual(r.status_code, 500)
        self.assertEqual(r.json, {"error": CUSTOMER_ERROR_MESSAGE})
        for handler in operations.log.handlers:
            handler.flush()
        text = (self.folder / "logs" / "error.log").read_text(encoding="utf-8")
        self.assertIn("POST /api/cart/quote", text)  # MNT-02: 일시·기능·오류 내용
        self.assertIn("secret.py", text)

    def test_TC_REL_03_http_errors_unchanged(self):
        self.assertEqual(self.client.get("/", environ_base={"REMOTE_ADDR": "10.0.0.5"}).status_code, 403)
        self.assertEqual(self.client.get("/no-such-page").status_code, 404)


class FakeProcess:
    def __init__(self, command, **kw):
        self.command, self.code, self.terminated = command, None, False

    def poll(self):
        return self.code

    def terminate(self):
        self.terminated, self.code = True, 0


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        logging.getLogger("kiosk.launcher").disabled = True
        self.addCleanup(setattr, logging.getLogger("kiosk.launcher"), "disabled", False)
        self.started = []

        def popen(command, **kw):
            process = FakeProcess(command)
            self.started.append(process)
            return process
        self.supervisor = launcher.Supervisor(["server"], [["customer"], ["staff"]], popen=popen,
                                              wait_ready=lambda: True, sleep=lambda s: None)

    def test_TC_AVL_02_server_crash_restarts_and_reopens_screens(self):
        self.supervisor.start_server()
        self.supervisor.open_browsers()
        self.assertFalse(self.supervisor.check())
        old_server, old_browsers = self.supervisor.server, list(self.supervisor.browsers)
        old_server.code = 1  # 비정상 종료
        self.assertTrue(self.supervisor.check())
        self.assertIsNot(self.supervisor.server, old_server)
        self.assertTrue(all(b.terminated for b in old_browsers))  # 이전 창을 닫고 대기 화면으로 새로 연다
        self.assertEqual([p.command for p in self.started[-2:]], [["customer"], ["staff"]])

    def test_TC_AVL_01_kiosk_browser_command(self):
        command = launcher.browser_command("chrome", launcher.CUSTOMER_URL, "p", (1080, 0))
        self.assertIn("--kiosk", command)
        self.assertIn("--window-position=1080,0", command)
        self.assertEqual(command[-1], "http://127.0.0.1:5000/")
        self.assertIn("--app=http://127.0.0.1:5000/staff",
                      launcher.browser_command("chrome", launcher.STAFF_URL, "p", (0, 0), kiosk=False))


if __name__ == "__main__":
    unittest.main()

import sqlite3
from tests.test_support import AppTemporaryDirectory
import unittest
from contextlib import closing
from pathlib import Path

from kiosk import create_app


class KioskSmokeTests(unittest.TestCase):
    def setUp(self):
        folder = AppTemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "kiosk.db"
        self.client = create_app(self.database).test_client()

    def test_screen_entry_points(self):
        for url, screen in (
            ("/", "SCR-01"), ("/menu", "SCR-02"),
            ("/staff", "SCR-09"), ("/admin/login", "SCR-10"),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn(f'data-screen="{screen}"', response.text)

    def test_stt_unavailable_keeps_touch_enabled(self):
        self.assertFalse(self.client.get("/voice/status").json["available"])
        home = self.client.get("/").text
        self.assertIn("지금은 터치로 주문해 주세요", home)
        self.assertIn("터치로 주문", home)
        self.assertEqual(self.client.get("/menu").status_code, 200)

    def test_only_loopback_requests_are_accepted(self):
        self.assertEqual(self.client.get("/", environ_overrides={
            "REMOTE_ADDR": "192.0.2.10",
        }).status_code, 403)
        self.assertEqual(self.client.get("/", headers={
            "Host": "external.example",
        }).status_code, 400)

    def test_menu_reads_sqlite_and_hides_inactive_items(self):
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("INSERT INTO category (name) VALUES ('커피')")
            connection.executemany(
                """INSERT INTO menu (category_id, name, price, is_sold_out, is_active)
                   VALUES (1, ?, ?, ?, ?)""",
                [("아메리카노", 3000, 0, 1), ("라떼", 4000, 1, 1), ("판매 중지 메뉴", 5000, 0, 0)],
            )
        menu = self.client.get("/menu").text
        self.assertIn("아메리카노 · 3,000원", menu)
        self.assertIn("라떼 · 4,000원 · 품절", menu)
        self.assertNotIn("판매 중지 메뉴", menu)

    def test_order_number_and_request_id_uniqueness(self):
        insert = """
            INSERT INTO orders (
                order_no, order_date, status, order_type, total_price,
                payment_method, request_id, created_at
            ) VALUES (?, ?, '접수', '매장', 3000, '카드', ?, '2026-11-14T12:00:00')
        """
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(insert, (1, "2026-11-14", "request-a"))
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(insert, (1, "2026-11-14", "request-b"))
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(insert, (2, "2026-11-14", "request-a"))
            connection.execute(insert, (1, "2026-11-15", "request-c"))

import sqlite3
from contextlib import closing
from pathlib import Path

from kiosk.domain.settings import DEFAULTS

SCHEMA = Path(__file__).with_name("schema.sql")
DEMO_SEED = Path(__file__).with_name("demo_seed.sql")


class OrderLimitExceeded(Exception):
    pass


class KioskRepository:
    """SQLite 접근은 이 저장소에서만 수행한다."""

    def __init__(self, path):
        self.path = path

    def connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as connection:
            connection.executescript(SCHEMA.read_text(encoding="utf-8"))
            with connection:
                connection.executemany(
                    "INSERT OR IGNORE INTO setting (key, value) VALUES (?, ?)", DEFAULTS.items())

    def load_demo_seed(self, seed_file=None):
        """메뉴가 비어 있을 때만 seed 파일을 넣는다. 기본은 시연용 demo_seed.sql, 테스트는 tests/fixtures/test_seed.sql."""
        with closing(self.connect()) as connection:
            if connection.execute("SELECT COUNT(*) FROM menu").fetchone()[0] == 0:
                connection.executescript(Path(seed_file or DEMO_SEED).read_text(encoding="utf-8"))

    def _all(self, sql, params=()):
        with closing(self.connect()) as connection:
            return connection.execute(sql, params).fetchall()

    # ---------- 메뉴 ----------
    def list_categories(self):
        return self._all("SELECT id, name FROM category ORDER BY sort_order, id")

    def list_active_menu(self):
        return self._all(
            """SELECT id, category_id, name, description, photo_path, price, is_sold_out
               FROM menu WHERE is_active = 1 ORDER BY sort_order, id""")

    def list_option_groups(self):
        return self._all("SELECT id, menu_id, name, is_required, max_select FROM option_group ORDER BY id")

    def list_option_items(self):
        return self._all(
            """SELECT id, option_group_id, name, extra_price, is_default, is_sold_out
               FROM option_item ORDER BY id""")

    def list_voice_aliases(self):
        return self._all("SELECT menu_id, alias FROM menu_voice_alias")

    def set_menu_sold_out(self, menu_id, sold_out):
        with closing(self.connect()) as connection, connection:
            return connection.execute(
                "UPDATE menu SET is_sold_out = ? WHERE id = ? AND is_active = 1",
                (1 if sold_out else 0, menu_id)).rowcount

    # ---------- 설정 ----------
    def get_setting(self, key):
        row = self._all("SELECT value FROM setting WHERE key = ?", (key,))
        return row[0]["value"] if row else DEFAULTS.get(key)

    def set_setting(self, key, value):
        with closing(self.connect()) as connection, connection:
            connection.execute(
                "INSERT INTO setting (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, str(value)))

    def add_admin_log(self, created_at, action, target_id=None, before=None, after=None):
        with closing(self.connect()) as connection, connection:
            connection.execute(
                "INSERT INTO admin_log (created_at, action, target_id, before_value, after_value) "
                "VALUES (?, ?, ?, ?, ?)", (created_at, action, target_id, before, after))

    # ---------- 운영 (DB-07) ----------
    def backup_to(self, destination):
        """SQLite 온라인 백업. 서버가 실행 중이어도 일관된 사본을 만든다."""
        with closing(self.connect()) as source, closing(sqlite3.connect(destination)) as target:
            source.backup(target)

    # ---------- 주문 ----------
    def find_order_id_by_request(self, request_id):
        row = self._all("SELECT id FROM orders WHERE request_id = ?", (request_id,))
        return row[0]["id"] if row else None

    def create_order(self, order, items, max_orders):
        """DB-04: 주문번호 발급과 저장을 하나의 트랜잭션으로 처리한다."""
        with closing(self.connect()) as connection:
            connection.isolation_level = None
            connection.execute("BEGIN IMMEDIATE")
            try:
                last = connection.execute(
                    "SELECT COALESCE(MAX(order_no), 0) FROM orders WHERE order_date = ?",
                    (order["order_date"],)).fetchone()[0]
                if last >= max_orders:
                    raise OrderLimitExceeded("오늘 주문 가능한 건수를 넘었습니다. 직원에게 문의해 주세요.")
                order_id = connection.execute(
                    """INSERT INTO orders (order_no, order_date, status, order_type, total_price,
                       payment_method, is_voice_order, request_id, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (last + 1, order["order_date"], order["status"], order["order_type"],
                     order["total_price"], order["payment_method"], int(order["is_voice_order"]),
                     order["request_id"], order["created_at"])).lastrowid
                for item in items:
                    item_id = connection.execute(
                        """INSERT INTO order_item (order_id, menu_id, menu_name_snapshot,
                           unit_price_snapshot, quantity) VALUES (?, ?, ?, ?, ?)""",
                        (order_id, item["menu_id"], item["name"], item["unit_price"],
                         item["quantity"])).lastrowid
                    connection.executemany(
                        """INSERT INTO order_item_option (order_item_id, option_item_id,
                           option_name_snapshot, extra_price_snapshot) VALUES (?, ?, ?, ?)""",
                        [(item_id, o["id"], o["name"], o["extra_price"]) for o in item["options"]])
                connection.execute("COMMIT")
                return order_id
            except Exception:
                connection.execute("ROLLBACK")
                raise

    def get_order(self, order_id):
        orders = self.list_orders(where="o.id = ?", params=(order_id,))
        return orders[0] if orders else None

    def list_orders(self, where="1 = 1", params=()):
        with closing(self.connect()) as connection:
            orders = [dict(row) for row in connection.execute(
                f"SELECT o.* FROM orders o WHERE {where} ORDER BY o.id", params)]
            for order in orders:
                order["items"] = []
                for item in connection.execute(
                        "SELECT * FROM order_item WHERE order_id = ? ORDER BY id", (order["id"],)):
                    options = [row["option_name_snapshot"] for row in connection.execute(
                        "SELECT option_name_snapshot FROM order_item_option WHERE order_item_id = ? "
                        "ORDER BY id", (item["id"],))]
                    order["items"].append({"name": item["menu_name_snapshot"],
                                           "quantity": item["quantity"],
                                           "unit_price": item["unit_price_snapshot"],
                                           "options": options})
            return orders

    def update_order_status(self, order_id, expected, new_status, cancel_reason=None):
        with closing(self.connect()) as connection, connection:
            return connection.execute(
                "UPDATE orders SET status = ?, cancel_reason = COALESCE(?, cancel_reason) "
                "WHERE id = ? AND status = ?",
                (new_status, cancel_reason, order_id, expected)).rowcount

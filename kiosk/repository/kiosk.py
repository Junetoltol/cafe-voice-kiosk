import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from kiosk.domain.settings import DEFAULTS

SCHEMA = Path(__file__).with_name("schema.sql")
DEMO_SEED = Path(__file__).with_name("demo_seed.sql")


class OrderLimitExceeded(Exception):
    pass


class DuplicateName(Exception):
    """같은 이름의 메뉴가 이미 있다(menu.name UNIQUE)."""


class InUse(Exception):
    """주문 기록이나 메뉴가 연결되어 있어 지울 수 없다. 메뉴는 판매 중지(is_active=0)로 대신한다(DB-03)."""


MENU_FIELDS = ("category_id", "name", "description", "photo_path", "price", "sort_order", "is_active")
CATEGORY_FIELDS = ("name", "sort_order")
OPTION_GROUP_FIELDS = ("name", "is_required", "max_select")
OPTION_ITEM_FIELDS = ("name", "extra_price", "is_default", "is_sold_out")


@contextmanager
def _friendly_errors():
    """SQLite 제약 오류를 서비스가 다루기 쉬운 예외로 바꾼다(서비스는 sqlite3를 몰라도 된다)."""
    try:
        yield
    except sqlite3.IntegrityError as error:
        text = str(error)
        if "UNIQUE" in text and "menu.name" in text:
            raise DuplicateName("같은 이름의 메뉴가 이미 있습니다.") from error
        if "FOREIGN KEY" in text:
            raise ValueError("없는 카테고리·메뉴·옵션 그룹을 가리킵니다.") from error
        raise ValueError(f"저장할 수 없는 값입니다: {text}") from error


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

    # ---------- 관리자 메뉴 관리 (SCR-11, FR-A02~A04) ----------
    # 입력 검증(FR-A05: 이름 비었는지, 가격 범위 등)과 감사 기록(add_admin_log)은 서비스(C)가 한다.
    # update_*는 바꾸기 전 행을 dict로 돌려준다(없으면 None). 가격 변경 기록과 옛 사진 삭제에 쓴다.
    def _insert(self, sql, params):
        with _friendly_errors(), closing(self.connect()) as connection, connection:
            return connection.execute(sql, params).lastrowid

    def _update(self, table, allowed, row_id, fields):
        unknown = set(fields) - set(allowed)
        if unknown:
            raise ValueError(f"바꿀 수 없는 항목: {', '.join(sorted(unknown))}")
        with _friendly_errors(), closing(self.connect()) as connection, connection:
            before = connection.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
            if before is None:
                return None
            if fields:
                columns = ", ".join(f"{name} = ?" for name in fields)
                connection.execute(f"UPDATE {table} SET {columns} WHERE id = ?", (*fields.values(), row_id))
            return dict(before)

    def list_all_menu(self):
        """관리자용: 판매 중지 메뉴까지 모두."""
        return self._all(
            """SELECT id, category_id, name, description, photo_path, price, is_sold_out, is_active, sort_order
               FROM menu ORDER BY category_id, sort_order, id""")

    def get_menu(self, menu_id):
        rows = self._all("SELECT * FROM menu WHERE id = ?", (menu_id,))
        return dict(rows[0]) if rows else None

    def add_menu(self, category_id, name, price, description=None, photo_path=None, sort_order=0):
        return self._insert(
            "INSERT INTO menu (category_id, name, description, photo_path, price, sort_order) "
            "VALUES (?, ?, ?, ?, ?, ?)", (category_id, name, description, photo_path, price, sort_order))

    def update_menu(self, menu_id, **fields):
        """예: update_menu(3, price=3800), update_menu(3, photo_path="menu3-....png"), update_menu(3, is_active=0)."""
        return self._update("menu", MENU_FIELDS, menu_id, fields)

    def delete_menu(self, menu_id):
        """주문된 적 없는 메뉴만 옵션·별칭과 함께 지운다. 주문 기록이 있으면 InUse → update_menu(id, is_active=0)."""
        with closing(self.connect()) as connection, connection:
            if connection.execute("SELECT 1 FROM order_item WHERE menu_id = ? LIMIT 1", (menu_id,)).fetchone():
                raise InUse("주문 기록이 있는 메뉴는 지울 수 없습니다. 판매 중지로 바꿔 주세요.")
            connection.execute(
                "DELETE FROM option_item WHERE option_group_id IN (SELECT id FROM option_group WHERE menu_id = ?)",
                (menu_id,))
            connection.execute("DELETE FROM option_group WHERE menu_id = ?", (menu_id,))
            connection.execute("DELETE FROM menu_voice_alias WHERE menu_id = ?", (menu_id,))
            return connection.execute("DELETE FROM menu WHERE id = ?", (menu_id,)).rowcount

    def set_voice_aliases(self, menu_id, aliases):
        """음성 별칭을 통째로 바꾼다. 빈 값·중복은 빼고 저장한다."""
        cleaned = list(dict.fromkeys(a.strip() for a in aliases if a and a.strip()))
        with _friendly_errors(), closing(self.connect()) as connection, connection:
            connection.execute("DELETE FROM menu_voice_alias WHERE menu_id = ?", (menu_id,))
            connection.executemany("INSERT INTO menu_voice_alias (menu_id, alias) VALUES (?, ?)",
                                   [(menu_id, alias) for alias in cleaned])
        return cleaned

    def add_category(self, name, sort_order=0):
        return self._insert("INSERT INTO category (name, sort_order) VALUES (?, ?)", (name, sort_order))

    def update_category(self, category_id, **fields):
        return self._update("category", CATEGORY_FIELDS, category_id, fields)

    def delete_category(self, category_id):
        """메뉴가 하나라도(판매 중지 포함) 있으면 InUse."""
        with closing(self.connect()) as connection, connection:
            if connection.execute("SELECT 1 FROM menu WHERE category_id = ? LIMIT 1", (category_id,)).fetchone():
                raise InUse("메뉴가 남아 있는 카테고리는 지울 수 없습니다. 메뉴를 먼저 옮기거나 지워 주세요.")
            return connection.execute("DELETE FROM category WHERE id = ?", (category_id,)).rowcount

    def add_option_group(self, menu_id, name, is_required=False, max_select=1):
        return self._insert(
            "INSERT INTO option_group (menu_id, name, is_required, max_select) VALUES (?, ?, ?, ?)",
            (menu_id, name, int(is_required), max_select))

    def update_option_group(self, group_id, **fields):
        return self._update("option_group", OPTION_GROUP_FIELDS, group_id, fields)

    def delete_option_group(self, group_id):
        """그룹 안 옵션이 주문된 적 있으면 InUse(주문 기록이 옵션 id를 가리킨다)."""
        with closing(self.connect()) as connection, connection:
            if connection.execute(
                    "SELECT 1 FROM order_item_option WHERE option_item_id IN "
                    "(SELECT id FROM option_item WHERE option_group_id = ?) LIMIT 1", (group_id,)).fetchone():
                raise InUse("주문된 적 있는 옵션이 있어 지울 수 없습니다. 옵션을 품절로 바꿔 주세요.")
            connection.execute("DELETE FROM option_item WHERE option_group_id = ?", (group_id,))
            return connection.execute("DELETE FROM option_group WHERE id = ?", (group_id,)).rowcount

    def add_option_item(self, group_id, name, extra_price=0, is_default=False):
        return self._insert(
            "INSERT INTO option_item (option_group_id, name, extra_price, is_default) VALUES (?, ?, ?, ?)",
            (group_id, name, extra_price, int(is_default)))

    def update_option_item(self, item_id, **fields):
        return self._update("option_item", OPTION_ITEM_FIELDS, item_id, fields)

    def delete_option_item(self, item_id):
        with closing(self.connect()) as connection, connection:
            if connection.execute(
                    "SELECT 1 FROM order_item_option WHERE option_item_id = ? LIMIT 1", (item_id,)).fetchone():
                raise InUse("주문된 적 있는 옵션은 지울 수 없습니다. 품절로 바꿔 주세요.")
            return connection.execute("DELETE FROM option_item WHERE id = ?", (item_id,)).rowcount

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
    
    def list_orders_in_range(self, start_date, end_date):
        """SCR-13: 기간별 주문 조회(취소 포함). 취소 제외 집계는 서비스(C)가 한다."""
        return self.list_orders(where="o.order_date BETWEEN ? AND ?", params=(start_date, end_date))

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

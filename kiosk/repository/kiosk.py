import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")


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

    def list_categories(self):
        with closing(self.connect()) as connection:
            return connection.execute(
                "SELECT id, name FROM category ORDER BY sort_order, id"
            ).fetchall()

    def list_active_menu(self):
        with closing(self.connect()) as connection:
            return connection.execute(
                """SELECT id, category_id, name, description, price, is_sold_out
                   FROM menu WHERE is_active = 1 ORDER BY sort_order, id"""
            ).fetchall()

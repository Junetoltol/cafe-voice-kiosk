BEGIN;

CREATE TABLE IF NOT EXISTS category (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS menu (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL REFERENCES category(id),
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    photo_path TEXT,
    price INTEGER NOT NULL,
    is_sold_out INTEGER NOT NULL DEFAULT 0 CHECK (is_sold_out IN (0, 1)),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS option_group (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    menu_id INTEGER NOT NULL REFERENCES menu(id),
    name TEXT NOT NULL,
    is_required INTEGER NOT NULL DEFAULT 0 CHECK (is_required IN (0, 1)),
    max_select INTEGER NOT NULL DEFAULT 1 CHECK (max_select > 0)
);
CREATE TABLE IF NOT EXISTS option_item (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    option_group_id INTEGER NOT NULL REFERENCES option_group(id),
    name TEXT NOT NULL,
    extra_price INTEGER NOT NULL DEFAULT 0,
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    is_sold_out INTEGER NOT NULL DEFAULT 0 CHECK (is_sold_out IN (0, 1))
);
CREATE TABLE IF NOT EXISTS menu_voice_alias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    menu_id INTEGER NOT NULL REFERENCES menu(id),
    alias TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_no INTEGER NOT NULL CHECK (order_no BETWEEN 1 AND 999),
    order_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('접수', '준비완료', '수령완료', '취소')),
    order_type TEXT NOT NULL CHECK (order_type IN ('매장', '포장')),
    total_price INTEGER NOT NULL,
    payment_method TEXT NOT NULL CHECK (payment_method IN ('카드', '간편결제')),
    is_voice_order INTEGER NOT NULL DEFAULT 0 CHECK (is_voice_order IN (0, 1)),
    request_id TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    cancel_reason TEXT,
    UNIQUE (order_date, order_no)
);
CREATE INDEX IF NOT EXISTS orders_date_idx ON orders (order_date);
CREATE TABLE IF NOT EXISTS order_item (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    menu_id INTEGER NOT NULL REFERENCES menu(id),
    menu_name_snapshot TEXT NOT NULL,
    unit_price_snapshot INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
CREATE TABLE IF NOT EXISTS order_item_option (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_item_id INTEGER NOT NULL REFERENCES order_item(id),
    option_item_id INTEGER NOT NULL REFERENCES option_item(id),
    option_name_snapshot TEXT NOT NULL,
    extra_price_snapshot INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS setting (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS admin_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('관리자 로그인', '가격 변경', '주문 취소')),
    target_id TEXT,
    before_value TEXT,
    after_value TEXT
);
COMMIT;

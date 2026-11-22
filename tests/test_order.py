"""주문·직원·음성·관리자 기능 검증. 테스트 이름의 TC-<요구사항 ID>가 보고서 테스트 케이스 ID다."""
import sqlite3
import io
from tests.test_support import AppTemporaryDirectory
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path

from kiosk import create_app
from kiosk.domain import order as domain
from kiosk.services import voice_match
from kiosk.services.payment import MockPayment

TEST_SEED = Path(__file__).with_name("fixtures") / "test_seed.sql"  # 시연 메뉴(demo_seed.sql)와 분리한 고정 데이터

HOT, ICE, REG, LARGE, SHOT, SYRUP = 1, 2, 3, 4, 5, 6  # tests/fixtures/test_seed.sql의 아메리카노 옵션 id


class FakeVoice:
    def __init__(self, text=None):
        self.text = text

    def available(self):
        return self.text is not None

    def transcribe(self, wav):
        return self.text


class Base(unittest.TestCase):
    def make(self, **kw):
        folder = AppTemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "kiosk.db"
        self.app = create_app(self.database, seed_demo=True, seed_file=TEST_SEED, **kw)
        self.client = self.app.test_client()
        return self.client

    def setUp(self):
        self.make()

    def order(self, cart, request_id="r1", **extra):
        body = {"cart": cart, "order_type": "매장", "payment_method": "카드", "request_id": request_id, **extra}
        return self.client.post("/api/orders", json=body)

    def croffle(self, qty=1):
        return [{"menu_id": 6, "quantity": qty}]


class CustomerOrderTests(Base):
    def test_TC_FR_C04_required_option_uses_default(self):
        r = self.client.post("/api/cart/quote", json={"cart": [{"menu_id": 1, "quantity": 1}]})
        self.assertEqual(r.json["total"], 2500)
        self.assertEqual([o["name"] for o in r.json["lines"][0]["options"]], ["HOT", "레귤러"])

    def test_TC_FR_C04_option_price_and_max_select(self):
        r = self.client.post("/api/cart/quote", json={"cart": [
            {"menu_id": 1, "quantity": 2, "option_ids": [ICE, LARGE, SHOT, SYRUP]}]})
        self.assertEqual(r.json["total"], (2500 + 500 + 500 + 300) * 2)
        r = self.client.post("/api/cart/quote", json={"cart": [
            {"menu_id": 1, "quantity": 1, "option_ids": [HOT, ICE]}]})
        self.assertEqual(r.status_code, 400)

    def test_TC_FR_C05_quantity_1_to_9(self):
        self.assertEqual(self.order(self.croffle(0), "a").status_code, 400)
        self.assertEqual(self.order(self.croffle(10), "b").status_code, 400)
        self.assertEqual(self.order(self.croffle(9), "c").status_code, 201)

    def test_TC_FR_C07_empty_cart_blocked(self):
        self.assertEqual(self.order([]).status_code, 400)

    def test_TC_FR_C14_sold_out_and_price_recheck(self):
        with closing(sqlite3.connect(self.database)) as c, c:
            c.execute("UPDATE menu SET is_sold_out = 1 WHERE id = 6")
        r = self.order(self.croffle())
        self.assertEqual(r.status_code, 409)
        self.assertIn("품절", r.json["error"])
        r = self.order([{"menu_id": 7, "quantity": 1}], "p", expected_total=4000)
        self.assertEqual(r.status_code, 409)
        self.assertIn("4,500원", r.json["error"])

    def test_TC_FR_C09_declined_payment_saves_nothing(self):
        self.make(payment=MockPayment(decline=True))
        self.assertEqual(self.order(self.croffle()).status_code, 402)
        self.assertEqual(self.client.get("/api/staff/orders").json["orders"], [])

    def test_TC_FR_C10_order_number_starts_at_001_and_snapshots_price(self):
        first = self.order(self.croffle(), "a").json
        second = self.order(self.croffle(), "b").json
        self.assertEqual((first["order_no"], second["order_no"]), ("001", "002"))
        with closing(sqlite3.connect(self.database)) as c, c:
            c.execute("UPDATE menu SET price = 9999 WHERE id = 6")
            snap = c.execute("SELECT unit_price_snapshot FROM order_item WHERE order_id = ?",
                             (first["order_id"],)).fetchone()[0]
        self.assertEqual(snap, 3500)

    def test_TC_FR_C15_daily_limit_999(self):
        today = datetime.now().date().isoformat()
        with closing(sqlite3.connect(self.database)) as c, c:
            c.execute("""INSERT INTO orders (order_no, order_date, status, order_type, total_price,
                         payment_method, request_id, created_at) VALUES (999, ?, '수령완료', '매장', 1,
                         '카드', 'x', ?)""", (today, today))
        r = self.order(self.croffle(), "over")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.app.extensions["order_service"].payment.cancelled.__len__(), 1)

    def test_TC_SAF_02_same_request_creates_one_order(self):
        a = self.order(self.croffle(), "same").json
        b = self.order(self.croffle(), "same").json
        self.assertEqual(a["order_id"], b["order_id"])


class StaffTests(Base):
    def test_TC_FR_S03_state_transitions(self):
        s = domain.RECEIVED
        for expected in (domain.READY, domain.PICKED_UP):
            s = domain.transition(s, "advance")
            self.assertEqual(s, expected)
        with self.assertRaises(domain.InvalidTransition):
            domain.transition(domain.PICKED_UP, "advance")

    def test_TC_FR_S04_cancel_only_received_and_logged(self):
        oid = self.order(self.croffle()).json["order_id"]
        url = f"/api/staff/orders/{oid}/status"
        self.assertEqual(self.client.post(url, json={"action": "cancel"}).json["status"], "취소")
        self.assertEqual(self.client.post(url, json={"action": "advance"}).status_code, 409)
        with closing(sqlite3.connect(self.database)) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM admin_log WHERE action = '주문 취소'").fetchone()[0], 1)
        oid2 = self.order(self.croffle(), "r2").json["order_id"]
        self.client.post(f"/api/staff/orders/{oid2}/status", json={"action": "advance"})
        self.assertEqual(self.client.post(f"/api/staff/orders/{oid2}/status",
                                          json={"action": "cancel"}).status_code, 409)

    def test_TC_FR_S01_S05_staff_list_and_ready_numbers(self):
        v0 = self.client.get("/api/staff/orders").json["version"]
        oid = self.order(self.croffle()).json["order_id"]
        d = self.client.get(f"/api/staff/orders?since={v0}").json
        self.assertTrue(d["changed"])
        self.assertEqual(d["orders"][0]["order_no_text"], "001")
        self.assertFalse(self.client.get(f"/api/staff/orders?since={d['version']}").json["changed"])
        self.client.post(f"/api/staff/orders/{oid}/status", json={"action": "advance"})
        self.assertEqual(self.client.get("/api/orders/ready").json["ready"], ["001"])


class VoiceTests(Base):
    def items(self):
        return self.app.extensions["menu_service"].items()

    def test_TC_FR_V05_menu_option_quantity(self):
        r = voice_match.match("아이스 아메리카노 두 잔이랑 크로플 하나", self.items())
        self.assertEqual([(i["menu_id"], i["quantity"]) for i in r["items"]], [(1, 2), (6, 1)])
        self.assertIn(ICE, r["items"][0]["option_ids"])

    def test_TC_FR_V05_longest_alias_and_option_window(self):
        r = voice_match.match("바닐라라떼 주세요", self.items())
        self.assertEqual([i["menu_id"] for i in r["items"]], [3])
        r = voice_match.match("아아 두잔 라떼 하나", self.items())  # BUG-001: 온도가 뒤 메뉴로 번지지 않음
        self.assertIn(ICE, r["items"][0]["option_ids"])
        latte = self.items()[2]
        names = [o.name for g in latte.children for o in g.children if o.id in r["items"][1]["option_ids"]]
        self.assertIn("HOT", names)  # 라떼는 온도를 말하지 않았으므로 기본값

    def test_TC_FR_V06_at_most_three_menus(self):
        r = voice_match.match("아메리카노 라떼 자몽에이드 크로플", self.items())
        self.assertEqual(len(r["items"]), 3)

    def test_TC_FR_V07_defaults_noted(self):
        r = voice_match.match("라떼 3잔", self.items())
        self.assertEqual(r["items"][0]["quantity"], 3)
        self.assertTrue(any("기본" in n for n in r["items"][0]["notes"]))

    def test_TC_FR_V11_sold_out_excluded(self):
        with closing(sqlite3.connect(self.database)) as c, c:
            c.execute("UPDATE menu SET is_sold_out = 1 WHERE id = 6")
        r = voice_match.match("아메리카노랑 크로플", self.items())
        self.assertEqual(r["excluded"], ["크로플"])
        self.assertTrue(r["partial"])

    def test_TC_FR_V13_unrecognized_returns_empty(self):
        self.assertEqual(voice_match.match("화장실 어디예요", self.items())["items"], [])

    def test_TC_FR_V12_unavailable_falls_back_to_touch(self):
        self.assertEqual(self.client.post("/voice/transcribe", data=b"x").status_code, 503)
        self.make(voice_process=FakeVoice("크로플 두 개"))
        self.assertTrue(self.client.get("/voice/status").json["available"])
        self.assertIn("말로 주문", self.client.get("/").text)
        r = self.client.post("/voice/transcribe", data=b"wav").json
        self.assertEqual((r["items"][0]["menu_id"], r["items"][0]["quantity"]), (6, 2))


class AdminTests(Base):
    def test_TC_FR_A01_pin_lockout_after_five_failures(self):
        for _ in range(4):
            self.assertEqual(self.client.post("/admin/login", json={"pin": "123456"}).status_code, 401)
        r = self.client.post("/admin/login", json={"pin": "123456"})
        self.assertIn("잠겼", r.json["error"])
        self.assertEqual(self.client.post("/admin/login", json={"pin": "000000"}).status_code, 401)

    def test_TC_FR_A06_sold_out_requires_login_and_applies(self):
        url = "/api/admin/menu/6/soldout"
        self.assertEqual(self.client.post(url, json={"sold_out": True}).status_code, 401)
        self.assertEqual(self.client.post("/admin/login", json={"pin": "000000"}).status_code, 200)
        self.assertEqual(self.client.post(url, json={"sold_out": True}).status_code, 200)
        self.assertIn("크로플 · 3,500원 · 품절", self.client.get("/menu").text)
        with closing(sqlite3.connect(self.database)) as c:
            self.assertNotIn("000000", str(c.execute("SELECT * FROM setting").fetchall()))

    def test_TC_FR_A11_change_pin_requires_login(self):
        r = self.client.post("/api/admin/pin", json={
            "current_pin": "000000", "new_pin": "111111", "new_pin_confirm": "111111"})
        self.assertEqual(r.status_code, 401)

    def test_TC_FR_A11_wrong_current_pin_rejected(self):
        self.client.post("/admin/login", json={"pin": "000000"})
        r = self.client.post("/api/admin/pin", json={
            "current_pin": "999999", "new_pin": "111111", "new_pin_confirm": "111111"})
        self.assertEqual(r.status_code, 400)  # 401은 로그인 만료 전용
        self.assertIn("맞지 않습니다", r.json["error"])

    def test_TC_FR_A11_mismatched_new_pin_rejected(self):
        self.client.post("/admin/login", json={"pin": "000000"})
        r = self.client.post("/api/admin/pin", json={
            "current_pin": "000000", "new_pin": "111111", "new_pin_confirm": "222222"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("다릅니다", r.json["error"])

    def test_TC_FR_A11_change_pin_success_and_old_pin_rejected(self):
        self.client.post("/admin/login", json={"pin": "000000"})
        r = self.client.post("/api/admin/pin", json={
            "current_pin": "000000", "new_pin": "111111", "new_pin_confirm": "111111"})
        self.assertEqual(r.status_code, 200)
        self.client.post("/admin/logout")
        self.assertEqual(self.client.post("/admin/login", json={"pin": "000000"}).status_code, 401)
        self.assertEqual(self.client.post("/admin/login", json={"pin": "111111"}).status_code, 200)

    def test_TC_FR_A11_pin_change_is_not_logged_as_login_and_bad_format_rejected(self):
        self.client.post("/admin/login", json={"pin": "000000"})
        r = self.client.post("/api/admin/pin", json={
            "current_pin": "000000", "new_pin": "12", "new_pin_confirm": "12"})
        self.assertEqual(r.status_code, 400)
        self.client.post("/api/admin/pin", json={
            "current_pin": "000000", "new_pin": "111111", "new_pin_confirm": "111111"})
        with closing(sqlite3.connect(self.database)) as c:
            logins = c.execute("SELECT COUNT(*) FROM admin_log WHERE action = '관리자 로그인'").fetchone()[0]
        self.assertEqual(logins, 1)

    def test_TC_FR_A11_settings_reachable_from_soldout_screen(self):
        self.client.post("/admin/login", json={"pin": "000000"})
        self.assertIn(b'href="/admin/settings"', self.client.get("/admin/soldout").data)

    def test_TC_FR_A10_voice_toggle_requires_login(self):
        r = self.client.post("/api/admin/voice", json={"enabled": False})
        self.assertEqual(r.status_code, 401)

    def test_TC_FR_A10_voice_toggle_off_and_on(self):
        self.client.post("/admin/login", json={"pin": "000000"})
        r = self.client.post("/api/admin/voice", json={"enabled": False})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json["voice_enabled"])
        r = self.client.post("/api/admin/voice", json={"enabled": True})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json["voice_enabled"])

    def test_TC_FR_A10_settings_screen_shows_current_state(self):
        self.client.post("/admin/login", json={"pin": "000000"})
        self.client.post("/api/admin/voice", json={"enabled": False})
        html = self.client.get("/admin/settings").data.decode()
        self.assertNotRegex(html, r'id="voice-toggle"[^>]*checked')
        self.client.post("/api/admin/voice", json={"enabled": True})
        html2 = self.client.get("/admin/settings").data.decode()
        self.assertRegex(html2, r'id="voice-toggle"[^>]*checked')


class MenuAdminTests(Base):
    """SCR-11 관리자 메뉴 관리: FR-A02(추가)~A05(검증·사진)."""

    def _login(self):
        self.client.post("/admin/login", json={"pin": "000000"})

    def test_TC_FR_A02_menu_api_requires_login(self):
        self.assertEqual(self.client.get("/api/admin/menu").status_code, 401)

    def test_TC_FR_A02_add_menu(self):
        self._login()
        cats = self.client.get("/api/admin/menu").json["categories"]
        r = self.client.post("/api/admin/menu", data={
            "category_id": str(cats[0]["id"]), "name": "테스트메뉴", "price": "3000", "description": "설명"})
        self.assertEqual(r.status_code, 200)
        menu = self.client.get("/api/admin/menu").json["menu"]
        self.assertTrue(any(m["name"] == "테스트메뉴" and m["price"] == 3000 for m in menu))

    def test_TC_FR_A02_duplicate_name_rejected(self):
        self._login()
        cats = self.client.get("/api/admin/menu").json["categories"]
        self.client.post("/api/admin/menu", data={
            "category_id": str(cats[0]["id"]), "name": "중복메뉴", "price": "1000"})
        r = self.client.post("/api/admin/menu", data={
            "category_id": str(cats[0]["id"]), "name": "중복메뉴", "price": "2000"})
        self.assertEqual(r.status_code, 400)

    def test_TC_FR_A05_empty_name_rejected(self):
        self._login()
        cats = self.client.get("/api/admin/menu").json["categories"]
        r = self.client.post("/api/admin/menu", data={
            "category_id": str(cats[0]["id"]), "name": "  ", "price": "1000"})
        self.assertEqual(r.status_code, 400)

    def test_TC_FR_A05_invalid_price_rejected(self):
        self._login()
        cats = self.client.get("/api/admin/menu").json["categories"]
        r = self.client.post("/api/admin/menu", data={
            "category_id": str(cats[0]["id"]), "name": "가격오류메뉴", "price": "0"})
        self.assertEqual(r.status_code, 400)

    def test_TC_FR_A03_update_price_logs_audit(self):
        self._login()
        menu = self.client.get("/api/admin/menu").json["menu"][0]
        new_price = menu["price"] + 500
        r = self.client.post(f"/api/admin/menu/{menu['id']}", data={"price": str(new_price)})
        self.assertEqual(r.status_code, 200)
        with closing(sqlite3.connect(self.database)) as c:
            logs = c.execute(
                "SELECT COUNT(*) FROM admin_log WHERE action = '가격 변경' AND target_id = ?",
                (menu["id"],)).fetchone()[0]
        self.assertEqual(logs, 1)

    def test_TC_FR_A03_delete_menu_without_orders(self):
        self._login()
        cats = self.client.get("/api/admin/menu").json["categories"]
        add = self.client.post("/api/admin/menu", data={
            "category_id": str(cats[0]["id"]), "name": "삭제될메뉴", "price": "1000"})
        menu_id = add.json["id"]
        r = self.client.post(f"/api/admin/menu/{menu_id}/delete")
        self.assertEqual(r.status_code, 200)

    def test_TC_FR_A04_category_crud(self):
        self._login()
        r = self.client.post("/api/admin/category", data={"name": "새카테고리"})
        self.assertEqual(r.status_code, 200)
        cat_id = r.json["id"]
        r2 = self.client.post(f"/api/admin/category/{cat_id}", data={"name": "이름변경"})
        self.assertEqual(r2.status_code, 200)
        r3 = self.client.post(f"/api/admin/category/{cat_id}/delete")
        self.assertEqual(r3.status_code, 200)

    def test_TC_FR_A04_category_in_use_returns_409(self):
        self._login()
        menu = self.client.get("/api/admin/menu").json["menu"][0]
        r = self.client.post(f"/api/admin/category/{menu['category_id']}/delete")
        self.assertEqual(r.status_code, 409)

    def test_TC_FR_A04_option_group_and_item_crud(self):
        self._login()
        menu = self.client.get("/api/admin/menu").json["menu"][0]
        r = self.client.post(f"/api/admin/menu/{menu['id']}/option-group",
                              data={"name": "사이즈", "is_required": "1", "max_select": "1"})
        self.assertEqual(r.status_code, 200)
        group_id = r.json["id"]
        r2 = self.client.post(f"/api/admin/option-group/{group_id}/option-item",
                               data={"name": "라지", "extra_price": "500"})
        self.assertEqual(r2.status_code, 200)
        item_id = r2.json["id"]
        r3 = self.client.post(f"/api/admin/option-item/{item_id}", data={"is_sold_out": "1"})
        self.assertEqual(r3.status_code, 200)
        r4 = self.client.post(f"/api/admin/option-item/{item_id}/delete")
        self.assertEqual(r4.status_code, 200)
        r5 = self.client.post(f"/api/admin/option-group/{group_id}/delete")
        self.assertEqual(r5.status_code, 200)

    def test_TC_FR_A05_photo_upload_and_invalid_rejected(self):
        self._login()
        cats = self.client.get("/api/admin/menu").json["categories"]
        bad = self.client.post("/api/admin/menu", data={
            "category_id": str(cats[0]["id"]), "name": "사진오류메뉴", "price": "1000",
            "photo": (io.BytesIO(b"not a real image"), "fake.png")})
        self.assertEqual(bad.status_code, 400)
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
        good = self.client.post("/api/admin/menu", data={
            "category_id": str(cats[0]["id"]), "name": "사진정상메뉴", "price": "1000",
            "photo": (io.BytesIO(png), "ok.png")})
        self.assertEqual(good.status_code, 200)
        menu = self.client.get("/api/admin/menu").json["menu"]
        added = next(m for m in menu if m["name"] == "사진정상메뉴")
        self.assertTrue(added["photo_url"].startswith("/menu-photos/"))

    def test_TC_FR_A05_voice_aliases_update(self):
        self._login()
        menu = self.client.get("/api/admin/menu").json["menu"][0]
        r = self.client.post(f"/api/admin/menu/{menu['id']}/voice-aliases",
                              json={"aliases": ["아아", "아이스 아메리카노", "아아", ""]})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["aliases"], ["아아", "아이스 아메리카노"])

class MenuPhotoTests(unittest.TestCase):
    """FR-A05, DC-07: 메뉴 그림 주소. 없으면 기본 이미지, 시연 그림은 /static, 올린 사진은 /menu-photos/."""

    def setUp(self):
        folder = AppTemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.app = create_app(self.folder / "kiosk.db", seed_demo=True, seed_file=TEST_SEED)
        self.client = self.app.test_client()
        self.repository = self.app.extensions["repository"]

    def set_photo(self, menu_id, path):
        with closing(self.repository.connect()) as c:
            c.execute("UPDATE menu SET photo_path = ? WHERE id = ?", (path, menu_id))
            c.commit()

    def photos(self):
        return {i["id"]: i["photo_url"] for c in self.app.extensions["menu_service"].catalog() for i in c["items"]}

    def test_TC_DC_07_default_image_when_no_photo(self):
        self.assertEqual(self.photos()[1], "/static/img/menu/default.svg")

    def test_TC_FR_A05_static_and_uploaded_photo_urls(self):
        self.set_photo(1, "/static/img/menu/coffee.svg")
        self.set_photo(6, "6.png")
        photos = self.photos()
        self.assertEqual(photos[1], "/static/img/menu/coffee.svg")
        self.assertEqual(photos[6], "/menu-photos/6.png")
        api = {i["id"]: i["photo_url"] for c in self.client.get("/api/menu").json["categories"] for i in c["items"]}
        self.assertEqual(api[6], "/menu-photos/6.png")  # IF-07 JSON에도 같은 주소

    def test_TC_FR_A05_uploaded_photo_served_and_traversal_blocked(self):
        photo_dir = self.app.extensions["menu_photo_dir"]
        photo_dir.mkdir(parents=True, exist_ok=True)
        (photo_dir / "6.png").write_bytes(b"png")
        r = self.client.get("/menu-photos/6.png")
        self.assertEqual((r.status_code, r.data), (200, b"png"))
        r.close()
        self.assertEqual(self.client.get("/menu-photos/../kiosk.db").status_code, 404)
        self.assertEqual(self.client.get("/menu-photos/%2e%2e/kiosk.db").status_code, 404)

if __name__ == "__main__":
    unittest.main()

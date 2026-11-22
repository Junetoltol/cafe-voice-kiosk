"""A 파트: 관리자 메뉴 관리(SCR-11)를 위한 저장소 함수와 메뉴 사진 저장 검증. 화면·엔드포인트 시험은 C의 tests/test_admin.py."""
import io
from tests.test_support import AppTemporaryDirectory
import unittest
from datetime import datetime
from pathlib import Path

from kiosk import create_app
from kiosk.repository.kiosk import DuplicateName, InUse
from kiosk.services.menu_photos import InvalidPhoto, MenuPhotoStore

TEST_SEED = Path(__file__).with_name("fixtures") / "test_seed.sql"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 32


class MenuAdminBase(unittest.TestCase):
    def setUp(self):
        folder = AppTemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.app = create_app(self.folder / "kiosk.db", seed_demo=True, seed_file=TEST_SEED)
        self.repository = self.app.extensions["repository"]
        self.client = self.app.test_client()

    def order_americano(self):
        response = self.client.post("/api/orders", json={
            "request_id": "admin-test-1", "order_type": "매장", "payment_method": "카드",
            "cart": [{"menu_id": 1, "quantity": 1, "option_ids": [1, 3]}]})
        self.assertEqual(response.status_code, 201, response.get_json())

    def customer_menu(self):
        """고객 화면이 받는 /api/menu(IF-07)의 메뉴를 이름 → 항목으로."""
        categories = self.client.get("/api/menu").get_json()["categories"]
        return {item["name"]: item for category in categories for item in category["items"]}


class MenuRepositoryTests(MenuAdminBase):
    def test_TC_FR_A02_add_update_menu_and_customer_sees_it(self):
        menu_id = self.repository.add_menu(1, "콜드브루", 4000, description="찬물 추출 커피", sort_order=9)
        before = self.repository.update_menu(menu_id, price=4200)
        self.assertEqual(before["price"], 4000)  # 가격 변경 기록(admin_log)에 쓸 이전 값
        self.assertEqual(self.customer_menu()["콜드브루"]["price"], 4200)

    def test_TC_FR_A02_duplicate_name_and_unknown_field_and_missing_menu(self):
        with self.assertRaises(DuplicateName):
            self.repository.add_menu(1, "아메리카노", 2000)
        with self.assertRaises(DuplicateName):
            self.repository.update_menu(2, name="아메리카노")
        with self.assertRaises(ValueError):
            self.repository.update_menu(1, is_sold_out=1)  # 품절은 set_menu_sold_out(FR-A06)
        with self.assertRaises(ValueError):
            self.repository.add_menu(99, "없는 카테고리 메뉴", 1000)
        self.assertIsNone(self.repository.update_menu(999, price=1))

    def test_TC_DB_03_ordered_menu_is_deactivated_not_deleted(self):
        self.order_americano()
        with self.assertRaises(InUse):
            self.repository.delete_menu(1)
        self.repository.update_menu(1, is_active=0)
        self.assertNotIn("아메리카노", self.customer_menu())
        self.assertEqual(self.repository.get_menu(1)["is_active"], 0)  # 주문 기록은 그대로 남는다
        self.assertEqual(len(self.repository.list_all_menu()), 7)

    def test_TC_FR_A02_delete_unordered_menu_with_options_and_aliases(self):
        self.assertEqual(self.repository.delete_menu(3), 1)  # 바닐라라떼: 옵션 그룹 2개·별칭 포함
        self.assertIsNone(self.repository.get_menu(3))
        self.assertFalse([g for g in self.repository.list_option_groups() if g["menu_id"] == 3])
        self.assertFalse([a for a in self.repository.list_voice_aliases() if a["menu_id"] == 3])

    def test_TC_FR_A02_voice_aliases_replaced_without_blanks_or_duplicates(self):
        saved = self.repository.set_voice_aliases(2, ["라떼", " 라떼 ", "", "카페 라테"])
        self.assertEqual(saved, ["라떼", "카페 라테"])
        aliases = sorted(a["alias"] for a in self.repository.list_voice_aliases() if a["menu_id"] == 2)
        self.assertEqual(aliases, ["라떼", "카페 라테"])

    def test_TC_FR_A03_category_add_rename_delete(self):
        category_id = self.repository.add_category("시즌", sort_order=4)
        self.assertEqual(self.repository.update_category(category_id, name="겨울 시즌")["name"], "시즌")
        with self.assertRaises(InUse):
            self.repository.delete_category(1)
        self.assertEqual(self.repository.delete_category(category_id), 1)

    def test_TC_FR_A04_option_group_and_item(self):
        group_id = self.repository.add_option_group(4, "얼음", is_required=True)
        item_id = self.repository.add_option_item(group_id, "얼음 적게", extra_price=0, is_default=True)
        self.repository.update_option_item(item_id, extra_price=100)
        item = [i for i in self.repository.list_option_items() if i["id"] == item_id][0]
        self.assertEqual((item["extra_price"], item["is_default"]), (100, 1))
        self.assertEqual(self.repository.delete_option_group(group_id), 1)

    def test_TC_FR_A04_ordered_option_cannot_be_deleted(self):
        self.order_americano()
        with self.assertRaises(InUse):
            self.repository.delete_option_item(1)
        with self.assertRaises(InUse):
            self.repository.delete_option_group(1)
        self.assertEqual(self.repository.delete_option_item(6), 1)  # 시럽 추가: 주문된 적 없음


class MenuPhotoStoreTests(MenuAdminBase):
    def store(self, now=datetime(2026, 11, 19, 15, 30)):
        return MenuPhotoStore(self.folder / "menu_photos", clock=lambda: now, max_bytes=1024)

    def test_TC_FR_A05_saves_png_jpg_webp_with_server_name_and_serves_it(self):
        store = self.app.extensions["menu_photos"]
        name = store.save(4, io.BytesIO(PNG))
        self.assertRegex(name, r"^menu4-\d{20}\.png$")
        self.repository.update_menu(4, photo_path=name)
        card = self.customer_menu()["자몽에이드"]
        self.assertEqual(card["photo_url"], f"/menu-photos/{name}")
        with self.client.get(card["photo_url"]) as response:
            self.assertEqual(response.data, PNG)
        self.assertTrue(self.store().save(1, JPG).endswith(".jpg"))
        self.assertTrue(self.store().save(1, WEBP).endswith(".webp"))

    def test_TC_FR_A05_rejects_empty_wrong_type_and_too_big(self):
        store = self.store()
        for data, message in ((b"", "골라"), (b"GIF89a" + b"\x00" * 10, "png, jpg, webp"),
                              (PNG + b"\x00" * 2000, "MB 이하")):
            with self.assertRaises(InvalidPhoto) as caught:
                store.save(1, data)
            self.assertIn(message, str(caught.exception))
        self.assertFalse(list((self.folder / "menu_photos").glob("*")) if (self.folder / "menu_photos").exists() else [])

    def test_TC_FR_A05_new_upload_gets_new_name_and_old_one_is_removed(self):
        first = self.store(datetime(2026, 11, 19, 15, 30)).save(1, PNG)
        second = self.store(datetime(2026, 11, 19, 15, 31)).save(1, PNG)
        self.assertNotEqual(first, second)  # 주소가 바뀌어야 캐시(5분)와 상관없이 바로 반영
        self.assertTrue(self.store().remove(first))
        self.assertFalse((self.folder / "menu_photos" / first).exists())

    def test_TC_FR_A05_remove_ignores_static_and_outside_paths(self):
        outside = self.folder / "kiosk.db"
        store = self.store()
        for name in (None, "", "/static/img/menu/coffee.svg", "../kiosk.db", "..", "없는파일.png"):
            self.assertFalse(store.remove(name))
        self.assertTrue(outside.exists())

    def test_TC_FR_A05_request_over_limit_gets_413(self):
        response = self.client.post("/api/cart/quote", data=b"x" * (10 * 1024 * 1024 + 1),
                                    content_type="application/json")
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()

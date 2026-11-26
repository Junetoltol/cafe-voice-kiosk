"""고객 화면(SCR-01~06) 구성 검증. 테스트 이름의 TC-<요구사항 ID>가 보고서 테스트 케이스 ID다.

화면 동작(터치 수, 버튼 크기, 글자 크기, 대비)은 브라우저에서 1080x1920으로 따로 측정한다.
여기서는 서버가 내려 주는 HTML·CSS에 필요한 요소가 빠지지 않았는지를 확인한다.
"""
import re
import sqlite3
from tests.test_support import AppTemporaryDirectory
import unittest
from contextlib import closing
from pathlib import Path

from kiosk import create_app

TEST_SEED = Path(__file__).with_name("fixtures") / "test_seed.sql"
ROOT = Path(__file__).resolve().parents[1] / "kiosk"


class Base(unittest.TestCase):
    def setUp(self):
        folder = AppTemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "kiosk.db"
        self.app = create_app(self.database, seed_demo=True, seed_file=TEST_SEED)
        self.client = self.app.test_client()

    def page(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)


class HomeScreen(Base):
    def test_TC_FR_C13_home_has_big_text_button(self):
        html = self.page("/")
        self.assertIn('id="btn-big"', html)
        self.assertIn("js/common.js", html)

    def test_TC_DC_07_home_shows_no_brand_name(self):
        self.assertNotIn("비틀쥬스", self.page("/"))

    def test_TC_FR_C01_home_offers_touch_order(self):
        self.assertIn('href="/menu"', self.page("/"))


class MenuScreen(Base):
    def test_TC_FR_C02_one_tab_per_category_and_only_first_shown(self):
        html = self.page("/menu")
        tabs = re.findall(r'data-tab="(cat-\d+)"', html)
        self.assertEqual(tabs, ["cat-1", "cat-2", "cat-3"])
        panels = re.findall(r'<section class="category" id="(cat-\d+)"[^>]*?(hidden)?>', html)
        self.assertEqual([(p, h) for p, h in panels], [("cat-1", ""), ("cat-2", "hidden"), ("cat-3", "hidden")])
        for name in ("커피", "음료", "디저트"):
            self.assertIn(f">{name}</button>", html)

    def test_TC_USA_03_cart_bar_goes_straight_to_order(self):
        html = self.page("/menu")
        self.assertIn('id="go-cart"', html)
        self.assertIn('id="go-confirm-bar"', html)

    def test_TC_USA_03_payment_buttons_pay_directly_and_start_disabled(self):
        html = self.page("/menu")
        self.assertNotIn('id="pay"', html)
        for method in ("카드", "간편결제"):
            self.assertRegex(html, rf'data-pay="{method}" disabled')

    def test_TC_FR_C13_big_text_bottom_left_on_scr_02_04_05(self):
        html = self.page("/menu")
        self.assertNotIn('id="btn-big"', html)  # 오른쪽 위는 쓰지 않는다(처음 화면 관리자 영역과 겹침)
        for screen in ("scr-02", "scr-04", "scr-05"):
            part = re.search(rf'<section id="{screen}".*?(?=<!-- SCR-)', html, re.S).group(0)  # 다음 화면 주석까지
            self.assertRegex(part, r'<div class="voice-row"><button[^>]*data-big>큰 글씨</button>')

    def test_TC_FR_C06_cart_has_more_and_clear_buttons(self):
        part = re.search(r'<section id="scr-04".*?</section>', self.page("/menu"), re.S).group(0)
        self.assertIn('data-show="scr-02">메뉴 더 담기</button>', part)
        self.assertIn('id="clear-cart" disabled>전체 삭제</button>', part)
        self.assertNotIn(">이전</button>", part)

    def test_TC_FR_C03_sold_out_menu_is_marked(self):
        with closing(sqlite3.connect(self.database)) as c:
            c.execute("UPDATE menu SET is_sold_out = 1 WHERE id = 1")
            c.commit()
        html = self.page("/menu")
        card = re.search(r'<button class="menu-card"[^>]*data-id="1"[^>]*>.*?</button>', html, re.S).group(0)
        self.assertIn("disabled", card)
        self.assertIn("품절", card)


    def test_TC_DC_07_menu_card_shows_photo_url_with_default_fallback(self):
        with closing(sqlite3.connect(self.database)) as c:
            c.execute("UPDATE menu SET photo_path = '/static/img/menu/coffee.svg' WHERE id = 1")
            c.execute("UPDATE menu SET photo_path = '6.png' WHERE id = 2")
            c.commit()
        html = self.page("/menu")
        def img(menu_id):
            card = re.search(rf'<button class="menu-card"[^>]*data-id="{menu_id}"[^>]*>.*?</button>', html, re.S).group(0)
            return re.search(r'<img src="([^"]+)"[^>]*onerror="[^"]*default\.svg', card, re.S).group(1)
        self.assertEqual(img(1), "/static/img/menu/coffee.svg")
        self.assertEqual(img(2), "/menu-photos/6.png")
        self.assertEqual(img(3), "/static/img/menu/default.svg")


    def test_TC_FR_C02_nine_menus_per_page_with_page_buttons(self):
        with closing(sqlite3.connect(self.database)) as c:
            c.executemany("INSERT INTO menu (category_id, name, price, sort_order) VALUES (1, ?, 3000, ?)",
                          [(f"추가메뉴{i}", 10 + i) for i in range(8)])  # 커피 3개 + 8개 = 11개
            c.commit()
        html = self.page("/menu")
        coffee = re.search(r'<section class="category" id="cat-1".*?</section>', html, re.S).group(0)
        self.assertIn('data-pages="2"', coffee)
        cards = re.findall(r'<button class="menu-card"[^>]*>', coffee)
        self.assertEqual(len(cards), 11)
        self.assertEqual(sum("hidden" in c for c in cards), 2)  # 10번째부터 다음 쪽
        self.assertIn(">앞 메뉴</button>", coffee)
        self.assertIn(">다음 메뉴</button>", coffee)
        drinks = re.search(r'<section class="category" id="cat-2".*?</section>', html, re.S).group(0)
        self.assertNotIn("다음 메뉴", drinks)  # 9개 이하면 쪽 버튼 없음

    def test_TC_UI_7_voice_button_on_menu_and_cart(self):
        html = self.page("/menu")
        self.assertEqual(len(re.findall(r"<button[^>]*data-voice[^>]*>말로 주문</button>", html)), 2)

    def test_TC_DC_07_photo_keeps_server_url_for_refresh(self):
        html = self.page("/menu")
        self.assertRegex(html, r'<img src="([^"]+)" data-url="\1"')


    def test_TC_FR_C10_done_screen_returns_home_after_10_seconds(self):
        part = re.search(r'<section id="scr-06".*?</section>', self.page("/menu"), re.S).group(0)
        self.assertIn('<b id="done-sec">10</b>초 뒤 처음 화면으로 돌아갑니다.', part)
        js = (ROOT / "static" / "js" / "customer.js").read_text(encoding="utf-8")
        self.assertIn("const DONE_SEC = 10;", js)
        self.assertNotIn("15000", js)


class TouchScreen(Base):
    def css(self):
        return (ROOT / "static" / "css" / "kiosk.css").read_text(encoding="utf-8")

    def test_TC_USA_04_blocks_zoom_selection_and_long_press(self):
        css = self.css()
        self.assertIn("touch-action: pan-x pan-y", css)
        self.assertIn("user-select: none", css)
        self.assertIn("-webkit-touch-callout: none", css)
        self.assertRegex(css, r"input, textarea \{[^}]*user-select: text")

    def test_TC_USA_04_context_menu_blocked_on_customer_screens(self):
        js = (ROOT / "static" / "js" / "common.js").read_text(encoding="utf-8")
        self.assertIn('"contextmenu"', js)

    def test_TC_USA_04_minimum_text_and_button_size(self):
        css = self.css()
        self.assertRegex(css, r"body \{[^}]*font: [^;]*28px")
        self.assertRegex(css, r"\.action \{[^}]*min-height: 96px")
        self.assertRegex(css, r"\.small \{[^}]*min-height: 64px")
        self.assertRegex(css, r"\.tab \{[^}]*min-height: 88px")


if __name__ == "__main__":
    unittest.main()

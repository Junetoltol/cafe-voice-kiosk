"""Voice matching regressions against the unmodified Beetlejuice demo menu."""
from tests.test_support import AppTemporaryDirectory
import unittest
from pathlib import Path

from kiosk import create_app


class DemoVoiceTests(unittest.TestCase):
    def setUp(self):
        folder = AppTemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app = create_app(Path(folder.name) / "kiosk.db", seed_demo=True)
        self.client = app.test_client()
        self.option_names = {
            option.id: option.name
            for menu in app.extensions["menu_service"].items().values()
            for group in menu.children
            for option in group.children
        }

    def candidates(self, text):
        response = self.client.post("/voice/match", json={"text": text})
        self.assertEqual(response.status_code, 200)
        return response.json["items"]

    def selections(self, items):
        return [
            (item["name"], item["quantity"], [self.option_names[i] for i in item["option_ids"]])
            for item in items
        ]

    def test_01_TC_USA_01_iced_americano_l_candidate_and_cart_quote(self):
        items = self.candidates("아이스 아메리카노 L")
        quote = self.client.post("/api/cart/quote", json={"cart": items})
        self.assertEqual(quote.status_code, 200)
        line = quote.json["lines"][0]
        self.assertEqual(
            (self.selections(items), [option["name"] for option in line["options"]], quote.json["total"]),
            ([("아메리카노", 1, ["ICE", "L"])], ["ICE", "L"], 3200),
        )
        self.assertEqual(items[0]["notes"], [])

    def test_TC_FR_V05_quantity_after_size_and_cart_quote(self):
        items = self.candidates("아이스 아메리카노 L 두 잔이랑 모닝빵 하나")
        self.assertEqual(self.selections(items), [
            ("아메리카노", 2, ["ICE", "L"]),
            ("에그마요모닝빵", 1, []),
        ])
        quote = self.client.post("/api/cart/quote", json={"cart": items})
        self.assertEqual(quote.status_code, 200)
        self.assertEqual(quote.json["total"], 8500)
        self.assertEqual([line["quantity"] for line in quote.json["lines"]], [2, 1])

    def test_TC_FR_V05_quantity_before_and_after_options(self):
        for text, expected in (
            ("아이스 아메리카노 두 잔이랑 모닝빵 하나",
             [("아메리카노", 2, ["ICE", "S"]), ("에그마요모닝빵", 1, [])]),
            ("아메리카노 라지 2잔", [("아메리카노", 2, ["HOT", "L"])]),
            ("아메리카노 큰 거 두 잔", [("아메리카노", 2, ["HOT", "L"])]),
            ("아메리카노 L 아이스로 두 잔", [("아메리카노", 2, ["ICE", "L"])]),
            ("에이드 레몬으로 세 잔", [("수제청에이드", 3, ["레몬"])]),
            ("아메리카노 L 그리고 모닝빵 두 개",
             [("아메리카노", 1, ["HOT", "L"]), ("에그마요모닝빵", 2, [])]),
        ):
            with self.subTest(text=text):
                self.assertEqual(self.selections(self.candidates(text)), expected)

    def test_TC_FR_V05_quantity_after_option_upper_boundary(self):
        for spoken, expected in ((8, 8), (9, 9), (10, 9)):
            with self.subTest(spoken=spoken):
                items = self.candidates(f"아메리카노 L {spoken}잔")
                self.assertEqual(self.selections(items), [("아메리카노", expected, ["HOT", "L"])])

    def test_TC_FR_V05_size_forms_and_latin_letter_boundaries(self):
        for text, size in (
            ("아메리카노 큰 거", "L"),
            ("라지 아메리카노", "L"),
            ("아메리카노 l", "L"),
            ("아메리카노 S", "S"),
            ("아메리카노 XL", "S"),
            ("아메리카노 LEMON", "S"),
        ):
            with self.subTest(text=text):
                items = self.candidates(text)
                self.assertEqual(self.selections(items), [("아메리카노", 1, ["HOT", size])])
                self.assertEqual(
                    "크기: S(기본)" in items[0]["notes"], text.endswith(("XL", "LEMON"))
                )

    def test_TC_FR_V05_flavor_after_quantity(self):
        self.assertEqual(
            self.selections(self.candidates("에이드 하나 레몬으로")),
            [("수제청에이드", 1, ["레몬"])],
        )

    def test_TC_FR_V05_options_stay_with_their_menu(self):
        cases = (
            ("아메리카노 L ICE", [("아메리카노", 1, ["ICE", "L"])]),
            ("에이드 하나 레몬으로 그리고 아이스 아메리카노 L",
             [("수제청에이드", 1, ["레몬"]), ("아메리카노", 1, ["ICE", "L"])]),
            ("에이드 하나 레몬으로 아이스 아메리카노 L",
             [("수제청에이드", 1, ["레몬"]), ("아메리카노", 1, ["ICE", "L"])]),
            ("아메리카노 하나 아이스로, 라떼 하나",
             [("아메리카노", 1, ["ICE", "S"]), ("카페라떼", 1, ["HOT"])]),
            ("아메리카노 하나 아이스 라떼 하나",
             [("아메리카노", 1, ["HOT", "S"]), ("카페라떼", 1, ["ICE"])]),
            ("아아 두 잔 라떼 하나",
             [("아메리카노", 2, ["ICE", "S"]), ("카페라떼", 1, ["HOT"])]),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(self.selections(self.candidates(text)), expected)

    def test_TC_FR_V07_hot_chocolate_alias_selects_hot_without_default_note(self):
        items = self.candidates("핫초코 하나")
        self.assertEqual(self.selections(items), [("초코라떼", 1, ["HOT"])])
        self.assertEqual(items[0]["notes"], [])

    def test_TC_FR_V07_required_defaults_are_still_explained(self):
        for text, notes in (
            ("초코라떼", ["온도: HOT(기본)"]),
            ("라떼 3잔", ["온도: HOT(기본)"]),
            ("아메리카노", ["온도: HOT(기본)", "크기: S(기본)"]),
            ("에이드", ["맛: 자몽(기본)"]),
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text)[0]["notes"], notes)

    def test_TC_FR_V05_quantity_upper_boundary(self):
        for spoken, expected in ((8, 8), (9, 9), (10, 9)):
            with self.subTest(spoken=spoken):
                self.assertEqual(
                    self.candidates(f"에이드 {spoken}잔 레몬으로")[0]["quantity"], expected
                )

    def test_TC_FR_V05_compound_name_with_punctuation(self):
        self.assertEqual(self.selections(self.candidates("파인애플, 바나나우유 두 잔")),
                         [("파인애플바나나우유", 2, [])])
        response = self.client.post("/voice/match", json={"text": "파인애플, 바나나우유 두 잔"})
        self.assertFalse(response.json["partial"])

    def test_TC_FR_V05_particle_before_size_and_quantity(self):
        self.assertEqual(self.selections(self.candidates("아메리카노는 엘 아이스로 두 잔")),
                         [("아메리카노", 2, ["ICE", "L"])])

    def test_TC_FR_V05_fuzzy_menu_keeps_temperature_and_quantity(self):
        self.assertEqual(self.selections(self.candidates("아이스 카페라아떼 두 잔")),
                         [("카페라떼", 2, ["ICE"])])

    def test_TC_FR_V13_fuzzy_menu_alongside_exact_menu(self):
        self.assertEqual(self.selections(self.candidates("크로크무수 하나랑 햄크로와상 두 개")),
                         [("크로크무슈", 1, []), ("햄크로와상", 2, [])])

    def test_TC_FR_V13_unknown_order_clause_is_partial(self):
        response = self.client.post("/voice/match", json={"text": "없는메뉴 하나랑 햄크로와상 두 개"})
        self.assertTrue(response.json["partial"])
        self.assertEqual(self.selections(response.json["items"]), [("햄크로와상", 2, [])])

    def test_TC_FR_V06_three_items_with_options_are_not_partial(self):
        response = self.client.post("/voice/match", json={
            "text": "아이스 아메리카노 L 두 잔이랑 모닝빵 하나랑 딸기바나나 한 잔"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.selections(response.json["items"]), [
            ("아메리카노", 2, ["ICE", "L"]),
            ("에그마요모닝빵", 1, []),
            ("딸기바나나", 1, []),
        ])
        self.assertFalse(response.json["partial"])

    def test_TC_FR_V13_long_unknown_clause_still_warns(self):
        response = self.client.post("/voice/match", json={
            "text": "아메리카노 하나 그리고 메뉴판에없는특별한음료 두 잔"})
        self.assertTrue(response.json["partial"])
        self.assertEqual(self.selections(response.json["items"]),
                         [("아메리카노", 1, ["HOT", "S"])])

    def test_TC_FR_V05_option_words_do_not_become_fuzzy_menu(self):
        self.assertEqual(self.candidates("아이스 두 잔"), [])

    def test_TC_FR_V13_fulfillment_clause_does_not_warn(self):
        for suffix in ("포장이요", "매장이요", "포장해 주세요", "매장에서요",
                       "먹고 갈게요", "가져갈게요", "먹고 가겠습니다", "가져가겠습니다"):
            with self.subTest(suffix=suffix):
                response = self.client.post("/voice/match", json={"text": f"아메리카노 하나 그리고 {suffix}"})
                self.assertFalse(response.json["partial"])
                self.assertEqual(len(response.json["items"]), 1)

    def test_TC_FR_V13_unknown_menu_with_fulfillment_still_warns(self):
        response = self.client.post("/voice/match", json={"text": "아메리카노 하나 그리고 없는메뉴 포장이요"})
        self.assertTrue(response.json["partial"])

    def test_TC_FR_C13_voice_screen_has_shared_big_text_control(self):
        html = self.client.get("/voice").get_data(as_text=True)
        self.assertIn('class="voice-accessibility"', html)
        self.assertIn('class="small" type="button" data-big', html)
        self.assertNotIn('home-big', html)
        script = (Path(__file__).parents[1] / "kiosk/static/js/voice.js").read_text(encoding="utf-8")
        self.assertIn("initBigText();", script)


class VoiceWorkerDeviceTests(unittest.TestCase):
    def test_TC_FR_V04_worker_forces_cpu_even_when_gpu_present(self):
        """NVIDIA GPU가 있어도 CUDA 없이 돌도록 WhisperModel을 CPU로 연다."""
        import sys
        import tempfile
        import types
        from kiosk.workers.voice import VoiceRecognitionWorker

        calls = {}

        class FakeModel:
            def __init__(self, path, **kwargs):
                calls.update(kwargs)

        fake = types.ModuleType("faster_whisper")
        fake.WhisperModel = FakeModel
        original = sys.modules.get("faster_whisper")
        sys.modules["faster_whisper"] = fake
        try:
            with tempfile.TemporaryDirectory() as folder:
                VoiceRecognitionWorker(folder)
        finally:
            if original is None:
                del sys.modules["faster_whisper"]
            else:
                sys.modules["faster_whisper"] = original
        self.assertEqual(calls.get("device"), "cpu")
        self.assertTrue(calls.get("local_files_only"))

    def test_TC_PER_02_worker_uses_int8_and_physical_cores(self):
        """PER-02: CPU에서 3초 안에 인식하도록 int8과 물리 코어 수만큼의 스레드를 쓴다."""
        import sys
        import tempfile
        import types
        from unittest.mock import patch
        from kiosk.workers import voice

        calls = {}

        class FakeModel:
            def __init__(self, path, **kwargs):
                calls.update(kwargs)

        fake = types.ModuleType("faster_whisper")
        fake.WhisperModel = FakeModel
        original = sys.modules.get("faster_whisper")
        sys.modules["faster_whisper"] = fake
        try:
            with tempfile.TemporaryDirectory() as folder, patch.object(voice.os, "cpu_count", return_value=16):
                voice.VoiceRecognitionWorker(folder)
        finally:
            if original is None:
                del sys.modules["faster_whisper"]
            else:
                sys.modules["faster_whisper"] = original
        self.assertEqual(calls.get("compute_type"), "int8")
        self.assertEqual(calls.get("cpu_threads"), 8)
        with patch.object(voice.os, "cpu_count", return_value=None):
            self.assertEqual(voice.cpu_threads(), 1)
class ForeignMenuAliasTests(unittest.TestCase):
    setUp = DemoVoiceTests.setUp

    def test_TC_FR_V05_foreign_menu_aliases(self):
        """외래어 메뉴는 손님이 줄여 말하거나 다르게 적힌 이름으로도 잡힌다."""
        for text, name in [("크로크 하나", "크로크무슈"), ("크로크무쉬 하나", "크로크무슈"),
                           ("캐모마일 하나", "카모마일"), ("당근라페 하나", "당근라페샌드위치")]:
            with self.subTest(text=text):
                items = self.client.post("/voice/match", json={"text": text}).get_json()["items"]
                self.assertEqual([item["name"] for item in items], [name])

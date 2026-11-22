"""SCR-13 관리자 주문·매출 조회 검증. TC-<요구사항 ID>가 보고서 테스트 케이스 ID다."""
from datetime import datetime

from tests.test_order import Base


class SalesTests(Base):
    def _login(self):
        self.client.post("/admin/login", json={"pin": "000000"})

    def test_TC_FR_A07_orders_api_requires_login(self):
        today = datetime.now().date().isoformat()
        r = self.client.get(f"/api/admin/orders?start={today}&end={today}")
        self.assertEqual(r.status_code, 401)

    def test_TC_FR_A07_lists_orders_in_range(self):
        self._login()
        today = datetime.now().date().isoformat()
        self.order(self.croffle(), "o1")
        r = self.client.get(f"/api/admin/orders?start={today}&end={today}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json["orders"]), 1)
        self.assertEqual(r.json["orders"][0]["order_no"], 1)

    def test_TC_FR_A07_invalid_date_rejected(self):
        self._login()
        r = self.client.get("/api/admin/orders?start=not-a-date&end=2026-01-01")
        self.assertEqual(r.status_code, 400)
        r2 = self.client.get("/api/admin/orders?start=2026-01-02&end=2026-01-01")
        self.assertEqual(r2.status_code, 400)

    def test_TC_FR_A08_sales_summary_excludes_cancelled(self):
        self._login()
        today = datetime.now().date().isoformat()
        a = self.order(self.croffle(2), "s1").json
        self.order(self.croffle(1), "s2")
        self.client.post(f"/api/staff/orders/{a['order_id']}/status", json={"action": "cancel"})
        r = self.client.get(f"/api/admin/sales?start={today}&end={today}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["order_count"], 1)
        self.assertEqual(r.json["cancelled_count"], 1)
        self.assertEqual(r.json["total_amount"], 3500)
        self.assertEqual(r.json["by_menu"][0]["name"], "크로플")
        self.assertEqual(r.json["by_menu"][0]["quantity"], 1)

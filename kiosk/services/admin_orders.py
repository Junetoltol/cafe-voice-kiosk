"""SCR-13 관리자 주문·매출 조회 서비스 (FR-A07~A08).
취소 주문 제외 집계는 여기서 한다(README: "계산·검증은 services/에 둡니다(예: 취소 주문 제외 집계)").
FR-A09(CSV 내보내기)는 README에서 선택 요구사항으로 분류돼 있어 이번엔 구현하지 않았다.
"""
from datetime import date

from flask import current_app


def _repo():
    return current_app.extensions["repository"]


def check_date(value, field_name):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name}이(가) 올바른 날짜(YYYY-MM-DD)가 아닙니다.")


def check_range(start_date, end_date):
    start = check_date(start_date, "시작일")
    end = check_date(end_date, "종료일")
    if start > end:
        raise ValueError("시작일이 종료일보다 늦을 수 없습니다.")
    return start.isoformat(), end.isoformat()


def list_orders(start_date, end_date):
    """FR-A07: 기간별 주문 조회(취소 포함, 화면에 상태로 표시)."""
    start, end = check_range(start_date, end_date)
    return _repo().list_orders_in_range(start, end)


def sales_summary(start_date, end_date):
    """FR-A08: 취소 제외 매출 집계. 주문 건수·매출 합계와 메뉴별 수량·매출."""
    orders = list_orders(start_date, end_date)
    counted = [o for o in orders if o["status"] != "취소"]
    by_menu = {}
    for order in counted:
        for item in order["items"]:
            entry = by_menu.setdefault(item["name"], {"name": item["name"], "quantity": 0, "amount": 0})
            entry["quantity"] += item["quantity"]
            entry["amount"] += item["quantity"] * item["unit_price"]
    return {
        "order_count": len(counted),
        "cancelled_count": len(orders) - len(counted),
        "total_amount": sum(o["total_price"] for o in counted),
        "by_menu": sorted(by_menu.values(), key=lambda x: -x["amount"]),
    }
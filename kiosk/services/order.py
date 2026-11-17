"""FR-C08~C10, FR-C14~C15, FR-S03~S04, SAF-01~02. 주문 검증, 모의 결제, 트랜잭션 조정."""
from datetime import datetime

from kiosk.domain import order as domain
from kiosk.repository.kiosk import OrderLimitExceeded
from kiosk.services.payment import PaymentDeclined

ORDER_TYPES = ("매장", "포장")


class OrderError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


class OrderService:
    def __init__(self, repository, menu_service, payment, events, clock=datetime.now):
        self.repository = repository
        self.menu = menu_service
        self.payment = payment
        self.events = events
        self.clock = clock

    # ---------- 장바구니 검증 ----------
    def price_line(self, items, line):
        """FR-C04~C05, FR-C14: 최신 품절·가격·옵션으로 한 줄을 다시 계산한다."""
        menu = items.get(line.get("menu_id"))
        if menu is None:
            raise OrderError("판매하지 않는 메뉴가 있습니다. 장바구니를 확인해 주세요.", 409)
        if not menu.is_available():
            raise OrderError(f"'{menu.name}'은(는) 품절되었습니다. 장바구니에서 빼 주세요.", 409)
        quantity = line.get("quantity")
        if not isinstance(quantity, int) or not 1 <= quantity <= domain.MAX_QUANTITY:
            raise OrderError(f"수량은 1개부터 {domain.MAX_QUANTITY}개까지 고를 수 있습니다.")
        chosen = set(line.get("option_ids") or [])
        selected = []
        for group in menu.children:
            picked = [o for o in group.children if o.id in chosen]
            chosen -= {o.id for o in picked}
            if any(not o.is_available() for o in picked):
                raise OrderError(f"'{menu.name}'의 선택한 옵션이 품절되었습니다.", 409)
            if not picked and group.required:
                picked = group.defaults()[:1]
                if not picked:
                    raise OrderError(f"'{menu.name}'의 '{group.name}'을(를) 골라 주세요.")
            if len(picked) > group.max_select:
                raise OrderError(f"'{group.name}'은(는) {group.max_select}개까지 고를 수 있습니다.")
            selected += [{"id": o.id, "name": o.name, "extra_price": o.extra_price} for o in picked]
        if chosen:
            raise OrderError("이 메뉴에서 고를 수 없는 옵션이 있습니다.")
        unit = menu.price + sum(o["extra_price"] for o in selected)
        return {"menu_id": menu.id, "name": menu.name, "quantity": quantity,
                "unit_price": unit, "options": selected}

    def quote(self, cart):
        if not cart:
            raise OrderError("장바구니가 비어 있습니다.")  # FR-C07
        items = self.menu.items()
        lines = [self.price_line(items, line) for line in cart]
        return lines, sum(l["unit_price"] * l["quantity"] for l in lines)

    # ---------- 주문 ----------
    def place(self, cart, order_type, payment_method, request_id, voice=False, expected_total=None):
        if not request_id:
            raise OrderError("요청 ID가 없습니다.")
        existing = self.repository.find_order_id_by_request(request_id)
        if existing:  # SAF-02: 같은 요청을 두 번 보내도 주문은 하나
            return self.repository.get_order(existing)
        if order_type not in ORDER_TYPES:
            raise OrderError("매장 또는 포장을 골라 주세요.")
        lines, total = self.quote(cart)
        if expected_total is not None and expected_total != total:  # FR-C14 가격 변경 확인
            raise OrderError(f"가격이 바뀌었습니다. 합계 {total:,}원을 확인해 주세요.", 409)
        try:
            approval = self.payment.approve(payment_method, total)  # FR-C09
        except PaymentDeclined as error:
            raise OrderError(str(error), 402)
        now = self.clock()
        order = {"order_date": now.date().isoformat(), "status": domain.RECEIVED,
                 "order_type": order_type, "total_price": total, "payment_method": payment_method,
                 "is_voice_order": voice, "request_id": request_id,
                 "created_at": now.isoformat(timespec="seconds")}
        try:
            order_id = self.repository.create_order(order, lines, domain.MAX_ORDERS_PER_DAY)
        except OrderLimitExceeded as error:
            self.payment.cancel(approval)
            raise OrderError(str(error), 409)
        except Exception:
            self.payment.cancel(approval)  # 저장 실패 시 승인 취소, 번호 미발급(FR-C10)
            raise OrderError("주문을 저장하지 못했습니다. 다시 시도해 주세요.", 500)
        self.events.publish("created", order_id)
        return self.repository.get_order(order_id)

    def today_orders(self, statuses=None):
        today = self.clock().date().isoformat()
        if statuses:
            marks = ",".join("?" * len(statuses))
            return self.repository.list_orders(
                f"o.order_date = ? AND o.status IN ({marks})", (today, *statuses))
        return self.repository.list_orders("o.order_date = ?", (today,))

    def change_status(self, order_id, action, reason=None):
        order = self.repository.get_order(order_id)
        if order is None:
            raise OrderError("주문을 찾을 수 없습니다.", 404)
        try:
            new = domain.transition(order["status"], action)
        except domain.InvalidTransition as error:
            raise OrderError(str(error), 409)
        if not self.repository.update_order_status(order_id, order["status"], new, reason):
            raise OrderError("다른 화면에서 먼저 바뀌었습니다. 새로고침해 주세요.", 409)
        if new == domain.CANCELLED:  # FR-S04 감사 기록
            self.repository.add_admin_log(self.clock().isoformat(timespec="seconds"), "주문 취소",
                                          str(order_id), order["status"], reason or "")
        self.events.publish("status", order_id)
        return self.repository.get_order(order_id)

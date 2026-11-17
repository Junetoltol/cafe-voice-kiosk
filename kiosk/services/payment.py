"""D-07, FR-C09. 결제 게이트웨이 인터페이스와 모의 결제 (Strategy 패턴).

실제 결제 대신 승인만 흉내 낸다. 카드번호 등 결제 정보는 받지도 저장하지도 않는다.
"""
import uuid

METHODS = ("카드", "간편결제")


class PaymentDeclined(Exception):
    pass


class PaymentGateway:
    def approve(self, method, amount):
        raise NotImplementedError

    def cancel(self, approval_id):
        raise NotImplementedError


class MockPayment(PaymentGateway):
    """테스트에서 decline=True로 만들면 모든 결제를 거절한다."""

    def __init__(self, decline=False):
        self.decline = decline
        self.cancelled = []

    def approve(self, method, amount):
        if method not in METHODS:
            raise PaymentDeclined("지원하지 않는 결제 수단입니다.")
        if amount <= 0:
            raise PaymentDeclined("결제 금액이 올바르지 않습니다.")
        if self.decline:
            raise PaymentDeclined("결제가 승인되지 않았습니다. 다시 시도하거나 직원에게 문의해 주세요.")
        return f"MOCK-{uuid.uuid4().hex[:12]}"

    def cancel(self, approval_id):
        self.cancelled.append(approval_id)
